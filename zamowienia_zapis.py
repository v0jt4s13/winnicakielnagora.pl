"""Pliki zamowien oplacanych online — SPEC-014, GUARDRAILS wyjatek #4.

Jeden plik JSON na zamowienie: `<ZAMOWIENIA_SCIEZKA>/WKG-RRMMDD-XXXX.json`. Na produkcji
katalog lezy POZA katalogiem wdrozenia (wzor CENNIK_SCIEZKA); lokalnie `data/zamowienia/`
(caly `data/` jest w .gitignore). Pliki zawieraja dane osobowe — nigdy do repo, nigdy
przez HTTP; retencja 5 lat od konca roku, usuwanie reczne (D7).

Modul nie zna Saferpay ani maili — tylko pliki:
  * `utworz()`    — nowy plik z unikalnym numerem (wylacznosc przez os.link),
  * `blokada()`   — odczyt pod `flock`, zeby powrot klienta i powiadomienie Saferpay
                    nie przetworzyly tej samej platnosci dwa razy,
  * `zapisz()`    — zapis atomowy (mkstemp + os.replace), wolany pod blokada.
"""
from __future__ import annotations

import fcntl
import hmac
import json
import os
import re
import secrets
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator

PROJEKT = Path(__file__).resolve().parent
PRAWA_PLIKU = 0o600
PRAWA_KATALOGU = 0o700
NUMER_RE = re.compile(r"^WKG-\d{6}-[0-9A-F]{4}$")
PROB_NUMERU = 5


class NieZnaleziono(LookupError):
    """Nieznany numer albo zly klucz — dla wolajacego to samo (404)."""


def katalog() -> Path:
    """Czytany przy kazdym wywolaniu, zeby testy mogly podmienic ZAMOWIENIA_SCIEZKA."""
    return Path(os.environ.get("ZAMOWIENIA_SCIEZKA") or (PROJEKT / "data" / "zamowienia")).expanduser()


def _zapewnij_katalog() -> Path:
    kat = katalog()
    (kat / ".blokady").mkdir(parents=True, exist_ok=True, mode=PRAWA_KATALOGU)
    os.chmod(kat, PRAWA_KATALOGU)
    return kat


def dostepny() -> bool:
    """Czy da sie zapisywac zamowienia (warunek opcji `online`)."""
    try:
        kat = _zapewnij_katalog()
    except OSError:
        return False
    return os.access(kat, os.W_OK | os.X_OK)


def _sciezka(numer: str) -> Path:
    if not isinstance(numer, str) or not NUMER_RE.match(numer):
        raise NieZnaleziono(numer)
    return katalog() / f"{numer}.json"


def _do_pliku_tymczasowego(kat: Path, dane: dict) -> str:
    uchwyt, tymczasowy = tempfile.mkstemp(dir=str(kat), suffix=".tmp")
    try:
        with os.fdopen(uchwyt, "w", encoding="utf-8") as plik:
            json.dump(dane, plik, ensure_ascii=False, indent=2)
            plik.write("\n")
            plik.flush()
            os.fsync(plik.fileno())
        os.chmod(tymczasowy, PRAWA_PLIKU)
    except BaseException:
        Path(tymczasowy).unlink(missing_ok=True)
        raise
    return tymczasowy


def utworz(dane: dict, nowy_numer: Callable[[], str]) -> dict:
    """Zapisuje nowe zamowienie i zwraca je z polami `numer` i `klucz`.

    Numer (`zamowienia.numer()`) ma tylko 4 znaki losowe na dzien, wiec kolizja jest
    mozliwa — `os.link` na gotowy plik tymczasowy jest atomowy i nie nadpisuje
    istniejacego pliku, wiec przy kolizji losujemy ponownie.
    """
    kat = _zapewnij_katalog()
    for _ in range(PROB_NUMERU):
        zamowienie = {"numer": nowy_numer(), "klucz": secrets.token_urlsafe(24), **dane}
        cel = _sciezka(zamowienie["numer"])
        tymczasowy = _do_pliku_tymczasowego(kat, zamowienie)
        try:
            os.link(tymczasowy, cel)
        except FileExistsError:
            continue
        finally:
            Path(tymczasowy).unlink(missing_ok=True)
        return zamowienie
    raise OSError("Nie udalo sie nadac unikalnego numeru zamowienia")


def _wczytaj_plik(sciezka: Path) -> dict:
    try:
        return json.loads(sciezka.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise NieZnaleziono(sciezka.stem) from None


def _sprawdz_klucz(zamowienie: dict, klucz) -> None:
    if not isinstance(klucz, str) or not hmac.compare_digest(
            str(zamowienie.get("klucz", "")).encode(), klucz.encode()):
        raise NieZnaleziono(zamowienie.get("numer"))


@contextmanager
def blokada(numer: str, klucz: str | None) -> Iterator[dict]:
    """Wylaczny dostep do zamowienia na czas bloku `with`.

    Blokada na osobnym pliku w `.blokady/`, nie na samym zamowieniu — `os.replace`
    podmienia i-wezel, wiec `flock` na pliku danych nie chronilby kolejnego zapisu.
    `klucz=None` tylko dla wywolan wewnetrznych (testy, narzedzia), nigdy z HTTP.
    """
    sciezka = _sciezka(numer)
    if not sciezka.is_file():  # zanim powstanie plik blokady — zgadywanie numerow nie smieci
        raise NieZnaleziono(numer)
    kat = _zapewnij_katalog()
    with open(kat / ".blokady" / f"{numer}.lock", "a") as uchwyt:
        fcntl.flock(uchwyt, fcntl.LOCK_EX)
        zamowienie = _wczytaj_plik(sciezka)
        if klucz is not None:
            _sprawdz_klucz(zamowienie, klucz)
        yield zamowienie


def zapisz(zamowienie: dict) -> None:
    """Zapis atomowy calego pliku. Wolac WYLACZNIE wewnatrz `blokada()`."""
    sciezka = _sciezka(zamowienie["numer"])
    tymczasowy = _do_pliku_tymczasowego(sciezka.parent, zamowienie)
    try:
        os.replace(tymczasowy, sciezka)
    except BaseException:
        Path(tymczasowy).unlink(missing_ok=True)
        raise
