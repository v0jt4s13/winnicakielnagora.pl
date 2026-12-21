# TODO — uruchomienie sklepu

Plan uruchomienia sprzedaży online. Przygotowany 2026-12-02 na podstawie stanu `master`
(17901bd). Pytania etapu 0: `PYTANIA-sklep-etap0.md` (wersja interaktywna: `pytania-sklep.html`,
w panelu za hasłem). **Odpowiedzi Właściciela: `odpowiedzi-sklep-etap0.md` (runda 1, 2026-12-02) i
`odpowiedzi-sklep-runda2.md` (runda 2, 2026-12-03)** — podsumowane w sekcji 0 niżej.

Kolejność po rundzie 2 (2026-12-03): **kurier i operator płatności to ostatnia faza.** Start to
zamówienia z odbiorem osobistym po uzgodnieniu terminu — bez płatności online i bez nowych
zależności (etap 1, rozmiar **M**). Integracja płatności i wysyłki to etap 3 (rozmiar **L**,
spec + ADR przed kodem).

Powiązane: `TODO.maybefuture.md` #7, #9, #38; `.ai/GUARDRAILS.md` → granica #6, wyjątki #1–#2.

## Stan na 2026-12-03 (handoff)

Zrobione i wdrożone na `master` (ostatni commit `cbf848f`), zweryfikowane testami `tools/test-*.py`
i `node tools/test-produkty.js`:
- Etap 1 (SPEC-011): zamówienia z odbiorem osobistym, płatność gotówką lub przelewem, koszyk
  w localStorage, formularz z fakturą. Kod gotowy, `KOSZYK_WLACZONY = true`.
- SPEC-012: dane sprzedawcy w panelu (`sprzedawca.py`, `SPRZEDAWCA_SCIEZKA`), używane w mailach
  zamówień i w regulaminie/polityce. Wdrożone; plik poza repo wymaga wpisu w EXTRA_SYSTEMD_ENV.
- SPEC-013: koszyk na 14 stronach (szablon panelu w main.js, „Dodaj” na stronach odmian).
- Regulamin i polityka prywatności opublikowane jako SZKIC (noindex, ramka), linki w stopkach.

Otwarte przed startem sprzedaży (zob. plan-startu.html):
- przegląd prawnika regulaminu i polityki: szkice są u prawnika, termin **5.12.2026** minął,
  eksport z 21.12 bez odpowiedzi — stan nieznany (pola „[DO UZUPELNIENIA]”, potem usunąć SZKIC
  i noindex); forma prawna nadal nieznana;
- Właściciel ustawia w panelu stawkę VAT i dane soku (runda 3, pkt 3 z formularza);
- ~~numer konta w panelu~~ — eksport 21.12: na start wystarczy płatność przy odbiorze,
  przelewu nie będzie;
- zamówienie testowe robi Właściciel sam (czy oba maile dochodzą);
- termin startu nieustalony; start = zaznaczenie „Sprzedaż online” przy soku w panelu.

Punkty poniżej z list startowych są zachowane historycznie; stan bieżący jest w tym bloku
i w plan-startu.html.

## 0. Decyzje Właściciela — runda 1 (2026-12-02)

| # | Pytanie | Decyzja | Skutek dla planu |
|---|---|---|---|
| 1 | Legalność | Potwierdzona sprzedaż **z wysyłką** | Wysyłka wchodzi w zakres; podstawa prawna do wpisania w regulamin — patrz 0.1 |
| 2 | Odbiór | **Odbiór osobisty + kurier** | Runda 2: kurier to ostatnia faza (etap 3); na start tylko odbiór |
| 3 | Płatność | **Tylko płatności online**, operator nie wybrany | Runda 2: operator to ostatnia faza (etap 3) |
| 4 | VAT / faktura | Czynny podatnik VAT, wino 23%; „Winnica Kielna Gora”, NIP 6790174587 (suma kontrolna poprawna); faktura: **tak** | Pole „chcę fakturę” + NIP nabywcy w zamówieniu; NIP sprzedawcy w regulaminie |
| 5 | Regulamin / polityka | **Szkic od nas**, przegląd prawnika | Szkic dla etapu 1 (odbiór osobisty); nie publikujemy przed przeglądem |
| 6 | Sok pierwszy | **Tak** | Pilotaż na jednej pozycji (`sok-winogronowy-750ml`), wino po nim |
| 7 | Obsługa | Zamówienia na adres winnicy ze strony (już publiczny), potwierdzanie: tak | Odbiorca maili zamówień = adres kontaktowy winnicy |
| 8 | Dane win | Właściciel poprawia sam w panelu | Warunek przed włączeniem win (nie soku) |
| 9 | Menu | Zostaje „Nasze wina” | Bez zmian w menu |

### 0.1 Runda 2 — uzupełnienia (2026-12-03)

| Temat | Decyzja | Skutek dla planu |
|---|---|---|
| Odbiór osobisty | **Po wcześniejszym uzgodnieniu terminu** | Bez stałych godzin; mail z potwierdzeniem zamówienia proponuje termin |
| Kurier, operator płatności | **Ostatnia faza** | Etap 3; na start bez płatności online |
| VAT na sok | **Zależny od produktu, w cenie** | Stawka VAT per pozycja w `wina.json` (ustawiana w panelu); cena = brutto |
| Dane sprzedawcy | **Jak winnicy** | Winnica Kielna Góra, Kielnarowa 303, 36-020 Tyczyn, NIP 6790174587 |
| Czas potwierdzenia | **Do 48 h** | Mail do klienta: „potwierdzimy zamówienie i termin odbioru w ciągu 48 godzin” |

### 0.2 Nadal otwarte

**Runda 3 (2026-12-03, `odpowiedzi-sklep-runda3.md`):** P1 tak, P2 → koszyk na wszystkich stronach (3a), sok OK, bez numeru konta tylko gotówka, regulamin i polityka opublikowane jako SZKIC, zamówienie testowe i termin startu — TODO.

Wysłane do Właściciela jako **runda 3** w `pytania-sklep.html` (domyślny widok, 2026-12-03):
P1–P2, stawka VAT i dane soku, numer konta, przegląd prawnika, zamówienie testowe i termin startu.
Odpowiedzi wrócą jako `odpowiedzi-sklep-runda3.md`.

- [x] **Płatność w etapie 1** — **gotówka przy odbiorze albo przelew przed odbiorem**, do wyboru
  klienta (Właściciel, 2026-12-03). Bez karty i bez płatności na stronie.
- [x] **Numer konta do przelewu** — na start bez numeru konta, płatność przy odbiorze (eksport
  rundy 3 z 2026-12-21; wcześniej „wpiszę w panelu”). Pole w panelu, sekcja „Dane sprzedawcy”
  (SPEC-012), zostaje puste = w formularzu zamówienia brak przelewu.
- [x] **Forma prawna sprzedawcy** — **uzupełni prawnik** przy przeglądzie regulaminu (2026-12-03);
  szkic zostawia w tym miejscu wyraźne pole do wypełnienia.
- [ ] **Etap 3**: przewoźnik z usługą przewozu alkoholu i weryfikacją wieku, koszt i próg darmowej
  dostawy, operator płatności, podstawa sprzedaży wysyłkowej (numer zezwolenia / wpisu) — wracają
  przed etapem 3.

## 1. Stan wyjściowy — co już jest

| Obszar | Stan |
|---|---|
| Katalog | `sklep.html` + `renderSklep()` z `data/wina.json`; filtry, szkielet kart, zakres suwaka cen liczony z danych |
| Ceny | Jedyna zapisana cena to `cena_brutto` + `rabat_procent`; netto/VAT wyliczane, `stawka_vat` w JSON |
| Koszyk | `initCart`, `renderCart`, `openCart`/`closeCart` nietknięte, wyłączone flagą `KOSZYK_WLACZONY = false` |
| Redakcja | Panel za hasłem po HTTPS, cennik poza wdrożeniem, kontrola konfliktu zapisu |
| Backend maili | `kontakt.py`: SMTP (dane z panelu), wyzwanie antyspamowe, honeypot, limit rozmiaru — wzór dla zamówień |
| Pełnoletność | `initAgeGate()` na każdej stronie |
| Dane firmy | Adres, telefon, e-mail na stronie; NIP 6790174587 z odpowiedzi Właściciela — jeszcze nie na stronie (trafi do regulaminu) |

## 2. Luki wykryte w kodzie

- [ ] **Instrukcja „pełny powrót sprzedaży" jest nieaktualna** (`TODO.maybefuture.md` #38,
  GUARDRAILS granica #6). Każe zdjąć `hidden` z panelu koszyka w `index.html`, ale produkty
  są od b7c2b21 na `sklep.html`, a tam jest tylko `#cart-button` — bez `#cart-overlay`
  i `#cart-panel`. Sama zmiana flagi da koszyk, którego nie widać.
- [ ] **Koszyk bierze cenę z `data-price` w DOM.** Dla podglądu wystarczy; zamówienie musi
  przeliczać ceny po stronie serwera z `wina.json`.
- [ ] **„Regulamin" i „Polityka prywatności" w stopce to martwe `<button>`** — na wszystkich stronach.
- [ ] **Dane w cenniku wyglądają na robocze**: Monarch w kategorii „Czerwone" z opisem
  „białe wino", alkohol 7–8%, Seyval Blanc `rodzaj: "słodkie"`. Sprawdzać na **produkcyjnym**
  cenniku (rozjazd z repo — `TODO.maybefuture.md` #34). Pytanie 8 w etapie 0.
- [ ] **`alert()` w `initCart` i koszyk w pamięci** — świadome zaślepki do wymiany w etapie 1.
- [ ] `renderCart` wstawia `item.name` do HTML bez `Produkty.escape` — dane są własne,
  ale przy okazji przebudowy koszyka warto to wyrównać.

## 3. Etap 1 (M) — zamówienia z odbiorem osobistym, pilotaż na soku

**Plan szczegółowy (user stories, API, dane, checklista): `.ai/specs/SPEC-011-2026-12-03-sklep-zamowienia-odbior-osobisty.md`.**
**Stan 2026-12-03: kod etapu 1 gotowy (T3–T18), `KOSZYK_WLACZONY = true` (na `master`);
sprzedaż rusza po zaznaczeniu `sprzedaz_online` w panelu. Zostaje: weryfikacja
w przeglądarce (T19), potwierdzenie P1–P3 i start (T20) — patrz spec.**
Poniższa lista to skrót — źródłem prawdy jest spec.

Bez płatności online, bez nowych zależności. Workflow M: standardy → plan z user stories →
zadania → implementacja → weryfikacja → przegląd w przeglądarce.

- [x] ~~Rozstrzygnąć 0.2 „Płatność w etapie 1”~~ — gotówka przy odbiorze / przelew przed odbiorem
- [ ] **Plan z user stories** (klient zamawia sok, Właściciel dostaje maila i ustala termin, brzegi:
  pusty koszyk, produkt zniknął z cennika, telefon, motyw `dark`)
- [ ] **VAT per produkt**: opcjonalne `stawka_vat` na pozycji w `wina.json` (domyślnie stawka
  globalna); `Produkty.policzCeny`, `renderCart` (VAT jako suma po pozycjach), walidacja
  w `cennik.py`, pole w panelu. Nadal zapisujemy tylko brutto (GUARDRAILS BLOCK #3).
- [ ] **Pilotaż**: flaga `sprzedaz_online` na pozycji w `wina.json` (+ panel) — przycisk „Dodaj”
  tylko na pozycjach dopuszczonych; na start sam sok.
- [ ] **Koszyk na `sklep.html`**: przenieść markup `#cart-overlay` / `#cart-panel` z `index.html`,
  odsłonić `#cart-button`, `KOSZYK_WLACZONY = true`.
- [ ] **Koszyk trwały**: `localStorage` z samymi `id` + ilością; ceny zawsze świeże z cennika,
  pozycje zniknięte, `dostepne: false` lub spoza pilotażu usuwane. Zmiana wyjątku #2 w GUARDRAILS.
- [ ] **Formularz zamówienia zamiast `alert()`**: imię, e-mail, telefon, preferowany termin odbioru
  (orientacyjny), uwagi, „chcę fakturę” + NIP i dane nabywcy; wymagane zgody: pełnoletność,
  regulamin, dane osobowe; **sposób płatności: gotówka przy odbiorze / przelew przed odbiorem**.
  Komunikaty inline jak w kontakcie.
- [ ] **`zamowienia.py` + cienka trasa `POST /api/zamowienie` w `wsgi.py`** (granica #3):
  - wyzwanie antyspamowe i SMTP z `kontakt.py` (wspólny kod, nie kopia),
  - przyjmuje tylko `id` + ilość; ceny, rabaty, VAT per pozycja i suma przeliczane z żywego `wina.json`,
  - odrzuca pozycje spoza pilotażu i niedostępne,
  - mail do winnicy (pełne zamówienie) i do klienta (numer, podsumowanie, „potwierdzimy zamówienie
    i termin odbioru w ciągu 48 godzin”; przy przelewie — numer konta, kwota i tytuł z numerem zamówienia),
  - bez zapisu na dysk i bez logowania danych osobowych — jak formularz kontaktowy.
- [ ] **`regulamin.html` i `polityka-prywatnosci.html`** — szkic od nas (sprzedawca: Winnica Kielna
  Góra, Kielnarowa 303, 36-020 Tyczyn, NIP 6790174587; forma prawna — pole dla prawnika; odbiór
  osobisty po uzgodnieniu; potwierdzenie do 48 h; płatność gotówką przy odbiorze lub przelewem), publikacja dopiero po przeglądzie prawnika; `PLIKI_PUBLICZNE`, `sitemap.xml`, linki
  w stopce **wszystkich** stron (`.ai/standards/content/menu-i-stopka.md`).
- [ ] **Testy**: `tools/test-zamowienie.py` (przeliczenie cen i VAT per pozycja, odrzucenie ceny od
  klienta, nieznane `id`, `dostepne: false`, pozycja spoza pilotażu, brak zgód, brak SMTP);
  `test-produkty.js` o VAT per pozycja; `test-routing.py` o nowe strony i trasę.
- [ ] **Weryfikacja**: `/verify-standards`, wszystkie `tools/test-*`, przegląd w przeglądarce
  w `classic` i `dark`, 390 px, konsola bez błędów.

## 3a. Koszyk na wszystkich stronach (decyzja Właściciela, runda 3, 2026-12-03)

Ikona i panel koszyka mają być widoczne i działać na każdej podstronie (`index.html`,
`noclegi.html`, `odmiany-winogron.html`, `wina/*.html`, `regulamin.html`,
`polityka-prywatnosci.html`), tak jak na `sklep.html`. Rozmiar **M** — plan z user stories
przed kodem. Do rozstrzygnięcia w planie: wczytanie cennika na stronach bez listy produktów
(`main.js` robi to dziś tylko przy `#lista-produktow`), kopia markupu panelu i formularza
w 14 plikach vs. wstawianie go z JS, przycisk „Dodaj” w bloku `#oferta-odmiany` na `wina/*.html`.

- [x] Plan: `.ai/specs/SPEC-013-2026-12-03-koszyk-na-wszystkich-stronach.md` (2026-12-03)
- [x] Implementacja i testy (SPEC-013 T1–T5, 2026-12-03)
- [x] Przegląd w przeglądarce (2026-12-03)

## 4. Etap 2 — wino w sklepie (nadal odbiór osobisty)

- [ ] Właściciel poprawia dane win w panelu (runda 1, pytanie 8; Monarch, alkohol 7–8%,
  Seyval „słodkie”) — sprawdzać na **produkcyjnym** cenniku.
- [ ] Włączyć `sprzedaz_online` dla win; stawka VAT 23% na pozycjach win.
- [ ] Przegląd regulaminu pod sprzedaż alkoholu przy odbiorze (weryfikacja wieku przy wydaniu).

## 4a. Etap 3 (L, ostatni) — kurier i płatności online

Spec `SPEC-011-…` + ADR przed kodem; nowa zależność i zapis zamówień wymagają zgody Właściciela
i zmian w GUARDRAILS (BLOCK #6, granica #3, wyjątek #3).

- [ ] Dane z 0.2 (przewoźnik, koszty, operator, podstawa sprzedaży wysyłkowej)
- [x] **Operator płatności** — Saferpay Payment Page, **SPEC-014** (2026-12-08): kod, testy
  atrapowe i ADR gotowe. Powiadomienie Saferpay nie ma podpisu — wynik zawsze z `Assert`;
  podwójne wywołanie (powrót + powiadomienie) obsłużone blokadą. Zostało: testy w sandboksie,
  regulamin (D9), domena w korzeniu — SPEC-014, sekcje 10–11.
- [x] **Zapis zamówień** poza katalogiem wdrożenia — tylko zamówienia online
  (`ZAMOWIENIA_SCIEZKA`, GUARDRAILS wyjątek #4).
- [ ] Lista zamówień i statusy w panelu (opłacone / wysłane / odebrane), zwroty z panelu
  (`Transaction/Refund`) — osobny spec; dziś zwroty ręcznie w Backoffice Saferpay.
- [ ] **Wysyłka**: sposób dostawy w koszyku, adres, koszt i próg darmowej dostawy, limit butelek,
  kurier z weryfikacją wieku przy doręczeniu.
- [ ] Regulamin: wysyłka, zwroty (czy wyjątek dla alkoholu — do sprawdzenia), reklamacje.
- [ ] **Stany magazynowe** zamiast samej flagi `dostepne` — jeśli Właściciel tego potrzebuje.

## 5. Dokumentacja do zaktualizowania

- [ ] `.ai/GUARDRAILS.md` — granica #6 (nowa procedura włączenia koszyka), wyjątki #1–#2,
  ewentualnie nowy BLOCK „serwer zawsze przelicza cenę zamówienia".
- [ ] `TODO.maybefuture.md` — #7, #9, #38 przenieść do `TODONE.md` lub tutaj.
- [ ] `AGENTS.md` → Gotchas: wpisy o `alert()` i koszyku w pamięci; Project Layout: nowe pliki.
- [ ] `plan-startu.html` — ewentualnie sekcja „Start sklepu".

## 6. Kolejność

1. ~~Runda 1~~ (2026-12-02), ~~runda 2~~ (2026-12-03), ~~płatność i forma prawna~~ (2026-12-03).
2. Etap 1 (M): standardy (`content/wina-json`, `content/menu-i-stopka`, `frontend/theming`) →
   plan z user stories → zadania → implementacja → weryfikacja → przegląd. Start na soku.
3. Etap 2: poprawione dane win → wino w sprzedaży z odbiorem osobistym.
4. Etap 3 (L): spec + ADR → kurier i płatności online.
