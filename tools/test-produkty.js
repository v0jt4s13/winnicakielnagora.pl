// Testy logiki cen i renderu karty. Uruchomienie: node tools/test-produkty.js
// Node nie jest zaleznoscia witryny - to opcjonalne narzedzie deweloperskie.
const fs = require("fs");
const Produkty = eval(fs.readFileSync(__dirname + "/../assets/js/produkty.js", "utf8") + ";Produkty");

let bledy = 0;
const sprawdz = (opis, warunek) => {
  console.log(`${warunek ? "OK  " : "BLAD"}  ${opis}`);
  if (!warunek) bledy++;
};

// SPEC-011: stawka VAT per pozycja i podsumowanie koszyka. Te same przypadki sprawdza
// tools/test-zamowienie.py po stronie serwera (sekcja "parytet") — zmieniaj je razem.
const PRZYPADKI_KOSZYKA = [
  { opis: "6 x 15,00 przy 5%", pozycje: [{ cena: 15, ilosc: 6, stawka: 0.05 }], suma: 90, vat: 4.29 },
  { opis: "12 x 15,00 przy 5%", pozycje: [{ cena: 15, ilosc: 12, stawka: 0.05 }], suma: 180, vat: 8.57 },
  { opis: "dwie stawki", pozycje: [{ cena: 15, ilosc: 2, stawka: 0.05 }, { cena: 47.2, ilosc: 1, stawka: 0.23 }],
    suma: 77.2, vat: 1.43 + 8.83 },
  { opis: "dwie pozycje, ta sama stawka", pozycje: [{ cena: 28.33, ilosc: 3, stawka: 0.23 }, { cena: 36, ilosc: 1, stawka: 0.23 }],
    suma: 120.99, vat: 22.62 },
];
for (const p of PRZYPADKI_KOSZYKA) {
  const w = Produkty.podsumujKoszyk(p.pozycje);
  sprawdz(`koszyk ${p.opis}: suma ${p.suma}`, w.suma === p.suma);
  sprawdz(`koszyk ${p.opis}: vat ${Produkty.zaokraglij(p.vat)}`, w.vat === Produkty.zaokraglij(p.vat));
}
sprawdz("stawkaPozycji: wlasna stawka", Produkty.stawkaPozycji({ stawka_vat: 0.05 }, 0.23) === 0.05);
sprawdz("stawkaPozycji: zerowa stawka nie wpada w domyslna", Produkty.stawkaPozycji({ stawka_vat: 0 }, 0.23) === 0);
sprawdz("stawkaPozycji: brak = globalna", Produkty.stawkaPozycji({}, 0.23) === 0.23);
sprawdz("netto ze stawki pozycji",
  Math.abs(Produkty.policzCeny({ cena_brutto: 15, rabat_procent: 0, stawka_vat: 0.05 }, 0.23).netto - 15 / 1.05) < 1e-9);
sprawdz("karta: netto ze stawki pozycji (14.29 zl)",
  Produkty.renderProductCard({ id: "s", nazwa: "Sok", kategoria: "Soki", pojemnosc_ml: 750, cena_brutto: 15,
    rabat_procent: 0, stawka_vat: 0.05, dostepne: true, opis: "x", zdjecie: "z" }, 0.23).includes("netto:</span> 14.29 zł"));

// promocja: cena_brutto 65.00 (regularna) przy rabacie 10% => do zaplaty 58.50, netto 47.56
const promo = { id: "monarch-2023", nazwa: "Monarch", odmiany_slug: ["monarch"], kategoria: "Czerwone",
  rocznik: 2023, alkohol: 12.5, pojemnosc_ml: 750, cena_brutto: 65, rabat_procent: 10,
  dostepne: true, opis: "Wyraziste czerwone.", zdjecie: "monarch-kieliszek-01" };
const c = Produkty.policzCeny(promo, 0.23);
sprawdz("cena promocyjna = 58.50", c.brutto === 58.5);
sprawdz("netto = cena promocyjna / 1.23", Math.abs(c.netto - 58.50 / 1.23) < 1e-9);
sprawdz("cena sprzed rabatu = cena_brutto", c.przedRabatem === 65);
sprawdz("promocja rozpoznana", c.promocja === true);
sprawdz("40 zl -10% = 36.00", Produkty.policzCeny({ cena_brutto: 40, rabat_procent: 10 }, 0.23).brutto === 36);
sprawdz("zaokraglenie do grosza", Produkty.policzCeny({ cena_brutto: 33.33, rabat_procent: 15 }, 0.23).brutto === 28.33);

const html = Produkty.renderProductCard(promo, 0.23);
sprawdz("badge -10%", html.includes(">-10%<"));
sprawdz("przekreslona cena 65.00 zl", html.includes("line-through") && html.includes("65.00 zł"));
sprawdz("cena promocyjna w text-ring", html.includes('text-3xl font-bold text-ring">58.50 zł'));
sprawdz("netto wyliczone", html.includes('netto-cena text-muted-foreground"><span class="netto-etykieta">netto:</span> 47.56 zł'));
sprawdz("data-price z brutto", html.includes('data-price="58.50"'));
sprawdz("data-promo=true", html.includes('data-promo="true"'));
sprawdz("brak martwych atrybutow", !html.includes("data-price-net") && !html.includes("data-discount"));
sprawdz("link do strony odmiany", html.includes('href="./wina/monarch.html"'));
const dwa = Produkty.renderProductCard({ ...promo, odmiany_slug: ["monarch", "seyval-blanc"] }, 0.23);
sprawdz("dwa chipy szczepu z linkami",
  dwa.includes('href="./wina/monarch.html"') && dwa.includes('href="./wina/seyval-blanc.html"') &&
  dwa.includes(">Seyval Blanc</a>"));
for (const [nazwa, wino] of [["brak pola", { ...promo, odmiany_slug: undefined }], ["pusta lista", { ...promo, odmiany_slug: [] }]]) {
  const h = Produkty.renderProductCard(wino, 0.23);
  sprawdz(`${nazwa}: brak wiersza szczepu`, !h.includes("Szczep:") && !h.includes("chip-link"));
}
sprawdz("miniatura -sm", html.includes("monarch-kieliszek-01-sm.jpg"));

const butelka = { ...promo, zdjecie_sklep: "butelki/dziki_owoc-monarch-2024-czerwone-polwytrawne.jpg" };
const htmlButelka = Produkty.renderProductCard(butelka, 0.23);
sprawdz("bezpośrednie zdjęcie butelki",
  htmlButelka.includes("attached_assets/butelki/dziki_owoc-monarch-2024-czerwone-polwytrawne.jpg"));

// bez promocji
const zwykle = { ...promo, id: "x", rabat_procent: 0, cena_brutto: 59 };
const html2 = Produkty.renderProductCard(zwykle, 0.23);
sprawdz("bez promocji: brak przekreslenia", !html2.includes("line-through"));
sprawdz("bez promocji: cena w text-foreground", html2.includes("text-3xl font-bold text-foreground"));
sprawdz("bez promocji: data-promo=false", html2.includes('data-promo="false"'));

// sok bez rocznika i alkoholu
const sok = { id: "sok", nazwa: "Sok z białych winogron", odmiany_slug: ["soki"], kategoria: "Soki",
  pojemnosc_ml: 500, cena_brutto: 18, rabat_procent: 0, dostepne: true, opis: "100% soku.",
  zdjecie: "winnica-butelka-biale-01" };
const html3 = Produkty.renderProductCard(sok, 0.23);
sprawdz("sok: brak 'Rocznik'", !html3.includes("Rocznik"));
sprawdz("sok: brak '% alk.'", !html3.includes("alk."));
sprawdz("sok: brak wiersza szczepu", !html3.includes("Szczep:") && !html3.includes("chip-link"));
sprawdz("1000 ml jako 1 l", Produkty.opisPodtytul({ pojemnosc_ml: 1000 }).includes("1 l"));
sprawdz("1500 ml jako 1,5 l", Produkty.opisPodtytul({ pojemnosc_ml: 1500 }).includes("1,5 l"));
sprawdz("999 ml zostaje w ml", Produkty.opisPodtytul({ pojemnosc_ml: 999 }).includes("999 ml"));
sprawdz("sok: pojemnosc widoczna", html3.includes("500 ml"));

// ucieczka znakow specjalnych w danych z pliku
const zlosliwe = { ...promo, id: "y", nazwa: '<script>alert(1)</script>' };
sprawdz("HTML w danych jest escapowany",
  !Produkty.renderProductCard(zlosliwe, 0.23).includes("<script>alert"));

// przycisk koszyka wylaczany dla podgladu w panelu
sprawdz("podglad bez przycisku koszyka",
  !Produkty.renderProductCard(promo, 0.23, { przyciskKoszyka: false }).includes("data-add-to-cart"));

console.log(bledy === 0 ? "\nWSZYSTKIE TESTY PRZESZLY" : `\n${bledy} TESTOW NIE PRZESZLO`);
process.exit(bledy === 0 ? 0 : 1);
