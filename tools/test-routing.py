#!/usr/bin/env python3
"""Testy routingu wsgi.py bez instalowania Flaska.

Flask nie jest zainstalowany lokalnie (patrz AGENTS.md → Commands), a routing to jedyna
logika w tym pliku i akurat ta, ktora latwo zepsuc. Podstawiamy wiec atrape Flaska
i sprawdzamy same decyzje: ktory plik zostanie oddany i z jakim kodem.

Uruchomienie: python3 tools/test-routing.py
"""
import json
import re
import sys
import types
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent


# --- atrapa Flaska ----------------------------------------------------------
class _App:
    def __init__(self, *_, **__):
        self.wsgi_app = lambda environ, start_response: None
        self.config = {}

    def route(self, *_, **__):
        return lambda funkcja: funkcja

    def after_request(self, funkcja):
        return funkcja


class _Resp:
    def __init__(self, tresc, kod=200, naglowki=None):
        self.tresc, self.kod, self.headers = tresc, kod, dict(naglowki or {})

    # Strona glowna wysyla ETag i odpowiada warunkowo. Werkzeug robi to sam, atrapa
    # musi tylko nie wywrocic sie na wywolaniu.
    def add_etag(self):
        self.headers["ETag"] = "atrapa"

    def make_conditional(self, _zadanie):
        return self


class _Zadanie:
    authorization = None
    method = "GET"
    script_root = ""
    args = {}          # ?hero=... — ten zestaw testuje adresy bez parametrow

    def get_json(self, silent=False):
        return None


def _send_from_directory(katalog, sciezka):
    return _Resp(f"PLIK:{sciezka}")


flask = types.ModuleType("flask")
flask.Flask = _App
flask.Response = _Resp
flask.request = _Zadanie()
flask.send_from_directory = _send_from_directory
sys.modules["flask"] = flask

sys.path.insert(0, str(PROJEKT))
import wsgi  # noqa: E402  (import po podstawieniu atrapy)


def wynik(sciezka: str) -> tuple[str, int]:
    """Zwraca (oddany_plik, kod_http) dla danego adresu.

    Strona bledu nie idzie przez send_from_directory — wsgi.strona_404() czyta ja sama,
    zeby podmienic <base> na przedrostek wdrozenia. Rozpoznajemy ja po kodzie 404.
    """
    odpowiedz = wsgi.serve(sciezka)
    if isinstance(odpowiedz, tuple):
        odpowiedz, kod = odpowiedz[0], odpowiedz[1]
    else:
        kod = getattr(odpowiedz, "kod", 200)
    if isinstance(odpowiedz, _Resp):
        if kod == 404:
            return "404.html", 404
        return odpowiedz.tresc, kod
    return odpowiedz, kod


PRZYPADKI = [
    # adres,                          oczekiwany plik,               kod
    # "/" nie idzie przez send_from_directory (podmiana hero) — patrz sprawdz_hero()
    ("index.html",                    "index.html",                  200),
    ("wina/monarch.html",             "wina/monarch.html",           200),
    ("wina/soki.html",                "wina/soki.html",              200),
    # /data/wina.json obsluguje osobna trasa zywy_cennik(), nie catch-all — sprawdza to
    # tools/test-cennik-sciezka.py. Tutaj katalog data/ ma byc niedostepny.
    ("data/wina.json",                "404.html",                    404),
    ("data/wydarzenia.json",          "404.html",                    404),
    ("data/wydarzenia.json.bak",      "404.html",                    404),
    ("data/cokolwiek.txt",            "404.html",                    404),
    ("assets/js/produkty.js",         "assets/js/produkty.js",       200),
    ("sitemap.xml",                   "sitemap.xml",                 200),
    ("robots.txt",                    "robots.txt",                  200),
    # ladniejsze adresy bez rozszerzenia
    ("wina/monarch",                  "wina/monarch.html",           200),
    ("wina/monarch/",                 "wina/monarch.html",           200),
    # nieznane adresy: 404, a NIE strona glowna ze statusem 200
    ("wina/nie-ma-takiej-odmiany",    "404.html",                    404),
    ("wina/literowka.html",           "404.html",                    404),
    ("nie-ma-takiego-pliku.jpg",      "404.html",                    404),
    ("zupelnie/wymyslona/sciezka",    "404.html",                    404),
    # proby wyjscia poza katalog projektu
    ("../wsgi.py",                    "404.html",                    404),
    ("../../etc/passwd",              "404.html",                    404),
    # pliki, ktore NIE moga byc publiczne mimo ze leza w katalogu repozytorium
    ("wsgi.py",                       "404.html",                    404),
    ("AGENTS.md",                     "404.html",                    404),
    ("TODO.md",                       "404.html",                    404),
    ("CLAUDE.md",                     "404.html",                    404),
    ("tools/panel/serwer.py",         "404.html",                    404),
    ("tools/optimize-photos.py",      "404.html",                    404),
    (".git/config",                   "404.html",                    404),
    (".ai/GUARDRAILS.md",             "404.html",                    404),
    ("data/wina.json.bak",            "404.html",                    404),
    # a te musza dzialac dalej
    ("attached_assets/photos/winnica-panorama-01.jpg",
                                      "attached_assets/photos/winnica-panorama-01.jpg", 200),
    ("assets/css/custom.css",         "assets/css/custom.css",       200),
    ("filmy/README.md",               "filmy/README.md",             200),
    # panel jest za haslem: bez PANEL_UZYTKOWNIK/PANEL_HASLO_HASH nie istnieje.
    # Uwierzytelnianie sprawdza osobno tools/test-panel-auth.py
    ("tools/panel/panel.html",        "404.html",                    404),
    ("tools/panel/panel.css",         "404.html",                    404),
    ("tools/panel/panel.js",          "404.html",                    404),
    ("tools/panel/README.md",         "404.html",                    404),
    ("tools/panel",                   "404.html",                    404),
    ("tools",                         "404.html",                    404),
    ("404.html",                      "404.html",                    200),
    # wewnetrzna strona planu startu: serwowana, ale z X-Robots-Tag: noindex
    ("plan-startu.html",              "plan-startu.html",            200),
    # pytania do Wlasciciela: tylko /tools/panel/pytania-sklep.html za haslem
    ("pytania-sklep.html",            "404.html",                    404),
    ("tools/panel/pytania-sklep.html", "404.html",                   404),
    ("sklep.html",                    "sklep.html",                  200),
    ("noclegi.html",                  "noclegi.html",                200),
    ("odmiany-winogron.html",         "odmiany-winogron.html",       200),
    # regulamin.html i polityka-prywatnosci.html: publiczne od 2026-12-03, renderowane
    # z danymi sprzedawcy — sprawdza sprawdz_zamowienie() (nie ida przez send_from_directory)
    ("zamowienia.py",                 "404.html",                    404),
    # platnosci online (SPEC-014): strona wyniku publiczna (noindex — sprawdz_platnosci),
    # moduly i pliki zamowien z danymi osobowymi nigdy przez HTTP
    ("platnosc.html",                 "platnosc.html",               200),
    ("saferpay.py",                   "404.html",                    404),
    ("platnosci.py",                  "404.html",                    404),
    ("zamowienia_zapis.py",           "404.html",                    404),
    ("data/zamowienia/WKG-261208-ABCD.json", "404.html",             404),
    ("data/zamowienia",               "404.html",                    404),
]


def sprawdz_wydarzenia() -> int:
    """Trasa publiczna wydarzen: filtr dat dziala i nie mieszka w wsgi.py."""
    bledy = 0

    def sprawdz(opis, warunek):
        nonlocal bledy
        print(f"{'OK  ' if warunek else 'BLAD'}  {opis}")
        if not warunek:
            bledy += 1

    def wpis(ident, od, do):
        return {"id": ident, "tytul": ident, "tresc": "x", "data_od": od, "data_do": do}

    # Podstawiamy dane zamiast bawic sie zmienna srodowiskowa — interesuje nas trasa,
    # nie odczyt pliku (ten sprawdza tools/test-wydarzenia.py).
    oryginalne = wsgi.wydarzenia.wczytaj
    wsgi.wydarzenia.wczytaj = lambda: {"wydarzenia": [
        wpis("trwajace", "2000-01-01", "2100-01-01"),
        wpis("przyszle", "2099-01-01", "2099-01-02"),
        wpis("zakonczone", "2000-01-01", "2000-01-02"),
        # Zapowiedz: wydarzenie dopiero bedzie, ale publikacja juz ruszyla.
        dict(wpis("zapowiedziane", "2099-01-01", "2099-01-02"),
             data_publikacji_od="2000-01-01"),
    ]}
    try:
        odpowiedz = wsgi.zywe_wydarzenia()
        dane = json.loads(odpowiedz.tresc)
        widoczne = [w["id"] for w in dane["wydarzenia"]]
        sprawdz("trasa oddaje wpis aktywny i zapowiedziany",
                widoczne == ["trwajace", "zapowiedziane"])
        sprawdz("zapowiedz wychodzi na strone przed terminem wydarzenia",
                "zapowiedziane" in odpowiedz.tresc)
        sprawdz("wpis przyszly nie opuszcza serwera", "przyszle" not in odpowiedz.tresc)
        sprawdz("wpis zakonczony nie opuszcza serwera", "zakonczone" not in odpowiedz.tresc)
        sprawdz("odpowiedz ma no-store",
                odpowiedz.headers.get("Cache-Control") == "no-store")
        sprawdz("odpowiedz jest JSON-em",
                odpowiedz.headers.get("Content-Type", "").startswith("application/json"))
    finally:
        wsgi.wydarzenia.wczytaj = oryginalne

    # GUARDRAILS #3: wsgi.py poza panelem nie dostaje logiki biznesowej. Gdyby ktos
    # przeniosl filtr dat do handlera, ten test to wychwyci.
    zrodlo = (PROJEKT / "wsgi.py").read_text(encoding="utf-8")
    sprawdz("wsgi.py nie porownuje dat wydarzen",
            "data_od" not in zrodlo and "data_do" not in zrodlo)

    return bledy


def sprawdz_hero() -> int:
    """Strona glowna musi wskazac klatke hero juz w HTML-u, a ?hero nie moze klamac."""
    bledy = 0

    def sprawdz(opis, warunek):
        nonlocal bledy
        print(f"{'OK  ' if warunek else 'BLAD'}  {opis}")
        if not warunek:
            bledy += 1

    # --- siatka godzin: musi zgadzac sie z heroPeriodForHour() w assets/js/main.js ---
    for godzina, oczekiwana in ((0, "noc"), (5, "noc"), (6, "poranek"), (11, "poranek"),
                                (12, "dzien"), (17, "dzien"), (18, "zachod"),
                                (21, "zachod"), (22, "noc"), (23, "noc")):
        sprawdz(f"godzina {godzina:02d} → {oczekiwana}",
                wsgi._pora_hero(godzina) == oczekiwana)

    # --- zwykle wejscie na "/" ---
    wsgi.request.args = {}
    odpowiedz = wsgi.serve("")
    tresc = odpowiedz.tresc
    pora = wsgi._pora_hero_teraz()
    zdjecie = f"./attached_assets/photos/hero/{pora}.webp"
    sprawdz(f'"/" ma src na <img> ({pora})',
            f'<img id="hero-image" src="{zdjecie}"' in tresc)
    sprawdz('"/" ma preload na te sama klatke',
            f'<link rel="preload" as="image" href="{zdjecie}" fetchpriority="high">' in tresc)
    sprawdz('"/" nie zostawia nieuzytego znacznika',
            wsgi.HERO_KOTWICA_PRELOAD not in tresc)
    sprawdz('"/" nie preloaduje zdjecia zapasowego',
            'as="image" href="./attached_assets/photos/winnica-panorama-01.jpg"' not in tresc)
    sprawdz('"/" wymusza rewalidacje', odpowiedz.headers.get("Cache-Control") == "no-cache")
    sprawdz('"/" bez paska wyboru pory', "data-hero-kandydaci" not in tresc)

    # --- narzedzie pomiarowe ?hero= ---
    wsgi.request.args = {"hero": "noc"}
    tresc = wsgi.serve("").tresc
    sprawdz('?hero=noc podmienia klatke',
            '<img id="hero-image" src="./attached_assets/photos/hero/noc.webp"' in tresc)
    sprawdz('?hero=noc pokazuje pasek wyboru', "data-hero-kandydaci" in tresc)

    wsgi.request.args = {"hero": "../../etc/passwd"}
    tresc = wsgi.serve("").tresc
    # Uwaga na skrot: sam 'src="./attached_assets/photos/hero/' wystepuje takze w
    # data-poranek-src=... — kotwiczymy sie wiec na calym poczatku znacznika <img>.
    sprawdz("?hero z niedozwolona wartoscia nie podmienia niczego",
            f'{wsgi.HERO_KOTWICA_IMG} src=' not in tresc)
    sprawdz("?hero z niedozwolona wartoscia daje sam pasek",
            "data-hero-kandydaci" in tresc)
    wsgi.request.args = {}

    # --- kotwica przestala pasowac ---
    sprawdz("brak kotwicy → None, a nie po cichu ta sama tresc",
            wsgi._wstrzyknij_hero("<html>bez hero</html>", "noc") is None)
    sprawdz("podwojna kotwica tez → None",
            wsgi._wstrzyknij_hero(wsgi.HERO_KOTWICA_IMG * 2 + wsgi.HERO_KOTWICA_PRELOAD,
                                  "noc") is None)
    return bledy


def sprawdz_slowo() -> int:
    """?slowo= podmienia slowo bazowe w hero (dzis "Kraftowe"), a "/" zostaje bez zmian."""
    bledy = 0

    def sprawdz(opis, warunek):
        nonlocal bledy
        print(f"{'OK  ' if warunek else 'BLAD'}  {opis}")
        if not warunek:
            bledy += 1

    # --- zwykle "/" bez parametru ---
    wsgi.request.args = {}
    tresc = wsgi.serve("").tresc
    sprawdz('"/" zostaje przy "Kraftowe wina"', "Kraftowe wina" in tresc)
    sprawdz('"/" bez paska slowa', "data-slowo-kandydaci" not in tresc)

    # --- ?slowo= z nieznana wartoscia: sam pasek, bez podmiany (jak ?hero=1) ---
    for wartosc in ("1", "cokolwiek"):
        wsgi.request.args = {"slowo": wartosc}
        tresc = wsgi.serve("").tresc
        sprawdz(f"?slowo={wartosc} pokazuje pasek", "data-slowo-kandydaci" in tresc)
        sprawdz(f"?slowo={wartosc} nie podmienia tresci", "Kraftowe wina" in tresc)

    # --- ?slowo=tradycyjne / rzemieslicze: realna podmiana ---
    wsgi.request.args = {"slowo": "tradycyjne"}
    tresc = wsgi.serve("").tresc
    sprawdz("?slowo=tradycyjne → 'Tradycyjne wina'", "Tradycyjne wina" in tresc)
    sprawdz("?slowo=tradycyjne usuwa 'Kraftowe wina'", "Kraftowe wina" not in tresc)
    sprawdz("?slowo=tradycyjne pokazuje pasek", "data-slowo-kandydaci" in tresc)

    wsgi.request.args = {"slowo": "rzemieslicze"}
    tresc = wsgi.serve("").tresc
    sprawdz("?slowo=rzemieslicze → 'Rzemieślnicze wina'", "Rzemieślnicze wina" in tresc)

    # --- ?hero= i ?slowo= razem: obie podmiany, oba paski ---
    wsgi.request.args = {"hero": "noc", "slowo": "tradycyjne"}
    tresc = wsgi.serve("").tresc
    sprawdz("?hero=noc&slowo=tradycyjne podmienia klatke",
            '<img id="hero-image" src="./attached_assets/photos/hero/noc.webp"' in tresc)
    sprawdz("?hero=noc&slowo=tradycyjne podmienia slowo", "Tradycyjne wina" in tresc)
    sprawdz("?hero=noc&slowo=tradycyjne ma oba paski",
            "data-hero-kandydaci" in tresc and "data-slowo-kandydaci" in tresc)
    wsgi.request.args = {}

    # --- brak slowa bazowego w tresci → None (nie po cichu ta sama tresc) ---
    sprawdz("brak slowa bazowego → None",
            wsgi._wstrzyknij_slowo("<p>bez slowa</p>", "tradycyjne") is None)
    sprawdz("wariant rowny slowu bazowemu → tresc bez zmian",
            wsgi._wstrzyknij_slowo("<p>Kraftowe</p>", "kraftowe") == "<p>Kraftowe</p>")
    return bledy


def sprawdz_uploads_dowiazanie() -> int:
    """Produkcja: attached_assets/uploads -> dane/uploads poza repo (SPEC-009).

    Plik za tym jednym dowiazaniem ma byc publiczny; kazde inne dowiazanie wychodzace poza
    STATIC_ROOT — nadal 404. Wczesniej _plik() odrzucal takze uploads (404 po udanym wgraniu).
    """
    import tempfile
    bledy = 0

    def sprawdz(opis, warunek):
        nonlocal bledy
        print(f"{'OK  ' if warunek else 'BLAD'}  {opis}")
        if not warunek:
            bledy += 1

    poprzedni = wsgi.STATIC_ROOT
    with tempfile.TemporaryDirectory() as tmp:
        baza = Path(tmp)
        korzen = baza / "app"
        (korzen / "attached_assets" / "photos").mkdir(parents=True)
        dane = baza / "dane" / "uploads"
        dane.mkdir(parents=True)
        (dane / "mapa.webp").write_bytes(b"RIFF")
        (dane / ".ukryty.jpg").write_bytes(b"x")
        (korzen / "attached_assets" / "uploads").symlink_to(dane, target_is_directory=True)
        pokoje = baza / "dane" / "pokoje"
        pokoje.mkdir(parents=True)
        (pokoje / "salon-thumb.jpg").write_bytes(b"x")
        (korzen / "attached_assets" / "pokoje").symlink_to(pokoje, target_is_directory=True)
        sekret = baza / "sekret"
        sekret.mkdir()
        (sekret / "tajne.jpg").write_bytes(b"x")
        (korzen / "attached_assets" / "photos" / "wyciek").symlink_to(sekret, target_is_directory=True)
        wsgi.STATIC_ROOT = korzen
        try:
            sprawdz("uploads za dowiązaniem: 200",
                    wynik("attached_assets/uploads/mapa.webp") == ("PLIK:attached_assets/uploads/mapa.webp", 200))
            sprawdz("pokoje za dowiązaniem: 200",
                    wynik("attached_assets/pokoje/salon-thumb.jpg") == ("PLIK:attached_assets/pokoje/salon-thumb.jpg", 200))
            sprawdz("pokoje/../ do obcego dowiązania: 404",
                    wynik("attached_assets/pokoje/../photos/wyciek/tajne.jpg")[1] == 404)
            sprawdz("obce dowiązanie poza repo: 404",
                    wynik("attached_assets/photos/wyciek/tajne.jpg")[1] == 404)
            sprawdz("uploads/../ do obcego dowiązania: 404",
                    wynik("attached_assets/uploads/../photos/wyciek/tajne.jpg")[1] == 404)
            sprawdz("ukryty plik w uploads: 404", wynik("attached_assets/uploads/.ukryty.jpg")[1] == 404)
            sprawdz("nieistniejący plik w uploads: 404", wynik("attached_assets/uploads/brak.jpg")[1] == 404)
        finally:
            wsgi.STATIC_ROOT = poprzedni
    return bledy


def sprawdz_zamowienie() -> int:
    """Trasy zamowien (SPEC-011): handler tylko mapuje wyjatki zamowienia.py na kody."""
    bledy = 0

    def sprawdz(opis, warunek):
        nonlocal bledy
        print(f"{'OK  ' if warunek else 'BLAD'}  {opis}")
        if not warunek:
            bledy += 1

    zadanie = wsgi.request
    zadanie.content_length = None
    zadanie.headers = {"X-Forwarded-For": "203.0.113.7, 198.51.100.2"}
    zadanie.remote_addr = "127.0.0.1"
    zadanie.host_url = "https://example.invalid/"
    zadanie.get_json = lambda silent=False: {"pozycje": []}

    odp = wsgi.zamowienie_opcje()
    sprawdz("opcje: JSON z kluczem przelew", "przelew" in json.loads(odp.tresc))

    oryginalne = wsgi.zamowienia.zloz
    oryginalny_sprzedawca = wsgi.sprzedawca.wczytaj
    wsgi.sprzedawca.wczytaj = lambda: {**wsgi.sprzedawca.DOMYSLNE, "telefon": "+48 600 100 200"}
    przekazane = {}

    def atrapa_ok(dane, ip, adres):
        przekazane.update(ip=ip, adres=adres)
        return {"ok": True, "numer": "WKG-000000-0000"}

    try:
        wsgi.zamowienia.zloz = atrapa_ok
        # Dostep testowy ?koszyk=test: bez ciasteczka 403, zanim zloz() zostanie wywolane.
        # Sprawdzane przy wlaczonej bramce niezaleznie od stanu przelacznika w repo.
        tylko_test = wsgi.zamowienia.ZAMOWIENIA_TYLKO_TEST
        wsgi.zamowienia.ZAMOWIENIA_TYLKO_TEST = True
        zadanie.cookies = {}
        odp = wsgi.zamowienie()
        sprawdz("bez ciasteczka testu: 403 i zloz() nie wolane",
                odp.kod == 403 and not przekazane)
        wsgi.zamowienia.ZAMOWIENIA_TYLKO_TEST = False
        odp = wsgi.zamowienie()
        sprawdz("po starcie bez ciasteczka: 200",
                odp.kod == 200 and przekazane)
        przekazane.clear()
        wsgi.zamowienia.ZAMOWIENIA_TYLKO_TEST = tylko_test
        zadanie.cookies = {wsgi.zamowienia.CIASTECZKO_TESTU: "test"}
        odp = wsgi.zamowienie()
        sprawdz("sukces: 200", odp.kod == 200)
        sprawdz("IP z ostatniego X-Forwarded-For za loopbackiem", przekazane["ip"] == "198.51.100.2")
        sprawdz("adres strony z hosta i przedrostka", przekazane["adres"] == "https://example.invalid/")

        for wyjatek, kod, opis in (
            (wsgi.kontakt.NiepoprawneWyzwanie("x"), 400, "wyzwanie"),
            (wsgi.kontakt.SpamRequest("x"), 400, "spam"),
            (wsgi.zamowienia.NiepoprawneZamowienie("x", "klient.email"), 400, "walidacja"),
            (wsgi.zamowienia.PrzekroczonyLimit("x"), 429, "limit"),
            (wsgi.zamowienia.PrzelewNiedostepny("x"), 503, "przelew bez konta"),
            (wsgi.kontakt.BrakKonfiguracji("x"), 503, "brak SMTP"),
            (wsgi.kontakt.BladWysylki("x"), 503, "blad wysylki"),
        ):
            def rzuc(*_, w=wyjatek):
                raise w
            wsgi.zamowienia.zloz = rzuc
            odp = wsgi.zamowienie()
            tresc = json.loads(odp.tresc)
            sprawdz(f"{opis}: {kod}", odp.kod == kod and tresc["ok"] is False)
            if opis == "wyzwanie":
                sprawdz("wyzwanie: kod challenge", tresc.get("kod") == "challenge")
            if opis == "brak SMTP":
                sprawdz("503: telefon z danych sprzedawcy (panel)",
                        "+48 600 100 200" in tresc["komunikat"])
            if opis == "limit":
                sprawdz("429: telefon z danych sprzedawcy (panel)",
                        "+48 600 100 200" in tresc["komunikat"])
            if opis == "walidacja":
                sprawdz("walidacja: pole w odpowiedzi", tresc.get("pole") == "klient.email")

        zadanie.get_json = lambda silent=False: None
        sprawdz("nieczytelne cialo: 400", wsgi.zamowienie().kod == 400)
        zadanie.content_length = 10 ** 6
        sprawdz("za duze cialo: 413", wsgi.zamowienie().kod == 413)
    finally:
        wsgi.zamowienia.zloz = oryginalne
        wsgi.sprzedawca.wczytaj = oryginalny_sprzedawca
        zadanie.content_length = None
        zadanie.get_json = lambda silent=False: None

    # SPEC-012: regulamin i polityka z danymi sprzedawcy z panelu (po starcie sklepu publiczne).
    oryginalny_sprzedawca = wsgi.sprzedawca.wczytaj
    wsgi.sprzedawca.wczytaj = lambda: {**wsgi.sprzedawca.DOMYSLNE, "telefon": "+48 600 100 200",
                                       "email": "nowy@example.invalid"}
    try:
        for strona in ("regulamin.html", "polityka-prywatnosci.html"):
            odp = wsgi.serve(strona)
            sprawdz(f"{strona}: publiczna (200) od 2026-12-03", getattr(odp, "kod", None) == 200)
            sprawdz(f"{strona}: ramka SZKIC", "SZKIC — do przeglądu prawnika" in odp.tresc)
            sprawdz(f"{strona}: telefon z panelu",
                    'data-sprzedawca="telefon">+48 600 100 200<' in odp.tresc)
            sprawdz(f"{strona}: e-mail z panelu (tresc i mailto)",
                    'href="mailto:nowy@example.invalid">nowy@example.invalid<' in odp.tresc)
            sprawdz(f"{strona}: stary telefon tylko w stopce (poza zakresem)",
                    odp.tresc.count("+48 788 058 533") == 1)
            sprawdz(f"{strona}: no-cache", odp.headers.get("Cache-Control") == "no-cache")
            sprawdz(f"{strona}: noindex do przegladu prawnika",
                    odp.headers.get("X-Robots-Tag", "").startswith("noindex"))
        sprawdz("regulamin: pusta forma prawna zostawia placeholder",
                'data-sprzedawca="forma_prawna">[UZUPEŁNIA PRAWNIK]<' in wsgi.serve("regulamin.html").tresc)
    finally:
        wsgi.sprzedawca.wczytaj = oryginalny_sprzedawca

    zrodlo = (PROJEKT / "wsgi.py").read_text(encoding="utf-8")
    sprawdz("wsgi.py nie liczy cen zamowienia (GUARDRAILS #3)",
            "cena_brutto" not in zrodlo and "rabat_procent" not in zrodlo)
    return bledy


def sprawdz_koszyk_na_stronach() -> int:
    """SPEC-013: koszyk na 14 stronach — ikona, komplet ikon, brak statycznego panelu."""
    bledy = 0

    def sprawdz(opis, warunek):
        nonlocal bledy
        print(f"{'OK  ' if warunek else 'BLAD'}  {opis}")
        if not warunek:
            bledy += 1

    ikony = ("bag", "close", "minus", "plus", "cart", "wine", "sprout", "square",
             "users", "map-pin", "clock", "mail")
    strony = ["index.html", "sklep.html", "noclegi.html", "odmiany-winogron.html",
              "regulamin.html", "polityka-prywatnosci.html", "platnosc.html"]
    strony += sorted(p.relative_to(PROJEKT).as_posix() for p in (PROJEKT / "wina").glob("*.html"))
    sprawdz("15 stron z koszykiem (SPEC-014: + platnosc.html)", len(strony) == 15)
    for strona in strony:
        tresc = (PROJEKT / strona).read_text(encoding="utf-8")
        brak = [i for i in ikony if f'<symbol id="icon-{i}"' not in tresc]
        # Kolejnosc znacznikow <script> (nie pierwsze wzmianki — "main.js" bywa w komentarzach).
        produkty = tresc.find('assets/js/produkty.js" defer></script>')
        main_js = tresc.find('assets/js/main.js" defer></script>')
        sprawdz(f"{strona}: #cart-button, komplet ikon, bez statycznego panelu, produkty.js przed main.js",
                'id="cart-button"' in tresc and not brak and 'id="cart-panel"' not in tresc
                and -1 < produkty < main_js)
        if brak:
            print(f"        brak ikon: {', '.join(brak)}")
    js = (PROJEKT / "assets" / "js" / "main.js").read_text(encoding="utf-8")
    sprawdz("main.js: szablon panelu i initKoszyk",
            'id="cart-panel"' in js and "function initKoszyk" in js and "function htmlPaneluKoszyka" in js)
    for strona in ("404.html", "plan-startu.html"):
        sprawdz(f"{strona}: bez koszyka", 'id="cart-button"' not in (PROJEKT / strona).read_text(encoding="utf-8"))
    return bledy


def sprawdz_platnosci() -> int:
    """SPEC-014: strona wyniku noindex, trasy platnosci cienkie (GUARDRAILS granica #3)."""
    bledy = 0

    def sprawdz(opis, warunek):
        nonlocal bledy
        print(f"{'OK  ' if warunek else 'BLAD'}  {opis}")
        if not warunek:
            bledy += 1

    sprawdz("platnosc.html: noindex", "platnosc.html" in wsgi.PLIKI_NIEINDEKSOWANE)
    tresc = (PROJEKT / "platnosc.html").read_text(encoding="utf-8")
    sprawdz("platnosc.html: meta noindex i #platnosc-wynik",
            'name="robots" content="noindex' in tresc and 'id="platnosc-wynik"' in tresc)
    zrodlo = (PROJEKT / "wsgi.py").read_text(encoding="utf-8")
    sprawdz("wsgi.py: bez wywolan Saferpay i zapisu zamowien (tylko platnosci.potwierdz)",
            "saferpay." not in zrodlo and "zamowienia_zapis" not in zrodlo
            and zrodlo.count("platnosci.potwierdz(") == 2)
    # Dostep testowy ?koszyk=test: przelacznik frontu i serwera zawsze w tej samej pozycji,
    # inaczej koszyk widac, a zamowienia nie przechodza (albo na odwrot).
    js = (PROJEKT / "assets" / "js" / "main.js").read_text(encoding="utf-8")
    front = re.search(r"^const KOSZYK_TYLKO_TEST = (true|false);", js, re.M)
    sprawdz("KOSZYK_TYLKO_TEST (main.js) == ZAMOWIENIA_TYLKO_TEST (zamowienia.py)",
            front is not None and (front.group(1) == "true") == wsgi.zamowienia.ZAMOWIENIA_TYLKO_TEST)
    sprawdz("ta sama nazwa ciasteczka testu w main.js i zamowienia.py",
            f'const CIASTECZKO_TESTU = "{wsgi.zamowienia.CIASTECZKO_TESTU}";' in js)
    return bledy


def main() -> int:
    bledy = 0
    for sciezka, oczekiwany_plik, oczekiwany_kod in PRZYPADKI:
        plik, kod = wynik(sciezka)
        plik = plik.removeprefix("PLIK:")
        ok = plik == oczekiwany_plik and kod == oczekiwany_kod
        status = "OK  " if ok else "BLAD"
        print(f"{status}  /{sciezka:<32} → {plik} [{kod}]")
        if not ok:
            print(f"        oczekiwano: {oczekiwany_plik} [{oczekiwany_kod}]")
            bledy += 1

    # Strona bledu musi dostac <base> zgodny z przedrostkiem wdrozenia, bo bywa serwowana
    # pod dowolnie gleboka sciezka — inaczej szuka CSS i JS w zlym miejscu.
    for przedrostek, oczekiwany_base in (("", '<base href="/">'),
                                         ("/winnicakielnagora.pl", '<base href="/winnicakielnagora.pl/">')):
        wsgi.request.script_root = przedrostek
        tresc = wsgi.strona_404().tresc
        opis = przedrostek or "korzen domeny"
        ok = oczekiwany_base in tresc
        print(f"{'OK  ' if ok else 'BLAD'}  404 pod {opis}: {oczekiwany_base}")
        if not ok:
            bledy += 1
        if 'href="/assets' in tresc or 'src="/assets' in tresc:
            print("BLAD  404 ma sciezki bezwzgledne od korzenia hosta")
            bledy += 1
    wsgi.request.script_root = ""

    bledy += sprawdz_hero()
    bledy += sprawdz_slowo()
    bledy += sprawdz_wydarzenia()
    bledy += sprawdz_uploads_dowiazanie()
    bledy += sprawdz_zamowienie()
    bledy += sprawdz_koszyk_na_stronach()
    bledy += sprawdz_platnosci()

    print("\nWSZYSTKIE TESTY PRZESZLY" if bledy == 0 else f"\n{bledy} TESTOW NIE PRZESZLO")
    return 0 if bledy == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
