# TODO — może w przyszłości

Sprawy związane ze sprzedażą online albo świadomie zawieszone. Nie są w `TODO.md`, bo
nie planujemy ich teraz — wróci tu Właściciel, gdy zdecyduje, że sklep rusza, albo gdy
odblokuje się dana infrastruktura. Zamknięte pozycje są w `TODONE.md`.

Ostatnia aktualizacja: **2026-09-07**.

## Sklep i koszyk

### 7. Płatności online i wysyłka — etap 3

Stan od 2026-12-03 (SPEC-011): koszyk kończy się **zamówieniem e-mailem z odbiorem osobistym**
(gotówka przy odbiorze / przelew przed odbiorem), bez `alert()`, koszyk zapamiętany w
`localStorage`. Operator płatności, kurier, zapis zamówień i stany magazynowe to **etap 3**
— plan w `TODO-sklep.md` (sekcja „Etap 3”).

### 9 (reszta). Dane do faktury — ZAMKNIĘTE 2026-12-03

NIP i nazwa sprzedawcy od Właściciela (`odpowiedzi-sklep-etap0.md`) są w `zamowienia.py`
(`SPRZEDAWCA_*`) i w szkicu regulaminu. Formę prawną uzupełni prawnik.

### 34. Cennik z produkcji nie wraca do repozytorium — niski priorytet

Panel działa i Właściciel zapisuje zmiany wyłącznie na serwerze (2026-09-02:
`seyval-blanc-2022` → `seyval-blanc-2023`). Wersja startowa w `data/wina.json` rozjeżdża się
z produkcją — tak jak przewiduje wariant A z #26 (`TODONE.md`).

Zgranie produkcji do repozytorium:

```bash
scp ops02:/opt/apps/app_winnicakielnagora.pl/dane/wina.json data/wina.json
```

Właściciel uznał to za mało istotne (2026-09-03). Notatka na przyszłość: jedyną kopią
produkcyjnego cennika jest `wina.json.bak` obok oryginału, więc skasowanie katalogu `dane/`
zabiera i cennik, i kopię. Zadanie w `production_tasks.json` kopiujące plik raz na dobę
rozwiązałoby sprawę.

### 38. Włączenie sprzedaży — procedura po SPEC-011

Nieaktualna instrukcja „zdejmij `hidden` w `index.html`” zastąpiona 2026-12-03. Koszyk i
formularz zamówienia są na `sklep.html`; włączenie to checklista startu w SPEC-011 (sekcja 8):
regulamin i polityka po przeglądzie prawnika, `ZAMOWIENIA_NUMER_KONTA`, zamówienie testowe,
`sprzedaz_online` na pozycjach w panelu, `KOSZYK_WLACZONY = true`. Opis flag:
`.ai/GUARDRAILS.md` → „Architectural boundaries” #6.

## Zawieszone / czeka na decyzję infrastrukturalną

### 8. `dist/public` — build, którego nie ma

- **Gdzie**: `wsgi.py` → `STATIC_CANDIDATES`
- **Stan**: kod preferuje `dist/public`, ale wdrożenie nie ma kroku budowania, więc na produkcji
  serwowany jest katalog repo. Gałąź `dist/public` jest martwa.
- **Pytanie**: dodajemy build, czy usuwamy tę gałąź z `wsgi.py`?
- **Sprawdzone 2026-12-02**: bez zmian — `wsgi.py:19-20` nadal wybiera `dist/public`,
  katalogu `dist/` nie ma. Rekomendacja: usunąć gałąź — przypadkowo utworzony `dist/`
  po cichu przełączyłby katalog serwowany (`STATIC_ROOT`) i wyłączył resztę strony.
