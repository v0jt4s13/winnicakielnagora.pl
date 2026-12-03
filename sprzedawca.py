"""Dane sprzedawcy edytowane w panelu (SPEC-012).

Uzywane w mailach i komunikatach zamowien (`zamowienia.py`, `wsgi.py`) oraz podstawiane
do `regulamin.html` i `polityka-prywatnosci.html` przy serwowaniu (`wstaw_do_html`).
Stopka, sekcja Kontakt i JSON-LD strony sa poza zakresem — zostaja statycznym HTML.

Zywy plik lezy poza katalogiem wdrozenia (`SPRZEDAWCA_SCIEZKA`), tak jak cennik;
`data/sprzedawca.json` w repo to wersja startowa. Zapis — `zapisz_bezpiecznie()`
z kontrola wersji (.ai/standards/backend/edycja-wspolbiezna.md).

Importuje tylko biblioteke standardowa i `kontakt` — `zamowienia` importuje ten modul,
nie odwrotnie (bez cyklu).
"""
from __future__ import annotations

import fcntl
import hashlib
import html
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import kontakt

PROJEKT = Path(__file__).resolve().parent
SPRZEDAWCA_W_REPO = PROJEKT / "data" / "sprzedawca.json"
SPRZEDAWCA = Path(os.environ.get("SPRZEDAWCA_SCIEZKA") or SPRZEDAWCA_W_REPO).expanduser()
KOPIA = SPRZEDAWCA.with_suffix(".json.bak")
BLOKADA = SPRZEDAWCA.with_suffix(".json.lock")
# Jak cennik: czyta wlasciciel procesu i grupa (www-data).
PRAWA_PLIKU = 0o640

DOMYSLNE: dict[str, str] = {
    "nazwa": "Winnica Kielna Góra",
    "forma_prawna": "",
    "ulica": "Kielnarowa 303",
    "kod_pocztowy": "36-020",
    "miejscowosc": "Tyczyn",
    "nip": "6790174587",
    "regon": "",
    "krs": "",
    "telefon": "+48 788 058 533",
    "email": "kielnarowa303@gmail.com",
    "numer_konta": "",
}

ETYKIETY: dict[str, str] = {
    "nazwa": "Nazwa",
    "forma_prawna": "Forma prawna",
    "ulica": "Ulica i numer",
    "kod_pocztowy": "Kod pocztowy",
    "miejscowosc": "Miejscowość",
    "nip": "NIP",
    "regon": "REGON",
    "krs": "KRS",
    "telefon": "Telefon",
    "email": "E-mail",
    "numer_konta": "Numer konta",
}

WYMAGANE = ("nazwa", "ulica", "kod_pocztowy", "miejscowosc", "nip", "telefon", "email")

TELEFON_RE = re.compile(r"^[0-9 +()\-]+$")
_KOD_RE = re.compile(r"^\d{2}-\d{3}$")
_WAGI_NIP = (6, 5, 7, 2, 3, 4, 5, 6, 7)


class KonfliktZapisu(Exception):
    """Plik zmienil sie na dysku od wczytania — zapis odrzucony, dysk nietkniety."""

    def __init__(self, aktualna_wersja: str, roznice: list[str]):
        self.aktualna_wersja = aktualna_wersja
        self.roznice = roznice
        super().__init__("Plik zmienil sie od wczytania — ktos inny zapisal wczesniej")


# --- plik --------------------------------------------------------------------

def zapewnij_plik() -> None:
    """Na swiezym serwerze kopiuje wersje startowa z repo na sciezke robocza."""
    if SPRZEDAWCA.exists() or SPRZEDAWCA == SPRZEDAWCA_W_REPO:
        return
    if not SPRZEDAWCA_W_REPO.exists():
        return
    SPRZEDAWCA.parent.mkdir(parents=True, exist_ok=True)
    SPRZEDAWCA.write_bytes(SPRZEDAWCA_W_REPO.read_bytes())
    os.chmod(SPRZEDAWCA, PRAWA_PLIKU)


def wczytaj_surowe() -> dict:
    """Dla panelu: bez awaryjnych wartosci — uszkodzony JSON rzuca JSONDecodeError."""
    zapewnij_plik()
    if not SPRZEDAWCA.exists():
        return dict(DOMYSLNE)
    dane = json.loads(SPRZEDAWCA.read_text(encoding="utf-8"))
    if not isinstance(dane, dict):
        raise json.JSONDecodeError("Oczekiwano obiektu JSON", "", 0)
    return dane


def wczytaj() -> dict[str, str]:
    """Dane do uzycia (maile, dokumenty). Nigdy nie rzuca — przy problemie DOMYSLNE.

    Bez cache: zmiana w panelu dziala od nastepnego zadania.
    """
    try:
        surowe = wczytaj_surowe()
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as blad:
        print(f"sprzedawca: nie mozna odczytac {SPRZEDAWCA}: {blad} — uzywam wartosci domyslnych",
              file=sys.stderr)
        return dict(DOMYSLNE)
    wynik = {}
    for pole, domyslna in DOMYSLNE.items():
        wartosc = surowe.get(pole, "")
        wartosc = wartosc.strip() if isinstance(wartosc, str) else ""
        if not wartosc and pole in WYMAGANE:
            wartosc = domyslna
        wynik[pole] = wartosc
    return wynik


def wersja_pliku() -> str:
    """Odcisk tresci pliku — jak cennik.wersja_pliku (etykieta rownosci, nie kryptografia)."""
    if not SPRZEDAWCA.exists():
        return "brak-pliku"
    return hashlib.sha256(SPRZEDAWCA.read_bytes()).hexdigest()[:16]


def podsumuj_roznice(stare: dict, nowe: dict) -> list[str]:
    """Pola, ktore sie roznia — bez wartosci (takze numeru konta)."""
    return [f"{etykieta}: zmieniony" for pole, etykieta in ETYKIETY.items()
            if (stare or {}).get(pole, "") != (nowe or {}).get(pole, "")]


def zapisz_bezpiecznie(dane: dict, bazowa_wersja: str, bazowe_dane: dict | None = None) -> str:
    """Zapis atomowy z kopia .bak; odrzuca zapis, gdy plik zmienil sie od `bazowa_wersja`.

    `dane` musza byc juz zwalidowane i znormalizowane (`waliduj`).
    """
    BLOKADA.parent.mkdir(parents=True, exist_ok=True)
    with open(BLOKADA, "a") as uchwyt_blokady:
        fcntl.flock(uchwyt_blokady, fcntl.LOCK_EX)
        aktualna = wersja_pliku()
        if bazowa_wersja != aktualna:
            roznice = podsumuj_roznice(bazowe_dane, wczytaj()) if isinstance(bazowe_dane, dict) else []
            raise KonfliktZapisu(aktualna, roznice)
        if SPRZEDAWCA.exists():
            KOPIA.write_bytes(SPRZEDAWCA.read_bytes())
            os.chmod(KOPIA, PRAWA_PLIKU)
        tresc = json.dumps({pole: dane.get(pole, "") for pole in DOMYSLNE},
                           ensure_ascii=False, indent=2) + "\n"
        uchwyt, tymczasowy = tempfile.mkstemp(dir=str(SPRZEDAWCA.parent), suffix=".tmp")
        try:
            with os.fdopen(uchwyt, "w", encoding="utf-8") as plik:
                plik.write(tresc)
            os.chmod(tymczasowy, PRAWA_PLIKU)
            os.replace(tymczasowy, SPRZEDAWCA)
        except BaseException:
            Path(tymczasowy).unlink(missing_ok=True)
            raise
        return wersja_pliku()


# --- walidacja ---------------------------------------------------------------

def nip_poprawny(nip) -> str | None:
    """10 cyfr NIP-u albo None. Dopuszcza prefiks PL, spacje i myslniki."""
    if not isinstance(nip, str):
        return None
    cyfry = re.sub(r"[\s-]", "", nip.strip())
    if cyfry[:2].upper() == "PL":
        cyfry = cyfry[2:]
    if not re.fullmatch(r"\d{10}", cyfry):
        return None
    kontrolna = sum(int(c) * w for c, w in zip(cyfry, _WAGI_NIP)) % 11
    if kontrolna == 10 or kontrolna != int(cyfry[9]):
        return None
    return cyfry


def numer_konta_poprawny(wartosc) -> str | None:
    """Polski IBAN w formacie `PLkk bbbb …` albo None (26 cyfr, mod 97 == 1)."""
    if not isinstance(wartosc, str):
        return None
    reszta = re.sub(r"[\s-]", "", wartosc.strip())
    if reszta[:2].upper() == "PL":
        reszta = reszta[2:]
    if not re.fullmatch(r"\d{26}", reszta):
        return None
    # "PL" → 25 21; dwie pierwsze cyfry (suma kontrolna) na koniec.
    if int(reszta[2:] + "2521" + reszta[:2]) % 97 != 1:
        return None
    pelny = "PL" + reszta
    return " ".join(pelny[i:i + 4] for i in range(0, len(pelny), 4))


def telefon_poprawny(telefon: str) -> bool:
    return bool(TELEFON_RE.fullmatch(telefon)) and sum(c.isdigit() for c in telefon) >= 9


def waliduj(dane) -> tuple[dict[str, str], list[dict]]:
    """(znormalizowane, bledy). Brakujacy klucz = pusty string."""
    if not isinstance(dane, dict):
        return {}, [{"pole": None, "komunikat": "Oczekiwano obiektu JSON"}]

    bledy: list[dict] = []
    wynik: dict[str, str] = {}

    def blad(pole, komunikat):
        bledy.append({"pole": pole, "komunikat": komunikat})

    for klucz in dane:
        if klucz not in DOMYSLNE:
            blad(klucz, "Nieznane pole")

    limity = {"nazwa": 200, "forma_prawna": 200, "ulica": 200, "miejscowosc": 100, "email": 254}

    for pole in DOMYSLNE:
        wartosc = dane.get(pole, "")
        if wartosc is None:
            wartosc = ""
        if not isinstance(wartosc, str):
            blad(pole, "Nieprawidłowa wartość")
            continue
        wartosc = wartosc.strip()
        if "\r" in wartosc or "\n" in wartosc:
            blad(pole, "Niedozwolone znaki")
            continue
        if not wartosc:
            if pole in WYMAGANE:
                blad(pole, "Pole wymagane")
            wynik[pole] = ""
            continue

        if pole == "email":
            if len(wartosc) > limity["email"] or not kontakt._EMAIL_RE.fullmatch(wartosc):
                blad(pole, "Podaj prawidłowy adres e-mail")
                continue
        elif pole in limity and len(wartosc) > limity[pole]:
            blad(pole, f"Za długie (maks. {limity[pole]} znaków)")
            continue
        elif pole == "kod_pocztowy" and not _KOD_RE.fullmatch(wartosc):
            blad(pole, "Kod pocztowy w formacie 00-000")
            continue
        elif pole == "nip":
            wartosc = nip_poprawny(wartosc)
            if not wartosc:
                blad(pole, "Nieprawidłowy NIP")
                continue
        elif pole == "regon":
            wartosc = re.sub(r"\s", "", wartosc)
            if not re.fullmatch(r"\d{9}|\d{14}", wartosc):
                blad(pole, "REGON ma 9 albo 14 cyfr")
                continue
        elif pole == "krs":
            wartosc = re.sub(r"\s", "", wartosc)
            if not re.fullmatch(r"\d{10}", wartosc):
                blad(pole, "KRS ma 10 cyfr")
                continue
        elif pole == "telefon" and not telefon_poprawny(wartosc):
            blad(pole, "Podaj numer telefonu (min. 9 cyfr)")
            continue
        elif pole == "numer_konta":
            wartosc = numer_konta_poprawny(wartosc)
            if not wartosc:
                blad(pole, "Nieprawidłowy numer konta")
                continue
        wynik[pole] = wartosc

    return wynik, bledy


# --- uzycie ------------------------------------------------------------------

def numer_konta() -> str:
    """Numer z panelu; gdy pusty — zapasowo ZAMOWIENIA_NUMER_KONTA (bez walidacji)."""
    return wczytaj()["numer_konta"] or os.environ.get("ZAMOWIENIA_NUMER_KONTA", "").strip()


def adres(d: dict) -> str:
    return f"{d['ulica']}, {d['kod_pocztowy']} {d['miejscowosc']}"


def tekst_sprzedawcy(d: dict) -> str:
    nazwa = f"{d['nazwa']} ({d['forma_prawna']})" if d.get("forma_prawna") else d["nazwa"]
    return f"{nazwa}, {adres(d)}, NIP {d['nip']}, tel. {d['telefon']}, {d['email']}"


_ZNACZNIK_RE = re.compile(
    r'<(span|a) data-sprzedawca="([a-z_]+)"([^>]*)>(.*?)</\1>', re.DOTALL)
_HREF_RE = re.compile(r'href="[^"]*"')


def wstaw_do_html(tresc: str, d: dict) -> str:
    """Podmienia tresc znacznikow `data-sprzedawca` na dane z panelu (SPEC-012, sekcja 6).

    Pusta wartosc albo nieznane pole — element bez zmian (zostaje tresc domyslna z HTML).
    """
    def podmien(m: re.Match) -> str:
        tag, pole, atrybuty, _ = m.groups()
        wartosc = adres(d) if pole == "adres" else d.get(pole, "")
        if not isinstance(wartosc, str) or not wartosc:
            return m.group(0)
        if tag == "a" and pole == "email":
            atrybuty = _HREF_RE.sub(f'href="mailto:{html.escape(wartosc, quote=True)}"', atrybuty)
        return f'<{tag} data-sprzedawca="{pole}"{atrybuty}>{html.escape(wartosc)}</{tag}>'

    return _ZNACZNIK_RE.sub(podmien, tresc)


# --- obsluga panelu (wspolna dla wsgi.py i tools/panel/serwer.py) -------------

def obsluz_wczytaj() -> tuple[int, dict]:
    """GET api/sprzedawca-wczytaj → (kod HTTP, cialo) — SPEC-012, sekcja 5.1."""
    try:
        surowe = wczytaj_surowe()
    except json.JSONDecodeError as blad:
        return 500, {"ok": False, "komunikat": f"sprzedawca.json ma błąd składni: {blad}"}
    except OSError as blad:
        return 500, {"ok": False, "komunikat": f"Nie udało się odczytać {SPRZEDAWCA}: {blad}"}
    dane = {pole: (surowe.get(pole) if isinstance(surowe.get(pole), str) else domyslna)
            for pole, domyslna in DOMYSLNE.items()}
    return 200, {"dane": dane, "wersja": wersja_pliku()}


def obsluz_zapisz(zadanie) -> tuple[int, dict]:
    """POST api/sprzedawca-zapisz {wersja, bazowe_dane, dane} → (kod HTTP, cialo)."""
    if not isinstance(zadanie, dict) or not isinstance(zadanie.get("dane"), dict):
        return 400, {"ok": False, "komunikat": "Nieczytelne żądanie"}
    dane, bledy = waliduj(zadanie["dane"])
    if bledy:
        return 400, {"ok": False, "bledy": bledy}
    try:
        nowa = zapisz_bezpiecznie(dane, str(zadanie.get("wersja", "")), zadanie.get("bazowe_dane"))
    except KonfliktZapisu as konflikt:
        return 409, {"ok": False, "konflikt": True,
                     "komunikat": "Ktoś inny zapisał dane sprzedawcy, odkąd je wczytano. "
                                  "Twoje zmiany NIE zostały zapisane.",
                     "roznice": konflikt.roznice}
    except OSError as blad:
        return 500, {"ok": False, "komunikat": f"Nie udało się zapisać do {SPRZEDAWCA}: {blad}."}
    return 200, {"ok": True, "wersja": nowa, "dane": dane}
