"""Potwierdzanie platnosci online (Saferpay Payment Page) — SPEC-014, sekcja 4.

Jedno wejscie: `potwierdz(nr, klucz)`. Wola je powrot klienta (`platnosc.html` →
`POST /api/platnosc/potwierdz`) i powiadomienie Saferpay (`GET /api/platnosc/powiadomienie`).
Oba moga przyjsc, w dowolnej kolejnosci, takze rownolegle z dwoch procesow gunicorna —
blokada pliku zamowienia i status gwarantuja jedna platnosc i jeden komplet maili.

Ani powrot, ani powiadomienie nie sa dowodem zaplaty (powiadomienie nie ma podpisu):
wynik zawsze ustala `PaymentPage/Assert` z tokenem z naszego pliku.

Stany: oczekuje → oplacone | w_toku | nieoplacone | do_sprawdzenia.
Koncowe: oplacone, nieoplacone, do_sprawdzenia.
"""
from __future__ import annotations

import sys
from datetime import datetime
from decimal import Decimal

import kontakt
import saferpay
import zamowienia
import zamowienia_zapis

KONCOWE = ("oplacone", "nieoplacone", "do_sprawdzenia")
NieZnaleziono = zamowienia_zapis.NieZnaleziono


class PlatnoscNiepotwierdzona(RuntimeError):
    """Saferpay chwilowo nie odpowiada — nie wiemy jeszcze, jak skonczyla sie platnosc (503)."""


def _teraz() -> str:
    return zamowienia.teraz_lokalnie().isoformat(timespec="seconds")


def _zdarzenie(stan: dict, zdarzenie: str, **dodatkowe) -> None:
    stan["platnosc"]["historia"].append({"czas": _teraz(), "zdarzenie": zdarzenie, **dodatkowe})


def _log(nr: str, tekst: str) -> None:
    """Do dziennika procesu tylko numer i nazwa bledu — bez danych klienta (GUARDRAILS)."""
    print(f"platnosci: {nr}: {tekst}", file=sys.stderr)


def _wynik(stan: dict) -> dict:
    status = stan["platnosc"]["status"]
    if status == "oczekuje":  # dla klienta to samo co „przetwarzana”
        status = "w_toku"
    wynik = {"status": status}
    if status == "oplacone":
        wynik.update(numer=stan["numer"], suma=float(stan["rozliczenie"]["suma"]))
    return wynik


def _mail_do_sprawdzenia(stan: dict, powod: str) -> None:
    """Platnosc wymaga recznej kontroli w Backoffice — mail tylko do winnicy."""
    nr = stan["numer"]
    tresc = (
        f"Zamówienie {nr} wymaga sprawdzenia w Backoffice Saferpay.\n\n"
        f"Powód: {powod}\n"
        f"Kwota zamówienia: {zamowienia.kwota(Decimal(stan['rozliczenie']['suma']))} zł\n"
        f"Transakcja Saferpay: {stan['platnosc'].get('transakcja') or '(brak)'}\n\n"
        "Klient nie dostał potwierdzenia zamówienia. Skontaktuj się z nim po sprawdzeniu płatności:\n"
        f"{stan['zamowienie']['klient']['imie']}, {stan['zamowienie']['klient']['email']}, "
        f"{stan['zamowienie']['klient']['telefon']}\n"
    )
    try:
        kontakt.wyslij_wiadomosc(zamowienia.odbiorca_zamowien(),
                                 f"Zamówienie {nr} — PŁATNOŚĆ DO SPRAWDZENIA", tresc)
    except (kontakt.BladWysylki, kontakt.BrakKonfiguracji) as blad:
        _log(nr, f"mail do_sprawdzenia nie wyszedl ({type(blad).__name__})")


def _wyslij_maile(stan: dict) -> None:
    """Maile po oplaceniu. Blad maila do winnicy zostawia `maile_wyslane: false` —
    kolejne `potwierdz` (odswiezenie strony, powtorne powiadomienie) sprobuje znowu."""
    p = stan["platnosc"]
    oplata = {"metoda": p.get("metoda"), "transakcja": p.get("transakcja"),
              "liability_shift": p.get("liability_shift")}
    try:
        zamowienia.wyslij_maile(
            stan["zamowienie"], zamowienia.rozliczenie_z_zapisu(stan["rozliczenie"]),
            stan["numer"], datetime.fromisoformat(stan["utworzone"]),
            zamowienia.adres_publiczny() + "/", oplata)
    except (kontakt.BladWysylki, kontakt.BrakKonfiguracji) as blad:
        _zdarzenie(stan, "blad_maila", blad=type(blad).__name__)
        _log(stan["numer"], f"mail do winnicy nie wyszedl ({type(blad).__name__})")
        return
    stan["maile_wyslane"] = True
    _zdarzenie(stan, "maile")


def _sprawdz_w_saferpay(stan: dict, timeout: float) -> None:
    """Assert (gdy nie znamy jeszcze transakcji) i Capture (gdy AUTHORIZED). Zmienia `stan`."""
    p = stan["platnosc"]
    if not p.get("transakcja"):
        try:
            a = saferpay.potwierdz_wynik(p["token"], timeout=timeout)
        except saferpay.BladSaferpay as blad:
            if blad.tymczasowy:
                raise PlatnoscNiepotwierdzona(blad.nazwa) from blad
            p["status"] = "nieoplacone"
            _zdarzenie(stan, "assert_blad", blad=blad.nazwa)
            return
        _zdarzenie(stan, "assert", wynik=a["status"])
        if a["status"] == "PENDING":
            p["status"] = "w_toku"
            return
        if a["status"] not in ("AUTHORIZED", "CAPTURED"):
            p["status"] = "nieoplacone"
            return
        p.update(transakcja=a["transakcja"], metoda=a["metoda"],
                 liability_shift=a["liability_shift"])
        r = stan["rozliczenie"]
        if a["kwota_gr"] != r["kwota_gr"] or a["waluta"] != r["waluta"]:
            p["status"] = "do_sprawdzenia"
            _zdarzenie(stan, "rozna_kwota", otrzymano=a["kwota_gr"], waluta=a["waluta"])
            _mail_do_sprawdzenia(stan, (f"kwota w Saferpay ({a['kwota_gr']} gr {a['waluta']}) "
                                        f"różni się od zamówienia ({r['kwota_gr']} gr {r['waluta']})"))
            return
        if a["status"] == "CAPTURED":
            p["status"] = "oplacone"
            return

    # AUTHORIZED → Capture od razu (D2). Tu trafia tez ponowienie po nieudanym Capture.
    try:
        c = saferpay.rozlicz(p["transakcja"])
    except saferpay.BladSaferpay as blad:
        if blad.tymczasowy:
            raise PlatnoscNiepotwierdzona(blad.nazwa) from blad
        p["status"] = "do_sprawdzenia"
        _zdarzenie(stan, "capture_blad", blad=blad.nazwa)
        _mail_do_sprawdzenia(stan, f"autoryzacja bez rozliczenia, Capture odrzucony: {blad.nazwa}")
        return
    p["capture"] = c["capture"]
    p["status"] = "oplacone"
    _zdarzenie(stan, "capture", wynik=c["status"])


def potwierdz(nr: str, klucz: str | None, timeout: float = saferpay.TIMEOUT) -> dict:
    """Ustala stan platnosci i — raz — wysyla maile. Idempotentne.

    Rzuca NieZnaleziono (zly numer lub klucz) i PlatnoscNiepotwierdzona (Saferpay,
    siec albo dysk chwilowo niedostepne; stan na dysku zostaje do ponowienia).
    """
    try:
        return _potwierdz(nr, klucz, timeout)
    except OSError as blad:  # FileNotFoundError zamienia juz zamowienia_zapis na NieZnaleziono
        _log(str(nr), f"blad dysku ({type(blad).__name__})")
        raise PlatnoscNiepotwierdzona("DYSK") from blad


def _potwierdz(nr: str, klucz: str | None, timeout: float) -> dict:
    with zamowienia_zapis.blokada(nr, klucz) as stan:
        p = stan["platnosc"]
        if p["status"] not in KONCOWE and p.get("token"):
            try:
                _sprawdz_w_saferpay(stan, timeout)
            except PlatnoscNiepotwierdzona as blad:
                _zdarzenie(stan, "saferpay_niedostepny", blad=str(blad))
                zamowienia_zapis.zapisz(stan)
                _log(nr, f"Saferpay niedostepny: {blad}")
                raise
            zamowienia_zapis.zapisz(stan)
        if p["status"] == "oplacone" and not stan.get("maile_wyslane"):
            _wyslij_maile(stan)
            zamowienia_zapis.zapisz(stan)
        return _wynik(stan)
