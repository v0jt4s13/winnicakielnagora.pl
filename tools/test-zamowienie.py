#!/usr/bin/env python3
"""Testy zamowien z odbiorem osobistym (SPEC-011).

Sekcje (numery jak w SPEC-011, sekcja 10):
  - cennik: nowe pola pozycji `stawka_vat` i `sprzedaz_online` (T3)
  - ceny i parytet z assets/js/produkty.js (1–3)
  - pozycje, walidacja, zgody, spam, wyzwanie (4–9)
  - konfiguracja, SMTP, limit, maile, numer (10–14)

Bez Flaska i bez prawdziwego SMTP: cennik i wysylka sa podmieniane w module.

Uruchomienie: python3 tools/test-zamowienie.py
"""
import copy
import json
import os
import re
import sys
from decimal import Decimal
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

os.environ["CONTACT_CAPTCHA_SECRET"] = "t" * 40
os.environ["ZAMOWIENIA_DO"] = "winnica@example.invalid"
# Dane sprzedawcy (SPEC-012) w pliku tymczasowym — testy nie dotykaja data/sprzedawca.json.
import atexit, shutil, tempfile  # noqa: E401,E402
_KATALOG = Path(tempfile.mkdtemp(prefix="zamowienie-test-"))
atexit.register(shutil.rmtree, _KATALOG, ignore_errors=True)
os.environ["SPRZEDAWCA_SCIEZKA"] = str(_KATALOG / "sprzedawca.json")
os.environ.pop("ZAMOWIENIA_NUMER_KONTA", None)

import cennik  # noqa: E402
import kontakt  # noqa: E402
import zamowienia  # noqa: E402
import sprzedawca  # noqa: E402

bledy = 0


def sprawdz(opis: str, warunek: bool) -> None:
    global bledy
    print(f"{'OK  ' if warunek else 'BLAD'}  {opis}")
    if not warunek:
        bledy += 1


def bazowe_dane() -> dict:
    """Cennik startowy z repo — przechodzi walidacje, wiec jest dobra baza do mutacji."""
    return json.loads((PROJEKT / "data" / "wina.json").read_text(encoding="utf-8"))


def pola_bledow(dane: dict) -> set:
    return {(b["pozycja"], b["pole"]) for b in cennik.waliduj(dane)}


def test_cennik() -> None:
    dane = bazowe_dane()
    sprawdz("cennik z repo bez nowych pol przechodzi", cennik.waliduj(dane) == [])

    for wartosc in (0, 0.05, 0.08, 0.085, 0.23):
        d = copy.deepcopy(dane)
        d["wina"][0]["stawka_vat"] = wartosc
        sprawdz(f"stawka_vat {wartosc} poprawna", pola_bledow(d) == set())

    for wartosc in (1, 1.5, -0.01, "0.05", True, None, 0.12345, 23):
        d = copy.deepcopy(dane)
        d["wina"][0]["stawka_vat"] = wartosc
        sprawdz(f"stawka_vat {wartosc!r} odrzucona", (0, "stawka_vat") in pola_bledow(d))

    for wartosc in (True, False):
        d = copy.deepcopy(dane)
        d["wina"][0]["sprzedaz_online"] = wartosc
        sprawdz(f"sprzedaz_online {wartosc} poprawne", pola_bledow(d) == set())

    for wartosc in ("tak", 1, 0, None):
        d = copy.deepcopy(dane)
        d["wina"][0]["sprzedaz_online"] = wartosc
        sprawdz(f"sprzedaz_online {wartosc!r} odrzucone", (0, "sprzedaz_online") in pola_bledow(d))

    d = copy.deepcopy(dane)
    d["wina"][0]["stawka_vat"] = 2
    komunikaty = [b["komunikat"] for b in cennik.waliduj(d) if b["pole"] == "stawka_vat"]
    sprawdz("komunikat stawki z SPEC-011",
            komunikaty == ["Stawka VAT musi być ułamkiem od 0 do 1, np. 0.05"])

    d = copy.deepcopy(dane)
    d["wina"][0]["sprzedaz_onlien"] = True
    sprawdz("literowka w nazwie pola nadal odrzucana",
            (0, "sprzedaz_onlien") in pola_bledow(d))


# --- wspolne dla testow zamowien ---------------------------------------------

SOK = {"id": "sok", "nazwa": "Sok winogronowy", "kategoria": "Soki", "pojemnosc_ml": 750,
       "cena_brutto": 15, "rabat_procent": 0, "dostepne": True, "opis": "x", "zdjecie": "z",
       "stawka_vat": 0.05, "sprzedaz_online": True}
CENNIK_TESTOWY = {
    "stawka_vat": 0.23,
    "wina": [
        SOK,
        {**SOK, "id": "promo", "nazwa": "Wino promo", "cena_brutto": 33.33, "rabat_procent": 15,
         "stawka_vat": 0.23},
        {**SOK, "id": "bez-stawki", "nazwa": "Wino bez stawki", "cena_brutto": 47.2},
        {**SOK, "id": "wylaczone", "nazwa": "Wylaczone", "dostepne": False},
        {**SOK, "id": "poza-pilotazem", "nazwa": "Poza pilotazem", "sprzedaz_online": False},
    ],
}
del CENNIK_TESTOWY["wina"][2]["stawka_vat"]

wyslane: list[dict] = []
awaria: dict = {}


def atrapa_wysylki(do, temat, tresc, reply_to=None):
    if awaria.get(do):
        raise awaria[do]
    wyslane.append({"do": do, "temat": temat, "tresc": tresc, "reply_to": reply_to})


zamowienia.cennik.wczytaj = lambda: copy.deepcopy(CENNIK_TESTOWY)
zamowienia.kontakt.wyslij_wiadomosc = atrapa_wysylki


def wyzwanie() -> dict:
    w = kontakt.nowe_wyzwanie()
    return {"challenge_token": w["token"], "selected_icon": w["target"]}


def zamowienie(**zmiany) -> dict:
    dane = {
        **wyzwanie(), "website": "",
        "pozycje": [{"id": "sok", "ilosc": 6}],
        "klient": {"imie": "Anna Nowak", "email": "anna@example.invalid", "telefon": "600 100 200"},
        "termin": "sobota", "platnosc": "gotowka", "faktura": None, "uwagi": "",
        "zgody": {"pelnoletnosc": True, "regulamin": True, "dane": True},
    }
    dane.update(zmiany)
    return dane


def zloz(dane, ip="203.0.113.1", limit=None):
    wyslane.clear()
    return zamowienia.zloz(dane, ip, "https://example.invalid/",
                           limit=limit or zamowienia.Limit())


def blad(dane, wyjatek=zamowienia.NiepoprawneZamowienie, **kw):
    try:
        zloz(dane, **kw)
    except wyjatek as e:
        return e
    return None


# --- 1–3: ceny i parytet -------------------------------------------------------

# Te same przypadki co PRZYPADKI_KOSZYKA w tools/test-produkty.js — zmieniaj razem.
PRZYPADKI_KOSZYKA = [
    ("6 x 15,00 przy 5%", [(15, 6, 0.05)], "90.00", "4.29"),
    ("12 x 15,00 przy 5%", [(15, 12, 0.05)], "180.00", "8.57"),
    ("dwie stawki", [(15, 2, 0.05), (47.2, 1, 0.23)], "77.20", "10.26"),
    ("dwie pozycje, ta sama stawka", [(28.33, 3, 0.23), (36, 1, 0.23)], "120.99", "22.62"),
]


def test_ceny() -> None:
    for opis, pozycje, suma, vat in PRZYPADKI_KOSZYKA:
        linie = [{"wartosc": zamowienia.zaokraglij(Decimal(str(c)) * i), "stawka": Decimal(str(s))}
                 for c, i, s in pozycje]
        w_suma, w_vat = zamowienia.podsumuj(linie)
        sprawdz(f"parytet {opis}: suma {suma}, vat {vat}",
                (str(w_suma), str(w_vat)) == (suma, vat))

    for wino, oczekiwana in (({"cena_brutto": 40, "rabat_procent": 10}, "36.00"),
                             ({"cena_brutto": 33.33, "rabat_procent": 15}, "28.33"),
                             ({"cena_brutto": 65, "rabat_procent": 10}, "58.50"),
                             ({"cena_brutto": 15, "rabat_procent": 0}, "15.00")):
        sprawdz(f"cena do zaplaty {wino} = {oczekiwana}",
                str(zamowienia.zaokraglij(zamowienia.cena_do_zaplaty(wino))) == oczekiwana)

    w = zloz(zamowienie(pozycje=[{"id": "sok", "ilosc": 6, "cena": 0.01}]))
    sprawdz("1. suma 6 x sok = 90.00, vat 4.29", (w["suma"], w["vat"]) == (90.0, 4.29))
    sprawdz("3. cena od klienta ignorowana", w["suma"] == 90.0)

    w = zloz(zamowienie(pozycje=[{"id": "promo", "ilosc": 3}, {"id": "bez-stawki", "ilosc": 1}]))
    sprawdz("1. rabat + stawka globalna dla pozycji bez stawki",
            w["suma"] == 132.19 and w["vat"] == round(84.99 - 84.99 / 1.23 + 47.2 - 47.2 / 1.23, 2))


# --- 4–9 -------------------------------------------------------------------------

def test_pozycje() -> None:
    for ident in ("nieznane", "wylaczone", "poza-pilotazem"):
        e = blad(zamowienie(pozycje=[{"id": "sok", "ilosc": 1}, {"id": ident, "ilosc": 1}]))
        sprawdz(f"4. {ident}: odrzucone z pozycje_niedostepne",
                e is not None and [p["id"] for p in e.pozycje_niedostepne] == [ident])
    e = blad(zamowienie(pozycje=[{"id": "wylaczone", "ilosc": 1}]))
    sprawdz("4. nazwa niedostepnej pozycji w komunikacie", e is not None and "Wylaczone" in e.komunikat)

    for ilosc in (0, -1, 1.5, "6", 100, True, None):
        e = blad(zamowienie(pozycje=[{"id": "sok", "ilosc": ilosc}]))
        sprawdz(f"5. ilosc {ilosc!r} odrzucona", e is not None and e.pole == "pozycje")
    w = zloz(zamowienie(pozycje=[{"id": "sok", "ilosc": 2}, {"id": "sok", "ilosc": 3}]))
    sprawdz("5. duplikaty sumowane", w["suma"] == 75.0)
    e = blad(zamowienie(pozycje=[{"id": "sok", "ilosc": 50}, {"id": "sok", "ilosc": 50}]))
    sprawdz("5. suma duplikatow > 99 odrzucona", e is not None and e.pole == "pozycje")
    for pozycje in ([], "sok", [{"id": "sok"}], [{"id": f"p{i}", "ilosc": 1} for i in range(21)]):
        e = blad(zamowienie(pozycje=pozycje))
        sprawdz(f"5. zly ksztalt pozycji {str(pozycje)[:30]}", e is not None and e.pole == "pozycje")


def test_walidacja() -> None:
    klient = {"imie": "Anna Nowak", "email": "anna@example.invalid", "telefon": "600 100 200"}
    for zmiana, pole in (
        ({"imie": ""}, "klient.imie"),
        ({"imie": "x" * 121}, "klient.imie"),
        ({"imie": "Anna\nBcc: x"}, "klient.imie"),
        ({"email": "zly"}, "klient.email"),
        ({"email": ""}, "klient.email"),
        ({"telefon": "12345678"}, "klient.telefon"),
        ({"telefon": "600-100-ABC"}, "klient.telefon"),
        ({"telefon": ""}, "klient.telefon"),
    ):
        e = blad(zamowienie(klient={**klient, **zmiana}))
        sprawdz(f"6. {pole} {zmiana}", e is not None and e.pole == pole)
    for zmiana, pole in (({"termin": "x" * 201}, "termin"), ({"uwagi": "x" * 1001}, "uwagi"),
                         ({"platnosc": "paypal"}, "platnosc"), ({"platnosc": None}, "platnosc")):
        e = blad(zamowienie(**zmiana))
        sprawdz(f"6. {pole} odrzucone", e is not None and e.pole == pole)
    e = blad(zamowienie(klient={**klient, "imie": ""}))
    sprawdz("6. komunikat pola wymaganego", e is not None and e.komunikat == "Uzupełnij pole: Imię i nazwisko.")
    e = blad(zamowienie(uwagi="x" * 1001))
    sprawdz("6. komunikat za dlugiego pola",
            e is not None and e.komunikat == "Pole Uwagi jest za długie (maks. 1000 znaków).")

    sprawdz("6. NIP poprawny", zamowienia.nip_poprawny("6790174587") == "6790174587")
    sprawdz("6. NIP z PL i myslnikami", zamowienia.nip_poprawny("PL 679-017-45-87") == "6790174587")
    for zly in ("6790174586", "123", "abcdefghij", "", None):
        sprawdz(f"6. NIP {zly!r} odrzucony", zamowienia.nip_poprawny(zly) is None)
    faktura = {"nip": "679-017-45-87", "nazwa": "Firma", "adres": "Rynek 1",
               "kod_pocztowy": "35-001", "miejscowosc": "Rzeszów"}
    w = zloz(zamowienie(faktura=faktura))
    sprawdz("6. faktura w mailu do winnicy",
            "TAK — NIP 6790174587, Firma, Rynek 1, 35-001 Rzeszów" in wyslane[0]["tresc"])
    for zly in ("35001", "3-5001", "35-0011"):
        e = blad(zamowienie(faktura={**faktura, "kod_pocztowy": zly}))
        sprawdz(f"6. faktura: kod pocztowy {zly!r} odrzucony",
                e is not None and e.pole == "faktura.kod_pocztowy")
    e = blad(zamowienie(faktura={**faktura, "miejscowosc": "x" * 101}))
    sprawdz("6. faktura: za dluga miejscowosc",
            e is not None and e.pole == "faktura.miejscowosc")
    for brak in ("nip", "nazwa", "adres", "kod_pocztowy", "miejscowosc"):
        e = blad(zamowienie(faktura={**faktura, brak: ""}))
        sprawdz(f"6. faktura bez {brak}", e is not None and e.pole == f"faktura.{brak}")

    for zgoda in ("pelnoletnosc", "regulamin", "dane"):
        zgody = {"pelnoletnosc": True, "regulamin": True, "dane": True, zgoda: False}
        e = blad(zamowienie(zgody=zgody))
        sprawdz(f"7. brak zgody {zgoda}", e is not None and e.pole == f"zgody.{zgoda}")
    e = blad(zamowienie(zgody={}))
    sprawdz("7. pierwsza brakujaca zgoda = pelnoletnosc", e is not None and e.pole == "zgody.pelnoletnosc")

    e = blad(zamowienie(website="http://spam"), wyjatek=kontakt.SpamRequest)
    sprawdz("8. pole-pulapka odrzuca bez wysylki", e is not None and wyslane == [])

    dane = zamowienie()
    dane["selected_icon"] = "zla-ikona"
    sprawdz("9. zla ikona", blad(dane, wyjatek=kontakt.NiepoprawneWyzwanie) is not None)
    dane = zamowienie()
    dane["challenge_token"] = kontakt._zakoduj({"target": "wine", "options": ["wine"],
                                                "expires": 1, "nonce": "x"})
    dane["selected_icon"] = "wine"
    sprawdz("9. wygasly token", blad(dane, wyjatek=kontakt.NiepoprawneWyzwanie) is not None)


# --- 10–14 -------------------------------------------------------------------------

def test_konfiguracja_i_maile() -> None:
    sprawdz("10. opcje bez numeru konta", zamowienia.opcje() == {"przelew": False, "online": False})
    e = blad(zamowienie(platnosc="przelew"), wyjatek=zamowienia.PrzelewNiedostepny)
    sprawdz("10. przelew bez numeru konta -> PrzelewNiedostepny, bez wysylki", e is not None and wyslane == [])
    e = blad(zamowienie(platnosc="online"), wyjatek=zamowienia.PlatnoscOnlineNiedostepna)
    sprawdz("SPEC-014: online bez konfiguracji Saferpay -> PlatnoscOnlineNiedostepna, bez wysylki",
            e is not None and wyslane == [])

    os.environ["ZAMOWIENIA_NUMER_KONTA"] = "12 3456 7890"
    try:
        sprawdz("10. opcje z numerem konta", zamowienia.opcje() == {"przelew": True, "online": False})
        w = zloz(zamowienie(platnosc="przelew", uwagi="TAJNE UWAGI", termin="TAJNY TERMIN",
                            faktura={"nip": "6790174587", "nazwa": "TAJNA FIRMA", "adres": "A",
                                     "kod_pocztowy": "35-001", "miejscowosc": "Rzeszów"}))
        winnica, klient = wyslane
        sprawdz("13. mail do winnicy: adresat i Reply-To",
                winnica["do"] == "winnica@example.invalid" and winnica["reply_to"] == "anna@example.invalid")
        sprawdz("13. temat winnicy", winnica["temat"] == f"Nowe zamówienie {w['numer']} — 90,00 zł")
        sprawdz("13. winnica widzi uwagi i termin",
                "TAJNE UWAGI" in winnica["tresc"] and "TAJNY TERMIN" in winnica["tresc"])
        sprawdz("13. linia pozycji z VAT 5%",
                "6 × Sok winogronowy (750 ml)   15,00 zł   90,00 zł   (VAT 5%)" in winnica["tresc"])
        sprawdz("13. mail do klienta: adresat i Reply-To",
                klient["do"] == "anna@example.invalid" and klient["reply_to"] == "winnica@example.invalid")
        sprawdz("13. temat klienta", klient["temat"] == f"Winnica Kielna Góra — zamówienie {w['numer']}")
        sprawdz("13. klient bez uwag, terminu i faktury",
                all(t not in klient["tresc"] for t in ("TAJNE UWAGI", "TAJNY TERMIN", "TAJNA FIRMA")))
        sprawdz("13. przelew: numer konta, kwota, tytul",
                "nr konta: 12 3456 7890" in klient["tresc"] and f"tytuł: Zamówienie {w['numer']}" in klient["tresc"])
        sprawdz("13. link do regulaminu", "https://example.invalid/regulamin.html" in klient["tresc"])
        zloz(zamowienie(platnosc="gotowka"))
        sprawdz("13. gotowka: bez numeru konta",
                "nr konta" not in wyslane[1]["tresc"] and "gotówką przy odbiorze" in wyslane[1]["tresc"])
        for sposob, klient_txt, winnica_txt in (("blik", "BLIK-iem przy odbiorze", "Płatność: BLIK przy odbiorze"),
                                                ("karta", "kartą płatniczą przy odbiorze",
                                                 "Płatność: karta płatnicza przy odbiorze")):
            w = zloz(zamowienie(platnosc=sposob))
            sprawdz(f"13. {sposob}: zamowienie przyjete, bez numeru konta, opis w obu mailach",
                    w["platnosc"] == sposob and "nr konta" not in wyslane[1]["tresc"]
                    and klient_txt in wyslane[1]["tresc"] and winnica_txt in wyslane[0]["tresc"])
    finally:
        os.environ.pop("ZAMOWIENIA_NUMER_KONTA", None)

    awaria["winnica@example.invalid"] = kontakt.BrakKonfiguracji("brak")
    try:
        limit = zamowienia.Limit()
        e = blad(zamowienie(), wyjatek=kontakt.BrakKonfiguracji, limit=limit)
        sprawdz("11. brak SMTP: wyjatek i zero maili", e is not None and wyslane == [])
        sprawdz("11. nieudana wysylka nie zuzywa limitu", not limit._wszystkie)
    finally:
        awaria.clear()
    awaria["anna@example.invalid"] = kontakt.BladWysylki("x")
    try:
        w = zloz(zamowienie())
        sprawdz("11. mail do klienta nie wyszedl: 200 + ostrzezenie",
                w["ok"] is True and w["numer"] in w.get("ostrzezenie", ""))
    finally:
        awaria.clear()

    limit = zamowienia.Limit()
    for _ in range(5):
        zloz(zamowienie(), ip="198.51.100.9", limit=limit)
    sprawdz("12. 6. zamowienie z IP w oknie -> limit",
            blad(zamowienie(), wyjatek=zamowienia.PrzekroczonyLimit, ip="198.51.100.9", limit=limit) is not None)
    sprawdz("12. inne IP przechodzi", zloz(zamowienie(), ip="198.51.100.10", limit=limit)["ok"])
    limit_czas = zamowienia.Limit(na_ip=1, lacznie=30, okno=600)
    limit_czas.zarejestruj("a", teraz=1000)
    try:
        limit_czas.sprawdz("a", teraz=1601)
        po_oknie = True
    except zamowienia.PrzekroczonyLimit:
        po_oknie = False
    sprawdz("12. po oknie limit wraca", po_oknie)
    limit_laczny = zamowienia.Limit(na_ip=5, lacznie=2)
    limit_laczny.zarejestruj("a")
    limit_laczny.zarejestruj("b")
    try:
        limit_laczny.sprawdz("c")
        laczny = False
    except zamowienia.PrzekroczonyLimit:
        laczny = True
    sprawdz("12. limit laczny", laczny)
    sprawdz("12. IP za loopbackiem z ostatniego X-Forwarded-For",
            zamowienia.ip_klienta("127.0.0.1", "1.1.1.1, 2.2.2.2") == "2.2.2.2")
    sprawdz("12. IP spoza loopbacka ignoruje naglowek",
            zamowienia.ip_klienta("9.9.9.9", "1.1.1.1") == "9.9.9.9")

    sprawdz("14. format numeru", re.fullmatch(r"WKG-\d{6}-[0-9A-F]{4}", zamowienia.numer()) is not None)
    sprawdz("format stawki 8,5", zamowienia.stawka_tekst(Decimal("0.085")) == "8,5")
    sprawdz("format pojemnosci 1,5 l", zamowienia.pojemnosc_tekst(1500) == "1,5 l")


def test_dane_sprzedawcy() -> None:
    """SPEC-012: numer konta i dane w mailu z pliku edytowanego w panelu."""
    iban = "PL61 1090 1014 0000 0712 1981 2874"
    plik = sprzedawca.SPRZEDAWCA
    plik.write_text(json.dumps({**sprzedawca.DOMYSLNE, "numer_konta": iban,
                                "telefon": "+48 600 100 200", "nazwa": "Winnica Testowa",
                                "forma_prawna": "sp. z o.o."}), encoding="utf-8")
    os.environ.pop("ZAMOWIENIA_NUMER_KONTA", None)
    try:
        sprawdz("SPEC-012: opcje z numerem z panelu, bez env", zamowienia.opcje() == {"przelew": True, "online": False})
        w = zloz(zamowienie(platnosc="przelew"))
        klient = wyslane[1]["tresc"]
        sprawdz("SPEC-012: przelew na numer z panelu", f"nr konta: {iban}" in klient)
        sprawdz("SPEC-012: odbiorca przelewu = nazwa z panelu", "odbiorca: Winnica Testowa," in klient)
        sprawdz("SPEC-012: temat z nazwa z panelu",
                wyslane[1]["temat"] == f"Winnica Testowa — zamówienie {w['numer']}")
        sprawdz("SPEC-012: stopka maila z danymi z panelu",
                "Winnica Testowa (sp. z o.o.), Kielnarowa 303, 36-020 Tyczyn" in klient
                and "tel. +48 600 100 200" in klient)
        sprawdz("SPEC-012: adres odbioru z panelu",
                "Odbiór osobisty w winnicy: Kielnarowa 303, 36-020 Tyczyn." in klient)
        os.environ["ZAMOWIENIA_NUMER_KONTA"] = "99 9999"
        zloz(zamowienie(platnosc="przelew"))
        sprawdz("SPEC-012: numer z panelu ma pierwszenstwo przed env",
                f"nr konta: {iban}" in wyslane[1]["tresc"])
    finally:
        os.environ.pop("ZAMOWIENIA_NUMER_KONTA", None)
        plik.unlink(missing_ok=True)
    sprawdz("SPEC-012: bez pliku i env przelew wylaczony", zamowienia.opcje() == {"przelew": False, "online": False})


def main() -> int:
    test_cennik()
    test_ceny()
    test_pozycje()
    test_walidacja()
    test_konfiguracja_i_maile()
    test_dane_sprzedawcy()
    print(f"\n{'Wszystko OK' if not bledy else f'Bledow: {bledy}'}")
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
