const themeStyles = {
  classic: {
    name: "Classic Burgundy",
    colorScheme: "light",
    vars: {
      "--background": "50 5% 98%",
      "--foreground": "0 0% 18%",
      "--border": "39 10% 88%",
      "--card": "39 15% 96%",
      "--card-foreground": "0 0% 18%",
      "--card-border": "39 12% 92%",
      "--sidebar": "39 18% 94%",
      "--sidebar-foreground": "0 0% 18%",
      "--sidebar-border": "39 15% 90%",
      "--sidebar-primary": "0 100% 27%",
      "--sidebar-primary-foreground": "39 77% 95%",
      "--sidebar-accent": "39 20% 88%",
      "--sidebar-accent-foreground": "0 0% 18%",
      "--sidebar-ring": "43 74% 49%",
      "--popover": "39 22% 92%",
      "--popover-foreground": "0 0% 18%",
      "--popover-border": "39 18% 88%",
      "--primary": "0 100% 27%",
      "--primary-foreground": "39 77% 95%",
      "--secondary": "39 25% 86%",
      "--secondary-foreground": "0 0% 18%",
      "--muted": "39 20% 90%",
      "--muted-foreground": "0 0% 35%",
      "--accent": "39 25% 88%",
      "--accent-foreground": "0 0% 18%",
      "--destructive": "0 84% 45%",
      "--destructive-foreground": "0 0% 98%",
      "--input": "0 0% 65%",
      "--ring": "43 74% 49%",
      "--age-gate-accent": "43 74% 49%",
      "--age-gate-accent-foreground": "0 100% 27%"
    }
  },
  dark: {
    name: "Dark",
    colorScheme: "dark",
    vars: {
      "--background": "225 12% 8%",
      "--foreground": "40 20% 94%",
      "--border": "220 10% 24%",
      "--card": "225 11% 11%",
      "--card-foreground": "40 20% 94%",
      "--card-border": "220 10% 19%",
      "--sidebar": "225 12% 10%",
      "--sidebar-foreground": "40 20% 94%",
      "--sidebar-border": "220 10% 20%",
      "--sidebar-primary": "38 60% 54%",
      "--sidebar-primary-foreground": "225 14% 8%",
      "--sidebar-accent": "220 10% 18%",
      "--sidebar-accent-foreground": "40 20% 94%",
      "--sidebar-ring": "38 70% 58%",
      "--popover": "225 12% 12%",
      "--popover-foreground": "40 20% 94%",
      "--popover-border": "220 10% 22%",
      "--primary": "220 11% 16%",
      "--primary-foreground": "40 20% 96%",
      "--secondary": "220 10% 17%",
      "--secondary-foreground": "40 15% 92%",
      "--muted": "220 9% 14%",
      "--muted-foreground": "215 12% 68%",
      "--accent": "220 10% 20%",
      "--accent-foreground": "40 20% 96%",
      "--destructive": "0 68% 46%",
      "--destructive-foreground": "0 0% 98%",
      "--input": "220 10% 35%",
      "--ring": "38 70% 58%",
      "--age-gate-accent": "38 70% 58%",
      "--age-gate-accent-foreground": "225 14% 8%"
    }
  }
};

// Koszyk: id → { id, quantity }. Nazwa, cena i zdjęcie zawsze z cennika (SPEC-011) —
// cena z karty w DOM nie jest źródłem prawdy, serwer i tak przelicza zamówienie.
const cart = new Map();
// P1 w SPEC-011: koszyk zapamiętany w przeglądarce (same id + ilość). `false` = tylko pamięć.
const KOSZYK_TRWALY = true;
const KLUCZ_KOSZYKA = "winnica-koszyk";
const MAX_ILOSC = 99;

// Cennik z data/wina.json — jedyne źródło asortymentu i cen.
// Patrz .ai/standards/content/wina-json.md
let cennik = null;
const STAWKA_VAT_DOMYSLNA = 0.23;

// Sekcja win działa w dwóch etapach (decyzja Właściciela 2026-09-07, TODO.maybefuture.md #38):
//  - SKLEP_WLACZONY  → wczytanie cennika, renderKategorie, renderSklep, initFilters.
//                      Dziś `true`: sekcja #sklep to widoczny „Cennik" — lista win z cenami.
//  - KOSZYK_WLACZONY → initCart() + initZamowienie() na sklep.html (SPEC-011).
//                      Włączone 2026-12-03. „Dodaj” dostają jednak TYLKO pozycje z
//                      `sprzedaz_online: true` w cenniku (panel) — bez tego sklep wygląda
//                      jak cennik, a widać tylko pusty koszyk w nagłówku.
// Procedura startu sprzedaży: SPEC-011, sekcja 8; flagi: GUARDRAILS → granica #6.
const SKLEP_WLACZONY = true;

// Dostęp testowy (decyzja 2026-12-08): koszyk i płatności (także online, SPEC-014) widzi
// tylko ten, kto wszedł przez adres z `?koszyk=test` — dostaje ciasteczko sesyjne (znika po
// zamknięciu przeglądarki). `?koszyk=koniec` je usuwa. To ukrycie, nie uwierzytelnienie:
// serwer sprawdza to samo ciasteczko w POST api/zamowienie (`zamowienia.dostep_dozwolony`).
// Start sprzedaży dla wszystkich = KOSZYK_TYLKO_TEST = false tutaj
// i ZAMOWIENIA_TYLKO_TEST = False w zamowienia.py (zawsze razem).
const KOSZYK_TYLKO_TEST = false;
const CIASTECZKO_TESTU = "winnica-koszyk-test";

function dostepTestowyKoszyka() {
  const parametr = new URLSearchParams(window.location.search).get("koszyk");
  const atrybuty = `; path=/; SameSite=Lax${window.location.protocol === "https:" ? "; Secure" : ""}`;
  if (parametr === "test") document.cookie = `${CIASTECZKO_TESTU}=test${atrybuty}`;
  if (parametr === "koniec") document.cookie = `${CIASTECZKO_TESTU}=${atrybuty}; Max-Age=0`;
  return document.cookie.split("; ").includes(`${CIASTECZKO_TESTU}=test`);
}

const KOSZYK_WLACZONY = !KOSZYK_TYLKO_TEST || dostepTestowyKoszyka();

// Korzen witryny liczony z adresu tego skryptu (assets/js/main.js). Dzieki temu
// te same pliki dzialaja na stronie glownej i w podkatalogu wina/, a takze gdyby
// witryna kiedys stanela w podkatalogu domeny.
const KORZEN = (() => {
  const skrypt = document.querySelector('script[src$="main.js"]');
  return skrypt ? new URL("../../", skrypt.src).href : "/";
})();

function stawkaVat() {
  return cennik?.stawka_vat ?? STAWKA_VAT_DOMYSLNA;
}

const qs = (sel) => document.querySelector(sel);
const qsa = (sel) => Array.from(document.querySelectorAll(sel));

function initAgeGate() {
  const gate = qs("#age-gate");
  if (!gate || document.documentElement.classList.contains("age-gate-verified")) {
    if (gate) gate.hidden = true;
    return;
  }

  const confirmButton = qs("#age-gate-yes");
  const declineButton = qs("#age-gate-no");
  const message = qs("#age-gate-message");
  const title = qs("#age-gate-title");
  const description = qs("#age-gate-description");
  const underageDescription = qs("#age-gate-underage-description");
  const card = qs("#age-gate-card");
  const carousel = qs("#age-gate-carousel");
  const carouselImage = qs("#age-gate-carousel-image");
  const carouselTitle = qs("#age-gate-carousel-title");
  const carouselDescription = qs("#age-gate-carousel-description");
  const carouselCounter = qs("#age-gate-carousel-counter");
  const carouselSlides = [
    {
      filename: "agerestriction-under18-story-01.png",
      title: "1. Sok z winogron - składniki i proporcje",
      description: "Zbierz dojrzałe, najlepiej ciemne winogrona. Na 1 kg owoców dodaj ok. 100-150 ml wody, a cukier - opcjonalnie - 0-100 g zależnie od ich słodyczy."
    },
    {
      filename: "agerestriction-under18-story-02.png",
      title: "2. Przygotowanie owoców winogron",
      description: "Oderwij winogrona od gałązek, odrzuć zepsute lub niedojrzałe owoce i dokładnie opłucz je w zimnej wodzie."
    },
    {
      filename: "agerestriction-under18-story-03.png",
      title: "3. Gotowanie owoców, doprawianie i pasteryzacja",
      description: "Podgrzewaj owoce z niewielką ilością wody, rozgniataj je tłuczkiem i gotuj na małym ogniu, aż całkowicie się rozpadną."
    },
    {
      filename: "agerestriction-under18-story-04.png",
      title: "4. Poczekaj 10-5 min aż owoce się rozpadną",
      description: "Podgrzewaj owoce z niewielką ilością wody, rozgniataj je tłuczkiem i gotuj na małym ogniu, aż całkowicie się rozpadną."
    },
    {
      filename: "agerestriction-under18-story-05.png",
      title: "5. Filtrowanie rozgotowanej masy owocowej",
      description: "Przelej gorącą masę przez gęste sitko z gazą, zostaw do ostygnięcia i dokładnie wyciśnij pozostały miąższ."
    },
    {
      filename: "agerestriction-under18-story-06.png",
      title: "6. Degustuj i ciesz się smakiem",
      description: "Teraz możesz się już zająć zaproszeniem znajomych na degustacją Twojego soku winogronowego."
    }
  ];
  const previouslyFocused = document.activeElement;
  let carouselTimer = null;

  const carouselSource = (slide) => `${KORZEN}attached_assets/photos/age-restriction/${slide.filename}`;

  const stopCarousel = () => {
    if (carouselTimer === null) return;
    window.clearInterval(carouselTimer);
    carouselTimer = null;
  };

  const startCarousel = () => {
    if (!carousel || !carouselImage || carouselSlides.length === 0) return;

    let slideIndex = 0;
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const showSlide = (index, animate = true) => {
      const update = () => {
        const slide = carouselSlides[index];
        carouselImage.src = carouselSource(slide);
        carouselImage.alt = `${slide.title} - historia powstawania soku z winogron`;
        if (carouselTitle) carouselTitle.textContent = slide.title;
        if (carouselDescription) carouselDescription.textContent = slide.description;
        if (carouselCounter) carouselCounter.textContent = `${index + 1} / ${carouselSlides.length}`;
        carouselImage.classList.remove("age-gate__carousel-image--fade");
      };

      if (!animate || reducedMotion) {
        update();
        return;
      }

      carouselImage.classList.add("age-gate__carousel-image--fade");
      window.setTimeout(update, 180);
    };

    carouselSlides.forEach((slide) => {
      const image = new Image();
      image.src = carouselSource(slide);
    });
    carousel.hidden = false;
    carousel.tabIndex = 0;
    card?.classList.add("age-gate__card--carousel");
    showSlide(slideIndex, false);
    carouselTimer = window.setInterval(() => {
      slideIndex = (slideIndex + 1) % carouselSlides.length;
      showSlide(slideIndex);
    }, 3000);
  };

  const confirmAge = () => {
    stopCarousel();
    try {
      localStorage.setItem("winnica-age-verified", "true");
    } catch (_) {
      // Brak dostepu do localStorage nie powinien blokowac jednorazowego wejscia.
    }
    document.documentElement.classList.remove("age-gate-pending");
    document.documentElement.classList.add("age-gate-verified");
    gate.hidden = true;
    previouslyFocused?.focus?.();
  };

  const declineAge = () => {
    if (!carousel || carouselTimer !== null) return;
    if (title) title.textContent = "Wróć do nas, gdy będziesz pełnoletni.";
    if (description) description.textContent = "";
    if (underageDescription) underageDescription.hidden = false;
    if (message) message.hidden = true;
    if (confirmButton) confirmButton.hidden = true;
    if (declineButton) declineButton.hidden = true;
    startCarousel();
    carousel.focus();
  };

  confirmButton?.addEventListener("click", confirmAge);
  declineButton?.addEventListener("click", declineAge);
  gate.addEventListener("keydown", (event) => {
    if (event.key !== "Tab") return;
    const focusable = [confirmButton, declineButton, carousel].filter((element) => element && !element.hidden);
    if (focusable.length === 0) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  });

  confirmButton?.focus();
}

function setTheme(style, persist = true) {
  const theme = themeStyles[style];
  if (!theme) return;
  const root = document.documentElement;
  Object.entries(theme.vars).forEach(([key, value]) => root.style.setProperty(key, value));
  root.style.colorScheme = theme.colorScheme;
  if (persist) localStorage.setItem("winery-style", style);
  updateStyleMenu(style);
}

function updateStyleMenu(style) {
  qsa(".style-option").forEach((btn) => {
    const isActive = btn.dataset.style === style;
    btn.querySelector("svg")?.classList.toggle("hidden", !isActive);
  });
}

function preferredTheme() {
  const saved = localStorage.getItem("winery-style");
  return themeStyles[saved] ? saved : "classic";
}

function initStyleSwitcher() {
  const trigger = qs("#style-trigger");
  const menu = qs("#style-menu");
  setTheme(preferredTheme(), false);

  trigger?.addEventListener("click", () => {
    menu?.classList.toggle("hidden");
  });

  document.addEventListener("click", (e) => {
    if (!menu || !trigger) return;
    if (menu.contains(e.target) || trigger.contains(e.target)) return;
    menu.classList.add("hidden");
  });

  qsa(".style-option").forEach((btn) =>
    btn.addEventListener("click", () => {
      const style = btn.dataset.style;
      if (style) {
        setTheme(style);
        menu?.classList.add("hidden");
      }
    })
  );
}

function heroPeriodForHour(hour) {
  if (!Number.isInteger(hour) || hour < 0 || hour > 23) return null;
  if (hour >= 6 && hour < 12) return "poranek";
  if (hour >= 12 && hour < 18) return "dzien";
  if (hour >= 18 && hour < 22) return "zachod";
  return "noc";
}

function wineryHour() {
  try {
    const parts = new Intl.DateTimeFormat("en-GB", {
      timeZone: "Europe/Warsaw",
      hour: "numeric",
      hourCycle: "h23"
    }).formatToParts(new Date());
    const hour = Number.parseInt(parts.find((part) => part.type === "hour")?.value, 10);
    if (Number.isInteger(hour) && hour >= 0 && hour <= 23) return hour;
  } catch (_) {
    // Starsza przeglądarka może nie znać stref IANA — wtedy używamy czasu urządzenia.
  }
  return new Date().getHours();
}

/** Pora wymuszona adresem (?hero=noc) — narzedzie testowe, patrz initPrzelacznikHero. */
function wymuszonaPoraHero() {
  const zadana = new URLSearchParams(location.search).get("hero");
  return ["poranek", "dzien", "zachod", "noc"].includes(zadana) ? zadana : null;
}

/** Ciemny motyw po zmroku.
 *
 * Celowo osobno od initHeroImage: podstrony odmian laduja ten sam skrypt, ale nie maja
 * <img id="hero-image">, wiec logika wpieta w inicjalizator zdjecia nigdy sie tam nie
 * wykonywala i po zmroku strona glowna byla ciemna, a kazda podstrona jasna.
 */
function initTimeTheme() {
  const wymuszona = wymuszonaPoraHero();
  let poprzedniaPora = null;

  function zastosuj() {
    const pora = wymuszona || heroPeriodForHour(wineryHour());
    // Bez zmiany pory nie ruszamy motywu — dzieki temu wybor z menu stylu zlozony
    // w trakcie nocy zostaje na ekranie az do switu.
    if (!pora || pora === poprzedniaPora) return;
    const bylaNoc = poprzedniaPora === "noc";
    poprzedniaPora = pora;
    if (pora === "noc") setTheme("dark", false);
    else if (bylaNoc) setTheme(preferredTheme(), false);
  }

  zastosuj();
  // Przy wymuszonej porze zegar jest zbedny — inaczej po minucie nadpisalby wybor.
  if (!wymuszona) window.setInterval(zastosuj, 60_000);
}

function initHeroImage() {
  const image = qs("#hero-image");
  if (!image) return;

  const wymuszona = wymuszonaPoraHero();

  const fallbackSrc = image.dataset.fallbackSrc;
  let selectedSrc = null;
  let failedSrc = null;

  image?.addEventListener("error", () => {
    const currentSrc = image.getAttribute("src");
    if (!currentSrc || currentSrc === fallbackSrc) return;
    failedSrc = currentSrc;
    if (fallbackSrc) image.setAttribute("src", fallbackSrc);
  });

  function updateImage() {
    const period = wymuszona || heroPeriodForHour(wineryHour());
    const nextSrc = period ? image.dataset[`${period}Src`] : null;
    if (!nextSrc) return;

    if (nextSrc !== selectedSrc) {
      selectedSrc = nextSrc;
      failedSrc = null;
    }
    if (nextSrc !== failedSrc && image.getAttribute("src") !== nextSrc) {
      image.setAttribute("src", nextSrc);
    }
  }

  updateImage();
  // Przy wymuszonej porze zegar jest zbedny — inaczej po minucie nadpisalby wybor.
  if (!wymuszona) window.setInterval(updateImage, 60_000);
}

/** Wejście na stronę z kotwicą (np. z podstrony na index.html#wydarzenia).
 *
 * Przeglądarka skacze do kotwicy zanim dojdą zdjęcia i treść doładowywana skryptami (galeria,
 * karuzela pokoi, wydarzenia), więc wysokość strony nad celem rośnie i sekcja ląduje pod ekranem.
 * Przez kilka sekund korygujemy pozycję przy każdej zmianie układu — do pierwszego ruchu
 * użytkownika. `behavior: "instant"`, bo `scroll-behavior: smooth` na :root animowałby korektę.
 */
function initKotwicaPoZaladowaniu() {
  if (!location.hash) return;
  let cel = null;
  try { cel = qs(location.hash); } catch (_) { return; }
  if (!cel) return;

  const koniec = () => {
    obserwator.disconnect();
    ["wheel", "touchstart", "keydown", "pointerdown"].forEach((z) => window.removeEventListener(z, koniec));
    window.clearTimeout(limit);
  };
  const obserwator = new ResizeObserver(() => cel.scrollIntoView({ behavior: "instant", block: "start" }));
  obserwator.observe(document.body);
  ["wheel", "touchstart", "keydown", "pointerdown"].forEach((z) => window.addEventListener(z, koniec, { passive: true }));
  const limit = window.setTimeout(koniec, 5000);
}

function initScrollReveal() {
  const root = document.documentElement;
  const blocks = qsa("[data-reveal]");

  function revealAll() {
    blocks.forEach((block) => block.classList.add("is-visible"));
    root.classList.remove("reveal-pending", "reveal-ready");
  }

  if (blocks.length === 0) {
    root.classList.remove("reveal-pending");
    return;
  }

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (reducedMotion.matches || !("IntersectionObserver" in window)) {
    revealAll();
    return;
  }

  const hashTarget = location.hash ? qs(location.hash) : null;
  if (hashTarget) {
    blocks
      .filter((block) => hashTarget.contains(block) || block.contains(hashTarget))
      .forEach((block) => block.classList.add("is-visible"));
  }

  let observer;
  try {
    observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        });
      },
      // threshold 0, nie ułamek wysokości: wysoki blok (lista kart) przy niskim oknie nigdy
      // nie osiągał 8% widoczności i zostawał przezroczysty.
      { rootMargin: "0px", threshold: 0 }
    );

    blocks
      .filter((block) => !block.classList.contains("is-visible"))
      .forEach((block) => observer.observe(block));
    root.classList.add("reveal-ready");
    root.classList.remove("reveal-pending");

    const handleMotionChange = (event) => {
      if (!event.matches) return;
      observer.disconnect();
      revealAll();
      reducedMotion.removeEventListener?.("change", handleMotionChange);
    };
    reducedMotion.addEventListener?.("change", handleMotionChange);
  } catch (_error) {
    observer?.disconnect();
    revealAll();
  }
}

function initNavigation() {
  const mobileToggle = qs("#mobile-menu-toggle");
  const mobileMenu = qs("#mobile-menu");

  const bezAnimacji = window.matchMedia("(prefers-reduced-motion: reduce)");

  qsa("[data-scroll]").forEach((link) => {
    link.addEventListener("click", (e) => {
      // Nawigacja to teraz <a href="#sekcja"> — indeksowalna i obsługiwana klawiaturą.
      // data-scroll został jako marker „przewiń płynnie"; bez JS zadziała natywny skok.
      const target = link.getAttribute("data-scroll") || link.getAttribute("href");
      const el = target && target.startsWith("#") ? qs(target) : null;
      if (!el) return;
      e.preventDefault();
      // Najpierw zwiń menu mobilne (siedzi w <nav sticky>), żeby układ się ustalił,
      // zanim scrollIntoView policzy cel — inaczej płynne przewijanie przestrzeliwuje
      // o wysokość menu i <h2> ląduje nad belką (widoczne tylko <768px).
      mobileMenu?.classList.add("hidden");
      const icon = mobileToggle?.querySelector("use");
      if (icon) icon.setAttribute("href", "#icon-menu");
      el.scrollIntoView({ behavior: bezAnimacji.matches ? "auto" : "smooth" });
      history.replaceState(null, "", target);
    });
  });

  mobileToggle?.addEventListener("click", () => {
    const opened = mobileMenu?.classList.toggle("hidden");
    const icon = mobileToggle.querySelector("use");
    if (icon) icon.setAttribute("href", opened ? "#icon-menu" : "#icon-close");
  });
}

function initFilters() {
  const categorySelect = qs("#category-select");
  const priceMin = qs("#price-min");
  const priceMax = qs("#price-max");
  const priceMinLabel = qs("#price-min-label");
  const priceMaxLabel = qs("#price-max-label");
  const promoOnly = qs("#promo-only");
  const clearBtn = qs("#clear-filters");
  const activeFilters = qs("#active-filters");
  const filterCategory = qs("#filter-category");
  const filterPromo = qs("#filter-promo");
  const rangeHighlight = qs("#range-highlight");
  const noProducts = qs("#no-products");
  const products = qsa(".product-card");

  // Granice suwaka biorą się z danych, nie z zaszytego 0–100 (TODO.md #2).
  const zakres = zakresCen();
  [priceMin, priceMax].forEach((input) => {
    if (!input) return;
    input.min = String(zakres.min);
    input.max = String(zakres.max);
  });
  if (priceMin) priceMin.value = String(zakres.min);
  if (priceMax) priceMax.value = String(zakres.max);
  if (priceMinLabel) priceMinLabel.textContent = String(zakres.min);
  if (priceMaxLabel) priceMaxLabel.textContent = String(zakres.max);

  function procent(wartosc) {
    const rozpietosc = zakres.max - zakres.min;
    return rozpietosc > 0 ? ((wartosc - zakres.min) / rozpietosc) * 100 : 0;
  }

  function updateHighlight() {
    if (!priceMin || !priceMax || !rangeHighlight) return;
    const minPercent = procent(Number(priceMin.value));
    const maxPercent = procent(Number(priceMax.value));
    rangeHighlight.style.background = `linear-gradient(to right, hsl(var(--secondary)) 0%, hsl(var(--secondary)) ${minPercent}%, hsl(var(--primary)) ${minPercent}%, hsl(var(--primary)) ${maxPercent}%, hsl(var(--secondary)) ${maxPercent}%, hsl(var(--secondary)) 100%)`;
  }

  function toggleBadge(el, visible, label) {
    if (!el) return;
    el.classList.toggle("hidden", !visible);
    if (visible && label) {
      const textHolder = el.querySelector("span");
      if (textHolder) textHolder.textContent = label;
    }
  }

  function applyFilters() {
    const category = categorySelect?.value || "Wszystkie";
    const min = Number(priceMin?.value ?? zakres.min);
    const max = Number(priceMax?.value ?? zakres.max);
    const promo = promoOnly?.checked || false;

    let visible = 0;
    products.forEach((card) => {
      const price = Number(card.dataset.price || 0);
      const cardCategory = card.dataset.category || "";
      const isPromo = card.dataset.promo === "true";
      const matchesCategory = category === "Wszystkie" || cardCategory === category;
      const matchesPrice = price >= min && price <= max;
      const matchesPromo = !promo || isPromo;
      const shouldShow = matchesCategory && matchesPrice && matchesPromo;
      card.classList.toggle("hidden", !shouldShow);
      if (shouldShow) visible += 1;
    });

    const hasFilters =
      category !== "Wszystkie" || promo || min > zakres.min || max < zakres.max;
    clearBtn?.classList.toggle("hidden", !hasFilters);
    activeFilters?.classList.toggle("hidden", !hasFilters);
    toggleBadge(filterCategory, category !== "Wszystkie", category);
    toggleBadge(filterPromo, promo, "Promocje");
    noProducts?.classList.toggle("hidden", visible > 0);
  }

  function handleRangeChange(e) {
    if (!priceMin || !priceMax || !priceMinLabel || !priceMaxLabel) return;
    let min = Number(priceMin.value);
    let max = Number(priceMax.value);
    if (min > max) {
      if (e.target === priceMin) priceMax.value = String(min);
      else priceMin.value = String(max);
      min = Number(priceMin.value);
      max = Number(priceMax.value);
    }
    priceMinLabel.textContent = min.toString();
    priceMaxLabel.textContent = max.toString();
    updateHighlight();
    applyFilters();
  }

  priceMin?.addEventListener("input", handleRangeChange);
  priceMax?.addEventListener("input", handleRangeChange);
  priceMin?.addEventListener("change", handleRangeChange);
  priceMax?.addEventListener("change", handleRangeChange);

  categorySelect?.addEventListener("change", applyFilters);
  promoOnly?.addEventListener("change", applyFilters);

  clearBtn?.addEventListener("click", () => {
    if (categorySelect) categorySelect.value = "Wszystkie";
    if (priceMin) priceMin.value = String(zakres.min);
    if (priceMax) priceMax.value = String(zakres.max);
    if (promoOnly) promoOnly.checked = false;
    priceMinLabel && (priceMinLabel.textContent = String(zakres.min));
    priceMaxLabel && (priceMaxLabel.textContent = String(zakres.max));
    updateHighlight();
    applyFilters();
  });

  filterCategory?.querySelector("button")?.addEventListener("click", () => {
    if (categorySelect) categorySelect.value = "Wszystkie";
    applyFilters();
  });

  filterPromo?.querySelector("button")?.addEventListener("click", () => {
    if (promoOnly) promoOnly.checked = false;
    applyFilters();
  });

  updateHighlight();
  applyFilters();
}

/** Czy pozycję można zamówić przez stronę (SPEC-011: flaga koszyka + `sprzedaz_online`). */
function sprzedawana(wino) {
  return KOSZYK_WLACZONY && Boolean(wino) && wino.dostepne !== false && wino.sprzedaz_online === true;
}

function winoWgId(id) {
  return (cennik?.wina || []).find((wino) => wino.id === id) || null;
}

/** Pozycje koszyka z danymi z cennika; pomija te, których nie da się już zamówić. */
function pozycjeKoszyka() {
  return Array.from(cart.values())
    .map(({ id, quantity }) => {
      const wino = winoWgId(id);
      if (!sprzedawana(wino)) return null;
      return {
        id,
        quantity,
        wino,
        cena: Produkty.policzCeny(wino, stawkaVat()).brutto,
        stawka: Produkty.stawkaPozycji(wino, stawkaVat()),
        zdjecie: Produkty.sciezkaZdjecia(wino, `${KORZEN}attached_assets/photos/`),
      };
    })
    .filter(Boolean);
}

function zapiszKoszyk() {
  if (!KOSZYK_TRWALY) return;
  try {
    if (cart.size === 0) {
      localStorage.removeItem(KLUCZ_KOSZYKA);
      return;
    }
    const pozycje = {};
    cart.forEach(({ id, quantity }) => { pozycje[id] = quantity; });
    localStorage.setItem(KLUCZ_KOSZYKA, JSON.stringify({ v: 1, pozycje }));
  } catch (_) {
    // Brak dostępu do localStorage (tryb prywatny) — koszyk działa dalej w pamięci.
  }
}

/** Przywraca koszyk; zwraca nazwy pozycji, które wypadły (niedostępne lub spoza sprzedaży). */
function wczytajKoszyk() {
  if (!KOSZYK_TRWALY) return [];
  let zapis = null;
  try {
    zapis = JSON.parse(localStorage.getItem(KLUCZ_KOSZYKA) || "null");
  } catch (_) {
    zapis = null;
  }
  if (!zapis) return [];
  if (zapis.v !== 1 || typeof zapis.pozycje !== "object" || zapis.pozycje === null) {
    try { localStorage.removeItem(KLUCZ_KOSZYKA); } catch (_) { /* jw. */ }
    return [];
  }
  const usuniete = [];
  Object.entries(zapis.pozycje).forEach(([id, ilosc]) => {
    if (!Number.isInteger(ilosc) || ilosc < 1) return;
    const wino = winoWgId(id);
    if (!sprzedawana(wino)) {
      usuniete.push(wino?.nazwa || id);
      return;
    }
    cart.set(id, { id, quantity: Math.min(ilosc, MAX_ILOSC) });
  });
  zapiszKoszyk();
  return usuniete;
}

function komunikatKoszyka(nazwy) {
  const el = qs("#cart-komunikat");
  if (!el) return;
  el.textContent = nazwy.length
    ? `Niektóre produkty nie są już dostępne i zostały usunięte z koszyka: ${nazwy.join(", ")}.`
    : "";
  el.hidden = nazwy.length === 0;
}

function renderCart() {
  const itemsWrap = qs("#cart-items");
  const emptyState = qs("#cart-empty");
  const summary = qs("#cart-summary");
  const countLabel = qs("#cart-count");
  const itemsCount = qs("#cart-items-count");
  const taxEl = qs("#cart-tax");
  const totalEl = qs("#cart-total");

  const items = pozycjeKoszyka();
  const totalItems = items.reduce((sum, item) => sum + item.quantity, 0);
  const { suma, vat } = Produkty.podsumujKoszyk(
    items.map((item) => ({ cena: item.cena, ilosc: item.quantity, stawka: item.stawka }))
  );

  if (countLabel) {
    if (totalItems > 0) {
      countLabel.textContent = String(totalItems);
      countLabel.classList.remove("hidden");
      countLabel.classList.add("flex");
    } else {
      countLabel.classList.add("hidden");
      countLabel.classList.remove("flex");
    }
  }

  if (itemsCount) itemsCount.textContent = `(${items.length})`;
  if (taxEl) taxEl.textContent = Produkty.formatujCene(vat);
  if (totalEl) totalEl.textContent = Produkty.formatujCene(suma);

  if (!itemsWrap || !emptyState || !summary) return;

  if (items.length === 0) {
    emptyState.classList.remove("hidden");
    itemsWrap.classList.add("hidden");
    summary.classList.add("hidden");
    return;
  }

  emptyState.classList.add("hidden");
  itemsWrap.classList.remove("hidden");
  summary.classList.remove("hidden");

  itemsWrap.innerHTML = items
    .map((item) => {
      const nazwa = Produkty.escape(item.wino.nazwa);
      const id = Produkty.escape(item.id);
      return `
      <div class="cart-item" data-id="${id}">
        <div class="w-20 h-20 bg-secondary/30 rounded-md overflow-hidden flex-shrink-0">
          <img src="${Produkty.escape(item.zdjecie)}" alt="${nazwa}" class="w-full h-full object-contain p-2">
        </div>
        <div class="flex-1 min-w-0">
          <div class="flex items-start justify-between gap-2 mb-2">
            <h4 class="font-medium line-clamp-2">${nazwa}</h4>
            <button type="button" class="w-8 h-8 inline-flex items-center justify-center rounded-md hover:bg-muted" data-remove="${id}" aria-label="Usuń ${nazwa} z koszyka">
              <svg class="w-4 h-4"><use href="#icon-close"></use></svg>
            </button>
          </div>
          <div class="flex items-center justify-between gap-3">
            <div class="quantity-control">
              <button type="button" data-decrease="${id}" aria-label="Mniej"><svg class="w-3 h-3"><use href="#icon-minus"></use></svg></button>
              <span>${item.quantity}</span>
              <button type="button" data-increase="${id}" aria-label="Więcej"${item.quantity >= MAX_ILOSC ? " disabled" : ""}><svg class="w-3 h-3"><use href="#icon-plus"></use></svg></button>
            </div>
            <span class="font-semibold">${Produkty.formatujCene(Produkty.zaokraglij(item.cena * item.quantity))}</span>
          </div>
        </div>
      </div>
    `;
    })
    .join("");
}

/** Zmiana zawartości koszyka: zapis + render w jednym miejscu. */
function zmienKoszyk(id, zmiana) {
  const entry = cart.get(id) || { id, quantity: 0 };
  const ilosc = zmiana === null ? 0 : Math.min(MAX_ILOSC, Math.max(1, entry.quantity + zmiana));
  if (ilosc === 0) cart.delete(id);
  else cart.set(id, { id, quantity: ilosc });
  zapiszKoszyk();
  renderCart();
}

function openCart() {
  document.body.classList.add("cart-open");
}

function closeCart() {
  document.body.classList.remove("cart-open");
  document.dispatchEvent(new CustomEvent("koszyk:zamkniety"));
}

/**
 * Panel koszyka i formularz zamówienia (SPEC-011) — jeden szablon dla wszystkich stron
 * (SPEC-013, D1). Zmiana formularza = zmiana tutaj, nie w HTML-u stron.
 * Identyfikatory i `name` pól czytają initCart(), renderCart() i initZamowienie().
 */
function htmlPaneluKoszyka() {
  return `
  <div id="cart-overlay" hidden class="cart-overlay"></div>
  <aside id="cart-panel" hidden class="cart-panel" aria-label="Koszyk">
    <div class="p-6 border-b border-border flex items-center justify-between">
      <div class="flex items-center gap-2 font-semibold text-lg">
        <svg class="w-5 h-5"><use href="#icon-bag"></use></svg>
        <span id="cart-tytul">Koszyk</span>
        <span id="cart-items-count" class="text-muted-foreground">(0)</span>
      </div>
      <button id="close-cart" type="button" aria-label="Zamknij koszyk" class="w-9 h-9 inline-flex items-center justify-center rounded-md hover:bg-muted">
        <svg class="w-5 h-5"><use href="#icon-close"></use></svg>
      </button>
    </div>
    <p id="cart-komunikat" class="zamowienie-komunikat" role="status" aria-live="polite" hidden></p>
    <div id="cart-empty" class="flex-1 flex flex-col items-center justify-center text-center py-12 text-muted-foreground">
      <svg class="w-16 h-16 mb-5"><use href="#icon-bag"></use></svg>
      <p class="font-semibold text-lg mb-2 text-foreground">Koszyk jest pusty</p>
      <p class="text-sm">Dodaj produkty do koszyka, aby kontynuować zakupy</p>
      <a id="cart-do-sklepu" href="${KORZEN}sklep.html" class="btn-primary mt-5">Przejdź do sklepu</a>
    </div>
    <div id="cart-items" class="flex-1 overflow-y-auto hidden"></div>
    <div id="cart-summary" class="hidden border-t border-border p-6 space-y-3">
      <div class="flex justify-between text-sm"><span class="text-muted-foreground" id="cart-tax-label">w tym VAT:</span><span id="cart-tax">0.00 zł</span></div>
      <div class="h-px bg-border"></div>
      <div class="flex justify-between font-semibold text-lg"><span>Razem:</span><span id="cart-total">0.00 zł</span></div>
      <p class="text-sm text-muted-foreground">Odbiór osobisty w winnicy — termin uzgodnimy telefonicznie lub mailowo.</p>
      <button id="checkout" type="button" class="btn-primary w-full">Przejdź do zamówienia</button>
    </div>

    <form id="zamowienie" class="zamowienie" hidden novalidate>
      <button id="zamowienie-wroc" type="button" class="zamowienie-wroc">← Wróć do koszyka</button>
      <div class="zamowienie-pole">
        <label for="zamowienie-imie">Imię i nazwisko*</label>
        <input id="zamowienie-imie" name="imie" required maxlength="120" autocomplete="name">
      </div>
      <div class="zamowienie-pole">
        <label for="zamowienie-email">E-mail*</label>
        <input id="zamowienie-email" name="email" type="email" required maxlength="254" autocomplete="email">
      </div>
      <div class="zamowienie-pole">
        <label for="zamowienie-telefon">Telefon*</label>
        <input id="zamowienie-telefon" name="telefon" type="tel" required maxlength="40" autocomplete="tel">
      </div>
      <div class="zamowienie-pole">
        <label for="zamowienie-termin">Preferowany termin odbioru</label>
        <input id="zamowienie-termin" name="termin" maxlength="200" placeholder="np. sobota przed południem">
      </div>
      <fieldset class="zamowienie-pole">
        <legend>Płatność*</legend>
        <label class="zamowienie-wybor" id="zamowienie-platnosc-online" hidden><input type="radio" name="platnosc" value="online"><span>zapłać teraz online — BLIK, karta, Apple Pay, Google Pay</span></label>
        <label class="zamowienie-wybor" id="zamowienie-platnosc-przelew"><input type="radio" name="platnosc" value="przelew"><span>przelew przed odbiorem</span></label>
        <label class="zamowienie-wybor"><input type="radio" name="platnosc" value="gotowka"><span>gotówka przy odbiorze</span></label>
        <label class="zamowienie-wybor"><input type="radio" name="platnosc" value="blik"><span>BLIK przy odbiorze</span></label>
        <label class="zamowienie-wybor"><input type="radio" name="platnosc" value="karta"><span>karta płatnicza przy odbiorze</span></label>
      </fieldset>
      <label class="zamowienie-wybor"><input type="checkbox" name="faktura_chce" id="zamowienie-faktura-chce"><span>Chcę fakturę</span></label>
      <div id="zamowienie-faktura" class="zamowienie-faktura" hidden>
        <div class="zamowienie-pole">
          <label for="zamowienie-nip">NIP*</label>
          <input id="zamowienie-nip" name="nip" maxlength="20" inputmode="numeric">
        </div>
        <div class="zamowienie-pole">
          <label for="zamowienie-nazwa">Nazwa firmy*</label>
          <input id="zamowienie-nazwa" name="nazwa" maxlength="200" autocomplete="organization">
        </div>
        <div class="zamowienie-pole">
          <label for="zamowienie-adres">Ulica i numer*</label>
          <input id="zamowienie-adres" name="adres" maxlength="300" autocomplete="street-address">
        </div>
        <div class="zamowienie-adres-miasto">
          <div class="zamowienie-pole">
            <label for="zamowienie-kod">Kod pocztowy*</label>
            <input id="zamowienie-kod" name="kod_pocztowy" maxlength="6" placeholder="00-000" inputmode="numeric" autocomplete="postal-code">
          </div>
          <div class="zamowienie-pole">
            <label for="zamowienie-miejscowosc">Miejscowość*</label>
            <input id="zamowienie-miejscowosc" name="miejscowosc" maxlength="100" autocomplete="address-level2">
          </div>
        </div>
      </div>
      <div class="zamowienie-pole">
        <label for="zamowienie-uwagi">Uwagi</label>
        <textarea id="zamowienie-uwagi" name="uwagi" rows="3" maxlength="1000"></textarea>
      </div>
      <label class="zamowienie-wybor"><input type="checkbox" name="zgoda_pelnoletnosc"><span>Mam ukończone 18 lat.*</span></label>
      <label class="zamowienie-wybor"><input type="checkbox" name="zgoda_regulamin"><span>Akceptuję <a href="${KORZEN}regulamin.html" target="_blank" rel="noopener">regulamin sklepu</a>.*</span></label>
      <label class="zamowienie-wybor"><input type="checkbox" name="zgoda_dane"><span>Zgadzam się na przetwarzanie moich danych przez Winnicę Kielna Góra w celu realizacji zamówienia (<a href="${KORZEN}polityka-prywatnosci.html" target="_blank" rel="noopener">polityka prywatności</a>).*</span></label>
      <div class="contact-challenge" aria-labelledby="zamowienie-challenge-label">
        <p id="zamowienie-challenge-label" class="font-medium">Potwierdź, że jesteś człowiekiem</p>
        <p class="text-muted-foreground text-sm mt-1">Wybierz ikonę identyczną z ikoną wzorcową.</p>
        <div class="contact-challenge__target" aria-label="Ikona wzorcowa">
          <span class="text-sm text-muted-foreground">Ikona wzorcowa:</span>
          <svg id="zamowienie-challenge-target" class="contact-challenge__target-icon" aria-hidden="true"><use href="#icon-square"></use></svg>
        </div>
        <div id="zamowienie-challenge-options" class="contact-challenge__options" role="group" aria-label="Wybór ikony"></div>
        <p id="zamowienie-challenge-message" class="contact-form__message" role="status" aria-live="polite" hidden></p>
      </div>
      <label class="contact-form__trap" aria-hidden="true">
        Nie wypełniaj tego pola
        <input name="website" tabindex="-1" autocomplete="off">
      </label>
      <p id="zamowienie-komunikat" class="contact-form__message" role="status" aria-live="polite" hidden></p>
      <button id="zamowienie-wyslij" type="submit" class="btn-primary w-full">Wyślij zamówienie</button>
    </form>

    <div id="zamowienie-sukces" class="zamowienie zamowienie-sukces" hidden>
      <h2 id="zamowienie-sukces-tytul" class="font-serif text-2xl font-semibold" tabindex="-1">Dziękujemy!</h2>
      <p>Zamówienie <strong id="zamowienie-numer"></strong> przyjęte.</p>
      <p>Potwierdzimy je i uzgodnimy termin odbioru w ciągu 48 godzin.</p>
      <p id="zamowienie-sukces-platnosc"></p>
      <p id="zamowienie-sukces-ostrzezenie" class="contact-form__message contact-form__message--error" hidden></p>
      <button id="zamowienie-zamknij" type="button" class="btn-primary w-full">Zamknij</button>
    </div>
  </aside>
`;
}

// Jedno wczytanie cennika na stronę; wynik (albo null przy błędzie) współdzielony
// przez sklep, blok ofert odmiany i koszyk (SPEC-013).
let cennikObietnica = null;
function zapewnijCennik() {
  if (cennik) return Promise.resolve(cennik);
  cennikObietnica ??= wczytajCennik().then((dane) => (cennik = dane));
  return cennikObietnica;
}

/** Suma ilości z zapisu w przeglądarce — bez cennika, tylko do licznika w nagłówku. */
function sumaZSurowego() {
  let zapis = null;
  try {
    zapis = JSON.parse(localStorage.getItem(KLUCZ_KOSZYKA) || "null");
  } catch (_) {
    return 0;
  }
  if (!zapis || zapis.v !== 1 || typeof zapis.pozycje !== "object" || zapis.pozycje === null) return 0;
  return Object.values(zapis.pozycje)
    .filter((ilosc) => Number.isInteger(ilosc) && ilosc >= 1)
    .reduce((suma, ilosc) => suma + Math.min(ilosc, MAX_ILOSC), 0);
}

function ustawLicznikZSurowego() {
  const licznik = qs("#cart-count");
  if (!licznik) return;
  const suma = sumaZSurowego();
  licznik.textContent = String(suma);
  licznik.classList.toggle("hidden", suma === 0);
  licznik.classList.toggle("flex", suma > 0);
}

/** Stan panelu do czasu wczytania cennika albo po błędzie (SPEC-013, US3). */
function stanPaneluBezCennika(tekst, blad) {
  qs("#cart-empty")?.classList.add("hidden");
  qs("#cart-summary")?.classList.add("hidden");
  const lista = qs("#cart-items");
  if (lista) {
    lista.classList.toggle("hidden", blad);
    lista.innerHTML = blad ? "" : `<p class="p-6 text-muted-foreground">${tekst}</p>`;
  }
  const komunikat = qs("#cart-komunikat");
  if (komunikat && blad) {
    komunikat.textContent = tekst;
    komunikat.hidden = false;
  }
}

let koszykZaladowany = null;
function zaladujKoszyk() {
  koszykZaladowany ??= (async () => {
    if (!cennik) stanPaneluBezCennika("Wczytywanie koszyka…", false);
    if (await zapewnijCennik()) {
      komunikatKoszyka(wczytajKoszyk());
      renderCart();
    } else {
      stanPaneluBezCennika("Nie udało się wczytać cennika — odśwież stronę.", true);
    }
  })();
  return koszykZaladowany;
}

/**
 * Koszyk na każdej stronie z #cart-button (SPEC-013). Wstawia panel z szablonu, licznik bierze
 * z zapisu w przeglądarce, a cennik wczytuje leniwie: od razu tylko przy niepustym koszyku
 * albo na stronach z produktami; inaczej przy pierwszym kliknięciu ikony.
 */
async function initKoszyk() {
  const przycisk = qs("#cart-button");
  if (!KOSZYK_WLACZONY || !przycisk) return;
  if (!qs("#cart-panel")) document.body.insertAdjacentHTML("beforeend", htmlPaneluKoszyka());
  if (qs("#lista-produktow")) qs("#cart-do-sklepu")?.setAttribute("hidden", "");
  initCart();
  initZamowienie();
  ustawLicznikZSurowego();
  if (sumaZSurowego() > 0 || qs("#lista-produktow") || qs("#oferta-odmiany")) {
    await zaladujKoszyk();
  } else {
    przycisk.addEventListener("click", zaladujKoszyk, { once: true });
  }
}

function initCart() {
  const panel = qs("#cart-panel");
  if (!panel) return;
  const cartButton = qs("#cart-button");
  const overlay = qs("#cart-overlay");
  [cartButton, overlay, panel].forEach((el) => el?.removeAttribute("hidden"));

  cartButton?.addEventListener("click", openCart);
  overlay?.addEventListener("click", closeCart);
  qs("#close-cart")?.addEventListener("click", closeCart);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("cart-open")) closeCart();
  });

  // Delegacja: przyciski +/− i usuń powstają przy każdym renderCart().
  qs("#cart-items")?.addEventListener("click", (e) => {
    const usun = e.target.closest("[data-remove]");
    const mniej = e.target.closest("[data-decrease]");
    const wiecej = e.target.closest("[data-increase]");
    if (usun) zmienKoszyk(usun.dataset.remove, null);
    else if (mniej) zmienKoszyk(mniej.dataset.decrease, -1);
    else if (wiecej) zmienKoszyk(wiecej.dataset.increase, 1);
  });

  // Karty produktów powstają dopiero po wczytaniu cennika i mogą zostać
  // przerenderowane, więc nasłuch wisi na kontenerze, nie na przyciskach.
  // To samo dla bloku „Wina z tej odmiany” na wina/*.html (SPEC-013, D4) — przycisk niesie
  // własne data-id, bo wiersz oferty nie jest kartą produktu.
  const dodaj = (e) => {
    const btn = e.target.closest("[data-add-to-cart]");
    const id = btn?.dataset.id || btn?.closest(".product-card")?.dataset.id;
    if (!id || !sprzedawana(winoWgId(id))) return;
    komunikatKoszyka([]);
    zmienKoszyk(id, 1);
    openCart();
  };
  qs("#lista-produktow")?.addEventListener("click", dodaj);
  qs("#oferta-odmiany")?.addEventListener("click", dodaj);
  // Zawartość z localStorage i render robi zaladujKoszyk() — po wczytaniu cennika (SPEC-013).
}

/** Nazwy pól serwera (SPEC-011 5.2) → `name` w formularzu #zamowienie. */
const POLA_ZAMOWIENIA = {
  "klient.imie": "imie", "klient.email": "email", "klient.telefon": "telefon",
  termin: "termin", platnosc: "platnosc", "faktura.nip": "nip", "faktura.nazwa": "nazwa",
  "faktura.adres": "adres", "faktura.kod_pocztowy": "kod_pocztowy",
  "faktura.miejscowosc": "miejscowosc", uwagi: "uwagi", "zgody.pelnoletnosc": "zgoda_pelnoletnosc",
  "zgody.regulamin": "zgoda_regulamin", "zgody.dane": "zgoda_dane",
};
const TELEFON_WINNICY = "+48 788 058 533";

function initZamowienie() {
  const panel = qs("#cart-panel");
  const form = qs("#zamowienie");
  const sukces = qs("#zamowienie-sukces");
  if (!panel || !form || !sukces) return;

  const lista = [qs("#cart-empty"), qs("#cart-items"), qs("#cart-summary")];
  const komunikat = qs("#zamowienie-komunikat");
  const wyslij = qs("#zamowienie-wyslij");
  const tytul = qs("#cart-tytul");
  const wyzwanie = utworzWyzwanie({
    options: qs("#zamowienie-challenge-options"),
    target: qs("#zamowienie-challenge-target use"),
    message: qs("#zamowienie-challenge-message"),
  });
  let stan = "lista";

  function pokazStan(nowy) {
    stan = nowy;
    // Lista: widocznością #cart-empty / #cart-items / #cart-summary steruje renderCart(),
    // tu tylko chowamy cały blok w innych stanach.
    lista.forEach((el) => { if (el) el.style.display = nowy === "lista" ? "" : "none"; });
    form.hidden = nowy !== "formularz";
    sukces.hidden = nowy !== "sukces";
    if (tytul) tytul.textContent = nowy === "lista" ? "Koszyk" : "Zamówienie";
    if (nowy === "lista") renderCart();
  }

  function oznaczPole(name) {
    form.querySelectorAll("[aria-invalid]").forEach((el) => el.removeAttribute("aria-invalid"));
    const pole = name ? form.elements[name] : null;
    const el = pole instanceof RadioNodeList ? pole[0] : pole;
    if (!el) return;
    el.setAttribute("aria-invalid", "true");
    el.focus();
  }

  // Etykieta przycisku zależy od płatności: online prowadzi do Saferpay (SPEC-014).
  function ustawEtykiete() {
    wyslij.textContent = form.elements.platnosc?.value === "online"
      ? "Przejdź do płatności" : "Wyślij zamówienie";
  }

  async function wczytajOpcje() {
    let opcje = {};
    try {
      const odp = await fetch(`${KORZEN}api/zamowienie/opcje`, { cache: "no-store" });
      if (odp.ok) opcje = await odp.json();
    } catch (_) {
      opcje = {};
    }
    const dostepne = { przelew: opcje.przelew === true, online: opcje.online === true };
    // Bez numeru konta znika przelew (SPEC-011, P3), bez konfiguracji Saferpay — płatność
    // online (SPEC-014); zawsze zostaje płatność przy odbiorze.
    const przelew = qs("#zamowienie-platnosc-przelew");
    const online = qs("#zamowienie-platnosc-online");
    if (przelew) przelew.hidden = !dostepne.przelew;
    if (online) online.hidden = !dostepne.online;
    const radio = form.elements.platnosc;
    if (radio && (!radio.value || dostepne[radio.value] === false)) {
      radio.value = dostepne.online ? "online" : dostepne.przelew ? "przelew" : "gotowka";
    }
    ustawEtykiete();
  }

  qs("#checkout")?.addEventListener("click", () => {
    if (pozycjeKoszyka().length === 0) return;
    ustawKomunikat(komunikat, "");
    pokazStan("formularz");
    wczytajOpcje();
    wyzwanie.zaladuj();
    form.elements.imie?.focus();
  });
  qs("#zamowienie-wroc")?.addEventListener("click", () => pokazStan("lista"));
  qs("#zamowienie-zamknij")?.addEventListener("click", closeCart);
  document.addEventListener("koszyk:zamkniety", () => {
    if (stan === "sukces") pokazStan("lista");
  });

  form.addEventListener("change", (event) => {
    if (event.target.name === "platnosc") ustawEtykiete();
  });

  const fakturaChce = qs("#zamowienie-faktura-chce");
  fakturaChce?.addEventListener("change", () => {
    qs("#zamowienie-faktura").hidden = !fakturaChce.checked;
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const odpowiedzWyzwania = wyzwanie.odpowiedz();
    if (!odpowiedzWyzwania) {
      ustawKomunikat(qs("#zamowienie-challenge-message"), "Wybierz ikonę przed wysłaniem zamówienia.", true);
      return;
    }
    const f = form.elements;
    const dane = {
      ...odpowiedzWyzwania,
      website: f.website.value,
      pozycje: Array.from(cart.values()).map(({ id, quantity }) => ({ id, ilosc: quantity })),
      klient: { imie: f.imie.value, email: f.email.value, telefon: f.telefon.value },
      termin: f.termin.value,
      platnosc: f.platnosc.value,
      faktura: fakturaChce?.checked
        ? {
          nip: f.nip.value, nazwa: f.nazwa.value, adres: f.adres.value,
          kod_pocztowy: f.kod_pocztowy.value, miejscowosc: f.miejscowosc.value,
        }
        : null,
      uwagi: f.uwagi.value,
      zgody: {
        pelnoletnosc: f.zgoda_pelnoletnosc.checked,
        regulamin: f.zgoda_regulamin.checked,
        dane: f.zgoda_dane.checked,
      },
    };

    wyslij.disabled = true;
    let przekierowanie = false;
    oznaczPole(null);
    ustawKomunikat(komunikat, "Wysyłanie zamówienia...");
    try {
      const odp = await fetch(`${KORZEN}api/zamowienie`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(dane),
      });
      let wynik = {};
      try { wynik = await odp.json(); } catch (_) { wynik = {}; }

      // Płatność online: koszyk zostaje do potwierdzenia płatności na platnosc.html (SPEC-014).
      if (odp.ok && wynik.ok && wynik.przekierowanie) {
        if (!String(wynik.przekierowanie).startsWith("https://")) throw new Error("");
        ustawKomunikat(komunikat, "Przekierowujemy do płatności…");
        przekierowanie = true;
        window.location.assign(wynik.przekierowanie);
        return;
      }

      if (odp.ok && wynik.ok) {
        qs("#zamowienie-numer").textContent = wynik.numer;
        qs("#zamowienie-sukces-platnosc").textContent = {
          przelew: "Dane do przelewu wysłaliśmy na Twój adres e-mail.",
          gotowka: "Zapłacisz gotówką przy odbiorze.",
          blik: "Zapłacisz BLIK-iem przy odbiorze.",
          karta: "Zapłacisz kartą płatniczą przy odbiorze.",
        }[wynik.platnosc] || "";
        const ostrzezenie = qs("#zamowienie-sukces-ostrzezenie");
        ostrzezenie.textContent = wynik.ostrzezenie || "";
        ostrzezenie.hidden = !wynik.ostrzezenie;
        cart.clear();
        zapiszKoszyk();
        form.reset();
        qs("#zamowienie-faktura").hidden = true;
        ustawKomunikat(komunikat, "");
        pokazStan("sukces");
        qs("#zamowienie-sukces-tytul")?.focus();
        return;
      }

      if (wynik.kod === "challenge") {
        ustawKomunikat(komunikat, wynik.komunikat || "Wybierz ikonę ponownie.", true);
        await wyzwanie.zaladuj();
        return;
      }
      if (Array.isArray(wynik.pozycje_niedostepne) && wynik.pozycje_niedostepne.length) {
        wynik.pozycje_niedostepne.forEach(({ id }) => cart.delete(id));
        zapiszKoszyk();
        pokazStan("lista");
        komunikatKoszyka(wynik.pozycje_niedostepne.map(({ nazwa }) => nazwa));
        return;
      }
      if (odp.status === 400 && wynik.komunikat) {
        ustawKomunikat(komunikat, wynik.komunikat, true);
        oznaczPole(POLA_ZAMOWIENIA[wynik.pole]);
        return;
      }
      throw new Error(wynik.komunikat || "");
    } catch (error) {
      // Błąd sieci (TypeError) nie ma czytelnego komunikatu — wtedy tekst z SPEC-011 5.5.
      const zSerwera = error.name === "Error" && error.message;
      ustawKomunikat(komunikat, zSerwera ||
        `Zamówienia są chwilowo niedostępne. Zadzwoń: ${TELEFON_WINNICY} albo spróbuj później.`, true);
    } finally {
      // Po starcie przekierowania przycisk zostaje zablokowany — drugie kliknięcie
      // założyłoby drugą płatność.
      if (!przekierowanie) wyslij.disabled = false;
    }
  });
}

/**
 * Strona powrotu z Saferpay (platnosc.html, SPEC-014). Wynik płatności ustala serwer
 * (`POST api/platnosc/potwierdz` → Assert w Saferpay); tutaj tylko go pokazujemy.
 * Przy „w toku” pytamy jeszcze maks. 3 razy co 5 s — bez pętli odpytywania Saferpay.
 * Po opłaceniu czyścimy koszyk; przy niepowodzeniu koszyk zostaje do ponownej próby.
 */
const TEKSTY_PLATNOSCI = {
  oplacone: ["Dziękujemy!", ""],
  w_toku: ["Płatność jest przetwarzana",
    "Wyślemy e-mail, gdy płatność się zaksięguje. Możesz zamknąć tę stronę."],
  nieoplacone: ["Płatność nie doszła do skutku",
    "Koszyk czeka — możesz spróbować ponownie albo wybrać płatność przy odbiorze."],
  do_sprawdzenia: ["Sprawdzamy płatność ręcznie",
    `Skontaktujemy się z Tobą w ciągu 48 godzin. W razie pytań zadzwoń: ${TELEFON_WINNICY}.`],
  blad: ["Nie udało się sprawdzić płatności", "Odśwież stronę za chwilę."],
  brak: ["Nie znaleziono płatności",
    `Jeśli płatność była przed chwilą, sprawdź e-mail albo zadzwoń: ${TELEFON_WINNICY}.`],
};
const PONOWIENIA_PLATNOSCI = 3;
const ODSTEP_PLATNOSCI_MS = 5000;

function initPlatnosc() {
  const wynikEl = qs("#platnosc-wynik");
  if (!wynikEl) return;
  const tytul = qs("#platnosc-tytul");
  const opis = qs("#platnosc-opis");
  const doSklepu = qs("#platnosc-sklep");
  const doKoszyka = qs("#platnosc-koszyk");
  const parametry = new URLSearchParams(window.location.search);
  const nr = parametry.get("nr");
  const k = parametry.get("k");

  doKoszyka?.addEventListener("click", () => qs("#cart-button")?.click());

  function pokaz(stan, wynik = {}) {
    const [naglowek, tekst] = TEKSTY_PLATNOSCI[stan] || TEKSTY_PLATNOSCI.blad;
    wynikEl.dataset.stan = stan;
    if (tytul) tytul.textContent = naglowek;
    if (opis) {
      opis.textContent = stan === "oplacone"
        ? `Zamówienie ${wynik.numer} jest opłacone (${Produkty.formatujCene(wynik.suma)}). ` +
          "Potwierdzimy termin odbioru w ciągu 48 godzin."
        : tekst;
    }
    if (doSklepu) doSklepu.hidden = stan === "nieoplacone";
    if (doKoszyka) doKoszyka.hidden = stan !== "nieoplacone";
    tytul?.focus();
  }

  async function sprawdz(proba) {
    let odp;
    let wynik = {};
    try {
      odp = await fetch(`${KORZEN}api/platnosc/potwierdz`, {
        method: "POST",
        cache: "no-store",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ nr, k }),
      });
      try { wynik = await odp.json(); } catch (_) { wynik = {}; }
    } catch (_) {
      pokaz("blad");
      return;
    }
    if (odp.status === 404) {
      pokaz("brak");
      return;
    }
    const stan = odp.ok ? wynik.status : "blad";
    if (stan === "oplacone") {
      cart.clear();
      zapiszKoszyk();
      renderCart();
    }
    if (stan === "w_toku" && proba < PONOWIENIA_PLATNOSCI) {
      if (opis) opis.textContent = "Płatność jest przetwarzana — sprawdzamy ponownie…";
      window.setTimeout(() => sprawdz(proba + 1), ODSTEP_PLATNOSCI_MS);
      return;
    }
    pokaz(stan, wynik);
  }

  if (!nr || !k) {
    pokaz("brak");
    return;
  }
  sprawdz(0);
}

/** Wczytuje data/wina.json. Zwraca null, jeśli się nie udało — komunikat pokazuje initShop. */
async function wczytajCennik() {
  try {
    // index.html pobieranie win startuje w <head>
    const wstepny = window.__cennikFetch;
    window.__cennikFetch = null;
    const odpowiedz = await (wstepny || fetch(`${KORZEN}data/wina.json`, { cache: "no-store" }));
    if (!odpowiedz.ok) throw new Error(`HTTP ${odpowiedz.status}`);
    const dane = await odpowiedz.json();
    if (!Array.isArray(dane?.wina)) throw new Error("brak tablicy 'wina'");
    return dane;
  } catch (blad) {
    console.error("Nie udało się wczytać data/wina.json:", blad);
    return null;
  }
}

/** Zakres suwaka cen liczony z danych; sensowny domyślny, gdy cennik jest pusty. */
function zakresCen() {
  const ceny = (cennik?.wina || [])
    .filter((wino) => wino.dostepne !== false)
    .map((wino) => Produkty.policzCeny(wino, stawkaVat()).brutto);
  if (ceny.length === 0) return { min: 0, max: 100 };
  return { min: Math.floor(Math.min(...ceny)), max: Math.ceil(Math.max(...ceny)) };
}

/** Opcje filtra kategorii biorą się z cennika — dodanie kategorii nie wymaga zmian w HTML. */
function renderKategorie() {
  const select = qs("#category-select");
  if (!select) return;
  const kategorie = cennik?.kategorie || [];
  select.innerHTML = ["Wszystkie", ...kategorie]
    .map((nazwa) => `<option>${Produkty.escape(nazwa)}</option>`)
    .join("");
}

function komunikatSklepu(tresc) {
  const wrap = qs("#lista-produktow");
  if (!wrap) return;
  wrap.removeAttribute("aria-busy");
  wrap.innerHTML = `
                <p class="col-span-full text-center text-muted-foreground py-12">${tresc}</p>`;
}

/**
 * Buduje sekcję sklepu z cennika. Bez tego kroku nie ma czego filtrować,
 * dlatego initFilters() uruchamia się dopiero po nim.
 */
function renderSklep() {
  const wrap = qs("#lista-produktow");
  if (!wrap) return false;

  if (!cennik) {
    komunikatSklepu(
      'Nie udało się wczytać oferty. <a href="#kontakt" class="underline">Skontaktuj się z nami</a>.'
    );
    return false;
  }

  const kategorie = cennik.kategorie || [];
  const dostepne = cennik.wina.filter((wino) => {
    if (wino.dostepne === false) return false;
    if (!kategorie.includes(wino.kategoria)) {
      console.warn(`Pomijam "${wino.id}" — nieznana kategoria "${wino.kategoria}"`);
      return false;
    }
    return true;
  });

  if (dostepne.length === 0) {
    komunikatSklepu("Oferta w przygotowaniu — zapraszamy wkrótce.");
    return false;
  }

  wrap.removeAttribute("aria-busy");
  wrap.innerHTML = dostepne
    .map((wino) => Produkty.renderProductCard(wino, stawkaVat(), {
      bazaZdjec: `${KORZEN}attached_assets/photos/`,
      bazaOdmian: `${KORZEN}wina/`,
      przyciskKoszyka: sprzedawana(wino),
      pokazNetto: sprzedawana(wino),
    }))
    .join("");
  return true;
}

/**
 * Chowa/pokazuje „więcej" na opisie karty — tylko gdy 3 linie realnie ucinają tekst.
 * `-webkit-line-clamp` w Chrome/Safari nie podbija `scrollHeight` klampowanego boxu
 * (mimo realnego ucięcia scrollHeight == clientHeight), więc naturalną wysokość mierzymy
 * z chwilowo zdjętym klampem (`.opis-karta--rozwinieta`), a nie na samym boxie z klampem.
 */
function aktualizujOpisyKart() {
  qsa(".opis-karta").forEach((p) => {
    p.classList.remove("opis-karta--obcieta", "opis-karta--rozwinieta");
    p.classList.add("opis-karta--rozwinieta");
    const pelna = p.scrollHeight;
    p.classList.remove("opis-karta--rozwinieta");
    const obcieta = p.clientHeight;
    if (pelna > obcieta + 1) p.classList.add("opis-karta--obcieta");
  });
}

/**
 * Klik na „więcej" rozwija opis karty do pełnej treści (deleguje zdarzenie — karty są dynamiczne).
 * Przycisk jest siostrzanym elementem .opis-karta (osobny pasek pod tekstem), nie jej dzieckiem —
 * stąd previousElementSibling zamiast closest().
 */
function initOpisWiecej() {
  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-opis-wiecej]");
    if (!btn) return;
    const opis = btn.previousElementSibling;
    if (!opis || !opis.classList.contains("opis-karta")) return;
    opis.classList.remove("opis-karta--obcieta");
    opis.classList.add("opis-karta--rozwinieta");
  });
}

/** Blok „Wina z tej odmiany" na stronach odmian. Treść strony działa bez tego. */
async function initWineOffer() {
  const wrap = qs("#oferta-odmiany");
  if (!wrap) return;
  // Sklep jest wyłączony (SPEC-006), więc blok sklepowy w DOMContentLoaded nie wczytał
  // cennika. Podstrony odmian nadal pokazują ceny, więc dociągamy go tutaj.
  await zapewnijCennik();
  const slug = wrap.dataset.odmiana;
  const pasujace = (cennik?.wina || []).filter((wino) => Array.isArray(wino.odmiany_slug) && wino.odmiany_slug.includes(slug));

  if (pasujace.length === 0) return; // zostaje statyczny tekst zastępczy z HTML-a

  wrap.innerHTML = pasujace
    .map((wino) => {
      const ceny = Produkty.policzCeny(wino, stawkaVat());
      const opis = Produkty.opisPodtytul(wino).join(" • ");
      const cena = wino.dostepne === false
        ? '<span class="text-muted-foreground">chwilowo niedostępne</span>'
        : `<span class="text-xl font-bold text-ring">${Produkty.formatujCene(ceny.brutto)}</span>`;
      const przycisk = sprzedawana(wino)
        ? `<button type="button" class="btn-primary inline-flex items-center gap-2" data-add-to-cart data-id="${Produkty.escape(wino.id)}"><svg class="w-4 h-4"><use href="#icon-cart"></use></svg>Dodaj</button>`
        : "";
      return `
          <div class="flex flex-wrap items-center justify-between gap-4 border-b border-border py-4 last:border-0">
            <div>
              <p class="font-semibold">${Produkty.escape(wino.nazwa)}</p>
              <p class="text-sm text-muted-foreground">${Produkty.escape(opis)}</p>
            </div>
            <div class="flex items-center gap-4">${cena}${przycisk}</div>
          </div>`;
    })
    .join("");
}

/**
 * Wspólny pasek podglądu redakcyjnego (?hero=, ?slowo=) — narzędzie, nie funkcja witryny.
 *
 * Renderuje się WYŁĄCZNIE gdy serwer doda body[data-<param>-kandydaci]. Zwykły
 * odwiedzający nigdy go nie zobaczy i nic go nie kosztuje. Sama podmiana (zdjęcie hero,
 * słowo w treści) dzieje się po stronie serwera (wsgi.py), więc podgląd pokazuje
 * naprawdę wybrany wariant, a nie podmianę w locie.
 *
 * Linki budujemy przez URLSearchParams na location.search — dzięki temu drugi parametr
 * (?hero obok ?slowo i odwrotnie) zostaje zachowany po kliknięciu.
 */
function budujPasekPodgladu({ klasa, tytul, param, wartosci, aktywna, opisy, etykietaZamkniecia }) {
  const link = (wartosc, etykieta, aktywnaKlasa) => {
    const p = new URLSearchParams(location.search);
    if (wartosc === null) p.delete(param);
    else p.set(param, wartosc);
    const qs = p.toString();
    return `<a class="przelacznik-hero__opcja${aktywnaKlasa}" href="${qs ? "?" + qs : "./"}">${etykieta}</a>`;
  };

  const pasek = document.createElement("div");
  pasek.className = klasa;
  pasek.innerHTML =
    `<span class="przelacznik-hero__tytul">${tytul}</span>` +
    wartosci
      .map((w) => link(w, opisy[w] || w, w === aktywna ? " przelacznik-hero__opcja--aktywna" : ""))
      .join("") +
    link(null, etykietaZamkniecia, "");
  document.body.appendChild(pasek);
}

/** Pasek wyboru zdjęcia wejściowego (?hero=). Celowo bez miniatur: podgląd czterech
 *  kadrów to ~8,4 MB grafiki i zafałszowany pomiar, dla którego pasek powstał. */
function initPrzelacznikHero() {
  const kandydaci = document.body.dataset.heroKandydaci;
  if (!kandydaci) return;
  const wybrana = wymuszonaPoraHero();
  budujPasekPodgladu({
    klasa: "przelacznik-hero",
    tytul: "Zdjęcie wejściowe",
    param: "hero",
    wartosci: kandydaci.split(","),
    aktywna: wybrana,
    opisy: { poranek: "Poranek", dzien: "Dzień", zachod: "Zachód", noc: "Noc" },
    etykietaZamkniecia: wybrana ? "Wróć do pory dnia" : "Zamknij",
  });
}

/** Pasek podglądu słowa w hero (?slowo=) — porównanie „kraftowe / tradycyjne /
 *  rzemieślnicze" na żywej stronie. Słowo bazowe w treści to dziś „Kraftowe"
 *  (pierwszy element data-slowo-kandydaci = wariant no-op). */
function initPrzelacznikSlowa() {
  const kandydaci = document.body.dataset.slowoKandydaci;
  if (!kandydaci) return;
  const lista = kandydaci.split(",");
  const zadane = new URLSearchParams(location.search).get("slowo");
  budujPasekPodgladu({
    klasa: "przelacznik-hero przelacznik-slowo",
    tytul: "Słowo w treści",
    param: "slowo",
    wartosci: lista,
    aktywna: lista.includes(zadane) ? zadane : lista[0],
    opisy: { tradycyjne: "Tradycyjne", kraftowe: "Kraftowe", rzemieslicze: "Rzemieślnicze" },
    etykietaZamkniecia: "Zamknij",
  });
}

/** Zakres dat wpisu po polsku; wydarzenie jednodniowe pokazuje jedną datę, nie zakres. */
function zakresDatWydarzenia(od, do_) {
  const dzien = (iso) => new Date(`${iso}T00:00:00`);
  const pelny = new Intl.DateTimeFormat("pl-PL", { day: "numeric", month: "long", year: "numeric" });
  if (od === do_) return pelny.format(dzien(od));
  const bezRoku = new Intl.DateTimeFormat("pl-PL", { day: "numeric", month: "long" });
  const tenSamRok = od.slice(0, 4) === do_.slice(0, 4);
  return `${(tenSamRok ? bezRoku : pelny).format(dzien(od))} – ${pelny.format(dzien(do_))}`;
}

/**
 * Wstawia tekst z panelu do `el`, zamieniając adresy (http://, https://, www.) na linki.
 * Buduje węzły DOM zamiast innerHTML — treść wpisuje człowiek, więc HTML w niej zostaje tekstem,
 * a `href` może mieć wyłącznie schemat http(s).
 */
function wstawTekstZLinkami(el, tekst) {
  el.textContent = "";
  const wzorzec = /(?:https?:\/\/|www\.)[^\s<>"]+/gi;
  const zrodlo = String(tekst ?? "");
  let od = 0;
  for (const trafienie of zrodlo.matchAll(wzorzec)) {
    // Kropka czy nawias zamykający zdanie nie są częścią adresu: "…na www.x.pl."
    const adres = trafienie[0].replace(/[.,;:!?)\]}'"]+$/, "");
    el.append(zrodlo.slice(od, trafienie.index));
    const link = document.createElement("a");
    link.href = /^www\./i.test(adres) ? `https://${adres}` : adres;
    link.textContent = adres;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.className = "link-w-tresci";
    el.append(link);
    od = trafienie.index + adres.length;
  }
  el.append(zrodlo.slice(od));
}

/** Wydarzenia z /data/wydarzenia.json.
 *
 * Serwer oddaje wyłącznie wpisy aktywne dziś (wydarzenia.aktywne w Pythonie), więc tutaj
 * NIE MA żadnej logiki dat — renderujemy to, co przyszło. Pusta lista zostawia sekcję
 * dokładnie taką, jaka jest w HTML-u: samą statyczną kartę „Co się u nas dzieje".
 */
async function initWydarzenia() {
  const lista = qs("#lista-wydarzen");
  if (!lista) return;

  let wpisy;
  try {
    const odpowiedz = await fetch(`${KORZEN}data/wydarzenia.json`, { cache: "no-store" });
    if (!odpowiedz.ok) throw new Error(`HTTP ${odpowiedz.status}`);
    const dane = await odpowiedz.json();
    if (!Array.isArray(dane?.wydarzenia)) throw new Error("brak tablicy 'wydarzenia'");
    wpisy = dane.wydarzenia;
  } catch (blad) {
    // Cicho dla odwiedzającego: brak wydarzeń to normalny stan winnicy, nie awaria sklepu.
    console.error("Nie udało się wczytać data/wydarzenia.json:", blad);
    return;
  }

  // Wpis oznaczony w panelu jako „noclegi" podmienia tekst w #noclegi (initNoclegiWydarzenie)
  // i nie powtarza się tutaj. Brak pola = "wydarzenia", jak w danych sprzed tej opcji.
  wpisy = wpisy.filter((wpis) => wpis.wyswietl_w !== "noclegi");
  if (wpisy.length === 0) return;

  wpisy.forEach((wpis) => {
    const karta = document.createElement("article");

    const daty = document.createElement("div");
    daty.className = "text-sm text-muted-foreground mb-2";
    // Zakres opisuje TERMIN wydarzenia (data_od–data_do). data_publikacji_od jest
    // ustawieniem redakcyjnym i nie pokazujemy jej odwiedzającemu.
    daty.textContent = zakresDatWydarzenia(wpis.data_od, wpis.data_do);

    const tytul = document.createElement("h3");
    tytul.className = "font-serif text-2xl font-bold mb-3";
    tytul.textContent = wpis.tytul;

    const tresc = document.createElement("p");
    tresc.className = "text-muted-foreground wydarzenie-tresc";
    // Nigdy innerHTML — tekst wpisany przez człowieka w panelu trafia do strony publicznej.
    wstawTekstZLinkami(tresc, wpis.tresc);

    // Bez zdjęcia: zwykła karta z paddingiem. Ze zdjęciem: ten sam układ dwukolumnowy,
    // co statyczna karta „Co się u nas dzieje" w tej sekcji — biblioteka zdjęć ma też
    // kadry pionowe, a te w pasku 16:9 zostałyby przycięte do wąskiego wycinka.
    if (wpis.zdjecie) {
      karta.className = "rounded-md border border-card-border overflow-hidden";
      const siatka = document.createElement("div");
      siatka.className = "grid md:grid-cols-2";

      const ramka = document.createElement("div");
      ramka.className = "aspect-video md:aspect-auto";
      const obraz = document.createElement("img");
      obraz.src = `./attached_assets/photos/${wpis.zdjecie}.jpg`;
      obraz.alt = wpis.tytul || "";
      obraz.loading = "lazy";
      obraz.decoding = "async";
      obraz.className = "w-full h-full object-cover";
      ramka.appendChild(obraz);

      const opis = document.createElement("div");
      opis.className = "p-8 flex flex-col justify-center";
      opis.append(daty, tytul, tresc);

      siatka.append(ramka, opis);
      karta.appendChild(siatka);
    } else {
      karta.className = "rounded-md border border-card-border bg-card p-8";
      karta.append(daty, tytul, tresc);
    }

    lista.appendChild(karta);
  });

  lista.hidden = false;
  // Aktywne wydarzenie zastępuje ogólną kartę „Co się u nas dzieje". Bez niej margines pod
  // listą zostawiałby pustą przerwę przed końcem sekcji.
  const kartaStala = qs("#wydarzenia-karta-stala");
  if (kartaStala) {
    kartaStala.hidden = true;
    lista.classList.remove("mb-12");
  }
}

async function initNoclegiWydarzenie() {
  let wpisy;
  try {
    const odpowiedz = await fetch(`${KORZEN}data/wydarzenia.json`, { cache: "no-store" });
    if (!odpowiedz.ok) throw new Error(`HTTP ${odpowiedz.status}`);
    const dane = await odpowiedz.json();
    if (!Array.isArray(dane?.wydarzenia)) throw new Error("brak tablicy 'wydarzenia'");
    wpisy = dane.wydarzenia;
  } catch (blad) {
    console.error("Nie udało się wczytać eventos dla #noclegi:", blad);
    return;
  }

  // Znajdź które osób z wyswietl_w === "noclegi" które są aktywne
  const dzis = new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Warsaw" }).format(new Date());
  const aktywneNoclegi = wpisy.filter(w => {
    if (w.wyswietl_w !== "noclegi") return false;
    const poczatek = w.data_publikacji_od || w.data_od;
    return dzis >= poczatek && dzis <= w.data_do;
  });

  // Brak aktywnego wpisu: blok #noclegi-wydarzenie i zdjęcia zostają ukryte (stan z HTML-a),
  // sekcja to sama karta rezerwacji.
  if (aktywneNoclegi.length === 0) return;

  // Weź pierwsze (najwcześniejsze)
  const wpis = aktywneNoclegi[0];

  // Tytuł i treść wydarzenia nad kartą rezerwacji; karta z formularzem Booking się nie zmienia.
  const blok = qs("#noclegi-wydarzenie");
  if (blok) {
    qs("#noclegi-tytul").textContent = wpis.tytul || "";
    wstawTekstZLinkami(qs("#noclegi-tresc-wydarzenia"), wpis.tresc);
    // Zdjęcie z panelu (slug, jak w kartach #wydarzenia) — obok tekstu; bez niego blok
    // zostaje wyśrodkowanym tekstem.
    const zdjecie = qs("#noclegi-zdjecie");
    if (wpis.zdjecie && zdjecie) {
      zdjecie.src = `${KORZEN}attached_assets/photos/${wpis.zdjecie}.jpg`;
      zdjecie.alt = wpis.tytul || "";
      zdjecie.hidden = false;
      blok.classList.add("noclegi-wydarzenie--ze-zdjeciem");
    }
    blok.hidden = false;
  }

  // Wyświetl zdjęcia (jeśli są)
  if (wpis.zdjecia && wpis.zdjecia.length > 0) {
    const kontener = qs("#noclegi-zdjecia-wydarzenia");
    const grid = qs("#noclegi-zdjecia-grid");
    if (kontener && grid) {
      grid.innerHTML = wpis.zdjecia.map(zdjecie => `
        <img
          src="${KORZEN}attached_assets/photos/${zdjecie}"
          alt="${wpis.tytul || ""}"
          loading="lazy"
          decoding="async"
          class="w-full h-full object-cover rounded-md"
          style="aspect-ratio: 4/3;">
      `).join("");
      kontener.hidden = false;
    }
  }
}

/** "01-pokoj-z-balkonem" → "pokoj z balkonem" — numer w nazwie steruje tylko kolejnością. */
function opisPokoju(nazwa) {
  return String(nazwa).replace(/^\d+[-_ ]*/, "").replace(/[-_]+/g, " ").trim() || String(nazwa);
}

/**
 * Karuzela zdjęć pokoi w karcie #noclegi (SPEC-010). Pary {nazwa}-thumb.* (karuzela)
 * + {nazwa}.* (podgląd) liczy serwer z attached_assets/pokoje/ — przeglądarka katalogu nie wylistuje.
 * Osobna instancja GLightbox i własne klasy: galeria „O nas" łapie [data-glightbox]
 * i .gallery-swiper__dot na całej stronie, więc wspólne selektory by się pomieszały.
 */
async function initPokojeKaruzela() {
  const karuzela = qs("#pokoje-karuzela");
  const pas = qs("#pokoje-karuzela-pas");
  if (!karuzela || !pas) return;

  let pokoje;
  try {
    const odpowiedz = await fetch(`${KORZEN}data/pokoje.json`, { cache: "no-store" });
    if (!odpowiedz.ok) throw new Error(`HTTP ${odpowiedz.status}`);
    pokoje = (await odpowiedz.json())?.pokoje;
    if (!Array.isArray(pokoje)) throw new Error("brak tablicy 'pokoje'");
  } catch (blad) {
    // Cicho dla gościa: bez zdjęć karta rezerwacji działa jak wcześniej.
    console.error("Nie udało się wczytać data/pokoje.json:", blad);
    return;
  }
  if (pokoje.length === 0) return;

  // DOM API, nie innerHTML — nazwy plików pochodzą z katalogu na serwerze.
  pokoje.forEach((pokoj) => {
    const link = document.createElement("a");
    link.className = "pokoje-karuzela__link";
    link.href = `${KORZEN}${pokoj.pelne}`;
    link.dataset.gallery = "pokoje";
    const zdjecie = document.createElement("img");
    zdjecie.className = "pokoje-karuzela__zdjecie";
    zdjecie.src = `${KORZEN}${pokoj.pelne}`;
    zdjecie.alt = `Pokój: ${opisPokoju(pokoj.nazwa)}`;
    zdjecie.loading = "lazy";
    zdjecie.decoding = "async";
    link.appendChild(zdjecie);
    pas.appendChild(link);
  });
  karuzela.hidden = false;

  if (typeof GLightbox !== "undefined") {
    GLightbox({ selector: ".pokoje-karuzela__link" });
  }

  const kropki = qs("#pokoje-karuzela-dots");
  const krok = () => pas.children[0].offsetWidth + (parseFloat(getComputedStyle(pas).gap) || 0);
  pokoje.forEach((_, i) => {
    const kropka = document.createElement("button");
    kropka.type = "button";
    kropka.className = "pokoje-karuzela__dot" + (i === 0 ? " active" : "");
    kropka.setAttribute("aria-label", `Zdjęcie ${i + 1}`);
    kropka.addEventListener("click", () => pas.scrollTo({ left: i * krok(), behavior: "smooth" }));
    kropki?.appendChild(kropka);
  });

  const strzalki = qsa("#pokoje-karuzela [data-pokoje-krok]");
  const odswiezStrzalki = () => {
    const maks = pas.scrollWidth - pas.clientWidth;
    if (kropki) {
      kropki.hidden = maks <= 1;
      const aktywna = Math.round(pas.scrollLeft / krok());
      kropki.querySelectorAll(".pokoje-karuzela__dot").forEach((k, i) => k.classList.toggle("active", i === aktywna));
    }
    strzalki.forEach((strzalka) => {
      const wstecz = Number(strzalka.dataset.pokojeKrok) < 0;
      strzalka.hidden = maks <= 1;
      // Strzałka na krańcu jest przezroczysta, ale zostaje na miejscu i przejmuje kliknięcie —
      // dzięki temu klik przy krawędzi nie otwiera przypadkiem zdjęcia pod nią (jak w galerii „O nas").
      const naKrancu = wstecz ? pas.scrollLeft <= 1 : pas.scrollLeft >= maks - 1;
      strzalka.style.opacity = naKrancu ? "0" : "1";
    });
  };
  strzalki.forEach((strzalka) => {
    strzalka.addEventListener("click", () => {
      pas.scrollBy({ left: Number(strzalka.dataset.pokojeKrok) * pas.clientWidth, behavior: "smooth" });
    });
  });
  pas.addEventListener("scroll", odswiezStrzalki, { passive: true });
  window.addEventListener("resize", odswiezStrzalki);
  odswiezStrzalki();
}

/** Komunikat inline (formularz kontaktowy i zamówienie). Pusty tekst chowa element. */
function ustawKomunikat(element, text, error = false) {
  if (!element) return;
  element.textContent = text;
  element.hidden = !text;
  element.classList.toggle("contact-form__message--error", error);
  element.classList.toggle("contact-form__message--success", !error && Boolean(text));
}

const ETYKIETY_IKON_WYZWANIA = {
  wine: "kieliszek wina",
  sprout: "pęd rośliny",
  square: "kwadrat",
  users: "dwie osoby",
  "map-pin": "pinezka mapy",
  clock: "zegar",
  mail: "koperta"
};

/**
 * Wyzwanie antyspamowe z /api/contact/challenge — wspólne dla kontaktu i zamówienia.
 * Zwraca { zaladuj(), odpowiedz() }; odpowiedz() = { challenge_token, selected_icon } albo null.
 */
function utworzWyzwanie({ options, target, message }) {
  let challenge = null;
  let selectedIcon = null;

  function renderChallenge(data) {
    challenge = data;
    selectedIcon = null;
    target.setAttribute("href", `#icon-${data.target}`);
    options.replaceChildren();
    data.options.forEach((icon) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "contact-challenge__option";
      button.dataset.icon = icon;
      button.setAttribute("aria-label", ETYKIETY_IKON_WYZWANIA[icon] || "ikona");
      button.setAttribute("aria-pressed", "false");
      button.innerHTML = `<svg aria-hidden="true"><use href="#icon-${icon}"></use></svg>`;
      button.addEventListener("click", () => {
        selectedIcon = icon;
        options.querySelectorAll("button").forEach((other) =>
          other.setAttribute("aria-pressed", String(other === button))
        );
        ustawKomunikat(message, "");
      });
      options.append(button);
    });
  }

  async function zaladuj() {
    ustawKomunikat(message, "Ładowanie zadania...");
    try {
      const response = await fetch(`${KORZEN}api/contact/challenge`, {
        cache: "no-store",
        headers: { Accept: "application/json" }
      });
      const data = await response.json();
      if (!response.ok || !data.token || !data.target || !Array.isArray(data.options)) {
        throw new Error("challenge");
      }
      renderChallenge(data);
      ustawKomunikat(message, "");
    } catch (_) {
      challenge = null;
      options.replaceChildren();
      ustawKomunikat(message, "Nie udało się przygotować zabezpieczenia. Odśwież stronę.", true);
    }
  }

  function odpowiedz() {
    if (!challenge || !selectedIcon) return null;
    return { challenge_token: challenge.token, selected_icon: selectedIcon };
  }

  return { zaladuj, odpowiedz };
}

function initContactForm() {
  const form = qs("#contact-form");
  const options = qs("#contact-challenge-options");
  const target = qs("#contact-challenge-target use");
  const challengeMessage = qs("#contact-challenge-message");
  const formStatus = qs("#contact-form-status");
  if (!form || !options || !target) return;

  const wyzwanie = utworzWyzwanie({ options, target, message: challengeMessage });
  const setMessage = ustawKomunikat;
  const loadChallenge = wyzwanie.zaladuj;

  loadChallenge();

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const odpowiedzWyzwania = wyzwanie.odpowiedz();
    if (!odpowiedzWyzwania) {
      setMessage(challengeMessage, "Wybierz ikonę przed wysłaniem wiadomości.", true);
      return;
    }

    const submit = form.querySelector('button[type="submit"]');
    submit.disabled = true;
    setMessage(formStatus, "Wysyłanie wiadomości...");
    const dane = Object.fromEntries(new FormData(form).entries());
    Object.assign(dane, odpowiedzWyzwania);

    try {
      const response = await fetch(`${KORZEN}api/contact`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(dane)
      });
      const result = await response.json();
      if (!response.ok || !result.ok) {
        const error = new Error(result.komunikat || "Nie udało się wysłać wiadomości.");
        error.code = result.kod;
        throw error;
      }
      form.reset();
      setMessage(formStatus, "Dziękujemy za wiadomość. Skontaktujemy się wkrótce.");
      await loadChallenge();
    } catch (error) {
      setMessage(formStatus, error.message || "Nie udało się wysłać wiadomości. Spróbuj ponownie.", true);
      if (error.code === "challenge") await loadChallenge();
    } finally {
      submit.disabled = false;
    }
  });
}

// Sekcja #noclegi: formularz to natywny GET na kartę obiektu Booking.com —
// działa bez JS. Tu tylko podpowiadamy daty (jutro / pojutrze) i pilnujemy,
// żeby wyjazd był po przyjeździe. Bez preventDefault — submit nawiguje sam.
function initNoclegi() {
  const form = qs("#noclegi-form");
  if (!form) return;

  const checkin = form.elements.checkin;
  const checkout = form.elements.checkout;
  if (!checkin || !checkout) return;

  // Lokalna data ISO (YYYY-MM-DD) — toISOString() zwraca UTC i wieczorem cofa o dzień.
  const isoLocal = (d) =>
    `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const addDays = (d, n) => {
    const r = new Date(d);
    r.setDate(r.getDate() + n);
    return r;
  };

  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const tomorrow = isoLocal(addDays(today, 1));
  const dayAfter = isoLocal(addDays(today, 2));

  // Nie nadpisuj wartości wpisanej przez użytkownika (powrót z bfcache / „Wstecz").
  if (!checkin.value) checkin.value = tomorrow;
  if (!checkout.value) checkout.value = dayAfter;
  checkin.min = tomorrow;
  checkout.min = dayAfter;

  checkin.addEventListener("change", () => {
    if (!checkin.value) return;
    const minOut = isoLocal(addDays(new Date(checkin.value + "T00:00:00"), 1));
    checkout.min = minOut;
    if (!checkout.value || checkout.value <= checkin.value) checkout.value = minOut;
  });
}

async function loadGalleryFromJSON() {
  const carousel = qs("#gallery-swiper");
  if (!carousel) return;

  try {
    const response = await fetch("./data/o_nas_galeria.json");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    const items = Array.isArray(data.gallery) ? data.gallery.filter(item => item.active === true).sort((a, b) => a.order - b.order) : [];

    if (items.length === 0) {
      console.warn("Gallery: no active items found");
      return;
    }

    // Generate HTML for gallery items
    const html = items
      .map(item => `
        <a class="gallery-swiper__link" href="./${item.path}" data-glightbox="gallery" data-title="${qs0(item.title)}">
          <img class="gallery-swiper__slide rounded-md" src="./${item.path}" alt="${qs0(item.alt)}" loading="lazy">
        </a>
      `)
      .join("");

    // Remove CTA box temporarily
    const ctaBox = carousel.querySelector(".gallery-swiper__cta");
    let ctaBoxHTML = null;
    if (ctaBox) {
      ctaBoxHTML = ctaBox.outerHTML;
      ctaBox.remove();
    }

    // Insert gallery items
    carousel.insertAdjacentHTML("beforeend", html);

    // Add CTA box back at the end
    if (ctaBoxHTML) {
      carousel.insertAdjacentHTML("beforeend", ctaBoxHTML);
      // Show the box now that elements are ready
      const newCtaBox = carousel.querySelector(".gallery-swiper__cta");
      if (newCtaBox) newCtaBox.style.display = "";
    }
  } catch (err) {
    console.error("Failed to load gallery:", err);
  }
}

function qs0(str) {
  return (str || "").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function initGallerySwiperDots() {
  const carousel = qs("#gallery-swiper");
  const dotsContainer = qs("#gallery-swiper-dots");
  if (!carousel || !dotsContainer) return;

  // Setup navigation buttons
  const prevBtn = qs("#gallery-prev");
  const nextBtn = qs("#gallery-next");
  if (prevBtn && nextBtn) {
    prevBtn.addEventListener("click", () => {
      const slideWidth = carousel.children[0].offsetWidth;
      const gap = parseFloat(getComputedStyle(carousel).gap) || 0;
      carousel.scrollLeft -= slideWidth + gap;
    });
    nextBtn.addEventListener("click", () => {
      const slideWidth = carousel.children[0].offsetWidth;
      const gap = parseFloat(getComputedStyle(carousel).gap) || 0;
      carousel.scrollLeft += slideWidth + gap;
    });
  }

  const itemCount = carousel.children.length;
  const isLastItemCta = carousel.children[itemCount - 1]?.classList.contains("gallery-swiper__cta");

  for (let i = 0; i < itemCount; i++) {
    const dot = document.createElement("button");
    dot.className = "gallery-swiper__dot" + (i === 0 ? " active" : "");
    dot.dataset.slide = i;

    if (isLastItemCta && i === itemCount - 1) {
      dot.classList.add("gallery-swiper__dot--cta");
      dot.setAttribute("aria-label", "Przejdź do sklepu");
    } else {
      dot.setAttribute("aria-label", `Zdjęcie ${i + 1}`);
    }

    dotsContainer.appendChild(dot);
  }

  const dots = qsa(".gallery-swiper__dot");

  const updateActiveDot = () => {
    const slideWidth = carousel.children[0].offsetWidth;
    const scrollPos = carousel.scrollLeft;
    const currentIndex = Math.round((scrollPos - parseFloat(getComputedStyle(carousel).paddingLeft)) / (slideWidth + parseFloat(getComputedStyle(carousel).gap)));

    dots.forEach(dot => dot.classList.remove("active"));
    if (dots[currentIndex]) dots[currentIndex].classList.add("active");
  };

  dots.forEach((dot, index) => {
    dot.addEventListener("click", () => {
      if (index >= carousel.children.length) return;

      let targetScroll = 0;
      const gap = parseFloat(getComputedStyle(carousel).gap) || 0;

      for (let i = 0; i < index; i++) {
        targetScroll += carousel.children[i].offsetWidth + gap;
      }

      carousel.scrollLeft = targetScroll;
    });
  });

  const updateNavButtonsVisibility = () => {
    const prevBtn = qs("#gallery-prev");
    const nextBtn = qs("#gallery-next");
    const canScroll = carousel.scrollWidth > carousel.clientWidth;
    const isAtStart = carousel.scrollLeft === 0;
    const isAtEnd = carousel.scrollLeft + carousel.clientWidth >= carousel.scrollWidth - 1;

    if (prevBtn) prevBtn.style.opacity = (canScroll && !isAtStart) ? "1" : "0";
    if (nextBtn) nextBtn.style.opacity = (canScroll && !isAtEnd) ? "1" : "0";
  };

  carousel.addEventListener("scroll", () => {
    updateActiveDot();
    updateNavButtonsVisibility();
  });

  updateNavButtonsVisibility();
  window.addEventListener("resize", updateNavButtonsVisibility);
}

function initGalleryGlightbox() {
  if (typeof GLightbox === "undefined") return;

  const glightbox = GLightbox({ selector: "[data-glightbox]" });

  const syncCarouselToGallery = () => {
    const carouselNow = qs("#gallery-swiper");
    if (!carouselNow) return;

    const slideIndex = glightbox.index || 0;
    const slideWidth = carouselNow.children[0].offsetWidth;
    const gap = parseFloat(getComputedStyle(carouselNow).gap);
    const padding = parseFloat(getComputedStyle(carouselNow).paddingLeft);
    carouselNow.scrollLeft = slideIndex * (slideWidth + gap) + padding;

    const dots = qsa(".gallery-swiper__dot");
    dots.forEach(dot => dot.classList.remove("active"));
    if (dots[slideIndex]) dots[slideIndex].classList.add("active");
  };

  glightbox.on("close", syncCarouselToGallery);

  let lastSyncIndex = -1;
  const syncInterval = setInterval(() => {
    const isOpen = document.body.classList.contains("glightbox-open");
    if (isOpen && (glightbox.index !== lastSyncIndex)) {
      lastSyncIndex = glightbox.index;
      syncCarouselToGallery();
    }
  }, 50);
}

document.addEventListener("DOMContentLoaded", async () => {
  initAgeGate();
  initStyleSwitcher();
  initTimeTheme();
  initHeroImage();
  initScrollReveal();
  initKotwicaPoZaladowaniu();
  initNavigation();
  initContactForm();
  initNoclegi();
  initPrzelacznikHero();
  initPrzelacznikSlowa();

  initWydarzenia();
  initNoclegiWydarzenie();
  initPokojeKaruzela();
  initOpisWiecej();
  // @info #kst: aby przetestowac szkielet nalezy dodac:
  //  -  && !location.search.includes("szkielet")
  //  - test po url: ?szkielet=1#sklep
  // Galeria „O nas" startuje od razu, równolegle — nie czeka na cennik (strona główna go nie
  // potrzebuje), bo do czasu jej wczytania w sekcji stoi pusty box.
  const galeria = loadGalleryFromJSON();
  // Cennik tylko tam, gdzie jest lista produktów (sklep.html); index.html jej nie ma.
  if (SKLEP_WLACZONY && qs("#lista-produktow")) {
    cennik = await zapewnijCennik();
    renderKategorie();
    if (renderSklep()) {
      initFilters();
      aktualizujOpisyKart();
    }
  }
  // Koszyk na każdej stronie (SPEC-013): po cenniku sklepu, przed blokiem ofert odmiany.
  await initKoszyk();
  // Po koszyku: po opłaceniu online czyści zapamiętany koszyk (SPEC-014).
  initPlatnosc();
  initWineOffer();
  await galeria;
  initGallerySwiperDots();
  initGalleryGlightbox();
});
