# Asortyment i ceny w `data/wina.json`

`data/wina.json` jest **jedynym** źródłem prawdy o tym, co i za ile jest w sklepie.
`index.html` nie zawiera kart produktów; `assets/js/main.js` je renderuje, ale nie definiuje.

## Zapisujemy tylko brutto

```json
{ "cena_brutto": 65.00, "rabat_procent": 10 }
```

`cena_brutto` to cena **regularna, sprzed rabatu** — od niej liczy się zniżkę.
Wszystko inne wylicza `Produkty.policzCeny()` (`assets/js/produkty.js`), w jednym miejscu:

- `cena_promocyjna = round(cena_brutto × (1 - rabat_procent / 100), 2)` — cena do zapłaty
  (koszyk, `data-price`); bez rabatu równa `cena_brutto`
- `netto = cena_promocyjna / (1 + stawka_vat)`
- przekreślona cena na karcie = `cena_brutto`, pokazywana tylko gdy rabat > 0
- `promocja = rabat_procent > 0`

Przykład: `cena_brutto: 40`, `rabat_procent: 10` → przekreślone 40.00 zł, cena 36.00 zł, badge -10%.

**Nigdy** nie zapisuj ceny netto, kwoty rabatu ani ceny promocyjnej jako osobnego pola i nie
wpisuj żadnej z nich do HTML-a. Wcześniej cena występowała w sześciu miejscach jednej karty
i rozjechała się po cichu — ten standard istnieje właśnie po to.

## Wymagane pola pozycji

`id` (unikalny, klucz koszyka) · `nazwa` · `kategoria` · `pojemnosc_ml` ·
`cena_brutto` · `rabat_procent` · `dostepne` · `opis` · `zdjecie`.
Opcjonalne: `rocznik`, `alkohol` (pomijane dla soków), `zdjecie_sklep`, `rodzaj`, `odmiany_slug`,
`stawka_vat`, `sprzedaz_online` (SPEC-011).

- `stawka_vat` — ułamek `0 ≤ x < 1` (np. `0.05`), maks. 4 miejsca; stawka zawarta w `cena_brutto`
  tej pozycji. Brak = stawka pliku (`stawka_vat` na górze). Panel pokazuje ją w procentach.
- `sprzedaz_online` — `true` = karta ma „Dodaj” i pozycję można zamówić (przy włączonym koszyku).
  Brak = `false`. Nie zapisuj `false` — panel usuwa klucz.
- **VAT koszyka/zamówienia**: wartość pozycji `round(cena × ilość, 2)`; VAT liczony od sumy brutto
  każdej stawki osobno (`B − B/(1+s)`, do grosza, połowa w górę), potem sumowany. Ta sama reguła
  w `Produkty.podsumujKoszyk` i `zamowienia.podsumuj` — przykłady w obu testach muszą się zgadzać.

Karta pokazuje pod nazwą podpis z `Produkty.opisPodtytul()`: rocznik, alkohol, pojemność —
np. `2024 • 12.0% alk. • 750 ml`. Pojemność od 1000 ml jest podawana w litrach z przecinkiem
(`1000` → „1 l", `1500` → „1,5 l"), poniżej w ml.

- `kategoria` musi być jedną z wartości tablicy `kategorie` w tym samym pliku — filtr sklepu
  buduje z niej swoje opcje, więc nowa kategoria nie wymaga zmian w HTML.
- `odmiany_slug` to **lista** (`["monarch", "seyval-blanc"]`), pole opcjonalne. Każdy element musi
  wskazywać istniejący plik `wina/<slug>.html`, bez powtórzeń. Na karcie sklepu każdy element to
  osobny **chip szczepu** linkujący do tej strony (tytuł karty nie jest linkiem). Brak pola albo
  `[]` = karta bez wiersza „Szczep:". Dla kategorii „Soki" wiersz jest ukrywany zawsze, ale sok
  ma `["soki"]`, żeby był widoczny w bloku ofert na `wina/soki.html`. Stary klucz `odmiana_slug`
  (string) jest odrzucany jako „Nieznane pole".
- `zdjecie` to slug z `attached_assets/photos/` **bez** rozszerzenia i bez `-sm`; wariant
  miniatury dokłada kod.
- `zdjecie_sklep` to opcjonalna ścieżka względna do obrazu pod `attached_assets/`, używana
  bezpośrednio na karcie sklepu, np. `butelki/nazwa.jpg`. Dla zgodności panel akceptuje
  także zapis z prefiksem `attached_assets/` lub pojedynczym `/` używanym przez starszy
  panel. Bez tego pola karta korzysta z dotychczasowego wariantu `zdjecie` + `-sm.jpg`.
- **Kolejność tablicy `wina` = kolejność kart w sklepie.** Nie ma pola `kolejnosc` ani
  sortowania w `main.js`; panel zmienia kolejność przyciskami ↑/↓ (zamiana sąsiednich pozycji).
- `dostepne: false` usuwa pozycję ze sklepu, ale **nie** ze strony odmiany — zaindeksowany
  adres ma dalej działać.

## Odporność na błędy w danych

- Brak pliku, zła składnia albo pusta lista → komunikat w miejscu sklepu z linkiem do kontaktu
  plus `console.error`. Nigdy pusta sekcja bez wyjaśnienia.
- Pozycja z nieznaną `kategoria` → pomijana i zgłoszona w `console.warn`. Literówka w danych
  nie może wysypać całego sklepu.

## Edycja

Plik zmienia się **panelem redakcyjnym** (`tools/panel/`, tylko `127.0.0.1`) albo ręcznie
w edytorze tekstu. Po zmianie: commit i wdrożenie — nie ma edycji „na żywo" na serwerze.

Zapis w panelu sprawdza wersję pliku i odrzuca go, gdy ktoś inny zapisał w międzyczasie —
patrz `.ai/standards/backend/edycja-wspolbiezna.md`.

## Why

Cennik zmienia się częściej niż kod i zmienia go osoba nietechniczna. Trzymanie go w jednym
pliku danych sprawia, że zmiana ceny to jedna liczba, a nie sześć miejsc w markupie.
