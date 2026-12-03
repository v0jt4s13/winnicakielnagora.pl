#!/usr/bin/env python3
"""Testy modulu sprzedawca.py (SPEC-012, sekcja 8, przypadki 1–9).

Zywy plik w katalogu tymczasowym: SPRZEDAWCA_SCIEZKA musi byc ustawione PRZED importem,
bo sciezka jest liczona raz, przy imporcie (jak CENNIK w cennik.py).

Uruchomienie: python3 tools/test-sprzedawca.py
"""
import atexit
import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
KATALOG = Path(tempfile.mkdtemp(prefix="sprzedawca-test-"))
atexit.register(shutil.rmtree, KATALOG, ignore_errors=True)
os.environ["SPRZEDAWCA_SCIEZKA"] = str(KATALOG / "sprzedawca.json")
os.environ.pop("ZAMOWIENIA_NUMER_KONTA", None)
sys.path.insert(0, str(PROJEKT))

import sprzedawca as s  # noqa: E402

bledy = 0
IBAN = "PL61 1090 1014 0000 0712 1981 2874"


def sprawdz(opis: str, warunek: bool) -> None:
    global bledy
    print(f"{'OK  ' if warunek else 'BLAD'}  {opis}")
    if not warunek:
        bledy += 1


def zapisz_plik(tresc) -> None:
    s.SPRZEDAWCA.write_text(tresc if isinstance(tresc, str) else json.dumps(tresc), encoding="utf-8")


def usun_plik() -> None:
    s.SPRZEDAWCA.unlink(missing_ok=True)
    s.KOPIA.unlink(missing_ok=True)


def pola_bledow(dane) -> list:
    return [b["pole"] for b in s.waliduj(dane)[1]]


def test_odczyt() -> None:
    # 1. brak pliku i brak wersji startowej w tej sciezce
    oryginal = s.SPRZEDAWCA_W_REPO
    s.SPRZEDAWCA_W_REPO = KATALOG / "nie-ma-startowej.json"
    try:
        usun_plik()
        sprawdz("1. brak pliku -> DOMYSLNE", s.wczytaj() == s.DOMYSLNE)
        sprawdz("1. brak pliku -> wersja 'brak-pliku'", s.wersja_pliku() == "brak-pliku")
    finally:
        s.SPRZEDAWCA_W_REPO = oryginal

    # zapewnij_plik kopiuje wersje startowa z repo
    usun_plik()
    s.wczytaj()
    sprawdz("zapewnij_plik kopiuje wersje startowa", s.SPRZEDAWCA.exists())
    sprawdz("kopia ma prawa 0640", stat.S_IMODE(s.SPRZEDAWCA.stat().st_mode) == 0o640)
    sprawdz("wersja startowa == DOMYSLNE", s.wczytaj() == s.DOMYSLNE)

    # 2. obce klucze ignorowane, brakujace uzupelniane, puste wymagane -> domyslne
    zapisz_plik({"nazwa": "X", "obce": 1})
    d = s.wczytaj()
    sprawdz("2. nazwa z pliku", d["nazwa"] == "X")
    sprawdz("2. obcy klucz pominiety", "obce" not in d)
    sprawdz("2. brakujace klucze z DOMYSLNE", d["telefon"] == s.DOMYSLNE["telefon"])
    zapisz_plik({"nazwa": "", "forma_prawna": ""})
    d = s.wczytaj()
    sprawdz("2. pusta nazwa (wymagana) -> domyslna", d["nazwa"] == s.DOMYSLNE["nazwa"])
    sprawdz("2. pusta forma prawna (opcjonalna) zostaje pusta", d["forma_prawna"] == "")

    # 3. uszkodzony JSON
    zapisz_plik("{zly")
    sprawdz("3. uszkodzony JSON -> DOMYSLNE", s.wczytaj() == s.DOMYSLNE)
    try:
        s.wczytaj_surowe()
        rzucil = False
    except json.JSONDecodeError:
        rzucil = True
    sprawdz("3. wczytaj_surowe rzuca JSONDecodeError", rzucil)
    zapisz_plik("[1, 2]")
    sprawdz("3. JSON nie-obiekt -> DOMYSLNE", s.wczytaj() == s.DOMYSLNE)


def test_walidacja() -> None:
    # 4. poprawne i po jednym bledzie na regule
    znorm, b = s.waliduj(dict(s.DOMYSLNE))
    sprawdz("4. DOMYSLNE bez bledow", b == [] and znorm == s.DOMYSLNE)
    for zmiana, pole in (
        ({"nazwa": ""}, "nazwa"),
        ({"nazwa": "x" * 201}, "nazwa"),
        ({"forma_prawna": "x" * 201}, "forma_prawna"),
        ({"ulica": "a\nb"}, "ulica"),
        ({"kod_pocztowy": "36020"}, "kod_pocztowy"),
        ({"miejscowosc": "x" * 101}, "miejscowosc"),
        ({"nip": "6790174586"}, "nip"),
        ({"regon": "123"}, "regon"),
        ({"krs": "12345"}, "krs"),
        ({"telefon": "12345678"}, "telefon"),
        ({"telefon": "600-100-ABC"}, "telefon"),
        ({"email": "zly"}, "email"),
        ({"email": "a@b.pl" + "x" * 250}, "email"),
        ({"numer_konta": "6110901014"}, "numer_konta"),
        ({"numer_konta": "61109010140000071219812875"}, "numer_konta"),
        ({"telefon": 600100200}, "telefon"),
    ):
        sprawdz(f"4. {pole} {str(zmiana)[:45]} odrzucone", pola_bledow({**s.DOMYSLNE, **zmiana}) == [pole])
    sprawdz("4. nieznane pole", pola_bledow({**s.DOMYSLNE, "obce": "x"}) == ["obce"])
    brak = dict(s.DOMYSLNE)
    del brak["telefon"], brak["regon"]
    sprawdz("4. brakujacy klucz = pusty (wymagany -> blad, opcjonalny -> ok)",
            pola_bledow(brak) == ["telefon"])
    sprawdz("4. nie-dict", pola_bledow([]) == [None])
    for pole, kom in (("kod_pocztowy", "Kod pocztowy w formacie 00-000"),
                      ("numer_konta", "Nieprawidłowy numer konta")):
        _, b = s.waliduj({**s.DOMYSLNE, pole: "zle"})
        sprawdz(f"4. komunikat {pole}", b == [{"pole": pole, "komunikat": kom}])
    _, b = s.waliduj({**s.DOMYSLNE, "miejscowosc": "x" * 101})
    sprawdz("4. komunikat dlugosci z wlasnym limitem", b[0]["komunikat"] == "Za długie (maks. 100 znaków)")

    # 5. normalizacja
    znorm, b = s.waliduj({**s.DOMYSLNE, "nip": "PL 679-017-45-87", "regon": "123 456 785",
                          "krs": "0000 123 456", "numer_konta": "61109010140000071219812874",
                          "nazwa": "  Winnica  "})
    sprawdz("5. bez bledow", b == [])
    sprawdz("5. NIP -> 10 cyfr", znorm["nip"] == "6790174587")
    sprawdz("5. REGON bez spacji", znorm["regon"] == "123456785")
    sprawdz("5. KRS bez spacji", znorm["krs"] == "0000123456")
    sprawdz("5. IBAN pogrupowany", znorm["numer_konta"] == IBAN)
    sprawdz("5. strip", znorm["nazwa"] == "Winnica")
    sprawdz("5. IBAN juz sformatowany", s.numer_konta_poprawny(IBAN) == IBAN)
    sprawdz("5. IBAN malymi literami", s.numer_konta_poprawny(IBAN.lower()) == IBAN)
    sprawdz("5. IBAN z bledna suma", s.numer_konta_poprawny("61109010140000071219812875") is None)
    sprawdz("5. IBAN za krotki", s.numer_konta_poprawny("6110901014") is None)
    sprawdz("5. REGON 14 cyfr", pola_bledow({**s.DOMYSLNE, "regon": "12345678512347"}) == [])


def test_zapis() -> None:
    # 6. zapis z kontrola wersji
    usun_plik()
    zapisz_plik(dict(s.DOMYSLNE))
    wersja = s.wersja_pliku()
    bazowe = s.wczytaj()

    zapisz_plik({**s.DOMYSLNE, "telefon": "+48 600 100 200"})  # ktos inny zapisal
    przed = s.SPRZEDAWCA.read_bytes()
    try:
        s.zapisz_bezpiecznie({**s.DOMYSLNE, "email": "nowy@example.invalid"}, wersja, bazowe)
        konflikt = None
    except s.KonfliktZapisu as k:
        konflikt = k
    sprawdz("6. zla wersja -> KonfliktZapisu", konflikt is not None)
    sprawdz("6. roznice tylko o telefonie, bez wartosci",
            konflikt is not None and konflikt.roznice == ["Telefon: zmieniony"])
    sprawdz("6. plik nietkniety po konflikcie", s.SPRZEDAWCA.read_bytes() == przed)
    sprawdz("6. konflikt bez bazowych danych -> pusta lista",
            _konflikt_roznice({**s.DOMYSLNE}, "zla", None) == [])

    wersja = s.wersja_pliku()
    znorm, _ = s.waliduj({**s.DOMYSLNE, "numer_konta": "61109010140000071219812874"})
    nowa = s.zapisz_bezpiecznie(znorm, wersja, s.wczytaj())
    sprawdz("6. udany zapis zmienia wersje", nowa != wersja and nowa == s.wersja_pliku())
    sprawdz("6. plik zapisany", s.wczytaj()["numer_konta"] == IBAN)
    sprawdz("6. kopia .bak istnieje", s.KOPIA.exists())
    sprawdz("6. prawa 0640", stat.S_IMODE(s.SPRZEDAWCA.stat().st_mode) == 0o640)
    sprawdz("6. zapis ma tylko klucze DOMYSLNE",
            list(json.loads(s.SPRZEDAWCA.read_text(encoding="utf-8"))) == list(s.DOMYSLNE))


def _konflikt_roznice(dane, wersja, bazowe):
    try:
        s.zapisz_bezpiecznie(dane, wersja, bazowe)
    except s.KonfliktZapisu as k:
        return k.roznice
    return "brak konfliktu"


def test_uzycie() -> None:
    # 7. numer konta: plik > env > pusto
    zapisz_plik({**s.DOMYSLNE, "numer_konta": IBAN})
    os.environ["ZAMOWIENIA_NUMER_KONTA"] = "123"
    try:
        sprawdz("7. plik ma pierwszenstwo przed env", s.numer_konta() == IBAN)
        zapisz_plik({**s.DOMYSLNE, "numer_konta": ""})
        sprawdz("7. pusty w pliku -> env", s.numer_konta() == "123")
    finally:
        os.environ.pop("ZAMOWIENIA_NUMER_KONTA", None)
    sprawdz("7. oba puste -> ''", s.numer_konta() == "")

    # 8. tekst sprzedawcy
    sprawdz("8. tekst_sprzedawcy(DOMYSLNE)", s.tekst_sprzedawcy(s.DOMYSLNE) ==
            "Winnica Kielna Góra, Kielnarowa 303, 36-020 Tyczyn, NIP 6790174587, "
            "tel. +48 788 058 533, kielnarowa303@gmail.com")
    sprawdz("8. z forma prawna", s.tekst_sprzedawcy({**s.DOMYSLNE, "forma_prawna": "sp. z o.o."})
            .startswith("Winnica Kielna Góra (sp. z o.o.), Kielnarowa 303"))
    sprawdz("adres()", s.adres(s.DOMYSLNE) == "Kielnarowa 303, 36-020 Tyczyn")

    # 9. wstaw_do_html
    d = dict(s.DOMYSLNE)
    sprawdz("9. telefon podmieniony",
            s.wstaw_do_html('<span data-sprzedawca="telefon">stary</span>', {**d, "telefon": "+48 1"})
            == '<span data-sprzedawca="telefon">+48 1</span>')
    wynik = s.wstaw_do_html('<a data-sprzedawca="email" href="mailto:a@b.c" class="x">a@b.c</a>',
                            {**d, "email": "x@y.pl"})
    sprawdz("9. email: href i tresc, inne atrybuty zostaja",
            wynik == '<a data-sprzedawca="email" href="mailto:x@y.pl" class="x">x@y.pl</a>')
    sprawdz("9. escapowanie",
            s.wstaw_do_html('<span data-sprzedawca="nazwa">N</span>', {**d, "nazwa": 'A<b>&"'})
            == '<span data-sprzedawca="nazwa">A&lt;b&gt;&amp;&quot;</span>')
    domyslna = '<span data-sprzedawca="forma_prawna">[UZUPEŁNIA PRAWNIK]</span>'
    sprawdz("9. pusta forma prawna -> tresc domyslna", s.wstaw_do_html(domyslna, d) == domyslna)
    nieznane = '<span data-sprzedawca="nieznane">x</span>'
    sprawdz("9. nieznane pole bez zmian", s.wstaw_do_html(nieznane, d) == nieznane)
    sprawdz("9. adres zlozony",
            s.wstaw_do_html('<span data-sprzedawca="adres">-</span>', d)
            == '<span data-sprzedawca="adres">Kielnarowa 303, 36-020 Tyczyn</span>')
    sprawdz("9. kilka znacznikow i tekst wokol",
            s.wstaw_do_html('Tel. <span data-sprzedawca="telefon">a</span>, NIP '
                            '<span data-sprzedawca="nip">b</span>.', d)
            == 'Tel. <span data-sprzedawca="telefon">+48 788 058 533</span>, NIP '
               '<span data-sprzedawca="nip">6790174587</span>.')


def test_obsluga_panelu() -> None:
    zapisz_plik("{zly")
    kod, cialo = s.obsluz_wczytaj()
    sprawdz("panel: uszkodzony plik -> 500 z komunikatem", kod == 500 and "błąd składni" in cialo["komunikat"])
    zapisz_plik({"nazwa": "X"})
    kod, cialo = s.obsluz_wczytaj()
    sprawdz("panel: wczytaj uzupelnia brakujace pola",
            kod == 200 and cialo["dane"]["nazwa"] == "X" and cialo["dane"]["nip"] == s.DOMYSLNE["nip"])
    sprawdz("panel: zapisz nieczytelne -> 400", s.obsluz_zapisz("x")[0] == 400)
    kod, cialo = s.obsluz_zapisz({"wersja": s.wersja_pliku(), "dane": {**s.DOMYSLNE, "kod_pocztowy": "1"}})
    sprawdz("panel: blad walidacji -> 400 z bledy", kod == 400 and cialo["bledy"][0]["pole"] == "kod_pocztowy")
    kod, cialo = s.obsluz_zapisz({"wersja": "stara", "bazowe_dane": {}, "dane": dict(s.DOMYSLNE)})
    sprawdz("panel: konflikt -> 409", kod == 409 and cialo["konflikt"] is True)
    kod, cialo = s.obsluz_zapisz({"wersja": s.wersja_pliku(),
                                  "dane": {**s.DOMYSLNE, "nip": "PL 679-017-45-87"}})
    sprawdz("panel: zapis -> 200 z danymi znormalizowanymi",
            kod == 200 and cialo["dane"]["nip"] == "6790174587" and cialo["wersja"] == s.wersja_pliku())


def main() -> int:
    test_odczyt()
    test_walidacja()
    test_zapis()
    test_uzycie()
    test_obsluga_panelu()
    print(f"\n{'Wszystko OK' if not bledy else f'Bledow: {bledy}'}")
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
