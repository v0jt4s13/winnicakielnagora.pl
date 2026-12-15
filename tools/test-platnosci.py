#!/usr/bin/env python3
"""Testy platnosci online przez Saferpay (SPEC-014, sekcja 9).

Saferpay jest atrapa podstawiona pod `saferpay._http` — testowana jest cala reszta
klienta (naglowki, RequestHeader, ponowienia), ale bez sieci. SMTP i cennik jak
w tools/test-zamowienie.py; pliki zamowien w katalogu tymczasowym.

Uruchomienie: python3 tools/test-platnosci.py
"""
import atexit
import base64
import copy
import json
import os
import shutil
import stat
import sys
import tempfile
import threading
import time
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

_KATALOG = Path(tempfile.mkdtemp(prefix="platnosci-test-"))
atexit.register(shutil.rmtree, _KATALOG, ignore_errors=True)
os.environ.update({
    "CONTACT_CAPTCHA_SECRET": "t" * 40,
    "ZAMOWIENIA_DO": "winnica@example.invalid",
    "SPRZEDAWCA_SCIEZKA": str(_KATALOG / "sprzedawca.json"),
    "ZAMOWIENIA_SCIEZKA": str(_KATALOG / "zamowienia"),
    "PLATNOSCI_ADRES_PUBLICZNY": "https://winnicakielnagora.pl/",
})
SAFERPAY_ENV = {
    "SAFERPAY_CUSTOMER_ID": "123456",
    "SAFERPAY_TERMINAL_ID": "17654321",
    "SAFERPAY_API_UZYTKOWNIK": "API_123456_00000001",
    "SAFERPAY_API_HASLO": "tajne-haslo",
}
for nazwa in ("SAFERPAY_SRODOWISKO", "SAFERPAY_METODY", "SAFERPAY_PORTFELE",
              "ZAMOWIENIA_NUMER_KONTA"):
    os.environ.pop(nazwa, None)

import kontakt  # noqa: E402
import platnosci  # noqa: E402
import saferpay  # noqa: E402
import zamowienia  # noqa: E402
import zamowienia_zapis  # noqa: E402

bledy = 0


def sprawdz(opis: str, warunek: bool) -> None:
    global bledy
    print(f"{'OK  ' if warunek else 'BLAD'}  {opis}")
    if not warunek:
        bledy += 1


# --- atrapy ------------------------------------------------------------------------

SOK = {"id": "sok", "nazwa": "Sok winogronowy", "kategoria": "Soki", "pojemnosc_ml": 750,
       "cena_brutto": 15, "rabat_procent": 0, "dostepne": True, "opis": "x", "zdjecie": "z",
       "stawka_vat": 0.05, "sprzedaz_online": True}
zamowienia.cennik.wczytaj = lambda: copy.deepcopy({"stawka_vat": 0.23, "wina": [SOK]})

wyslane: list[dict] = []
awaria_maila: dict = {}


def atrapa_wysylki(do, temat, tresc, reply_to=None):
    if awaria_maila.get(do):
        raise awaria_maila[do]
    wyslane.append({"do": do, "temat": temat, "tresc": tresc})


kontakt.wyslij_wiadomosc = atrapa_wysylki


class Atrapa:
    """Saferpay: odpowiedzi per sciezka (lista = kolejne wywolania), zapis zadan."""

    def __init__(self):
        self.odpowiedzi: dict[str, list] = {}
        self.zadania: list[dict] = []
        self.opoznienie = 0.0
        self._zamek = threading.Lock()

    def ustaw(self, koncowka: str, *odpowiedzi) -> None:
        self.odpowiedzi[koncowka] = list(odpowiedzi)

    def ile(self, koncowka: str) -> int:
        return sum(1 for z in self.zadania if z["url"].endswith(koncowka))

    def __call__(self, url, cialo, naglowki, timeout):
        with self._zamek:
            self.zadania.append({"url": url, "cialo": json.loads(cialo), "naglowki": naglowki,
                                 "timeout": timeout})
            koncowka = next(k for k in self.odpowiedzi if url.endswith(k))
            kolejka = self.odpowiedzi[koncowka]
            odp = kolejka.pop(0) if len(kolejka) > 1 else kolejka[0]
        if self.opoznienie:
            time.sleep(self.opoznienie)
        if isinstance(odp, Exception):
            raise odp
        status, tresc = odp
        return status, json.dumps(tresc).encode()


atrapa = Atrapa()
saferpay._http = atrapa

INIT_OK = (200, {"Token": "tok-1", "Expiration": "2026-12-09T14:03:11+01:00",
                 "RedirectUrl": "https://test.saferpay.com/vt2/api/PaymentPage/1/2/tok-1"})


def assert_ok(status="AUTHORIZED", kwota="9000", waluta="PLN", liability=True):
    odp = {"Transaction": {"Status": status, "Id": "TRX-1", "OrderId": "x",
                           "Amount": {"Value": kwota, "CurrencyCode": waluta}},
           "PaymentMeans": {"Brand": {"PaymentMethod": "VISA", "Name": "VISA"}}}
    if liability is not None:
        odp["Liability"] = {"LiabilityShift": liability}
    return (200, odp)


def blad_saferpay(status, nazwa, zachowanie="DO_NOT_RETRY"):
    return (status, {"ErrorName": nazwa, "Behavior": zachowanie, "ErrorMessage": "x"})


CAPTURE_OK = (200, {"CaptureId": "CAP-1", "Status": "CAPTURED"})


def wlacz_saferpay():
    os.environ.update(SAFERPAY_ENV)


def wylacz_saferpay():
    for nazwa in SAFERPAY_ENV:
        os.environ.pop(nazwa, None)


def zamowienie(**zmiany) -> dict:
    w = kontakt.nowe_wyzwanie()
    dane = {
        "challenge_token": w["token"], "selected_icon": w["target"], "website": "",
        "pozycje": [{"id": "sok", "ilosc": 6}],
        "klient": {"imie": "Anna Nowak", "email": "anna@example.invalid", "telefon": "600 100 200"},
        "termin": "sobota", "platnosc": "online", "faktura": None, "uwagi": "",
        "zgody": {"pelnoletnosc": True, "regulamin": True, "dane": True},
    }
    dane.update(zmiany)
    return dane


def zloz_online(limit=None, **zmiany) -> dict:
    atrapa.zadania.clear()
    wyslane.clear()
    return zamowienia.zloz(zamowienie(**zmiany), "203.0.113.1", "https://example.invalid/",
                           limit=limit or zamowienia.Limit())


def klucz_z(wynik_lub_url) -> tuple[str, str]:
    """(nr, k) z adresu ReturnUrl wyslanego w Initialize."""
    url = atrapa.zadania[0]["cialo"]["ReturnUrl"]["Url"]
    q = parse_qs(urlparse(url).query)
    return q["nr"][0], q["k"][0]


def nowe_zamowienie() -> tuple[str, str]:
    atrapa.ustaw("PaymentPage/Initialize", INIT_OK)
    zloz_online()
    return klucz_z(None)


def plik(nr: str) -> dict:
    return json.loads((zamowienia_zapis.katalog() / f"{nr}.json").read_text(encoding="utf-8"))


def potwierdz(nr, k):
    atrapa.zadania.clear()
    wyslane.clear()
    return platnosci.potwierdz(nr, k)


# --- konfiguracja -------------------------------------------------------------------

def test_konfiguracja() -> None:
    wylacz_saferpay()
    sprawdz("bez env Saferpay: wylaczony", saferpay.wlaczony() is False)
    sprawdz("bez env Saferpay: opcje online false", zamowienia.opcje()["online"] is False)
    try:
        zloz_online()
        sprawdz("bez env: online odrzucone", False)
    except zamowienia.PlatnoscOnlineNiedostepna:
        sprawdz("bez env: online odrzucone (PlatnoscOnlineNiedostepna)", True)
    sprawdz("bez env: brak plikow zamowien",
            not list(zamowienia_zapis.katalog().glob("*.json")))

    wlacz_saferpay()
    sprawdz("z env: wlaczony, opcje online true",
            saferpay.wlaczony() and zamowienia.opcje() == {"przelew": False, "online": True})
    sprawdz("domyslnie srodowisko testowe",
            saferpay.konfiguracja()["adres"] == "https://test.saferpay.com/api")
    os.environ["SAFERPAY_SRODOWISKO"] = "produkcja"
    sprawdz("srodowisko produkcyjne", saferpay.konfiguracja()["adres"] == "https://www.saferpay.com/api")
    os.environ["SAFERPAY_SRODOWISKO"] = "cos"
    sprawdz("nieznane srodowisko = wylaczony", saferpay.wlaczony() is False)
    del os.environ["SAFERPAY_SRODOWISKO"]

    os.environ["SAFERPAY_TERMINAL_ID"] = "123"
    sprawdz("TerminalId nie 8 cyfr = wylaczony", saferpay.wlaczony() is False)
    wlacz_saferpay()

    sprawdz("metody domyslne D3", saferpay.konfiguracja()["metody"] == ["BLIK", "VISA", "MASTERCARD"]
            and saferpay.konfiguracja()["portfele"] == ["APPLEPAY", "GOOGLEPAY"])
    os.environ["SAFERPAY_METODY"] = "blik, PAYPAL"
    os.environ["SAFERPAY_PORTFELE"] = "GOOGLEPAY"
    k = saferpay.konfiguracja()
    sprawdz("env tylko zaweza metody (PAYPAL spoza D3 ignorowany)",
            k["metody"] == ["BLIK"] and k["portfele"] == ["GOOGLEPAY"])
    del os.environ["SAFERPAY_METODY"], os.environ["SAFERPAY_PORTFELE"]

    adres = os.environ.pop("PLATNOSCI_ADRES_PUBLICZNY")
    sprawdz("bez adresu publicznego: online false", zamowienia.opcje()["online"] is False)
    os.environ["PLATNOSCI_ADRES_PUBLICZNY"] = "http://winnicakielnagora.pl"
    sprawdz("adres bez https: online false", zamowienia.opcje()["online"] is False)
    os.environ["PLATNOSCI_ADRES_PUBLICZNY"] = adres

    sprawdz("powod: komplet konfiguracji -> None", zamowienia.powod_braku_online() is None)
    os.environ["SAFERPAY_TERMINAL_ID"] = "1234"
    sprawdz("powod: zly TerminalId, bez wartosci",
            zamowienia.powod_braku_online() == "SAFERPAY_TERMINAL_ID to 8 cyfr")
    os.environ.pop("SAFERPAY_API_HASLO")
    os.environ.pop("SAFERPAY_TERMINAL_ID")
    powod = zamowienia.powod_braku_online() or ""
    sprawdz("powod: brakujace zmienne po nazwie, bez sekretow",
            "SAFERPAY_API_HASLO" in powod and "SAFERPAY_TERMINAL_ID" in powod
            and "tajne-haslo" not in powod)
    wlacz_saferpay()
    os.environ["PLATNOSCI_ADRES_PUBLICZNY"] = "http://x"
    sprawdz("powod: adres bez https", "https://" in (zamowienia.powod_braku_online() or ""))
    os.environ["PLATNOSCI_ADRES_PUBLICZNY"] = adres

    sprawdz("kwota w groszach 90.00", saferpay.kwota_w_groszach(Decimal("90.00")) == 9000)
    sprawdz("kwota w groszach 132.19", saferpay.kwota_w_groszach(Decimal("132.19")) == 13219)


# --- Initialize -----------------------------------------------------------------------

def test_inicjacja() -> None:
    atrapa.ustaw("PaymentPage/Initialize", INIT_OK)
    w = zloz_online(pozycje=[{"id": "sok", "ilosc": 6, "cena": 0.01}])
    sprawdz("200: przekierowanie na RedirectUrl", w["przekierowanie"] == INIT_OK[1]["RedirectUrl"])
    sprawdz("200: platnosc online, suma 90", w["platnosc"] == "online" and w["suma"] == 90.0)
    sprawdz("bez maili przed platnoscia", wyslane == [])
    z = atrapa.zadania[0]
    c = z["cialo"]
    sprawdz("POST na test.saferpay.com/api/Payment/v1/PaymentPage/Initialize",
            z["url"] == "https://test.saferpay.com/api/Payment/v1/PaymentPage/Initialize")
    sprawdz("Basic Auth z env", z["naglowki"]["Authorization"] == "Basic " + base64.b64encode(
        b"API_123456_00000001:tajne-haslo").decode())
    sprawdz("naglowki JSON", z["naglowki"]["Content-Type"] == "application/json; charset=utf-8"
            and z["naglowki"]["Accept"] == "application/json")
    rh = c["RequestHeader"]
    sprawdz("RequestHeader 1.55, CustomerId, RetryIndicator 0",
            rh["SpecVersion"] == "1.55" and rh["CustomerId"] == "123456" and rh["RetryIndicator"] == 0)
    sprawdz("kwota z cennika, nie od klienta: 9000 PLN",
            c["Payment"]["Amount"] == {"Value": "9000", "CurrencyCode": "PLN"})
    sprawdz("OrderId = numer zamowienia", c["Payment"]["OrderId"] == w["numer"])
    sprawdz("TerminalId", c["TerminalId"] == "17654321")
    sprawdz("metody i portfele D3", c["PaymentMethods"] == ["BLIK", "VISA", "MASTERCARD"]
            and c["Wallets"] == ["APPLEPAY", "GOOGLEPAY"])
    sprawdz("jezyk pl", c["Payer"] == {"LanguageCode": "pl"})
    nr, k = klucz_z(None)
    sprawdz("ReturnUrl na platnosc.html z nr i k",
            c["ReturnUrl"]["Url"] == f"https://winnicakielnagora.pl/platnosc.html?nr={nr}&k={k}")
    sprawdz("SuccessNotifyUrl na /api/platnosc/powiadomienie",
            c["Notification"]["SuccessNotifyUrl"]
            == f"https://winnicakielnagora.pl/api/platnosc/powiadomienie?nr={nr}&k={k}")
    sprawdz("klucz >= 32 znaki", len(k) >= 32)

    sciezka = zamowienia_zapis.katalog() / f"{nr}.json"
    sprawdz("plik zamowienia z prawami 600", stat.S_IMODE(sciezka.stat().st_mode) == 0o600)
    sprawdz("katalog zamowien z prawami 700",
            stat.S_IMODE(zamowienia_zapis.katalog().stat().st_mode) == 0o700)
    p = plik(nr)
    sprawdz("plik: status oczekuje, token zapisany",
            p["platnosc"]["status"] == "oczekuje" and p["platnosc"]["token"] == "tok-1")
    sprawdz("plik: rozliczenie 90.00 / 9000 gr", p["rozliczenie"]["suma"] == "90.00"
            and p["rozliczenie"]["kwota_gr"] == 9000)
    sprawdz("plik: dane klienta", p["zamowienie"]["klient"]["email"] == "anna@example.invalid")

    atrapa.ustaw("PaymentPage/Initialize", blad_saferpay(402, "NO_CONTRACT"))
    limit = zamowienia.Limit(na_ip=1)
    try:
        zloz_online(limit=limit)
        sprawdz("blad Initialize -> PlatnoscOnlineNiedostepna", False)
    except zamowienia.PlatnoscOnlineNiedostepna:
        sprawdz("blad Initialize -> PlatnoscOnlineNiedostepna", True)
    nieudane = [plik(f.stem) for f in zamowienia_zapis.katalog().glob("*.json")]
    sprawdz("blad Initialize: plik nieoplacone z blad_inicjacji", any(
        z["platnosc"]["status"] == "nieoplacone"
        and z["platnosc"]["historia"][-1].get("blad") == "NO_CONTRACT" for z in nieudane))
    atrapa.ustaw("PaymentPage/Initialize", INIT_OK)
    try:
        zloz_online(limit=limit)
        sprawdz("blad Initialize nie zuzywa limitu", True)
    except zamowienia.PrzekroczonyLimit:
        sprawdz("blad Initialize nie zuzywa limitu", False)

    atrapa.ustaw("PaymentPage/Initialize",
                 blad_saferpay(500, "INTERNAL_ERROR", "RETRY"), INIT_OK)
    zloz_online()
    pierwsze, drugie = (z["cialo"]["RequestHeader"] for z in atrapa.zadania)
    sprawdz("Behavior RETRY: ponowienie z tym samym RequestId i RetryIndicator 1",
            len(atrapa.zadania) == 2 and pierwsze["RequestId"] == drugie["RequestId"]
            and (pierwsze["RetryIndicator"], drugie["RetryIndicator"]) == (0, 1))
    atrapa.ustaw("PaymentPage/Initialize", OSError("siec"))
    try:
        zloz_online()
        sprawdz("blad sieci: 3 proby, potem PlatnoscOnlineNiedostepna", False)
    except zamowienia.PlatnoscOnlineNiedostepna:
        sprawdz("blad sieci: 3 proby, potem PlatnoscOnlineNiedostepna", len(atrapa.zadania) == 3)


# --- potwierdzanie ---------------------------------------------------------------------

def test_potwierdzanie() -> None:
    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", assert_ok("AUTHORIZED"))
    atrapa.ustaw("Transaction/Capture", CAPTURE_OK)
    w = potwierdz(nr, k)
    sprawdz("AUTHORIZED -> Capture -> oplacone",
            w == {"status": "oplacone", "numer": nr, "suma": 90.0}
            and atrapa.ile("PaymentPage/Assert") == 1 and atrapa.ile("Transaction/Capture") == 1)
    sprawdz("Assert z tokenem z pliku", atrapa.zadania[0]["cialo"]["Token"] == "tok-1")
    sprawdz("Capture z Transaction.Id", atrapa.zadania[1]["cialo"]["TransactionReference"]
            == {"TransactionId": "TRX-1"})
    sprawdz("dwa maile: winnica + klient",
            [m["do"] for m in wyslane] == ["winnica@example.invalid", "anna@example.invalid"])
    sprawdz("temat winnicy: OPLACONE ONLINE",
            wyslane[0]["temat"] == f"Nowe zamówienie {nr} — OPŁACONE ONLINE — 90,00 zł")
    sprawdz("winnica: metoda i transakcja",
            "OPŁACONE ONLINE — VISA, transakcja Saferpay TRX-1" in wyslane[0]["tresc"])
    sprawdz("winnica: bez uwagi o 3-D Secure przy liability shift",
            "3-D Secure" not in wyslane[0]["tresc"])
    sprawdz("klient: platnosc przyjeta",
            "Płatność online została przyjęta (VISA, 90,00 zł)." in wyslane[1]["tresc"])
    sprawdz("klient: link do regulaminu na adresie publicznym",
            "https://winnicakielnagora.pl/regulamin.html" in wyslane[1]["tresc"])
    p = plik(nr)
    sprawdz("plik: oplacone, capture, maile_wyslane", p["platnosc"]["status"] == "oplacone"
            and p["platnosc"]["capture"] == "CAP-1" and p["maile_wyslane"] is True)

    w2 = potwierdz(nr, k)
    sprawdz("drugie wywolanie (powiadomienie): bez Saferpay i bez maili",
            w2 == w and atrapa.zadania == [] and wyslane == [])

    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", assert_ok("CAPTURED", liability=False))
    w = potwierdz(nr, k)
    sprawdz("CAPTURED -> oplacone bez Capture",
            w["status"] == "oplacone" and atrapa.ile("Transaction/Capture") == 0)
    sprawdz("brak liability shift: uwaga w mailu winnicy (D6)", "3-D Secure" in wyslane[0]["tresc"])

    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", assert_ok("PENDING"))
    sprawdz("PENDING -> w_toku bez maili", potwierdz(nr, k) == {"status": "w_toku"} and wyslane == [])
    atrapa.ustaw("PaymentPage/Assert", assert_ok("AUTHORIZED"))
    sprawdz("po PENDING kolejny Assert -> oplacone", potwierdz(nr, k)["status"] == "oplacone")

    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", blad_saferpay(402, "TRANSACTION_ABORTED"))
    sprawdz("anulowanie -> nieoplacone bez maili",
            potwierdz(nr, k) == {"status": "nieoplacone"} and wyslane == [])
    sprawdz("nieoplacone jest koncowe: bez Saferpay",
            potwierdz(nr, k) == {"status": "nieoplacone"} and atrapa.zadania == [])

    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", OSError("siec"))
    try:
        potwierdz(nr, k)
        sprawdz("blad sieci przy Assert -> PlatnoscNiepotwierdzona", False)
    except platnosci.PlatnoscNiepotwierdzona:
        sprawdz("blad sieci przy Assert -> PlatnoscNiepotwierdzona",
                plik(nr)["platnosc"]["status"] == "oczekuje")
    atrapa.ustaw("PaymentPage/Assert", assert_ok("AUTHORIZED"))
    sprawdz("po awarii sieci kolejne wywolanie konczy platnosc", potwierdz(nr, k)["status"] == "oplacone")

    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", assert_ok("AUTHORIZED", kwota="100"))
    w = potwierdz(nr, k)
    sprawdz("rozna kwota -> do_sprawdzenia bez Capture",
            w == {"status": "do_sprawdzenia"} and atrapa.ile("Transaction/Capture") == 0)
    sprawdz("rozna kwota: jeden mail, tylko do winnicy",
            len(wyslane) == 1 and wyslane[0]["do"] == "winnica@example.invalid"
            and "DO SPRAWDZENIA" in wyslane[0]["temat"])

    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", assert_ok("AUTHORIZED"))
    atrapa.ustaw("Transaction/Capture", (503, {}))
    try:
        potwierdz(nr, k)
        sprawdz("Capture 503 -> PlatnoscNiepotwierdzona", False)
    except platnosci.PlatnoscNiepotwierdzona:
        sprawdz("Capture 503 -> PlatnoscNiepotwierdzona, transakcja zapamietana",
                plik(nr)["platnosc"]["transakcja"] == "TRX-1")
    atrapa.ustaw("Transaction/Capture", CAPTURE_OK)
    w = potwierdz(nr, k)
    sprawdz("ponowienie po Capture 503: bez drugiego Assert",
            w["status"] == "oplacone" and atrapa.ile("PaymentPage/Assert") == 0)

    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", assert_ok("AUTHORIZED"))
    atrapa.ustaw("Transaction/Capture", blad_saferpay(402, "ACTION_NOT_SUPPORTED"))
    sprawdz("Capture odrzucony -> do_sprawdzenia + mail do winnicy",
            potwierdz(nr, k) == {"status": "do_sprawdzenia"} and len(wyslane) == 1)

    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", assert_ok("AUTHORIZED"))
    atrapa.ustaw("Transaction/Capture", CAPTURE_OK)
    awaria_maila["winnica@example.invalid"] = kontakt.BladWysylki("x")
    sprawdz("blad maila do winnicy: oplacone, maile_wyslane false",
            potwierdz(nr, k)["status"] == "oplacone" and plik(nr)["maile_wyslane"] is False)
    awaria_maila.clear()
    potwierdz(nr, k)
    sprawdz("kolejne wywolanie dosyla maile bez Saferpay",
            len(wyslane) == 2 and atrapa.zadania == [] and plik(nr)["maile_wyslane"] is True)


def test_dysk() -> None:
    nr, k = nowe_zamowienie()
    oryginal = zamowienia_zapis.zapisz

    def awaria(_):
        raise PermissionError("tylko do odczytu")

    zamowienia_zapis.zapisz = awaria
    atrapa.ustaw("PaymentPage/Assert", assert_ok("AUTHORIZED"))
    atrapa.ustaw("Transaction/Capture", CAPTURE_OK)
    try:
        try:
            platnosci.potwierdz(nr, k)
            sprawdz("blad dysku przy potwierdzeniu -> PlatnoscNiepotwierdzona", False)
        except platnosci.PlatnoscNiepotwierdzona:
            sprawdz("blad dysku przy potwierdzeniu -> PlatnoscNiepotwierdzona", True)
        atrapa.ustaw("PaymentPage/Initialize", INIT_OK)
        try:
            zloz_online()
            sprawdz("blad dysku przy zamowieniu -> PlatnoscOnlineNiedostepna", False)
        except zamowienia.PlatnoscOnlineNiedostepna:
            sprawdz("blad dysku przy zamowieniu -> PlatnoscOnlineNiedostepna", True)
    finally:
        zamowienia_zapis.zapisz = oryginal


def test_rownolegle() -> None:
    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", assert_ok("AUTHORIZED"))
    atrapa.ustaw("Transaction/Capture", CAPTURE_OK)
    atrapa.zadania.clear()
    wyslane.clear()
    atrapa.opoznienie = 0.2
    wyniki = []
    watki = [threading.Thread(target=lambda: wyniki.append(platnosci.potwierdz(nr, k)))
             for _ in range(3)]
    for w in watki:
        w.start()
    for w in watki:
        w.join()
    atrapa.opoznienie = 0
    sprawdz("3 rownolegle potwierdzenia: jeden Assert, jeden Capture, jeden komplet maili",
            atrapa.ile("PaymentPage/Assert") == 1 and atrapa.ile("Transaction/Capture") == 1
            and len(wyslane) == 2 and all(w["status"] == "oplacone" for w in wyniki))


def test_dostep() -> None:
    nr, k = nowe_zamowienie()
    for opis, (n, kl) in (("zly klucz", (nr, "x" * 32)), ("brak klucza", (nr, "")),
                          ("nieznany numer", ("WKG-000101-ABCD", k)),
                          ("sciezka zamiast numeru", ("../sprzedawca", k)),
                          ("numer nie string", (123, k))):
        try:
            platnosci.potwierdz(n, kl)
            sprawdz(f"{opis} -> NieZnaleziono", False)
        except platnosci.NieZnaleziono:
            sprawdz(f"{opis} -> NieZnaleziono", True)
    sprawdz("zgadywanie numeru nie tworzy pliku blokady",
            not (zamowienia_zapis.katalog() / ".blokady" / "WKG-000101-ABCD.lock").exists())


def test_http() -> None:
    import wsgi
    klient = wsgi.app.test_client()
    nr, k = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", assert_ok("AUTHORIZED"))
    atrapa.ustaw("Transaction/Capture", CAPTURE_OK)

    r = klient.get("/zdrowie")
    sprawdz("HTTP /zdrowie: platnosci_online true, bez powodu i bez sekretow",
            r.get_json()["platnosci_online"] is True and "platnosci_powod" not in r.get_json()
            and b"tajne-haslo" not in r.data and b"API_123456" not in r.data)
    r = klient.get("/api/zamowienie/opcje")
    sprawdz("HTTP opcje: online true", r.get_json() == {"przelew": False, "online": True})
    r = klient.post("/api/platnosc/potwierdz", json={"nr": nr, "k": "zly"})
    sprawdz("HTTP potwierdz zly klucz -> 404", r.status_code == 404)
    r = klient.post("/api/platnosc/potwierdz", json={"nr": nr, "k": "x" * 2000})
    sprawdz("HTTP potwierdz za duze cialo -> 413", r.status_code == 413)
    r = klient.get(f"/api/platnosc/powiadomienie?nr={nr}&k={k}")
    sprawdz("HTTP powiadomienie -> 200, puste cialo", r.status_code == 200 and r.data == b"")
    r = klient.post("/api/platnosc/potwierdz", json={"nr": nr, "k": k})
    sprawdz("HTTP potwierdz po powiadomieniu -> oplacone, no-store",
            r.status_code == 200 and r.get_json()["status"] == "oplacone"
            and r.headers["Cache-Control"] == "no-store")
    sprawdz("HTTP Assert w powiadomieniu z krotkim timeoutem",
            any(z["timeout"] == wsgi.TIMEOUT_POWIADOMIENIA for z in atrapa.zadania))
    r = klient.get(f"/api/platnosc/powiadomienie?nr={nr}&k=zly")
    sprawdz("HTTP powiadomienie zly klucz -> 404", r.status_code == 404)

    nr2, k2 = nowe_zamowienie()
    atrapa.ustaw("PaymentPage/Assert", OSError("siec"))
    r = klient.get(f"/api/platnosc/powiadomienie?nr={nr2}&k={k2}")
    sprawdz("HTTP powiadomienie przy awarii Saferpay -> 503 (Saferpay ponowi)", r.status_code == 503)
    r = klient.post("/api/platnosc/potwierdz", json={"nr": nr2, "k": k2})
    sprawdz("HTTP potwierdz przy awarii Saferpay -> 503 status blad",
            r.status_code == 503 and r.get_json() == {"status": "blad"})

    # Dostep testowy (?koszyk=test): bez ciasteczka zamowienie odrzucone, zanim cokolwiek powstanie.
    # Bramka sprawdzana przy wlaczonym dostepie testowym, niezaleznie od stanu w repo.
    tylko_test = zamowienia.ZAMOWIENIA_TYLKO_TEST
    zamowienia.ZAMOWIENIA_TYLKO_TEST = True
    klient.delete_cookie(zamowienia.CIASTECZKO_TESTU)
    atrapa.ustaw("PaymentPage/Initialize", INIT_OK)
    atrapa.zadania.clear()
    przed = set(zamowienia_zapis.katalog().glob("*.json"))
    r = klient.post("/api/zamowienie", json=zamowienie())
    sprawdz("HTTP zamowienie bez ciasteczka testu -> 403, bez Saferpay i bez pliku",
            r.status_code == 403 and atrapa.zadania == []
            and set(zamowienia_zapis.katalog().glob("*.json")) == przed)
    klient.set_cookie(zamowienia.CIASTECZKO_TESTU, "zle")
    r = klient.post("/api/zamowienie", json=zamowienie())
    sprawdz("HTTP zamowienie ze zlym ciasteczkiem -> 403", r.status_code == 403)
    klient.set_cookie(zamowienia.CIASTECZKO_TESTU, "test")
    r = klient.post("/api/zamowienie", json=zamowienie())
    sprawdz("HTTP zamowienie z ciasteczkiem testu -> przekierowanie do Saferpay",
            r.status_code == 200 and r.get_json()["przekierowanie"] == INIT_OK[1]["RedirectUrl"])
    zamowienia.ZAMOWIENIA_TYLKO_TEST = False
    klient.delete_cookie(zamowienia.CIASTECZKO_TESTU)
    r = klient.post("/api/zamowienie", json=zamowienie())
    sprawdz("HTTP po starcie (ZAMOWIENIA_TYLKO_TEST = False) bez ciasteczka -> 200",
            r.status_code == 200)
    zamowienia.ZAMOWIENIA_TYLKO_TEST = tylko_test
    klient.set_cookie(zamowienia.CIASTECZKO_TESTU, "test")

    wylacz_saferpay()
    z = klient.get("/zdrowie").get_json()
    sprawdz("HTTP /zdrowie bez Saferpay: platnosci_online false z nazwami zmiennych",
            z["platnosci_online"] is False and "SAFERPAY_CUSTOMER_ID" in z["platnosci_powod"])
    r = klient.post("/api/zamowienie", json=zamowienie())
    sprawdz("HTTP online bez konfiguracji -> 503 z komunikatem",
            r.status_code == 503 and "Płatności online chwilowo nie działają" in r.get_json()["komunikat"])
    wlacz_saferpay()


def main() -> int:
    test_konfiguracja()
    test_inicjacja()
    test_potwierdzanie()
    test_rownolegle()
    test_dysk()
    test_dostep()
    test_http()
    print(f"\n{'Wszystko OK' if not bledy else f'Bledow: {bledy}'}")
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
