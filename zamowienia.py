"""Zamowienia z odbiorem osobistym (SPEC-011, etap 1; platnosc online — SPEC-014).

Zamowienie platne przy odbiorze lub przelewem zyje wylacznie w dwoch mailach (do winnicy
i do klienta) — nic nie jest zapisywane na dysku. Zamowienie z platnoscia `online` jest
zapisywane (`zamowienia_zapis`, GUARDRAILS wyjatek #4), a maile wychodza dopiero po
potwierdzeniu platnosci (`platnosci.potwierdz`). Ceny, rabaty i VAT liczymy z zywego cennika (`cennik.wczytaj()`);
z zadania przegladarki bierzemy tylko `id` i `ilosc` pozycji.

`wsgi.py` jedynie czyta JSON, wola `zloz()` i mapuje wyjatki na kody HTTP
(.ai/GUARDRAILS.md, granica #3).
"""
from __future__ import annotations

import os
import re
import secrets
import threading
import time
from collections import deque
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

import cennik
import kontakt
import saferpay
import sprzedawca
import zamowienia_zapis

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    try:
        STREFA = ZoneInfo("Europe/Warsaw")
    except ZoneInfoNotFoundError:  # system bez bazy stref — czas lokalny serwera
        STREFA = None
except ImportError:  # pragma: no cover
    STREFA = None

# Dane sprzedawcy (nazwa, adres, NIP, telefon, numer konta) edytuje Wlasciciel w panelu —
# czytane przy kazdym zamowieniu z `sprzedawca.wczytaj()` (SPEC-012).

MAX_POZYCJI = 20
MAX_ILOSC = 99
LIMIT_NA_IP = 5
LIMIT_LACZNY = 30
OKNO_LIMITU = 600  # sekund

PLATNOSCI = {
    "przelew": "przelew przed odbiorem",
    "gotowka": "gotówka przy odbiorze",
    "blik": "BLIK przy odbiorze",
    "karta": "karta płatnicza przy odbiorze",
    "online": "zapłacone online (Saferpay)",
}
# Zdanie w mailu do klienta dla platnosci na miejscu (wszystko poza przelewem).
PLATNOSCI_PRZY_ODBIORZE = {
    "gotowka": "Płatność gotówką przy odbiorze.",
    "blik": "Płatność BLIK-iem przy odbiorze.",
    "karta": "Płatność kartą płatniczą przy odbiorze.",
}
ZGODY = ("pelnoletnosc", "regulamin", "dane")

ETYKIETY = {
    "klient.imie": "Imię i nazwisko",
    "klient.email": "E-mail",
    "klient.telefon": "Telefon",
    "termin": "Preferowany termin odbioru",
    "faktura.nip": "NIP",
    "faktura.nazwa": "Nazwa (faktura)",
    "faktura.adres": "Ulica i numer (faktura)",
    "faktura.kod_pocztowy": "Kod pocztowy (faktura)",
    "faktura.miejscowosc": "Miejscowość (faktura)",
    "uwagi": "Uwagi",
}

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_KOD_POCZTOWY_RE = re.compile(r"^\d{2}-\d{3}$")
GROSZ = Decimal("0.01")


# --- wyjatki -----------------------------------------------------------------

class NiepoprawneZamowienie(ValueError):
    """Dane zamowienia nie spelniaja kontraktu (400)."""

    def __init__(self, komunikat: str, pole: str | None = None,
                 pozycje_niedostepne: list[dict] | None = None):
        super().__init__(komunikat)
        self.komunikat = komunikat
        self.pole = pole
        self.pozycje_niedostepne = pozycje_niedostepne


class PrzekroczonyLimit(RuntimeError):
    """Za duzo zamowien w oknie czasu (429)."""


class PrzelewNiedostepny(RuntimeError):
    """Wybrano przelew, a nie ustawiono ZAMOWIENIA_NUMER_KONTA (503)."""


class PlatnoscOnlineNiedostepna(RuntimeError):
    """Wybrano `online`, a Saferpay nie jest skonfigurowany albo odrzucil Initialize (503)."""


# --- konfiguracja ------------------------------------------------------------

# Dostep testowy (decyzja 2026-12-08): zamowienia (takze online, SPEC-014) przyjmujemy tylko
# od przegladarki z ciasteczkiem sesyjnym ustawianym przez `?koszyk=test` (main.js,
# KOSZYK_TYLKO_TEST). Proste ukrycie przed startem, nie uwierzytelnienie. Start sprzedazy:
# False tutaj i KOSZYK_TYLKO_TEST = false w main.js (zawsze razem). Potwierdzanie platnosci
# (/api/platnosc/*) celowo NIE jest tym objete — powiadomienie Saferpay nie ma ciasteczek.
ZAMOWIENIA_TYLKO_TEST = False
CIASTECZKO_TESTU = "winnica-koszyk-test"


def dostep_dozwolony(ciasteczko: str | None) -> bool:
    return not ZAMOWIENIA_TYLKO_TEST or ciasteczko == "test"


def numer_konta() -> str:
    """Numer z panelu; zapasowo ZAMOWIENIA_NUMER_KONTA (SPEC-012)."""
    return sprzedawca.numer_konta()


def odbiorca_zamowien() -> str:
    return os.environ.get("ZAMOWIENIA_DO", "").strip() or kontakt.odbiorca()


def adres_publiczny() -> str:
    """Bezwzgledny adres witryny dla Saferpay (D5), bez ukosnika na koncu."""
    return os.environ.get("PLATNOSCI_ADRES_PUBLICZNY", "").strip().rstrip("/")


def powod_braku_online() -> str | None:
    """Dlaczego opcja `online` jest ukryta — None, gdy wszystko gotowe. Do /zdrowie.

    Same nazwy zmiennych i opis problemu, nigdy wartosci (sekrety, STOP #1).
    """
    adres = adres_publiczny()
    if not adres:
        return "brak PLATNOSCI_ADRES_PUBLICZNY"
    if not adres.startswith("https://"):
        return "PLATNOSCI_ADRES_PUBLICZNY musi zaczynac sie od https://"
    try:
        saferpay.konfiguracja()
    except saferpay.BrakKonfiguracji as blad:
        return str(blad)
    if not zamowienia_zapis.dostepny():
        return f"katalog zamowien niezapisywalny: {zamowienia_zapis.katalog()}"
    return None


def online_dostepne() -> bool:
    return powod_braku_online() is None


def adresy_platnosci(nr: str, klucz: str) -> tuple[str, str]:
    """(ReturnUrl, SuccessNotifyUrl). Saferpay nie przesyla zadnych danych na te adresy —
    zamowienie rozpoznajemy po wlasnych parametrach `nr` i `k` (SPEC-014, 3.1)."""
    zapytanie = f"nr={nr}&k={klucz}"
    adres = adres_publiczny()
    return (f"{adres}/platnosc.html?{zapytanie}",
            f"{adres}/api/platnosc/powiadomienie?{zapytanie}")


def opcje() -> dict:
    return {"przelew": bool(numer_konta()), "online": online_dostepne()}


# --- walidacja ---------------------------------------------------------------

def _blad_tekstu(pole: str, komunikat: str) -> NiepoprawneZamowienie:
    return NiepoprawneZamowienie(komunikat.format(etykieta=ETYKIETY.get(pole, pole)), pole)


def _tekst(wartosc, pole: str, limit: int, wymagane: bool = True,
           jednowierszowe: bool = True) -> str:
    if wartosc is None:
        wartosc = ""
    if not isinstance(wartosc, str):
        raise _blad_tekstu(pole, "Uzupełnij pole: {etykieta}.")
    wartosc = wartosc.strip()
    if wymagane and not wartosc:
        raise _blad_tekstu(pole, "Uzupełnij pole: {etykieta}.")
    if len(wartosc) > limit:
        raise NiepoprawneZamowienie(
            f"Pole {ETYKIETY.get(pole, pole)} jest za długie (maks. {limit} znaków).", pole)
    if jednowierszowe and ("\r" in wartosc or "\n" in wartosc):
        raise _blad_tekstu(pole, "Pole {etykieta} zawiera niedozwolone znaki.")
    return wartosc.replace("\r\n", "\n").replace("\r", "\n")


# Walidatory wspolne z danymi sprzedawcy mieszkaja w sprzedawca.py (bez cyklu importow).
nip_poprawny = sprzedawca.nip_poprawny


def _pozycje(surowe) -> dict[str, int]:
    blad = NiepoprawneZamowienie("Nieprawidłowa zawartość koszyka.", "pozycje")
    if not isinstance(surowe, list) or not 1 <= len(surowe) <= MAX_POZYCJI:
        raise blad
    wynik: dict[str, int] = {}
    for pozycja in surowe:
        if not isinstance(pozycja, dict):
            raise blad
        ident, ilosc = pozycja.get("id"), pozycja.get("ilosc")
        if not isinstance(ident, str) or not ident:
            raise blad
        if not isinstance(ilosc, int) or isinstance(ilosc, bool) or not 1 <= ilosc <= MAX_ILOSC:
            raise blad
        wynik[ident] = wynik.get(ident, 0) + ilosc
        if wynik[ident] > MAX_ILOSC:
            raise blad
    return wynik


def waliduj(dane) -> dict:
    """Zwraca znormalizowane zamowienie albo rzuca NiepoprawneZamowienie / SpamRequest."""
    if not isinstance(dane, dict):
        raise NiepoprawneZamowienie("Nieczytelne zamówienie.")
    if dane.get("website", ""):
        raise kontakt.SpamRequest("Odrzucono zamowienie")

    pozycje = _pozycje(dane.get("pozycje"))

    klient = dane.get("klient")
    if not isinstance(klient, dict):
        klient = {}
    imie = _tekst(klient.get("imie"), "klient.imie", 120)
    email = _tekst(klient.get("email"), "klient.email", 254)
    if not _EMAIL_RE.fullmatch(email):
        raise NiepoprawneZamowienie("Podaj prawidłowy adres e-mail.", "klient.email")
    telefon = _tekst(klient.get("telefon"), "klient.telefon", 40)
    if not sprzedawca.telefon_poprawny(telefon):
        raise NiepoprawneZamowienie("Podaj numer telefonu (min. 9 cyfr).", "klient.telefon")

    termin = _tekst(dane.get("termin"), "termin", 200, wymagane=False)

    platnosc = dane.get("platnosc")
    if platnosc not in PLATNOSCI:
        raise NiepoprawneZamowienie("Wybierz sposób płatności.", "platnosc")

    faktura = dane.get("faktura")
    if faktura is not None:
        if not isinstance(faktura, dict):
            raise NiepoprawneZamowienie("Nieprawidłowy NIP.", "faktura.nip")
        nip = nip_poprawny(_tekst(faktura.get("nip"), "faktura.nip", 20))
        if not nip:
            raise NiepoprawneZamowienie("Nieprawidłowy NIP.", "faktura.nip")
        faktura = {
            "nip": nip,
            "nazwa": _tekst(faktura.get("nazwa"), "faktura.nazwa", 200),
            "adres": _tekst(faktura.get("adres"), "faktura.adres", 300),
            "kod_pocztowy": _tekst(faktura.get("kod_pocztowy"), "faktura.kod_pocztowy", 6),
            "miejscowosc": _tekst(faktura.get("miejscowosc"), "faktura.miejscowosc", 100),
        }
        if not _KOD_POCZTOWY_RE.fullmatch(faktura["kod_pocztowy"]):
            raise NiepoprawneZamowienie("Kod pocztowy w formacie 00-000.", "faktura.kod_pocztowy")

    uwagi = _tekst(dane.get("uwagi"), "uwagi", 1000, wymagane=False, jednowierszowe=False)

    zgody = dane.get("zgody")
    if not isinstance(zgody, dict):
        zgody = {}
    for zgoda in ZGODY:
        if zgody.get(zgoda) is not True:
            raise NiepoprawneZamowienie("Zaznacz wymagane zgody.", f"zgody.{zgoda}")

    return {
        "pozycje": pozycje,
        "klient": {"imie": imie, "email": email, "telefon": telefon},
        "termin": termin,
        "platnosc": platnosc,
        "faktura": faktura,
        "uwagi": uwagi,
    }


# --- ceny --------------------------------------------------------------------

def _dec(wartosc) -> Decimal:
    return Decimal(str(wartosc))


def zaokraglij(kwota: Decimal) -> Decimal:
    """Do grosza, polowa w gore — jak Produkty.zaokraglij w assets/js/produkty.js."""
    return kwota.quantize(GROSZ, rounding=ROUND_HALF_UP)


def cena_do_zaplaty(wino: dict) -> Decimal:
    """Jak Produkty.policzCeny().brutto: rabat zaokraglany do grosza."""
    bazowa = _dec(wino.get("cena_brutto", 0))
    rabat = _dec(wino.get("rabat_procent", 0))
    if rabat > 0:
        return (bazowa * (100 - rabat)).quantize(Decimal("1"), rounding=ROUND_HALF_UP) / 100
    return zaokraglij(bazowa)


def stawka_pozycji(wino: dict, dane_cennika: dict) -> Decimal:
    return _dec(wino.get("stawka_vat", dane_cennika.get("stawka_vat", 0)))


def podsumuj(pozycje: list[dict]) -> tuple[Decimal, Decimal]:
    """(suma, vat) wg SPEC-011 sekcja 4 — VAT od sumy brutto kazdej stawki osobno."""
    wg_stawki: dict[Decimal, Decimal] = {}
    suma = Decimal("0")
    for p in pozycje:
        suma += p["wartosc"]
        wg_stawki[p["stawka"]] = wg_stawki.get(p["stawka"], Decimal("0")) + p["wartosc"]
    vat = sum((zaokraglij(b - b / (1 + s)) for s, b in wg_stawki.items()), Decimal("0"))
    return zaokraglij(suma), zaokraglij(vat)


def przelicz(pozycje: dict[str, int], dane_cennika: dict) -> dict:
    """Pozycje zamowienia z cenami z cennika. Rzuca NiepoprawneZamowienie, gdy ktorakolwiek
    pozycja nie istnieje, jest niedostepna albo nie ma `sprzedaz_online`."""
    wg_id = {w.get("id"): w for w in dane_cennika.get("wina", []) if isinstance(w, dict)}
    niedostepne, linie = [], []
    for ident, ilosc in pozycje.items():
        wino = wg_id.get(ident)
        if (wino is None or wino.get("dostepne") is False
                or wino.get("sprzedaz_online") is not True):
            niedostepne.append({"id": ident, "nazwa": (wino or {}).get("nazwa", ident)})
            continue
        cena = cena_do_zaplaty(wino)
        linie.append({
            "id": ident,
            "nazwa": wino.get("nazwa", ident),
            "pojemnosc_ml": wino.get("pojemnosc_ml"),
            "cena": cena,
            "ilosc": ilosc,
            "wartosc": zaokraglij(cena * ilosc),
            "stawka": stawka_pozycji(wino, dane_cennika),
        })
    if niedostepne:
        raise NiepoprawneZamowienie(
            "Niektóre produkty nie są już dostępne i zostały usunięte z koszyka: "
            + ", ".join(p["nazwa"] for p in niedostepne) + ".",
            pozycje_niedostepne=niedostepne)
    suma, vat = podsumuj(linie)
    return {"linie": linie, "suma": suma, "vat": vat}


# --- numer, limit, IP ---------------------------------------------------------

def teraz_lokalnie() -> datetime:
    return datetime.now(STREFA) if STREFA else datetime.now()


def numer(chwila: datetime | None = None) -> str:
    chwila = chwila or teraz_lokalnie()
    return f"WKG-{chwila:%y%m%d}-{secrets.token_hex(2).upper()}"


def ip_klienta(remote_addr: str | None, x_forwarded_for: str | None) -> str:
    """Za nginx (gunicorn na loopbacku) prawdziwy adres to OSTATNI wpis X-Forwarded-For —
    ten dopisuje nasz nginx; wczesniejsze moze podac sam klient."""
    adres = remote_addr or ""
    if adres in ("127.0.0.1", "::1") and x_forwarded_for:
        ostatni = x_forwarded_for.split(",")[-1].strip()
        if ostatni:
            return ostatni
    return adres or "?"


class Limit:
    """Okno przesuwne w pamieci procesu — bez zapisu na dysk (SPEC-011, sekcja 3)."""

    def __init__(self, na_ip: int = LIMIT_NA_IP, lacznie: int = LIMIT_LACZNY,
                 okno: int = OKNO_LIMITU):
        self.na_ip, self.lacznie, self.okno = na_ip, lacznie, okno
        self._wszystkie: deque[float] = deque()
        self._wg_ip: dict[str, deque[float]] = {}
        self._zamek = threading.Lock()

    def _przytnij(self, kolejka: deque, teraz: float) -> None:
        while kolejka and kolejka[0] <= teraz - self.okno:
            kolejka.popleft()

    def sprawdz(self, ip: str, teraz: float | None = None) -> None:
        teraz = time.time() if teraz is None else teraz
        with self._zamek:
            self._przytnij(self._wszystkie, teraz)
            kolejka = self._wg_ip.get(ip, deque())
            self._przytnij(kolejka, teraz)
            if len(kolejka) >= self.na_ip or len(self._wszystkie) >= self.lacznie:
                raise PrzekroczonyLimit("Za duzo zamowien")

    def zarejestruj(self, ip: str, teraz: float | None = None) -> None:
        teraz = time.time() if teraz is None else teraz
        with self._zamek:
            self._wszystkie.append(teraz)
            self._wg_ip.setdefault(ip, deque()).append(teraz)
            # sprzatanie adresow bez wpisow w oknie, zeby slownik nie rosl bez konca
            for klucz in [k for k, q in self._wg_ip.items() if not q or q[-1] <= teraz - self.okno]:
                del self._wg_ip[klucz]


LIMIT = Limit()


# --- tresci maili ------------------------------------------------------------

def kwota(wartosc: Decimal) -> str:
    return f"{zaokraglij(wartosc):.2f}".replace(".", ",")


def stawka_tekst(stawka: Decimal) -> str:
    return format((stawka * 100).normalize(), "f").replace(".", ",")


def pojemnosc_tekst(ml) -> str:
    if not isinstance(ml, (int, float)) or isinstance(ml, bool) or ml <= 0:
        return ""
    if ml >= 1000:
        litry = format((_dec(ml) / 1000).normalize(), "f").replace(".", ",")
        return f"{litry} l"
    return f"{int(ml)} ml"


def _linie_tekst(z: dict) -> str:
    wiersze = []
    for p in z["linie"]:
        poj = pojemnosc_tekst(p["pojemnosc_ml"])
        nazwa = f"{p['nazwa']} ({poj})" if poj else p["nazwa"]
        wiersze.append(f"{p['ilosc']} × {nazwa}   {kwota(p['cena'])} zł   "
                       f"{kwota(p['wartosc'])} zł   (VAT {stawka_tekst(p['stawka'])}%)")
    wiersze.append(f"Razem brutto: {kwota(z['suma'])} zł, w tym VAT: {kwota(z['vat'])} zł")
    return "\n".join(wiersze)


def platnosc_online_tekst(oplata: dict) -> str:
    """Opis platnosci online do maila winnicy: metoda, kwota, transakcja, 3-D Secure (D6)."""
    tekst = (f"OPŁACONE ONLINE — {oplata.get('metoda') or 'Saferpay'}, "
             f"transakcja Saferpay {oplata.get('transakcja') or '?'}")
    if oplata.get("liability_shift") is False:
        tekst += ("\nUwaga: płatność kartą bez przesunięcia odpowiedzialności (3-D Secure) — "
                  "przyjęta zgodnie z decyzją Właściciela.")
    return tekst


def tresc_winnica(zam: dict, z: dict, nr: str, chwila: datetime,
                  oplata: dict | None = None) -> tuple[str, str]:
    k = zam["klient"]
    faktura = zam["faktura"]
    faktura_tekst = (f"TAK — NIP {faktura['nip']}, {faktura['nazwa']}, {faktura['adres']}, "
                     f"{faktura['kod_pocztowy']} {faktura['miejscowosc']}"
                     if faktura else "NIE")
    temat = f"Nowe zamówienie {nr} — {kwota(z['suma'])} zł"
    platnosc = PLATNOSCI[zam["platnosc"]]
    if oplata is not None:
        temat = f"Nowe zamówienie {nr} — OPŁACONE ONLINE — {kwota(z['suma'])} zł"
        platnosc = platnosc_online_tekst(oplata)
    tresc = (
        f"Zamówienie {nr} ({chwila:%Y-%m-%d %H:%M}, Europe/Warsaw)\n\n"
        f"Klient: {k['imie']}\n"
        f"E-mail: {k['email']}\n"
        f"Telefon: {k['telefon']}\n"
        f"Płatność: {platnosc}\n"
        f"Preferowany termin odbioru: {zam['termin'] or '(nie podano)'}\n"
        f"Faktura: {faktura_tekst}\n"
        f"Uwagi: {zam['uwagi'] or '(brak)'}\n\n"
        f"{_linie_tekst(z)}\n\n"
        "Potwierdź zamówienie i termin odbioru klientowi w ciągu 48 godzin.\n"
    )
    return temat, tresc


def tresc_klient(zam: dict, z: dict, nr: str, adres_strony: str,
                 oplata: dict | None = None) -> tuple[str, str]:
    """Z danych klienta wstawiamy tylko imie (obciete) — formularz nie moze sluzyc do
    wysylania wlasnych tresci na cudze adresy (SPEC-011, sekcja 5.4)."""
    imie = zam["klient"]["imie"][:60]
    d = sprzedawca.wczytaj()
    if zam["platnosc"] == "przelew":
        platnosc = (
            "Prosimy o przelew przed odbiorem:\n"
            f"odbiorca: {d['nazwa']}, nr konta: {numer_konta()}\n"
            f"kwota: {kwota(z['suma'])} zł, tytuł: Zamówienie {nr}\n"
            "Towar wydamy po zaksięgowaniu wpłaty."
        )
    elif oplata is not None:
        platnosc = (f"Płatność online została przyjęta ({oplata.get('metoda') or 'Saferpay'}, "
                    f"{kwota(z['suma'])} zł).")
    else:
        platnosc = PLATNOSCI_PRZY_ODBIORZE[zam["platnosc"]]
    temat = f"{d['nazwa']} — zamówienie {nr}"
    tresc = (
        f"Dzień dobry {imie},\n\n"
        f"dziękujemy za zamówienie {nr}.\n\n"
        f"{_linie_tekst(z)}\n\n"
        f"Odbiór osobisty w winnicy: {sprzedawca.adres(d)}.\n"
        "Potwierdzimy zamówienie i uzgodnimy termin odbioru w ciągu 48 godzin.\n\n"
        f"{platnosc}\n\n"
        "Przy odbiorze poprosimy o dokument potwierdzający pełnoletność.\n"
        f"Regulamin: {adres_strony}regulamin.html\n\n"
        f"{sprzedawca.tekst_sprzedawcy(d)}\n"
    )
    return temat, tresc


# --- calosc ------------------------------------------------------------------

def wyslij_maile(zam: dict, z: dict, nr: str, chwila: datetime, adres_strony: str,
                 oplata: dict | None = None) -> str | None:
    """Mail do winnicy (blad → wyjatek) i do klienta (blad → zwracane ostrzezenie).

    Wspolne dla zamowien platnych przy odbiorze (`zloz`) i oplaconych online
    (`platnosci.potwierdz`, z `oplata`).
    """
    adres_winnicy = odbiorca_zamowien()
    temat, tresc = tresc_winnica(zam, z, nr, chwila, oplata)
    kontakt.wyslij_wiadomosc(adres_winnicy, temat, tresc, reply_to=zam["klient"]["email"])
    temat, tresc = tresc_klient(zam, z, nr, adres_strony, oplata)
    try:
        kontakt.wyslij_wiadomosc(zam["klient"]["email"], temat, tresc, reply_to=adres_winnicy)
    except (kontakt.BladWysylki, kontakt.BrakKonfiguracji):
        return (f"Zamówienie {nr} dotarło do nas, ale nie udało się wysłać potwierdzenia na Twój "
                "adres. Zapisz numer — odezwiemy się w ciągu 48 godzin.")
    return None


# --- zapis rozliczenia (platnosc online) -----------------------------------------

def rozliczenie_do_zapisu(z: dict) -> dict:
    """Decimal → tekst, zeby rozliczenie przetrwalo JSON bez utraty groszy."""
    return {
        "linie": [{**p, "cena": str(p["cena"]), "wartosc": str(p["wartosc"]),
                   "stawka": str(p["stawka"])} for p in z["linie"]],
        "suma": str(z["suma"]),
        "vat": str(z["vat"]),
        "kwota_gr": saferpay.kwota_w_groszach(z["suma"]),
        "waluta": saferpay.WALUTA,
    }


def rozliczenie_z_zapisu(r: dict) -> dict:
    return {
        "linie": [{**p, "cena": _dec(p["cena"]), "wartosc": _dec(p["wartosc"]),
                   "stawka": _dec(p["stawka"])} for p in r["linie"]],
        "suma": _dec(r["suma"]),
        "vat": _dec(r["vat"]),
    }


def _rozpocznij_platnosc(zam: dict, z: dict, chwila: datetime) -> dict:
    """Zapis zamowienia + `PaymentPage/Initialize`. Maile wyjda po potwierdzeniu platnosci.

    Blad dysku → PlatnoscOnlineNiedostepna (503), tak jak awaria Saferpay."""
    try:
        return _rozpocznij_platnosc_na_dysku(zam, z, chwila)
    except OSError as blad:
        raise PlatnoscOnlineNiedostepna(f"Zapis zamowienia: {type(blad).__name__}") from blad


def _rozpocznij_platnosc_na_dysku(zam: dict, z: dict, chwila: datetime) -> dict:
    zapis = zamowienia_zapis.utworz({
        "utworzone": chwila.isoformat(timespec="seconds"),
        "zamowienie": zam,
        "rozliczenie": rozliczenie_do_zapisu(z),
        "platnosc": {"status": "oczekuje", "token": None, "wygasa": None, "transakcja": None,
                     "capture": None, "metoda": None, "liability_shift": None,
                     "historia": []},
        "maile_wyslane": False,
    }, lambda: numer(chwila))
    nr, klucz = zapis["numer"], zapis["klucz"]
    powrot, powiadomienie = adresy_platnosci(nr, klucz)
    d = sprzedawca.wczytaj()
    with zamowienia_zapis.blokada(nr, klucz) as stan:
        p = stan["platnosc"]
        try:
            wynik = saferpay.inicjuj(nr, stan["rozliczenie"]["kwota_gr"],
                                     f"{d['nazwa']} — zamówienie {nr}", powrot, powiadomienie)
        except (saferpay.BladSaferpay, saferpay.BrakKonfiguracji) as blad:
            p["status"] = "nieoplacone"
            p["historia"].append({"czas": teraz_lokalnie().isoformat(timespec="seconds"),
                                  "zdarzenie": "blad_inicjacji",
                                  "blad": getattr(blad, "nazwa", "BRAK_KONFIGURACJI")})
            zamowienia_zapis.zapisz(stan)
            raise PlatnoscOnlineNiedostepna(str(blad)) from blad
        p["token"], p["wygasa"] = wynik["token"], wynik["wygasa"]
        p["historia"].append({"czas": teraz_lokalnie().isoformat(timespec="seconds"),
                              "zdarzenie": "inicjacja"})
        zamowienia_zapis.zapisz(stan)
    return {"ok": True, "numer": nr, "suma": float(z["suma"]), "vat": float(z["vat"]),
            "platnosc": "online", "przekierowanie": wynik["przekierowanie"]}


def zloz(dane, ip: str, adres_strony: str, limit: Limit = LIMIT) -> dict:
    """Przyjmuje zamowienie. Kolejnosc wg SPEC-011 5.2: wyzwanie → walidacja → limit →
    przeliczenie → mail do winnicy → mail do klienta.

    Dla `platnosc: "online"` (SPEC-014) zamiast maili: zapis zamowienia → Initialize →
    `przekierowanie` na strone platnosci Saferpay.

    Rzuca: kontakt.NiepoprawneWyzwanie, kontakt.SpamRequest, NiepoprawneZamowienie,
    PrzekroczonyLimit, PrzelewNiedostepny, PlatnoscOnlineNiedostepna,
    kontakt.BrakKonfiguracji, kontakt.BladWysylki (tylko dla maila do winnicy).
    Blad maila do klienta → klucz `ostrzezenie` w wyniku.
    """
    if not isinstance(dane, dict):
        raise NiepoprawneZamowienie("Nieczytelne zamówienie.")
    kontakt.sprawdz_wyzwanie(dane.get("challenge_token"), dane.get("selected_icon"))
    zam = waliduj(dane)
    if zam["platnosc"] == "przelew" and not numer_konta():
        raise PrzelewNiedostepny("Brak ZAMOWIENIA_NUMER_KONTA")
    if zam["platnosc"] == "online" and not online_dostepne():
        raise PlatnoscOnlineNiedostepna("Brak konfiguracji Saferpay lub katalogu zamowien")
    limit.sprawdz(ip)
    z = przelicz(zam["pozycje"], cennik.wczytaj())

    chwila = teraz_lokalnie()
    if zam["platnosc"] == "online":
        wynik = _rozpocznij_platnosc(zam, z, chwila)
        limit.zarejestruj(ip)
        return wynik

    nr = numer(chwila)
    wynik = {"ok": True, "numer": nr, "suma": float(z["suma"]), "vat": float(z["vat"]),
             "platnosc": zam["platnosc"]}
    ostrzezenie = wyslij_maile(zam, z, nr, chwila, adres_strony)
    limit.zarejestruj(ip)
    if ostrzezenie:
        wynik["ostrzezenie"] = ostrzezenie
    return wynik
