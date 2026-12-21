# SPEC-011 — Sklep, etap 1: zamówienia z odbiorem osobistym (pilotaż na soku)

Rozmiar: **M** (zmiana zachowania sklepu + cienki endpoint na istniejącym SMTP; bez nowych
zależności, bez płatności online, bez zapisu na dysk).

Źródła decyzji: `odpowiedzi-sklep-etap0.md` (runda 1, 2026-12-02), `odpowiedzi-sklep-runda2.md`
(runda 2 + dopowiedzenia, 2026-12-03), plan całości: `TODO-sklep.md`. Wszystkie decyzje z tych
plików istotne dla etapu 1 są przepisane w sekcji 1 — spec nie wymaga ich czytania.
Standardy wstrzyknięte: `content/wina-json`, `content/menu-i-stopka`, `content/html-editing`,
`frontend/js-conventions`, `frontend/styling`, `backend/edycja-wspolbiezna`,
`backend/panel-fetch-sciezki`.

## 1. Overview

### Dlaczego

Winnica chce sprzedawać przez stronę. Dziś `sklep.html` („Nasze wina”) to cennik bez zakupów:
w `assets/js/main.js` flaga `KOSZYK_WLACZONY = false`, karty nie mają przycisku „Dodaj”, kod
koszyka (`initCart`, `renderCart`, `cart = new Map()`) istnieje, ale jego markup (`#cart-panel`)
jest tylko w `index.html` (ukryty), a przycisk płatności woła `alert()`. Wysyłka kurierem
i płatności online to decyzją Właściciela **ostatnia faza** — etap 1 ma pozwolić sprzedawać
bez nich, na jednej pozycji (sok), żeby sprawdzić obsługę zamówień w praktyce.

### Co robi etap 1

Klient dodaje pozycje dopuszczone do sprzedaży do koszyka i wysyła **zamówienie z odbiorem
osobistym**. Zamówienie to dwa e-maile: do winnicy i do klienta. Winnica w ciągu **48 h**
potwierdza zamówienie i **uzgadnia termin odbioru** (telefonicznie lub mailowo). Klient płaci
**gotówką przy odbiorze** albo **przelewem przed odbiorem**. Nic nie jest zapisywane na dysku.

### Poza zakresem (etapy 2–3, `TODO-sklep.md`)

Wysyłka kurierem, płatności online, zapis zamówień, lista zamówień w panelu, stany magazynowe,
sprzedaż win (etap 2 = ustawienie `sprzedaz_online` na pozycjach win po poprawkach ich danych),
ikona koszyka w nagłówkach innych stron niż `sklep.html`.

### Decyzje Właściciela (2026-12-02/03)

| Temat | Decyzja |
|---|---|
| Legalność | Właściciel potwierdził, że winnica może sprzedawać, także z wysyłką (wysyłka — etap 3) |
| Odbiór | Osobisty, termin uzgadniany po zamówieniu (bez stałych godzin) |
| Płatność | Gotówka przy odbiorze / przelew przed odbiorem — wybiera klient |
| Potwierdzenie | Do 48 h |
| VAT | Czynny podatnik VAT; stawka zależna od produktu, zawarta w cenie brutto (wino 23%) |
| Sprzedawca | Winnica Kielna Góra, Kielnarowa 303, 36-020 Tyczyn, NIP 6790174587; forma prawna — uzupełni prawnik |
| Faktura | Tak, na życzenie klienta |
| Odbiorca zamówień | Adres e-mail winnicy (ten sam co dla formularza kontaktowego, `CONTACT_TO`) |
| Pilotaż | Najpierw sok, wino później |
| Menu | Zostaje „Nasze wina” (bez zmian w menu) |
| Regulamin, polityka | Szkic od nas, publikacja dopiero po przeglądzie prawnika |
| Dane win | Właściciel poprawia sam w panelu (warunek etapu 2) |

### Decyzje do potwierdzenia (P1–P3) — rozstrzygnięte 2026-12-03 (`odpowiedzi-sklep-runda3.md`)

- **P1: tak** (koszyk w `localStorage`).
- **P2: zmiana** — koszyk ma być widoczny i działać na każdej podstronie, jak na `sklep.html`.
  Osobne zadanie (`TODO-sklep.md`, sekcja 3a), poza tym specem.
- **P3: tak** — numer konta w panelu (SPEC-012); bez wpisu tylko gotówka.

Implementacja może ruszyć z rekomendacją; wariant „Nie” jest opisany, żeby nie trzeba było dopytywać.

| # | Pytanie | Rekomendacja (domyślnie implementowana) | Wariant „Nie” |
|---|---|---|---|
| P1 | Koszyk zapamiętany w `localStorage` — `frontend/js-conventions` wymaga zgody Właściciela na nowe klucze | **Tak**, klucz `winnica-koszyk`, same `id` + ilość (sekcja 4) | Pomijamy `zapiszKoszyk`/`wczytajKoszyk`; koszyk tylko w pamięci jak dziś; US2 krok 1 nie zachodzi; wiersz „Trwałość” w tabeli porównawczej = „pamięć” |
| P2 | Ikona koszyka tylko na `sklep.html` → **zmienione: koszyk na wszystkich stronach, SPEC-013** | **Tak** — nagłówki pozostałych 11 stron bez zmian | Poza zakresem etapu 1 — osobna zmiana w nagłówkach wszystkich stron (`content/menu-i-stopka`) |
| P3 | Numer konta do przelewu | Zmienna środowiskowa `ZAMOWIENIA_NUMER_KONTA`, **nie repo** | Bez numeru konta opcja „przelew” jest ukryta w formularzu (front pyta `GET api/zamowienie/opcje`, sekcja 5) — zostaje sama gotówka |

## 2. User Stories

### US1 — Pani Ania zamawia sok, płaci przelewem (ścieżka główna)

> **Persona**: Ania, 45 lat, z Rzeszowa. Była na pikniku w winnicy, chce kupić 6 butelek soku
> dla rodziny. Zamawia z laptopa, nie zna winnicy „od kuchni”.

**Krok 1 — sklep.** Ania wchodzi w „Nasze wina”, przechodzi bramkę wieku (bez zmian).

```
┌───────────────────────────── Nasze wina ────────────────────────── [🛒] ┐
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                    │
│  │  [butelka]   │  │  [butelka]   │  │  [butelka]   │                    │
│  │ Sok winogr.  │  │ Dornfelder   │  │ Monarch      │                    │
│  │ 750 ml       │  │ 2022 • 750ml │  │ 2022 • 750ml │                    │
│  │ 15,00 zł     │  │ 47,20 zł     │  │ 96,05 zł     │                    │
│  │ netto: …     │  │              │  │              │                    │
│  │ [+ Dodaj]    │  │              │  │              │                    │
│  └──────────────┘  └──────────────┘  └──────────────┘                    │
└──────────────────────────────────────────────────────────────────────────┘
```

> **Zmiana vs. stan obecny**: dziś żadna karta nie ma przycisku ani ceny netto, a `#cart-button`
> na `sklep.html` ma `hidden`. Po zmianie przycisk „Dodaj” **i** wiersz netto mają tylko pozycje
> z `sprzedaz_online: true`; karty pozostałych pozycji wyglądają dokładnie jak dziś (bez żadnego
> dodatkowego napisu).

> **Pod spodem**: `renderSklep()` dla każdej pozycji liczy `sprzedawana = KOSZYK_WLACZONY &&
> wino.sprzedaz_online === true` i przekazuje do `Produkty.renderProductCard(wino, stawka, {
> przyciskKoszyka: sprzedawana, pokazNetto: sprzedawana })` (dziś obie opcje = `KOSZYK_WLACZONY`).
> `#cart-button` traci `hidden`, gdy `KOSZYK_WLACZONY`.

**Krok 2 — koszyk.** „Dodaj” otwiera panel; Ania klika „+” do 6 sztuk.

```
┌──────────── Koszyk (1) ─────── ✕ ┐
│ [img] Sok winogronowy  [−] 6 [+] │
│                         90,00 zł │
│──────────────────────────────────│
│ w tym VAT:               4,29 zł │
│ Razem:                  90,00 zł │
│ Odbiór osobisty w winnicy —      │
│ termin uzgodnimy telefonicznie   │
│ lub mailowo.                     │
│ [   Przejdź do zamówienia   ]    │
└──────────────────────────────────┘
```

> **Zmiana vs. stan obecny**: panel koszyka trafia na `sklep.html` (sekcja 6). Wiersz
> „VAT (23%)” → „w tym VAT” liczony regułą z sekcji 4 (przykład zakłada sok 5% — stawkę wpisuje
> Właściciel w panelu). „Przejdź do płatności” + `alert()` → „Przejdź do zamówienia”.

> **Pod spodem**: `cart` (`Map`) zostaje; po każdej zmianie `zapiszKoszyk()` (P1).

**Krok 3 — formularz zamówienia** (ten sam panel; lista pozycji zastąpiona formularzem;
„← Wróć do koszyka” przywraca listę bez utraty wpisanych danych).

```
┌──────────── Zamówienie ─────── ✕ ┐
│ ← Wróć do koszyka                │
│ Imię i nazwisko*  [            ] │
│ E-mail*           [            ] │
│ Telefon*          [            ] │
│ Preferowany termin odbioru       │
│   [np. sobota przed południem ]  │
│ Płatność*  (•) przelew przed     │
│               odbiorem           │
│            ( ) gotówka przy      │
│               odbiorze           │
│ [ ] Chcę fakturę                 │
│     NIP* [ ] Nazwa* [ ] Adres* [ ]│
│ Uwagi             [            ] │
│ [ ] Mam ukończone 18 lat*        │
│ [ ] Akceptuję regulamin*         │
│ [ ] Zgoda na przetwarzanie danych*│
│ Zabezpieczenie: wybierz ikonę [◎]│
│   [🍷][▢][👥][📍][🕐][✉]          │
│ [      Wyślij zamówienie      ]  │
└──────────────────────────────────┘
```

Pola i komunikaty — sekcje 5 i 6. Gwiazdka = wymagane. Pola faktury widoczne i wymagane tylko po
zaznaczeniu „Chcę fakturę”. „Preferowany termin” jest opcjonalny.

> **Pod spodem**: `initZamowienie()` w `main.js`. Wyzwanie antyspamowe — ten sam mechanizm co
> formularz kontaktowy (sekcja 5.3), pole-pułapka `website` (ukryte, jak w kontakcie).

**Krok 4 — potwierdzenie** (ten sam panel; jedyny przycisk „Zamknij”).

```
┌──────────────────────────────────┐
│ ✓ Dziękujemy! Zamówienie         │
│   WKG-261203-7F3A przyjęte.      │
│ Potwierdzimy je i uzgodnimy      │
│ termin odbioru w ciągu 48 godzin.│
│ Dane do przelewu wysłaliśmy      │
│ na Twój adres e-mail.            │
│ [            Zamknij           ] │
└──────────────────────────────────┘
```

> **Pod spodem**: `POST api/zamowienie` → 200. Koszyk czyszczony (pamięć + `localStorage`).
> Przy gotówce zdanie „Dane do przelewu…” zastępuje „Zapłacisz gotówką przy odbiorze.”

**Krok 5 — mail do Ani** — wzór w sekcji 5.4.

### US2 — Pan Marek z firmy, telefon, gotówka, faktura; Właściciel obsługuje

> **Persona A**: Marek, prowadzi agroturystykę, kupuje sok dla gości. Zamawia z telefonu
> (390 px), w dwóch podejściach. Chce fakturę.
> **Persona B**: Właściciel winnicy — odbiera zamówienia w Gmailu na telefonie.

1. Marek dodaje 12 soków, zamyka kartę, wraca wieczorem — **koszyk nadal jest** (P1).
   > **Zmiana vs. stan obecny**: dziś koszyk ginie po odświeżeniu. Po przywróceniu ceny są
   > brane świeżo z cennika; pozycje, których już nie ma / mają `dostepne: false` / nie mają
   > `sprzedaz_online` — są usuwane, a w `#cart-komunikat` pojawia się: „Niektóre produkty nie
   > są już dostępne i zostały usunięte z koszyka: {nazwy}.”
2. Formularz: „gotówka przy odbiorze”, „Chcę fakturę”, NIP `PL 679-017-45-87` (normalizowany do
   cyfr), nazwa i adres firmy. Panel koszyka na telefonie zajmuje cały ekran (jak dziś `.cart-panel`).
3. Właściciel dostaje mail „Nowe zamówienie WKG-…” (wzór 5.4) z `Reply-To` = e-mail Marka,
   klika „Odpowiedz” albo dzwoni i ustala termin. Obsługa zamówienia dzieje się w poczcie —
   w etapie 1 nie ma listy zamówień w panelu.

### US3 — przypadki brzegowe

| Sytuacja | Zachowanie |
|---|---|
| Cena zmieniła się w panelu między dodaniem a wysłaniem | Serwer liczy z aktualnego `wina.json`; potwierdzenie i maile pokazują aktualną sumę |
| Pozycja wyłączona (`dostepne: false`), bez `sprzedaz_online` albo nieznane `id` | 400 `{komunikat, pozycje_niedostepne:[{id,nazwa}]}` (dla nieznanego `id` `nazwa` = `id`); front usuwa te pozycje z koszyka, pokazuje komunikat z 5.5 i wraca do listy |
| Ktoś podmienia `data-price` w DevTools albo dosyła `cena` | Ignorowane — serwer czyta z żądania tylko `id` i `ilosc` |
| `ilosc` 0, ujemna, ułamkowa, nie-liczba, > 99 | 400 `pole: "pozycje"`; front nie pozwala zejść poniżej 1 (jak dziś) ani powyżej 99 |
| Brak zgód / zły e-mail / telefon / NIP | 400 z `pole` i komunikatem inline; formularz zostaje wypełniony |
| Błędne lub wygasłe wyzwanie | 400 `kod: "challenge"` → front pobiera nowe wyzwanie (jak kontakt) |
| Limit zamówień przekroczony | 429, komunikat z 5.5 |
| Brak konfiguracji SMTP lub błąd wysyłki do winnicy | 503, komunikat z telefonem (5.5); koszyk **nie** jest czyszczony |
| Mail do winnicy poszedł, do klienta nie | 200 z `ostrzezenie` (5.5); koszyk czyszczony |
| Pusty koszyk | „Przejdź do zamówienia” nie istnieje (sekcja `#cart-summary` ukryta, jak dziś) |
| Motyw `dark`, 390 px | Kolory z `hsl(var(--…))`, panel na pełną szerokość |
| Brak JS | Karty się nie renderują (stan dzisiejszy) — bez zmian |

### Porównanie: dziś vs. etap 1

| | Dziś | Etap 1 |
|---|---|---|
| Przycisk „Dodaj”, netto na karcie | brak | tylko pozycje z `sprzedaz_online: true` |
| Koszyk na `sklep.html` | brak markupu | panel przeniesiony z `index.html` |
| Trwałość koszyka | pamięć | `localStorage` (P1) |
| VAT w koszyku | jedna stawka z `wina.json` | stawka per produkt, reguła z sekcji 4 |
| Finał | `alert()` | formularz → `POST api/zamowienie` → 2 maile |
| Zapis na dysk | brak | brak |
| Regulamin / polityka | martwe `<button>` w stopkach | strony + linki (włączane przy starcie, sekcja 8) |

## 3. Architecture

```
sklep.html ──► produkty.js  Produkty.stawkaPozycji · policzCeny · renderProductCard
          └──► main.js
                 renderSklep()      przyciskKoszyka / pokazNetto per pozycja
                 initCart()         cart Map ⇄ localStorage["winnica-koszyk"] (P1)
                 initZamowienie()   GET api/zamowienie/opcje · GET api/contact/challenge
                                    POST api/zamowienie
wsgi.py   /api/zamowienie, /api/zamowienie/opcje  (cienkie trasy, wzór formularz_kontaktowy)
  └► zamowienia.py   waliduj · przelicz · numer · limit · tresc_winnica · tresc_klient · zloz
        ├► kontakt.py  sprawdz_wyzwanie · wyslij_wiadomosc (nowe, wydzielone z wyslij)
        └► cennik.py   wczytaj()  (żywy cennik, CENNIK_SCIEZKA)
```

### Pliki i zmiany

| Plik | Zmiana |
|---|---|
| `cennik.py` | `POLA_OPCJONALNE` += `stawka_vat`, `sprzedaz_online`; walidacja w `waliduj()` (sekcja 4) |
| `assets/js/produkty.js` | `Produkty.stawkaPozycji(wino, stawkaGlobalna)` → `wino.stawka_vat ?? stawkaGlobalna`; `policzCeny` i `renderProductCard` liczą netto ze stawki pozycji |
| `assets/js/main.js` | `renderSklep` (opcje per pozycja), `renderCart` (VAT, komunikat, przycisk), `initCart` (guardy, `localStorage`, Esc), nowe `initZamowienie()` w `DOMContentLoaded`; checkout bez `alert()` |
| `sklep.html` | markup koszyka + formularza + potwierdzenia (sekcja 6); potrzebne ikony (`icon-bag`, `icon-close`, `icon-minus`, `icon-plus`, `icon-cart`) już są w jego bloku `<symbol>` |
| `kontakt.py` | wydzielenie `wyslij_wiadomosc(do, temat, tresc, reply_to=None)`; `wyslij()` woła je, zachowanie bez zmian |
| `zamowienia.py` (nowy) | całość logiki zamówienia |
| `wsgi.py` | dwie trasy (sekcja 5) |
| `tools/panel/panel.html`, `tools/panel/panel.js` | pola „Stawka VAT (%)”, „Sprzedaż online” (sekcja 4) |
| `tools/panel/serwer.py` | bez zmian (zapis idzie istniejącym `zapisz`) |
| `regulamin.html`, `polityka-prywatnosci.html` (nowe) | szkice (sekcja 6) |
| `tools/test-zamowienie.py` (nowy), `tools/test-produkty.js`, `tools/test-routing.py`, `tools/test-contact.py` | sekcja 10 |

### Zależności od istniejącego kodu (kontrakty)

- `kontakt.nowe_wyzwanie() -> {token, target, options, expires_in}`; `options` to 6 nazw ikon
  z `IKONY = ("wine","sprout","square","users","map-pin","clock","mail")`, `target` — jedna z nich.
  Front rysuje je jako `<use href="#icon-{nazwa}">`. Token ważny 300 s, podpisany HMAC
  (`CONTACT_CAPTCHA_SECRET`), **nie jest jednorazowy**.
- `kontakt.sprawdz_wyzwanie(token, ikona)` — rzuca `NiepoprawneWyzwanie` (błędny/wygasły/zła ikona)
  albo `BrakKonfiguracji` (brak sekretu).
- `kontakt._smtp_config()` — z env `CONTACT_SMTP_HOST`, `CONTACT_SMTP_PORT` (587), `CONTACT_TO`,
  `CONTACT_FROM`, `CONTACT_SMTP_SSL`, login z panelu lub `CONTACT_SMTP_USER/PASSWORD`; rzuca
  `BrakKonfiguracji`. Wysyłka: timeout 10 s, błąd → `BladWysylki`.
- `kontakt.MAX_CIAZAR_ZADANIA = 16 KiB` — ten sam limit ciała dla zamówienia.
- **Znany błąd (poza tym spec, `TODO.md`)**: w HTML nie ma `<symbol id="icon-sprout">`, więc ikona
  „sprout” w wyzwaniu jest pusta. Do naprawy przed startem (sekcja 8) — dotyczy też kontaktu.

### Decyzje techniczne

- **Numer zamówienia** `WKG-RRMMDD-XXXX`: data w strefie `Europe/Warsaw`, `XXXX` = 4 wielkie
  znaki hex z `secrets.token_hex(2)`. Bez licznika i bez sprawdzania kolizji (brak zapisu) —
  świadoma decyzja; ewentualna kolizja nie psuje niczego poza czytelnością w poczcie.
- **Brak zapisu na dysk**: zamówienie żyje wyłącznie w dwóch mailach. Utrata maila = utrata
  zamówienia — świadome ryzyko etapu 1 (zapis zamówień = etap 3).
- **Limit nadużyć** (mail idzie na adres z formularza): w pamięci procesu, bez dysku —
  **5 zamówień / 10 min na IP** i **30 zamówień / 10 min łącznie**; po przekroczeniu 429.
  IP: `request.remote_addr`; gdy to `127.0.0.1`/`::1` (gunicorn za nginx), **ostatni** element
  `X-Forwarded-For` (dopisany przez nasz nginx), a bez nagłówka — `remote_addr`. Limit jest
  per proces gunicorna — akceptowalne przy tej skali.

## 4. Data Models

### `data/wina.json` — dwa nowe pola **opcjonalne** na pozycji

Istniejące pola (standard `content/wina-json`): wymagane `id, nazwa, kategoria, pojemnosc_ml,
cena_brutto, rabat_procent, dostepne, opis, zdjecie`; na poziomie pliku `stawka_vat` (dziś `0.23`)
i `kategorie`. `cena_brutto` to cena regularna; cena do zapłaty
`cena = round(cena_brutto × (1 − rabat_procent/100), 2)`.

| Pole | Typ | Brak pola | Walidacja (`cennik.py`) |
|---|---|---|---|
| `stawka_vat` | liczba | stawka globalna pliku | `0 ≤ x < 1`, maks. 4 miejsca po przecinku; komunikat „Stawka VAT musi być ułamkiem od 0 do 1, np. 0.05” |
| `sprzedaz_online` | bool | `false` | tylko `true`/`false`; komunikat „Sprzedaż online: tak/nie” |

- Nadal zapisujemy **tylko brutto** (GUARDRAILS BLOCK #3).
- **Pozycja soku istnieje**: `id: "sok-winogronowy-750ml"`, `kategoria: "Soki"`. Wersja w repo ma
  niespójne dane (`nazwa` „750ML”, `pojemnosc_ml: 3000`, opis „3L”, `rabat_procent: 20`) — to dane
  startowe; żywy cennik jest na produkcji i poprawia go Właściciel w panelu (sekcja 8). W ramach
  tego specu **nie** zmieniamy `data/wina.json` w repo; testy używają własnych danych w katalogu
  tymczasowym (`CENNIK_SCIEZKA`), jak `tools/test-panel-auth.py`.

### Reguła VAT (identyczna w `produkty.js`/`main.js` i `zamowienia.py`)

1. `wartosc_pozycji = round(cena × ilosc, 2)`
2. Pozycje grupowane po stawce; dla każdej stawki `s`: `vat_s = round(B_s − B_s / (1 + s), 2)`,
   gdzie `B_s` = suma `wartosc_pozycji` z tą stawką.
3. `vat = Σ vat_s`, `suma = Σ wartosc_pozycji`. Zaokrąglenie: połowa w górę od 0,005
   (Python: `Decimal.quantize(Decimal("0.01"), ROUND_HALF_UP)`; JS: `Math.round((x + Number.EPSILON) * 100) / 100`).

Przykład: 6 × 15,00 zł, stawka 0,05 → `B = 90,00`, `vat = round(90 − 85,714…) = 4,29`.

### Panel — pola pozycji

- „Stawka VAT (%)”: `<input type="number" min="0" max="99.99" step="0.01">`, placeholder =
  stawka globalna × 100 (np. „23 (domyślna)”). Puste → pole `stawka_vat` **usuwane** z pozycji.
  Wartość → `round(x / 100, 4)`. Wczytanie: `stawka_vat × 100`.
- „Sprzedaż online”: checkbox; zaznaczony → `sprzedaz_online: true`, odznaczony → pole usuwane.
- Zapis istniejącym mechanizmem (`zapisz_bezpiecznie`, `fetch` względny).

### `localStorage["winnica-koszyk"]` (P1)

```json
{ "v": 1, "pozycje": { "sok-winogronowy-750ml": 6 } }
```

Odczyt: nieczytelny JSON, `v ≠ 1` albo zły kształt → pusty koszyk (i usunięcie klucza);
ilość nie-całkowita lub < 1 → pozycja pominięta; > 99 → 99. Bez cen, nazw i danych osobowych.

## 5. API Contracts

### 5.1 `GET /api/zamowienie/opcje`

`200 {"przelew": true|false}` — `true` gdy ustawione `ZAMOWIENIA_NUMER_KONTA`. `Cache-Control: no-store`.

### 5.2 `POST /api/zamowienie`

Ciało maks. 16 KiB (413). Żądanie:

```json
{
  "challenge_token": "…", "selected_icon": "wine", "website": "",
  "pozycje": [ { "id": "sok-winogronowy-750ml", "ilosc": 6 } ],
  "klient": { "imie": "Anna Nowak", "email": "anna@example.pl", "telefon": "600 100 200" },
  "termin": "sobota przed południem",
  "platnosc": "przelew",
  "faktura": null,
  "uwagi": "",
  "zgody": { "pelnoletnosc": true, "regulamin": true, "dane": true }
}
```

Walidacja (`pole` w odpowiedzi 400 = nazwa z tej tabeli):

| Pole | Reguła |
|---|---|
| `website` | niepuste → 400 „Nie udało się złożyć zamówienia.” (bez `pole`) |
| `pozycje` | lista 1–20 elementów; `id` string; `ilosc` int 1–99; powtórzone `id` sumowane (suma też ≤ 99) |
| `klient.imie` | wymagane, ≤ 120 znaków, bez `\r\n` |
| `klient.email` | wymagane, ≤ 254, regex jak w kontakcie `^[^@\s]+@[^@\s]+\.[^@\s]+$` |
| `klient.telefon` | wymagane, ≤ 40, dozwolone cyfry, spacja, `+`, `-`, `(`, `)`; min. 9 cyfr |
| `termin` | opcjonalne, ≤ 200, bez `\r\n` |
| `platnosc` | `"przelew"`, `"gotowka"`, `"blik"` albo `"karta"` (trzy ostatnie = płatność przy odbiorze; inna wartość → 400). `"przelew"` przy braku `ZAMOWIENIA_NUMER_KONTA` → **503** (problem konfiguracji, nie danych klienta) |
| `faktura` | `null` = bez faktury; obiekt = wszystkie pięć wymagane: `nip` (po usunięciu `PL`, spacji i `-` 10 cyfr, suma kontrolna: wagi 6,5,7,2,3,4,5,6,7, `suma mod 11` = ostatnia cyfra, wynik 10 = błąd), `nazwa` ≤ 200, `adres` (ulica i numer) ≤ 300, `kod_pocztowy` `^\d{2}-\d{3}$` („Kod pocztowy w formacie 00-000.”), `miejscowosc` ≤ 100 |
| `uwagi` | opcjonalne, ≤ 1000 |
| `zgody.*` | wszystkie trzy muszą być `true`; przy braku zwracane jest `pole` **pierwszej** brakującej w kolejności `pelnoletnosc`, `regulamin`, `dane` |

Front przy niezaznaczonym „Chcę fakturę” wysyła `faktura: null`.

Mapowanie `pole` (serwer) → `name` w formularzu (sekcja 6), używane do fokusu i komunikatu:
`klient.imie→imie`, `klient.email→email`, `klient.telefon→telefon`, `termin→termin`,
`platnosc→platnosc`, `faktura.nip→nip`, `faktura.nazwa→nazwa`, `faktura.adres→adres`,
`faktura.kod_pocztowy→kod_pocztowy`, `faktura.miejscowosc→miejscowosc`,
`uwagi→uwagi`, `zgody.pelnoletnosc→zgoda_pelnoletnosc`, `zgody.regulamin→zgoda_regulamin`,
`zgody.dane→zgoda_dane`. `pozycje` nie ma pola — obsługa jak w US3. Komunikat bez `pole` →
pokazywany w `#zamowienie-komunikat` nad przyciskiem wysyłki.

Odpowiedzi (`Content-Type: application/json`, `Cache-Control: no-store`):

| Kod | Ciało |
|---|---|
| 200 | `{"ok":true,"numer":"WKG-261203-7F3A","suma":90.0,"vat":4.29,"platnosc":"przelew"}` + opcjonalnie `"ostrzezenie":"…"`. `suma`/`vat` to liczby w zł (2 miejsca); front formatuje `Produkty.formatujCene` |
| 400 | `{"ok":false,"komunikat":"…","pole":"klient.email"}`; dla pozycji: `"pozycje_niedostepne":[{"id":"…","nazwa":"…"}]` |
| 400 | `{"ok":false,"kod":"challenge","komunikat":"…"}` |
| 413 | `{"ok":false,"komunikat":"Zamówienie jest za duże."}` |
| 429 | `{"ok":false,"komunikat":"…"}` (5.5) |
| 503 | `{"ok":false,"komunikat":"…"}` — brak SMTP/sekretu wyzwania, `przelew` bez numeru konta, błąd wysyłki do winnicy |

Kolejność: wyzwanie → walidacja → limit → przeliczenie → mail do winnicy (błąd = 503, limit
nie jest zużywany) → mail do klienta (błąd = 200 + `ostrzezenie`).

### 5.3 Wyzwanie antyspamowe

Front pobiera `GET api/contact/challenge` (istniejąca trasa) przy otwarciu formularza i po
każdej odpowiedzi `kod: "challenge"`; rysuje `options` jako przyciski z `<use href="#icon-{nazwa}">`,
`target` jako wzór. Wysyła `challenge_token` = `token`, `selected_icon` = nazwa klikniętej ikony.
Wzór kodu: `initContactForm` (`#contact-challenge-*`); w formularzu zamówienia prefiks `#zamowienie-challenge-*`.

### 5.4 Treść maili (tekst, UTF-8, nadawca `CONTACT_FROM`)

Wspólne dane sprzedawcy — od SPEC-012 edytowane w panelu (`sprzedawca.wczytaj()`,
`sprzedawca.tekst_sprzedawcy()`); wcześniej stała `SPRZEDAWCA` w `zamowienia.py`. Wartości startowe: „Winnica Kielna Góra, Kielnarowa 303, 36-020 Tyczyn, NIP 6790174587,
tel. +48 788 058 533, kielnarowa303@gmail.com”.

**Do winnicy** — `To: ZAMOWIENIA_DO || CONTACT_TO`, `Reply-To: e-mail klienta`,
temat `Nowe zamówienie {numer} — {suma} zł`:

```
Zamówienie {numer} ({RRRR-MM-DD GG:MM}, Europe/Warsaw)

Klient: {imie}
E-mail: {email}
Telefon: {telefon}
Płatność: {przelew przed odbiorem | gotówka przy odbiorze | BLIK przy odbiorze | karta płatnicza przy odbiorze}
Preferowany termin odbioru: {termin | (nie podano)}
Faktura: {NIE | TAK — NIP {nip}, {nazwa}, {adres}, {kod_pocztowy} {miejscowosc}}
Uwagi: {uwagi | (brak)}

{ilosc} × {nazwa} ({pojemnosc})   {cena} zł   {wartosc} zł   (VAT {stawka}%)

(kwoty w mailach z przecinkiem dziesiętnym i 2 miejscami, np. `90,00`; stawka jako procent bez zbędnych zer, przecinek dziesiętny: `0.05→5`, `0.085→8,5`; pojemność jak `Produkty.opisPodtytul`: `750 ml`, `1,5 l`)
…
Razem brutto: {suma} zł, w tym VAT: {vat} zł

Potwierdź zamówienie i termin odbioru klientowi w ciągu 48 godzin.
```

**Do klienta** — `To: e-mail klienta`, `Reply-To: ZAMOWIENIA_DO || CONTACT_TO`,
temat `Winnica Kielna Góra — zamówienie {numer}`. Z danych klienta wstawiamy **tylko** `imie`
(obcięte do 60 znaków); `termin`, `uwagi` i dane faktury do maila klienta **nie trafiają**.

```
Dzień dobry {imie},

dziękujemy za zamówienie {numer}.

{pozycje jak wyżej}
Razem brutto: {suma} zł, w tym VAT: {vat} zł

Odbiór osobisty w winnicy: Kielnarowa 303, 36-020 Tyczyn.
Potwierdzimy zamówienie i uzgodnimy termin odbioru w ciągu 48 godzin.

[przelew]  Prosimy o przelew przed odbiorem:
           odbiorca: Winnica Kielna Góra, nr konta: {ZAMOWIENIA_NUMER_KONTA}
           kwota: {suma} zł, tytuł: Zamówienie {numer}
           Towar wydamy po zaksięgowaniu wpłaty.
[gotówka]  Płatność gotówką przy odbiorze.   [blik] Płatność BLIK-iem przy odbiorze.
[karta]    Płatność kartą płatniczą przy odbiorze.

Przy odbiorze poprosimy o dokument potwierdzający pełnoletność.
Regulamin: {adres strony}/regulamin.html

{SPRZEDAWCA}
```

`{adres strony}` = `request.host_url` + `request.script_root`.

### 5.5 Komunikaty front-endu (dokładne brzmienie)

| Sytuacja | Tekst (inline, `role="status"` / `aria-live`) |
|---|---|
| Sukces | jak w US1 krok 4 |
| `ostrzezenie` (200) | „Zamówienie {numer} dotarło do nas, ale nie udało się wysłać potwierdzenia na Twój adres. Zapisz numer — odezwiemy się w ciągu 48 godzin.” |
| 400 walidacja | `komunikat` z serwera przy polu `pole` (fokus na pole) |
| 400 pozycje | „Niektóre produkty nie są już dostępne i zostały usunięte z koszyka: {nazwy}.” |
| 429 | „Za dużo zamówień w krótkim czasie. Spróbuj za kilka minut albo zadzwoń: +48 788 058 533.” |
| 503 / błąd sieci | „Zamówienia są chwilowo niedostępne. Zadzwoń: +48 788 058 533 albo spróbuj później.” |
| Wyzwanie nie wybrane | „Wybierz ikonę przed wysłaniem zamówienia.” |

Komunikaty walidacji serwera (dokładne brzmienie):

| Reguła | Komunikat |
|---|---|
| pole wymagane puste | „Uzupełnij pole: {etykieta}.” |
| za długie | „Pole {etykieta} jest za długie (maks. {n} znaków).” |
| znaki nowej linii w polu jednowierszowym | „Pole {etykieta} zawiera niedozwolone znaki.” |
| e-mail | „Podaj prawidłowy adres e-mail.” |
| telefon | „Podaj numer telefonu (min. 9 cyfr).” |
| `platnosc` spoza listy | „Wybierz sposób płatności.” |
| NIP | „Nieprawidłowy NIP.” |
| zgoda | „Zaznacz wymagane zgody.” |
| `pozycje` (format, ilość) | „Nieprawidłowa zawartość koszyka.” |
| nieczytelne ciało | „Nieczytelne zamówienie.” |

`{etykieta}` = etykieta pola z formularza (np. „Imię i nazwisko”, „Telefon”, „Adres (faktura)”).

## 6. UI/UX

**Od SPEC-013 markup panelu jest szablonem `htmlPaneluKoszyka()` w `main.js`** (wstawianym na
każdej stronie z `#cart-button`); poniższy opis struktury nadal obowiązuje, zmienia się tylko
miejsce, w którym markup żyje.

### Markup na `sklep.html` (przed `<script>` na końcu `<body>`, punktowo — `content/html-editing`)

Skopiować z `index.html` bez zmian struktury: `#cart-overlay`, `#cart-panel` z `#cart-items-count`,
`#close-cart`, `#cart-empty`, `#cart-items`, `#cart-summary` (`#cart-tax-label`, `#cart-tax`,
`#cart-total`, `#checkout`). Zmiany względem kopii:

- `#cart-tax-label` tekst „w tym VAT:”; `#checkout` tekst „Przejdź do zamówienia”;
- w `#cart-summary` nad przyciskiem: `<p class="text-sm text-muted-foreground">Odbiór osobisty w winnicy — termin uzgodnimy telefonicznie lub mailowo.</p>`;
- na górze panelu (pod nagłówkiem) `<p id="cart-komunikat" hidden role="status"></p>`;
- nowe kontenery w `#cart-panel`: `#zamowienie` (formularz, `hidden`) i `#zamowienie-sukces`
  (`hidden`). Przyciski: `#zamowienie-wroc` („← Wróć do koszyka”), `#zamowienie-wyslij`
  („Wyślij zamówienie”, `disabled` w trakcie wysyłki), `#zamowienie-zamknij` („Zamknij” w sukcesie);
  komunikaty ogólne: `#zamowienie-komunikat`; numer w sukcesie: `#zamowienie-numer`. Stany panelu: **lista** (`#cart-empty`/`#cart-items`/`#cart-summary`) →
  **formularz** (`#zamowienie`) → **sukces** (`#zamowienie-sukces`); widoczny zawsze jeden.
- Pola formularza: `name` = klucze z 5.2 (`imie`, `email`, `telefon`, `termin`, `platnosc`,
  `faktura_chce`, `nip`, `nazwa`, `adres`, `kod_pocztowy`, `miejscowosc`, `uwagi`, `zgoda_pelnoletnosc`, `zgoda_regulamin`,
  `zgoda_dane`, `website`), każde z `<label>`.
- Etykiety zgód: „Mam ukończone 18 lat.”, „Akceptuję regulamin sklepu.” (link do `regulamin.html`,
  nowa karta), „Zgadzam się na przetwarzanie moich danych przez Winnicę Kielna Góra w celu
  realizacji zamówienia.” (link do `polityka-prywatnosci.html`).
- `index.html`: elementy koszyka zostają jak są (`hidden`) — kodu koszyka **nie** usuwamy
  (GUARDRAILS granica #6).

### Zachowanie (`main.js`)

- `initCart()` i `initZamowienie()` wychodzą od razu, gdy nie ma `#cart-panel` (inne strony).
- Esc i klik w `#cart-overlay` zamykają panel w każdym stanie; po sukcesie zamknięcie wraca do
  stanu „lista” (pustej).
- Przy otwarciu formularza: `GET api/zamowienie/opcje` → gdy `przelew: false`, opcja przelewu
  ukryta, domyślnie zaznaczona gotówka.
- Fokus: po przejściu do formularza na pierwsze pole; po sukcesie na nagłówek potwierdzenia.

### Style

Nowe klasy w `assets/css/custom.css` z prefiksem `.zamowienie-` (pola, grupy radio, komunikaty,
wyzwanie — wzór `.contact-challenge__*`), kolory wyłącznie `hsl(var(--…))`, klasy Tailwinda tylko
istniejące w bundlu (`frontend/styling`). Bez nowych zmiennych motywu (inaczej: obie palety
w `themeStyles`, GUARDRAILS BLOCK #1).

### Regulamin i polityka prywatności (szkice)

Nowe pliki `regulamin.html` i `polityka-prywatnosci.html` — szkielet strony (head z bramką wieku,
menu, stopka, motywy) skopiowany z `noclegi.html`, bez `aria-current` w menu (pozycji nie ma w menu).
`<title>`: „Regulamin sklepu — Winnica Kielna Góra” / „Polityka prywatności — Winnica Kielna Góra”;
`<meta name="robots" content="noindex">` do czasu startu. Na górze treści widoczna ramka
„SZKIC — do przeglądu prawnika”, usuwana przy starcie.

Regulamin — sekcje: 1. Sprzedawca (dane z `SPRZEDAWCA`; „forma prawna: [DO UZUPELNIENIA]”),
2. Zakres (sok i wina; sprzedaż alkoholu wyłącznie osobom pełnoletnim), 3. Składanie zamówienia
(formularz, numer, potwierdzenie do 48 h — dopiero ono zawiera umowę), 4. Ceny (brutto z VAT),
5. Płatność (gotówka przy odbiorze / przelew przed odbiorem), 6. Odbiór osobisty (miejsce, termin
uzgadniany, weryfikacja pełnoletności przy wydaniu), 7. Faktury, 8. Odstąpienie od umowy
i reklamacje („[DO UZUPELNIENIA]”), 9. Dane osobowe (odesłanie do polityki), 10. Postanowienia końcowe.

Polityka prywatności — sekcje: administrator (`SPRZEDAWCA`), zakres danych (z formularzy kontaktu
i zamówienia), cel i podstawa (realizacja zamówienia / odpowiedź na wiadomość), odbiorcy (dostawca
poczty), okres przechowywania („[DO UZUPELNIENIA]”), prawa osoby, `localStorage` (motyw, bramka
wieku, koszyk — bez danych osobowych), kontakt.

**Linki w stopkach**: `<button>Polityka Prywatności</button>` / `<button>Regulamin</button>` →
`<a href>` z tymi samymi klasami w **12 plikach**: `index.html`, `sklep.html`, `noclegi.html`,
`odmiany-winogron.html` (prefiks `./`) i 8 × `wina/*.html` (prefiks `../`). Kontrola: polecenie
z `content/menu-i-stopka`. Linki, wpisy w `PLIKI_PUBLICZNE` (`wsgi.py`) i `sitemap.xml` — w kroku
startu (sekcja 8), żeby do tego czasu nie linkować do szkiców.

### Podgląd lokalny przed startem

Repo ma `KOSZYK_WLACZONY = false` i cennik bez `sprzedaz_online`, więc do podglądu:

1. kopia cennika z `sprzedaz_online: true` (i np. `stawka_vat: 0.05`) na soku poza repo, np.
   `cp data/wina.json /tmp/wina-podglad.json` + edycja;
2. `CENNIK_SCIEZKA=/tmp/wina-podglad.json python3 -m flask --app wsgi run --port 8004`
   (prawdziwe trasy `/api/zamowienie`; `tools/dev-server.py` ich nie ma) — bez SMTP zamówienie
   kończy się 503, co jest oczekiwane; pełną ścieżkę pokazuje test z atrapą SMTP;
3. tymczasowo `KOSZYK_WLACZONY = true` w `main.js` — **nie commitować**;
4. szkice regulaminu i polityki: otworzyć plik bezpośrednio z dysku (do startu są 404 przez serwer).

## 7. Configuration

| Nazwa | Gdzie | Znaczenie |
|---|---|---|
| `KOSZYK_WLACZONY` | `assets/js/main.js` | `false` do startu (sekcja 8) |
| `ZAMOWIENIA_NUMER_KONTA` | env (produkcja) | Zapas: numer konta, gdy pole w panelu („Dane sprzedawcy”, SPEC-012) jest puste; oba puste → przelew niedostępny |
| `ZAMOWIENIA_DO` | env, opcjonalnie | Odbiorca maili zamówień; domyślnie `CONTACT_TO` |
| `CONTACT_*`, `CONTACT_CAPTCHA_SECRET` | env / panel | bez zmian, współdzielone z kontaktem |

## 8. Start (checklista włączenia — wykonuje deweloper z Właścicielem)

1. Testy zielone; przegląd w przeglądarce (`classic`, `dark`, 390 px, konsola bez błędów) — zgodnie
   z AGENTS.md: przed użyciem automatyzacji przeglądarki zapytać użytkownika.
2. Brakujący `<symbol id="icon-sprout">` dodany (dotyczy też kontaktu).
3. Regulamin i polityka po przeglądzie prawnika: ramka „SZKIC” i `noindex` (meta + `PLIKI_NIEINDEKSOWANE`)
   usunięte, pola „[DO UZUPELNIENIA]” wypełnione, strony w `sitemap.xml`. **Zrobione wcześniej
   (2026-12-03, decyzja Właściciela):** strony w `PLIKI_PUBLICZNE` jako SZKIC, linki w stopkach 14 stron.
4. `ZAMOWIENIA_NUMER_KONTA` ustawione; zamówienie testowe na własny adres (oba maile dotarły).
5. W panelu (produkcja): dane soku poprawne (nazwa, pojemność, opis), `stawka_vat` soku ustawiona,
   `sprzedaz_online` zaznaczone. **Ten krok faktycznie uruchamia sprzedaż** — wykonać po 1–4.
6. ~~`KOSZYK_WLACZONY = true`, wdrożenie.~~ Wykonane wcześniej, 2026-12-03 (decyzja Wojtka):
   flaga włączona i wdrożona na `master`; bez `sprzedaz_online` na żadnej pozycji klient widzi
   tylko pusty koszyk, a karty wyglądają jak cennik.

## 9. Zmiany w dokumentacji projektu

- `.ai/GUARDRAILS.md`: granica #6 (procedura włączenia = flaga + `sprzedaz_online`, koszyk na
  `sklep.html`); wyjątek #1 (`alert()` znika z koszyka); wyjątek #2 (koszyk w `localStorage`, P1);
  nowy BLOCK „serwer przelicza cenę zamówienia, nigdy nie przyjmuje ceny od klienta”.
- `.ai/standards/content/wina-json.md`: pola `stawka_vat`, `sprzedaz_online`, reguła VAT.
- `.ai/standards/frontend/js-conventions.md`: `localStorage` = motyw, bramka wieku, koszyk;
  usunąć nieaktualne zdanie o `alert()` w `initContactForm` (formularz kontaktowy wysyła przez SMTP).
- `AGENTS.md`: Gotchas (koszyk trwały, brak `alert()`), Where to Look (zamówienia), Project Layout
  (`zamowienia.py`, nowe strony).
- `TODO.maybefuture.md` #38 („jak przywrócić pełną sprzedaż” — instrukcja zdejmowania `hidden`
  w `index.html`) i #7 („koszyk i płatności są zaślepkami”) — przepisać na stan po etapie 1;
  płatności online zostają w #7 jako etap 3.

## 10. Testy

`tools/test-zamowienie.py` (bez Flaska, atrapa jak w `test-panel-auth.py`; cennik w katalogu
tymczasowym; SMTP podmienione na atrapę zbierającą wiadomości):

1. Przeliczenie: rabat, wiele pozycji, dwie stawki VAT, reguła zaokrąglenia (przykład 4,29).
2. Parytet z JS: te same przypadki co w `test-produkty.js` (wspólna tabela wejść/wyjść w teście).
3. Cena/`cena` z żądania ignorowana.
4. Nieznane `id`, `dostepne: false`, brak `sprzedaz_online` → 400 + `pozycje_niedostepne`.
5. `ilosc`: 0, -1, 1.5, "6", 100; duplikaty `id` sumowane i limit 99.
6. Każde pole z tabeli 5.2: brak / za długie / zły format; NIP poprawny, z `PL` i myślnikami, zły.
7. Brak którejkolwiek zgody → 400.
8. `website` niepuste → 400 bez wysyłki.
9. Wyzwanie: zła ikona, wygasły token → 400 `kod: challenge`.
10. Przelew bez `ZAMOWIENIA_NUMER_KONTA` → 503; `opcje` zwraca `przelew: false`.
11. Brak SMTP → 503, żadnego maila; błąd maila do klienta → 200 + `ostrzezenie`.
12. Limit: 6. zamówienie z tego samego IP w 10 min → 429; IP z `X-Forwarded-For` za loopback.
13. Treść maili: tematy, `Reply-To`, mail klienta bez `uwagi`/`termin`/faktury, numer konta tylko przy przelewie.
14. Format numeru `^WKG-\d{6}-[0-9A-F]{4}$`.

`tools/test-produkty.js`: `stawkaPozycji`, netto ze stawki pozycji. `tools/test-contact.py`: bez
regresji po wydzieleniu `wyslij_wiadomosc`. `tools/test-routing.py`: obie trasy; `regulamin.html`
i `polityka-prywatnosci.html` 404 do startu. `cennik.py`: walidacja nowych pól (w istniejącym
teście ścieżki cennika albo w `test-zamowienie.py`).

## Implementation Checklist

Zadania atomowe (jeden plik albo jedna zmiana logiczna). „Zależy od” = musi być zrobione wcześniej.
Status aktualizować tutaj przy każdym zadaniu — to punkt wznowienia dla nowej sesji.

| # | Zadanie | Pliki | Zależy od | Gotowe, gdy |
|---|---|---|---|---|
| T1 | Wstrzyknięcie standardów | — | — | ✅ 2026-12-03 |
| T2 | Potwierdzenie P1–P3 z Właścicielem | — | — | odpowiedź zapisana w sekcji 1; do tego czasu obowiązują rekomendacje |
| T3 | Nowe pola `stawka_vat`, `sprzedaz_online` + walidacja | `cennik.py`, test walidacji w `tools/test-zamowienie.py` (sekcja „cennik”) | T1 | błędne wartości odrzucane z komunikatami z sekcji 4; stare pliki bez pól przechodzą |
| T4 | `Produkty.stawkaPozycji`, netto ze stawki pozycji | `assets/js/produkty.js`, `tools/test-produkty.js` | T1 | `node tools/test-produkty.js` zielony, w tym przypadki reguły VAT z sekcji 4 |
| T5 | Panel: „Stawka VAT (%)”, „Sprzedaż online” | `tools/panel/panel.html`, `tools/panel/panel.js` | T3 | konwersja %↔ułamek i usuwanie pustych pól jak w sekcji 4; zapis przez `zapisz_bezpiecznie` |
| T6 | `kontakt.wyslij_wiadomosc()` wydzielone z `wyslij()` | `kontakt.py` | T1 | `python3 tools/test-contact.py` zielony bez zmian w teście |
| T7 | `zamowienia.py`: walidacja, przeliczenie, numer, limit, treści maili, `zloz()` | `zamowienia.py` (nowy) | T3, T6 | funkcje zgodne z 3–5.4 |
| T8 | Trasy `POST /api/zamowienie`, `GET /api/zamowienie/opcje` | `wsgi.py`, `tools/test-routing.py` | T7 | handler tylko czyta, woła `zamowienia`, mapuje wyjątki; `test-routing.py` zielony |
| T9 | Testy zamówień (sekcja 10, pkt 1–14) | `tools/test-zamowienie.py` | T7, T8 | wszystkie przypadki zielone |
| T10 | Markup koszyka, formularza, potwierdzenia | `sklep.html` | T1 | ids i nazwy pól jak w sekcji 6; `index.html` nietknięty |
| T11 | Brakujący `<symbol id="icon-sprout">` (TODO #40) | `index.html`, `sklep.html` | T10 | ikona widoczna w wyzwaniu na obu stronach |
| T12 | Karty per pozycja + VAT w koszyku | `assets/js/main.js` (`renderSklep`, `renderCart`) | T4, T10 | przycisk/netto tylko przy `sprzedaz_online`; VAT wg sekcji 4; checkout bez `alert()` |
| T13 | Koszyk w `localStorage` (P1) + guardy + Esc | `assets/js/main.js` (`initCart`, `zapiszKoszyk`, `wczytajKoszyk`) | T12, T2 (P1) | przywracanie i komunikat `#cart-komunikat` jak w US2 |
| T14 | `initZamowienie()`: opcje, wyzwanie, wysyłka, stany panelu, komunikaty | `assets/js/main.js` | T8, T10, T12 | ścieżki z US1–US3 i komunikaty 5.5 |
| T15 | Style `.zamowienie-*` | `assets/css/custom.css` | T10 | tylko `hsl(var(--…))`, poprawnie w `classic` i `dark`, 390 px |
| T16 | Szkic `regulamin.html` | `regulamin.html` (nowy) | T1 | sekcje z 6, ramka „SZKIC”, `noindex`, niepodlinkowany |
| T17 | Szkic `polityka-prywatnosci.html` | `polityka-prywatnosci.html` (nowy) | T1 | jw. |
| T18 | Dokumentacja projektu (sekcja 9) | `.ai/GUARDRAILS.md`, `.ai/standards/content/wina-json.md`, `.ai/standards/frontend/js-conventions.md`, `AGENTS.md`, `TODO.maybefuture.md`, `TODO-sklep.md` | T3–T17 | opisy zgodne z kodem |
| T19 | Weryfikacja: standardy + wszystkie `tools/test-*` + przegląd w przeglądarce (podgląd lokalny z sekcji 6) | — | T3–T18 | raport: co sprawdzone, w którym motywie, czego się nie dało |
| T20 | Start (sekcja 8) | — | T19 + prawnik + numer konta | osobna decyzja Właściciela |

Kolejność proponowana: T3 → T4 → T6 → T7 → T8 → T9 (backend z testami) → T5 (panel) →
T10 → T11 → T12 → T13 → T14 → T15 (front) → T16 → T17 → T18 → T19.

### Postęp

- [x] T1 Wstrzyknięcie standardów
- [ ] T2 Potwierdzenie P1–P3
- [x] T3 `cennik.py` — nowe pola
- [x] T4 `produkty.js` — stawka per pozycja
- [x] T5 Panel — nowe pola
- [x] T6 `kontakt.wyslij_wiadomosc()`
- [x] T7 `zamowienia.py`
- [x] T8 Trasy w `wsgi.py`
- [x] T9 `tools/test-zamowienie.py`
- [x] T10 `sklep.html` — markup
- [x] T11 `icon-sprout`
- [x] T12 `main.js` — karty i VAT
- [x] T13 `main.js` — `localStorage`
- [x] T14 `main.js` — `initZamowienie()`
- [x] T15 `custom.css`
- [x] T16 `regulamin.html`
- [x] T17 `polityka-prywatnosci.html`
- [x] T18 Dokumentacja
- [ ] T19 Weryfikacja
- [ ] T20 Start (po prawniku)

## Changelog

### 2026-12-21
- Sposoby płatności zawężone do dwóch: `odbior` (przy odbiorze — gotówka, BLIK lub karta) i `online` (Saferpay). Usunięte `przelew`, `gotowka`, `blik`, `karta`, wyjątek `PrzelewNiedostepny` i `zamowienia.numer_konta()`; `/api/zamowienie/opcje` zwraca tylko `{"online": …}`. Numer konta w panelu (SPEC-012) nie jest już używany w zamówieniach. Regulamin i polityka prywatności poprawione.

### 2026-12-03
- Płatność przy odbiorze także BLIK-iem i kartą płatniczą (`platnosc`: `blik`, `karta`) — decyzja Właściciela.
- P2 zastąpione przez SPEC-013: panel koszyka jako szablon w `main.js`, na wszystkich stronach.
- Runda 3: P1 i P3 potwierdzone, P2 zmienione (koszyk na wszystkich stronach — osobne zadanie); regulamin i polityka opublikowane jako SZKIC z noindex, linki w stopkach.
- Dane sprzedawcy i numer konta z panelu (SPEC-012) zamiast stałych i samego env.
- Faktura: adres rozbity na `adres` (ulica i numer), `kod_pocztowy` i `miejscowosc` — wszystkie wymagane.
- `KOSZYK_WLACZONY = true` przed resztą checklisty startu; sprzedaż bramkowana flagą `sprzedaz_online` w panelu.
- Implementation Checklist rozbita na zadania T1–T20 z zależnościami.
- Domknięcia po drugiej recenzji (PASS 4/5): mapowanie `pole`→`name`, komunikaty walidacji, format liczb w mailach, id przycisków, 503 dla przelewu bez numeru konta, podgląd lokalny.
- Uzupełnienia po recenzji spec-reviewer (NEEDS WORK 3/5): warianty „Nie” dla P1–P3, pełna
  walidacja i kształt odpowiedzi API, trasa `opcje`, reguła VAT i zaokrąglania, wzory maili,
  komunikaty, limit nadużyć (wartości, IP, 429), markup i stany panelu, zawartość szkiców
  regulaminu i polityki, lista 12 stopek, stan pozycji soku, lista testów; usunięta sprzeczność
  „wkrótce” na kartach win; netto tylko na kartach sprzedawanych.
- Initial specification (etap 1 z `TODO-sklep.md`, decyzje z rund 1–2).
