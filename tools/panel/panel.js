/**
 * Panel redakcyjny cennika. Działa wyłącznie z tools/panel/serwer.py na 127.0.0.1.
 *
 * Podgląd karty renderuje Produkty.renderProductCard() z assets/js/produkty.js —
 * tym samym kodem, co sklep. Dzięki temu podgląd nie może się rozjechać z witryną.
 * Bez alert()/confirm(): blokują automatyzację przeglądarki (.ai/GUARDRAILS.md).
 */
const qs = (sel) => document.querySelector(sel);
const qsa = (sel) => Array.from(document.querySelectorAll(sel));

const POLA_LICZBOWE = ["rocznik", "alkohol", "pojemnosc_ml", "cena_brutto", "rabat_procent"];
const POLA_OPCJONALNE = ["rocznik", "alkohol"];

let cennik = null;
// Niezmutowana migawka cennika z ostatniego wczytania/udanego zapisu — do wykrycia
// konfliktu (patrz zapisz()). `cennik` jest mutowany w miejscu przy kazdej edycji,
// wiec bez osobnej kopii nie ma z czym porownac "co bylo, zanim ktos inny zapisal".
let cennikBazowy = null;
let wersjaCennika = null;
let zdjecia = [];
let odmiany = [];
let wybrany = null; // indeks edytowanej pozycji
let zmienione = false;
let galeriaStan = { katalogi: [], pliki: [] };
let galeriaKatalog = "";
let galeriaZaznaczone = new Set();
// Wgrywanie (SPEC-009): katalog pod attached_assets/ i limit — te same co w galeria.py.
const KATALOG_UPLOADS = "uploads";
const MAX_WGRYWANIE = 15 * 1024 * 1024;

// Wydarzenia to drugi, niezalezny plik danych — wlasny stan i wlasny zapis.
let wydarzenia = [];
let wydarzeniaBazowe = null; // migawka jak cennikBazowy, patrz komentarz wyzej
let wersjaWydarzen = null;
let wybraneWydarzenie = null; // indeks edytowanego wpisu
let zmienioneWydarzenia = false;

// Galeria dla zdarzeń — niezalezny stan
let galeriaWydarzeniaStan = { katalogi: [], pliki: [] };
let galeriaWydarzeniaStan_katalog = "";
let galeriaWydarzeniaStan_zaznaczone = new Set();
let galeriaWydarzeniaStan_strona = 0;
const GALERIA_Wydarzenia_NA_STRONE = 16;

// O nas galeria — trzeci niezalezny plik danych
let oNasGaleria = null;
let oNasGaleriaBase = null;
let wersjaONasGaleria = null;
let zmienioneONasGaleria = false;

// --- komunikaty -----------------------------------------------------------

function pokazKomunikat(tresc, rodzaj = "") {
  const el = qs("#komunikat");
  el.className = `komunikat ${rodzaj}`.trim();
  el.innerHTML = tresc;
  el.hidden = false;
}

function ukryjKomunikat() {
  qs("#komunikat").hidden = true;
}

// --- Toast na dole strony --- (dostępny dla wszystkich sekcji)
function pokazToast(tresc, typ = "info", czasTrwania = 5000) {
  const container = qs("#toast-container");
  const toast = document.createElement("div");
  toast.className = `toast ${typ}`;
  toast.innerHTML = `
    <span class="toast-text">${Produkty.escape(tresc)}</span>
    <button type="button" class="toast-close" aria-label="Zamknij">×</button>
  `;

  const closeBtn = toast.querySelector(".toast-close");
  const usunToast = () => {
    toast.style.animation = "toast-fade-out 0.3s ease";
    setTimeout(() => toast.remove(), 300);
  };

  closeBtn.addEventListener("click", usunToast);
  container.appendChild(toast);

  if (czasTrwania > 0) {
    setTimeout(usunToast, czasTrwania);
  }
}

/** Jeden wskaznik na caly panel: przyciski zapisu naleza do sekcji, ale ostrzezenie
 *  „masz niezapisana prace" ma byc widoczne niezaleznie od tego, ktora sekcje widac. */
function odswiezWskaznikZmian() {
  const cos = zmienione || zmienioneWydarzenia;
  qs("#stan-zmian").textContent = cos ? "● niezapisane zmiany" : "";
}

function oznaczZmiane(stan = true) {
  zmienione = stan;
  odswiezWskaznikZmian();
}

function oznaczZmianeWydarzen(stan = true) {
  zmienioneWydarzenia = stan;
  odswiezWskaznikZmian();
}

// --- wczytanie ------------------------------------------------------------

async function wczytaj() {
  try {
    const odp = await fetch("api/wczytaj");
    const dane = await odp.json();
    if (!odp.ok) throw new Error(dane.komunikat || `HTTP ${odp.status}`);
    cennik = dane.cennik;
    cennikBazowy = JSON.parse(JSON.stringify(cennik));
    wersjaCennika = dane.wersja;
    zdjecia = dane.zdjecia;
    odmiany = dane.odmiany;
    qs("#sciezka").textContent = dane.sciezka;
    if (odmiany.length === 0) {
      pokazKomunikat("Nie znaleziono żadnej strony odmiany w katalogu <code>wina/</code>. " +
        "Pozycji nie da się zapisać, dopóki nie ma do czego linkować.", "ostrzezenie");
    }
    renderWszystko();
  } catch (blad) {
    // Najczestszy przypadek: zamiast JSON-a przyszedl HTML, czyli pod adresem api/
    // nie ma trasy i odpowiedzial serwer plikow albo strona bledu.
    const zamiastJson = /Unexpected token|not valid JSON|<!doctype/i.test(blad.message);
    const lokalnie = ["localhost", "127.0.0.1"].includes(location.hostname);
    let rada;
    if (!zamiastJson) {
      rada = "";
    } else if (lokalnie) {
      rada =
        "<br>Wygląda na to, że otworzyłeś panel przez zwykły serwer plików. Uruchom " +
        "<code>python3 tools/panel/serwer.py</code> i wejdź na <code>http://127.0.0.1:8765</code>.";
    } else {
      rada =
        `<br>Adres <code>${location.pathname.replace(/panel\.html$/, "api/wczytaj")}</code> ` +
        "zwrócił stronę HTML zamiast danych, czyli aplikacja nie obsłużyła tej trasy. " +
        "Sprawdź, czy serwer uruchamia aktualne <code>wsgi.py</code> i czy został przeładowany " +
        "po ostatnim wdrożeniu. Panel na produkcji <strong>nie potrzebuje</strong> " +
        "<code>tools/panel/serwer.py</code> — API jest w <code>wsgi.py</code>.";
    }
    pokazKomunikat(`Nie udało się wczytać cennika: ${Produkty.escape(blad.message)}${rada}`, "blad");
  }
}

// --- lista pozycji --------------------------------------------------------

function renderLista() {
  const lista = qs("#lista");
  const wina = cennik.wina;
  qs("#licznik").textContent = wina.length ? `(${wina.length})` : "";
  qs("#pusto").hidden = wina.length > 0;

  lista.innerHTML = wina
    .map((wino, i) => {
      const ceny = Produkty.policzCeny(wino, cennik.stawka_vat);
      const znacznik = wino.dostepne === false
        ? '<span class="kropka niedostepna">○ niedostępne</span>'
        : '<span class="kropka dostepna">● dostępne</span>';
      const promo = ceny.promocja
        ? `<span class="kropka promocja">-${wino.rabat_procent}%</span>`
        : `<span class="kropka promocja promocja--brak"></span>`;
      return `
        <li data-indeks="${i}" class="${i === wybrany ? "wybrana" : ""}">
          <span class="kolejnosc">
            <button type="button" class="przycisk-kolejnosc" data-przesun="-1" title="Wyżej w sklepie" aria-label="Przesuń wyżej"${i === 0 ? " disabled" : ""}>↑</button>
            <button type="button" class="przycisk-kolejnosc" data-przesun="1" title="Niżej w sklepie" aria-label="Przesuń niżej"${i === wina.length - 1 ? " disabled" : ""}>↓</button>
          </span>
          <span class="nazwa">${Produkty.escape(wino.nazwa || "(bez nazwy)")}</span>
          <span class="meta id">${Produkty.escape(wino.id || "—")}</span>
          <span class="meta kategoria">${Produkty.escape(wino.kategoria || "—")}</span>
          <span class="meta rocznik">${Produkty.escape(wino.rocznik || "—")}</span>
          <span class="meta cena">${Produkty.formatujCene(ceny.brutto)}</span>
          ${promo}
          ${znacznik}
        </li>`;
    })
    .join("");
}

function renderKategorie() {
  qs("#lista-kategorii").innerHTML = (cennik.kategorie || [])
    .map(
      (nazwa) => `<li>${Produkty.escape(nazwa)}
        <button type="button" data-kategoria="${Produkty.escape(nazwa)}" title="Usuń">×</button></li>`
    )
    .join("");
}

function renderRodzaje() {
  qs("#lista-rodzajow").innerHTML = (cennik.rodzaje || [])
    .map(
      (nazwa) => `<li>${Produkty.escape(nazwa)}
        <button type="button" data-rodzaj="${Produkty.escape(nazwa)}" title="Usuń">×</button></li>`
    )
    .join("");
}

function renderWszystko() {
  renderLista();
  renderKategorie();
  renderRodzaje();
  if (wybrany !== null) renderFormularz();
}

// --- formularz ------------------------------------------------------------

function opcje(wartosci, wybrana) {
  return ['<option value="">— wybierz —</option>']
    .concat(
      wartosci.map(
        (w) => `<option value="${Produkty.escape(w)}"${w === wybrana ? " selected" : ""}>${Produkty.escape(w)}</option>`
      )
    )
    .join("");
}

function renderFormularz() {
  const wino = cennik.wina[wybrany];
  qs("#sekcja-formularza").hidden = false;
  qs("#tytul-formularza").textContent = wino.nazwa || "Nowa pozycja";

  const f = qs("#formularz");
  const wybraneOdmiany = Array.isArray(wino.odmiany_slug) ? wino.odmiany_slug : [];
  qs("#odmiany-lista").innerHTML = odmiany
    .map((slug) => `<label><input type="checkbox" name="odmiany_slug" value="${Produkty.escape(slug)}"${wybraneOdmiany.includes(slug) ? " checked" : ""}> ${Produkty.escape(Produkty.humanizujSlug(slug))}</label>`)
    .join("");
  f.elements.kategoria.innerHTML = opcje(cennik.kategorie || [], wino.kategoria);
  f.elements.rodzaj.innerHTML = opcje(cennik.rodzaje || [], wino.rodzaj);
  f.elements.zdjecie.innerHTML = opcje(zdjecia, wino.zdjecie);

  ["nazwa", "id", "opis", ...POLA_LICZBOWE].forEach((pole) => {
    const wartosc = wino[pole];
    f.elements[pole].value = wartosc === undefined || wartosc === null ? "" : wartosc;
  });
  f.elements.zdjecie_sklep.value = wino.zdjecie_sklep || "";
  f.elements.dostepne.checked = wino.dostepne !== false;
  // SPEC-011: w JSON-ie stawka to ułamek (0.05), w formularzu procent (5).
  const domyslna = Math.round(Number(cennik.stawka_vat ?? 0) * 10000) / 100;
  f.elements.stawka_vat.placeholder = `${domyslna} (domyślna)`;
  qs("#stawka-domyslna").textContent = String(domyslna);
  f.elements.stawka_vat.value = wino.stawka_vat === undefined || wino.stawka_vat === null
    ? "" : String(Math.round(Number(wino.stawka_vat) * 10000) / 100);
  f.elements.sprzedaz_online.checked = wino.sprzedaz_online === true;

  renderPodglad();
}

function renderPodglad() {
  const wino = cennik.wina[wybrany];
  qs("#podglad-karty").innerHTML = Produkty.renderProductCard(wino, cennik.stawka_vat, {
    przyciskKoszyka: false,
    linkOdmiany: false,
    bazaZdjec: "../../attached_assets/photos/",
  });
  aktualizujOpisKarty();
}

/**
 * Pokazuje „więcej" na opisie, gdy tekst realnie nie mieści się w 3 liniach — kopia
 * aktualizujOpisyKart() z assets/js/main.js. Panel nie ładuje main.js (ma własny
 * panel.js), więc bez tego przycisk zawsze zostawałby ukryty w podglądzie.
 */
function aktualizujOpisKarty() {
  qsa(".opis-karta").forEach((p) => {
    p.classList.remove("opis-karta--obcieta", "opis-karta--rozwinieta");
    p.classList.add("opis-karta--rozwinieta");
    const pelna = p.scrollHeight;
    p.classList.remove("opis-karta--rozwinieta");
    const obcieta = p.clientHeight;
    if (pelna > obcieta + 1) p.classList.add("opis-karta--obcieta");
  });
}

/** Przepisuje formularz do modelu. Puste pola opcjonalne znikają z JSON-a. */
function zbierzFormularz() {
  const f = qs("#formularz");
  const wino = cennik.wina[wybrany];

  ["nazwa", "id", "opis", "kategoria", "zdjecie"].forEach((pole) => {
    wino[pole] = f.elements[pole].value.trim();
  });
  wino.odmiany_slug = qsa("#odmiany-lista input:checked").map((c) => c.value);
  POLA_LICZBOWE.forEach((pole) => {
    const surowa = f.elements[pole].value.trim();
    if (surowa === "" && POLA_OPCJONALNE.includes(pole)) delete wino[pole];
    else wino[pole] = surowa === "" ? 0 : Number(surowa);
  });
  const rodzaj = f.elements.rodzaj.value.trim();
  if (rodzaj) wino.rodzaj = rodzaj;
  else delete wino.rodzaj;
  const zdjecieSklep = f.elements.zdjecie_sklep.value.trim();
  if (zdjecieSklep) wino.zdjecie_sklep = zdjecieSklep;
  else delete wino.zdjecie_sklep;
  wino.dostepne = f.elements.dostepne.checked;
  // Puste pole stawki / odznaczona sprzedaż = brak klucza (stawka cennika / brak sprzedaży).
  const stawka = f.elements.stawka_vat.value.trim();
  if (stawka === "") delete wino.stawka_vat;
  else wino.stawka_vat = Math.round(Number(stawka) * 100) / 10000;
  if (f.elements.sprzedaz_online.checked) wino.sprzedaz_online = true;
  else delete wino.sprzedaz_online;
}

// --- walidacja w przeglądarce (serwer i tak sprawdza jeszcze raz) ---------

function bledyPozycji(wino, indeks) {
  const bledy = [];
  const dodaj = (pole, komunikat) => bledy.push({ pole, komunikat });

  if (!/^[a-z0-9-]+$/.test(wino.id || "")) dodaj("id", "Małe litery, cyfry i myślnik");
  else if (cennik.wina.some((inne, i) => i !== indeks && inne.id === wino.id))
    dodaj("id", "Ten identyfikator już występuje");
  if (!wino.nazwa) dodaj("nazwa", "Pole wymagane");
  if (!wino.opis) dodaj("opis", "Pole wymagane");
  if (!(cennik.kategorie || []).includes(wino.kategoria)) dodaj("kategoria", "Wybierz kategorię");
  if (wino.rodzaj && !(cennik.rodzaje || []).includes(wino.rodzaj))
    dodaj("rodzaj", "Nieznany rodzaj");
  if (!zdjecia.includes(wino.zdjecie)) dodaj("zdjecie", "Wybierz zdjęcie");
  if (!(wino.cena_brutto > 0)) dodaj("cena_brutto", "Cena musi być większa od zera");
  else if (Math.round(wino.cena_brutto * 100) / 100 !== wino.cena_brutto)
    dodaj("cena_brutto", "Najwyżej dwa miejsca po przecinku");
  if (!(wino.rabat_procent >= 0 && wino.rabat_procent <= 99))
    dodaj("rabat_procent", "Rabat od 0 do 99");
  if (!(wino.pojemnosc_ml > 0)) dodaj("pojemnosc_ml", "Podaj pojemność");
  if ("stawka_vat" in wino && !(wino.stawka_vat >= 0 && wino.stawka_vat < 1))
    dodaj("stawka_vat", "Stawka VAT od 0 do 99,99%");
  return bledy;
}

function pokazBledyPola(bledy) {
  qsa("#formularz label, #formularz .pole-grupa").forEach((label) => {
    label.classList.remove("niepoprawne");
    label.querySelector(".blad-pola")?.remove();
  });
  bledy.forEach(({ pole, komunikat }) => {
    const kontrolka = qs("#formularz").elements[pole];
    const label = kontrolka?.closest?.("label") || qs(`#formularz [data-pole="${pole}"]`);
    if (!label) return;
    label.classList.add("niepoprawne");
    const info = document.createElement("span");
    info.className = "blad-pola";
    info.textContent = komunikat;
    label.appendChild(info);
  });
}

// --- zapis ----------------------------------------------------------------

async function zapisz() {
  const wszystkie = cennik.wina.flatMap((wino, i) =>
    bledyPozycji(wino, i).map((b) => ({ ...b, indeks: i, nazwa: wino.nazwa }))
  );
  if (wszystkie.length > 0) {
    pokazKomunikat(
      "Nie zapisano — popraw błędy:<ul>" +
        wszystkie
          .map((b) => `<li>${Produkty.escape(b.nazwa || `pozycja ${b.indeks + 1}`)}: ${Produkty.escape(b.komunikat)} (${b.pole})</li>`)
          .join("") +
        "</ul>",
      "blad"
    );
    if (wybrany !== null) pokazBledyPola(bledyPozycji(cennik.wina[wybrany], wybrany));
    return;
  }

  qs("#zapisz").disabled = true;
  try {
    const odp = await fetch("api/zapisz", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ wersja: wersjaCennika, bazowe_dane: cennikBazowy, dane: cennik }),
    });
    const wynik = await odp.json();
    if (!odp.ok) {
      if (wynik.konflikt) {
        // Ktos inny zapisal ten plik pomiedzy naszym wczytaniem a naszym zapisem —
        // zapis serwera odrzucil, dysk nie zostal dotkniety (patrz cennik.zapisz_bezpiecznie).
        const roznice = Array.isArray(wynik.roznice) ? wynik.roznice : [];
        const lista = roznice.length
          ? `<ul>${roznice.map((r) => `<li>${Produkty.escape(r)}</li>`).join("")}</ul>`
          : "";
        pokazKomunikat(
          `${Produkty.escape(wynik.komunikat)}${lista}<br>` +
            `Kliknij „Odrzuć zmiany”, żeby wczytać najnowszą wersję, a potem wprowadź ` +
            `swoją zmianę ponownie.`,
          "ostrzezenie"
        );
        return;
      }
      // Walidacja odsyla `bledy`, awaria zapisu — `komunikat`. Bez tej drugiej galezi
      // blad uprawnien do pliku pokazywal sie jako pusta lista.
      const lista = (wynik.bledy || [])
        .map((b) => `<li>${b.pozycja === null ? "cały plik" : `pozycja ${b.pozycja + 1}`}: ${Produkty.escape(b.komunikat)}</li>`)
        .join("");
      const tresc = lista
        ? `Serwer odrzucił zapis:<ul>${lista}</ul>`
        : `Nie udało się zapisać (HTTP ${odp.status}): ${Produkty.escape(wynik.komunikat || "serwer nie podał powodu")}`;
      pokazKomunikat(tresc, "blad");
      return;
    }
    oznaczZmiane(false);
    wersjaCennika = wynik.wersja;
    cennikBazowy = JSON.parse(JSON.stringify(cennik));
    // Na produkcji cennik zyje poza katalogiem wdrozenia, wiec zmiana dziala od razu
    // i nie wymaga commita. Lokalnie zapisuje sie plik z repozytorium.
    const lokalnie = ["localhost", "127.0.0.1"].includes(location.hostname);
    const skutek = lokalnie
      ? "Zmiana jest na razie tylko na Twoim dysku — żeby trafiła na stronę, zrób commit i wdrożenie."
      : "Zmiana jest już widoczna na stronie. Kopia w repozytorium się nie zmienia — to wersja startowa.";
    pokazKomunikat(
      `✓ Zapisano ${wynik.pozycji} pozycji.<br>${skutek}<br>` +
        `<span class="podpowiedz">Poprzednia wersja: <code>${Produkty.escape(wynik.kopia)}</code></span>`,
      "sukces"
    );
  } catch (blad) {
    pokazKomunikat(`Nie udało się zapisać: ${blad.message}`, "blad");
  } finally {
    qs("#zapisz").disabled = false;
  }
}

// --- propozycja identyfikatora -------------------------------------------

const ZNAKI = { ą: "a", ć: "c", ę: "e", ł: "l", ń: "n", ó: "o", ś: "s", ź: "z", ż: "z" };

function proponujId(nazwa, rocznik) {
  const podstawa = (nazwa || "")
    .toLowerCase()
    .replace(/[ąćęłńóśźż]/g, (z) => ZNAKI[z])
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  const zRocznikiem = rocznik ? `${podstawa}-${rocznik}` : podstawa;
  let kandydat = zRocznikiem || "pozycja";
  let n = 2;
  while (cennik.wina.some((w, i) => i !== wybrany && w.id === kandydat)) {
    kandydat = `${zRocznikiem}-${n++}`;
  }
  return kandydat;
}

// --- zdarzenia ------------------------------------------------------------

/** Sklep renderuje pozycje w kolejności tablicy `wina` — zamiana miejsc to cała „kolejność". */
function przesunPozycje(indeks, krok) {
  const wina = cennik.wina;
  const cel = indeks + krok;
  if (cel < 0 || cel >= wina.length) return;
  [wina[indeks], wina[cel]] = [wina[cel], wina[indeks]];
  // Edytowana pozycja zostaje ta sama, zmienia się tylko jej indeks.
  if (wybrany === indeks) wybrany = cel;
  else if (wybrany === cel) wybrany = indeks;
  oznaczZmiane();
  renderLista();
}

qs("#lista").addEventListener("click", (e) => {
  const li = e.target.closest("li[data-indeks]");
  if (!li) return;
  const przesun = e.target.closest("[data-przesun]");
  if (przesun) {
    przesunPozycje(Number(li.dataset.indeks), Number(przesun.dataset.przesun));
    return;
  }
  wybrany = Number(li.dataset.indeks);
  renderLista();
  renderFormularz();
  ukryjKomunikat();
});

qs("#dodaj").addEventListener("click", () => {
  cennik.wina.push({
    id: "", nazwa: "", odmiany_slug: [], kategoria: cennik.kategorie?.[0] || "",
    pojemnosc_ml: 750, cena_brutto: 0, rabat_procent: 0, dostepne: true,
    opis: "", zdjecie: "",
  });
  wybrany = cennik.wina.length - 1;
  oznaczZmiane();
  renderLista();
  renderFormularz();
});

qs("#usun").addEventListener("click", () => {
  if (wybrany === null) return;
  const [usuniete] = cennik.wina.splice(wybrany, 1);
  wybrany = null;
  qs("#sekcja-formularza").hidden = true;
  oznaczZmiane();
  renderLista();
  pokazKomunikat(`Usunięto „${Produkty.escape(usuniete.nazwa || "pozycję")}”. Zmiana zostanie utrwalona po zapisie.`, "ostrzezenie");
});

qs("#formularz").addEventListener("input", (e) => {
  if (wybrany === null) return;
  const f = qs("#formularz");

  // Identyfikator proponujemy tylko dopóki użytkownik go sam nie tknął.
  if (e.target.name === "nazwa" && !f.elements.id.dataset.reczny) {
    f.elements.id.value = proponujId(f.elements.nazwa.value, f.elements.rocznik.value);
  }
  if (e.target.name === "id") f.elements.id.dataset.reczny = "1";

  zbierzFormularz();
  oznaczZmiane();
  renderPodglad();
  renderLista();
  pokazBledyPola(bledyPozycji(cennik.wina[wybrany], wybrany));

  // Zdjęcia z członem "-osoby-" pokazują rozpoznawalne osoby, a zgody na wizerunek
  // nie są jeszcze potwierdzone (TODO.md #14).
  if (e.target.name === "zdjecie" && e.target.value.includes("-osoby-")) {
    pokazKomunikat(
      "Na tym zdjęciu są rozpoznawalne osoby, a zgody na wizerunek nie są jeszcze potwierdzone. " +
        "Wybierz kadr bez osób albo najpierw potwierdź zgodę.",
      "ostrzezenie"
    );
  }
});

qs("#dodaj-kategorie").addEventListener("click", () => {
  const pole = qs("#nowa-kategoria");
  const nazwa = pole.value.trim();
  if (!nazwa) return;
  if ((cennik.kategorie || []).includes(nazwa)) {
    pokazKomunikat(`Kategoria „${Produkty.escape(nazwa)}” już istnieje.`, "ostrzezenie");
    return;
  }
  cennik.kategorie = [...(cennik.kategorie || []), nazwa];
  pole.value = "";
  oznaczZmiane();
  renderKategorie();
  if (wybrany !== null) renderFormularz();
  pokazKomunikat(`Kategoria „${Produkty.escape(nazwa)}” pojawi się w filtrze sklepu po zapisie.`, "ostrzezenie");
});

qs("#lista-kategorii").addEventListener("click", (e) => {
  const nazwa = e.target.dataset?.kategoria;
  if (!nazwa) return;
  const uzywana = cennik.wina.filter((w) => w.kategoria === nazwa).length;
  if (uzywana > 0) {
    pokazKomunikat(`Nie można usunąć — kategorii „${Produkty.escape(nazwa)}” używa ${uzywana} pozycji.`, "blad");
    return;
  }
  cennik.kategorie = cennik.kategorie.filter((k) => k !== nazwa);
  oznaczZmiane();
  renderKategorie();
  if (wybrany !== null) renderFormularz();
});

qs("#dodaj-rodzaj").addEventListener("click", () => {
  const pole = qs("#nowy-rodzaj");
  const nazwa = pole.value.trim();
  if (!nazwa) return;
  if ((cennik.rodzaje || []).includes(nazwa)) {
    pokazKomunikat(`Rodzaj „${Produkty.escape(nazwa)}” już istnieje.`, "ostrzezenie");
    return;
  }
  cennik.rodzaje = [...(cennik.rodzaje || []), nazwa];
  pole.value = "";
  oznaczZmiane();
  renderRodzaje();
  if (wybrany !== null) renderFormularz();
  pokazKomunikat(`Rodzaj „${Produkty.escape(nazwa)}” pojawi się w formularzu pozycji po zapisie.`, "ostrzezenie");
});

// --- konfiguracja poczty (SMTP) ---------------------------------------------
// Dane logowania nie wracaja z serwera nigdy — tylko status "skonfigurowano/brak".
// Kazdy zapis nadpisuje poprzednie dane w calosci (patrz kontakt.zapisz_smtp_dane).

async function wczytajStatusSmtp() {
  const status = qs("#smtp-status");
  try {
    const odp = await fetch("api/smtp-wczytaj");
    const dane = await odp.json();
    status.textContent = dane.skonfigurowano ? "skonfigurowano ✓" : "brak danych logowania";
  } catch (_) {
    status.textContent = "nie udało się sprawdzić";
  }
}

qs("#zapisz-smtp").addEventListener("click", async () => {
  const formularz = qs("#formularz-smtp");
  const user = formularz.elements.smtp_user.value.trim();
  const password = formularz.elements.smtp_password.value;
  if (!user || !password) {
    pokazKomunikat("Podaj adres e-mail i hasło aplikacji przed zapisem.", "blad");
    return;
  }
  const przycisk = qs("#zapisz-smtp");
  przycisk.disabled = true;
  try {
    const odp = await fetch("api/smtp-zapisz", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user, password }),
    });
    const wynik = await odp.json();
    if (!odp.ok || !wynik.ok) {
      pokazKomunikat(
        `Nie udało się zapisać danych logowania: ${Produkty.escape(wynik.komunikat || "serwer nie podał powodu")}`,
        "blad"
      );
      return;
    }
    formularz.reset();
    await wczytajStatusSmtp();
    pokazKomunikat("✓ Zapisano dane logowania SMTP.", "sukces");
  } catch (blad) {
    pokazKomunikat(`Nie udało się zapisać danych logowania: ${Produkty.escape(blad.message)}`, "blad");
  } finally {
    przycisk.disabled = false;
  }
});

qs("#lista-rodzajow").addEventListener("click", (e) => {
  const nazwa = e.target.dataset?.rodzaj;
  if (!nazwa) return;
  const uzywany = cennik.wina.filter((w) => w.rodzaj === nazwa).length;
  if (uzywany > 0) {
    pokazKomunikat(`Nie można usunąć — rodzaju „${Produkty.escape(nazwa)}” używa ${uzywany} pozycji.`, "blad");
    return;
  }
  cennik.rodzaje = cennik.rodzaje.filter((r) => r !== nazwa);
  oznaczZmiane();
  renderRodzaje();
  if (wybrany !== null) renderFormularz();
});

// --- pomoc w opisie -------------------------------------------------------

qs("#notatki").addEventListener("input", (e) => {
  qs("#licznik-znakow").textContent = `${e.target.value.length} znaków`;
});

qs("#przygotuj").addEventListener("click", async () => {
  if (wybrany === null) {
    pokazKomunikat("Najpierw wybierz albo dodaj pozycję, dla której mam przygotować opis.", "ostrzezenie");
    return;
  }
  const tekst = qs("#notatki").value.trim();
  if (!tekst) {
    pokazKomunikat("Wklej najpierw treść, z której mam przygotować opis.", "ostrzezenie");
    return;
  }

  const wino = cennik.wina[wybrany];
  const przycisk = qs("#przygotuj");
  przycisk.disabled = true;
  przycisk.textContent = "Przygotowuję…";
  try {
    const odp = await fetch("api/opisz", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        tekst,
        kontekst: {
          nazwa: wino.nazwa, kategoria: wino.kategoria,
          rocznik: wino.rocznik, odmiany_slug: wino.odmiany_slug,
        },
      }),
    });
    const wynik = await odp.json();
    if (!odp.ok) {
      pokazKomunikat(Produkty.escape(wynik.komunikat || `HTTP ${odp.status}`), "blad");
      return;
    }
    // Propozycja trafia na ekran, nie do pliku — wstawia ją dopiero klikniecie.
    qs("#wynik-opis").textContent = wynik.opis;
    qs("#wynik-meta").textContent = `${wynik.opis_meta} (${wynik.opis_meta.length} znaków)`;
    qs("#wynik-meta").dataset.tresc = wynik.opis_meta;
    qs("#wyniki-opisu").hidden = false;
    ukryjKomunikat();
  } catch (blad) {
    pokazKomunikat(`Nie udało się przygotować opisu: ${blad.message}`, "blad");
  } finally {
    przycisk.disabled = false;
    przycisk.textContent = "Przygotuj opis";
  }
});

qs("#wstaw-opis").addEventListener("click", () => {
  if (wybrany === null) return;
  qs("#formularz").elements.opis.value = qs("#wynik-opis").textContent;
  zbierzFormularz();
  oznaczZmiane();
  renderPodglad();
  renderLista();
  pokazKomunikat("Opis wstawiony do formularza. Kliknij „Zapisz”, żeby go utrwalić.", "ostrzezenie");
});

qs("#kopiuj-meta").addEventListener("click", async () => {
  const tresc = qs("#wynik-meta").dataset.tresc || "";
  try {
    await navigator.clipboard.writeText(tresc);
    pokazKomunikat("Skopiowano opis meta do schowka.", "sukces");
  } catch {
    pokazKomunikat("Przeglądarka nie pozwoliła na kopiowanie — zaznacz tekst i skopiuj ręcznie.", "ostrzezenie");
  }
});

qs("#zapisz").addEventListener("click", zapisz);

qs("#odrzuc").addEventListener("click", async () => {
  wybrany = null;
  qs("#sekcja-formularza").hidden = true;
  oznaczZmiane(false);
  ukryjKomunikat();
  await wczytaj();
});


// --- galeria -------------------------------------------------------------

function nazwaKatalogu(sciezka) {
  return sciezka ? `attached_assets/${sciezka}` : "attached_assets (główny)";
}

function adresZasobu(sciezka) {
  return `../../attached_assets/${sciezka.split("/").map(encodeURIComponent).join("/")}`;
}

function rozmiarPliku(bajty) {
  if (bajty < 1024) return `${bajty} B`;
  if (bajty < 1024 * 1024) return `${(bajty / 1024).toFixed(0)} KB`;
  return `${(bajty / (1024 * 1024)).toFixed(1)} MB`;
}

function wariantPliku(nazwa) {
  const wynik = nazwa.match(/-(sm|thumb)\.[^.]+$/i);
  return wynik ? `-${wynik[1]}` : "";
}

function ustawOpcjeKatalogow() {
  const katalogi = galeriaStan.katalogi || [];
  const filtr = qs("#galeria-katalog");
  const cel = qs("#galeria-cel");
  const poprzedniCel = cel.value;
  filtr.innerHTML = `<option value="">Wszystkie katalogi</option>` +
    katalogi.map((katalog) => `<option value="${Produkty.escape(katalog)}">${Produkty.escape(nazwaKatalogu(katalog))}</option>`).join("");
  cel.innerHTML = katalogi
    .map((katalog) => `<option value="${Produkty.escape(katalog)}">${Produkty.escape(nazwaKatalogu(katalog))}</option>`)
    .join("");
  filtr.value = galeriaKatalog;
  cel.value = katalogi.includes(poprzedniCel) ? poprzedniCel : "";
}

function odswiezAkcjeGalerii(liczba) {
  qs("#galeria-zaznaczenie").textContent = liczba
    ? `Zaznaczono: ${liczba}`
    : "Zaznacz obrazy, aby je przenieść albo utworzyć warianty.";
  qs("#przenies-zdjecia").disabled = liczba === 0;
  qs("#utworz-warianty").disabled = liczba === 0;
  // Serwer i tak odrzuci plik spoza uploads/ — tu tylko nie proponujemy akcji, która się nie uda.
  const tylkoUploads = [...galeriaZaznaczone].every((sciezka) => sciezka.startsWith(`${KATALOG_UPLOADS}/`));
  qs("#usun-zdjecia").disabled = liczba === 0 || !tylkoUploads;
  qs("#usun-potwierdzenie").hidden = true;
}

function renderGaleria() {
  ustawOpcjeKatalogow();
  const widoczne = galeriaStan.pliki.filter((plik) =>
    !galeriaKatalog || plik.katalog === galeriaKatalog
  );
  const grid = qs("#galeria-grid");
  qs("#licznik-galerii").textContent = `(${widoczne.length} obrazów)`;
  qs("#galeria-pusto").hidden = widoczne.length > 0;
  grid.innerHTML = widoczne.map((plik) => {
    const wybranyPlik = galeriaZaznaczone.has(plik.sciezka);
    const wymiary = plik.szerokosc && plik.wysokosc
      ? `${plik.szerokosc} × ${plik.wysokosc} px`
      : "wymiary niedostępne";
    const wariant = wariantPliku(plik.nazwa);
    return `
      <article class="galeria-karta${wybranyPlik ? " wybrana" : ""}">
        <input class="galeria-zaznacz" type="checkbox" data-galeria-zaznacz="${Produkty.escape(plik.sciezka)}"
          aria-label="Zaznacz ${Produkty.escape(plik.nazwa)}"${wybranyPlik ? " checked" : ""}>
        <button type="button" class="galeria-obraz" data-galeria-podglad="${Produkty.escape(plik.sciezka)}">
          <img src="${adresZasobu(plik.sciezka)}" alt="${Produkty.escape(plik.nazwa)}" loading="lazy">
        </button>
        <div class="galeria-dane">
          <p class="galeria-nazwa">${Produkty.escape(plik.nazwa)}</p>
          <p class="galeria-meta">${Produkty.escape(nazwaKatalogu(plik.katalog))}</p>
          <p class="galeria-meta">${wymiary} · ${rozmiarPliku(plik.rozmiar)}${wariant ? ` · <span class="galeria-wariant">${wariant}</span>` : ""}</p>
          <button type="button" class="przycisk galeria-uzyj" data-galeria-uzyj="${Produkty.escape(plik.sciezka)}">Użyj jako zdjęcia produktu w sklepie</button>
        </div>
      </article>`;
  }).join("");
  odswiezAkcjeGalerii(galeriaZaznaczone.size);
}

async function wczytajGalerie() {
  try {
    const odp = await fetch("api/galeria-wczytaj");
    const dane = await odp.json();
    if (!odp.ok) throw new Error(dane.komunikat || `HTTP ${odp.status}`);
    galeriaStan = {
      katalogi: Array.isArray(dane.katalogi) ? dane.katalogi : [],
      pliki: Array.isArray(dane.pliki) ? dane.pliki : [],
    };
    // Także dla galerii w formularzu zadarzeń
    galeriaWydarzeniaStan = {
      katalogi: galeriaStan.katalogi,
      pliki: galeriaStan.pliki,
    };
    const istniejace = new Set(galeriaStan.pliki.map((plik) => plik.sciezka));
    galeriaZaznaczone = new Set([...galeriaZaznaczone].filter((plik) => istniejace.has(plik)));
    renderGaleria();
  } catch (blad) {
    pokazKomunikat(`Nie udało się wczytać galerii: ${Produkty.escape(blad.message)}`, "blad");
  }
}

function pokazPodgladGalerii(sciezka) {
  const plik = galeriaStan.pliki.find((wpis) => wpis.sciezka === sciezka);
  if (!plik) return;
  qs("#galeria-modal-tytul").textContent = plik.nazwa;
  qs("#galeria-modal-obraz").src = adresZasobu(plik.sciezka);
  qs("#galeria-modal-obraz").alt = plik.nazwa;
  qs("#galeria-modal-opis").textContent = `${nazwaKatalogu(plik.katalog)} · ${rozmiarPliku(plik.rozmiar)}`;
  qs("#galeria-modal").hidden = false;
  qs("#zamknij-galerie").focus();
}

function uzyjZdjeciaGalerii(sciezka) {
  if (wybrany === null) {
    pokazKomunikat("Najpierw wybierz produkt w sekcji „Pozycje”.", "ostrzezenie");
    return;
  }
  const plik = galeriaStan.pliki.find((wpis) => wpis.sciezka === sciezka);
  if (!plik) return;
  const wino = cennik.wina[wybrany];
  wino.zdjecie_sklep = plik.sciezka;
  qs("#formularz").elements.zdjecie_sklep.value = plik.sciezka;
  zbierzFormularz();
  oznaczZmiane();
  renderPodglad();
  pokazKomunikat(`Podpięto „${Produkty.escape(plik.nazwa)}” do produktu „${Produkty.escape(wino.nazwa)}”. Kliknij „Zapisz”, aby utrwalić zmianę.`, "ostrzezenie");
}

function zamknijPodgladGalerii() {
  qs("#galeria-modal").hidden = true;
  qs("#galeria-modal-obraz").removeAttribute("src");
}

function wybranePlikiGalerii() {
  return [...galeriaZaznaczone];
}

async function przeniesZaznaczone() {
  const pliki = wybranePlikiGalerii();
  if (!pliki.length) return;
  const przycisk = qs("#przenies-zdjecia");
  przycisk.disabled = true;
  try {
    const odp = await fetch("api/galeria-przenies", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pliki, katalog: qs("#galeria-cel").value }),
    });
    const wynik = await odp.json();
    if (!odp.ok) throw new Error(wynik.komunikat || `HTTP ${odp.status}`);
    galeriaZaznaczone.clear();
    await wczytajGalerie();
    pokazKomunikat(`✓ Przeniesiono ${wynik.przeniesiono} obrazów. Zmiana jest zapisana na dysku.`, "sukces");
  } catch (blad) {
    pokazKomunikat(`Nie udało się przenieść obrazów: ${Produkty.escape(blad.message)}`, "blad");
  } finally {
    przycisk.disabled = false;
  }
}

async function utworzWarianty() {
  const warianty = [];
  if (qs("#wariant-sm").checked) warianty.push("sm");
  if (qs("#wariant-thumb").checked) warianty.push("thumb");
  const pliki = wybranePlikiGalerii();
  if (!pliki.length) return;
  if (!warianty.length) {
    pokazKomunikat("Wybierz co najmniej jeden wariant: -sm albo -thumb.", "ostrzezenie");
    return;
  }
  const przycisk = qs("#utworz-warianty");
  przycisk.disabled = true;
  try {
    const odp = await fetch("api/galeria-warianty", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pliki, warianty }),
    });
    const wynik = await odp.json();
    if (!odp.ok) throw new Error(wynik.komunikat || `HTTP ${odp.status}`);
    galeriaZaznaczone.clear();
    await wczytajGalerie();
    const pominieto = wynik.pominieto ? ` Pominięto istniejących: ${wynik.pominieto}.` : "";
    pokazKomunikat(`✓ Utworzono wariantów: ${wynik.utworzono}.${pominieto}`, "sukces");
  } catch (blad) {
    pokazKomunikat(`Nie udało się utworzyć wariantów: ${Produkty.escape(blad.message)}`, "blad");
  } finally {
    przycisk.disabled = false;
  }
}

// --- wgrywanie i usuwanie (SPEC-009) ---------------------------------------

/** Pliki po kolei, nie równolegle: 15 MB × kilka zdjęć naraz przez telefon łatwo się urywa,
 *  a błąd jednego pliku nie może przerwać reszty. */
async function wgrajZdjecia(pliki) {
  if (!pliki.length) return;
  const postep = qs("#galeria-wgraj-postep");
  const przycisk = qs("#galeria-wgraj");
  const wgrane = [];
  const bledy = [];
  przycisk.disabled = true;
  postep.dataset.rodzaj = "";
  try {
    for (const [i, plik] of pliki.entries()) {
      postep.textContent = `Wgrywam ${i + 1} z ${pliki.length}…`;
      if (plik.size > MAX_WGRYWANIE) {
        bledy.push(`${plik.name} — plik jest większy niż 15 MB`);
        continue;
      }
      try {
        // Adres względny — bez tego na produkcji pomija prefiks nginx (standard panel-fetch-sciezki).
        const odp = await fetch(`api/galeria-wgraj?nazwa=${encodeURIComponent(plik.name)}`, {
          method: "POST",
          headers: { "Content-Type": "application/octet-stream" },
          body: plik,
        });
        const wynik = await odp.json().catch(() => ({ komunikat: `HTTP ${odp.status}` }));
        if (!odp.ok) throw new Error(wynik.komunikat || `HTTP ${odp.status}`);
        wgrane.push(wynik.sciezka);
      } catch (blad) {
        bledy.push(`${plik.name} — ${blad.message}`);
      }
    }
  } finally {
    przycisk.disabled = false;
  }

  if (wgrane.length) {
    galeriaKatalog = KATALOG_UPLOADS;
    await wczytajGalerie();
  }
  const rodzaj = bledy.length ? (wgrane.length ? "ostrzezenie" : "blad") : "sukces";
  const podsumowanie = `${wgrane.length ? "✓ " : "✗ "}Wgrano ${wgrane.length} z ${pliki.length}.`;
  // #komunikat stoi na górze strony, daleko nad galerią — bez tego wynik (zwłaszcza błąd
  // serwera) pojawiał się poza ekranem i wyglądało, jakby nic się nie stało.
  postep.textContent = bledy.length ? `${podsumowanie} ${bledy.join(" · ")}` : podsumowanie;
  postep.dataset.rodzaj = rodzaj;
  pokazToast(bledy.length ? `${podsumowanie} ${bledy.join(" · ")}` : podsumowanie,
    bledy.length ? "blad" : "sukces", bledy.length ? 0 : 5000);
  const lista = bledy.length
    ? `<br>Nie wgrano:<ul>${bledy.map((b) => `<li>${Produkty.escape(b)}</li>`).join("")}</ul>`
    : "";
  pokazKomunikat(`${podsumowanie} Katalog: <code>attached_assets/${KATALOG_UPLOADS}/</code>.${lista}`, rodzaj);
}

function pokazPotwierdzenieUsuwania() {
  const liczba = galeriaZaznaczone.size;
  if (!liczba) return;
  qs("#usun-pytanie").textContent = `Usunąć ${liczba} ${liczba === 1 ? "plik" : "pliki/plików"}? Tego nie da się cofnąć.`;
  qs("#usun-potwierdzenie").hidden = false;
  qs("#usun-nie").focus();
}

async function usunZaznaczone() {
  const pliki = wybranePlikiGalerii();
  qs("#usun-potwierdzenie").hidden = true;
  if (!pliki.length) return;
  qs("#usun-zdjecia").disabled = true;
  try {
    const odp = await fetch("api/galeria-usun", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pliki }),
    });
    const wynik = await odp.json();
    if (!odp.ok) {
      // Plik używany w cenniku/wydarzeniu blokuje całą operację — pokazujemy, gdzie.
      const uzycia = Object.entries(wynik.uzycia || {})
        .map(([plik, gdzie]) => `<li><code>${Produkty.escape(plik)}</code>: ${gdzie.map(Produkty.escape).join("; ")}</li>`)
        .join("");
      pokazKomunikat(
        `Nie usunięto nic. ${Produkty.escape(wynik.komunikat || `HTTP ${odp.status}`)}${uzycia ? `<ul>${uzycia}</ul>` : ""}`,
        "blad"
      );
      // Szczegóły (gdzie plik jest użyty) są w komunikacie na górze — toast odsyła do niego.
      pokazToast(`Nie usunięto nic: ${wynik.komunikat || `HTTP ${odp.status}`}. Szczegóły na górze strony.`, "blad", 0);
      return;
    }
    galeriaZaznaczone.clear();
    await wczytajGalerie();
    const tresc = `✓ Usunięto ${wynik.usunieto} ${wynik.usunieto === 1 ? "plik" : "pliki/plików"}.`;
    pokazKomunikat(tresc, "sukces");
    pokazToast(tresc, "sukces");
  } catch (blad) {
    pokazKomunikat(`Nie udało się usunąć plików: ${Produkty.escape(blad.message)}`, "blad");
    pokazToast(`Nie udało się usunąć plików: ${blad.message}`, "blad", 0);
  } finally {
    odswiezAkcjeGalerii(galeriaZaznaczone.size);
  }
}

qs("#galeria-wgraj").addEventListener("click", () => qs("#galeria-wgraj-pliki").click());
qs("#galeria-wgraj-pliki").addEventListener("change", async (e) => {
  const pliki = Array.from(e.target.files || []);
  e.target.value = ""; // ten sam plik wybrany drugi raz też ma wywołać "change"
  await wgrajZdjecia(pliki);
});
qs("#usun-zdjecia").addEventListener("click", pokazPotwierdzenieUsuwania);
qs("#usun-tak").addEventListener("click", usunZaznaczone);
qs("#usun-nie").addEventListener("click", () => { qs("#usun-potwierdzenie").hidden = true; });

qs("#galeria-katalog").addEventListener("change", (e) => {
  galeriaKatalog = e.target.value;
  renderGaleria();
});

qs("#galeria-grid").addEventListener("change", (e) => {
  const checkbox = e.target.closest("[data-galeria-zaznacz]");
  if (!checkbox) return;
  const sciezka = checkbox.dataset.galeriaZaznacz;
  if (checkbox.checked) galeriaZaznaczone.add(sciezka);
  else galeriaZaznaczone.delete(sciezka);
  renderGaleria();
});

qs("#galeria-grid").addEventListener("click", (e) => {
  const uzyj = e.target.closest("[data-galeria-uzyj]");
  if (uzyj) {
    e.preventDefault();
    uzyjZdjeciaGalerii(uzyj.dataset.galeriaUzyj);
    return;
  }
  const podglad = e.target.closest("[data-galeria-podglad]");
  if (podglad) pokazPodgladGalerii(podglad.dataset.galeriaPodglad);
});
qs("#odswiez-galerie").addEventListener("click", wczytajGalerie);
qs("#przenies-zdjecia").addEventListener("click", przeniesZaznaczone);
qs("#utworz-warianty").addEventListener("click", utworzWarianty);
qs("#wyczysc-zdjecie-sklep").addEventListener("click", () => {
  if (wybrany === null) return;
  qs("#formularz").elements.zdjecie_sklep.value = "";
  zbierzFormularz();
  oznaczZmiane();
  renderPodglad();
  pokazKomunikat("Usunięto zdjęcie produktu w sklepie z formularza. Kliknij „Zapisz”, aby utrwalić zmianę.", "ostrzezenie");
});
qs("#zamknij-galerie").addEventListener("click", zamknijPodgladGalerii);
qs("#galeria-modal").addEventListener("click", (e) => {
  if (e.target.closest("[data-galeria-zamknij]")) zamknijPodgladGalerii();
});

function zamknijPodgladONasGalerii() {
  qs("#o-nas-galeria-modal").hidden = true;
  qs("#o-nas-galeria-modal-obraz").removeAttribute("src");
}

qs("#zamknij-o-nas-galeria").addEventListener("click", zamknijPodgladONasGalerii);
qs("#o-nas-galeria-modal").addEventListener("click", (e) => {
  if (e.target.closest("[data-o-nas-galeria-zamknij]")) zamknijPodgladONasGalerii();
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if (!qs("#galeria-modal").hidden) zamknijPodgladGalerii();
    if (!qs("#o-nas-galeria-modal").hidden) zamknijPodgladONasGalerii();
  }
});


// --- wydarzenia -----------------------------------------------------------
const POLA_WYDARZENIA = ["tytul", "tresc", "data_od", "data_do", "data_publikacji_od", "zdjecie"];
const POLA_OPCJONALNE_WYDARZENIA = ["data_publikacji_od", "zdjecie"];

// Drugi plik danych, wlasna walidacja po stronie serwera, wlasny zapis. Panel widzi
// WSZYSTKIE wpisy — take nieaktywne; o tym, co zobaczy odwiedzajacy, decyduje serwer
// (wydarzenia.aktywne w Pythonie). Znacznik stanu ponizej jest tylko informacja.

/** Dzisiejsza data w strefie winnicy jako "RRRR-MM-DD". Locale sv-SE daje wlasnie ten format. */
function dzisWWinnicy() {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Warsaw" }).format(new Date());
}

/** Cztery stany, bo od kiedy wpis jest WIDOCZNY, a od kiedy wydarzenie TRWA, to dwie
 *  rozne daty. Szary = nie ma go na stronie, bursztyn = widoczny jako zapowiedz,
 *  zielony = trwa wlasnie teraz. */
function stanWydarzenia(wpis) {
  const dzis = dzisWWinnicy();
  if (!wpis.data_od || !wpis.data_do) return { klasa: "stan-zakonczone", opis: "brak dat" };
  const poczatek = wpis.data_publikacji_od || wpis.data_od;
  if (dzis > wpis.data_do) return { klasa: "stan-zakonczone", opis: "zakończone" };
  if (dzis < poczatek) return { klasa: "stan-zakonczone", opis: "ukryte" };
  if (dzis < wpis.data_od) return { klasa: "stan-przyszle", opis: "zapowiedź" };
  return { klasa: "stan-aktywne", opis: "aktywne" };
}

function renderFormularzWydarzenia() {
  const wpis = wydarzenia[wybraneWydarzenie];
  const sekcja = qs("#sekcja-formularza-wydarzenia");
  if (!wpis) {
    sekcja.hidden = true;
    return;
  }
  sekcja.hidden = false;
  qs("#tytul-formularza-wydarzenia").textContent = wpis.tytul || "Wydarzenie";
  const formularz = qs("#formularz-wydarzenia");
  formularz.elements.zdjecie.innerHTML = opcje(zdjecia, wpis.zdjecie);
  POLA_WYDARZENIA.forEach((pole) => {
    formularz.elements[pole].value = wpis[pole] || "";
  });
  // Ustaw radio wyswietl_w
  const wyswietl_w = wpis.wyswietl_w || "wydarzenia";
  qsa("input[name='wyswietl_w']").forEach(r => r.checked = (r.value === wyswietl_w));
  // Pokaż/ukryj galerię i listę zdjęć
  if (wpis.zdjecia && wpis.zdjecia.length > 0) {
    qs("#zdjecia-wydarzenia").hidden = false;
    renderZdjeciaWydarzenia();
  } else {
    qs("#zdjecia-wydarzenia").hidden = true;
  }
  // Przygotuj galerię (ustal katalogi)
  ustawOpcjeKataloguWydarzenia();
  renderGaleriaWydarzenia();
}

function ustawOpcjeKataloguWydarzenia() {
  const katalogi = galeriaWydarzeniaStan.katalogi || [];
  const filtr = qs("#galeria-wydarzenia-katalog");
  const poprzedniKatalog = galeriaWydarzeniaStan_katalog;
  filtr.innerHTML = `<option value="">Wszystkie katalogi</option>` +
    katalogi.map((katalog) => `<option value="${Produkty.escape(katalog)}">${Produkty.escape(nazwaKatalogu(katalog))}</option>`).join("");
  filtr.value = galeriaWydarzeniaStan_katalog;
}

function renderGaleriaWydarzenia() {
  const widoczne = galeriaWydarzeniaStan.pliki.filter((plik) =>
    !galeriaWydarzeniaStan_katalog || plik.katalog === galeriaWydarzeniaStan_katalog
  );
  const stronaStart = galeriaWydarzeniaStan_strona * GALERIA_Wydarzenia_NA_STRONE;
  const stronaKoniec = stronaStart + GALERIA_Wydarzenia_NA_STRONE;
  const naStrone = widoczne.slice(stronaStart, stronaKoniec);

  const grid = qs("#galeria-wydarzenia-grid");
  grid.innerHTML = naStrone.map((plik) => {
    const wybranyPlik = galeriaWydarzeniaStan_zaznaczone.has(plik.sciezka);
    const wymiary = plik.szerokosc && plik.wysokosc
      ? `${plik.szerokosc} × ${plik.wysokosc} px`
      : "wymiary niedostępne";
    return `
      <article class="galeria-karta${wybranyPlik ? " wybrana" : ""}">
        <input class="galeria-zaznacz" type="checkbox" data-galeria-wydarzenie="${Produkty.escape(plik.sciezka)}"
          aria-label="Zaznacz ${Produkty.escape(plik.nazwa)}"${wybranyPlik ? " checked" : ""}>
        <button type="button" class="galeria-obraz" data-galeria-podglad-wyd="${Produkty.escape(plik.sciezka)}">
          <img src="${adresZasobu(plik.sciezka)}" alt="${Produkty.escape(plik.nazwa)}" loading="lazy">
        </button>
        <div class="galeria-dane">
          <p class="galeria-nazwa">${Produkty.escape(plik.nazwa)}</p>
          <p class="galeria-meta">${wymiary}</p>
        </div>
      </article>`;
  }).join("");

  renderPaginacjaWydarzenia(widoczne.length);
  odswiezAkcjeGaleriiWydarzenia(galeriaWydarzeniaStan_zaznaczone.size);
}

function renderPaginacjaWydarzenia(wszystko) {
  const liczbStron = Math.ceil(wszystko / GALERIA_Wydarzenia_NA_STRONE);
  const paginacja = qs("#galeria-wydarzenia-paginacja");
  if (liczbStron <= 1) {
    paginacja.innerHTML = "";
    return;
  }
  let html = "";
  for (let i = 0; i < liczbStron; i++) {
    const aktywna = i === galeriaWydarzeniaStan_strona ? " style=\"font-weight: 600; color: var(--akcent);\"" : "";
    html += `<button type="button" data-strona="${i}" class="przycisk" ${aktywna} style="padding: 0.4rem 0.6rem; font-size: 0.85rem;">${i + 1}</button>`;
  }
  paginacja.innerHTML = html;
}

function renderZdjeciaWydarzenia() {
  if (wybraneWydarzenie === null) return;
  const wpis = wydarzenia[wybraneWydarzenie];
  const lista = qs("#lista-zdjecialb-wydarzenia");
  lista.innerHTML = (wpis.zdjecia || []).map((zdjecie, i) => `
    <li data-indeks="${i}" style="padding: 0.5rem; display: flex; align-items: center; justify-content: space-between; gap: 1rem;">
      <span>${Produkty.escape(zdjecie)}</span>
      <button type="button" class="przycisk" data-usun-zdjecie="${i}" style="padding: 0.3rem 0.6rem; font-size: 0.8rem;">Usuń</button>
    </li>`).join("");
}

function odswiezAkcjeGaleriiWydarzenia(liczba) {
  qs("#galeria-wydarzenia-zaznaczenie").textContent = liczba
    ? `Zaznaczono: ${liczba}`
    : "Zaznacz obrazy, aby je dodać do tego Wydarzenia.";
  qs("#dodaj-zdjecia-do-wydarzenia").style.display = liczba > 0 ? "block" : "none";
}

async function wczytajWydarzenia() {
  try {
    const odp = await fetch("api/wydarzenia-wczytaj");
    const dane = await odp.json();
    if (!odp.ok) throw new Error(dane.komunikat || `HTTP ${odp.status}`);
    wydarzenia = Array.isArray(dane.wydarzenia) ? dane.wydarzenia : [];
    wydarzeniaBazowe = JSON.parse(JSON.stringify(wydarzenia));
    wersjaWydarzen = dane.wersja;
    qs("#sciezka-wydarzen").textContent = dane.sciezka;
    renderListeWydarzen();
  } catch (blad) {
    pokazKomunikat(`Nie udało się wczytać wydarzeń: ${Produkty.escape(blad.message)}`, "blad");
  }
}

function renderListeWydarzen() {
  const lista = qs("#lista-wydarzen-panel");
  qs("#licznik-wydarzen").textContent = wydarzenia.length ? `(${wydarzenia.length})` : "";
  qs("#pusto-wydarzenia").hidden = wydarzenia.length > 0;

  lista.innerHTML = wydarzenia
    .map((wpis, i) => {
      const stan = stanWydarzenia(wpis);
      const okres = wpis.data_od === wpis.data_do
        ? Produkty.escape(wpis.data_od || "—")
        : `${Produkty.escape(wpis.data_od || "—")} – ${Produkty.escape(wpis.data_do || "—")}`;
      return `
        <li data-wydarzenie="${i}" class="${i === wybraneWydarzenie ? "wybrana" : ""}">
          <span class="nazwa">${Produkty.escape(wpis.tytul || "(bez tytułu)")}</span>
          <span class="meta okres">${okres}</span>
          <span class="znacznik-stanu ${stan.klasa}">${stan.opis}</span>
        </li>`;
    })
    .join("");
}

function wybierzWydarzenie(indeks) {
  wybraneWydarzenie = indeks;
  renderListeWydarzen();
  renderFormularzWydarzenia();
}

function zbierzFormularzWydarzenia() {
  if (wybraneWydarzenie === null) return;
  const formularz = qs("#formularz-wydarzenia");
  const wpis = wydarzenia[wybraneWydarzenie];
  POLA_WYDARZENIA.forEach((pole) => {
    wpis[pole] = formularz.elements[pole].value;
  });
  // Puste pola opcjonalne usuwamy zamiast zapisywac "" — walidator traktuje brak klucza
  // i pusty napis tak samo, ale plik danych zostaje bez smieci.
  POLA_OPCJONALNE_WYDARZENIA.forEach((pole) => {
    if (!wpis[pole]) delete wpis[pole];
  });
  // Ustaw wyswietl_w z wybranego radio
  const wyswietl_w = qs("input[name='wyswietl_w']:checked")?.value || "wydarzenia";
  wpis.wyswietl_w = wyswietl_w;
  // Identyfikator nie jest polem formularza — wynika z tytulu i musi zostac unikalny,
  // bo to on rozroznia wpisy przy zapisie.
  wpis.id = unikalneIdWydarzenia(wpis.tytul, wybraneWydarzenie);
  qs("#tytul-formularza-wydarzenia").textContent = wpis.tytul || "Wydarzenie";
}

/** Sam slug, bez deduplikacji — proponujId() jest cennikowe: siega do cennik.wina
 *  i do `wybrany`, a wydarzenia moga wczytac sie zanim cennik w ogole dojdzie. */
function slugWydarzenia(tytul) {
  return (tytul || "")
    .toLowerCase()
    .replace(/[ąćęłńóśźż]/g, (z) => ZNAKI[z])
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

function unikalneIdWydarzenia(tytul, pomijanyIndeks) {
  const podstawa = slugWydarzenia(tytul) || "wydarzenie";
  const zajete = new Set(
    wydarzenia.filter((_, i) => i !== pomijanyIndeks).map((w) => w.id)
  );
  if (!zajete.has(podstawa)) return podstawa;
  let n = 2;
  while (zajete.has(`${podstawa}-${n}`)) n += 1;
  return `${podstawa}-${n}`;
}

async function zapiszWydarzenia() {
  qs("#zapisz-wydarzenia").disabled = true;
  try {
    const odp = await fetch("api/wydarzenia-zapisz", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        wersja: wersjaWydarzen,
        bazowe_dane: { wydarzenia: wydarzeniaBazowe },
        dane: { wydarzenia },
      }),
    });
    const wynik = await odp.json();
    if (!odp.ok) {
      if (wynik.konflikt) {
        const roznice = Array.isArray(wynik.roznice) ? wynik.roznice : [];
        const lista = roznice.length
          ? `<ul>${roznice.map((r) => `<li>${Produkty.escape(r)}</li>`).join("")}</ul>`
          : "";
        pokazKomunikat(
          `${Produkty.escape(wynik.komunikat)}${lista}<br>` +
            `Kliknij „Odrzuć zmiany”, żeby wczytać najnowszą wersję, a potem wprowadź ` +
            `swoją zmianę ponownie.`,
          "ostrzezenie"
        );
        return;
      }
      const lista = (wynik.bledy || [])
        .map((b) => `<li>${b.pozycja === null ? "cały plik" : `wydarzenie ${b.pozycja + 1}`}: ` +
                    `${Produkty.escape(b.komunikat)}${b.pole ? ` (${Produkty.escape(b.pole)})` : ""}</li>`)
        .join("");
      const tresc = lista
        ? `Serwer odrzucił zapis wydarzeń:<ul>${lista}</ul>`
        : `Nie udało się zapisać wydarzeń (HTTP ${odp.status}): ` +
          `${Produkty.escape(wynik.komunikat || "serwer nie podał powodu")}`;
      pokazKomunikat(tresc, "blad");
      return;
    }
    oznaczZmianeWydarzen(false);
    wersjaWydarzen = wynik.wersja;
    wydarzeniaBazowe = JSON.parse(JSON.stringify(wydarzenia));
    const lokalnie = ["localhost", "127.0.0.1"].includes(location.hostname);
    const skutek = lokalnie
      ? "Zmiana jest na razie tylko na Twoim dysku — żeby trafiła na stronę, zrób commit i wdrożenie."
      : "Zmiana jest już widoczna na stronie.";
    pokazKomunikat(
      `✓ Zapisano ${wynik.pozycji} wydarzeń.<br>${skutek}<br>` +
        `<span class="podpowiedz">Poprzednia wersja: <code>${Produkty.escape(wynik.kopia)}</code></span>`,
      "sukces"
    );
  } catch (blad) {
    pokazKomunikat(`Nie udało się zapisać wydarzeń: ${Produkty.escape(blad.message)}`, "blad");
  } finally {
    qs("#zapisz-wydarzenia").disabled = false;
  }
}

qs("#lista-wydarzen-panel").addEventListener("click", (e) => {
  const wiersz = e.target.closest("li[data-wydarzenie]");
  if (wiersz) wybierzWydarzenie(Number(wiersz.dataset.wydarzenie));
});

function zmianaWydarzenia() {
  zbierzFormularzWydarzenia();
  oznaczZmianeWydarzen();
  renderListeWydarzen();
}

qs("#formularz-wydarzenia").addEventListener("input", zmianaWydarzenia);
// „Wyświetl w" stoi poza <form>, więc jego zdarzenia nie docierają do słuchacza formularza —
// bez tego sam wybór „Sekcja Noclegi" nie trafiał do danych i nie dało się go zapisać.
qs("#wyswietl-w-wydarzenia").addEventListener("change", zmianaWydarzenia);

qs("#dodaj-wydarzenie").addEventListener("click", () => {
  const dzis = dzisWWinnicy();
  wydarzenia.push({ id: "", tytul: "", tresc: "", data_od: dzis, data_do: dzis });
  wybraneWydarzenie = wydarzenia.length - 1;
  wydarzenia[wybraneWydarzenie].id = unikalneIdWydarzenia("", wybraneWydarzenie);
  oznaczZmianeWydarzen();
  renderListeWydarzen();
  renderFormularzWydarzenia();
  qs("#formularz-wydarzenia").elements.tytul.focus();
});

qs("#usun-wydarzenie").addEventListener("click", () => {
  if (wybraneWydarzenie === null) return;
  wydarzenia.splice(wybraneWydarzenie, 1);
  wybraneWydarzenie = null;
  oznaczZmianeWydarzen();
  renderListeWydarzen();
  renderFormularzWydarzenia();
});

qs("#zapisz-wydarzenia").addEventListener("click", zapiszWydarzenia);

qs("#odrzuc-wydarzenia").addEventListener("click", async () => {
  wybraneWydarzenie = null;
  qs("#sekcja-formularza-wydarzenia").hidden = true;
  oznaczZmianeWydarzen(false);
  ukryjKomunikat();
  await wczytajWydarzenia();
});

// --- galeria dla wydarzeń ---

qs("#galeria-wydarzenia-katalog").addEventListener("change", (e) => {
  galeriaWydarzeniaStan_katalog = e.target.value;
  galeriaWydarzeniaStan_strona = 0;
  renderGaleriaWydarzenia();
});

qs("#galeria-wydarzenia-grid").addEventListener("change", (e) => {
  const checkbox = e.target.closest("[data-galeria-wydarzenie]");
  if (!checkbox) return;
  const sciezka = checkbox.dataset.galeriaWydarzenie;
  if (checkbox.checked) galeriaWydarzeniaStan_zaznaczone.add(sciezka);
  else galeriaWydarzeniaStan_zaznaczone.delete(sciezka);
  renderGaleriaWydarzenia();
});

qs("#galeria-wydarzenia-paginacja").addEventListener("click", (e) => {
  const strona = e.target.dataset.strona;
  if (strona !== undefined) {
    galeriaWydarzeniaStan_strona = Number(strona);
    renderGaleriaWydarzenia();
  }
});

qs("#dodaj-zdjecia-do-wydarzenia").addEventListener("click", () => {
  if (wybraneWydarzenie === null) return;
  const wpis = wydarzenia[wybraneWydarzenie];
  if (!wpis.zdjecia) wpis.zdjecia = [];
  galeriaWydarzeniaStan_zaznaczone.forEach(sciezka => {
    if (!wpis.zdjecia.includes(sciezka)) wpis.zdjecia.push(sciezka);
  });
  galeriaWydarzeniaStan_zaznaczone.clear();
  oznaczZmianeWydarzen();
  qs("#zdjecia-wydarzenia").hidden = false;
  renderZdjeciaWydarzenia();
  renderGaleriaWydarzenia();
  pokazKomunikat(`✓ Dodano ${wpis.zdjecia.length} zdjęć do tego Wydarzenia.`, "sukces");
});

qs("#lista-zdjecialb-wydarzenia").addEventListener("click", (e) => {
  const usun = e.target.closest("[data-usun-zdjecie]");
  if (!usun) return;
  if (wybraneWydarzenie === null) return;
  const indeks = Number(usun.dataset.usunZdjecie);
  const wpis = wydarzenia[wybraneWydarzenie];
  if (wpis.zdjecia) {
    wpis.zdjecia.splice(indeks, 1);
    if (wpis.zdjecia.length === 0) {
      qs("#zdjecia-wydarzenia").hidden = true;
      delete wpis.zdjecia;
    }
    oznaczZmianeWydarzen();
    renderZdjeciaWydarzenia();
  }
});

// --- zwijanie sekcji ------------------------------------------------------
// Stan nie jest zapamietywany: po odswiezeniu wszystko jest rozwiniete. Zwijanie ma
// skracac przewijanie w trakcie pracy, a nie konfigurowac panel na stale.

function initZwijanieSekcji() {
  qsa(".przelacznik-sekcji").forEach((przycisk) => {
    przycisk.addEventListener("click", () => {
      const cialo = qs(`#${przycisk.getAttribute("aria-controls")}`);
      if (!cialo) return;
      const rozwiniete = przycisk.getAttribute("aria-expanded") === "true";
      przycisk.setAttribute("aria-expanded", String(!rozwiniete));
      cialo.hidden = rozwiniete;
      // Formularz pozycji jest logicznie czescia sekcji "Pozycje" — zwiniecie listy
      // chowa go razem z nia, rozwiniecie przywraca go tylko gdy cos jest wybrane.
      if (cialo.id === "cialo-pozycje") {
        qs("#sekcja-formularza").hidden = rozwiniete || wybrany === null;
      }
    });
  });
}

initZwijanieSekcji();

// --- O nas - galeria -------------------------------------------------------

async function wczytajONasGaleria() {
  try {
    const odp = await fetch("api/o-nas-galeria-wczytaj");
    const dane = await odp.json();
    if (!odp.ok) throw new Error(dane.komunikat || `HTTP ${odp.status}`);
    oNasGaleria = Array.isArray(dane.gallery) ? dane.gallery : [];
    oNasGaleriaBase = JSON.parse(JSON.stringify(oNasGaleria));
    wersjaONasGaleria = dane.version;
    qs("#sciezka-o-nas").textContent = dane.gallery !== undefined ? "data/o_nas_galeria.json" : "—";
    renderListeONasGaleria();
  } catch (blad) {
    pokazKomunikat(`Nie udało się wczytać galerii O nas: ${Produkty.escape(blad.message)}`, "blad");
  }
}

function renderListeONasGaleria() {
  const lista = qs("#lista-o-nas");
  qs("#licznik-o-nas").textContent = oNasGaleria.length ? `(${oNasGaleria.length})` : "";
  qs("#pusto-o-nas").hidden = oNasGaleria.length > 0;

  lista.innerHTML = oNasGaleria
    .map((item, i) => {
      return `
      <li data-index="${i}" class="galeria-karta-edycji">
        <div style="display: flex; gap: 1rem; align-items: flex-start; width: 100%;">
          <div style="flex: 0 0 120px; min-width: 120px; position: relative; cursor: pointer;">
            <img src="../../${Produkty.escape(item.path)}" alt="${Produkty.escape(item.alt)}"
                 style="width: 100%; height: auto; border-radius: 4px; object-fit: cover;" loading="lazy">
            <svg style="position: absolute; bottom: 4px; right: 4px; width: 28px; height: 28px; background: rgba(255,255,255,0.6); border-radius: 4px; display: flex; align-items: center; justify-content: center; padding: 4px; box-sizing: border-box; color: black;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"></circle><path d="m21 21-4.35-4.35"></path></svg>
          </div>
          <div style="flex: 1; min-width: 200px;">
            <label style="display: block; font-weight: 500; margin-bottom: 0.3rem; font-size: 0.9rem;">Tytuł</label>
            <input type="text" data-title="${i}" placeholder="Tytuł (opcjonalnie)" value="${Produkty.escape(item.title)}"
                   style="width: 100%; padding: 0.5rem 0.6rem; border: 1px solid var(--ramka); border-radius: 6px; background: var(--karta); color: var(--tekst); font: inherit; margin-bottom: 0.8rem; box-sizing: border-box;">
            <label style="display: block; font-weight: 500; margin-bottom: 0.3rem; font-size: 0.9rem;">Alt text <span style="color: red;">*</span></label>
            <input type="text" data-alt="${i}" placeholder="Alt text" value="${Produkty.escape(item.alt)}" required
                   style="width: 100%; padding: 0.5rem 0.6rem; border: 1px solid var(--ramka); border-radius: 6px; background: var(--karta); color: var(--tekst); font: inherit; margin-bottom: 0.8rem; box-sizing: border-box;">
            <small style="color: var(--przygaszony);">Lokalizacja: ${Produkty.escape(item.path)}</small><br>
          </div>
          <div style="flex: 0 0 auto; display: flex; gap: 1rem; align-items: center;">
            <label style="display: flex; align-items: center; gap: 0.4rem; margin: 0; white-space: nowrap;">
              <input type="checkbox" data-active="${i}" ${item.active ? "checked" : ""} style="cursor: pointer;">
              <small>Aktywne</small>
            </label>
            <div style="display: flex; gap: 0.3rem; align-items: center;">
              <button type="button" class="przycisk" data-move-up="${i}" style="padding: 0.4rem 0.6rem; font-size: 0.9rem;" ${i === 0 ? "disabled" : ""}>↑</button>
              <span style="font-size: 0.9rem; color: var(--przygaszony);">${item.order}</span>
              <button type="button" class="przycisk" data-move-down="${i}" style="padding: 0.4rem 0.6rem; font-size: 0.9rem;" ${i === oNasGaleria.length - 1 ? "disabled" : ""}>↓</button>
            </div>
            <button type="button" class="przycisk niebezpieczny" data-usun="${i}" style="padding: 0.4rem 0.8rem; font-size: 0.9rem;">Usuń</button>
          </div>
        </div>
      </li>
    `;
    })
    .join("");
}

function oznaczZmianeONas(zmiana = true) {
  zmienioneONasGaleria = zmiana;
  qs("#zapisz-o-nas").disabled = !zmiana;
  qs("#odrzuc-o-nas").disabled = !zmiana;
}

function normalizeOrderONas() {
  oNasGaleria.forEach((item, i) => {
    item.order = i + 1;
  });
}

async function zapiszONas() {
  const bledy = walidujONasGaleria(oNasGaleria);
  if (bledy.length > 0) {
    pokazToast(`Błędy w galerii O nas: ${bledy.map(e => e.message).join(", ")}`, "blad");

    // Wyróżnij pola alt z błędami
    document.querySelectorAll('input[data-alt]').forEach(inp => {
      inp.style.borderColor = "";
    });
    bledy.forEach(blad => {
      if (blad.message.includes("alt")) {
        const match = blad.message.match(/Item (\d+):/);
        if (match) {
          const i = match[1];
          const inp = qs(`input[data-alt="${i}"]`);
          if (inp) inp.style.borderColor = "var(--blad)";
        }
      }
    });
    return;
  }

  qs("#zapisz-o-nas").disabled = true;
  const payload = {
    dane: { gallery: oNasGaleria },
    wersja: wersjaONasGaleria,
    bazowe_dane: { gallery: oNasGaleriaBase }
  };
  try {
    const odp = await fetch("api/o-nas-galeria-zapisz", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const wynik = await odp.json();
    if (!odp.ok) {
      if (wynik.konflikt) {
        pokazToast(`Konflikt zapisu: Ktoś inny zmienił galerię. ${wynik.komunikat}`, "blad");
        await wczytajONasGaleria();
      } else if (wynik.bledy && Array.isArray(wynik.bledy)) {
        pokazToast(`Błędy: ${wynik.bledy.map(e => e.message).join(", ")}`, "blad");
      } else {
        throw new Error(wynik.komunikat || `HTTP ${odp.status}`);
      }
      return;
    }
    wersjaONasGaleria = wynik.wersja;
    oNasGaleriaBase = JSON.parse(JSON.stringify(oNasGaleria));
    oznaczZmianeONas(false);
    pokazToast(`✓ Zapisano galerię O nas (${wynik.items} zdjęć).`, "sukces");
    await wczytajONasGaleria();
  } catch (blad) {
    pokazToast(`Nie udało się zapisać: ${Produkty.escape(blad.message)}`, "blad");
  } finally {
    qs("#zapisz-o-nas").disabled = false;
  }
}

function walidujONasGaleria(dane) {
  const bledy = [];
  if (!Array.isArray(dane)) {
    bledy.push({ message: "Galeria musi być tablicą" });
    return bledy;
  }
  const seenOrder = new Set();
  dane.forEach((item, i) => {
    if (!item.path || typeof item.path !== "string") bledy.push({ message: `Pozycja ${i}: ścieżka nie może być pusta` });
    if (typeof item.title !== "string") bledy.push({ message: `Pozycja ${i}: tytuł musi być tekstem` });
    if (!item.alt || typeof item.alt !== "string") bledy.push({ message: `Pozycja ${i}: alt text nie może być pusty` });
    if (typeof item.order !== "number" || item.order < 1)
      bledy.push({ message: `Pozycja ${i}: nieprawidłowa kolejność` });
    else if (seenOrder.has(item.order))
      bledy.push({ message: `Pozycja ${i}: duplikat kolejności ${item.order}` });
    else seenOrder.add(item.order);
    if (typeof item.active !== "boolean")
      bledy.push({ message: `Pozycja ${i}: aktywne musi być prawda lub fałsz` });
  });
  return bledy;
}

// --- O nas galeria: dodawanie z zaznaczonych w galerii głównej ---

function potwierdzDodajDoONas() {
  if (galeriaZaznaczone.size === 0) {
    pokazToast("Zaznacz co najmniej jedno zdjęcie w sekcji Galeria zdjęć.", "ostrzezenie");
    return;
}

  const zaznaczoneSciezki = [...galeriaZaznaczone];

  fetch("api/o-nas-galeria-dodaj-z-galerii", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ zdjecia: zaznaczoneSciezki })
  })
    .then(r => {
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return r.json();
    })
    .then(dane => {
      if (!dane.ok) throw new Error(dane.komunikat || "Błąd kopiowania");

      const maxOrder = oNasGaleria.length > 0 ? Math.max(...oNasGaleria.map(item => item.order)) : 0;
      let nextOrder = maxOrder + 1;
      let dodane = 0;
      let bledu = 0;

      dane.wyniki.forEach(wynik => {
        if (wynik.error) {
          bledu++;
          return;
        }
        const plik = galeriaStan.pliki.find(p => p.sciezka === wynik.source);
        if (plik && !oNasGaleria.find(item => item.path === wynik.destination)) {
          oNasGaleria.push({
            path: wynik.destination,
            title: "",
            alt: plik.nazwa,
            order: nextOrder++,
            active: false
          });
          dodane++;
        }
      });

      galeriaZaznaczone.clear();
      renderGaleria();
      oNasGaleria.sort((a, b) => a.order - b.order);
      normalizeOrderONas();
      oznaczZmianeONas();
      renderListeONasGaleria();

      let komunikat = `✓ Dodano ${dodane} zdjęć.`;
      if (bledu > 0) komunikat += ` (${bledu} błędów)`;
      pokazToast(komunikat, "sukces");

      zapiszONas();
    })
    .catch(blad => {
      pokazToast(`Błąd kopiowania: ${blad.message}`, "blad");
    });
}

window.addEventListener("beforeunload", (e) => {
  if (!zmienione && !zmienioneWydarzenia && !zmienioneONasGaleria) return;
  e.preventDefault();
  e.returnValue = "";
});

// --- event listenery dla O nas karuzeli ---

qs("#lista-o-nas").addEventListener("change", (e) => {
  const checkbox = e.target.closest("[data-active]");
  if (checkbox) {
    const i = Number(checkbox.dataset.active);
    if (oNasGaleria[i]) {
      oNasGaleria[i].active = checkbox.checked;
      oznaczZmianeONas();
    }
    return;
  }

  const titleInput = e.target.closest("[data-title]");
  if (titleInput) {
    const i = Number(titleInput.dataset.title);
    if (oNasGaleria[i]) {
      oNasGaleria[i].title = titleInput.value;
      oznaczZmianeONas();
    }
    return;
  }

  const altInput = e.target.closest("[data-alt]");
  if (altInput) {
    const i = Number(altInput.dataset.alt);
    if (oNasGaleria[i]) {
      oNasGaleria[i].alt = altInput.value;
      oznaczZmianeONas();
    }
  }
});

// Wyczyść wyróżnienie błędu gdy user edytuje pole alt
qs("#lista-o-nas").addEventListener("input", (e) => {
  if (e.target.matches('input[data-alt]')) {
    e.target.style.borderColor = "";
  }
});

qs("#lista-o-nas").addEventListener("click", (e) => {
  // Preview image
  const img = e.target.closest("img");
  if (img && img.closest("[data-index]")) {
    const modal = qs("#o-nas-galeria-modal");
    const modalImg = qs("#o-nas-galeria-modal-obraz");
    if (modal && modalImg) {
      modalImg.src = img.src;
      modalImg.alt = img.alt;
      modal.hidden = false;
    }
    return;
  }

  // Move up
  let btn = e.target.closest("[data-move-up]");
  if (btn) {
    const i = Number(btn.dataset.moveUp);
    if (i > 0) {
      [oNasGaleria[i], oNasGaleria[i - 1]] = [oNasGaleria[i - 1], oNasGaleria[i]];
      normalizeOrderONas();
      oznaczZmianeONas();
      renderListeONasGaleria();
    }
    return;
  }

  // Move down
  btn = e.target.closest("[data-move-down]");
  if (btn) {
    const i = Number(btn.dataset.moveDown);
    if (i < oNasGaleria.length - 1) {
      [oNasGaleria[i], oNasGaleria[i + 1]] = [oNasGaleria[i + 1], oNasGaleria[i]];
      normalizeOrderONas();
      oznaczZmianeONas();
      renderListeONasGaleria();
    }
    return;
  }

  // Delete
  btn = e.target.closest("[data-usun]");
  if (!btn) return;
  const i = Number(btn.dataset.usun);
  if (oNasGaleria[i]) {
    oNasGaleria.splice(i, 1);
    normalizeOrderONas();
    oznaczZmianeONas();
    renderListeONasGaleria();
  }
});

const btnZapiszONas = qs("#zapisz-o-nas");
if (btnZapiszONas) {
  btnZapiszONas.addEventListener("click", zapiszONas);
} else {
  console.error("[DEBUG] ERROR: #zapisz-o-nas button not found!");
}

qs("#odrzuc-o-nas").addEventListener("click", async () => {
  oNasGaleria = JSON.parse(JSON.stringify(oNasGaleriaBase));
  oznaczZmianeONas(false);
  renderListeONasGaleria();
  pokazToast("Zmiany w galerii odrzucone.", "info");
});

qs("#dodaj-do-o-nas").addEventListener("click", potwierdzDodajDoONas);

// --- dane sprzedawcy (SPEC-012) ---------------------------------------------
// Ten sam wzorzec konfliktu co cennik: wersja z ostatniego wczytania + migawka danych
// sprzed edycji; serwer odrzuca zapis (409), gdy ktoś inny zapisał w międzyczasie.

let sprzedawcaBazowy = null;
let wersjaSprzedawcy = null;

function formularzSprzedawcy() {
  return qs("#formularz-sprzedawca");
}

function wypelnijSprzedawce(dane) {
  const f = formularzSprzedawcy();
  Object.entries(dane).forEach(([pole, wartosc]) => {
    if (f.elements[pole]) f.elements[pole].value = wartosc ?? "";
  });
}

function zbierzSprzedawce() {
  const f = formularzSprzedawcy();
  return Object.fromEntries(
    Array.from(f.elements).filter((el) => el.name).map((el) => [el.name, el.value])
  );
}

function pokazBledySprzedawcy(bledy) {
  const f = formularzSprzedawcy();
  f.querySelectorAll("label").forEach((label) => {
    label.classList.remove("niepoprawne");
    label.querySelector(".blad-pola")?.remove();
  });
  const bezPola = [];
  bledy.forEach(({ pole, komunikat }) => {
    const label = pole ? f.elements[pole]?.closest("label") : null;
    if (!label) {
      bezPola.push(`${pole ? `${pole}: ` : ""}${komunikat}`);
      return;
    }
    label.classList.add("niepoprawne");
    const info = document.createElement("span");
    info.className = "blad-pola";
    info.textContent = komunikat;
    label.appendChild(info);
  });
  return bezPola;
}

function oznaczSprzedawce(zmieniony) {
  qs("#sprzedawca-stan").textContent = zmieniony ? "niezapisane zmiany" : "";
}

async function wczytajSprzedawce() {
  const przycisk = qs("#zapisz-sprzedawca");
  try {
    const odp = await fetch("api/sprzedawca-wczytaj");
    const wynik = await odp.json();
    if (!odp.ok) throw new Error(wynik.komunikat || `HTTP ${odp.status}`);
    wypelnijSprzedawce(wynik.dane);
    sprzedawcaBazowy = JSON.parse(JSON.stringify(wynik.dane));
    wersjaSprzedawcy = wynik.wersja;
    pokazBledySprzedawcy([]);
    oznaczSprzedawce(false);
    przycisk.disabled = false;
  } catch (blad) {
    przycisk.disabled = true;
    pokazKomunikat(`Nie udało się wczytać danych sprzedawcy: ${Produkty.escape(blad.message)}`, "blad");
  }
}

formularzSprzedawcy().addEventListener("input", () => oznaczSprzedawce(true));

qs("#odrzuc-sprzedawca").addEventListener("click", async () => {
  await wczytajSprzedawce();
  pokazToast("Zmiany w danych sprzedawcy odrzucone.", "info");
});

qs("#zapisz-sprzedawca").addEventListener("click", async () => {
  const przycisk = qs("#zapisz-sprzedawca");
  przycisk.disabled = true;
  try {
    const odp = await fetch("api/sprzedawca-zapisz", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        wersja: wersjaSprzedawcy, bazowe_dane: sprzedawcaBazowy, dane: zbierzSprzedawce(),
      }),
    });
    const wynik = await odp.json();
    if (odp.ok && wynik.ok) {
      wypelnijSprzedawce(wynik.dane);
      sprzedawcaBazowy = JSON.parse(JSON.stringify(wynik.dane));
      wersjaSprzedawcy = wynik.wersja;
      pokazBledySprzedawcy([]);
      oznaczSprzedawce(false);
      pokazKomunikat("Zapisano dane sprzedawcy.", "sukces");
      return;
    }
    if (wynik.konflikt) {
      const roznice = Array.isArray(wynik.roznice) ? wynik.roznice : [];
      const lista = roznice.length
        ? `<ul>${roznice.map((r) => `<li>${Produkty.escape(r)}</li>`).join("")}</ul>`
        : "";
      pokazKomunikat(
        `${Produkty.escape(wynik.komunikat)}${lista}<br>` +
          "Kliknij „Odrzuć zmiany”, żeby wczytać najnowszą wersję, a potem wprowadź swoją zmianę ponownie.",
        "ostrzezenie"
      );
      return;
    }
    if (Array.isArray(wynik.bledy)) {
      const bezPola = pokazBledySprzedawcy(wynik.bledy);
      pokazKomunikat(
        "Nie zapisano — popraw zaznaczone pola." +
          (bezPola.length ? `<ul>${bezPola.map((b) => `<li>${Produkty.escape(b)}</li>`).join("")}</ul>` : ""),
        "blad"
      );
      return;
    }
    pokazKomunikat(`Nie udało się zapisać (HTTP ${odp.status}): ${Produkty.escape(wynik.komunikat || "serwer nie podał powodu")}`, "blad");
  } catch (blad) {
    pokazKomunikat(`Nie udało się zapisać danych sprzedawcy: ${Produkty.escape(blad.message)}`, "blad");
  } finally {
    przycisk.disabled = wersjaSprzedawcy === null;
  }
});

// Sekwencyjnie, nie rownolegle: formularz wydarzenia buduje <select> ze zdjeciami
// z listy, ktora przychodzi razem z cennikiem.
wczytaj().then(wczytajWydarzenia).then(wczytajGalerie).then(wczytajONasGaleria);
wczytajStatusSmtp();
wczytajSprzedawce();
