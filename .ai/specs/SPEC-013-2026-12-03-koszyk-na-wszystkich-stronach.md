# SPEC-013 — Koszyk na wszystkich stronach

Rozmiar: **M** (zmiana zachowania front-endu na 14 stronach; bez zmian w backendzie i bez nowych
zależności). Rozszerza SPEC-011 (zamówienia z odbiorem osobistym) — zastępuje jego decyzję P2.

## 1. Overview

### Dlaczego

Decyzja Właściciela z rundy 3 (`odpowiedzi-sklep-runda3.md` w korzeniu repo, 2026-12-03, pkt 2:
„tak jak jest na stronie `sklep.html`, koszyk może być widoczny na każdej z podstron”).
Klient, który dodał sok na „Nasze wina” i przeszedł na „Noclegi” albo stronę odmiany, ma widzieć
licznik w nagłówku, móc otworzyć koszyk i złożyć zamówienie bez wracania do sklepu.

### Stan obecny (2026-12-03, commit `409e5ac`)

| Element | Gdzie jest |
|---|---|
| `#cart-button` + `#cart-count` (ikona z atrybutem `hidden`) | nagłówek wszystkich 14 stron |
| Panel koszyka + formularz zamówienia | tylko `sklep.html` (aktualny, SPEC-011); `index.html` ma **stary** panel sprzed SPEC-011 („Przejdź do płatności”, „VAT (23%)”), ukryty i nieużywany |
| `initCart()` + `initZamowienie()` | wołane tylko na `sklep.html` (gałąź sklepu w `DOMContentLoaded`) |
| Cennik | wczytywany na `sklep.html` i na `wina/*.html` (`initWineOffer()`); na innych stronach nie |
| `assets/js/produkty.js` | ładowany wszędzie poza `odmiany-winogron.html` |
| Koszyk w `localStorage["winnica-koszyk"]` | wspólny dla domeny — zawartość „przechodzi” między stronami, ale poza sklepem nikt jej nie pokazuje |

**Strony z koszykiem (14):** `index.html`, `sklep.html`, `noclegi.html`, `odmiany-winogron.html`,
`regulamin.html`, `polityka-prywatnosci.html` (prefiks `./`) i 8 × `wina/*.html`:
`dornfelder`, `monarch`, `seyval-blanc`, `soki`, `souvignier-gris`, `st-pepin`, `swenson-red`,
`vidal-blanc` (prefiks `../`). Wszystkie mają `#cart-button`; wszystkie 8 `wina/` mają
`#oferta-odmiany[data-odmiana]`. `404.html` i `plan-startu.html` — **bez koszyka**.

### Decyzje projektowe — zatwierdzone przez Właściciela 2026-12-03 (D1–D5)

| # | Temat | Decyzja |
|---|---|---|
| D1 | Markup panelu | **Jeden szablon w `main.js`** (`htmlPaneluKoszyka()`), wstawiany przez `initKoszyk()` na koniec `<body>`; markup **usunięty** z `sklep.html`, stary panel usunięty z `index.html` |
| D2 | Ikony | **Brakujące `<symbol>` dopisane statycznie** do ukrytego `<svg>` na początku `<body>` każdej strony (GUARDRAILS consistency rule #8) — macierz w sekcji 3 |
| D3 | Cennik poza sklepem | **Leniwie**: od razu tylko gdy zapisany koszyk jest niepusty albo strona ma `#lista-produktow`/`#oferta-odmiany`; inaczej przy pierwszym kliknięciu ikony koszyka |
| D4 | „Dodaj” poza sklepem | **W `#oferta-odmiany`** na `wina/*.html`, dla pozycji `sprzedawana(wino)` |
| D5 | `odmiany-winogron.html` | `<script src="./assets/js/produkty.js" defer></script>` przed `main.js` |

### Istniejący kod, na którym stoi ten spec (`assets/js/main.js`)

Zmienne pliku: `const cart = new Map()` (id → `{id, quantity}`), `KOSZYK_TRWALY = true`,
`KLUCZ_KOSZYKA = "winnica-koszyk"`, `MAX_ILOSC = 99`, `let cennik = null` (dane `wina.json`),
`SKLEP_WLACZONY = true`, `KOSZYK_WLACZONY = true`, `KORZEN` (adres korzenia witryny z końcowym
`/`, liczony z `src` skryptu — działa w `wina/`).

| Funkcja | Kontrakt dziś |
|---|---|
| `sprzedawana(wino)` | `KOSZYK_WLACZONY && wino && wino.dostepne !== false && wino.sprzedaz_online === true` |
| `winoWgId(id)` | pozycja z `cennik.wina` albo `null` |
| `wczytajKoszyk()` | czyta `localStorage["winnica-koszyk"]` = `{"v":1,"pozycje":{"<id>": <ilość>}}`, wypełnia `cart` pozycjami `sprzedawana`, zwraca nazwy usuniętych; **wymaga wczytanego `cennik`** |
| `zapiszKoszyk()` | zapis `cart` w tym formacie; pusty koszyk → usunięcie klucza |
| `komunikatKoszyka(nazwy)` | tekst i `hidden` elementu `#cart-komunikat` |
| `renderCart()` | `#cart-count` (klasa `hidden` przy 0), `#cart-items`, `#cart-empty`, `#cart-summary` (klasa `hidden`), VAT, suma |
| `zmienKoszyk(id, zmiana)` | +1 / −1 / `null` = usuń; zapis + `renderCart()` |
| `openCart()` / `closeCart()` | klasa `cart-open` na `body`; `closeCart` emituje `koszyk:zamkniety` |
| `initCart()` | wychodzi bez `#cart-panel`; zdejmuje `hidden` z `#cart-button`, `#cart-overlay`, `#cart-panel`; zdarzenia: ikona, overlay, `#close-cart`, Esc, delegacja +/−/usuń w `#cart-items`, delegacja „Dodaj” (`[data-add-to-cart]` w `.product-card[data-id]`) w `#lista-produktow`; **kończy się** `komunikatKoszyka(wczytajKoszyk()); renderCart();` |
| `initZamowienie()` | formularz `#zamowienie` (SPEC-011 sekcje 5–6) |
| `wczytajCennik()` | `async`; dane albo `null` przy błędzie; na `sklep.html` odbiera `window.__cennikFetch` |
| `initWineOffer()` | `async`; dla `#oferta-odmiany[data-odmiana]`: `if (!cennik) cennik = await wczytajCennik()`, renderuje wiersze pozycji, których `odmiany_slug` zawiera slug |

`DOMContentLoaded` (async), dziś: `init*` → gałąź `if (SKLEP_WLACZONY && qs("#lista-produktow"))`
{ `cennik = await wczytajCennik()`; `renderKategorie()`; `renderSklep()`/`initFilters()`/…;
`if (KOSZYK_WLACZONY) { initCart(); initZamowienie(); }` } → `initWineOffer()` (bez `await`) →
galeria.

CSS: `[hidden] { display: none !important }`; style `.cart-overlay`, `.cart-panel`,
`body.cart-open …`, `.cart-item`, `.zamowienie-*` są globalne (klasy/id) — działają tak samo dla
markupu wstawionego z JS; nic w CSS nie zależy od tego, że panel był w `sklep.html`.

## 2. User Stories

### US1 — Ania dodaje sok w sklepie i kończy zamówienie ze strony „Noclegi”

> **Persona**: Ania (jak w SPEC-011) — klientka planująca nocleg i zakup soku.

1. Na „Nasze wina” dodaje 2 × sok. Licznik w nagłówku: **2** (jak dziś).
2. Przechodzi do „Noclegi”. W nagłówku ikona koszyka z licznikiem **2**:
   ```
   ┌──────────── Winnica Kielna Góra ─── O nas  Nasze wina  …  [🛒 2] [☰] ┐
   ```
   > **Zmiana vs. stan obecny**: dziś na „Noclegi” ikona jest ukryta, mimo że koszyk w
   > `localStorage` ma 2 pozycje.
   > **Pod spodem**: `initKoszyk()` wstawia panel, ustawia licznik z `localStorage`, a że koszyk
   > jest niepusty — od razu `zapewnijCennik()` → `wczytajKoszyk()` → `renderCart()`.
3. Klika ikonę → ten sam panel co w sklepie (lista, „Przejdź do zamówienia”, formularz,
   potwierdzenie). Zamówienie jak w SPEC-011 US1 kroki 2–5.

### US2 — Marek kupuje ze strony odmiany

> **Persona**: Marek (jak w SPEC-011) — wszedł z wyszukiwarki na `wina/soki.html`.

1. W bloku „Wina z tej odmiany” (`#oferta-odmiany`) przy soku widzi cenę i przycisk **„Dodaj”**:
   ```
   │ Sok winogronowy                     12,00 zł   [🛒 Dodaj] │
   │ 2026 • 750 ml                                            │
   ```
   > **Zmiana vs. stan obecny**: dziś tylko cena, bez przycisku.
2. Klik → pozycja w koszyku (+1, jeśli już jest — jak w sklepie), panel się otwiera.
3. Wiersze pozycji bez `sprzedaz_online` / z `dostepne: false` — bez przycisku, jak dziś. Strona
   odmiany bez żadnej sprzedawanej pozycji wygląda dokładnie jak dziś; koszyk dostępny z nagłówka.

### US3 — przypadki brzegowe

| Sytuacja | Zachowanie |
|---|---|
| Strona główna, pusty koszyk | Ikona widoczna, `#cart-count` z klasą `hidden`; **brak** zapytania o cennik do pierwszego kliknięcia ikony |
| Klik ikony, gdy cennik się wczytuje | Panel otwiera się od razu; do końca wczytania `#cart-items` (bez klasy `hidden`) zawiera `<p class="p-6 text-muted-foreground">Wczytywanie koszyka…</p>`, `#cart-empty` i `#cart-summary` mają klasę `hidden`; potem zwykłe `renderCart()` |
| Pusty koszyk poza sklepem | „Koszyk jest pusty” + link `#cart-do-sklepu` „Przejdź do sklepu” (`${KORZEN}sklep.html`); na `sklep.html` link ma atrybut `hidden` |
| Cennik się nie wczytał (`zapewnijCennik()` → `null`) | Ikona widoczna, licznik z surowego `localStorage`; `#cart-komunikat` = „Nie udało się wczytać cennika — odśwież stronę.” (bez `hidden`); `#cart-items`, `#cart-empty` i `#cart-summary` z klasą `hidden` (więc bez „Koszyk jest pusty” i bez `#checkout`) |
| Pozycja w zapisanym koszyku przestała być sprzedawana | Jak SPEC-011 US2 krok 1 — usunięta z komunikatem po wczytaniu cennika |
| `KOSZYK_WLACZONY = false` | Jak dziś: ikona ukryta, panel nie jest wstawiany, cennik nie jest pobierany przez koszyk |
| Strona w `wina/` | Zdjęcia, linki regulaminu/polityki/sklepu i `fetch` od `KORZEN` |
| Dwie karty przeglądarki | Zachowanie obecne i akceptowane: osobny `cart` w pamięci każdej karty, ostatni zapis do `localStorage` wygrywa; zdarzeń `storage` **nie** obsługujemy |
| `404.html`, `plan-startu.html` | Bez koszyka (brak `#cart-button` → `initKoszyk` wychodzi) |

## 3. Architecture

| Plik | Zmiana |
|---|---|
| `assets/js/main.js` | nowe: `htmlPaneluKoszyka()`, `zapewnijCennik()`, `sumaZSurowego()`, `ustawLicznikZSurowego()`, `zaladujKoszyk()`, `initKoszyk()`; zmienione: gałąź sklepu (`cennik = await zapewnijCennik()`, **usunięte** `initCart(); initZamowienie();`), `initCart()` (bez dwóch końcowych linii; delegacja „Dodaj” także w `#oferta-odmiany`), `initWineOffer()` (`zapewnijCennik()` + przycisk „Dodaj”) |
| `sklep.html` | usunięty markup panelu (przeniesiony do szablonu) |
| `index.html` | usunięty stary panel (`<div id="cart-overlay" …>` i `<aside id="cart-panel" …>…</aside>`) |
| `odmiany-winogron.html` | D5 |
| 4 strony: `noclegi`, `odmiany-winogron`, `regulamin`, `polityka-prywatnosci` | dopisać `icon-sprout` |
| 8 stron `wina/*.html` | dopisać `icon-bag`, `icon-minus`, `icon-plus`, `icon-sprout`, `icon-square`, `icon-users`, `icon-map-pin`, `icon-clock`, `icon-mail` |
| `assets/css/custom.css` | bez zmian |

Macierz ikon sprawdzona skryptem 2026-12-03 — `icon-cart` i `icon-close` są już na wszystkich
14 stronach (używa ich nagłówek), więc nie trzeba ich dopisywać. Ikony kopiować 1:1 z `index.html` (ma komplet).
Docelowo każda z 14 stron ma 12 ikon: `bag, close, minus, plus, cart, wine, sprout, square,
users, map-pin, clock, mail`.

### Szablon panelu (`htmlPaneluKoszyka()`)

**Wzorzec: wersja z `sklep.html`.** Kolejność prac: **najpierw** przenieść 1:1 (template string,
bez zmian id, klas, `name`, tekstów) fragment `sklep.html` od komentarza
`<!-- Koszyk i zamówienie z odbiorem osobistym (SPEC-011). …` do `</aside>` zamykającego
`#cart-panel`, **potem** usunąć go z `sklep.html`. Identyfikatory, które muszą przetrwać:
`cart-overlay`, `cart-panel`, `cart-tytul`, `cart-items-count`, `close-cart`, `cart-komunikat`,
`cart-empty`, `cart-items`, `cart-summary`, `cart-tax-label`, `cart-tax`, `cart-total`,
`checkout`, `zamowienie`, `zamowienie-wroc`, `zamowienie-platnosc-przelew`,
`zamowienie-faktura-chce`, `zamowienie-faktura`, `zamowienie-challenge-target`,
`zamowienie-challenge-options`, `zamowienie-challenge-message`, `zamowienie-komunikat`,
`zamowienie-wyslij`, `zamowienie-sukces`, `zamowienie-sukces-tytul`, `zamowienie-numer`,
`zamowienie-sukces-platnosc`, `zamowienie-sukces-ostrzezenie`, `zamowienie-zamknij`
(plus `name` pól z SPEC-011 sekcja 6, w tym faktura `adres`, `kod_pocztowy`, `miejscowosc`).

Różnice względem kopii: `href` regulaminu i polityki → `${KORZEN}regulamin.html`,
`${KORZEN}polityka-prywatnosci.html`; w `#cart-empty` na końcu
`<a id="cart-do-sklepu" href="${KORZEN}sklep.html" class="btn-primary mt-5">Przejdź do sklepu</a>`.

### `zapewnijCennik()`

```js
let cennikObietnica = null;
function zapewnijCennik() {          // jedno zapytanie na stronę; null przy błędzie
  if (cennik) return Promise.resolve(cennik);
  cennikObietnica ??= wczytajCennik().then((c) => (cennik = c));
  return cennikObietnica;
}
```

Gałąź sklepu i `initWineOffer` używają `zapewnijCennik()` zamiast `wczytajCennik()`.

### `initKoszyk()` i jego miejsce

Rejestracja w `DOMContentLoaded`: `await initKoszyk();` **po** gałęzi sklepu (cennik sklepu już
jest), **przed** `initWineOffer()` (delegacja „Dodaj” już wisi na `#oferta-odmiany`).

```js
async function initKoszyk() {
  if (!KOSZYK_WLACZONY || !qs("#cart-button")) return;
  if (!qs("#cart-panel")) document.body.insertAdjacentHTML("beforeend", htmlPaneluKoszyka());
  if (qs("#lista-produktow")) qs("#cart-do-sklepu")?.setAttribute("hidden", "");
  initCart();                       // zdarzenia + zdjęcie hidden; BEZ wczytajKoszyk/renderCart
  initZamowienie();
  ustawLicznikZSurowego();          // #cart-count = sumaZSurowego(); klasa hidden przy 0
  if (sumaZSurowego() > 0 || qs("#lista-produktow") || qs("#oferta-odmiany")) await zaladujKoszyk();
  else qs("#cart-button").addEventListener("click", zaladujKoszyk, { once: true });
}

let koszykZaladowany = null;
function zaladujKoszyk() {          // jeden raz; stany „Wczytywanie…” i błąd wg US3
  koszykZaladowany ??= (async () => {
    pokaż „Wczytywanie koszyka…”;
    if (await zapewnijCennik()) { komunikatKoszyka(wczytajKoszyk()); renderCart(); }
    else pokaż błąd cennika (US3);
  })();
  return koszykZaladowany;
}
```

`sumaZSurowego()`: `JSON.parse(localStorage.getItem(KLUCZ_KOSZYKA))`; zły JSON, brak, `v !== 1`
albo `pozycje` nie-obiekt → 0; inaczej suma wartości będących liczbami całkowitymi ≥ 1
(każda obcięta do `MAX_ILOSC`). Bez walidacji pozycji (to robi `wczytajKoszyk` po cenniku).

### „Dodaj” w `#oferta-odmiany` (D4)

`initWineOffer` dla `sprzedawana(wino)` dodaje w istniejącym już w renderowanym wierszu
kontenerze `<div class="flex items-center gap-4">${cena}</div>` po cenie (`Produkty.escape` istnieje
w `assets/js/produkty.js`):

```html
<button type="button" class="btn-primary inline-flex items-center gap-2" data-add-to-cart data-id="${Produkty.escape(wino.id)}">
  <svg class="w-4 h-4"><use href="#icon-cart"></use></svg>Dodaj
</button>
```

`initCart` deleguje kliknięcia także na `#oferta-odmiany` (kontener jest w HTML, wiersze
renderowane później): `const id = btn.dataset.id || btn.closest(".product-card")?.dataset.id`;
dalej jak w sklepie: `if (!id || !sprzedawana(winoWgId(id))) return; komunikatKoszyka([]);
zmienKoszyk(id, 1); openCart();`.

## 4. Data / API

Bez zmian: `localStorage["winnica-koszyk"]` (format w sekcji 1), `/api/zamowienie*`,
`/data/wina.json` (SPEC-011, SPEC-012).

## 5. Testy

- `tools/test-routing.py`, nowa funkcja `sprawdz_koszyk_na_stronach()` (czyta pliki z dysku),
  dla każdej z 14 stron: zawiera `id="cart-button"`; **nie** zawiera `id="cart-panel"`; zawiera
  `<symbol id="icon-X"` dla każdego z 12 X; `produkty.js` występuje w pliku przed `main.js`.
  Dodatkowo `assets/js/main.js` zawiera `id="cart-panel"` (szablon) i `function initKoszyk`.
  Podpięcie jak pozostałe sekcje pliku: `bledy += sprawdz_koszyk_na_stronach()` w `main()`.
- `node --check assets/js/main.js`; `node tools/test-produkty.js`; wszystkie `tools/test-*.py`.
- Przegląd w przeglądarce (ręcznie, T6): US1, US2, US3 na `index.html`, `noclegi.html`,
  `wina/soki.html`, `sklep.html`; motywy `classic`/`dark`; 390 px; konsola bez błędów.

## 6. Dokumentacja

- `.ai/GUARDRAILS.md` granica #6: dopisać „Panel koszyka wstawia `initKoszyk()` z szablonu
  `htmlPaneluKoszyka()` w `main.js` na każdej stronie z `#cart-button` (SPEC-013)”.
- `AGENTS.md` Where to Look, wiersz „Koszyk i zamówienie”: „markup panelu = szablon
  `htmlPaneluKoszyka()` w `main.js`, nie HTML”; Gotchas: „Zmiana formularza zamówienia = szablon
  w `main.js`, nie `sklep.html`”.
- SPEC-011: w opisie P2 „→ SPEC-013”; w sekcji 6 na początku „Markup panelu jest szablonem
  w `main.js` (SPEC-013)”; changelog.
- `.ai/standards/content/menu-i-stopka.md`: „Nowa strona z nagłówkiem = `#cart-button` + 12 ikon
  z SPEC-013 w sprite”.
- `TODO-sklep.md` 3a: odhaczyć „Implementacja i testy”. `plan-startu.html`: pozycję „Koszyk na
  wszystkich podstronach” przenieść do „Co już działa” dopiero po T6.

## Implementation Checklist

| # | Zadanie | Pliki | Zależy od |
|---|---|---|---|
| T1 | Ikony (D2) i `produkty.js` na `odmiany-winogron.html` (D5) | 12 plików HTML | — |
| T2 | Szablon + `zapewnijCennik` + `initKoszyk`; usunięcie markupu z `sklep.html` i `index.html` | `assets/js/main.js`, `sklep.html`, `index.html` | T1 |
| T3 | „Dodaj” w `#oferta-odmiany` | `assets/js/main.js` | T2 |
| T4 | Testy (sekcja 5) | `tools/test-routing.py` | T1 (ikony, `produkty.js`), T2 (brak statycznego panelu) |
| T5 | Dokumentacja (sekcja 6) | jw. | T1–T4 |
| T6 | Przegląd w przeglądarce (ręcznie, właściciel repo) | — | T1–T5 |

- [x] T1 · [x] T2 · [x] T3 · [x] T4 · [x] T5 · [x] T6

## Changelog

### 2026-12-03
- Wdrożone na produkcję; przegląd w przeglądarce potwierdzony przez właściciela repo (T6).
- Druga recenzja PASS 4/5; doprecyzowane: `#cart-empty` w stanie błędu, `icon-cart` już wszędzie, kontener w `initWineOffer`, podpięcie testu.
- Po recenzji spec-reviewer (NEEDS WORK 3/5): D1–D5 zatwierdzone przez Właściciela; kontrakty
  istniejących funkcji, wzorzec i lista id szablonu, `initKoszyk` i miejsce rejestracji, „Dodaj”
  w `#oferta-odmiany` (markup, delegacja), stany ładowania i błędu cennika, macierz ikon, testy,
  dokładne wpisy w dokumentacji.
- Initial specification (decyzja Właściciela, runda 3, pkt 2).
