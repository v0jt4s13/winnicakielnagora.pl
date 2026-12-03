# SPEC-012 — Dane sprzedawcy edytowane w panelu

Rozmiar: **M** (nowy plik danych + sekcja panelu + użycie w zamówieniach i dokumentach;
bez nowych zależności). Zależy od SPEC-011 (zamówienia z odbiorem osobistym).

## 1. Overview

### Dlaczego

Dane sprzedawcy są dziś wpisane na sztywno w trzech miejscach:

- `zamowienia.py` — stałe `SPRZEDAWCA_NAZWA`, `SPRZEDAWCA_ADRES`, `SPRZEDAWCA_NIP`,
  `SPRZEDAWCA_TELEFON`, `SPRZEDAWCA_EMAIL`, `SPRZEDAWCA` (zlepiony tekst); używane w
  `tresc_winnica()`, `tresc_klient()` (maile zamówień) oraz w `wsgi.py` w komunikatach
  429/503 trasy `/api/zamowienie` (`NIEDOSTEPNE_ZAMOWIENIA` i komunikat limitu, oba
  „… Zadzwoń: {telefon} …”);
- `regulamin.html` i `polityka-prywatnosci.html` — w treści (sekcje „Sprzedawca”, „Odbiór
  osobisty”, „Administrator danych”, „Kontakt”);
- numer konta do przelewu — tylko zmienna środowiskowa `ZAMOWIENIA_NUMER_KONTA`
  (`zamowienia.numer_konta()`), której zmiana wymaga edycji konfiguracji serwera
  i `production_manager.sh update`.

Właściciel chce zmieniać te dane sam, w panelu moderacyjnym, bez programisty.

### Decyzja Właściciela (2026-12-03)

| Temat | Decyzja |
|---|---|
| Gdzie używać danych z panelu | **Maile i komunikaty zamówień** oraz **regulamin i polityka prywatności** |
| Numer konta | **Edytowalny w panelu**; `ZAMOWIENIA_NUMER_KONTA` zostaje jako zapas |
| Poza zakresem | Stopka, sekcja `#kontakt` i JSON-LD na ~12 stronach (także stopki w samych regulaminie i polityce) — zostają statycznym HTML |

## 2. User Stories

### US1 — Właściciel wpisuje numer konta i formę prawną

> **Persona**: Właściciel winnicy, nietechniczny. Dostał od banku numer konta firmowego,
> a od prawnika formę prawną. Chce włączyć przelew w zamówieniach.

**Krok 1 — panel.** Nowa sekcja na końcu panelu (pod „Konfiguracja poczty”), domyślnie
zwinięta jak sąsiednie. Dane są wczytywane przy starcie panelu (jak cennik), nie przy rozwinięciu.

```
┌ ▾ Dane sprzedawcy ────────────────────────────────────────────┐
│ Dane w mailach zamówień, regulaminie i polityce prywatności.  │
│ Stopka i sekcja Kontakt strony się NIE zmieniają.             │
│ Nazwa*            [Winnica Kielna Góra                      ] │
│ Forma prawna      [                                         ] │
│ Ulica i numer*    [Kielnarowa 303                           ] │
│ Kod pocztowy*     [36-020]   Miejscowość* [Tyczyn           ] │
│ NIP*              [6790174587]  REGON [         ] KRS [      ] │
│ Telefon*          [+48 788 058 533]                            │
│ E-mail*           [kielnarowa303@gmail.com]                    │
│ Numer konta       [PL00 0000 0000 0000 0000 0000 0000       ] │
│   Puste = przelew wyłączony w formularzu zamówienia.          │
│ [niezapisane zmiany]     [Odrzuć zmiany] [Zapisz dane]        │
└───────────────────────────────────────────────────────────────┘
```

> **Zmiana vs. stan obecny**: dziś sekcji nie ma; dane są w kodzie, numer konta tylko w env.

> **Pod spodem**: start panelu → `GET api/sprzedawca-wczytaj` → `{dane, wersja}`; formularz
> wypełniony, w JS zapamiętane `sprzedawcaBazowy` (zamrożona kopia `dane`) i `wersjaSprzedawcy`.

**Krok 2 — zapis.** Właściciel wpisuje numer konta `61 1090 1014 0000 0712 1981 2874`
i formę prawną, klika „Zapisz dane” → `POST api/sprzedawca-zapisz` → 200 → formularz
pokazuje dane **znormalizowane przez serwer** (numer: `PL61 1090 1014 0000 0712 1981 2874`),
komunikat „Zapisano.”, znika „niezapisane zmiany”.

**Krok 3 — efekt** (bez restartu — `sprzedawca.wczytaj()` czyta plik przy każdym wywołaniu):
- `GET /api/zamowienie/opcje` → `{"przelew": true}`,
- mail do klienta przy przelewie zawiera nowy numer konta i nazwę jako odbiorcę,
- `regulamin.html` pokazuje formę prawną zamiast „[UZUPEŁNIA PRAWNIK]”.

### US2 — Klientka czyta regulamin i dostaje mail z nowymi danymi

> **Persona**: Ania, klientka (US1 z SPEC-011). Nie wie nic o panelu.

1. Właściciel zmienił w panelu telefon na `+48 600 100 200`.
2. Ania otwiera regulamin (po starcie sklepu) — w sekcjach 1 i 6 widzi nowy telefon i adres.
3. Składa zamówienie z przelewem — mail zawiera „odbiorca: Winnica Kielna Góra, nr konta:
   PL61 …”, adres odbioru i stopkę z nowym telefonem.
4. Gdy zamówienia są niedostępne (503), komunikat mówi „Zadzwoń: +48 600 100 200”.

> **Zmiana vs. stan obecny**: dziś zmiana któregokolwiek z tych miejsc wymaga edycji kodu.

### US3 — dwóch redaktorów naraz; przypadki brzegowe

Pomocnik zapisuje nowy telefon. Właściciel (otwarta stara wersja) zapisuje zmianę e-maila →
**409**; panel pokazuje (styl „ostrzeżenie”, jak konflikt cennika):
„Ktoś inny zapisał dane sprzedawcy, odkąd je wczytano. Twoje zmiany NIE zostały zapisane.”
+ lista różnic (`<ul>`, po jednej pozycji, np. „Telefon: zmieniony”) + „Kliknij „Odrzuć zmiany”,
żeby wczytać najnowszą wersję, a potem wprowadź swoją zmianę ponownie.” Formularz zostaje
z wpisanymi wartościami do czasu kliknięcia „Odrzuć zmiany”.

| Sytuacja | Zachowanie |
|---|---|
| Brak żywego pliku (świeży serwer) | `zapewnij_plik()` kopiuje wersję startową z repo (sekcja 4); gdy jej też nie ma — `wczytaj()` zwraca `DOMYSLNE` |
| Uszkodzony JSON w żywym pliku | `wczytaj()` → kopia `DOMYSLNE` + log na stderr (zamówienia i dokumenty działają); `sprzedawca-wczytaj` → 500 z komunikatem; panel pokazuje błąd i blokuje „Zapisz dane”; `sprzedawca-zapisz` bez poprawnego wczytania i tak dostaje 409 (wersja się nie zgodzi) — naprawa ręczna pliku na serwerze |
| Zły format pola | 400, komunikat pod polem, plik nietknięty |
| Nieznany klucz w `dane` z panelu | 400, błąd `{pole: "<klucz>", komunikat: "Nieznane pole"}` (pokazany w komunikacie ogólnym) |
| Nieznany klucz w pliku na dysku | `wczytaj()` go ignoruje (zwraca tylko klucze z `DOMYSLNE`) |
| Puste pole wymagane w pliku (ręczna edycja) | `wczytaj()` podstawia wartość z `DOMYSLNE` dla tego pola |
| Puste pole opcjonalne (`forma_prawna`) | W dokumentach zostaje treść domyślna z HTML („[UZUPEŁNIA PRAWNIK]”) — zamierzone: brak formy prawnej to stan do uzupełnienia |
| Numer konta pusty w pliku, `ZAMOWIENIA_NUMER_KONTA` ustawione | Używany numer z env (bez walidacji i bez formatowania — jak dziś) |
| Numer konta w pliku i w env | Wygrywa plik (panel) |
| Wartość z `<`, `&`, `"` | Escapowana przy wstawianiu do HTML (`html.escape(..., quote=True)`) |
| Regulamin otwarty z dysku / `tools/dev-server.py` | Widać treść domyślną wpisaną w HTML (podstawienie robi tylko `wsgi.py`) |

## 3. Architecture

```
panel.js ─ GET/POST api/sprzedawca-* ─► wsgi.panel_api  /  tools/panel/serwer.py
                                          └► sprzedawca.py
zamowienia.py ─► sprzedawca.wczytaj(), sprzedawca.numer_konta(), walidatory
wsgi.py  zamowienie() ─► telefon w komunikatach 429/503
wsgi.py  _oddaj(regulamin / polityka) ─► sprzedawca.wstaw_do_html()
```

**Kierunek importów (bez cyklu):** `sprzedawca.py` importuje tylko bibliotekę standardową
i `kontakt` (regex e-maila `kontakt._EMAIL_RE`). Walidatory współdzielone przenosimy
**do `sprzedawca.py`**: `nip_poprawny()` i `TELEFON_RE` (`^[0-9 +()\-]+$`, min. 9 cyfr).
`zamowienia.py` importuje `sprzedawca` i używa ich; dla zgodności zostawia alias
`nip_poprawny = sprzedawca.nip_poprawny` (używa go `tools/test-zamowienie.py`).

| Plik | Zmiana |
|---|---|
| `sprzedawca.py` (nowy) | całość z sekcji 4 |
| `data/sprzedawca.json` (nowy) | wersja startowa = `DOMYSLNE`; dodać `git add -f` (katalog `data/` jest w `.gitignore`, tak samo dodano `data/wina.json`) |
| `zamowienia.py` | usunąć stałe `SPRZEDAWCA_*` i `SPRZEDAWCA`, `_TELEFON_RE`, `_WAGI_NIP`, ciało `nip_poprawny`; `numer_konta()` → `return sprzedawca.numer_konta()`; `tresc_winnica`/`tresc_klient` biorą `d = sprzedawca.wczytaj()` (sekcja 7) |
| `wsgi.py` | `import sprzedawca`; akcje `sprzedawca-wczytaj`/`sprzedawca-zapisz` w `panel_api`; w `zamowienie()` komunikaty z telefonem budowane w chwili żądania z `sprzedawca.wczytaj()["telefon"]` (stała `NIEDOSTEPNE_ZAMOWIENIA` → funkcja); `_oddaj` z podstawieniem (sekcja 6) |
| `tools/panel/serwer.py` | te same akcje w `do_GET`/`do_POST` (sekcja 5) |
| `tools/panel/panel.html`, `panel.js`, `panel.css` (jeśli potrzeba) | sekcja „Dane sprzedawcy” (sekcja 5.3) |
| `regulamin.html`, `polityka-prywatnosci.html` | znaczniki `data-sprzedawca` (sekcja 6) |
| testy | sekcja 8 |

## 4. `sprzedawca.py` i plik danych

### Ścieżki (wzór: `cennik.py`)

```python
PROJEKT = Path(__file__).resolve().parent
SPRZEDAWCA_W_REPO = PROJEKT / "data" / "sprzedawca.json"
SPRZEDAWCA = Path(os.environ.get("SPRZEDAWCA_SCIEZKA") or SPRZEDAWCA_W_REPO).expanduser()
KOPIA = SPRZEDAWCA.with_suffix(".json.bak")
BLOKADA = SPRZEDAWCA.with_suffix(".json.lock")
PRAWA_PLIKU = 0o640   # jak cennik: czyta właściciel procesu i grupa www-data
```

Na produkcji `SPRZEDAWCA_SCIEZKA=/opt/apps/app_winnicakielnagora.pl/dane/sprzedawca.json`
(katalog `dane/` już istnieje dla cennika — patrz sekcja 9).

### `DOMYSLNE` = wersja startowa `data/sprzedawca.json`

```json
{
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
  "numer_konta": ""
}
```

### Pola, etykiety, walidacja (`waliduj`)

Wszystkie wartości: string, `strip()`, bez znaków `\r` `\n` (inaczej „Niedozwolone znaki”).

| Pole | Etykieta (panel i `roznice`) | Wymagane | Reguła | Komunikat błędu | Zapis po normalizacji |
|---|---|---|---|---|---|
| `nazwa` | Nazwa | tak | ≤ 200 | „Pole wymagane” / „Za długie (maks. 200 znaków)” | bez zmian |
| `forma_prawna` | Forma prawna | nie | ≤ 200 | „Za długie (maks. 200 znaków)” | bez zmian |
| `ulica` | Ulica i numer | tak | ≤ 200 | jw. | bez zmian |
| `kod_pocztowy` | Kod pocztowy | tak | `^\d{2}-\d{3}$` | „Kod pocztowy w formacie 00-000” | bez zmian |
| `miejscowosc` | Miejscowość | tak | ≤ 100 | „Pole wymagane” / „Za długie (maks. 100 znaków)” | bez zmian |
| `nip` | NIP | tak | `nip_poprawny()`: usuń spacje i `-`, opcjonalny prefiks `PL` (wielkość liter bez znaczenia), 10 cyfr, wagi `6,5,7,2,3,4,5,6,7`, `suma mod 11` = 10. cyfra (wynik 10 = błąd) | „Nieprawidłowy NIP” | 10 cyfr, np. `6790174587` |
| `regon` | REGON | nie | puste albo po usunięciu spacji 9 lub 14 cyfr | „REGON ma 9 albo 14 cyfr” | same cyfry |
| `krs` | KRS | nie | puste albo po usunięciu spacji 10 cyfr | „KRS ma 10 cyfr” | same cyfry |
| `telefon` | Telefon | tak | `TELEFON_RE` i min. 9 cyfr | „Podaj numer telefonu (min. 9 cyfr)” | bez zmian |
| `email` | E-mail | tak | `kontakt._EMAIL_RE` (`^[^@\s]+@[^@\s]+\.[^@\s]+$`), ≤ 254 | „Pole wymagane” / „Podaj prawidłowy adres e-mail” (także przy > 254) | bez zmian |
| `numer_konta` | Numer konta | nie | sekcja „IBAN” niżej | „Nieprawidłowy numer konta” | `PLkk bbbb …` (grupy po 4) |

**IBAN (`numer_konta_poprawny(wartosc) -> str | None`)**: usuń spacje i `-`; jeśli zaczyna się
od `PL`/`pl`, odetnij; reszta musi mieć dokładnie 26 cyfr. Kontrola: `int(reszta[2:] + "2521"
+ reszta[:2]) % 97 == 1` (`2521` = „PL”, P=25, L=21; dwie pierwsze cyfry to suma kontrolna).
Wynik: `"PL" + reszta`, pogrupowane co 4 znaki spacją.

Przykłady: `61109010140000071219812874` → `PL61 1090 1014 0000 0712 1981 2874`;
`PL61 1090 1014 0000 0712 1981 2874` → to samo; `61109010140000071219812875` → `None`;
`6110901014` → `None`.

### Funkcje (sygnatury)

```python
DOMYSLNE: dict[str, str]
ETYKIETY: dict[str, str]          # pole → etykieta z tabeli
TELEFON_RE: re.Pattern

class KonfliktZapisu(Exception):  # jak cennik.KonfliktZapisu
    def __init__(self, aktualna_wersja: str, roznice: list[str]): ...

def zapewnij_plik() -> None
    # Gdy SPRZEDAWCA nie istnieje i SPRZEDAWCA != SPRZEDAWCA_W_REPO: mkdir rodzica,
    # skopiuj bajty wersji startowej (jeśli istnieje), chmod PRAWA_PLIKU.
    # Gdy ścieżki są równe (lokalnie) — nic. Wołana na początku wczytaj().
def wczytaj() -> dict[str, str]
    # zapewnij_plik(); brak pliku → dict(DOMYSLNE); JSONDecodeError/nie-dict → dict(DOMYSLNE)
    # + print(ostrzeżenie, file=sys.stderr); inaczej: dla każdego klucza DOMYSLNE wartość
    # z pliku (str, strip), a gdy pusta i pole wymagane → DOMYSLNE[klucz]. Bez cache.
def wczytaj_surowe() -> dict
    # Dla panelu: najpierw zapewnij_plik() (jak wczytaj), potem json.loads bez fallbacku —
    # rzuca JSONDecodeError (→ 500). Brak pliku → dict(DOMYSLNE).
def nip_poprawny(nip) -> str | None
def numer_konta_poprawny(wartosc) -> str | None
def waliduj(dane) -> tuple[dict[str, str], list[dict]]
    # (znormalizowane, bledy); bledy = [{"pole", "komunikat"}]; dane nie-dict → [{"pole": None, ...}]
    # Brakujący klucz w `dane` = pusty string (wymagane → „Pole wymagane”).
def wersja_pliku() -> str
    # "brak-pliku" albo sha256(bajty pliku).hexdigest()[:16] — jak cennik.wersja_pliku
def podsumuj_roznice(stare: dict, nowe: dict) -> list[str]
    # dla każdego pola z ETYKIETY, gdzie wartości się różnią: f"{ETYKIETY[pole]}: zmieniony"
    # (bez wartości — także numeru konta)
def zapisz_bezpiecznie(dane: dict, bazowa_wersja: str, bazowe_dane: dict | None = None) -> str
    # pod flock(BLOKADA): aktualna = wersja_pliku(); jeśli != bazowa_wersja →
    # KonfliktZapisu(aktualna, podsumuj_roznice(bazowe_dane, wczytaj()) jeśli bazowe_dane
    # to dict, inaczej []). Inaczej: kopia KOPIA (gdy plik istnieje), zapis atomowy
    # (tempfile w tym samym katalogu + chmod PRAWA_PLIKU + os.replace), zwraca wersja_pliku().
    # `dane` muszą być już zwalidowane i znormalizowane (robi to wywołujący).
def numer_konta() -> str
    # wczytaj()["numer_konta"] or os.environ.get("ZAMOWIENIA_NUMER_KONTA", "").strip()
def adres(d: dict) -> str          # "{ulica}, {kod_pocztowy} {miejscowosc}"
def tekst_sprzedawcy(d: dict) -> str
    # "{nazwa}[ ({forma_prawna})], {adres(d)}, NIP {nip}, tel. {telefon}, {email}"
def wstaw_do_html(tresc: str, d: dict) -> str   # sekcja 6
```

## 5. Panel

### 5.1 API (`wsgi.panel_api`, za Basic Auth na produkcji)

| Akcja | Metoda | Żądanie | Odpowiedź |
|---|---|---|---|
| `sprzedawca-wczytaj` | GET | — | `200 {"dane": wczytaj_surowe() uzupełnione o brakujące klucze z DOMYSLNE, "wersja": wersja_pliku()}`; `JSONDecodeError` → `500 {"ok": false, "komunikat": "sprzedawca.json ma błąd składni: {błąd}"}` |
| `sprzedawca-zapisz` | POST | `{"wersja": str, "bazowe_dane": dict, "dane": dict}` | patrz niżej |

Logika obu akcji jest w `sprzedawca.obsluz_wczytaj() -> (kod, cialo)` i
`sprzedawca.obsluz_zapisz(zadanie) -> (kod, cialo)` — wspólna dla `wsgi.py` i
`tools/panel/serwer.py` (bez kopii; GUARDRAILS granica #4). Obie akcje dopisuje się
w `panel_api(akcja)` tym samym wzorcem co istniejące
(`if akcja == "smtp-wczytaj" and request.method == "GET": …`, ciało przez
`request.get_json(silent=True)`), przed końcowym „Nieznana akcja” 404.

`sprzedawca-zapisz`: ciało nie-dict → `400 {"ok": false, "komunikat": "Nieczytelne żądanie"}`;
`waliduj(dane)` z błędami → `400 {"ok": false, "bledy": [...]}`; `KonfliktZapisu` →
`409 {"ok": false, "konflikt": true, "komunikat": "Ktoś inny zapisał dane sprzedawcy, odkąd je
wczytano. Twoje zmiany NIE zostały zapisane.", "roznice": [str, ...]}`; `OSError` →
`500 {"ok": false, "komunikat": "Nie udało się zapisać do {SPRZEDAWCA}: {błąd}."}`;
sukces → `200 {"ok": true, "wersja": nowa, "dane": znormalizowane}`.

### 5.2 Lokalny panel (`tools/panel/serwer.py`)

Ten sam kontrakt: w `do_GET` gałąź `if sciezka == "/api/sprzedawca-wczytaj"`, w `do_POST`
gałąź dla `"/api/sprzedawca-zapisz"` (obok istniejących `/api/wczytaj`, `/api/zapisz`;
ciało czytane tak jak dla `zapisz`, sprawdzenie `Origin` jak dla pozostałych POST).
Plik: `sprzedawca.SPRZEDAWCA` (lokalnie `data/sprzedawca.json`).

### 5.3 Interfejs (`panel.html` / `panel.js`)

Markup — nowa `<section class="sekcja">` na końcu `<main>`, wzór „Konfiguracja poczty”:
przycisk `.przelacznik-sekcji` z `aria-controls="cialo-sprzedawca"`, ciało
`<div class="cialo-sekcji" id="cialo-sprzedawca" hidden>` (obsługę zwijania daje istniejące
`initZwijanieSekcji()`). W środku `<p class="podpowiedz">` z tekstem z US1 i
`<form id="formularz-sprzedawca" novalidate>` z polami `<label>Etykieta <input name="POLE"></label>`
dla 11 pól (nazwy = klucze JSON, etykiety z tabeli w sekcji 4, `*` przy wymaganych;
`numer_konta` z `placeholder="PL00 0000 0000 0000 0000 0000 0000"` (tylko podpowiedź formatu)
i `<small>Puste = przelew wyłączony w formularzu zamówienia.</small>`),
pod formularzem `<span id="sprzedawca-stan" class="stan"></span>`, przyciski
`#odrzuc-sprzedawca` („Odrzuć zmiany”, `.przycisk`) i `#zapisz-sprzedawca` („Zapisz dane”,
`.przycisk.glowny`). Komunikaty ogólne — istniejące `pokazKomunikat(html, rodzaj)`.

Zachowanie (`panel.js`, sekcja „dane sprzedawcy”):

- `wczytajSprzedawce()` wołane przy starcie panelu: `fetch("api/sprzedawca-wczytaj")`
  (ścieżka względna — `backend/panel-fetch-sciezki`); 200 → wypełnij formularz,
  `sprzedawcaBazowy = JSON.parse(JSON.stringify(dane))`, `wersjaSprzedawcy = wersja`,
  `#zapisz-sprzedawca.disabled = false`; błąd → `pokazKomunikat(komunikat, "blad")`
  i `#zapisz-sprzedawca.disabled = true`.
- `input` w formularzu → `#sprzedawca-stan` = „niezapisane zmiany”.
- „Odrzuć zmiany” → `wczytajSprzedawce()` (ponowny GET), czyści stan i błędy pól.
- „Zapisz dane” → POST `{wersja: wersjaSprzedawcy, bazowe_dane: sprzedawcaBazowy, dane}`
  (`dane` = wartości wszystkich 11 pól); 200 → wypełnij formularz `wynik.dane`, zaktualizuj
  bazowe i wersję, „Zapisano.” (`pokazKomunikat(..., "sukces")`), wyczyść stan;
  400 z `bledy` → błędy pod polami tym samym mechanizmem co formularz pozycji
  (`label.niepoprawne` + `<span class="blad-pola">`; funkcja pomocnicza dla
  `#formularz-sprzedawca`), błędy bez pasującego pola → `pokazKomunikat(..., "blad")`;
  409 → komunikat konfliktu z US3 (`"ostrzezenie"`); inne → `pokazKomunikat(komunikat, "blad")`.
- Przycisk zapisu `disabled` na czas żądania.

## 6. Wstawianie do regulaminu i polityki

Znaczniki (treść = wartość domyślna widoczna bez serwera):

```html
<span data-sprzedawca="nazwa">Winnica Kielna Góra</span>
<span data-sprzedawca="forma_prawna">[UZUPEŁNIA PRAWNIK]</span>
<span data-sprzedawca="adres">Kielnarowa 303, 36-020 Tyczyn</span>
<span data-sprzedawca="nip">6790174587</span>
<span data-sprzedawca="telefon">+48 788 058 533</span>
<a data-sprzedawca="email" href="mailto:kielnarowa303@gmail.com">kielnarowa303@gmail.com</a>
```

Miejsca (tylko treść dokumentów; stopki tych stron bez zmian — poza zakresem):

| Plik | Miejsce | Znaczniki |
|---|---|---|
| `regulamin.html` | „1. Sprzedawca” — pierwszy akapit | `nazwa`, `adres`, `nip`, `forma_prawna` |
| `regulamin.html` | „1. Sprzedawca” — „Kontakt: tel. …, e-mail …” | `telefon`, `email` |
| `regulamin.html` | „6. Odbiór osobisty” — pierwszy akapit | `adres` |
| `polityka-prywatnosci.html` | „1. Administrator danych” | `nazwa`, `adres`, `nip`, `telefon`, `email` |
| `polityka-prywatnosci.html` | „8. Kontakt” | `email`, `telefon` |

`regon`, `krs` i `numer_konta` **nie** trafiają do dokumentów (numer konta jest tylko
w mailu przy przelewie).

`wstaw_do_html(tresc, d)`: regex
`<(span|a) data-sprzedawca="([a-z_]+)"([^>]*)>(.*?)</\1>` (DOTALL, nieżarłoczny).
Wartość: `adres(d)` dla `adres`, inaczej `d.get(pole, "")`. Pusta wartość albo nieznane
pole → element bez zmian. Inaczej treść = `html.escape(wartosc)`; dla `<a … email>`
atrybut `href` = `mailto:` + `html.escape(wartosc, quote=True)`. Pozostałe atrybuty bez zmian.

`wsgi._oddaj(wzgledna)` (dziś: `send_from_directory` + `Cache-Control` wg rozszerzenia +
`X-Robots-Tag` dla `PLIKI_NIEINDEKSOWANE`): na początku, gdy
`wzgledna in STRONY_Z_DANYMI_SPRZEDAWCY = {"regulamin.html", "polityka-prywatnosci.html"}`,
zwraca `Response(sprzedawca.wstaw_do_html((STATIC_ROOT / wzgledna).read_text("utf-8"),
sprzedawca.wczytaj()), 200, {"Content-Type": "text/html; charset=utf-8",
"Cache-Control": "no-cache"})` — bez ETag/304 (strony małe, dane zmienne). `HEAD` obsługuje
Flask sam. Strony nadal są 404, dopóki nie trafią do `PLIKI_PUBLICZNE` (start sklepu,
SPEC-011 sekcja 8).

## 7. Zamówienia (`zamowienia.py`) — dokładne zmiany

- Usunąć `SPRZEDAWCA_NAZWA`, `SPRZEDAWCA_ADRES`, `SPRZEDAWCA_NIP`, `SPRZEDAWCA_TELEFON`,
  `SPRZEDAWCA_EMAIL`, `SPRZEDAWCA`, `_TELEFON_RE`, `_WAGI_NIP`, ciało `nip_poprawny`
  (→ alias), import walidatora telefonu z `sprzedawca.TELEFON_RE`.
- `numer_konta()` → `return sprzedawca.numer_konta()`; `opcje()` bez zmian (używa `numer_konta()`).
- `tresc_winnica(zam, z, nr, chwila)` — bez zmian treści (nie zawiera danych sprzedawcy).
- `tresc_klient(zam, z, nr, adres_strony)`: na początku `d = sprzedawca.wczytaj()`; zamiany:
  `SPRZEDAWCA_NAZWA` → `d["nazwa"]` (odbiorca przelewu, temat maila), `SPRZEDAWCA_ADRES`
  → `sprzedawca.adres(d)` („Odbiór osobisty w winnicy: …”), `SPRZEDAWCA` →
  `sprzedawca.tekst_sprzedawcy(d)` (ostatnia linia), `numer_konta()` bez zmian.
- `wsgi.py`, trasa `zamowienie()`: dziś stała `NIEDOSTEPNE_ZAMOWIENIA = "Zamówienia są
  chwilowo niedostępne. Zadzwoń: {tel} albo spróbuj później."` i komunikat 429 „Za dużo
  zamówień w krótkim czasie. Spróbuj za kilka minut albo zadzwoń: {tel}.” — oba z
  `zamowienia.SPRZEDAWCA_TELEFON`. Po zmianie: funkcja `_telefon()` → `sprzedawca.wczytaj()["telefon"]`,
  komunikaty składane w handlerze. Front (`main.js`, `TELEFON_WINNICY`) **bez zmian** —
  używany tylko przy błędzie sieci, gdy serwer nie odpowiada (poza zakresem).

## 8. Testy (przypadki z danymi)

`tools/test-sprzedawca.py` (katalog tymczasowy przez `SPRZEDAWCA_SCIEZKA` ustawione przed
importem, jak `tools/test-panel-auth.py`):

1. Brak pliku i brak wersji startowej w ścieżce tymczasowej → `wczytaj() == DOMYSLNE`.
2. Plik `{"nazwa": "X", "obce": 1}` → `wczytaj()["nazwa"] == "X"`, `"obce"` nieobecne,
   brakujące klucze z `DOMYSLNE`; plik `{"nazwa": ""}` → `nazwa` z `DOMYSLNE`.
3. Plik `"{zly"` → `wczytaj() == DOMYSLNE`; `wczytaj_surowe()` rzuca `JSONDecodeError`.
4. `waliduj` — poprawne `DOMYSLNE` → brak błędów; po jednym błędnym przypadku na regułę:
   `nazwa=""`, `nazwa="x"*201`, `kod_pocztowy="36020"`, `miejscowosc="x"*101`, `nip="6790174586"`,
   `regon="123"`, `krs="12345"`, `telefon="12345678"`, `email="zly"`, `numer_konta="6110901014"`,
   `numer_konta="61109010140000071219812875"`, `ulica="a\nb"`, klucz `"obce"` → właściwe `pole`.
5. Normalizacja: `nip="PL 679-017-45-87"` → `"6790174587"`; `regon="123 456 785"` →
   `"123456785"`; IBAN — przykłady z sekcji 4.
6. `zapisz_bezpiecznie`: zła wersja → `KonfliktZapisu`, `roznice == ["Telefon: zmieniony"]`
   gdy różni się tylko telefon, plik nietknięty; dobra wersja → plik zapisany, `.bak` istnieje,
   prawa `0o640`, nowa wersja ≠ stara.
7. `numer_konta()`: plik z numerem + env → numer z pliku; plik pusty + env `"123"` → `"123"`;
   oba puste → `""`.
8. `tekst_sprzedawcy(DOMYSLNE)` == `"Winnica Kielna Góra, Kielnarowa 303, 36-020 Tyczyn, NIP
   6790174587, tel. +48 788 058 533, kielnarowa303@gmail.com"`; z `forma_prawna="sp. z o.o."`
   → `"Winnica Kielna Góra (sp. z o.o.), …"`.
9. `wstaw_do_html`: `<span data-sprzedawca="telefon">stary</span>` + telefon `"+48 1"` →
   `<span data-sprzedawca="telefon">+48 1</span>`; `<a data-sprzedawca="email" href="mailto:a@b.c">a@b.c</a>`
   + email `"x@y.pl"` → `href="mailto:x@y.pl"` i treść `x@y.pl`; nazwa `'A<b>&"'` →
   `A&lt;b&gt;&amp;&quot;`; `forma_prawna=""` → `[UZUPEŁNIA PRAWNIK]` zostaje;
   `data-sprzedawca="nieznane"` → bez zmian.

`tools/test-zamowienie.py`: `SPRZEDAWCA_SCIEZKA` na plik tymczasowy z `numer_konta`
`PL61 1090 1014 0000 0712 1981 2874` i `telefon` `+48 600 100 200` → `opcje() == {"przelew": True}`
bez env; mail klienta zawiera ten numer i `"tel. +48 600 100 200"`; dotychczasowe testy
z `ZAMOWIENIA_NUMER_KONTA` dalej przechodzą (plik bez numeru → env).

`tools/test-panel-auth.py`: bez hasła `panel_api("sprzedawca-wczytaj")` i
`("sprzedawca-zapisz")` → 401; z hasłem `sprzedawca-wczytaj` → 200 z kluczami `dane`, `wersja`.

`tools/test-routing.py`: dodać `"regulamin.html"` do `wsgi.PLIKI_PUBLICZNE` w teście
(`try/finally` przywraca zbiór), podstawić `wsgi.sprzedawca.wczytaj` atrapą z telefonem
`"+48 600 100 200"` → `wsgi.serve("regulamin.html")` zwraca treść zawierającą
`data-sprzedawca="telefon">+48 600 100 200<`; bez zmiany zbioru — 404 jak dziś. Komunikat
503 trasy zamówień zawiera telefon z atrapy: w istniejącym `sprawdz_zamowienie()`
podstawić `wsgi.zamowienia.zloz` funkcją rzucającą `kontakt.BrakKonfiguracji` (jak dziś
w pętli wyjątków) i sprawdzić `"+48 600 100 200" in komunikat`.

## 9. Wdrożenie i dokumentacja

- **Produkcja**, przed wdrożeniem tej zmiany: dopisać do `EXTRA_SYSTEMD_ENV` w
  `production_projects/winnicakielnagora.env` (w tym samym ciągu w apostrofach, spacją)
  `SPRZEDAWCA_SCIEZKA=/opt/apps/app_winnicakielnagora.pl/dane/sprzedawca.json`, potem
  `sudo ./production_manager.sh update winnicakielnagora`. Katalog `dane/` już istnieje
  (cennik, wydarzenia) — plik utworzy `zapewnij_plik()` przy pierwszym odczycie.
  Bez tej zmiennej panel zapisywałby do katalogu z gitem (nadpisywanego przy wdrożeniu).
- `WDROZENIE.md`: dopisać `SPRZEDAWCA_SCIEZKA` do przykładu `EXTRA_SYSTEMD_ENV` i listy uwag.
- `AGENTS.md`: Project Layout (`sprzedawca.py`, `data/sprzedawca.json`), Where to Look
  („Dane sprzedawcy”).
- SPEC-011 sekcje 5.4 i 7: odwołanie do SPEC-012 zamiast stałych `SPRZEDAWCA`.
- `TODO-sklep.md`: numer konta ustawia Właściciel w panelu.

## Implementation Checklist

| # | Zadanie | Pliki | Zależy od |
|---|---|---|---|
| T1 | `sprzedawca.py` + `data/sprzedawca.json` | `sprzedawca.py`, `data/sprzedawca.json` | — |
| T2 | Testy modułu (sekcja 8, 1–9) | `tools/test-sprzedawca.py` | T1 |
| T3 | Akcje panelu + test panelu | `wsgi.py`, `tools/panel/serwer.py`, `tools/test-panel-auth.py` | T1 |
| T4 | Sekcja „Dane sprzedawcy” w panelu | `tools/panel/panel.html`, `panel.js` | T3 |
| T5 | Zamówienia z danych sprzedawcy | `zamowienia.py`, `wsgi.py`, `tools/test-zamowienie.py` | T1 |
| T6 | Znaczniki w dokumentach + `_oddaj` | `regulamin.html`, `polityka-prywatnosci.html`, `wsgi.py`, `tools/test-routing.py` | T1 |
| T7 | Dokumentacja (sekcja 9) | jw. | T1–T6 |

- [x] T1 · [x] T2 · [x] T3 · [x] T4 · [x] T5 · [x] T6 · [ ] T7

## Changelog

### 2026-12-03
- T3: obsługa akcji panelu w `sprzedawca.obsluz_*`, wołana przez oba serwery.
- Druga recenzja PASS 4/5; domknięte: `wczytaj_surowe` woła `zapewnij_plik`, brakujące klucze w `waliduj`, komunikat e-maila, placeholder konta, wzorzec `panel_api`, wyzwalanie 503 w teście.
- Uzupełnienia po recenzji spec-reviewer (NEEDS WORK 3/5): sygnatury i algorytmy (wersja,
  konflikt, różnice, IBAN, `zapewnij_plik`), etykiety pól, kierunek importów bez cyklu,
  zachowanie przy uszkodzonym pliku, dokładne zmiany w `zamowienia.py`/`wsgi.py`, lista
  znaczników w dokumentach, `_oddaj`, UI panelu, US2 z perspektywy klientki, testy z danymi,
  wpis `EXTRA_SYSTEMD_ENV`.
- Initial specification (decyzja: maile zamówień + regulamin/polityka, numer konta w panelu).
