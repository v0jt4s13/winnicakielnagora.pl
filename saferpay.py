"""Klient Saferpay JSON API (Payment Page) — SPEC-014.

Tylko trzy wywolania, ktorych potrzebuje sklep: `PaymentPage/Initialize`,
`PaymentPage/Assert` i `Transaction/Capture`. Napisany na `urllib.request`, zeby nie
dokladac zaleznosci (GUARDRAILS BLOCK #6). Modul nie zna zamowien ani plikow — dostaje
numer, kwote i adresy, oddaje znormalizowany wynik.

Sekrety (`SAFERPAY_API_UZYTKOWNIK`, `SAFERPAY_API_HASLO`) wylacznie w zmiennych
srodowiskowych (STOP #1). Konfiguracja jest czytana przy kazdym wywolaniu, a nie przy
imporcie — testy i panel moga ja zmieniac bez restartu procesu.

Dokumentacja: https://saferpay.github.io/jsonapi/ (Spec-Version 1.55).
"""
from __future__ import annotations

import base64
import json
import os
import ssl
import urllib.error
import urllib.request
import uuid

SPEC_VERSION = "1.55"
ADRESY = {
    "test": "https://test.saferpay.com/api",
    "produkcja": "https://www.saferpay.com/api",
}
# Decyzja Wlasciciela D3 (2026-12-08). Zmienne SAFERPAY_METODY / SAFERPAY_PORTFELE moga
# te listy tylko zawezic — wartosci spoza nich sa ignorowane.
METODY = ("BLIK", "VISA", "MASTERCARD")
PORTFELE = ("APPLEPAY", "GOOGLEPAY")
WALUTA = "PLN"

TIMEOUT = 30  # s; Saferpay zaleca do 100 s, unit gunicorna ma --timeout 300
MAKS_PONOWIEN = 2
WYMAGANE = ("SAFERPAY_CUSTOMER_ID", "SAFERPAY_TERMINAL_ID",
            "SAFERPAY_API_UZYTKOWNIK", "SAFERPAY_API_HASLO")


class BrakKonfiguracji(RuntimeError):
    """Brakuje zmiennych SAFERPAY_* — platnosc online jest wylaczona."""


class BladSaferpay(RuntimeError):
    """Saferpay odrzucil zadanie albo jest nieosiagalny.

    `status` = kod HTTP (None przy bledzie sieci), `nazwa` = `ErrorName` (stabilne,
    po nim rozgaleziamy), `zachowanie` = `Behavior`. `ErrorMessage` celowo nie jest
    przechowywany w komunikacie wyjatku — moze zawierac dane platnika.
    """

    def __init__(self, status: int | None, nazwa: str, zachowanie: str = ""):
        self.status = status
        self.nazwa = nazwa
        self.zachowanie = zachowanie
        super().__init__(f"Saferpay: {nazwa} (HTTP {status}, {zachowanie or '-'})")

    @property
    def tymczasowy(self) -> bool:
        """True, gdy nie wiemy, jak skonczyla sie platnosc (siec, 5xx, autoryzacja API).

        Wtedy NIE wolno uznac platnosci za nieudana — trzeba sprobowac pozniej.
        """
        return (self.status is None or self.status >= 500 or self.status in (401, 403)
                or self.zachowanie in ("RETRY", "RETRY_LATER"))


def _lista(nazwa_env: str, dozwolone: tuple[str, ...]) -> list[str]:
    surowe = os.environ.get(nazwa_env, "").strip()
    if not surowe:
        return list(dozwolone)
    wybrane = [m.strip().upper() for m in surowe.split(",")]
    return [m for m in dozwolone if m in wybrane]


def konfiguracja() -> dict:
    """Odczyt konfiguracji z env. Rzuca BrakKonfiguracji, gdy czegos brakuje."""
    brak = [n for n in WYMAGANE if not os.environ.get(n, "").strip()]
    if brak:
        raise BrakKonfiguracji("Brak zmiennych: " + ", ".join(brak))
    srodowisko = os.environ.get("SAFERPAY_SRODOWISKO", "test").strip() or "test"
    if srodowisko not in ADRESY:
        raise BrakKonfiguracji("SAFERPAY_SRODOWISKO musi byc 'test' albo 'produkcja'")
    terminal = os.environ["SAFERPAY_TERMINAL_ID"].strip()
    klient = os.environ["SAFERPAY_CUSTOMER_ID"].strip()
    if not (terminal.isdigit() and len(terminal) == 8):
        raise BrakKonfiguracji("SAFERPAY_TERMINAL_ID to 8 cyfr")
    if not (klient.isdigit() and 1 <= len(klient) <= 8):
        raise BrakKonfiguracji("SAFERPAY_CUSTOMER_ID to 1-8 cyfr")
    return {
        "adres": ADRESY[srodowisko],
        "srodowisko": srodowisko,
        "customer_id": klient,
        "terminal_id": terminal,
        "uzytkownik": os.environ["SAFERPAY_API_UZYTKOWNIK"].strip(),
        "haslo": os.environ["SAFERPAY_API_HASLO"].strip(),
        "metody": _lista("SAFERPAY_METODY", METODY),
        "portfele": _lista("SAFERPAY_PORTFELE", PORTFELE),
    }


def wlaczony() -> bool:
    try:
        konfiguracja()
    except BrakKonfiguracji:
        return False
    return True


def _http(url: str, cialo: bytes, naglowki: dict, timeout: float) -> tuple[int, bytes]:
    """Jedno zadanie POST. Podmieniane w testach (tools/test-platnosci.py).

    Zwraca (kod HTTP, cialo) takze dla odpowiedzi 4xx/5xx; blad sieci → OSError.
    """
    kontekst = ssl.create_default_context()
    kontekst.minimum_version = ssl.TLSVersion.TLSv1_2
    zadanie = urllib.request.Request(url, data=cialo, headers=naglowki, method="POST")
    try:
        with urllib.request.urlopen(zadanie, timeout=timeout, context=kontekst) as odp:
            return odp.status, odp.read()
    except urllib.error.HTTPError as blad:
        return blad.code, blad.read()


def _wyslij(sciezka: str, cialo: dict, timeout: float = TIMEOUT,
            ponowienia: int = MAKS_PONOWIEN) -> dict:
    """POST do Saferpay z `RequestHeader`. Ponawia przy bledzie sieci i `Behavior: RETRY`
    z tym samym `RequestId` i rosnacym `RetryIndicator` — tak wymaga dokumentacja."""
    k = konfiguracja()
    dane_logowania = base64.b64encode(f"{k['uzytkownik']}:{k['haslo']}".encode()).decode()
    naglowki = {
        "Content-Type": "application/json; charset=utf-8",
        "Accept": "application/json",
        "Authorization": f"Basic {dane_logowania}",
    }
    id_zadania = uuid.uuid4().hex
    ostatni: BladSaferpay | None = None
    for proba in range(ponowienia + 1):
        tresc = {
            "RequestHeader": {
                "SpecVersion": SPEC_VERSION,
                "CustomerId": k["customer_id"],
                "RequestId": id_zadania,
                "RetryIndicator": proba,
                "ClientInfo": {"ShopInfo": "winnicakielnagora.pl"},
            },
            **cialo,
        }
        try:
            status, surowe = _http(k["adres"] + sciezka, json.dumps(tresc).encode("utf-8"),
                                   naglowki, timeout)
        except OSError:
            ostatni = BladSaferpay(None, "BLAD_SIECI", "RETRY_LATER")
            continue
        try:
            odpowiedz = json.loads(surowe.decode("utf-8")) if surowe else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            odpowiedz = {}
        if status == 200:
            return odpowiedz
        ostatni = BladSaferpay(status, str(odpowiedz.get("ErrorName") or f"HTTP_{status}"),
                               str(odpowiedz.get("Behavior") or ""))
        if ostatni.zachowanie != "RETRY":
            break
    assert ostatni is not None
    raise ostatni


def kwota_w_groszach(kwota) -> int:
    """Decimal z dwoma miejscami → liczba groszy (Saferpay przyjmuje tylko calkowite)."""
    return int((kwota * 100).to_integral_value())


def inicjuj(numer: str, kwota_gr: int, opis: str, adres_powrotu: str,
            adres_powiadomienia: str) -> dict:
    """`PaymentPage/Initialize`. Zwraca {token, wygasa, przekierowanie}."""
    k = konfiguracja()
    cialo = {
        "TerminalId": k["terminal_id"],
        "Payment": {
            "Amount": {"Value": str(int(kwota_gr)), "CurrencyCode": WALUTA},
            "OrderId": numer,
            "Description": opis[:1000],
        },
        "Payer": {"LanguageCode": "pl"},
        "ReturnUrl": {"Url": adres_powrotu},
        "Notification": {"SuccessNotifyUrl": adres_powiadomienia},
    }
    if k["metody"]:
        cialo["PaymentMethods"] = k["metody"]
    if k["portfele"]:
        cialo["Wallets"] = k["portfele"]
    odp = _wyslij("/Payment/v1/PaymentPage/Initialize", cialo)
    if not odp.get("Token") or not odp.get("RedirectUrl"):
        raise BladSaferpay(200, "NIEPELNA_ODPOWIEDZ")
    return {"token": odp["Token"], "wygasa": odp.get("Expiration"),
            "przekierowanie": odp["RedirectUrl"]}


def potwierdz_wynik(token: str, timeout: float = TIMEOUT) -> dict:
    """`PaymentPage/Assert` — wynik platnosci. Nieudana platnosc = BladSaferpay.

    Zwraca {status, transakcja, kwota_gr, waluta, metoda, liability_shift, numer}.
    `liability_shift` = None, gdy odpowiedz nie ma tej informacji (np. BLIK).
    """
    odp = _wyslij("/Payment/v1/PaymentPage/Assert", {"Token": token}, timeout=timeout)
    transakcja = odp.get("Transaction") or {}
    kwota = transakcja.get("Amount") or {}
    marka = (odp.get("PaymentMeans") or {}).get("Brand") or {}
    odpowiedzialnosc = odp.get("Liability") or {}
    try:
        kwota_gr = int(kwota.get("Value"))
    except (TypeError, ValueError):
        kwota_gr = None
    return {
        "status": transakcja.get("Status"),
        "transakcja": transakcja.get("Id"),
        "kwota_gr": kwota_gr,
        "waluta": kwota.get("CurrencyCode"),
        "metoda": marka.get("Name") or marka.get("PaymentMethod"),
        "liability_shift": odpowiedzialnosc.get("LiabilityShift"),
        "numer": transakcja.get("OrderId"),
    }


def rozlicz(transakcja: str) -> dict:
    """`Transaction/Capture` — pobranie pieniedzy po AUTHORIZED (D2: od razu).

    Zwraca {status, capture}. `status` to zwykle CAPTURED; PENDING mozliwe dla
    niektorych metod.
    """
    odp = _wyslij("/Payment/v1/Transaction/Capture",
                  {"TransactionReference": {"TransactionId": transakcja}})
    return {"status": odp.get("Status") or "CAPTURED", "capture": odp.get("CaptureId")}
