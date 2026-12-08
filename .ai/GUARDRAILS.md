# GUARDRAILS

> Nienaruszalne reguły projektu. Obowiązują każdego — człowieka i agenta AI.
>
> Ten plik nie opisuje struktury projektu (to `AGENTS.md`) ani wzorców kodu
> (to `.ai/standards/`). Tu są **granice, których się nie przekracza**.

## Absolute prohibitions

### STOP — immediate revert

Naruszenie = natychmiastowy revert, bez dyskusji.

1. **NEVER** commit secrets (klucze API, hasła, tokeny) do repozytorium — zmienne środowiskowe
   albo menedżer sekretów. Dziś projekt nie ma ani jednego sekretu i tak ma zostać.
2. **NEVER** wstawiaj do repo danych osobowych (maile, telefony, nazwiska klientów) — witryna
   jest w całości publiczna, każdy plik w repo trafia na produkcję.
3. **NEVER** edytuj `assets/css/style.css` — to zbudowany artefakt Tailwinda bez źródeł w repo.
   Ręczna edycja jest nie do odtworzenia i nie do przeglądu (plik ma jedną linię).

> Projekt nie ma bazy ani lokalnego magazynu zgłoszeń. Formularz kontaktowy wysyła dane wyłącznie
> do skonfigurowanego odbiorcy SMTP; nie loguj treści, danych kontaktowych ani sekretów.
> Jedyny wyjątek to zamówienia opłacane online (SPEC-014) — pliki w `ZAMOWIENIA_SCIEZKA`
> **poza repo**; dane Saferpay (`SAFERPAY_*`) wyłącznie w zmiennych środowiskowych.

### BLOCK — do not merge without fix

Naruszenie = poprawa przed scaleniem.

1. **NEVER** dodawaj zmiennej CSS tylko do jednego motywu — każda nowa zmienna musi trafić do
   `classic` **i** `dark` w `themeStyles` (`assets/js/main.js`; zmiana: kst, 2026-09-18 —
   motywy `modern`, `rustic`, `light` usunięte, zostały tylko 2). `setTheme` ustawia
   style inline i ich nie czyści, więc brak zmiennej w jednym motywie zostawia po przełączeniu
   wartość z poprzedniego. Patrz `.ai/standards/frontend/theming.md`.
2. **NEVER** koduj kolorów na sztywno w `assets/css/custom.css` — zawsze `hsl(var(--nazwa))`,
   inaczej element wypada z systemu motywów.
3. **NEVER** zapisuj ceny netto, ceny sprzed rabatu ani kwoty rabatu jako osobnej danej —
   jedyną zapisaną ceną jest `cena_brutto` w `data/wina.json`, reszta jest **wyliczana**
   w `assets/js/main.js`. Patrz `.ai/standards/content/wina-json.md`.
4. **NEVER** wpisuj produktu na stałe w `index.html` ani w kod JS — nowe wino, sok, cena
   i dostępność to wyłącznie wpis w `data/wina.json`.
5. **NEVER** przeformatowuj `index.html` przy okazji innej zmiany — jeden plik jest jedyną kopią
   treści witryny, a duży diff jest nie do przejrzenia.
6. **NEVER** dodawaj zależności (Python, npm, CDN) bez zgody Właściciela — brak zależności jest
   tu decyzją, nie zaniedbaniem.
7. **NEVER** udostępniaj panelu redakcyjnego bez hasła. Na produkcji panel włącza się
   **wyłącznie** wtedy, gdy ustawione są `PANEL_UZYTKOWNIK` i `PANEL_HASLO_HASH`; bez nich każde
   `/tools/panel/…` musi zwracać 404, a nie 401 — brak konfiguracji nie może odsłonić zapisu
   do pliku. Sprawdza to `tools/test-panel-auth.py`.
8. **NEVER** zapisuj hasła ani jego hasha w repozytorium — wyłącznie zmienne środowiskowe.
   Hash generuje `python3 tools/panel/haslo.py`.
9. **NEVER** dokładaj do `PLIKI_PANELU` w `wsgi.py` niczego poza `panel.html`, `panel.css`
   i `panel.js`. `serwer.py`, `haslo.py` i README panelu nie mogą być dostępne przez HTTP,
   nawet po zalogowaniu. Wewnętrzne strony dla Właściciela (dziś `pytania-sklep.html`)
   idą do osobnego zbioru `STRONY_ZA_HASLEM` — leżą w korzeniu repo, **nie** są
   w `PLIKI_PUBLICZNE` i są osiągalne wyłącznie jako `/tools/panel/<plik>` za tym samym
   hasłem (2026-12-02). Pilnują tego `tools/test-panel-auth.py` i `tools/test-routing.py`.
10. **NEVER** przyjmuj ceny od klienta. Zamówienie (`/api/zamowienie`) niesie z przeglądarki
   tylko `id` i `ilosc`; cenę, rabat, VAT i sumę `zamowienia.py` liczy z żywego `wina.json`
   (SPEC-011). Pilnuje tego `tools/test-zamowienie.py`.

## Decision priorities

Gdy wartości są w konflikcie, rozstrzyga ta kolejność:

1. **Poprawność treści publicznej** — to strona firmowa; błędna cena, nieistniejąca odmiana albo
   martwy link są kosztowniejsze niż brzydki kod.
2. **Stabilność wyglądu we wszystkich trzech motywach** — złamany motyw widzi każdy odwiedzający.
3. **Czytelność diffu w `index.html`** — jedyna kontrola jakości, jaką ma tu recenzent.
4. **Brak nowych zależności** — projekt utrzymuje się sam dzięki temu, że nic nie wymaga budowania.
5. **Elegancja kodu** — ostatnia, nie pierwsza.

## Architectural boundaries

1. `data/wina.json` → **JEDYNE** źródło prawdy o asortymencie i cenach. `index.html` nie zawiera
   kart produktów; `assets/js/produkty.js` buduje ich HTML, `assets/js/main.js` wstawia go
   do strony — żaden z nich nie definiuje danych.
2. `assets/css/custom.css` → **NIGDY** nie duplikuje klas z bundla Tailwinda; dopisuje tylko to,
   czego w bundlu nie ma.
3. `wsgi.py` → poza panelem redakcyjnym nie dostaje logiki zapisu na dysk. Cienkie trasy
   `/api/contact*`, `/api/zamowienie*` i `/api/platnosc/*` są dozwolone, ale walidacja, ceny,
   wysyłka i płatności mieszkają w `kontakt.py` / `zamowienia.py` / `platnosci.py` / `saferpay.py`.
   Wiadomości i zamówienia płatne przy odbiorze nie są zapisywane. Zapis na dysk mają tylko
   panel oraz **`zamowienia_zapis.py`** — wyłącznie zamówienia z płatnością online, wyłącznie
   w `ZAMOWIENIA_SCIEZKA` poza katalogiem serwowanym (decyzja Właściciela D1, 2026-12-08, SPEC-014).
4. `tools/` → skrypty uruchamiane ręcznie (optymalizacja zdjęć, testy, lokalny panel).
   **NIGDY** nie mogą być importowane przez `wsgi.py` — kod wspólny z produkcją mieszka
   w `cennik.py` w katalogu głównym. Z `tools/` serwer produkcyjny oddaje wyłącznie trzy pliki
   interfejsu panelu, i to za hasłem.
5. `attached_assets/` i `assets/` → jedyne miejsca na grafiki; ścieżki zawsze względne.
6. **Sklep: zamówienia z odbiorem osobistym** (SPEC-011, etap 1; wcześniej tryb „Cennik" —
   SPEC-006). Sterują tym:
   - `SKLEP_WLACZONY = true` (`assets/js/main.js`) → `sklep.html` („Nasze wina”) renderuje
     cennik: `renderSklep()` + `initFilters()`.
   - `KOSZYK_WLACZONY` (`main.js`) → `initKoszyk()` na **każdej stronie z `#cart-button`**
     (SPEC-013): panel koszyka wstawiany z szablonu `htmlPaneluKoszyka()` w `main.js`,
     potem `initCart()` + `initZamowienie()` i zdjęcie `hidden`. **Włączone 2026-12-03**
     (decyzja: Wojtek) przed resztą checklisty startu — sprzedaż faktycznie rusza dopiero,
     gdy w panelu pozycja dostanie `sprzedaz_online`.
   - `sprzedaz_online: true` na pozycji w `data/wina.json` (panel) → tylko taka karta dostaje
     „Dodaj” i cenę netto. Pozostałe pozycje wyglądają jak w cenniku.
   - **Dostęp testowy** (2026-12-08): `KOSZYK_TYLKO_TEST = true` (`main.js`) +
     `ZAMOWIENIA_TYLKO_TEST = True` (`zamowienia.py`) → koszyk, „Dodaj” i `POST /api/zamowienie`
     działają tylko w przeglądarce z ciasteczkiem sesyjnym `winnica-koszyk-test=test`, ustawianym
     przez wejście na `?koszyk=test` (`?koszyk=koniec` usuwa). Bez ciasteczka serwer zwraca 403.
     To ukrycie przed startem, **nie** uwierzytelnienie. Oba przełączniki zmieniaj **razem** —
     pilnuje tego `tools/test-routing.py`. `/api/platnosc/*` celowo poza blokadą (powiadomienie
     Saferpay nie ma ciasteczek).

   Koszyk na `index.html` zostaje ukryty (markup nietknięty). **NIGDY** nie usuwaj kodu koszyka
   ani nie „porządkuj" go bez decyzji Właściciela. Płatności online — SPEC-014 (Saferpay); kurier to etap 3
   (`TODO-sklep.md`).

## Consistency rules

1. Dodajesz zmienną CSS → **ZAWSZE** do obu motywów (`classic`, `dark`) w `themeStyles`.
2. Zmieniasz cenę → **ZAWSZE** tylko `cena_brutto` w `data/wina.json`. Netto, kwota rabatu
   i cena sprzed rabatu są wyliczane; nie zapisuj ich nigdzie.
3. Dodajesz pozycję do `data/wina.json` → **ZAWSZE** unikalne `id`, `kategoria` z listy
   `kategorie` w tym samym pliku; opcjonalna lista `odmiany_slug` musi wskazywać istniejące pliki `wina/<slug>.html`.
4. Dodajesz kategorię → **ZAWSZE** do tablicy `kategorie`; filtr w sklepie buduje z niej swoje
   opcje, więc nic nie trzeba zmieniać w HTML.
5. Dodajesz odmianę → **ZAWSZE** kartę w `odmiany-winogron.html` **i** strona `wina/<slug>.html`
   **i** wpis w `sitemap.xml`. Odmiana bez własnej strony jest niewidoczna dla wyszukiwarek.
6. Dodajesz sekcję z `id` → **ZAWSZE** pozycja w nawigacji desktopowej i mobilnej
   (`data-scroll="id-sekcji"`), jeśli ma być osiągalna z menu.
7. Dodajesz zachowanie w JS → **ZAWSZE** jako `initX()` zarejestrowane w `DOMContentLoaded`.
8. Dodajesz ikonę → **ZAWSZE** jako `<symbol id="icon-…">` w ukrytym `<svg>` na początku `<body>`,
   używana przez `<use href="#icon-…">`.

## Allowed exceptions

1. ~~`alert()` w `initCart`~~ — usunięte w SPEC-011 (2026-12-03); koszyk i kontakt używają
   komunikatów inline. Nie wprowadzaj `alert()`/`confirm()` w nowym kodzie.
2. **Koszyk w `localStorage`** (`winnica-koszyk`, same `id` + ilość; SPEC-011, P1) — wyłącznik
   `KOSZYK_TRWALY` w `main.js`. Ceny zawsze świeże z cennika, nigdy z zapisu.
3. **Panel redakcyjny zapisuje pliki** — lokalnie bez logowania (nasłuch tylko na `127.0.0.1`),
   na produkcji za HTTP Basic Auth. Obok zapisu zamówień online (wyjątek #4) to jedyne miejsce
   w projekcie, które cokolwiek zapisuje na dysk.
4. **Zapis zamówień opłacanych online** (SPEC-014, D1, 2026-12-08) — `zamowienia_zapis.py`,
   jeden plik JSON na zamówienie w `ZAMOWIENIA_SCIEZKA` (poza katalogiem wdrożenia i poza
   `KATALOGI_PUBLICZNE`; lokalnie `data/zamowienia/` w `.gitignore`). Zapis atomowy pod `flock`,
   prawa 600 / katalog 700. Pliki zawierają dane osobowe: **NIGDY** do repo, **NIGDY** przez HTTP,
   retencja 5 lat od końca roku, potem usuwane ręcznie (D7). Zamówienia płatne przy odbiorze
   nadal nie są zapisywane.

## Definition of "done"

Zmiana jest gotowa dopiero, gdy:

- [ ] Strona otwarta lokalnie (`python3 -m http.server 5000`) pokazuje zmianę tak, jak zaplanowano
- [ ] Sekcja obejrzana we **wszystkich trzech motywach** (`classic`, `modern`, `rustic`)
- [ ] Konsola przeglądarki bez błędów
- [ ] Przy zmianach w sklepie: filtry (kategoria, zakres cen, „tylko promocje") i koszyk
      (dodanie, +/−, podsumowanie netto / VAT / razem) działają
- [ ] Diff dotyczy wyłącznie fragmentu, którego dotyczyło zadanie
- [ ] W odpowiedzi napisane, co sprawdzono i czego sprawdzić się nie dało
- [ ] Nowa reguła, która wyszła w trakcie pracy, trafiła do `.ai/standards/` (`/sync-standards`)
      albo do tego pliku; nowy znany brak — do `TODO.md`
- [ ] Spec (jeśli istnieje) ma zaktualizowaną sekcję `## Implementation Checklist`
- [ ] Przechodzą wszystkie zestawy testów:
      `node tools/test-produkty.js` (ceny i render karty),
      `python3 tools/test-routing.py` (routing i pliki publiczne),
      `python3 tools/test-panel-auth.py` (dostęp do panelu na produkcji),
      `python3 tools/test-cennik-sciezka.py` (ścieżka żywego cennika),
      `python3 tools/test-contact.py` (walidacja formularza i wyzwania),
      `python3 tools/test-uploads.py` (wgrywanie i usuwanie zdjęć w `uploads/`),
      `python3 tools/test-zamowienie.py` (zamówienia, ceny z cennika),
      `python3 tools/test-platnosci.py` (płatności online, Saferpay jako atrapa)

> Nie ma lintera ani type-checkera. Testy pokrywają logikę, ale wygląd sprawdza wyłącznie
> podgląd w przeglądarce.

## Architectural decisions

### Brak kroku budowania

- **Wybór**: Tailwind leży w repo jako gotowy, zminifikowany `assets/css/style.css`; nie ma
  `package.json`, `tailwind.config` ani źródeł.
- **Dlaczego**: witryna ma się utrzymywać latami bez łańcucha narzędzi — nic nie może się
  „zepsuć przy buildzie", bo buildu nie ma.
- **Konsekwencja**: klasa Tailwinda spoza bundla nie zadziała i nie da się jej dobudować.
  Nowe style piszemy w `custom.css`. Nie proponuj przywracania builda jako „porządków" —
  to zadanie **L** i decyzja Właściciela.

### Dane produktów w pliku JSON, nie w HTML i nie w bazie

- **Wybór**: asortyment i ceny żyją w `data/wina.json`; `main.js` pobiera go przez `fetch`
  i renderuje karty sklepu. Decyzja Właściciela z 2026-09-02, zastępuje wcześniejszy zapis
  o danych zaszytych w `index.html`.
- **Dlaczego**: cennik zmienia się częściej niż kod, a wcześniej jedna zmiana ceny wymagała
  poprawienia sześciu miejsc w markupie — i już raz się rozjechały. Baza wymagałaby backendu,
  którego projekt nie ma.
- **Konsekwencja**: `index.html` nie zawiera kart produktów. Jedyną zapisaną ceną jest
  `cena_brutto`; netto i rabat są wyliczane. Sklep wymaga serwera HTTP — otwarcie
  `index.html` przez `file://` zablokuje `fetch`. Treść sklepu nie jest widoczna dla robotów,
  dlatego każda odmiana ma własną statyczną stronę `wina/<slug>.html`.

### Panel redakcyjny lokalnie i na produkcji, zawsze za hasłem na produkcji

- **Wybór**: `data/wina.json` edytuje panel o dwóch wejściach:
  - **lokalnie** — `python3 tools/panel/serwer.py`, nasłuch tylko na `127.0.0.1`, bez hasła;
  - **na produkcji** — `/tools/panel/panel.html` obsługiwane przez `wsgi.py`, za HTTP Basic
    Auth, włączane zmiennymi `PANEL_UZYTKOWNIK` i `PANEL_HASLO_HASH`.

  Walidacja, zapis atomowy i kopia `.bak` są wspólne — mieszkają w `cennik.py` w katalogu
  głównym, żeby obie drogi zachowywały się identycznie.
- **Dlaczego**: Właściciel chce zmieniać wina i ceny bez dostępu do własnego komputera
  (decyzja z 2026-09-02). Wcześniejszy zapis zabraniał panelu na produkcji w ogóle.
- **Konsekwencja i ryzyko** — to nie jest zmiana bez kosztu:
  - produkcyjny serwer **przestał być tylko-do-odczytu**; zapisuje `data/wina.json`;
  - Basic Auth przesyła hasło przy każdym żądaniu, więc panel **wolno wystawiać wyłącznie
    przez HTTPS**;
  - żywy cennik mieszka poza katalogiem wdrożenia (`CENNIK_SCIEZKA`), a `data/wina.json`
    w repozytorium jest **wersją startową**, nie produkcyjną. Zmiany zrobione panelem na
    produkcji nie są w gicie — to świadomy koszt, nie usterka (`TODO.md` #26).

### Motywy: dwa zamiast pięciu

- **Wybór**: dwa zestawy motywów (`classic`, `dark`), usunięto (`modern`, `rustic`, `light`).
  Decyzja: kst, 2026-09-18 — nikt się w przełączanie motywów nie bawi.
- **Dlaczego**: mniej kodu do utrzymania, mniej zmiennych CSS do sprawdzania w każdym plikcie,
  czystsze UI — menu stylu widzi tylko 2 pozycje zamiast 5.

### Front-end bez frameworka i bez modułów, w dwóch plikach

- **Wybór**: ES6, `defer`, bez `import`/`export` i bez bundlera. Dokładnie **dwa** pliki JS:
  - `assets/js/produkty.js` — biblioteka: wyliczenia cen i render karty produktu. Definiuje
    jeden globalny obiekt `Produkty`, **nie rejestruje żadnych zdarzeń i nie dotyka DOM-u**.
    Jej wczytanie niczego nie uruchamia.
  - `assets/js/main.js` — całe zachowanie strony: funkcje `initX()` spinane w `DOMContentLoaded`.
    Ładowany **po** `produkty.js`.
- **Dlaczego dwa, a nie jeden**: panel redakcyjny (`tools/panel/`) pokazuje podgląd karty
  produktu i musi używać dokładnie tego samego kodu, co sklep — inaczej podgląd zacznie kłamać.
  `main.js` nie da się w panelu wczytać, bo jego `DOMContentLoaded` odpaliłby nawigację, motywy
  i koszyk, których w panelu nie ma. Alternatywa — skopiowanie funkcji do panelu — gwarantuje
  rozjazd, czyli dokładnie to, przed czym podgląd ma chronić.
- **Konsekwencja**: kolejne pliki JS wolno dokładać, jeśli mają jasno wydzieloną rolę, ale
  każdy musi należeć do jednej z dwóch kategorii:
  - **biblioteka** — definiuje globalny obiekt, zero zdarzeń i zero DOM-u przy wczytaniu,
    dzięki czemu da się jej użyć poza stroną (np. w panelu);
  - **zachowanie strony** — funkcje `initX()` spięte w `DOMContentLoaded` w `main.js`.

  Biblioteki ładują się **przed** `main.js`. Nie wprowadzamy `import`/`export`, bundlera ani
  biblioteki UI — to nadal wymaga decyzji Właściciela.
- **Status**: zatwierdzone przez Właściciela 2026-09-02.

### Koszyk: zamówienie e-mailem, bez płatności online (SPEC-011, 2026-12-03)

- **Wybór**: koszyk kończy się formularzem zamówienia z odbiorem osobistym; zamówienie to dwa
  maile (winnica + klient) przez SMTP formularza kontaktowego. Płatność: gotówka przy odbiorze
  albo przelew przed odbiorem.
- **Dlaczego**: Właściciel odłożył kuriera i operatora płatności na ostatnią fazę; etap 1 nie
  dokłada zależności ani zapisu na dysk.
- **Konsekwencja**: zamówienie żyje tylko w poczcie (utrata maila = utrata zamówienia).
- **Status**: nadal obowiązuje dla płatności przy odbiorze i przelewu; płatność online
  uzupełnia ją decyzja poniżej (SPEC-014).

### Płatności online przez Saferpay Payment Page (SPEC-014, 2026-12-08)

- **Wybór**: dodatkowa metoda „Zapłać teraz online” — przekierowanie na stronę płatności
  Saferpay (JSON API 1.55, PLN; BLIK, Visa, Mastercard, Apple Pay, Google Pay). Pieniądze
  pobierane od razu (Capture po autoryzacji, D2); zwroty ręcznie w Backoffice Saferpay.
  Klient JSON API napisany na `urllib.request` — **bez nowej zależności**.
- **Dlaczego**: winnica ma umowę na terminal wirtualny Saferpay; Payment Page trzyma dane kart
  poza naszą stroną (najmniejszy zakres PCI DSS) i jedną integracją obsługuje BLIK, karty
  i portfele. Decyzje D1–D8 Właściciela z 2026-12-08.
- **Konsekwencja**:
  - serwer zapisuje zamówienia online na dysk (wyjątek #4) — bez tego Token Saferpay nie ma
    z czym się powiązać, bo powiadomienie Saferpay nie niesie danych ani podpisu;
  - wynik płatności **zawsze** potwierdza serwer zapytaniem `PaymentPage/Assert`; ani powrót
    przeglądarki, ani samo wywołanie powiadomienia nie są dowodem zapłaty;
  - powrót i powiadomienie muszą dać **jedną** płatność i **jeden** komplet maili (blokada
    pliku zamówienia + status) — pilnuje `tools/test-platnosci.py`;
  - kwota idzie wyłącznie z cennika na serwerze (BLOCK #10) i jest porównywana z kwotą z Assert;
  - sekrety `SAFERPAY_*` tylko w env (STOP #1); bez nich opcja online jest niewidoczna, a reszta
    sklepu działa jak wcześniej;
  - start wymaga domeny `https://winnicakielnagora.pl/` podpiętej w korzeniu aplikacji.
