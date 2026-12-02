# TODO — uruchomienie sklepu

Plan uruchomienia sprzedaży online. Przygotowany 2026-12-02 na podstawie stanu `master`
(17901bd). Etap 0 (decyzje Właściciela) jest w osobnym pliku do wysłania:
`PYTANIA-sklep-etap0.md` (wersja interaktywna do wypełnienia: `pytania-sklep.html`). **Żaden punkt poniżej nie rusza przed odpowiedziami z etapu 0.**

Rozmiar całości: **L** (backend zamówień, potem integracja płatności) — zgodnie z `AGENTS.md`
zaczynamy od specyfikacji `SPEC-011-…` w `.ai/specs/`, nie od kodu.

Powiązane: `TODO.maybefuture.md` #7, #9, #38; `.ai/GUARDRAILS.md` → granica #6, wyjątki #1–#2.

## 1. Stan wyjściowy — co już jest

| Obszar | Stan |
|---|---|
| Katalog | `sklep.html` + `renderSklep()` z `data/wina.json`; filtry, szkielet kart, zakres suwaka cen liczony z danych |
| Ceny | Jedyna zapisana cena to `cena_brutto` + `rabat_procent`; netto/VAT wyliczane, `stawka_vat` w JSON |
| Koszyk | `initCart`, `renderCart`, `openCart`/`closeCart` nietknięte, wyłączone flagą `KOSZYK_WLACZONY = false` |
| Redakcja | Panel za hasłem po HTTPS, cennik poza wdrożeniem, kontrola konfliktu zapisu |
| Backend maili | `kontakt.py`: SMTP (dane z panelu), wyzwanie antyspamowe, honeypot, limit rozmiaru — wzór dla zamówień |
| Pełnoletność | `initAgeGate()` na każdej stronie |
| Dane firmy | Adres, telefon, e-mail na stronie; **brak NIP-u i danych do faktury** |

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

## 3. Etap 1 (M) — zamówienie z odbiorem osobistym, bez płatności online

Bez nowych zależności. Zakres zależy od odpowiedzi 1, 2, 3, 6 z etapu 0.

- [ ] **Spec** `SPEC-011-…-sklep-zamowienia-odbior-osobisty.md` z user stories → `spec-reviewer`
- [ ] **Koszyk na `sklep.html`**: przenieść markup `#cart-overlay` / `#cart-panel` z `index.html`,
  odsłonić `#cart-button`, `KOSZYK_WLACZONY = true`. Na `index.html` — decyzja: ikona z licznikiem
  i linkiem do sklepu albo nic.
- [ ] **Koszyk trwały**: `localStorage` z samymi `id` + ilością; ceny zawsze świeże z cennika,
  pozycje zniknięte lub `dostepne: false` usuwane. Wymaga zmiany wyjątku #2 w GUARDRAILS.
- [ ] **Formularz zamówienia zamiast `alert()`**: imię, e-mail, telefon, termin odbioru, uwagi;
  wymagane zgody: pełnoletność, regulamin, dane osobowe. Komunikaty inline jak w kontakcie.
- [ ] **`zamowienia.py` + cienka trasa `POST /api/zamowienie` w `wsgi.py`** (GUARDRAILS granica #3):
  - wyzwanie i SMTP z `kontakt.py` (wspólny kod, nie kopia),
  - przyjmuje tylko `id` + ilość; ceny, rabaty i suma przeliczane z żywego `wina.json`,
  - mail do winnicy (pełne zamówienie) i do klienta (potwierdzenie, numer, „płatność przy odbiorze"),
  - bez zapisu na dysk, bez logowania danych osobowych.
- [ ] **`regulamin.html` i `polityka-prywatnosci.html`** — treść od Właściciela/prawnika (pytanie 5);
  `PLIKI_PUBLICZNE`, `sitemap.xml`, linki w stopce **wszystkich** stron
  (`.ai/standards/content/menu-i-stopka.md`).
- [ ] **Treści i menu**: „Nasze wina" → nazwa z pytania 9; `#oferta-odmiany` na `wina/*.html`
  kieruje do sklepu zamiast do `#kontakt`; wiersz VAT zgodnie z pytaniem 4.
- [ ] **Testy**: `tools/test-zamowienie.py` (przeliczenie cen, odrzucenie ceny od klienta,
  nieznane `id`, `dostepne: false`, brak zgód, brak SMTP); `test-routing.py` o nowe strony.
- [ ] **Przegląd danych w cenniku** w panelu przed włączeniem.
- [ ] **Weryfikacja**: `/verify-standards`, wszystkie `tools/test-*`, przegląd w przeglądarce
  w `classic` i `dark`, 390 px, konsola bez błędów.

Wariant awaryjny: jeśli pytanie 1 się przeciąga, etap 1 rusza z samym sokiem (pytanie 6).

## 4. Etap 2 (L) — płatności online i wysyłka

Tylko jeśli odpowiedzi 1 i 2 na to pozwalają. Osobna rozmowa z Właścicielem przed kodem.

- [ ] **Operator płatności** (wybór Właściciela) + webhook potwierdzenia; klucze wyłącznie
  w zmiennych środowiskowych (GUARDRAILS STOP #1). Nowa zależność → zgoda (BLOCK #6).
- [ ] **Zapis zamówień** (powiązanie płatności z zamówieniem) — łamie dziś „brak lokalnego
  magazynu" (granica #3, wyjątek #3). Wymaga ADR: plik JSON poza wdrożeniem jak cennik vs. więcej.
- [ ] **Stany magazynowe** zamiast samej flagi `dostepne`.
- [ ] **Wysyłka**: koszt, formularz adresu, weryfikacja wieku przy doręczeniu.
- [ ] **Obowiązki e-sklepu**: zwroty (czy wyjątek dla alkoholu — do sprawdzenia), reklamacje, faktury.

## 5. Dokumentacja do zaktualizowania

- [ ] `.ai/GUARDRAILS.md` — granica #6 (nowa procedura włączenia koszyka), wyjątki #1–#2,
  ewentualnie nowy BLOCK „serwer zawsze przelicza cenę zamówienia".
- [ ] `TODO.maybefuture.md` — #7, #9, #38 przenieść do `TODONE.md` lub tutaj.
- [ ] `AGENTS.md` → Gotchas: wpisy o `alert()` i koszyku w pamięci; Project Layout: nowe pliki.
- [ ] `plan-startu.html` — ewentualnie sekcja „Start sklepu".

## 6. Kolejność

1. Etap 0 — Właściciel odpowiada na `PYTANIA-sklep-etap0.md` (pytanie 1 najlepiej z prawnikiem).
2. Spec SPEC-011 → `spec-reviewer` → zadania → standardy (`content/wina-json`,
   `content/menu-i-stopka`, `frontend/theming`) → implementacja → weryfikacja → przegląd.
3. Etap 2 dopiero po starcie etapu 1 i osobnej decyzji.
