import gzip
import hashlib
import hmac
import json
import os
import sys
from datetime import datetime
from hashlib import pbkdf2_hmac
from pathlib import Path

from flask import Flask, Response, request, send_from_directory

import cennik
import galeria
import kontakt
import sprzedawca
import wydarzenia
import zamowienia
import o_nas_galeria
import platnosci

BASE = Path(__file__).parent
STATIC_CANDIDATES = [BASE / "dist" / "public", BASE]  # wybierz dist/public po buildzie, inaczej katalog repo
STATIC_ROOT = next((p for p in STATIC_CANDIDATES if p.exists()), BASE)

app = Flask(__name__, static_folder=None)  # statyki wydajemy sami, przez serve()
# Globalny limit = najwiekszy dozwolony upload (panel, za haslem, SPEC-009). Jedyna publiczna
# trasa POST, /api/contact, sama pilnuje swojego limitu kontakt.MAX_CIAZAR_ZADANIA (16 KB).
app.config["MAX_CONTENT_LENGTH"] = galeria.MAX_WGRYWANIE


# Witryna bywa serwowana pod podsciezka (dev stoi pod /winnicakielnagora.pl/). Jesli proxy
# nie obcina przedrostka, trasy zapisane od korzenia nie dopasuja sie do niczego. Ta warstwa
# obcina go sama, gdy ustawisz SCIEZKA_BAZOWA; honoruje tez SCRIPT_NAME, ktory wysyla
# wiekszosc poprawnie skonfigurowanych proxy.
SCIEZKA_BAZOWA = "/" + os.environ.get("SCIEZKA_BAZOWA", "").strip().strip("/")


class ObetnijPrzedrostek:
    def __init__(self, aplikacja):
        self.aplikacja = aplikacja

    def __call__(self, environ, start_response):
        przedrostek = environ.get("SCRIPT_NAME") or (
            SCIEZKA_BAZOWA if SCIEZKA_BAZOWA != "/" else ""
        )
        sciezka = environ.get("PATH_INFO", "")
        if przedrostek and sciezka.startswith(przedrostek):
            environ["PATH_INFO"] = sciezka[len(przedrostek):] or "/"
            environ["SCRIPT_NAME"] = przedrostek
        return self.aplikacja(environ, start_response)


app.wsgi_app = ObetnijPrzedrostek(app.wsgi_app)


# Katalogiem statycznym jest caly katalog repozytorium, wiec bez tej listy publicznie
# dostepne bylyby takze wsgi.py, AGENTS.md, TODO.md, tools/ oraz .git/ z cala historia.
# Wpuszczamy tylko to, co ma trafic do przegladarki.
PLIKI_PUBLICZNE = {"index.html", "404.html", "sitemap.xml", "robots.txt", "favicon.ico",
                   "favicon.svg", "plan-startu.html", "sklep.html", "noclegi.html",
                   "odmiany-winogron.html", "regulamin.html", "polityka-prywatnosci.html",
                   "platnosc.html"}
# `data` nie ma tu wpisu celowo: /data/wina.json obsluguje osobna trasa, ktora czyta
# plik roboczy spoza katalogu wdrozenia.
KATALOGI_PUBLICZNE = {"assets", "attached_assets", "wina", "filmy"}
# Z calego tools/ dostepne sa wylacznie te trzy pliki — i to za haslem (patrz PANEL_*).
PLIKI_PANELU = {"tools/panel/panel.html", "tools/panel/panel.css", "tools/panel/panel.js"}
# Serwowane publicznie, ale z X-Robots-Tag: noindex — wewnetrzna strona planu startu
# ma byc osiagalna z linku, nie z wyszukiwarki (decyzja Wlasciciela 2026-09-08).
# Regulamin i polityka: publiczne od 2026-12-03 jako SZKIC (ramka w tresci) — noindex do
# przegladu prawnika (decyzja Wlasciciela; SPEC-011 sekcja 8). Po przegladzie usunac stad.
# platnosc.html — strona wyniku platnosci online (SPEC-014), bez sensu w wyszukiwarce; zostaje.
PLIKI_NIEINDEKSOWANE = {"plan-startu.html", "regulamin.html", "polityka-prywatnosci.html",
                        "platnosc.html"}
# Strony wewnetrzne tylko dla zalogowanych do panelu. Leza w korzeniu repo, ale nie ma ich
# w PLIKI_PUBLICZNE, wiec pod wlasnym adresem daja 404 — osiagalne wylacznie jako
# /tools/panel/<plik>, za tym samym Basic Auth co panel. Osobny zbior, a nie PLIKI_PANELU:
# tamten zostaje przy trzech plikach interfejsu (GUARDRAILS BLOCK #9).
STRONY_ZA_HASLEM = {"pytania-sklep.html"}


def _publiczna(wzgledna: Path) -> bool:
    czesci = wzgledna.parts
    if not czesci or any(czesc.startswith(".") for czesc in czesci):
        return False
    if wzgledna.suffix == ".bak":
        return False
    if len(czesci) == 1:
        return czesci[0] in PLIKI_PUBLICZNE
    return czesci[0] in KATALOGI_PUBLICZNE


# --- kompresja i cache --------------------------------------------------------
# Wlasciwym miejscem na kompresje jest nginx (gzip_types), ale tamten blok trzeba bylo
# dopisac recznie i przy odtwarzaniu konfiguracji od zera latwo o tym zapomniec. To jest
# zabezpieczenie: dziala niezaleznie od konfiguracji serwera i nie dokłada zaleznosci —
# `gzip` jest w bibliotece standardowej.
TYPY_KOMPRESOWANE = ("text/", "application/javascript", "application/json", "image/svg+xml")
MIN_DO_KOMPRESJI = 1024
_kompresja_cache: dict[tuple[str, float], bytes] = {}

# Ile przegladarka moze trzymac zasob. HTML zostaje swiezy, bo to on wskazuje wersje
# pozostalych plikow. Cennik ma wlasny no-store — ceny zmieniaja sie panelem.
CACHE_WG_ROZSZERZENIA = {
    ".jpg": "public, max-age=2592000",
    ".png": "public, max-age=2592000",
    ".webp": "public, max-age=2592000",
    ".svg": "public, max-age=2592000",
    ".ico": "public, max-age=2592000",
    ".woff2": "public, max-age=2592000",
}

# CSS i JS celowo BEZ max-age. Nazwy plikow nie zawieraja skrotu tresci, wiec kazde
# max-age oznacza, ze po wdrozeniu czesc uzytkownikow siedzi na starym wygladzie —
# przy aktywnie zmienianym projekcie to realny problem, sprawdzony na wlasnej skorze.
# send_from_directory wysyla ETag, wiec powrot to warunkowe zadanie i 304 bez ciala.
# Dluzszy cache dopiero razem ze stemplowaniem wersji (?v=skrot) — TODO.md #35.


def _mozna_skompresowac(odpowiedz) -> bool:
    if odpowiedz.status_code != 200 or "Content-Encoding" in odpowiedz.headers:
        return False
    if "gzip" not in (request.headers.get("Accept-Encoding") or ""):
        return False
    typ = (odpowiedz.headers.get("Content-Type") or "").split(";")[0]
    return typ.startswith(TYPY_KOMPRESOWANE)


@app.after_request
def kompresuj(odpowiedz):
    odpowiedz.headers.setdefault("Vary", "Accept-Encoding")
    if not _mozna_skompresowac(odpowiedz):
        return odpowiedz
    # send_file zwraca odpowiedz w trybie strumieniowym — get_data() rzuca wtedy
    # wyjatkiem. Trzeba go najpierw wylaczyc, inaczej kazdy plik tekstowy konczy sie 500.
    odpowiedz.direct_passthrough = False
    dane = odpowiedz.get_data()
    if len(dane) < MIN_DO_KOMPRESJI:
        return odpowiedz
    odpowiedz.set_data(gzip.compress(dane, 6))
    odpowiedz.headers["Content-Encoding"] = "gzip"
    odpowiedz.headers["Content-Length"] = str(len(odpowiedz.get_data()))
    return odpowiedz


def _plik(sciezka: str) -> str | None:
    """Zwraca sciezke wzgledna, jesli wskazuje istniejacy, publiczny plik w STATIC_ROOT.

    resolve() rozwija dowiazania symboliczne przed sprawdzeniem — samo obciecie ".."
    nie wystarcza.
    """
    if not sciezka:
        return None
    kandydat = (STATIC_ROOT / sciezka).resolve()
    korzen = STATIC_ROOT.resolve()
    if not kandydat.is_file():
        return None
    if kandydat.is_relative_to(korzen):
        wzgledna = kandydat.relative_to(korzen)
        return str(wzgledna) if _publiczna(wzgledna) else None

    # Jedyny wyjatek: attached_assets/uploads i attached_assets/pokoje sa na produkcji
    # dowiazaniami do dane/ poza wdrozeniem (SPEC-009, SPEC-010), wiec po resolve() leza poza
    # STATIC_ROOT. Przepuszczamy je tylko, gdy sciezka LEKSYKALNIE zaczyna sie od jednego z
    # tych katalogow i plik lezy w jego rozwinietym celu. Kazde inne dowiazanie poza repo — 404.
    leksykalna = Path(sciezka)
    if (leksykalna.is_absolute()
            or any(czesc in ("", ".", "..") for czesc in leksykalna.parts)
            or len(leksykalna.parts) < 3
            or leksykalna.parts[0] != "attached_assets"
            or leksykalna.parts[1] not in galeria.KATALOGI_ZEWNETRZNE):
        return None
    zewnetrzny = (STATIC_ROOT / "attached_assets" / leksykalna.parts[1]).resolve()
    if not kandydat.is_relative_to(zewnetrzny):
        return None
    return str(leksykalna) if _publiczna(leksykalna) else None


# --- panel redakcyjny na produkcji ---------------------------------------------
# Wlacza sie WYLACZNIE gdy ustawione sa PANEL_UZYTKOWNIK i PANEL_HASLO_HASH.
# Bez nich kazde /tools/panel/... dostaje 404, jakby panelu nie bylo — brak
# konfiguracji nie moze przypadkiem odslonic zapisu do pliku.
#
# Hash generujesz poleceniem:  python3 tools/panel/haslo.py
PANEL_UZYTKOWNIK = os.environ.get("PANEL_UZYTKOWNIK", "").strip()
PANEL_HASLO_HASH = os.environ.get("PANEL_HASLO_HASH", "").strip()
PANEL_ITERACJE = 240_000


def _powod_wylaczenia() -> str:
    """Pusty napis = panel dziala. Inaczej krotkie wyjasnienie, co jest nie tak.

    Sam fakt, ze zmienne sa niepuste, nie wystarcza: przy przekazywaniu ich przez
    EXTRA_SYSTEMD_ENV latwo o wartosc obcieta na spacji. Taki hash nigdy nie pasuje
    do zadnego hasla, a panel udawalby sprawny.
    """
    if not PANEL_UZYTKOWNIK:
        return "brak PANEL_UZYTKOWNIK"
    if not PANEL_HASLO_HASH:
        return "brak PANEL_HASLO_HASH"
    czesci = PANEL_HASLO_HASH.split(":")
    if len(czesci) != 2:
        return "PANEL_HASLO_HASH nie ma formatu sol:hash — czy wartosc nie urwala sie na spacji?"
    sol_hex, hash_hex = czesci
    if len(sol_hex) < 32 or len(hash_hex) < 64:
        return "PANEL_HASLO_HASH jest za krotki — wyglada na obciety"
    try:
        bytes.fromhex(sol_hex)
        bytes.fromhex(hash_hex)
    except ValueError:
        return "PANEL_HASLO_HASH nie jest szesnastkowy"
    return ""


def panel_wlaczony() -> bool:
    return not _powod_wylaczenia()


def _haslo_zgodne(uzytkownik: str, haslo: str) -> bool:
    """Porownanie odporne na pomiar czasu. Format hasha: sol:hash (obie czesci szesnastkowo).

    Separator to dwukropek, a nie dolar — hash przechodzi przez plik .env czytany przez
    basha i przez Environment= w unicie systemd, gdzie "$" ma wlasne znaczenie.
    """
    try:
        sol_hex, oczekiwany_hex = PANEL_HASLO_HASH.split(":", 1)
        sol = bytes.fromhex(sol_hex)
    except ValueError:
        return False
    policzony = pbkdf2_hmac("sha256", haslo.encode("utf-8"), sol, PANEL_ITERACJE)
    zgodny_uzytkownik = hmac.compare_digest(uzytkownik, PANEL_UZYTKOWNIK)
    zgodne_haslo = hmac.compare_digest(policzony.hex(), oczekiwany_hex)
    return zgodny_uzytkownik and zgodne_haslo


def _prosba_o_haslo():
    return Response(
        "Panel moderacyjny wymaga logowania.", 401,
        {"WWW-Authenticate": 'Basic realm="Panel cennika", charset="UTF-8"'},
    )


def _zalogowany() -> bool:
    dane = request.authorization
    return bool(dane and dane.username and dane.password
                and _haslo_zgodne(dane.username, dane.password))


def _json(dane: dict, kod: int = 200):
    return Response(json.dumps(dane, ensure_ascii=False), kod,
                    {"Content-Type": "application/json; charset=utf-8",
                     "Cache-Control": "no-store"})


@app.route("/zdrowie")
def zdrowie():
    """Punkt kontrolny: czy dziala TEN kod, a nie starsza kopia w pamieci procesu.

    Zwraca skrot z wsgi.py i cennik.py. Porownaj z wynikiem lokalnego:
        python3 -c "import hashlib,pathlib; print(hashlib.sha256(b''.join(pathlib.Path(p).read_bytes() for p in ('wsgi.py','cennik.py'))).hexdigest()[:12])"
    Rozne wartosci = serwer trzyma inny kod, niz jest w repozytorium.
    """
    znacznik = hashlib.sha256(
        b"".join((BASE / p).read_bytes()
                 for p in ("wsgi.py", "cennik.py", "wydarzenia.py"))
    ).hexdigest()[:12]
    powod = _powod_wylaczenia()
    odpowiedz = {
        "ok": True,
        "znacznik_kodu": znacznik,
        "panel_wlaczony": not powod,
        "cennik": str(cennik.CENNIK),
        "wydarzenia": str(wydarzenia.WYDARZENIA),
        # Gdzie fizycznie laduja zdjecia z panelu: po resolve() dowiazanie pokazuje cel
        # (…/dane/uploads), zwykly katalog — sciezke w app/. Brak katalogu zaznaczamy wprost.
        "uploads": str(galeria.uploads().resolve()) if galeria.uploads().exists()
                   else f"brak katalogu: {galeria.uploads()}",
        "pokoje": str(galeria.pokoje_katalog().resolve()) if galeria.pokoje_katalog().exists()
                  else f"brak katalogu: {galeria.pokoje_katalog()}",
        "sciezka_bazowa": SCIEZKA_BAZOWA,
    }
    if powod:
        # Sam powod, nigdy wartosc hasha.
        odpowiedz["panel_powod"] = powod
    # Platnosci online (SPEC-014): czy opcja jest widoczna, a jesli nie — dlaczego.
    powod_online = zamowienia.powod_braku_online()
    odpowiedz["platnosci_online"] = not powod_online
    if powod_online:
        odpowiedz["platnosci_powod"] = powod_online
    return _json(odpowiedz)


@app.route("/data/wina.json")
def zywy_cennik():
    """Cennik czytamy ze sciezki roboczej (CENNIK_SCIEZKA), a nie z kopii w repozytorium.

    Dzieki temu wdrozenie moze pomijac katalog data/ i nie kasuje cen wpisanych przez
    panel — wariant A z TODO #26.
    """
    cennik.zapewnij_plik()
    if not cennik.CENNIK.is_file():
        return _json({"waluta": "PLN", "stawka_vat": 0.23, "kategorie": [], "wina": []})
    odpowiedz = send_from_directory(cennik.CENNIK.parent, cennik.CENNIK.name)
    odpowiedz.headers["Cache-Control"] = "no-store"
    odpowiedz.headers["Content-Type"] = "application/json; charset=utf-8"
    return odpowiedz


@app.route("/data/wydarzenia.json")
def zywe_wydarzenia():
    """Wydarzenia widoczne DZIS. Wpisy przyszle i zakonczone nie opuszczaja serwera.

    Filtr siedzi w wydarzenia.aktywne(), nie tutaj: `.ai/GUARDRAILS.md` → "Architectural
    boundaries" #3 mowi, ze wsgi.py poza panelem redakcyjnym nie dostaje logiki biznesowej.
    Ta funkcja ma wylacznie wczytac, zawezic i oddac.
    """
    wydarzenia.zapewnij_plik()
    try:
        return _json(wydarzenia.aktywne(wydarzenia.wczytaj()))
    except json.JSONDecodeError:
        # Uszkodzony plik nie moze wywalic sekcji na stronie glownej — main.js dostanie
        # pusta liste i zostawi statyczna tresc sekcji wydarzen.
        return _json({"wydarzenia": []}, 500)


@app.route("/data/pokoje.json")
def zywe_pokoje():
    """Pary miniatura + pelne zdjecie do karuzeli w #noclegi (SPEC-010).

    Przegladarka nie wylistuje katalogu sama. Logika par siedzi w galeria.pokoje() —
    GUARDRAILS "Architectural boundaries" #3: ta trasa tylko wola i oddaje.
    """
    return _json(galeria.pokoje())


@app.route("/data/o_nas_galeria.json")
def zywa_galeria_onas():
    """Gallery for 'O nas' section."""
    o_nas_galeria.ensure_file()
    try:
        return _json(o_nas_galeria.load())
    except json.JSONDecodeError:
        return _json({"gallery": []}, 500)


@app.route("/api/contact/challenge")
def formularz_wyzwanie():
    try:
        return _json(kontakt.nowe_wyzwanie())
    except kontakt.BrakKonfiguracji:
        return _json({"ok": False, "komunikat": "Formularz jest chwilowo niedostepny."}, 503)


@app.route("/api/contact", methods=["POST"])
def formularz_kontaktowy():
    if request.content_length and request.content_length > kontakt.MAX_CIAZAR_ZADANIA:
        return _json({"ok": False, "komunikat": "Zgloszenie jest za duze."}, 413)
    dane = request.get_json(silent=True)
    if not isinstance(dane, dict):
        return _json({"ok": False, "komunikat": "Nieczytelne zgloszenie."}, 400)
    try:
        kontakt.sprawdz_wyzwanie(dane.get("challenge_token"), dane.get("selected_icon"))
        dane = kontakt.waliduj(dane)
    except kontakt.SpamRequest:
        return _json({"ok": False, "komunikat": "Nie udalo sie wyslac wiadomosci."}, 400)
    except kontakt.NiepoprawneWyzwanie as blad:
        return _json({"ok": False, "kod": "challenge", "komunikat": str(blad)}, 400)
    except kontakt.NiepoprawneDane as blad:
        return _json({"ok": False, "komunikat": str(blad)}, 400)
    try:
        kontakt.wyslij(dane)
    except kontakt.BrakKonfiguracji:
        return _json({"ok": False, "komunikat": "Formularz jest chwilowo niedostepny."}, 503)
    except kontakt.BladWysylki:
        return _json({"ok": False, "komunikat": "Nie udalo sie wyslac wiadomosci. Sprobuj ponownie."}, 502)
    return _json({"ok": True})


# --- zamowienia z odbiorem osobistym (SPEC-011) -------------------------------
# Cienkie trasy: cala logika, ceny i maile w zamowienia.py (GUARDRAILS granica #3).
def _telefon_winnicy() -> str:
    """Telefon z danych sprzedawcy (panel, SPEC-012) — czytany przy kazdym zadaniu."""
    return sprzedawca.wczytaj()["telefon"]


def _niedostepne_zamowienia() -> str:
    return f"Zamówienia są chwilowo niedostępne. Zadzwoń: {_telefon_winnicy()} albo spróbuj później."


@app.route("/api/zamowienie/opcje")
def zamowienie_opcje():
    return _json(zamowienia.opcje())


@app.route("/api/zamowienie", methods=["POST"])
def zamowienie():
    if not zamowienia.dostep_dozwolony(request.cookies.get(zamowienia.CIASTECZKO_TESTU)):
        return _json({"ok": False, "komunikat": (
            "Zamówienia przez stronę nie są jeszcze dostępne. "
            f"Zadzwoń: {_telefon_winnicy()}.")}, 403)
    if request.content_length and request.content_length > kontakt.MAX_CIAZAR_ZADANIA:
        return _json({"ok": False, "komunikat": "Zamówienie jest za duże."}, 413)
    dane = request.get_json(silent=True)
    if not isinstance(dane, dict):
        return _json({"ok": False, "komunikat": "Nieczytelne zamówienie."}, 400)
    ip = zamowienia.ip_klienta(request.remote_addr, request.headers.get("X-Forwarded-For"))
    adres_strony = request.host_url.rstrip("/") + (request.script_root or "") + "/"
    try:
        return _json(zamowienia.zloz(dane, ip, adres_strony))
    except kontakt.NiepoprawneWyzwanie as blad:
        return _json({"ok": False, "kod": "challenge", "komunikat": str(blad)}, 400)
    except kontakt.SpamRequest:
        return _json({"ok": False, "komunikat": "Nie udało się złożyć zamówienia."}, 400)
    except zamowienia.NiepoprawneZamowienie as blad:
        odpowiedz = {"ok": False, "komunikat": blad.komunikat}
        if blad.pole:
            odpowiedz["pole"] = blad.pole
        if blad.pozycje_niedostepne:
            odpowiedz["pozycje_niedostepne"] = blad.pozycje_niedostepne
        return _json(odpowiedz, 400)
    except zamowienia.PrzekroczonyLimit:
        return _json({"ok": False, "komunikat": (
            "Za dużo zamówień w krótkim czasie. Spróbuj za kilka minut albo zadzwoń: "
            f"{_telefon_winnicy()}.")}, 429)
    except zamowienia.PlatnoscOnlineNiedostepna as blad:
        # Kod bledu Saferpay albo typ bledu dysku — bez danych klienta. Widoczne w journalctl.
        print(f"zamowienie: platnosc online niedostepna: {blad}", file=sys.stderr)
        return _json({"ok": False, "komunikat": (
            "Płatności online chwilowo nie działają. Wybierz płatność przy odbiorze "
            "albo spróbuj za chwilę.")}, 503)
    except (kontakt.BrakKonfiguracji, kontakt.BladWysylki, zamowienia.PrzelewNiedostepny):
        return _json({"ok": False, "komunikat": _niedostepne_zamowienia()}, 503)


# --- platnosci online (SPEC-014) ---------------------------------------------------
# Cienkie trasy: stan platnosci, Saferpay i maile w platnosci.py (GUARDRAILS granica #3).
# Assert w powiadomieniu z krotkim timeoutem — Saferpay czeka 10 s i sam ponawia.
TIMEOUT_POWIADOMIENIA = 8


@app.route("/api/platnosc/potwierdz", methods=["POST"])
def platnosc_potwierdz():
    if request.content_length and request.content_length > 1024:
        return _json({"ok": False}, 413)
    dane = request.get_json(silent=True)
    if not isinstance(dane, dict):
        return _json({"ok": False}, 400)
    try:
        return _json(platnosci.potwierdz(dane.get("nr"), dane.get("k")))
    except platnosci.NieZnaleziono:
        return _json({"ok": False}, 404)
    except platnosci.PlatnoscNiepotwierdzona:
        return _json({"status": "blad"}, 503)


@app.route("/api/platnosc/powiadomienie")
def platnosc_powiadomienie():
    try:
        platnosci.potwierdz(request.args.get("nr"), request.args.get("k"),
                            timeout=TIMEOUT_POWIADOMIENIA)
    except platnosci.NieZnaleziono:
        return Response("", 404, {"Cache-Control": "no-store"})
    except platnosci.PlatnoscNiepotwierdzona:
        return Response("", 503, {"Cache-Control": "no-store"})
    return Response("", 200, {"Cache-Control": "no-store"})


@app.route("/tools/panel/api/<akcja>", methods=["GET", "POST"])
def panel_api(akcja: str):
    if not panel_wlaczony():
        return serve("nieistniejacy-adres")
    if not _zalogowany():
        return _prosba_o_haslo()

    if akcja == "wczytaj" and request.method == "GET":
        try:
            cennik.zapewnij_plik()
            return _json(cennik.stan_poczatkowy())
        except json.JSONDecodeError as blad:
            return _json({"ok": False, "komunikat": f"data/wina.json ma błąd składni: {blad}"}, 500)

    if akcja == "galeria-wczytaj" and request.method == "GET":
        return _json(galeria.stan())

    if akcja == "galeria-przenies" and request.method == "POST":
        dane = request.get_json(silent=True)
        if not isinstance(dane, dict):
            return _json({"ok": False, "komunikat": "Nieczytelne żądanie"}, 400)
        try:
            liczba = galeria.przenies(dane.get("pliki"), dane.get("katalog"))
        except ValueError as blad:
            return _json({"ok": False, "komunikat": str(blad)}, 400)
        except OSError as blad:
            return _json({"ok": False, "komunikat": f"Nie udało się przenieść plików: {blad}"}, 500)
        return _json({"ok": True, "przeniesiono": liczba})

    if akcja == "galeria-warianty" and request.method == "POST":
        dane = request.get_json(silent=True)
        if not isinstance(dane, dict):
            return _json({"ok": False, "komunikat": "Nieczytelne żądanie"}, 400)
        try:
            wynik = galeria.utworz_warianty(dane.get("pliki"), dane.get("warianty"))
        except ValueError as blad:
            return _json({"ok": False, "komunikat": str(blad)}, 400)
        except (OSError, RuntimeError) as blad:
            return _json({"ok": False, "komunikat": str(blad)}, 500)
        return _json({"ok": True, **wynik})

    if akcja == "galeria-wgraj" and request.method == "POST":
        # Surowe bajty pliku w ciele (nie multipart). Rozmiar sprawdzony przed odczytem.
        if not request.content_length:
            return _json({"ok": False, "komunikat": "Pusty plik"}, 400)
        if request.content_length > galeria.MAX_WGRYWANIE:
            return _json({"ok": False, "komunikat": "Plik jest większy niż 15 MB"}, 413)
        try:
            wynik = galeria.wgraj(request.args.get("nazwa", ""), request.get_data())
        except ValueError as blad:
            return _json({"ok": False, "komunikat": str(blad)}, 400)
        except (OSError, RuntimeError) as blad:
            return _json({"ok": False, "komunikat": str(blad)}, 500)
        return _json({"ok": True, **wynik})

    if akcja == "galeria-usun" and request.method == "POST":
        dane = request.get_json(silent=True)
        if not isinstance(dane, dict):
            return _json({"ok": False, "komunikat": "Nieczytelne żądanie"}, 400)
        try:
            liczba = galeria.usun(dane.get("pliki"), galeria.uzycia_zdjec())
        except galeria.PlikUzywany as blad:
            return _json({"ok": False, "komunikat": str(blad), "uzycia": blad.uzycia}, 400)
        except ValueError as blad:
            return _json({"ok": False, "komunikat": str(blad)}, 400)
        except OSError as blad:
            return _json({"ok": False, "komunikat": f"Nie udało się usunąć plików: {blad}"}, 500)
        return _json({"ok": True, "usunieto": liczba})

    if akcja == "zapisz" and request.method == "POST":
        zadanie = request.get_json(silent=True)
        if not isinstance(zadanie, dict) or not isinstance(zadanie.get("dane"), dict):
            return _json({"ok": False, "komunikat":
                          "Nieczytelne żądanie — odśwież panel i spróbuj ponownie."}, 400)
        dane = zadanie["dane"]
        bledy = cennik.waliduj(dane)
        if bledy:
            return _json({"ok": False, "bledy": bledy}, 400)
        try:
            nowa_wersja = cennik.zapisz_bezpiecznie(
                dane, zadanie.get("wersja"), zadanie.get("bazowe_dane"))
        except cennik.KonfliktZapisu as konflikt:
            # Ktos inny zapisal ten sam plik pomiedzy wczytaniem a zapisem tej osoby —
            # bez tego dwoje redaktorow nadpisuje sie w ciszy (TODO #39).
            return _json({"ok": False, "konflikt": True,
                          "komunikat": "Ktoś inny zapisał ten plik, odkąd go wczytałeś/aś. "
                                       "Twój zapis NIE trafił na dysk.",
                          "roznice": konflikt.roznice}, 409)
        except OSError as blad:
            # Najczestszy powod na produkcji: katalog wskazany przez CENNIK_SCIEZKA
            # nie istnieje albo nalezy do innego uzytkownika niz proces gunicorna.
            return _json({"ok": False, "komunikat":
                          f"Nie udało się zapisać do {cennik.CENNIK}: {blad}. "
                          "Sprawdź, czy katalog istnieje i czy użytkownik aplikacji ma "
                          "do niego prawo zapisu."}, 500)
        return _json({"ok": True, "pozycji": len(dane["wina"]),
                      "kopia": cennik.opis_kopii(), "wersja": nowa_wersja})

    if akcja == "wydarzenia-wczytaj" and request.method == "GET":
        try:
            wydarzenia.zapewnij_plik()
            return _json(wydarzenia.stan_poczatkowy())
        except json.JSONDecodeError as blad:
            return _json({"ok": False,
                          "komunikat": f"data/wydarzenia.json ma błąd składni: {blad}"}, 500)

    if akcja == "wydarzenia-zapisz" and request.method == "POST":
        zadanie = request.get_json(silent=True)
        if not isinstance(zadanie, dict) or not isinstance(zadanie.get("dane"), dict):
            return _json({"ok": False, "komunikat":
                          "Nieczytelne żądanie — odśwież panel i spróbuj ponownie."}, 400)
        dane = zadanie["dane"]
        bledy = wydarzenia.waliduj(dane)
        if bledy:
            return _json({"ok": False, "bledy": bledy}, 400)
        try:
            nowa_wersja = wydarzenia.zapisz_bezpiecznie(
                dane, zadanie.get("wersja"), zadanie.get("bazowe_dane"))
        except wydarzenia.KonfliktZapisu as konflikt:
            return _json({"ok": False, "konflikt": True,
                          "komunikat": "Ktoś inny zapisał ten plik, odkąd go wczytałeś/aś. "
                                       "Twój zapis NIE trafił na dysk.",
                          "roznice": konflikt.roznice}, 409)
        except OSError as blad:
            return _json({"ok": False, "komunikat":
                          f"Nie udało się zapisać do {wydarzenia.WYDARZENIA}: {blad}. "
                          "Sprawdź, czy katalog istnieje i czy użytkownik aplikacji ma "
                          "do niego prawo zapisu."}, 500)
        return _json({"ok": True, "pozycji": len(dane["wydarzenia"]),
                      "kopia": wydarzenia.opis_kopii(), "wersja": nowa_wersja})

    if akcja == "o-nas-galeria-wczytaj" and request.method == "GET":
        try:
            o_nas_galeria.ensure_file()
            return _json(o_nas_galeria.initial_state())
        except json.JSONDecodeError as blad:
            return _json({"ok": False, "komunikat": f"data/o_nas_galeria.json has syntax error: {blad}"}, 500)

    if akcja == "o-nas-galeria-dodaj-z-galerii" and request.method == "POST":
        zadanie = request.get_json(silent=True)
        if not isinstance(zadanie, dict):
            return _json({"ok": False, "komunikat": "Invalid request"}, 400)
        zdjecia = zadanie.get("zdjecia", [])
        if not isinstance(zdjecia, list):
            return _json({"ok": False, "komunikat": "Invalid format"}, 400)

        wyniki = []
        for source_path in zdjecia:
            if not isinstance(source_path, str):
                continue
            try:
                nowa_sciezka = o_nas_galeria.copy_image_with_suffix(source_path)
                wyniki.append({"source": source_path, "destination": nowa_sciezka})
            except (FileNotFoundError, OSError) as blad:
                wyniki.append({"source": source_path, "error": str(blad)})

        return _json({"ok": True, "wyniki": wyniki})

    if akcja == "o-nas-galeria-zapisz" and request.method == "POST":
        zadanie = request.get_json(silent=True)
        if not isinstance(zadanie, dict) or not isinstance(zadanie.get("dane"), dict):
            return _json({"ok": False, "komunikat":
                          "Invalid request — refresh panel and try again."}, 400)
        dane = zadanie["dane"]
        bledy = o_nas_galeria.validate(dane)
        if bledy:
            return _json({"ok": False, "bledy": bledy}, 400)

        # Delete images that were removed from gallery
        bazowe_dane = zadanie.get("bazowe_dane", {})
        if isinstance(bazowe_dane, dict):
            stare_sciezki = {item.get("path") for item in bazowe_dane.get("gallery", []) if item.get("path")}
            nowe_sciezki = {item.get("path") for item in dane.get("gallery", []) if item.get("path")}
            usunietych = stare_sciezki - nowe_sciezki
            for sciezka_do_usuniecia in usunietych:
                o_nas_galeria.delete_image(sciezka_do_usuniecia)

        try:
            nowa_wersja = o_nas_galeria.save_safely(
                dane, zadanie.get("wersja"), bazowe_dane)
        except o_nas_galeria.SaveConflict as konflikt:
            return _json({"ok": False, "konflikt": True,
                          "komunikat": "Someone else saved this file. Your changes were NOT saved.",
                          "roznice": konflikt.diffs}, 409)
        except OSError as blad:
            return _json({"ok": False, "komunikat":
                          f"Failed to save to {o_nas_galeria.GALLERY}: {blad}. "
                          "Check if the directory exists and if the app user has write access."}, 500)
        return _json({"ok": True, "items": len(dane.get("gallery", [])),
                      "backup": o_nas_galeria.backup_info(), "wersja": nowa_wersja})

    # Dane sprzedawcy (SPEC-012) — logika w sprzedawca.py, wspolna z tools/panel/serwer.py.
    if akcja == "sprzedawca-wczytaj" and request.method == "GET":
        kod, cialo = sprzedawca.obsluz_wczytaj()
        return _json(cialo, kod)

    if akcja == "sprzedawca-zapisz" and request.method == "POST":
        kod, cialo = sprzedawca.obsluz_zapisz(request.get_json(silent=True))
        return _json(cialo, kod)

    if akcja == "smtp-wczytaj" and request.method == "GET":
        # Tylko status — samych danych logowania panel nigdy nie odczytuje z powrotem.
        return _json({"skonfigurowano": kontakt.smtp_skonfigurowane()})

    if akcja == "smtp-zapisz" and request.method == "POST":
        zadanie = request.get_json(silent=True)
        if not isinstance(zadanie, dict):
            return _json({"ok": False, "komunikat": "Nieczytelne żądanie"}, 400)
        try:
            kontakt.zapisz_smtp_dane(zadanie.get("user", ""), zadanie.get("password", ""))
        except kontakt.NiepoprawneDane as blad:
            return _json({"ok": False, "komunikat": str(blad)}, 400)
        except OSError as blad:
            return _json({"ok": False, "komunikat":
                          f"Nie udało się zapisać do {kontakt.SMTP_DANE}: {blad}."}, 500)
        return _json({"ok": True, "skonfigurowano": kontakt.smtp_skonfigurowane()})

    return _json({"ok": False, "komunikat": "Nieznana akcja"}, 404)


@app.route("/tools/panel/<path:plik>")
def panel_pliki(plik: str):
    wzgledna = plik if plik in STRONY_ZA_HASLEM else f"tools/panel/{plik}"
    if not panel_wlaczony() or (wzgledna not in PLIKI_PANELU and wzgledna not in STRONY_ZA_HASLEM):
        return serve("nieistniejacy-adres")
    if not _zalogowany():
        return _prosba_o_haslo()
    odpowiedz = send_from_directory(STATIC_ROOT, wzgledna)
    odpowiedz.headers["Cache-Control"] = "no-store"
    odpowiedz.headers["X-Robots-Tag"] = "noindex, nofollow"
    return odpowiedz


# --- zdjecie wejsciowe (hero) zalezne od pory dnia ----------------------------
# Klatke wybiera serwer, a nie JS. Preload scanner nie zaglada do atrybutow data-*-src,
# wiec przy podmianie w przegladarce obraz LCP odkrywa dopiero odroczony main.js — a
# preload wskazujacy cokolwiek innego to jeszcze jedno, niepotrzebne pobranie.
HERO_PORY = ("poranek", "dzien", "zachod", "noc")
HERO_KOTWICA_IMG = '<img id="hero-image"'
HERO_KOTWICA_PRELOAD = "<!-- hero-preload -->"

# --- przelacznik slowa w hero (?slowo=) -------------------------------------
# Narzedzie redakcyjne na wzor ?hero=: podglad "kraftowe / tradycyjne / rzemieslicze"
# na zywej stronie, bez zmiany domyslnego "/". Patrz .ai/specs/quick/004-*.
# Pierwszy element = slowo FAKTYCZNIE OBECNE w index.html (wariant no-op).
SLOWA_KANDYDACI = ("kraftowe", "tradycyjne", "rzemieslicze")

# Pary (wzorzec, zamiennik) po formach slowa faktycznie obecnych w index.html.
# Slowo bazowe zmienil Wlasciciel 2026-09-07: hero to teraz "Kraftowe wina z
# bieszczadzkich stokow" (wczesniej "Tradycyjne"). Jest jedna forma: "Kraftowe".
# Gdy w tresci pojawi sie inna forma ("kraftowych", "kraftowa"...) albo zmieni sie
# slowo bazowe, trzeba tu poprawic pary — inaczej ?slowo zwroci 500.
ZAMIANY_SLOWA = {
    "tradycyjne":   [("Kraftowe", "Tradycyjne"),   ("kraftowe", "tradycyjne")],
    "rzemieslicze": [("Kraftowe", "Rzemieślnicze"), ("kraftowe", "rzemieślnicze")],
    "kraftowe":     [],  # slowo obecne w index.html — no-op
}


def _pora_hero(godzina: int) -> str:
    """Ta sama siatka godzin co heroPeriodForHour() w assets/js/main.js.

    Duplikat jest swiadomy: nie ma kroku budowania, ktory podalby jedna definicje obu
    stronom. Granice pilnuje tools/test-routing.py — zmiana tutaj wymaga zmiany tam i w JS.
    """
    if 6 <= godzina < 12:
        return "poranek"
    if 12 <= godzina < 18:
        return "dzien"
    if 18 <= godzina < 22:
        return "zachod"
    return "noc"


def _pora_hero_teraz() -> str:
    """Pora dnia w strefie winnicy. Serwer moze stac w UTC, przegladarka gdziekolwiek."""
    try:
        from zoneinfo import ZoneInfo
        return _pora_hero(datetime.now(ZoneInfo("Europe/Warsaw")).hour)
    except Exception:
        # Brak bazy stref (tzdata) nie moze wywalic strony glownej.
        return _pora_hero(datetime.now().hour)


def _wstrzyknij_hero(tresc: str, pora: str) -> str | None:
    """Wstawia src na <img> i preload na te sama klatke.

    Zwraca None, gdy ktoras kotwica nie pasuje dokladnie raz. Wolajacy ma wtedy zdecydowac,
    co zrobic — cicha podmiana, ktora nic nie podmienila, byla juz zrodlem bledu.
    """
    if tresc.count(HERO_KOTWICA_IMG) != 1 or tresc.count(HERO_KOTWICA_PRELOAD) != 1:
        return None
    zdjecie = f"./attached_assets/photos/hero/{pora}.webp"
    tresc = tresc.replace(HERO_KOTWICA_IMG, f'{HERO_KOTWICA_IMG} src="{zdjecie}"', 1)
    return tresc.replace(
        HERO_KOTWICA_PRELOAD,
        f'<link rel="preload" as="image" href="{zdjecie}" fetchpriority="high">', 1)


def _wstrzyknij_slowo(tresc: str, slowo: str) -> str | None:
    """Podmienia slowo bazowe w hero (dzis "Kraftowe") na wybrany wariant.

    Wariant rowny slowu bazowemu -> tresc bez zmian. Dla pozostalych: gdy ZADNA
    para z ZAMIANY_SLOWA nie trafila, zwraca None — jak _wstrzyknij_hero przy braku
    kotwicy. Cicha podmiana, ktora nic nie podmienila, zafalszowalaby podglad.
    """
    pary = ZAMIANY_SLOWA.get(slowo)
    if pary is None:
        return None
    if not pary:  # wariant rowny slowu bazowemu — no-op
        return tresc
    trafienie = False
    for wzorzec, zamiennik in pary:
        if wzorzec in tresc:
            tresc = tresc.replace(wzorzec, zamiennik)
            trafienie = True
    return tresc if trafienie else None


def _index() -> str:
    return (STATIC_ROOT / "index.html").read_text(encoding="utf-8")


def _strona_glowna():
    """index.html z klatka hero wybrana wedlug biezacej pory dnia."""
    z_hero = _wstrzyknij_hero(_index(), _pora_hero_teraz())
    if z_hero is None:
        # Kotwica przestala pasowac (ktos ruszyl znacznik w index.html). Strona ma dzialac:
        # oddajemy plik bez zmian, hero ustawi JS. Gorszy czas ladowania, ale nie awaria.
        return _oddaj("index.html")
    # Odtwarzamy to, co dawal tu send_from_directory: no-cache + ETag. Werkzeug ustawia
    # oba sam, my skladamy odpowiedz recznie, wiec musimy o nie zadbac. Przy tresci
    # zaleznej od pory dnia rewalidacja nie jest opcja — bez niej rano wisi nocne zdjecie.
    odpowiedz = Response(z_hero, 200, {"Content-Type": "text/html; charset=utf-8",
                                       "Cache-Control": "no-cache"})
    odpowiedz.add_etag()
    return odpowiedz.make_conditional(request)


def _strona_glowna_z_paskiem(pora: str | None, slowo: str | None,
                             *, pokaz_hero: bool, pokaz_slowo: bool):
    """Wariant z paskiem(ami) podgladu — narzedzie redakcyjne (?hero=, ?slowo=).

    `pora` / `slowo` to wybor DO WYKONANIA (None = tylko pasek, bez podmiany).
    `pokaz_hero` / `pokaz_slowo` mowia, ktory pasek dolozyc — sam ?slowo= tez
    odpala te funkcje, wiec atrybuty data-*-kandydaci musza byc warunkowe.
    """
    tresc = _index()
    if pora:
        z_hero = _wstrzyknij_hero(tresc, pora)
        if z_hero is None:
            # Tu cisza jest gorsza niz blad: pomiar zrobiony na niepodmienionej stronie
            # wyglada na poprawny i prowadzi do falszywych wnioskow.
            return Response(
                "Nie znalazlem kotwicy hero w index.html — przelacznik ?hero nie moze "
                "podmienic zdjecia. Sprawdz HERO_KOTWICA_IMG i HERO_KOTWICA_PRELOAD.",
                500, {"Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store"})
        tresc = z_hero
    if slowo:
        podmienione = _wstrzyknij_slowo(tresc, slowo)
        if podmienione is None:
            return Response(
                "Nie znalazlem slowa bazowego ('Kraftowe') w index.html — przelacznik "
                "?slowo nie moze podmienic tresci. Sprawdz ZAMIANY_SLOWA.",
                500, {"Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store"})
        tresc = podmienione
    atrybuty = ""
    if pokaz_hero:
        atrybuty += f' data-hero-kandydaci="{",".join(HERO_PORY)}"'
    if pokaz_slowo:
        atrybuty += f' data-slowo-kandydaci="{",".join(SLOWA_KANDYDACI)}"'
    tresc = tresc.replace("<body ", f"<body{atrybuty} ", 1)
    return Response(tresc, 200, {"Content-Type": "text/html; charset=utf-8",
                                 "Cache-Control": "no-store"})


# Regulamin i polityka dostaja dane sprzedawcy z panelu (SPEC-012) — podstawienie
# znacznikow data-sprzedawca robi sprzedawca.wstaw_do_html, tu tylko odczyt i odpowiedz.
STRONY_Z_DANYMI_SPRZEDAWCY = {"regulamin.html", "polityka-prywatnosci.html"}


def _oddaj(wzgledna: str):
    """send_from_directory + Cache-Control zalezny od rozszerzenia."""
    if wzgledna in STRONY_Z_DANYMI_SPRZEDAWCY:
        tresc = (STATIC_ROOT / wzgledna).read_text(encoding="utf-8")
        naglowki = {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-cache"}
        if wzgledna in PLIKI_NIEINDEKSOWANE:
            naglowki["X-Robots-Tag"] = "noindex, nofollow"
        return Response(sprzedawca.wstaw_do_html(tresc, sprzedawca.wczytaj()), 200, naglowki)
    odpowiedz = send_from_directory(STATIC_ROOT, wzgledna)
    naglowek = CACHE_WG_ROZSZERZENIA.get(Path(wzgledna).suffix.lower())
    if naglowek:
        odpowiedz.headers["Cache-Control"] = naglowek
    if wzgledna in PLIKI_NIEINDEKSOWANE:
        odpowiedz.headers["X-Robots-Tag"] = "noindex, nofollow"
    return odpowiedz


# Weryfikacja domeny przez mojecert.pl. _publiczna() odrzuca kazda sciezke z kropka na
# poczatku czlonu, wiec .well-known nie przejdzie przez serve(). Wystawiamy jeden plik
# z katalogu repo (BASE, nie STATIC_ROOT - build do dist/public go nie kopiuje).
@app.route("/.well-known/mojecertpl/verification")
def weryfikacja_mojecert():
    return send_from_directory(BASE / ".well-known" / "mojecertpl", "verification",
                               mimetype="text/plain")


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve(path: str):
    if not path:
        if "hero" in request.args or "slowo" in request.args:
            pora = request.args.get("hero")
            slowo = request.args.get("slowo")
            # Nieznana wartosc = sam pasek podgladu, bez podmiany (jak ?hero=1).
            # Lista dozwolonych zamyka droge wartosciom z zewnatrz.
            return _strona_glowna_z_paskiem(
                pora if pora in HERO_PORY else None,
                slowo if slowo in SLOWA_KANDYDACI else None,
                pokaz_hero="hero" in request.args,
                pokaz_slowo="slowo" in request.args,
            )
        return _strona_glowna()

    istniejacy = _plik(path)
    if istniejacy:
        return _oddaj(istniejacy)

    # Ladniejsze adresy: /wina/monarch obsluguje wina/monarch.html.
    # Uwaga: `python3 -m http.server` tego nie robi, dlatego linki w HTML-u
    # zostaja z rozszerzeniem .html — dzialaja i lokalnie, i na produkcji.
    bez_ukosnika = path.rstrip("/")
    if not Path(bez_ukosnika).suffix:
        for kandydat in (f"{bez_ukosnika}.html", f"{bez_ukosnika}/index.html"):
            istniejacy = _plik(kandydat)
            if istniejacy:
                return _oddaj(istniejacy)

    # Nieznany adres to blad, a nie strona glowna. Wczesniej kazda literowka
    # dostawala index.html ze statusem 200, przez co wyszukiwarki widzialy
    # duplikaty strony glownej pod dowolnym adresem.
    return strona_404()


def strona_404():
    """404 z <base> ustawionym na przedrostek wdrozenia.

    Strona bledu bywa serwowana pod dowolnie gleboka, nieistniejaca sciezka, wiec
    sciezki wzgledne w niej nie moga zalezec od tego, gdzie akurat trafil uzytkownik.
    Podmieniamy wiec <base>, zamiast wpisywac przedrostek na stale — witryna ma dzialac
    i pod /winnicakielnagora.pl/, i w korzeniu docelowej domeny.
    """
    plik = STATIC_ROOT / "404.html"
    if not plik.is_file():
        return "Nie znaleziono strony", 404
    korzen = (request.script_root or "").rstrip("/") + "/"
    tresc = plik.read_text(encoding="utf-8").replace('<base href="./">', f'<base href="{korzen}">', 1)
    return Response(tresc, 404, {"Content-Type": "text/html; charset=utf-8",
                                 "Cache-Control": "no-store"})
