# Wdrożenie

Aplikacją zarządza `projects_manager` (`/home/vs/repo/ops02/projects_manager`), konfiguracja
projektu: `production_projects/winnicakielnagora.env`.

| | |
|---|---|
| Katalog aplikacji | `/opt/apps/app_winnicakielnagora.pl` |
| Kod (git) | `${APP_DIR}/app` |
| Usługa | `winnicakielnagora`, gunicorn `wsgi:app` na `127.0.0.1:8004` |
| Adres dev | `https://ops02.jdblayer.com/winnicakielnagora.pl/` |
| Strategia nginx | `prefix` — blok doklejany do `moderacja.conf` |

## Rozwiązany problem: dwa unity systemd dla jednej aplikacji

**2026-09-02.** Port 8004 trzymał gunicorn z poprzedniego dnia, należący do unitu
`winnicakielnagora.pl.service` (z `.pl`), podczas gdy `projects_manager` zarządza unitem
`winnicakielnagora.service` (bez `.pl`). Nowy proces nie mógł zająć portu, więc aplikacja
odpowiadała kodem sprzed doby — mimo aktualnych plików na dysku i pustego `__pycache__`.

**Dopóki stary unit nie zostanie wyłączony, wróci to po restarcie maszyny** (`TODO.md` #32):

```bash
sudo systemctl disable --now winnicakielnagora.pl.service
```

Historia diagnostyki poniżej — zostawiona, bo objawy były mylące.

## Stan sprzed naprawy: aplikacja nie wykonywała aktualnego kodu

Sprawdzone na żywo: pod adresem dev pliki są wydawane **z pominięciem Flaska**. Skutki:

- `/.git/config`, `/wsgi.py`, `/cennik.py`, `/TODO.md` → **200** (patrz `TODO.md` #28),
- `/wina/monarch` (ładne adresy) → 404,
- `/tools/panel/api/wczytaj` → 404, więc panel dostaje HTML zamiast danych,
- `/nie-ma-takiej-strony` → domyślna strona Werkzeuga zamiast naszego `404.html`.

Wszystkie zabezpieczenia w `wsgi.py` — lista dozwolonych plików, hasło do panelu, obsługa
404 — **działają dopiero wtedy, gdy ruch przechodzi przez aplikację**. Dopóki nginx serwuje
katalog aliasem, są martwe.

## Co trzeba zrobić

### 1. Sprawdzić blok nginx dla prefiksu

`production_manager.sh` generuje dla `NGINX_STRATEGY=prefix` blok z `proxy_pass`
na `127.0.0.1:8004`. Jeśli w `moderacja.conf` pod `location ^~ /winnicakielnagora.pl/`
jest zamiast tego `alias` albo `root`, ruch nigdy nie trafia do aplikacji — trzeba go
zastąpić blokiem proxy.

Zapasowo, niezależnie od aplikacji, warto zablokować wrażliwe ścieżki na poziomie nginx —
przez `NGINX_LOCATION_EXTRA` albo ręcznie w konfiguracji:

```nginx
location ~ /\.git { deny all; return 404; }
```

### 2. Uzupełnić `winnicakielnagora.env`

Zmienne dla procesu gunicorna przekazuje się przez `EXTRA_SYSTEMD_ENV` (skrypt dzieli je po
spacjach i zamienia na `Environment=` w unicie systemd, więc **żadna wartość nie może zawierać
spacji**).

```bash
EXTRA_SYSTEMD_ENV='PYTHONDONTWRITEBYTECODE=1 CENNIK_SCIEZKA=/opt/apps/app_winnicakielnagora.pl/dane/wina.json WYDARZENIA_SCIEZKA=/opt/apps/app_winnicakielnagora.pl/dane/wydarzenia.json SPRZEDAWCA_SCIEZKA=/opt/apps/app_winnicakielnagora.pl/dane/sprzedawca.json PANEL_UZYTKOWNIK=wlasciciel PANEL_HASLO_HASH=WKLEJ_HASH CONTACT_CAPTCHA_SECRET=WKLEJ_DLUGI_SEKRET CONTACT_SMTP_HOST=smtp.example CONTACT_SMTP_PORT=587 CONTACT_SMTP_USER=WKLEJ_UZYTKOWNIKA CONTACT_SMTP_PASSWORD=WKLEJ_HASLO CONTACT_SMTP_SSL=0 CONTACT_FROM=kontakt@example CONTACT_TO=odbiorca@example'
```

> **Wartości nie mogą zawierać spacji.** Skrypt dzieli `EXTRA_SYSTEMD_ENV` po spacjach, więc
> wartość ze spacją urwie się w połowie, a systemd zaloguje
> `Invalid environment assignment, ignoring: …`. Podstaw prawdziwy hash w miejsce
> `WKLEJ_HASH` — nie zostawiaj żadnego opisowego placeholdera.
>
> Objaw takiej pomyłki: `/zdrowie` pokazuje `"panel_wlaczony": false` i pole `panel_powod`
> z wyjaśnieniem. Panel wtedy **celowo się nie włącza** — obcięty hash nie pasowałby
> do żadnego hasła, więc lepiej, żeby nie udawał sprawnego.

Uwagi:

- **Apostrofy, nie cudzysłowy.** Hash zawiera dwukropek i szesnastkowe znaki, ale plik `.env`
  czyta bash — apostrofy chronią przed niespodziankami przy każdej przyszłej wartości.
- `CENNIK_SCIEZKA` wskazuje **poza** `${APP_DIR}/app`, czyli poza katalog z gitem. Dzięki temu
  wdrożenie nie kasuje cen wpisanych panelem (`TODO.md` #26). Katalog `dane/` trzeba utworzyć
  i nadać prawo zapisu użytkownikowi `winnicakielnagora`:

  ```bash
  sudo mkdir -p /opt/apps/app_winnicakielnagora.pl/dane
  sudo chown winnicakielnagora:www-data /opt/apps/app_winnicakielnagora.pl/dane
  sudo chmod 750 /opt/apps/app_winnicakielnagora.pl/dane
  ```

  Bez prawa zapisu panel wczyta cennik, ale **zapis skończy się błędem 500**. Aplikacja poda
  wtedy w komunikacie ścieżkę, do której nie mogła pisać.

- `WYDARZENIA_SCIEZKA` — to samo dla wydarzeń, ten sam katalog `dane/`. **Bez niej** panel
  zapisuje do `${APP_DIR}/app/data/wydarzenia.json`, czyli do katalogu z gitem: użytkownik
  aplikacji zwykle nie ma tam prawa zapisu, a nawet udany zapis nadpisze kolejny deploy. Przy pierwszym
  starcie aplikacja sama kopiuje tam wersję startową z repozytorium.
  Sprawdzenie: `/zdrowie` → pole `"wydarzenia"` musi wskazywać `…/dane/wydarzenia.json`,
  tak jak `"cennik"` wskazuje `…/dane/wina.json`.

- `SPRZEDAWCA_SCIEZKA` — dane sprzedawcy edytowane w panelu (SPEC-012: nazwa, adres, NIP,
  telefon, numer konta do przelewu), ten sam katalog `dane/`. Plik powstaje sam przy pierwszym
  odczycie (kopia `data/sprzedawca.json`). **Bez tej zmiennej** panel zapisuje do katalogu
  z gitem i kolejne wdrożenie nadpisze dane. Numer konta wpisany w panelu ma pierwszeństwo
  przed `ZAMOWIENIA_NUMER_KONTA` (ta zostaje jako zapas).
- Hash generuje `python3 tools/panel/haslo.py`. **Hasła nie zapisuj nigdzie** — do konfiguracji
  trafia wyłącznie hash.
- Bez `PANEL_UZYTKOWNIK` i `PANEL_HASLO_HASH` panel na produkcji nie istnieje (404). To celowe.
- Formularz kontaktowy wymaga `CONTACT_CAPTCHA_SECRET` (minimum 32 znaki) oraz konfiguracji SMTP:
  `CONTACT_SMTP_HOST`, `CONTACT_SMTP_PORT`, `CONTACT_SMTP_USER`, `CONTACT_SMTP_PASSWORD`,
  `CONTACT_SMTP_SSL`, `CONTACT_FROM` i `CONTACT_TO`. Sekret i hasło nie mogą trafić do repozytorium.
  Wartości SMTP nie mogą zawierać spacji, bo `EXTRA_SYSTEMD_ENV` jest dzielone po spacjach.
- Połączenie SMTP zawsze używa TLS: `CONTACT_SMTP_SSL=1` dla SMTPS, w przeciwnym razie STARTTLS.
  Login jest opcjonalny: puste `CONTACT_SMTP_USER` i `CONTACT_SMTP_PASSWORD` = wysyłka bez
  uwierzytelnienia, np. przez `smtp-relay.gmail.com` z IP
  serwera dopuszczonym w Google Workspace. `CONTACT_FROM` jest nagłówkiem From i nadawcą koperty
  (Return-Path). `CONTACT_SMTP_HELO` — nazwa w EHLO (np. `ops02.londynek.net`); bez niej Python
  bierze nazwę hosta, a relay Google może odrzucić `localhost`. Konfiguracja SMTP pochodzi
  **wyłącznie** ze zmiennych środowiskowych — sekcję „Konfiguracja poczty” w panelu usunięto
  (2026-12-21), a plik `data/smtp-dane.json` nie jest już czytany. Przyczynę nieudanej wysyłki
  aplikacja zapisuje w `/var/log/app_winnicakielnagora.pl/stderr.log` (linie `smtp:`), nie w journalctl.
  Formularz nie zapisuje wiadomości lokalnie; treść trafia wyłącznie do skonfigurowanego odbiorcy.
- **Płatności online Saferpay (SPEC-014)** — opcja „zapłać teraz online” pojawia się w formularzu
  zamówienia dopiero, gdy ustawione są **wszystkie**:
  `SAFERPAY_CUSTOMER_ID` (1–8 cyfr), `SAFERPAY_TERMINAL_ID` (8 cyfr),
  `SAFERPAY_API_UZYTKOWNIK`, `SAFERPAY_API_HASLO` (użytkownik techniczny z Backoffice:
  *Settings > JSON API basic authentication* — **sekret**, nigdy do repo),
  `PLATNOSCI_ADRES_PUBLICZNY=https://winnicakielnagora.pl` (bez `/` na końcu, tylko HTTPS)
  i `ZAMOWIENIA_SCIEZKA=/opt/apps/app_winnicakielnagora.pl/dane/zamowienia`.
  `SAFERPAY_SRODOWISKO=test` (domyślnie) albo `produkcja`. Opcjonalnie `SAFERPAY_METODY`
  i `SAFERPAY_PORTFELE` (np. `BLIK,VISA`) — tylko zawężają domyślne BLIK, Visa, Mastercard,
  Apple Pay, Google Pay.

  Katalog zamówień zawiera **dane osobowe** — aplikacja zakłada go z prawami 700, pliki 600:

  ```bash
  sudo mkdir -p /opt/apps/app_winnicakielnagora.pl/dane/zamowienia
  sudo chown winnicakielnagora:winnicakielnagora /opt/apps/app_winnicakielnagora.pl/dane/zamowienia
  sudo chmod 700 /opt/apps/app_winnicakielnagora.pl/dane/zamowienia
  ```

  Retencja: 5 lat od końca roku zamówienia, potem usunięcie ręczne (nazwy plików zaczynają się
  od daty: `WKG-RRMMDD-…json`). Podkatalog `.blokady/` z pustymi plikami `*.lock` można czyścić
  razem z zamówieniami.

  **Warunek startu:** `https://winnicakielnagora.pl/` musi prowadzić do aplikacji w korzeniu
  domeny (bez przedrostka `SCRIPT_NAME`), z ważnym certyfikatem, a
  `/api/platnosc/powiadomienie` musi być osiągalne z internetu bez logowania — wywołuje je
  serwer Saferpay. Zwroty robi Właściciel ręcznie w Backoffice Saferpay.

> **`restart` nie wystarczy po zmianie `.env`.** `production_manager.sh` przepisuje unit
> systemd (a więc linie `Environment=`) wyłącznie w `setup` i `update`. Samo
> `systemctl restart` albo `production_manager.sh restart` uruchomi proces ze **starym**
> zestawem zmiennych. Po każdej zmianie `EXTRA_SYSTEMD_ENV` uruchom `update`.

### 2a. Katalog na zdjęcia wgrywane z panelu (SPEC-009)

Panel zapisuje zdjęcia do `attached_assets/uploads/`. Na produkcji ma to być **dowiązanie**
do katalogu poza gitem — tak jak cennik, żeby wdrożenie nie kasowało wgranych plików:

```bash
sudo mkdir -p /opt/apps/app_winnicakielnagora.pl/dane/uploads
sudo chown winnicakielnagora:www-data /opt/apps/app_winnicakielnagora.pl/dane/uploads
sudo chmod 750 /opt/apps/app_winnicakielnagora.pl/dane/uploads
sudo -u winnicakielnagora ln -s /opt/apps/app_winnicakielnagora.pl/dane/uploads \
  /opt/apps/app_winnicakielnagora.pl/app/attached_assets/uploads
```

Do sprawdzenia przy pierwszym wdrożeniu (nie da się tego ustalić z repozytorium):

- **Czy `production_manager.sh update` usuwa nieśledzone pliki** (`git clean`, świeży klon).
  Jeśli tak, dowiązanie znika przy każdym wdrożeniu — trzeba je odtwarzać w kroku `update`.
  Pliki w `dane/uploads` są bezpieczne w obu przypadkach.
- **nginx: `client_max_body_size 16m;`** w bloku `location ^~ /winnicakielnagora.pl/`.
  Domyślny limit nginx to 1 MB — większe zdjęcie dostanie 413 od nginx, zanim trafi do aplikacji.
- **Pillow w środowisku aplikacji** — `python -c "import PIL"` interpreterem, którym startuje
  gunicorn. Bez Pillow panel pokaże „Wgrywanie wymaga biblioteki Pillow na serwerze”.

Sprawdzenie bez logowania na serwer: `/zdrowie` → pole `"uploads"` musi wskazywać
`/opt/apps/app_winnicakielnagora.pl/dane/uploads`. Ścieżka w `app/attached_assets/uploads`
oznacza zwykły katalog zamiast dowiązania, a `"brak katalogu: …"` — że nic jeszcze nie założono.

Potem: wgraj w panelu małe zdjęcie → plik jest w `dane/uploads/`, a adres
`…/winnicakielnagora.pl/attached_assets/uploads/<nazwa>.jpg` go zwraca.

### 2b. Katalog na zdjęcia pokoi — karuzela w `#noclegi` (SPEC-010)

Ten sam układ co `uploads`: dowiązanie do katalogu poza gitem.

```bash
sudo mkdir -p /opt/apps/app_winnicakielnagora.pl/dane/pokoje
sudo chown winnicakielnagora:www-data /opt/apps/app_winnicakielnagora.pl/dane/pokoje
sudo chmod 750 /opt/apps/app_winnicakielnagora.pl/dane/pokoje
sudo -u winnicakielnagora ln -s /opt/apps/app_winnicakielnagora.pl/dane/pokoje \
  /opt/apps/app_winnicakielnagora.pl/app/attached_assets/pokoje
```

Bez tego katalogu panel nie pokaże „pokoje” na liście „Przenieś do” (przenosi tylko do
istniejących katalogów). Sprawdzenie: `/zdrowie` → `"pokoje"` wskazuje `…/dane/pokoje`;
`/data/pokoje.json` pokazuje pary oraz listy `bez_miniatury` / `bez_pelnego`.

### 3. Uruchomić usługę

```bash
cd /home/vs/repo/ops02/projects_manager
sudo ./production_manager.sh setup winnicakielnagora     # pierwsze uruchomienie
sudo ./production_manager.sh update winnicakielnagora    # kolejne wdrożenia
sudo ./production_manager.sh restart winnicakielnagora
sudo ./production_manager.sh status winnicakielnagora
sudo ./production_manager.sh logs winnicakielnagora 200
```

Projekt nie ma kroku budowania — `BUILD_CMD` ma zostać zakomentowany.

Przed pierwszym uruchomieniem formularza trzeba potwierdzić, że domena jest dostępna przez HTTPS,
ustawić limity żądań dla `/api/contact` w reverse proxy oraz wykonać test z małą wiadomością.
Sam test wyboru ikony jest tylko miękkim utrudnieniem dla botów - nie zastępuje limitowania ruchu
ani zewnętrznego CAPTCHA.

### 4. Sprawdzić, czy działa TEN kod

Najszybszy test — punkt kontrolny `/zdrowie` zwraca skrót z `wsgi.py` i `cennik.py`:

```bash
curl -s https://ops02.jdblayer.com/winnicakielnagora.pl/zdrowie
python3 -c "import hashlib,pathlib; print(hashlib.sha256(b''.join(pathlib.Path(p).read_bytes() for p in ('wsgi.py','cennik.py'))).hexdigest()[:12])"
```

Te dwie wartości muszą być identyczne. Jeśli `/zdrowie` zwraca 404 albo stronę HTML,
**proces nie wykonuje tego kodu** — patrz „Gdy `/zdrowie` nie odpowiada" niżej.

Odpowiedź mówi też, czy panel jest włączony (`panel_wlaczony`) i skąd czytany jest cennik.

Jeśli `panel_wlaczony` jest `false`, a `cennik` wskazuje na `…/app/data/wina.json`, znaczy to,
że **zmienne z `EXTRA_SYSTEMD_ENV` nie doszły do procesu**. Kolejność sprawdzania:

```bash
grep EXTRA_SYSTEMD_ENV production_projects/winnicakielnagora.env   # czy w ogole sa
systemctl show winnicakielnagora -p Environment                     # czy trafily do unitu
sudo ./production_manager.sh update winnicakielnagora               # przepisuje unit i restartuje
```

`/tools/panel/…` zwraca wtedy **404, nie 401** — to celowe: bez konfiguracji panel nie istnieje
i nie zdradza, że cokolwiek pod tym adresem jest.

### 5. Sprawdzić po wdrożeniu

```bash
B=https://ops02.jdblayer.com/winnicakielnagora.pl
curl -s -o /dev/null -w "%{http_code}\n" $B/            # 200
curl -s -o /dev/null -w "%{http_code}\n" $B/wina/monarch # 200 (ładne adresy)
curl -s -o /dev/null -w "%{http_code}\n" $B/nie-ma       # 404 (nasza strona błędu)
curl -s -o /dev/null -w "%{http_code}\n" $B/wsgi.py      # 404
curl -s -o /dev/null -w "%{http_code}\n" $B/.git/config  # 404
curl -s -o /dev/null -w "%{http_code}\n" $B/tools/panel/api/wczytaj  # 401
```

Ostatnie żądanie ma zwrócić **401**, a nie 404 — 404 znaczy, że zmienne panelu nie doszły
do procesu.

## Kompresja i cache

Aplikacja **sama** gzipuje odpowiedzi tekstowe (`wsgi.py` → `kompresuj`) i ustawia
`Cache-Control` zależnie od rozszerzenia. Nie wymaga to niczego po stronie nginx.

Jeśli chcesz przenieść kompresję na nginx (mniej CPU w Pythonie), dopisz w bloku `http {}`
w `nginx.conf` — **nie** w bloku `location` tego projektu, bo tamten bywa regenerowany:

```nginx
gzip_types text/css text/javascript application/javascript application/json image/svg+xml text/plain application/xml;
gzip_vary on;
gzip_min_length 1024;
```

Aplikacja wykryje istniejące `Content-Encoding` i nie skompresuje po raz drugi.

Sprawdzenie:

```bash
curl -sI -H 'Accept-Encoding: gzip' $B/assets/css/style.css | grep -i "content-encoding\|cache-control\|vary"
```

## Podścieżka

Nginx przekazuje pełny adres razem z prefiksem, a `SET_SCRIPT_NAME` (domyślnie `1`) ustawia
`SCRIPT_NAME=/winnicakielnagora.pl` w unicie — gunicorn sam obcina prefiks i Flask widzi
ścieżki od korzenia.

Gdyby ta droga zawiodła, `wsgi.py` ma warstwę `ObetnijPrzedrostek`: ustaw
`SCIEZKA_BAZOWA=winnicakielnagora.pl` w `EXTRA_SYSTEMD_ENV`, a przedrostek zostanie obcięty
w aplikacji. Obie drogi da się włączyć naraz — warstwa nic nie zrobi, jeśli prefiks już
został obcięty.

## Czego wdrożenie nie dotyka

- `dane/wina.json` — żywy cennik, poza katalogiem z gitem (patrz wyżej).
- `data/wina.json` w repozytorium — **wersja startowa**, kopiowana tylko wtedy, gdy pliku
  roboczego jeszcze nie ma.
- `docs/` i zrzuty z `audit/` — nie są w repozytorium (`.gitignore`).

## Gdy `/zdrowie` nie odpowiada albo znacznik się nie zgadza

Objaw z 2026-09-02: `wsgi.py` na dysku serwera był **bajt w bajt identyczny** z repozytorium,
usługa `winnicakielnagora` działała, a mimo to `/wsgi.py` zwracało 200 z nagłówkiem
`content-disposition` (czyli Flaskowym `send_file`), `/wina/monarch` dawało 404 Werkzeuga,
a `/data/wina.json` przychodziło z `cache-control: no-cache` zamiast naszego `no-store`.

To znaczy, że żądania obsługuje **inny proces niż nasz** albo nasz proces trzyma starszy kod.
Do sprawdzenia, w tej kolejności:

> **Uwaga przy odpytywaniu gunicorna wprost.** Unit ustawia `SCRIPT_NAME=/winnicakielnagora.pl`,
> a gunicorn **odrzuca** każde żądanie, którego ścieżka nie zaczyna się od tego przedrostka —
> zwraca wtedy „Configuration problem: Request path … does not start with SCRIPT_NAME". To nie
> jest usterka aplikacji. Odpytując port 8004 bezpośrednio, **zawsze dopisuj prefiks**.

```bash
# 1. z jakiego katalogu i czym startuje usluga (+ czy dostala zmienne panelu)
systemctl show winnicakielnagora -p WorkingDirectory -p ExecStart -p Environment

# 2. czy gunicorn na 8004 odpowiada poprawnie Z POMINIECIEM nginx
#    UWAGA: z prefiksem, patrz ramka wyzej
P=http://127.0.0.1:8004/winnicakielnagora.pl
curl -s $P/zdrowie                                            # znacznik kodu
curl -s -o /dev/null -w "%{http_code}\n" $P/wsgi.py          # ma byc 404
curl -s -o /dev/null -w "%{http_code}\n" $P/.git/config      # ma byc 404

# 3. dokad nginx kieruje ten prefiks — proxy_pass czy alias/root?
grep -n -B2 -A14 "winnicakielnagora" /etc/nginx/sites-available/moderacja.conf

# 4. stary bytecode albo druga kopia kodu
ls -la /opt/apps/app_winnicakielnagora.pl/app/__pycache__
find /opt/apps/app_winnicakielnagora.pl -maxdepth 2 -name "wsgi.py"
```

Interpretacja:

- **Punkt 2 działa poprawnie, a przez nginx nie** → nginx nie kieruje ruchu do naszej usługi;
  w bloku prefiksu jest `alias`/`root` zamiast `proxy_pass`, albo prefiks przejmuje wcześniejszy
  blok innej aplikacji z `moderacja.conf`.
- **Punkt 2 też zwraca 200 dla `/wsgi.py`** → proces trzyma stary kod. Patrz niżej.
- **Znajdzie się druga kopia `wsgi.py`** (np. w `${APP_DIR}` obok `${APP_DIR}/app`) → gunicorn
  importuje tamtą; `WorkingDirectory` musi wskazywać katalog z repozytorium.

### Osierocony proces trzymający port 8004

Objaw: plik na dysku jest aktualny, `__pycache__` usunięty, `systemctl status` pokazuje
„active (running)", a mimo to aplikacja zachowuje się jak sprzed kilku wdrożeń.

**To się wydarzyło 2026-09-02.** Port trzymały procesy z poprzedniego dnia:

```
LISTEN 127.0.0.1:8004  users:(("python",pid=964),("python",pid=958),("python",pid=957),("python",pid=666))
    666  Tue Sep  1 15:17:33  ...--bind 127.0.0.1:8004 wsgi:app            <- stary, trzyma port
 218135  Wed Sep  2 22:21:41  ...--bind 127.0.0.1:8004 --timeout 300 wsgi:app   <- nowy, bez portu
```

Rozpoznaje się to po **czasie startu** i po linii poleceń: unit dodaje `--timeout 300`,
więc proces bez tego argumentu pochodzi sprzed zmiany konfiguracji.

Przyczyna: **stary gunicorn nadal zajmuje port 8004**. Nowa usługa nie może się podpiąć,
kończy się błędem „Address already in use" i wpada w pętlę restartów — `status` złapany
zaraz po starcie zdąży jeszcze pokazać „running".

```bash
# kto naprawde trzyma port
sudo ss -ltnp | grep 8004
ps -eo pid,lstart,cmd | grep -i "[g]unicorn"     # zwroc uwage na czas startu procesu

# czy usluga sie nie restartuje w kolko
sudo systemctl status winnicakielnagora --no-pager
sudo journalctl -u winnicakielnagora -n 50 --no-pager | grep -i "address already in use\|Traceback\|error"
```

Naprawa — najpierw ustal, czy stary proces nie należy do innego unitu, bo wtedy systemd
wskrzesi go natychmiast:

```bash
cat /proc/666/cgroup                    # nazwa unitu albo brak przynaleznosci
ps -o pid,ppid,lstart,cmd -p 666
```

Jeśli to sierota (`ppid=1`, cgroup bez unitu aplikacji):

```bash
sudo systemctl stop winnicakielnagora
sudo kill 666                           # master; workery zgina razem z nim
sleep 2 && sudo ss -ltnp | grep 8004    # ma byc pusto
sudo systemctl start winnicakielnagora
curl -s http://127.0.0.1:8004/winnicakielnagora.pl/zdrowie
```

Jeśli `cgroup` wskaże **inny unit** — to on uruchamia tę aplikację równolegle i trzeba go
wyłączyć (`sudo systemctl disable --now <unit>`), inaczej problem wróci po restarcie maszyny.
Stare procesy wystartowały o tej samej sekundzie co kilkanaście innych aplikacji, co wygląda
na wspólny start przy bootowaniu — warto sprawdzić, czy nie ma drugiego mechanizmu
uruchamiania (stary unit, `@reboot` w cronie, supervisor).

Jeśli w logu jest `Traceback` zamiast błędu portu — aplikacja nie startuje z innego powodu
i trzeba przeczytać wyjątek.

### Stary bytecode — znany, konkretny przypadek

Plik `__pycache__/wsgi.cpython-311.pyc` był przez pomyłkę **śledzony w repozytorium** od
pierwszych commitów aż do `09178bc`. Serwery, które pobrały kod wcześniej, dostały skompilowaną
starą wersję modułu razem ze źródłem.

```bash
sudo rm -rf /opt/apps/app_winnicakielnagora.pl/app/__pycache__
sudo systemctl restart winnicakielnagora
curl -s http://127.0.0.1:8004/winnicakielnagora.pl/zdrowie
```

Żeby to nie wróciło, warto dopisać do `EXTRA_SYSTEMD_ENV`:

```
PYTHONDONTWRITEBYTECODE=1
```

Wtedy proces w ogóle nie tworzy `__pycache__`, kosztem paru milisekund przy starcie.
