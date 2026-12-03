# SPEC-012 — Dane sprzedawcy edytowane w panelu

Rozmiar: **M** (nowy plik danych + sekcja panelu + użycie w zamówieniach i dokumentach;
bez nowych zależności). Zależy od SPEC-011 (zamówienia z odbiorem osobistym).

## 1. Overview

### Dlaczego

Dane sprzedawcy (nazwa, adres, NIP, telefon, e-mail) są dziś wpisane na sztywno jako stałe
`SPRZEDAWCA_*` w `zamowienia.py` (maile zamówień, komunikaty błędów) oraz w szkicach
`regulamin.html` i `polityka-prywatnosci.html`. Numer konta do przelewu jest w zmiennej
środowiskowej `ZAMOWIENIA_NUMER_KONTA` — jego zmiana wymaga edycji konfiguracji serwera
i `production_manager.sh update`. Właściciel chce zmieniać te dane sam, w panelu
moderacyjnym, bez udziału programisty.

### Decyzja Właściciela (2026-12-03)

| Temat | Decyzja |
|---|---|
| Gdzie używać danych z panelu | **Maile zamówień** (i komunikaty zamówień) oraz **regulamin i polityka prywatności** |
| Numer konta | **Edytowalny w panelu**; `ZAMOWIENIA_NUMER_KONTA` zostaje jako zapas |
| Poza zakresem | Stopka, sekcja `#kontakt` i JSON-LD na ~12 stronach — zostają statycznym HTML |

### Co się zmienia

- Nowy plik danych `sprzedawca.json` (żywy poza repo, jak cennik) + moduł `sprzedawca.py`.
- Nowa sekcja panelu „Dane sprzedawcy” z formularzem i zapisem chronionym przed konfliktem.
- `zamowienia.py` czyta dane sprzedawcy i numer konta z pliku (stałe `SPRZEDAWCA_*` znikają).
- Serwer wstawia dane sprzedawcy do `regulamin.html` i `polityka-prywatnosci.html` przy serwowaniu.

## 2. User Stories

### US1 — Właściciel wpisuje numer konta i formę prawną

> **Persona**: Właściciel winnicy, nietechniczny. Dostał od banku numer konta firmowego,
> a od prawnika pełną nazwę i formę prawną. Chce włączyć przelew w zamówieniach.

**Krok 1 — panel, nowa sekcja (zwinięta jak pozostałe).**

```
┌ ▸ Dane sprzedawcy ────────────────────────────────────────────┐
│ Dane w mailach zamówień, regulaminie i polityce prywatności.  │
│ Nazwa*            [Winnica Kielna Góra                      ] │
│ Forma prawna      [                                         ] │
│ Ulica i numer*    [Kielnarowa 303                           ] │
│ Kod pocztowy*     [36-020]   Miejscowość* [Tyczyn           ] │
│ NIP*              [6790174587]  REGON [         ] KRS [      ] │
│ Telefon*          [+48 788 058 533]                            │
│ E-mail*           [kielnarowa303@gmail.com]                    │
│ Numer konta       [PL 12 3456 …                             ] │
│   Puste = przelew wyłączony w formularzu zamówienia.          │
│                          [Odrzuć zmiany] [Zapisz dane]        │
└───────────────────────────────────────────────────────────────┘
```

> **Zmiana vs. stan obecny**: dziś sekcji nie ma; dane są w kodzie, numer konta tylko w env.

> **Pod spodem**: rozwinięcie sekcji → `GET api/sprzedawca-wczytaj` → `{dane, wersja}`.

**Krok 2 — zapis.** Właściciel wpisuje numer konta i formę prawną, klika „Zapisz dane”.
`POST api/sprzedawca-zapisz` `{wersja, dane}` → walidacja (sekcja 4) → zapis atomowy →
komunikat „Zapisano.” Błąd pola → komunikat pod polem (jak w formularzu pozycji cennika).

**Krok 3 — efekt.** Od następnego zamówienia:
- `GET /api/zamowienie/opcje` zwraca `przelew: true` → klient widzi opcję przelewu,
- mail do klienta przy przelewie zawiera nowy numer konta,
- `regulamin.html` pokazuje formę prawną zamiast „[UZUPEŁNIA PRAWNIK]”.

### US2 — zmiana telefonu; dwóch redaktorów naraz

> **Persona**: Właściciel i pomocnik edytują panel z dwóch komputerów.

1. Pomocnik zmienia telefon i zapisuje.
2. Właściciel (otwarta stara wersja) zmienia e-mail i zapisuje → **409**, komunikat
   „Ktoś inny zapisał dane sprzedawcy, odkąd je wczytano. Twoje zmiany NIE zostały zapisane.”
   + lista różnic (np. „Telefon: zmieniony”). Przycisk „Odrzuć zmiany” wczytuje świeże dane.
3. Nowy telefon pojawia się w mailach zamówień i komunikatach 429/503 („Zadzwoń: …”).

### US3 — przypadki brzegowe

| Sytuacja | Zachowanie |
|---|---|
| Brak pliku `sprzedawca.json` na serwerze | Przy pierwszym odczycie kopiowana jest wersja startowa z repo (jak cennik); bez niej — wartości domyślne z sekcji 4 |
| Uszkodzony JSON | Zamówienia i dokumenty używają wartości domyślnych z sekcji 4; panel pokazuje błąd i nie pozwala zapisać na ślepo (500 z komunikatem) |
| Zły NIP / kod pocztowy / numer konta / e-mail | 400, komunikat przy polu, plik nietknięty |
| Puste pole wymagane | 400 „Pole wymagane” przy polu |
| Numer konta pusty w pliku, ale `ZAMOWIENIA_NUMER_KONTA` ustawione | Używany numer z env (zapas) |
| Numer konta w pliku i w env | Wygrywa plik (panel) |
| Wartość z `<`, `&`, `"` (np. nazwa) | Escapowana przy wstawianiu do HTML regulaminu |
| Regulamin otwarty z dysku / `tools/dev-server.py` | Widać dane domyślne wpisane w HTML (podstawienie robi tylko `wsgi.py`) |

## 3. Architecture

```
panel.js ─ GET/POST api/sprzedawca-* ─► wsgi.panel_api  /  tools/panel/serwer.py
                                          └► sprzedawca.py  wczytaj · waliduj · zapisz_bezpiecznie
zamowienia.py ─► sprzedawca.wczytaj()   (dane w mailach, numer konta, telefon w komunikatach)
wsgi.py _oddaj("regulamin.html" | "polityka-prywatnosci.html")
              └► sprzedawca.wstaw_do_html(tresc, sprzedawca.wczytaj())
```

| Plik | Zmiana |
|---|---|
| `sprzedawca.py` (nowy) | `SPRZEDAWCA` (ścieżka), `DOMYSLNE`, `zapewnij_plik()`, `wczytaj()`, `waliduj()`, `wersja_pliku()`, `zapisz_bezpiecznie()`, `KonfliktZapisu`, `podsumuj_roznice()`, `numer_konta()`, `tekst_sprzedawcy()`, `adres()`, `wstaw_do_html()` |
| `data/sprzedawca.json` (nowy, wersja startowa) | wartości z sekcji 4 (`DOMYSLNE`), `numer_konta: ""`; trzeba go dodać `git add -f` (katalog `data/` jest w `.gitignore`, jak `wina.json`) |
| `zamowienia.py` | usunąć stałe `SPRZEDAWCA_*`; `numer_konta()` → `sprzedawca.numer_konta()`; maile i komunikaty z `sprzedawca.wczytaj()` |
| `wsgi.py` | akcje panelu `sprzedawca-wczytaj` / `sprzedawca-zapisz`; `_oddaj` podstawia dane w dwóch plikach; komunikaty 429/503 zamówień z telefonem z pliku |
| `tools/panel/serwer.py` | te same dwie akcje lokalnie |
| `tools/panel/panel.html`, `panel.js` | nowa zwijana sekcja „Dane sprzedawcy” (wzór: „Konfiguracja poczty”) |
| `regulamin.html`, `polityka-prywatnosci.html` | dane sprzedawcy w znacznikach `<span data-sprzedawca="pole">domyślna</span>` |
| `tools/test-sprzedawca.py` (nowy), `tools/test-zamowienie.py`, `tools/test-routing.py`, `tools/test-panel-auth.py` | sekcja 8 |

Wzorzec zapisu i konfliktu — `backend/edycja-wspolbiezna` (jak `cennik.zapisz_bezpiecznie`).
`fetch` w `panel.js` — ścieżki względne (`backend/panel-fetch-sciezki`).

## 4. Data Model — `sprzedawca.json`

Ścieżka: env `SPRZEDAWCA_SCIEZKA`, domyślnie `data/sprzedawca.json` w repo. Na produkcji:
`/opt/apps/app_winnicakielnagora.pl/dane/sprzedawca.json` (dopisać do `EXTRA_SYSTEMD_ENV`).
Prawa pliku 0o640, zapis atomowy z kopią `.bak` (jak cennik).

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

`DOMYSLNE` w `sprzedawca.py` = powyższe wartości (wersja startowa = domyślne).

| Pole | Wymagane | Walidacja (po `strip()`) | Komunikat |
|---|---|---|---|
| `nazwa` | tak | ≤ 200, bez nowej linii | „Pole wymagane” / „Za długie (maks. 200)” |
| `forma_prawna` | nie | ≤ 200 | „Za długie (maks. 200)” |
| `ulica` | tak | ≤ 200 | jw. |
| `kod_pocztowy` | tak | `^\d{2}-\d{3}$` | „Kod pocztowy w formacie 00-000” |
| `miejscowosc` | tak | ≤ 100 | jw. |
| `nip` | tak | `zamowienia.nip_poprawny()` (zapis jako 10 cyfr) | „Nieprawidłowy NIP” |
| `regon` | nie | puste albo 9 lub 14 cyfr | „REGON ma 9 albo 14 cyfr” |
| `krs` | nie | puste albo 10 cyfr | „KRS ma 10 cyfr” |
| `telefon` | tak | jak w zamówieniach: cyfry, spacja, `+-()`, min. 9 cyfr | „Podaj numer telefonu (min. 9 cyfr)” |
| `email` | tak | regex jak w kontakcie | „Podaj prawidłowy adres e-mail” |
| `numer_konta` | nie | puste albo IBAN PL: po usunięciu spacji i opcjonalnego `PL` 26 cyfr, suma kontrolna mod 97 = 1 (dla `PL` + 26 cyfr); zapis w formacie `PL61 1090 1014 0000 0712 1981 2874` (grupy po 4) | „Nieprawidłowy numer konta (26 cyfr)” |

Nieznane klucze → błąd „Nieznane pole”. `waliduj()` zwraca `(dane_znormalizowane, bledy)`,
`bledy` = lista `{"pole", "komunikat"}`.

### Funkcje pomocnicze

- `numer_konta()` → `wczytaj()["numer_konta"]` albo env `ZAMOWIENIA_NUMER_KONTA`, albo `""`.
- `adres(d)` → `"{ulica}, {kod_pocztowy} {miejscowosc}"`.
- `tekst_sprzedawcy(d)` → `"{nazwa}, {adres}, NIP {nip}, tel. {telefon}, {email}"`
  (z formą prawną po nazwie, gdy niepusta: `"{nazwa} ({forma_prawna}), …"`).
- `wczytaj()` → dane z pliku uzupełnione o brakujące klucze z `DOMYSLNE`; przy braku pliku
  lub uszkodzonym JSON — kopia `DOMYSLNE` (uszkodzenie logowane `print(..., file=sys.stderr)`).

## 5. API (panel, za hasłem na produkcji)

| Akcja | Metoda | Żądanie | Odpowiedź |
|---|---|---|---|
| `sprzedawca-wczytaj` | GET | — | `200 {"dane": {...}, "wersja": "<hash>"}`; uszkodzony plik → `500 {"ok":false,"komunikat":"sprzedawca.json ma błąd składni: …"}` |
| `sprzedawca-zapisz` | POST | `{"wersja", "bazowe_dane", "dane"}` | `200 {"ok":true,"wersja","dane"}` / `400 {"ok":false,"bledy":[{pole,komunikat}]}` / `409 {"ok":false,"konflikt":true,"komunikat","roznice":[...]}` / `500` błąd zapisu z ścieżką |

`roznice` — etykiety pól z panelu, np. „Telefon: zmieniony”, „Numer konta: zmieniony”
(wartości numeru konta **nie** są pokazywane w różnicach).

## 6. Wstawianie do regulaminu i polityki

W HTML dane sprzedawcy to znaczniki z wartością domyślną:

```html
<span data-sprzedawca="nazwa">Winnica Kielna Góra</span>
<span data-sprzedawca="forma_prawna">[UZUPEŁNIA PRAWNIK]</span>
<span data-sprzedawca="adres">Kielnarowa 303, 36-020 Tyczyn</span>
<span data-sprzedawca="nip">6790174587</span>
<span data-sprzedawca="telefon">+48 788 058 533</span>
<a data-sprzedawca="email" href="mailto:kielnarowa303@gmail.com">kielnarowa303@gmail.com</a>
```

`wstaw_do_html(tresc, d)` podmienia **treść** każdego elementu `<span|a data-sprzedawca="X">…</…>`
na escapowaną wartość pola `X` (`adres` = `adres(d)`); dla `<a data-sprzedawca="email">` także
`href="mailto:…"`. Pusta wartość pola (np. `forma_prawna`) → zostaje treść domyślna z HTML.
Nieznane `X` → bez zmian. Regex nieżarłoczny, bez zagnieżdżeń (w znacznikach jest sam tekst).

`wsgi._oddaj()`: gdy `wzgledna` ∈ `STRONY_Z_DANYMI_SPRZEDAWCY = {"regulamin.html",
"polityka-prywatnosci.html"}` → odczyt pliku, `wstaw_do_html`, `Response` z `text/html;
charset=utf-8`, `Cache-Control: no-cache`. Strony nadal są 404, dopóki nie trafią do
`PLIKI_PUBLICZNE` (start sklepu, SPEC-011 sekcja 8) — podstawienie jest gotowe na ten moment.

## 7. Zamówienia (`zamowienia.py`)

- Mail do winnicy i klienta: nazwa, adres odbioru (`adres(d)`), `tekst_sprzedawcy(d)`,
  odbiorca przelewu = `nazwa`, numer konta = `sprzedawca.numer_konta()`.
- `opcje()` → `{"przelew": bool(sprzedawca.numer_konta())}`.
- Komunikaty 429/503 (`wsgi.py`) — telefon z `sprzedawca.wczytaj()["telefon"]`.
- `ZAMOWIENIA_DO` / `CONTACT_TO` nadal decydują, **dokąd** idą zamówienia (e-mail sprzedawcy
  z panelu jest tylko danymi kontaktowymi w treści i regulaminie).

## 8. Testy

`tools/test-sprzedawca.py`: wczytaj bez pliku → `DOMYSLNE`; uzupełnianie brakujących kluczy;
uszkodzony JSON → domyślne; każda reguła z tabeli sekcji 4 (poprawne i błędne, w tym IBAN
z błędną sumą i poprawny przykładowy numer); nieznane pole; normalizacja NIP i konta;
`zapisz_bezpiecznie` — konflikt wersji (409, plik nietknięty) i udany zapis; `numer_konta()`
— plik > env > pusto; `tekst_sprzedawcy` z formą prawną i bez; `wstaw_do_html` — podmiana,
`mailto`, escapowanie `<&"`, pusta wartość zostawia domyślną, nieznane pole bez zmian.

`tools/test-zamowienie.py`: opcje i mail z numerem konta z pliku; zmieniony telefon/nazwa
widoczne w mailu. `tools/test-panel-auth.py`: obie akcje 401 bez hasła, 200 z hasłem.
`tools/test-routing.py`: `_oddaj` podmienia dane w regulaminie (z regulaminem tymczasowo
w `PLIKI_PUBLICZNE` w teście); obie strony nadal 404 publicznie.

## 9. Dokumentacja

- `WDROZENIE.md`: `SPRZEDAWCA_SCIEZKA` w `EXTRA_SYSTEMD_ENV` (katalog `dane/`).
- `AGENTS.md`: Project Layout (`sprzedawca.py`), Where to Look (panel, dane sprzedawcy).
- SPEC-011: sekcja 5.4 i 7 — odwołanie do SPEC-012 zamiast stałych.
- `TODO-sklep.md`: numer konta ustawia Właściciel w panelu.

## Implementation Checklist

| # | Zadanie | Pliki | Zależy od |
|---|---|---|---|
| T1 | `sprzedawca.py` + wersja startowa `data/sprzedawca.json` | `sprzedawca.py`, `data/sprzedawca.json` | — |
| T2 | Testy modułu | `tools/test-sprzedawca.py` | T1 |
| T3 | Akcje panelu w `wsgi.py` i `serwer.py` + test panelu | `wsgi.py`, `tools/panel/serwer.py`, `tools/test-panel-auth.py` | T1 |
| T4 | Sekcja „Dane sprzedawcy” w panelu | `tools/panel/panel.html`, `tools/panel/panel.js` | T3 |
| T5 | Zamówienia z danych sprzedawcy | `zamowienia.py`, `wsgi.py`, `tools/test-zamowienie.py` | T1 |
| T6 | Znaczniki w dokumentach + podstawienie w `_oddaj` | `regulamin.html`, `polityka-prywatnosci.html`, `wsgi.py`, `tools/test-routing.py` | T1 |
| T7 | Dokumentacja (sekcja 9) | jw. | T1–T6 |

- [ ] T1 · [ ] T2 · [ ] T3 · [ ] T4 · [ ] T5 · [ ] T6 · [ ] T7

## Changelog

### 2026-12-03
- Initial specification (decyzja: maile zamówień + regulamin/polityka, numer konta w panelu).
