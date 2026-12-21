# Sklep internetowy — odpowiedzi, runda 3 (przed startem sprzedaży)

Trzy źródła: wiadomość z 2026-12-03 (tabela niżej), eksport z formularza `pytania-sklep.html`
z tego samego dnia i drugi eksport z 2026-12-21 (na końcu pliku). **Gdy się różnią, obowiązuje
najnowszy eksport; punkt bez odpowiedzi w nowszym eksporcie nie unieważnia starszej.**

| # | Pytanie | Odpowiedź (dosłownie) | Znaczenie dla planu |
|---|---|---|---|
| 1 | Czy koszyk ma pamiętać produkty po zamknięciu strony? (P1) | „Tak” | `localStorage["winnica-koszyk"]` zostaje — P1 potwierdzone |
| 2 | Gdzie ma być widoczna ikona koszyka? (P2) | „tak jak jest na stronie `sklep.html`, koszyk może być widoczny na każdej z podstron” | **Zmiana względem P2:** ikona i panel koszyka na wszystkich stronach witryny, działające jak na `sklep.html` — nowe zadanie |
| 3 | Stawka VAT i dane soku w cenniku | „sok jest OK” | Dane soku na produkcji uznane za poprawne |
| 4 | Numer konta do przelewu | „jeżeli brak wpisu w panelu — tylko gotówka” | Obecne zachowanie (SPEC-012) potwierdzone — P3 zamknięte |
| 5 | Regulamin i polityka — przegląd prawnika | „brak stron wzorcowych — `/regulamin.html` oraz `/polityka-prywatnosci.html`. Linki ze stopki nie działają” | Strony są dziś celowo niedostępne (404 do przeglądu prawnika), a linki w stopkach to nieaktywne przyciski — do decyzji: publikacja szkiców |
| 6 | Zamówienie testowe i termin startu | „TODO” | Bez terminu — zostaje w planie |

## Eksport z formularza (3.12.2026) — obowiązuje

| # | Odpowiedź | Zmiana względem wiadomości |
|---|---|---|
| 1 | Tak, niech koszyk pamięta produkty. | bez zmian |
| 2 | Na wszystkich stronach witryny. | bez zmian (wdrożone w SPEC-013) |
| 3 | Ustawię stawkę VAT i poprawię dane soku sam(a) w panelu. | **zmiana:** wcześniej „sok jest OK” — dane soku i stawka VAT do sprawdzenia przez Właściciela w panelu |
| 4 | Wpiszę numer konta w panelu. | **doprecyzowanie:** Właściciel wpisze numer; do tego czasu tylko gotówka |
| 5 | Szkice są u prawnika — spodziewany termin: **5.12.2026**. Forma prawna: — | **nowe:** termin przeglądu prawnika; forma prawna nadal nieznana |
| 6 | Zrobię je sam(a). Termin startu: — | **doprecyzowanie:** zamówienie testowe robi Właściciel; termin startu nieustalony |

## Eksport z formularza (21.12.2026) — obowiązuje

| # | Odpowiedź | Zmiana względem eksportu z 3.12 |
|---|---|---|
| 1 | Tak, niech koszyk pamięta produkty. | bez zmian |
| 2 | Na wszystkich stronach witryny. | bez zmian (SPEC-013) |
| 3 | Ustawię stawkę VAT i poprawię dane soku sam(a) w panelu. | bez zmian |
| 4 | Na start wystarczy gotówka przy odbiorze. | **zmiana:** wcześniej „Wpiszę numer konta w panelu” — numeru konta na start nie będzie, przelewu w formularzu brak (zachowanie kodu bez zmian: puste pole = brak opcji przelewu) |
| 5 | brak odpowiedzi; forma prawna: — | brak aktualizacji — termin prawnika 5.12.2026 minął bez potwierdzenia; stan przeglądu nieznany |
| 6 | brak odpowiedzi; termin startu: — | brak aktualizacji — obowiązuje „zamówienie testowe robię sam”; dostęp testowy zdjęty 2026-12-09 (827ee8c), więc start zależy już tylko od „Sprzedaż online” przy soku w panelu |
