"""Cennik win — odczyt, walidacja i zapis `data/wina.json`.

Wspolny modul dla dwoch wejsc:
  * `tools/panel/serwer.py` — panel uruchamiany lokalnie,
  * `wsgi.py` — panel na produkcji, za haslem.

Dzieki temu obie drogi walidują dane dokladnie tak samo. Modul nie zna HTTP
i niczego nie serwuje — same dane.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

import galeria

PROJEKT = Path(__file__).resolve().parent
ZDJECIA = PROJEKT / "attached_assets" / "photos"
STRONY_ODMIAN = PROJEKT / "wina"

# Wersja startowa, wersjonowana w repozytorium. Na produkcji sluzy tylko do zasiania
# pliku roboczego przy pierwszym uruchomieniu.
CENNIK_W_REPO = PROJEKT / "data" / "wina.json"

# Zywy cennik. Na produkcji wskaz go POZA katalog wdrozenia (CENNIK_SCIEZKA), zeby
# kolejny deploy nie nadpisal cen wpisanych przez panel — decyzja Wlasciciela
# z 2026-09-02, wariant A z TODO #26. Lokalnie zostaje plik z repozytorium.
CENNIK = Path(os.environ.get("CENNIK_SCIEZKA") or CENNIK_W_REPO).expanduser()
KOPIA = CENNIK.with_suffix(CENNIK.suffix + ".bak")
# Wylacznie do serializacji zapisz_bezpiecznie() — patrz tam. Pusty plik, tresc bez znaczenia.
BLOKADA = CENNIK.with_suffix(CENNIK.suffix + ".lock")


def zapewnij_plik() -> None:
    """Przy pierwszym uruchomieniu kopiuje wersje z repozytorium na sciezke robocza.

    Bez tego panel na swiezym serwerze wystartowalby z pustym cennikiem, mimo ze
    w repozytorium jest gotowa lista win.
    """
    if CENNIK.exists() or CENNIK == CENNIK_W_REPO:
        return
    CENNIK.parent.mkdir(parents=True, exist_ok=True)
    if CENNIK_W_REPO.exists():
        CENNIK.write_bytes(CENNIK_W_REPO.read_bytes())

SZKIELET = {"waluta": "PLN", "stawka_vat": 0.23, "kategorie": [], "rodzaje": [], "wina": []}

# Wlasciciel i grupa moga czytac, reszta nie. Grupa to zwykle www-data.
PRAWA_PLIKU = 0o640

POLA_WYMAGANE = ("id", "nazwa", "kategoria", "pojemnosc_ml",
                 "cena_brutto", "rabat_procent", "dostepne", "opis", "zdjecie")
POLA_OPCJONALNE = ("rocznik", "alkohol", "zdjecie_sklep", "rodzaj", "odmiany_slug",
                   # SPEC-011: stawka VAT zawarta w cenie tej pozycji (brak = stawka pliku)
                   # i dopuszczenie do zamowien online (brak = false).
                   "stawka_vat", "sprzedaz_online")
# Wartosc startowa dla plikow sprzed wprowadzenia edytowalnej listy "rodzaje" — patrz
# `wczytaj()`. Od tej chwili zrodlem prawdy jest pole w danych, tak jak dla "kategorie".
RODZAJE_WIN = ("musujące", "wytrawne", "półsłodkie")
WZOR_ID = re.compile(r"^[a-z0-9-]+$")


def slugi_zdjec() -> list[str]:
    """Slugi bez rozszerzenia i bez wariantow -sm — tak jak wyglada pole `zdjecie`."""
    if not ZDJECIA.is_dir():
        return []
    return sorted(p.stem for p in ZDJECIA.glob("*.jpg") if not p.stem.endswith("-sm"))


def slugi_odmian() -> list[str]:
    if not STRONY_ODMIAN.is_dir():
        return []
    return sorted(p.stem for p in STRONY_ODMIAN.glob("*.html"))


def sciezka_zdjecia_sklep(wartosc: object) -> Path | None:
    """Zwraca istniejący obraz sklepu wyłącznie z katalogu attached_assets/."""
    if not isinstance(wartosc, str) or not wartosc.strip():
        return None
    wartosc = wartosc.strip()
    if wartosc.startswith("//"):
        return None
    if wartosc.startswith("/"):
        # Starsze wpisy panelu zapisywały ścieżkę URL jako /butelki/plik.jpg.
        wartosc = wartosc[1:]
    elif Path(wartosc).is_absolute():
        return None
    for prefiks in ("./attached_assets/", "attached_assets/"):
        if wartosc.startswith(prefiks):
            wartosc = wartosc[len(prefiks):]
            break
    if not wartosc:
        return None
    # Wspolna regula z galeria: przepuszcza takze uploads/ dowiazane poza attached_assets.
    kandydat = galeria.w_zasobach(wartosc)
    if kandydat is None or kandydat.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        return None
    return kandydat


def wczytaj() -> dict:
    """Zwraca cennik. Gdy pliku nie ma — szkielet, ale go nie tworzy."""
    if not CENNIK.exists():
        return dict(SZKIELET)
    dane = json.loads(CENNIK.read_text(encoding="utf-8"))
    # Pliki zapisane przed wprowadzeniem edytowalnej listy rodzajow nie maja tego klucza —
    # zasiej go domyslnymi wartosciami, zeby istniejace wina.rodzaj nie stracily wazności.
    if isinstance(dane, dict) and "rodzaje" not in dane:
        dane["rodzaje"] = list(RODZAJE_WIN)
    return dane


def _blad(pozycja, pole, komunikat) -> dict:
    return {"pozycja": pozycja, "pole": pole, "komunikat": komunikat}


def waliduj(dane) -> list[dict]:
    """Lista bledow; pusta oznacza dane gotowe do zapisu.

    Serwer jest instancja rozstrzygajaca — przegladarce nie ufamy nawet lokalnie.
    """
    bledy: list[dict] = []
    if not isinstance(dane, dict):
        return [_blad(None, None, "Oczekiwano obiektu JSON")]

    kategorie = dane.get("kategorie")
    if not isinstance(kategorie, list) or not kategorie:
        bledy.append(_blad(None, "kategorie", "Lista kategorii nie może być pusta"))
        kategorie = []

    rodzaje = dane.get("rodzaje")
    if not isinstance(rodzaje, list):
        bledy.append(_blad(None, "rodzaje", "Lista rodzajów musi być tablicą"))
        rodzaje = []

    stawka = dane.get("stawka_vat")
    if not isinstance(stawka, (int, float)) or not 0 <= stawka < 1:
        bledy.append(_blad(None, "stawka_vat", "Stawka VAT musi być ułamkiem, np. 0.23"))

    wina = dane.get("wina")
    if not isinstance(wina, list):
        return bledy + [_blad(None, "wina", "Brak listy win")]

    dostepne_zdjecia, dostepne_odmiany = slugi_zdjec(), slugi_odmian()
    widziane_id: set[str] = set()

    for i, wino in enumerate(wina):
        if not isinstance(wino, dict):
            bledy.append(_blad(i, None, "Pozycja musi być obiektem"))
            continue

        for pole in POLA_WYMAGANE:
            if pole not in wino:
                bledy.append(_blad(i, pole, "Pole wymagane"))
        for pole in wino:
            if pole not in POLA_WYMAGANE + POLA_OPCJONALNE:
                bledy.append(_blad(i, pole, f"Nieznane pole: {pole}"))

        ident = wino.get("id", "")
        if not isinstance(ident, str) or not WZOR_ID.match(ident or ""):
            bledy.append(_blad(i, "id", "Dozwolone małe litery, cyfry i myślnik"))
        elif ident in widziane_id:
            bledy.append(_blad(i, "id", f"Identyfikator „{ident}” już występuje"))
        else:
            widziane_id.add(ident)

        for pole in ("nazwa", "opis"):
            if not str(wino.get(pole, "")).strip():
                bledy.append(_blad(i, pole, "Pole wymagane"))

        if kategorie and wino.get("kategoria") not in kategorie:
            bledy.append(_blad(i, "kategoria", "Nieznana kategoria"))
        rodzaj = wino.get("rodzaj")
        if rodzaj and rodzaj not in rodzaje:
            bledy.append(_blad(i, "rodzaj", f"Nieznany rodzaj: {rodzaj}"))
        # Opcjonalna lista adresow stron odmian; brak albo [] = karta bez wiersza „Szczep:".
        odmiany_wina = wino.get("odmiany_slug", [])
        if not isinstance(odmiany_wina, list) or not all(isinstance(s, str) for s in odmiany_wina):
            bledy.append(_blad(i, "odmiany_slug", "Podaj listę adresów odmian, np. [\"monarch\"]"))
        else:
            if len(set(odmiany_wina)) != len(odmiany_wina):
                bledy.append(_blad(i, "odmiany_slug", "Odmiany nie mogą się powtarzać"))
            for slug in odmiany_wina:
                if dostepne_odmiany and slug not in dostepne_odmiany:
                    bledy.append(_blad(i, "odmiany_slug", f"Nie ma strony odmiany „{slug}”"))
        if dostepne_zdjecia and wino.get("zdjecie") not in dostepne_zdjecia:
            bledy.append(_blad(i, "zdjecie", "Nie ma takiego zdjęcia"))
        zdjecie_sklep = wino.get("zdjecie_sklep")
        if zdjecie_sklep not in (None, "") and sciezka_zdjecia_sklep(zdjecie_sklep) is None:
            bledy.append(_blad(i, "zdjecie_sklep", "Nie ma takiego pliku obrazu w attached_assets"))

        cena = wino.get("cena_brutto")
        if not isinstance(cena, (int, float)) or isinstance(cena, bool) or cena <= 0:
            bledy.append(_blad(i, "cena_brutto", "Cena musi być liczbą dodatnią"))
        elif round(float(cena), 2) != float(cena):
            bledy.append(_blad(i, "cena_brutto", "Najwyżej dwa miejsca po przecinku"))

        rabat = wino.get("rabat_procent")
        if not isinstance(rabat, (int, float)) or isinstance(rabat, bool) or not 0 <= rabat <= 99:
            bledy.append(_blad(i, "rabat_procent", "Rabat poza zakresem 0–99"))

        poj = wino.get("pojemnosc_ml")
        if not isinstance(poj, int) or isinstance(poj, bool) or poj <= 0:
            bledy.append(_blad(i, "pojemnosc_ml", "Pojemność musi być liczbą dodatnią"))

        if not isinstance(wino.get("dostepne"), bool):
            bledy.append(_blad(i, "dostepne", "Pole musi być prawdą albo fałszem"))

        if "stawka_vat" in wino:
            stawka_pozycji = wino["stawka_vat"]
            if (not isinstance(stawka_pozycji, (int, float)) or isinstance(stawka_pozycji, bool)
                    or not 0 <= stawka_pozycji < 1
                    or round(float(stawka_pozycji), 4) != float(stawka_pozycji)):
                bledy.append(_blad(i, "stawka_vat",
                                   "Stawka VAT musi być ułamkiem od 0 do 1, np. 0.05"))
        if "sprzedaz_online" in wino and not isinstance(wino["sprzedaz_online"], bool):
            bledy.append(_blad(i, "sprzedaz_online", "Sprzedaż online: tak/nie"))

    return bledy


def zapisz(dane: dict) -> None:
    """Kopia poprzedniej wersji + zapis atomowy.

    Przerwanie w polowie nie moze zostawic uszkodzonego JSON-a, bo plik podmieniamy
    dopiero gotowy (`os.replace`).
    """
    CENNIK.parent.mkdir(parents=True, exist_ok=True)
    if CENNIK.exists():
        KOPIA.write_bytes(CENNIK.read_bytes())
        os.chmod(KOPIA, PRAWA_PLIKU)
    tresc = json.dumps(dane, ensure_ascii=False, indent=2) + "\n"
    uchwyt, tymczasowy = tempfile.mkstemp(dir=str(CENNIK.parent), suffix=".tmp")
    try:
        with os.fdopen(uchwyt, "w", encoding="utf-8") as plik:
            plik.write(tresc)
        # mkstemp tworzy plik z prawami 600, a os.replace je zachowuje. Bez tego cennik
        # po pierwszym zapisie stawal sie czytelny wylacznie dla wlasciciela procesu.
        os.chmod(tymczasowy, PRAWA_PLIKU)
        os.replace(tymczasowy, CENNIK)
    except BaseException:
        Path(tymczasowy).unlink(missing_ok=True)
        raise


class KonfliktZapisu(Exception):
    """Plik zmienil sie na dysku od wczytania — zapis odrzucony, dysk nietkniety."""

    def __init__(self, aktualna_wersja: str, roznice: list[str]):
        self.aktualna_wersja = aktualna_wersja
        self.roznice = roznice
        super().__init__("Plik zmienil sie od wczytania — ktos inny zapisal wczesniej")


def wersja_pliku() -> str:
    """Odcisk aktualnej tresci pliku na dysku — do wykrywania utraconych zapisow.

    Krotki skrot starcza: to etykieta do porownania rownosci, nie dowod
    kryptograficzny. Brak pliku ma wlasny, stabilny znacznik, zeby nie byl
    nieodróżnialny od hasha jakiejś realnej treści.
    """
    if not CENNIK.exists():
        return "brak-pliku"
    return hashlib.sha256(CENNIK.read_bytes()).hexdigest()[:16]


def podsumuj_roznice(stare: dict, nowe: dict, limit: int = 5) -> list[str]:
    """Krotki, czytelny dla czlowieka opis roznic miedzy dwiema wersjami cennika.

    Liczony po polu `id`. Uzywany wylacznie w komunikacie o konflikcie zapisu —
    nie ma pretensji do pelnego diffa, tylko do zorientowania edytora, co juz
    jest zapisane, a czego on jeszcze nie widzial.
    """
    opisy: list[str] = []
    for klucz, etykieta in (
        ("kategorie", "Lista kategorii"),
        ("rodzaje", "Lista rodzajów"),
        ("stawka_vat", "Stawka VAT"),
        ("waluta", "Waluta"),
    ):
        if stare.get(klucz) != nowe.get(klucz):
            opisy.append(f"{etykieta}: zmieniona")

    stare_poz = {w["id"]: w for w in stare.get("wina", []) if isinstance(w, dict) and "id" in w}
    nowe_poz = {w["id"]: w for w in nowe.get("wina", []) if isinstance(w, dict) and "id" in w}

    for id_ in nowe_poz.keys() - stare_poz.keys():
        opisy.append(f"Nowa pozycja: {nowe_poz[id_].get('nazwa', id_)}")
    for id_ in stare_poz.keys() - nowe_poz.keys():
        opisy.append(f"Usunięta pozycja: {stare_poz[id_].get('nazwa', id_)}")
    for id_ in stare_poz.keys() & nowe_poz.keys():
        s, n = stare_poz[id_], nowe_poz[id_]
        zmienione = sorted(p for p in s.keys() | n.keys() if s.get(p) != n.get(p))
        if zmienione:
            opisy.append(f"{n.get('nazwa', id_)}: zmienione pole(a) {', '.join(zmienione)}")
    # Kolejnosc tablicy `wina` to kolejnosc w sklepie — porownujemy tylko wspolne pozycje,
    # bo dodanie/usuniecie jest juz opisane wyzej.
    wspolne = stare_poz.keys() & nowe_poz.keys()
    if [i for i in stare_poz if i in wspolne] != [i for i in nowe_poz if i in wspolne]:
        opisy.append("Kolejność pozycji w sklepie: zmieniona")

    if len(opisy) > limit:
        opisy = opisy[:limit] + [f"...i {len(opisy) - limit} więcej"]
    return opisy


def zapisz_bezpiecznie(dane: dict, bazowa_wersja: str, bazowe_dane: dict | None = None) -> str:
    """Jak zapisz(), ale odrzuca zapis, gdy plik zmienil sie od `bazowa_wersja`.

    Nie ma bazy danych ani wersjonowania dokumentu — porownanie skrotu pliku na
    dysku jest najprostszym odpornym zamiennikiem. Bez tego dwoje redaktorow
    nadpisuje sie w ciszy, bo zapisz() zawsze zamienia CALY plik, nie tylko
    zmieniona pozycje.

    Sprawdzenie wersji i zapis sa pod jedna blokada (`BLOKADA`, `flock`) — bez niej
    dwa niemal jednoczesne zapisy moglyby oba przejsc sprawdzenie, zanim ktorykolwiek
    zdazylby zapisac (tools/panel/serwer.py obsluguje zadania w osobnych watkach).
    """
    BLOKADA.parent.mkdir(parents=True, exist_ok=True)
    with open(BLOKADA, "a") as uchwyt_blokady:
        fcntl.flock(uchwyt_blokady, fcntl.LOCK_EX)
        aktualna = wersja_pliku()
        if bazowa_wersja != aktualna:
            roznice = podsumuj_roznice(bazowe_dane, wczytaj()) if isinstance(bazowe_dane, dict) else []
            raise KonfliktZapisu(aktualna, roznice)
        zapisz(dane)
        return wersja_pliku()


def opis_kopii() -> str:
    """Sciezka kopii zapasowej do pokazania w interfejsie.

    Gdy cennik zyje poza katalogiem projektu (CENNIK_SCIEZKA na produkcji), `relative_to`
    rzuca ValueError — dlatego zwracamy wtedy pelna sciezke zamiast wysypywac zadanie
    po udanym zapisie.
    """
    try:
        return str(KOPIA.relative_to(PROJEKT))
    except ValueError:
        return str(KOPIA)


def stan_poczatkowy() -> dict:
    """Dane, ktorych panel potrzebuje przy starcie."""
    return {
        "cennik": wczytaj(),
        "zdjecia": slugi_zdjec(),
        "odmiany": slugi_odmian(),
        "sciezka": str(CENNIK),
        "wersja": wersja_pliku(),
    }
