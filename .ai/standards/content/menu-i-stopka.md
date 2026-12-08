# Menu i stopka — jedna zmiana, wszystkie strony

Menu (nagłówek) i stopka są **skopiowane do każdej strony witryny**, nie ma szablonu ani include'a.
Zmiana etykiety, linku lub kolejności w menu albo w stopce = ta sama zmiana w **każdym** pliku z listy.

## Gdzie to jest (15 plików)

| Plik | Prefiks linków | Menu: desktop + mobile | Stopka |
|---|---|---|---|
| `index.html` | `#sekcja` + `data-scroll` (poza `sklep.html`, `odmiany-winogron.html`) | tak | tak |
| `sklep.html`, `noclegi.html`, `odmiany-winogron.html` | `./index.html#sekcja`, `./sklep.html` | tak | tak |
| `regulamin.html`, `polityka-prywatnosci.html` (SPEC-011), `platnosc.html` (SPEC-014) | jak wyżej (`./…`) | tak | tak |
| `wina/*.html` (8 plików) | `../index.html#sekcja`, `../sklep.html` | tak | skrócona, bez „Szybkich linków" |

Nie dotyczy: `404.html` (własny blok skrótów), `plan-startu.html` (strona wewnętrzna).

## Obowiązujące pozycje (w tej kolejności, w menu i w stopce)

| Etykieta | Cel |
|---|---|
| O Nas | `index.html#o-nas` |
| Nasze wina | `sklep.html` |
| Wydarzenia | `index.html#wydarzenia` |
| Noclegi | `index.html#noclegi` — **tymczasowo** (2026-10-02), docelowo `noclegi.html`; strona istnieje, ale menu jej nie linkuje |
| Odmiany winogron | `odmiany-winogron.html` |
| Kontakt | `index.html#kontakt` |

## Linki „Polityka Prywatności” i „Regulamin” w dolnym pasku stopki

Od 2026-12-03 to `<a href>` (wcześniej martwe `<button>`) we wszystkich plikach ze stopką,
także w `regulamin.html` i `polityka-prywatnosci.html`: `./polityka-prywatnosci.html`,
`./regulamin.html` (w `wina/*.html` z prefiksem `../`). Nowa strona ze stopką = te same dwa linki.

## Koszyk w nagłówku (SPEC-013)

Każda strona z nagłówkiem (poza `404.html` i `plan-startu.html`; dziś 15) ma `#cart-button` z `#cart-count`
i w ukrytym sprite'cie 12 ikon: `bag, close, minus, plus, cart, wine, sprout, square, users,
map-pin, clock, mail` (panel koszyka i wyzwanie formularza). Panel wstawia `initKoszyk()` z JS —
**nie** kopiuj jego markupu do HTML. Strona musi ładować `produkty.js` przed `main.js`.
Pilnuje tego `tools/test-routing.py` (`sprawdz_koszyk_na_stronach` — liczba stron jest tam
zapisana; nowa strona = nowa pozycja na liście i nowa liczba).

Nowej strony nie składaj ręcznie z kawałków: skopiuj najprostszą istniejącą (np.
`polityka-prywatnosci.html`) i podmień tylko `<head>` (tytuł, opis, robots) i `<main>` — tak
powstał `platnosc.html`. Wtedy menu, stopka, bramka wieku i 12 ikon są zgodne z definicji.

## Reguły

- Menu ma **dwie kopie w każdym pliku**: `hidden md:flex` (desktop) i `#mobile-menu`. Zmień obie.
- Stopka z „Szybkimi linkami" (`index.html`, `sklep.html`, `noclegi.html`, `odmiany-winogron.html`) ma własną, trzecią listę — też ją zmień.
- Na stronie, którą pozycja wskazuje, daj `aria-current="page"` (robią tak `sklep.html` i `noclegi.html`).
- Na podstronach nie dawaj `data-scroll` do linków prowadzących na inną stronę.
- Po zmianie sprawdź wszystkie pliki jednym poleceniem:

```bash
grep -ho '<a href="[^"]*"[^>]*>[^<]*<' index.html sklep.html noclegi.html odmiany-winogron.html \
  regulamin.html polityka-prywatnosci.html platnosc.html wina/*.html \
  | sed 's/class="[^"]*"//' | sort | uniq -c
```

Liczby przy tych samych etykietach muszą się zgadzać (po 2 w menu każdej strony, po 1 w stopce).

## Dlaczego

Brak szablonu to świadoma cena „zero kroku budowania". Skutek uboczny: pominięty plik oznacza menu,
które na jednej stronie mówi co innego niż na pozostałych (tak już raz było: „Cennik win" vs „Nasze wina").
