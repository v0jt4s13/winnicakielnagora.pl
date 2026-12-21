# SPEC-014 — Sklep, etap 3a: płatności online przez Saferpay (Payment Page)

Status: **ZAIMPLEMENTOWANY (T1–T15)** — zostały sandbox, przegląd w przeglądarce i start; wcześniej: gotowy do rozpisania zadań — decyzje D1–D8 rozstrzygnięte 2026-12-08;
D9 (regulamin, polityka) w realizacji u prawnika — blokuje start, nie kod (sekcja 1.3).

Rozmiar: **L** — zewnętrzna integracja, sekrety, zapis zamówień na dysk (zmiana GUARDRAILS).
Kurier (druga połowa etapu 3 z `TODO-sklep.md` §4a) jest **poza tym specem**.

Źródła: `docs/bramka-platnosci.md` (terminal wirtualny Saferpay, lista metod, linki),
SPEC-011 (zamówienia z odbiorem osobistym — na nim budujemy), SPEC-012 (dane sprzedawcy),
SPEC-013 (koszyk na wszystkich stronach), `TODO-sklep.md` §4a, `.ai/GUARDRAILS.md`.
Dokumentacja Saferpay czytana 2026-12-08 — fakty z niej są w sekcji 3.1 z adresami;
to, czego nie udało się potwierdzić, jest w sekcji 10 („Do sprawdzenia w sandboksie”).

## 1. Overview

### 1.1 Dlaczego

Dziś (SPEC-011) zamówienie kończy się dwoma mailami, a klient płaci przy odbiorze (gotówka,
BLIK, karta) albo przelewem przed odbiorem. Winnica ma już umowę na **terminal wirtualny
Saferpay** z metodami: Visa, Mastercard, Maestro, VPay, Diners, Discover, JCB, UnionPay, Amex,
Apple Pay, Google Pay, Alipay, WeChat Pay, PayPal, Klarna, BLIK, Account-to-Account
(`docs/bramka-platnosci.md`). Chcemy, żeby klient mógł **zapłacić od razu na stronie**,
a winnica dostawała zamówienie już opłacone.

### 1.2 Co robi ten etap

- W formularzu zamówienia dochodzi sposób płatności **„Zapłać teraz online”**.
- Po wysłaniu formularza serwer zapisuje zamówienie, zakłada płatność w Saferpay
  (`PaymentPage/Initialize`) i przekierowuje klienta na stronę płatności Saferpay.
- Po powrocie (i niezależnie — po powiadomieniu z serwera Saferpay) serwer sprawdza wynik
  (`PaymentPage/Assert`), w razie potrzeby rozlicza (`Transaction/Capture`) i dopiero wtedy
  wysyła **te same dwa maile co w SPEC-011**, z dopiskiem „opłacone online”.
- Odbiór nadal **osobisty** po uzgodnieniu terminu (48 h). Zwroty w pierwszej wersji Właściciel
  robi ręcznie w Backoffice Saferpay.

### 1.3 Decyzje Właściciela

**Rozstrzygnięte 2026-12-08:**

| # | Temat | Decyzja | Skutek w specu |
|---|---|---|---|
| D1 | Zapis zamówień na dysku | **Zgoda** — poza repo (wzór `CENNIK_SCIEZKA`) | `ZAMOWIENIA_SCIEZKA`, sekcja 4; przed kodem zmiana GUARDRAILS (granica #3, nowy wyjątek, ADR) — etap 2 w sekcji 11 |
| D3 | Metody na stronie Saferpay | **BLIK, Visa, Mastercard, Apple Pay, Google Pay** | `PaymentMethods: ["BLIK","VISA","MASTERCARD"]`, `Wallets: ["APPLEPAY","GOOGLEPAY"]` (sekcja 5.5); pozostałe metody z umowy niepokazywane |
| D4 | Dotychczasowe płatności | **Zostają wszystkie** (przelew, gotówka / BLIK / karta przy odbiorze); online to dodatkowa opcja | sekcja 2, US1 krok 1; tabela porównawcza |
| D5 | Publiczny adres powrotu | **`https://winnicakielnagora.pl/`** | `PLATNOSCI_ADRES_PUBLICZNY=https://winnicakielnagora.pl` (sekcja 7); warunek startu w sekcji 10, pkt 8 |
| D6 | Karta bez przesunięcia odpowiedzialności (3-D Secure) | **Przyjmujemy**, z dopiskiem w mailu do winnicy | sekcja 3.3 |
| D7 | Retencja plików zamówień | **5 lat od końca roku**, potem usunięcie ręczne | sekcja 8 |
| D2 | Kiedy pobieramy pieniądze | **Od razu** — Capture zaraz po `AUTHORIZED`; gdy towaru brak, zwrot ręcznie w Backoffice | maszyna stanów w sekcji 4 bez zmian; panel bez przycisku rozliczenia |
| D8 | Konto testowe Saferpay | **Założone** (Wojtek); dane API przekazywane poza repo, tylko do env | testy w sandboksie (sekcja 9) odblokowane; dane logowania nigdy w repo (STOP #1, #2) |
| — | Waluta | **PLN** | `CurrencyCode: "PLN"` |
| — | Wersja API | **JSON API Spec-Version 1.55** (wydana 2026-11-10) | `SpecVersion: "1.55"` (sekcja 3.1) |

**Otwarte:**

| # | Pytanie | Rekomendacja | Dlaczego to blokuje |
|---|---|---|---|
| D9 | Regulamin i polityka: dopisanie płatności online, operatora (SIX/Worldline) jako odbiorcy danych, zwrotów, okresu przechowywania (D7) | **Szkic zapisów gotowy** (2026-12-08): regulamin pkt 3, 5, 6, 8; polityka pkt 2–5. Czeka na przegląd prawnika — miejsca `[DO UZUPELNIENIA]` (operator, moment zawarcia umowy, termin zwrotu, podstawy RODO) | Nie blokuje kodu; blokuje start (sekcja 11, etap 7) |

## 2. User Stories

### US1 — Pani Ania płaci BLIK-iem online (ścieżka główna)

**Persona**: Anna, 45 lat, z Rzeszowa, telefon. Chce zamówić 6 butelek soku i mieć to z głowy.

1. Koszyk i formularz — jak w SPEC-011 (panel z `htmlPaneluKoszyka()`, `initZamowienie()`).
   Sposób płatności:
   ```
   ┌──────────────────────────────────────────────┐
   │ Sposób płatności                             │
   │ (•) Zapłać teraz online — BLIK, karta,       │
   │     Apple Pay, Google Pay                    │
   │ ( ) przelew przed odbiorem                   │
   │ ( ) gotówka / BLIK / karta przy odbiorze     │
   │                [ Przejdź do płatności ]      │
   └──────────────────────────────────────────────┘
   ```
   **Zmiana vs. stan obecny**: dziś cztery radia (`przelew`, `gotowka`, `blik`, `karta`)
   i przycisk „Wyślij zamówienie”. Dochodzi radio `online` (pierwsze, gdy dostępne), a etykieta
   przycisku zmienia się na „Przejdź do płatności”, gdy jest zaznaczone. Opcja `online` jest
   ukryta, gdy `GET api/zamowienie/opcje` zwraca `"online": false` (wzór: ukrywanie przelewu).
2. Kliknięcie → `POST api/zamowienie` z `"platnosc": "online"`.
   **Pod spodem**: `zamowienia.zloz()` — wyzwanie → walidacja → limit → przeliczenie z
   `cennik.wczytaj()` (cena **nigdy** z przeglądarki, BLOCK #10) → `zamowienia_zapis.utworz()`
   zapisuje plik zamówienia ze statusem `oczekuje` → `saferpay.inicjuj()` (`PaymentPage/Initialize`)
   → zapis `token` w pliku → odpowiedź `200 {"ok":true,"numer":"WKG-…","przekierowanie":"https://…saferpay…"}`.
   **Maile jeszcze nie idą.** Front: `window.location.assign(wynik.przekierowanie)`;
   koszyk w `localStorage` **zostaje** do potwierdzenia płatności.
3. Strona Saferpay (poza naszą witryną): Anna wybiera BLIK, wpisuje kod, zatwierdza w banku.
4. Saferpay wraca na `platnosc.html?nr=WKG-…&k=<klucz>`:
   ```
   ┌──────────────────────────────────────────────┐
   │  Sprawdzamy płatność…                         │   (≤ kilka sekund)
   └──────────────────────────────────────────────┘
   ┌──────────────────────────────────────────────┐
   │  Dziękujemy! Zamówienie WKG-261208-7F3A       │
   │  jest opłacone (90,00 zł).                    │
   │  Potwierdzimy termin odbioru w ciągu 48 h.    │
   │  [ Wróć do sklepu ]                           │
   └──────────────────────────────────────────────┘
   ```
   **Pod spodem**: `initPlatnosc()` w `main.js` (tylko gdy jest `#platnosc-wynik`) →
   `POST api/platnosc/potwierdz {nr,k}` → `platnosci.potwierdz()`: blokada pliku zamówienia,
   `PaymentPage/Assert`, gdy `AUTHORIZED` → `Transaction/Capture`, status `oplacone`,
   maile (winnica + klient). Odpowiedź `{"status":"oplacone","suma":90.0}` → front czyści koszyk.

### US2 — Pan Marek płaci kartą i zamyka kartę przeglądarki przed powrotem; Właściciel zwraca pieniądze

**Persona**: Marek, firma, laptop, chce fakturę. Po 3-D Secure zamyka zakładkę.

1. Płatność kartą przechodzi, ale przeglądarka **nie wraca** na `platnosc.html`.
2. Saferpay sam woła `GET api/platnosc/powiadomienie?nr=…&k=…` (serwer→serwer).
   **Pod spodem**: ta sama `platnosci.potwierdz()`; Assert, Capture, maile. Odpowiedź 200
   (Saferpay ponawia do 3 razy przy braku 200 / timeoucie 10 s).
   **Zmiana vs. stan obecny**: dziś nie ma żadnego wejścia od strony operatora.
3. Gdy Marek jednak wróci później — `potwierdz()` widzi `oplacone` i **nie** wysyła maili
   drugi raz (blokada + status; Saferpay wymaga obsługi obu wywołań jako jednej płatności).
4. Właściciel dostaje mail „Zamówienie WKG-… — OPŁACONE ONLINE (karta Visa, 90,00 zł,
   transakcja 723n4MAjMdhjSAhAKEUdA8jtl9jb)”. Sok się skończył → dzwoni do klienta,
   robi zwrot w Backoffice Saferpay (w tej wersji bez przycisku w panelu).

### US3 — przypadki brzegowe

| Sytuacja | Co widzi klient | Co robi serwer |
|---|---|---|
| Klient klika „Anuluj” na stronie Saferpay | `platnosc.html`: „Płatność nie doszła do skutku. Koszyk czeka — możesz spróbować ponownie albo wybrać płatność przy odbiorze.” + przycisk „Wróć do koszyka” | Assert zwraca błąd (np. `TRANSACTION_ABORTED`) → status `nieoplacone`; **bez maili** |
| Saferpay niedostępny przy Initialize | komunikat inline w formularzu: „Płatności online chwilowo nie działają. Wybierz płatność przy odbiorze albo spróbuj za chwilę.” | 503; plik zamówienia → `nieoplacone` (`blad_inicjacji`); limit nie zużyty |
| Status `PENDING` (np. wolny BLIK) | „Płatność jest przetwarzana. Wyślemy e-mail, gdy się zaksięguje.” | status `w_toku`; rozstrzyga powiadomienie albo kolejne `potwierdz` z `platnosc.html` (odświeżenie po 5 s, maks. 3 razy — nie odpytujemy Saferpay w pętli) |
| Zmieniona cena w panelu między koszykiem a płatnością | kwota na stronie Saferpay = kwota z cennika w chwili zamówienia | kwota zapisana w pliku zamówienia; Assert porównuje `Amount` z zapisem — rozjazd = status `do_sprawdzenia` + mail do winnicy |
| Ktoś zgaduje adres `platnosc.html?nr=…` | „Nie znaleziono płatności.” | `k` (32 znaki z `secrets.token_urlsafe`) porównywany `hmac.compare_digest`; bez zgodnego `k` → 404 |
| Telefon 390 px, motyw `dark` | `platnosc.html` w obu motywach witryny | strona używa `themeStyles` jak reszta witryny (własny system motywów — bez drugiego mechanizmu) |
| Brak konfiguracji Saferpay (env) | opcja „online” niewidoczna | `opcje()` → `"online": false`; `POST` z `online` → 503 |

### Porównanie: SPEC-011 vs. ten etap

| | Płatność przy odbiorze / przelew (bez zmian) | Online (nowe) |
|---|---|---|
| Zapis na dysk | nie | tak, `ZAMOWIENIA_SCIEZKA` |
| Maile | od razu po formularzu | po potwierdzeniu płatności |
| Kwota | liczona z cennika | liczona z cennika, zapisana w pliku, sprawdzana w Assert |
| Odpowiedź `POST` | `numer`, `suma`, `vat` | + `przekierowanie` |
| Ekran końcowy | `#zamowienie-sukces` w panelu koszyka | `platnosc.html` |

## 3. Architecture

```
panel koszyka (main.js: initZamowienie)
   │ POST api/zamowienie {platnosc:"online", …}
   ▼
wsgi.py  /api/zamowienie ─► zamowienia.zloz()
                               ├─ (bez zmian) wyzwanie · waliduj · limit · przelicz
                               ├─ zamowienia_zapis.utworz(zam, z) → plik ZAMOWIENIA_SCIEZKA/WKG-….json
                               └─ saferpay.inicjuj(nr, kwota_gr, opis, urls) → RedirectUrl
przeglądarka ─► strona Saferpay ─► platnosc.html?nr&k
                                       │ POST api/platnosc/potwierdz {nr,k}   (initPlatnosc)
Saferpay ─────► GET api/platnosc/powiadomienie?nr&k
                    ▼
wsgi.py (cienkie trasy) ─► platnosci.potwierdz(nr, k)
                               ├─ zamowienia_zapis.blokada(nr)  (flock, wzór cennik.zapisz_bezpiecznie)
                               ├─ saferpay.assert_(token) → [saferpay.capture(id)]
                               ├─ zapis statusu
                               └─ zamowienia.wyslij_maile(…)   (te same treści co SPEC-011 + dopisek)
```

### 3.1 Fakty z dokumentacji Saferpay (JSON API 1.55, wydana 2026-11-10; czytane 2026-12-08)

Źródło: `https://saferpay.github.io/jsonapi/` (sekcje *Authentication*, *Integration*,
*Error Handling*, *PaymentPage/Initialize*) i przewodnik Payment Page
`https://saferpay.github.io/sndbx/Integration_PP.html` (oznaczony jako przestarzały; nowa
dokumentacja: `https://docs.saferpay.com/home`).

- Adres bazowy: test `https://test.saferpay.com/api`, produkcja `https://www.saferpay.com/api`.
- Uwierzytelnienie: HTTP Basic (użytkownik techniczny z Backoffice: *Settings > JSON API basic
  authentication*). Nagłówki `Content-Type: application/json; charset=utf-8`, `Accept: application/json`.
  Tylko TLS 1.2+. Zalecany timeout zapytania: 100 s. **Nigdy z JavaScriptu przeglądarki.**
- `RequestHeader`: `SpecVersion` (`"1.55"`), `CustomerId` (pierwsza część AccountID `123123-12345678`),
  `RequestId` (unikalny; przy ponowieniu ten sam), `RetryIndicator` (0, przy ponowieniu ≥ 1).
- `POST /Payment/v1/PaymentPage/Initialize`: `TerminalId` (8 cyfr), `Payment.Amount.Value`
  (string w groszach, np. 90,00 zł → `"9000"`), `Payment.Amount.CurrencyCode` (`"PLN"`),
  `Payment.OrderId` (≤ 80), `Payment.Description`, `ReturnUrl.Url` (jeden adres dla sukcesu,
  błędu i anulowania), `Notification.SuccessNotifyUrl`, opcjonalnie `PaymentMethods`
  (m.in. `BLIK`, `VISA`, `MASTERCARD`, `MAESTRO`, `PAYPAL`, `KLARNA`, `ACCOUNTTOACCOUNT`),
  `Wallets` (`APPLEPAY`, `GOOGLEPAY`), `Payer.LanguageCode` (`"pl"`). Odpowiedź: `Token`,
  `Expiration`, `RedirectUrl` (przekierowanie GET; jednorazowy).
- `POST /Payment/v1/PaymentPage/Assert` z `Token` — wolno wołać do 24 h po Initialize.
  `Transaction.Status`: `AUTHORIZED` (trzeba Capture), `CAPTURED` (gotowe), `PENDING`,
  `CANCELED`; zapisujemy `Transaction.Id`.
- Powiadomienie: Saferpay woła `SuccessNotifyUrl` **GET-em, bez treści i bez podpisu**, tylko
  przy sukcesie; oczekuje 200 w 10 s, inaczej ponawia (łącznie 3 razy). Identyfikację zapewniają
  **nasze własne parametry w URL** — stąd `nr` + `k`. Powiadomienie i powrót mogą przyjść
  oba i w dowolnej kolejności — muszą dać jedną płatność.
- `POST /Payment/v1/Transaction/Capture`; po Capture nie da się anulować, tylko zwrot
  (`/Transaction/Refund`). `/Transaction/Cancel` dla nierozliczonych.
- Błędy: HTTP ≥ 400, JSON z `ErrorName` (stabilne, po nim rozgałęziamy), `Behavior`
  (`DO_NOT_RETRY`, `RETRY`, `RETRY_LATER`, `OTHER_MEANS`), `ErrorMessage` (nie parsować).
- Brak oficjalnej wtyczki dla Pythona/Flaska (strona *web-shop-plug-ins*) — integracja własna,
  JSON API jest przewidziane dla dowolnego języka.

### 3.2 Pliki i zmiany

| Plik | Zmiana |
|---|---|
| `saferpay.py` (nowy) | klient JSON API na **`urllib.request`** (bez nowej zależności, BLOCK #6): `inicjuj`, `potwierdz_wynik` (Assert), `rozlicz` (Capture), `kwota_w_groszach`, `konfiguracja()`/`wlaczony()`, wyjątki `BladSaferpay(status, nazwa, zachowanie)` z `tymczasowy`, `BrakKonfiguracji`; `_http` podmieniane w testach. Ponowienie tylko przy `Behavior == RETRY` / błędzie sieci, z tym samym `RequestId` i `RetryIndicator+1`, maks. 2 |
| `zamowienia_zapis.py` (nowy) | plik na zamówienie w `ZAMOWIENIA_SCIEZKA`: `utworz` (`O_EXCL` → unikalny numer, ponowne losowanie przy kolizji), `wczytaj(nr, k)`, `zmien(nr, funkcja)` pod `flock`, zapis atomowy `mkstemp` + `os.replace`, prawa 600 (wzór `cennik.py`) |
| `platnosci.py` (nowy) | `potwierdz(nr, k, timeout)` — maszyna stanów (sekcja 4), idempotentna; błąd dysku → `PlatnoscNiepotwierdzona` (503) |
| `zamowienia.py` | `PLATNOSCI["online"]`; `opcje()` += `"online"` (`online_dostepne()`); `adres_publiczny()`, `adresy_platnosci(nr, k)` — tu, nie w `platnosci.py`, bo `platnosci` importuje `zamowienia` (bez cyklu importów); `rozliczenie_do_zapisu` / `rozliczenie_z_zapisu`; w `zloz()` gałąź `online`: zapis + `saferpay.inicjuj`, maile przeniesione do `wyslij_maile(zam, z, nr, platnosc_info)` wołanej też z `platnosci.potwierdz`; dopisek „OPŁACONE ONLINE” w obu treściach |
| `wsgi.py` | cienkie trasy: `POST /api/platnosc/potwierdz`, `GET /api/platnosc/powiadomienie`; `platnosc.html` w `PLIKI_PUBLICZNE` i `PLIKI_NIEINDEKSOWANE`. **Bez logiki** (granica #3 — w nowej wersji) |
| `platnosc.html` (nowy) | strona wyniku: menu, stopka, bramka wieku i ikony jak inne strony (`content/menu-i-stopka`), kontener `#platnosc-wynik`, `noindex` |
| `assets/js/main.js` | `htmlPaneluKoszyka()`: radio `online`; `initZamowienie()`: ukrywanie wg `opcje.online`, etykieta przycisku, obsługa `przekierowanie`; nowe `initPlatnosc()` w `DOMContentLoaded` (tylko gdy `#platnosc-wynik`), czyszczenie koszyka po `oplacone` |
| `assets/css/custom.css` | ewentualnie `.platnosc-*` — kolory wyłącznie `hsl(var(--…))` (BLOCK #2) |
| `regulamin.html`, `polityka-prywatnosci.html` | treść od prawnika (D9) |
| `.ai/GUARDRAILS.md` | granica #3, wyjątek „zapis zamówień”, ADR „Płatności online przez Saferpay” zastępujący „Koszyk: zamówienie e-mailem, bez płatności online” |
| `AGENTS.md`, `WDROZENIE.md`, `TODO-sklep.md` | Project Layout, Where to Look, zmienne środowiskowe, procedura startu |
| `tools/test-platnosci.py` (nowy), `tools/test-zamowienie.py`, `tools/test-routing.py` | sekcja 9 |

### 3.3 Decyzje techniczne

- **Payment Page, nie formularz kart na stronie** (Transaction Interface / Saferpay Fields):
  dane kart nigdy nie dotykają naszej strony (najniższy zakres PCI DSS), jedna integracja
  obsługuje BLIK, karty i portfele.
- **Kwota zawsze z serwera**: grosze liczone `Decimal` → `int`, zapisane w pliku zamówienia
  przed Initialize; Assert porównuje `Transaction.Amount` z zapisem.
- **Powiadomienie bez podpisu** → nie ufamy samemu wywołaniu: zawsze Assert po stronie serwera
  z tokenem z naszego pliku. Parametr `k` tylko odsiewa śmieci i chroni dane w `platnosc.html`.
- **Brak pętli odpytywania Saferpay** (dokumentacja tego zabrania) — tylko Assert przy powrocie,
  powiadomieniu i maks. 3 odświeżeniach `platnosc.html` w stanie `w_toku`.
- **Wiele procesów gunicorna**: spójność przez `flock` na pliku zamówienia, nie przez pamięć procesu.
- **Timeout**: `urllib` 30 s dla Initialize/Capture, 8 s dla Assert w powiadomieniu (Saferpay
  czeka 10 s; ponowi). Unit gunicorna ma `--timeout 300`, więc worker nie zostanie zabity.

## 4. Data Models

### Plik zamówienia `ZAMOWIENIA_SCIEZKA/WKG-RRMMDD-XXXX.json` (prawa 600, poza repo — STOP #2)

```json
{
  "numer": "WKG-261208-7F3A",
  "klucz": "…32 znaki…",
  "utworzone": "2026-12-08T14:03:11+01:00",
  "zamowienie": { "pozycje": […], "klient": {…}, "termin": "…", "faktura": null, "uwagi": "" },
  "rozliczenie": { "linie": […], "suma": "90.00", "vat": "4.29", "kwota_gr": 9000, "waluta": "PLN" },
  "platnosc": {
    "status": "oczekuje",
    "token": "234uhfh78234hlasdfh8234e1234",
    "wygasa": "2026-12-09T14:03:11+01:00",
    "transakcja": null, "capture": null, "metoda": null, "liability_shift": null,
    "historia": [ { "czas": "…", "zdarzenie": "inicjacja" } ]
  },
  "maile_wyslane": false
}
```

### Stany `platnosc.status`

```
oczekuje ──Assert AUTHORIZED──► (Capture) ──► oplacone ──► maile (raz; maile_wyslane=true)
    │         Assert CAPTURED ─────────────► oplacone
    ├──Assert PENDING──► w_toku ──► (powiadomienie / kolejny Assert) ──► oplacone | nieoplacone
    ├──Assert błąd / anulowanie / TOKEN_EXPIRED──► nieoplacone
    ├──Initialize nieudane──► nieoplacone (blad_inicjacji)
    └──kwota ≠ zapis──► do_sprawdzenia (mail do winnicy, bez maila do klienta)
```

`oplacone`, `nieoplacone`, `do_sprawdzenia` są końcowe — kolejne `potwierdz` tylko je odczytuje.
Capture nieudane po `AUTHORIZED` → zostaje `oczekuje` z wpisem w historii; następne wywołanie
ponawia Capture (Assert już nie jest potrzebny, bo mamy `transakcja`).

## 5. API Contracts

### 5.1 `GET /api/zamowienie/opcje` (rozszerzenie)

`200 {"przelew": true|false, "online": true|false}` — `online` gdy `saferpay.wlaczony()`
(wszystkie zmienne z sekcji 7 ustawione) **i** `ZAMOWIENIA_SCIEZKA` zapisywalna.

### 5.2 `POST /api/zamowienie` (rozszerzenie)

`platnosc` może być `"online"`. Walidacja i kody bez zmian (SPEC-011 §5.2), plus:

| Kod | Ciało |
|---|---|
| 200 | `{"ok":true,"numer":"WKG-…","suma":90.0,"vat":4.29,"platnosc":"online","przekierowanie":"https://test.saferpay.com/…"}` |
| 503 | `{"ok":false,"komunikat":"Płatności online chwilowo nie działają. Wybierz płatność przy odbiorze albo spróbuj za chwilę."}` — brak konfiguracji, błąd Initialize, brak zapisu pliku |

### 5.3 `POST /api/platnosc/potwierdz`

Żądanie `{"nr":"WKG-…","k":"…"}` (≤ 1 KiB). Odpowiedź `Cache-Control: no-store`:

| Kod | Ciało |
|---|---|
| 200 | `{"status":"oplacone","numer":"WKG-…","suma":90.0}` |
| 200 | `{"status":"w_toku"}` · `{"status":"nieoplacone"}` · `{"status":"do_sprawdzenia"}` |
| 404 | `{"ok":false}` — nieznany `nr` lub zły `k` (ten sam kod, by nie zdradzać istnienia numeru) |
| 503 | `{"status":"blad"}` — Saferpay niedostępny; front: „Nie udało się sprawdzić płatności. Odśwież stronę za chwilę.” |

### 5.4 `GET /api/platnosc/powiadomienie?nr=…&k=…`

Wołane przez Saferpay. Zawsze `200` z pustym ciałem, gdy zamówienie istnieje i `k` się zgadza
(także gdy Assert dał błąd — inaczej Saferpay ponawiałby bez sensu); `404` przy złym `nr`/`k`;
`503` tylko przy niedostępności Saferpay lub dysku (Saferpay ponowi).

### 5.5 Wywołania wychodzące (`saferpay.py`)

Initialize — przykładowe ciało:

```json
{
  "RequestHeader": { "SpecVersion": "1.55", "CustomerId": "<SAFERPAY_CUSTOMER_ID>",
                     "RequestId": "<uuid4>", "RetryIndicator": 0,
                     "ClientInfo": { "ShopInfo": "winnicakielnagora.pl" } },
  "TerminalId": "<SAFERPAY_TERMINAL_ID>",
  "Payment": { "Amount": { "Value": "9000", "CurrencyCode": "PLN" },
               "OrderId": "WKG-261208-7F3A",
               "Description": "Winnica Kielna Góra — zamówienie WKG-261208-7F3A" },
  "PaymentMethods": ["BLIK", "VISA", "MASTERCARD"],
  "Wallets": ["APPLEPAY", "GOOGLEPAY"],
  "Payer": { "LanguageCode": "pl" },
  "ReturnUrl": { "Url": "https://winnicakielnagora.pl/platnosc.html?nr=…&k=…" },
  "Notification": { "SuccessNotifyUrl": "https://winnicakielnagora.pl/api/platnosc/powiadomienie?nr=…&k=…" }
}
```

Adresy budowane z `PLATNOSCI_ADRES_PUBLICZNY` (D5). Listy metod domyślnie wg D3;
`SAFERPAY_METODY` / `SAFERPAY_PORTFELE` pozwalają je zawęzić bez zmiany kodu (np. gdy
terminal testowy nie ma Apple Pay). E-maile od Saferpay
(`Notification.PayerEmail`, `MerchantEmails`) **nie** są używane — maile wysyłamy sami.

## 6. UI/UX

- Panel koszyka (szablon `htmlPaneluKoszyka()`): radio `online` z opisem metod; przy
  zaznaczeniu przycisk „Przejdź do płatności”; po `200` z `przekierowanie` — komunikat
  „Przekierowujemy do płatności…” i `location.assign`. Wszystkie stany inline, bez `alert()`.
- `platnosc.html`: nagłówek i stopka jak `sklep.html`; w treści jeden kontener
  `#platnosc-wynik` z czterema wariantami tekstu (sekcja 2, US1/US3) i przyciskami
  „Wróć do sklepu” / „Wróć do koszyka” (otwiera panel koszyka — `initKoszyk` jest na każdej stronie).
- Motywy: obie pozycje `themeStyles` (`classic`, `dark`); nowa zmienna CSS tylko w obu (BLOCK #1).
- Dostępność: fokus na nagłówku wyniku (`tabindex="-1"`), `aria-live="polite"` dla „Sprawdzamy płatność…”.

## 7. Configuration

| Nazwa | Gdzie | Znaczenie |
|---|---|---|
| `SAFERPAY_SRODOWISKO` | env | `test` (domyślnie) albo `produkcja` → adres bazowy z sekcji 3.1 |
| `SAFERPAY_CUSTOMER_ID` | env | CustomerId z Backoffice |
| `SAFERPAY_TERMINAL_ID` | env | TerminalId terminala wirtualnego (8 cyfr) |
| `SAFERPAY_API_UZYTKOWNIK`, `SAFERPAY_API_HASLO` | env, **sekret** | użytkownik techniczny JSON API (STOP #1 — nigdy w repo, nie w logach) |
| `SAFERPAY_METODY`, `SAFERPAY_PORTFELE` | env, opcjonalnie | listy po przecinku; domyślnie `BLIK,VISA,MASTERCARD` i `APPLEPAY,GOOGLEPAY` (D3); wolno tylko zawęzić — wartość spoza D3 jest ignorowana |
| `PLATNOSCI_ADRES_PUBLICZNY` | env | bezwzględny adres HTTPS witryny, bez `/` na końcu; produkcja: `https://winnicakielnagora.pl` (D5) → `ReturnUrl` = `https://winnicakielnagora.pl/platnosc.html?nr=…&k=…` |
| `KOSZYK_TYLKO_TEST` / `ZAMOWIENIA_TYLKO_TEST` | `main.js` / `zamowienia.py` | dostęp testowy: koszyk i zamówienia tylko z ciasteczkiem `winnica-koszyk-test=test` (`?koszyk=test`); bez niego 403. Do startu `true`, zmieniane razem |
| `ZAMOWIENIA_SCIEZKA` | env | katalog plików zamówień poza katalogiem wdrożenia (wzór `CENNIK_SCIEZKA`); lokalnie domyślnie `data/zamowienia/` w `.gitignore` |

Brak którejkolwiek z wymaganych → `online: false`, reszta sklepu działa jak dziś.
Na produkcji wszystkie przez `EXTRA_SYSTEMD_ENV` (`WDROZENIE.md`).

## 8. Bezpieczeństwo i dane osobowe

- Sekrety tylko w env; `saferpay.py` nie loguje ciał zapytań ani nagłówka `Authorization`.
- Logi: tylko numer zamówienia, `ErrorName`, `Behavior` — bez danych klienta (GUARDRAILS).
- Pliki zamówień: prawa 600, katalog 700, poza katalogiem serwowanym; **nie** w `KATALOGI_PUBLICZNE`
  (pilnuje `tools/test-routing.py`).
- Opcjonalnie: w Backoffice *Settings > IP permissions* ograniczyć API do IPv4 serwera ops02.
- Retencja (D7): pliki zamówień trzymamy **5 lat od końca roku** złożenia zamówienia
  (zamówienie z 2026 → do 31.12.2031), potem usuwa je ręcznie Właściciel / administrator.
  Nazwa pliku zaczyna się od daty (`WKG-RRMMDD-…`), więc wybór plików do usunięcia to jeden
  `ls`. Polityka prywatności (D9) musi podać ten okres. Skrypt usuwający w `tools/` — później, poza zakresem.

## 9. Testy

- `tools/test-platnosci.py` (nowy) — Saferpay podstawiony atrapą (`saferpay._wyslij` zastąpione
  funkcją testową, bez sieci): kwota w groszach; Initialize → plik + `przekierowanie`;
  Assert `AUTHORIZED` → Capture → `oplacone` + dokładnie jeden komplet maili przy
  powrocie **i** powiadomieniu (oraz przy dwóch równoległych wywołaniach — dwa wątki);
  `CAPTURED` bez Capture; `PENDING` → `w_toku`; `TRANSACTION_ABORTED` → `nieoplacone` bez maili;
  zła kwota → `do_sprawdzenia`; zły `k` → 404; `RETRY` → ponowienie z tym samym `RequestId`;
  brak env → `online: false`.
- `tools/test-zamowienie.py` — `platnosc: "online"`; ścieżki bez online bez zmian.
- `tools/test-routing.py` — `platnosc.html` publiczna i `noindex`; `ZAMOWIENIA_SCIEZKA` niedostępna przez HTTP.
- Sandbox Saferpay (ręcznie, po D8): BLIK, Visa 3DS (karty testowe:
  `https://saferpay.github.io/sndbx/paymentmeans.html`), anulowanie, zamknięcie karty przed
  powrotem (powiadomienie), Apple/Google Pay jeśli dostępne na terminalu testowym.
- Przegląd w przeglądarce: formularz i `platnosc.html` w `classic` i `dark`, 390 px, konsola —
  **po zgodzie użytkownika** na automatyzację albo ręcznie.

## 10. Do sprawdzenia w sandboksie / u Saferpay (nie potwierdzone w dokumentacji)

1. Płatność jest w PLN (decyzja) — w sandboksie potwierdzić, że terminal przyjmuje **PLN dla
   każdej z pięciu metod z D3** (przy braku umowy API zwraca `NO_CONTRACT`).
2. Które metody wracają od razu jako `CAPTURED` (prawdopodobnie BLIK), a które jako `AUTHORIZED`
   — kod obsługuje oba przypadki (D2: Capture od razu), sandbox ma potwierdzić obie ścieżki.
3. Dokładna ścieżka pola przesunięcia odpowiedzialności w odpowiedzi Assert (`Liability…`) —
   potrzebna tylko do dopisku w mailu do winnicy (D6: takie płatności przyjmujemy).
4. Apple Pay: czy przez Payment Page wymaga weryfikacji domeny po naszej stronie.
5. Dokładny czas ważności tokenu (`Expiration` z odpowiedzi) i sesji płatności.
6. Adresy IP, z których Saferpay woła powiadomienia (dokumentacja ich nie podaje).
7. Zgodność z aktualną dokumentacją `https://docs.saferpay.com/home` — przewodnik Payment Page
   na `saferpay.github.io/sndbx` jest oznaczony jako przestarzały (lipiec 2021); specyfikacja
   JSON API 1.55 (2026-11-10) jest aktualna.
8. **Domena (D5)**: dziś witryna działa pod `https://ops02.jdblayer.com/winnicakielnagora.pl/`
   (`WDROZENIE.md`, przedrostek `SCRIPT_NAME`). Przed startem płatności
   `https://winnicakielnagora.pl/` musi kierować do tej samej aplikacji **w korzeniu** (bez
   przedrostka), z ważnym certyfikatem TLS 1.2+, a `/api/platnosc/powiadomienie` musi być
   osiągalne z internetu bez logowania. Do sprawdzenia z administratorem ops02.

## 11. Etapy wdrożenia

1. **Decyzje**: ~~D1–D8~~ (2026-12-08); D9 (regulamin) w realizacji — warunek etapu 7.
2. **GUARDRAILS + ADR** (D1) — przed kodem.
3. **Backend**: `saferpay.py` → `zamowienia_zapis.py` → `platnosci.py` → `zamowienia.py` → trasy w `wsgi.py` → testy atrapowe.
4. **Front**: radio `online` w `htmlPaneluKoszyka()` + `initZamowienie()` → `platnosc.html` + `initPlatnosc()` → style.
5. **Sandbox**: pełne ścieżki z sekcji 9 na `SAFERPAY_SRODOWISKO=test` (lokalnie powiadomienie
   wymaga publicznego adresu — testować na produkcji ze środowiskiem `test`, opcja online
   widoczna tylko gdy env ustawione).
6. **Dokumentacja**: `AGENTS.md`, `WDROZENIE.md`, `TODO-sklep.md`; regulamin od prawnika (D9).
7. **Start**: dane produkcyjne w env, `SAFERPAY_SRODOWISKO=produkcja`, płatność na małą kwotę
   i zwrot w Backoffice, potem otwarcie dla klientów.

Później (osobne specy): lista zamówień i zwroty z panelu (`Transaction/Refund`), kurier.

## Implementation Checklist

Zadania atomowe (jeden plik albo jedna zmiana logiczna). „← #N” = zależy od zadania N.

**Przygotowanie**
- [x] T1 Inject standards — wczytane ręcznie (brak skilla w klonie): `backend/edycja-wspolbiezna`, `content/menu-i-stopka`, `content/html-editing`, `frontend/js-conventions`, `frontend/styling`, `frontend/theming`
- [x] T2 `.ai/GUARDRAILS.md`: granica #3 (zapis zamówień w `zamowienia_zapis.py`), nowy wyjątek
      „zapis zamówień poza repo”, ADR „Płatności online przez Saferpay” zastępujący „Koszyk:
      zamówienie e-mailem, bez płatności online”, Definition of done += `tools/test-platnosci.py` ← T1

**Backend**
- [x] T3 `saferpay.py`: konfiguracja z env, `wlaczony()`, `_wyslij` (urllib, Basic Auth, TLS,
      `RequestHeader`, ponowienie wg `Behavior`), `inicjuj`, `assert_`, `capture`, `BladSaferpay` ← T2
- [x] T4 `zamowienia_zapis.py`: `utworz` (`O_EXCL`, unikalny numer), `wczytaj(nr, k)`,
      `zmien(nr, funkcja)` pod `flock`, zapis atomowy, prawa 600/700; `data/zamowienia/` w `.gitignore` ← T2
- [x] T5 `zamowienia.py`: `PLATNOSCI["online"]`, `opcje()["online"]`, wydzielenie
      `wyslij_maile()`, gałąź `online` w `zloz()` (zapis → `inicjuj` → `przekierowanie`),
      dopisek „OPŁACONE ONLINE” (+ metoda, transakcja, brak liability shift) ← T3, T4
- [x] T6 `platnosci.py`: `potwierdz(nr, k)` — maszyna stanów z sekcji 4, Capture od razu (D2),
      porównanie kwoty, maile raz (`maile_wyslane`), adresy z `PLATNOSCI_ADRES_PUBLICZNY` ← T3, T4, T5
- [x] T7 `wsgi.py`: `POST /api/platnosc/potwierdz`, `GET /api/platnosc/powiadomienie` (cienkie,
      kody z 5.3–5.4); `platnosc.html` w `PLIKI_PUBLICZNE` i `PLIKI_NIEINDEKSOWANE` ← T6

**Testy backendu**
- [x] T8 `tools/test-platnosci.py` (nowy) — przypadki z sekcji 9, Saferpay jako atrapa, dwa
      równoległe `potwierdz` → jeden komplet maili ← T6, T7
- [x] T9 `tools/test-zamowienie.py` (`platnosc: "online"`, `opcje.online`) i
      `tools/test-routing.py` (`platnosc.html` noindex, katalog zamówień niedostępny przez HTTP) ← T7

**Front-end**
- [x] T10 `platnosc.html`: kopia nagłówka, stopki, bramki wieku i ikon (`content/menu-i-stopka`),
      `#platnosc-wynik`, `noindex`, `aria-live` ← T1
- [x] T11 `main.js`: radio `online` w `htmlPaneluKoszyka()`; `initZamowienie()` — ukrywanie wg
      `opcje.online`, etykieta „Przejdź do płatności”, obsługa `przekierowanie` ← T7
- [x] T12 `main.js`: `initPlatnosc()` w `DOMContentLoaded` (tylko przy `#platnosc-wynik`) —
      `POST api/platnosc/potwierdz`, cztery stany, maks. 3 odświeżenia przy `w_toku`,
      czyszczenie koszyka po `oplacone` ← T10, T11
- [x] T13 `custom.css`: style `.platnosc-*` wyłącznie `hsl(var(--…))`; nowa zmienna tylko w obu
      motywach `themeStyles` ← T10

**Dokumentacja**
- [x] T14 `AGENTS.md` (Project Layout, Where to Look, Gotchas), `WDROZENIE.md` (zmienne
      `SAFERPAY_*`, `PLATNOSCI_ADRES_PUBLICZNY`, `ZAMOWIENIA_SCIEZKA`, katalog `dane/zamowienia`),
      `TODO-sklep.md` §4a ← T7, T12

**Weryfikacja**
- [x] T15 `/verify-standards` + wszystkie `tools/test-*.py` i `node tools/test-produkty.js` ← T8, T9, T12, T13, T14
- [ ] T16 Sandbox Saferpay (ręcznie, `SAFERPAY_SRODOWISKO=test`; konfiguracja na produkcji
      działa od 2026-12-08 — przyczyną ukrytej opcji były zmienne poza `EXTRA_SYSTEMD_ENV`) ← T15
  - [x] BLIK — opłacone (potwierdził Właściciel/tester, 2026-12-08)
  - [x] Karta z 3-D Secure — opłacona (jw.)
  - [x] Anulowanie na stronie Saferpay → „Płatność nie doszła do skutku” (jw.)
  - [x] Plik zamówienia w `dane/zamowienia/` ze statusem `oplacone` (jw.)
  - [ ] Maile „OPŁACONE ONLINE” (winnica + klient), po jednym komplecie na płatność — **blokuje
        brak SMTP na produkcji** (`TODO.md` #41): w pliku zamówienia `blad_maila: BrakKonfiguracji`
        przy powrocie i przy powiadomieniu, `maile_wyslane: false`. Po naprawie dosłać przez
        ponowne otwarcie `platnosc.html?nr=…&k=…`
  - [ ] Zamknięcie karty przed powrotem → potwierdzenie samym powiadomieniem Saferpay
  - [ ] Apple Pay / Google Pay na terminalu testowym
  - [ ] Punkty z sekcji 10: PLN dla każdej z 5 metod, które metody wracają `CAPTURED` a które
        `AUTHORIZED`, ścieżka pola liability shift w Assert, czas ważności tokenu
- [ ] T17 Przegląd w przeglądarce: formularz i `platnosc.html` w `classic` i `dark`, 390 px,
      konsola — **po zgodzie użytkownika** na automatyzację albo ręcznie ← T15

**Start** (poza kodem)
- [ ] T18 D9 (regulamin, polityka od prawnika), domena w korzeniu (sekcja 10 pkt 8), env
      produkcyjne, płatność na małą kwotę + zwrot, otwarcie dla klientów: zdjęcie dostępu
      testowego — `KOSZYK_TYLKO_TEST = false` (`main.js`) i `ZAMOWIENIA_TYLKO_TEST = False`
      (`zamowienia.py`) razem ← T16, T17

## Changelog

### 2026-12-21
- Sposoby płatności zawężone do dwóch: `odbior` (przy odbiorze — gotówka, BLIK lub karta) i `online` (Saferpay). Usunięte `przelew`, `gotowka`, `blik`, `karta`, wyjątek `PrzelewNiedostepny` i `zamowienia.numer_konta()`; `/api/zamowienie/opcje` zwraca tylko `{"online": …}`. Numer konta w panelu (SPEC-012) nie jest już używany w zamówieniach. Regulamin i polityka prywatności poprawione.

### 2026-12-08 (9) — handoff: stan i wnioski na następną sesję
- Stan w repo: `master` = `origin/master` = `6267ce7`. Kod płatności, testy, dokumentacja i szkic D9 są zacommitowane.
- Zweryfikowane na koncie testowym: BLIK, karta z 3-D Secure, anulowanie, plik zamówienia `oplacone`.
- Blokada: brak SMTP na produkcji (`TODO.md` #41). Płatność przechodzi, maile nie wychodzą.
- Wniosek: opcja online znika, gdy zmienna nie trafi do `EXTRA_SYSTEMD_ENV='…'`. `/zdrowie`
  pokazuje to w `platnosci_powod`. Nowe zmienne dopisuj tylko do środka tej linii i rób `update`.
- Wniosek: powiadomienie Saferpay nie ma podpisu. Wynik zawsze z `Assert`, nigdy z samego wywołania.

### 2026-12-08 (8) — T16 częściowo
- Sandbox: BLIK, karta z 3-D Secure i anulowanie przeszły; plik zamówienia ze statusem
  `oplacone` potwierdzony. Otwarte: maile, zamknięcie karty przed powrotem (powiadomienie),
  portfele, punkty z sekcji 10.
- `/zdrowie` zwraca `platnosci_online` i `platnosci_powod` (commit `9af1af9`).
- Maile nie wyszły: na produkcji brak `CONTACT_SMTP_HOST`, `CONTACT_TO`, `CONTACT_FROM`
  (jest tylko `CONTACT_CAPTCHA_SECRET`) — `TODO.md` #41. Płatność i deduplikacja zadziałały
  poprawnie (drugie wywołanie bez ponownego Assert/Capture). Wracamy po spotkaniu z klientem.

### 2026-12-08 (7) — handoff: stan na koniec sesji
- Zrobione i na `master` (origin): `46b23fc` (płatności online, szkic D9), `c70a0b4` (dostęp testowy).
- Zweryfikowane testami: `tools/test-platnosci.py`, `tools/test-zamowienie.py`, `tools/test-routing.py`
  (po ostatniej zmianie bramki). Pozostałe zestawy zielone przed tą zmianą, nie uruchamiane po niej.
- NIE zweryfikowane: sandbox Saferpay (T16), przegląd w przeglądarce (T17), ukrywanie koszyka
  w prawdziwej przeglądarce, wdrożenie na serwer (brak zmiennych `SAFERPAY_*` na produkcji).
- Otwarte: przegląd prawnika (D9, miejsca `[DO UZUPELNIENIA]`), domena w korzeniu aplikacji, T18.

### 2026-12-08 (6) — dostęp testowy `?koszyk=test`
- Koszyk (ikona, panel, „Dodaj”) i `POST /api/zamowienie` tylko w przeglądarce z ciasteczkiem
  sesyjnym `winnica-koszyk-test=test` ustawianym przez `?koszyk=test` (`?koszyk=koniec` usuwa).
  Bez ciasteczka: koszyka nie widać, serwer 403. Potwierdzanie płatności (`/api/platnosc/*`)
  bez zmian — powiadomienie Saferpay nie ma ciasteczek, a powrót klienta i tak niesie `k`.
- Przełączniki `KOSZYK_TYLKO_TEST` (`main.js`) i `ZAMOWIENIA_TYLKO_TEST` (`zamowienia.py`);
  zgodność pilnowana w `tools/test-routing.py`; testy HTTP w `tools/test-platnosci.py`.

### 2026-12-08 (5) — D9: szkic zapisów prawnych
- `regulamin.html`: płatność online (operator, metody, PLN, pobranie przy zatwierdzeniu),
  nieudana płatność, zwrot przy niezrealizowaniu i przy niepotwierdzonej pełnoletności, e-mail po
  płatności; pytania do prawnika o moment zawarcia umowy i termin zwrotu.
- `polityka-prywatnosci.html`: dane płatności online, cel, odbiorca (operator Saferpay), zapis
  zamówień online na serwerze, retencja 5 lat od końca roku (D7). Oba dokumenty nadal SZKIC + noindex.

### 2026-12-08 (4) — implementacja T2–T15
- Kod: `saferpay.py`, `zamowienia_zapis.py`, `platnosci.py`, gałąź `online` w `zamowienia.py`,
  trasy w `wsgi.py`, `platnosc.html`, `initPlatnosc()` i radio `online` w `main.js`, style
  `.platnosc-*`. GUARDRAILS: granica #3, wyjątek #4, ADR. Dokumentacja: AGENTS.md, WDROZENIE.md, TODO-sklep.md.
- Odstępstwa od planu: nazwy `potwierdz_wynik`/`rozlicz` zamiast `assert_`/`capture`; adresy
  powrotu w `zamowienia.py`; `blokada()` nie tworzy pliku blokady dla nieistniejącego numeru;
  błąd dysku → 503 (zamówienie i potwierdzenie); przycisk zostaje zablokowany po starcie
  przekierowania; `Referrer-Policy: no-referrer` (meta) na `platnosc.html`, bo URL niesie `k`.
- Testy: `tools/test-platnosci.py` (nowy, Saferpay jako atrapa, test równoległy sprawdzony
  mutacją — bez `flock` pada), `test-zamowienie.py`, `test-routing.py` (15 stron z koszykiem).
  Wszystkie 12 zestawów zielone. Zostały T16 (sandbox), T17 (przegląd w przeglądarce), T18 (start).

### 2026-12-08 (3)
- D2: pobieramy pieniądze od razu (Capture po `AUTHORIZED`); D8: konto testowe Saferpay założone;
  D9: regulamin u prawnika (w realizacji). Status: gotowy do rozpisania zadań.

### 2026-12-08 (2)
- Decyzje Właściciela: D1 zgoda na zapis zamówień poza repo; D3 metody BLIK, Visa, Mastercard,
  Apple Pay, Google Pay; D4 dotychczasowe płatności zostają; D5 adres `https://winnicakielnagora.pl/`;
  D6 przyjmujemy płatności bez liability shift; D7 retencja 5 lat od końca roku, usuwanie ręczne;
  waluta PLN; JSON API Spec-Version 1.55 (wydana 2026-11-10).
- Dodany warunek startu: domena `winnicakielnagora.pl` w korzeniu aplikacji (sekcja 10, pkt 8).

### 2026-12-08
- Pierwsza wersja (szkic): Saferpay Payment Page, zapis zamówień, maszyna stanów płatności,
  decyzje D1–D9 do Właściciela.
