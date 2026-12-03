"""Provjera jednog para JSON + CSV (E-F09, E-F10, dio E-F11–E-F13).

Modul samo čita datoteke; ništa ne zapisuje (E-NF02).
Redoslijed provjera prati provjeri_paket.py iz paketa v1.0, tako da prvi
pronađeni kod odgovara očekivanjima iz testovi/OCEKIVANJA_UVOZA.json.
"""
from __future__ import annotations

import csv
import json
import math
from datetime import date
from pathlib import Path

from .model import Nalaz, Pregled, Signal, Stanje

OBVEZNA_POLJA = [
    "verzija_formata", "vrsta_podataka", "uloga_zapisa", "pregled_id",
    "komponenta_id", "primjerak_id", "mjerno_mjesto_id", "datum_pregleda",
    "postupak_id", "temperatura_mjerenja_C", "ultrazvuk", "signal_datoteka",
]
ZAGLAVLJE_CSV = ["vrijeme_us", "amplituda_V"]
TOLERANCIJA_VREMENA = 1e-8


class GreskaJson(ValueError):
    pass


def ucitaj_json(putanja: Path) -> dict:
    """Strogo čitanje JSON-a: ponovljeni ključ ili NaN/Infinity su pogreška."""

    def parovi(stavke):
        izlaz = {}
        for k, v in stavke:
            if k in izlaz:
                raise GreskaJson(f"ponovljen ključ '{k}'")
            izlaz[k] = v
        return izlaz

    def nedopusten(x):
        raise GreskaJson(f"nedopušten broj {x}")

    tekst = Path(putanja).read_text(encoding="utf-8-sig")
    return json.loads(tekst, object_pairs_hook=parovi, parse_constant=nedopusten)


def je_broj(v) -> bool:
    """0 je broj; None, prazno, NaN i beskonačno nisu (6.4)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def postavke_komponente(pravila: dict, komponenta_id) -> dict | None:
    return next(
        (k for k in pravila.get("komponente", []) if k.get("komponenta_id") == komponenta_id),
        None,
    )


def procitaj_signal(csv_putanja: Path) -> tuple[Signal | None, Nalaz | None]:
    """Čita CSV signala. Vraća (signal, None) ili (None, nalaz s brojem retka)."""
    vremena: list[float] = []
    amplitude: list[float] = []
    try:
        with open(csv_putanja, encoding="utf-8-sig", newline="") as f:
            citac = csv.reader(f, delimiter=";")
            zaglavlje = next(citac, [])
            if [z.strip() for z in zaglavlje] != ZAGLAVLJE_CSV:
                return None, Nalaz("ZAGLAVLJE", 1, f"pronađeno: '{';'.join(zaglavlje)}'")
            prazni_retci = 0
            for broj_retka, redak in enumerate(citac, start=2):
                if not redak or all(not c.strip() for c in redak):
                    prazni_retci += 1          # prazni retci na kraju se zanemaruju
                    continue
                if prazni_retci:
                    return None, Nalaz("CSV_STUPCI", broj_retka - prazni_retci, "prazan redak usred podataka")
                if len(redak) != 2:
                    return None, Nalaz("CSV_STUPCI", broj_retka, f"pronađeno {len(redak)} vrijednosti")
                try:
                    t, a = float(redak[0]), float(redak[1])
                except ValueError:
                    return None, Nalaz("CSV_BROJ", broj_retka, f"'{';'.join(redak)}'")
                if not (math.isfinite(t) and math.isfinite(a)):
                    return None, Nalaz("NEKONACAN_BROJ", broj_retka, f"'{';'.join(redak)}'")
                if vremena and t <= vremena[-1]:
                    opis = "ponavlja se" if t == vremena[-1] else "pada"
                    return None, Nalaz("VRIJEME_NE_RASTE", broj_retka, f"vrijeme {opis} ({t:g} nakon {vremena[-1]:g})")
                vremena.append(t)
                amplitude.append(a)
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        return None, Nalaz("CSV", None, str(e))
    return Signal(vremena, amplitude), None


def _provjeri_mrezu(signal: Signal, k: dict) -> Nalaz | None:
    if len(signal) != k["broj_tocaka"]:
        return Nalaz("BROJ_TOCAKA", None, f"pronađeno {len(signal)}, očekivano {k['broj_tocaka']}")
    t = signal.vrijeme_us
    if abs(t[0] - k["vrijeme_pocetno_us"]) > TOLERANCIJA_VREMENA or abs(t[-1] - k["vrijeme_zavrsno_us"]) > TOLERANCIJA_VREMENA:
        return Nalaz("MREZA_VREMENA", None, f"raspon {t[0]:g}–{t[-1]:g} µs")
    for i in range(1, len(t)):
        if abs(t[i] - t[i - 1] - k["dt_us"]) > TOLERANCIJA_VREMENA:
            return Nalaz("MREZA_VREMENA", i + 2, f"korak {t[i] - t[i - 1]:g} µs")
    return None


def _provjeri_json(p: dict, k: dict | None, ocekivana_uloga: str | None) -> Nalaz | None:
    """Provjere JSON-a prije čitanja CSV-a. Vraća prvi nalaz ili None."""
    if k is None:
        return Nalaz("NEPOZNATA_KOMPONENTA", None, f"komponenta_id = {p.get('komponenta_id')!r}")
    nedostaju = [x for x in OBVEZNA_POLJA if x not in p]
    if nedostaju:
        return Nalaz("JSON_POLJE", None, "nedostaje: " + ", ".join(nedostaju))
    if p["verzija_formata"] != "1.0" or p["vrsta_podataka"] != "sinteticki_nastavni":
        return Nalaz("JSON_POLJE", None, "verzija_formata ili vrsta_podataka")
    if p["uloga_zapisa"] not in ("povijest", "referenca") or (
        ocekivana_uloga and p["uloga_zapisa"] != ocekivana_uloga
    ):
        return Nalaz("JSON_POLJE", None, f"uloga_zapisa = {p['uloga_zapisa']!r}")
    try:
        datum = date.fromisoformat(p["datum_pregleda"])
    except (TypeError, ValueError):
        return Nalaz("DATUM", None, f"datum_pregleda = {p['datum_pregleda']!r}")
    temp = p["temperatura_mjerenja_C"]
    if not je_broj(temp) or not k["temperatura_korekcija_min_C"] <= temp <= k["temperatura_korekcija_max_C"]:
        return Nalaz("NEVALJANA_TEMPERATURA", None, f"temperatura_mjerenja_C = {temp!r}")
    if p["primjerak_id"] != k["primjerak_id"] or p["mjerno_mjesto_id"] != k["mjerno_mjesto_id"]:
        return Nalaz("IDENTITET", None, f"{p['primjerak_id']} / {p['mjerno_mjesto_id']}")
    u = p.get("ultrazvuk") or {}
    if (
        p["postupak_id"] != k["postupak_id"]
        or u.get("frekvencija_MHz") != k["frekvencija_MHz"]
        or u.get("pojacanje_dB") != k["pojacanje_dB"]
        or u.get("sprezanje_id") != k["sprezanje_id"]
    ):
        return Nalaz("NEUSPOREDIV_POSTUPAK", None,
                     f"{p['postupak_id']}, {u.get('frekvencija_MHz')} MHz, {u.get('pojacanje_dB')} dB")
    if p["uloga_zapisa"] == "povijest":
        c = p.get("ciklusi") or {}
        n = c.get("broj")
        if (
            not isinstance(n, int) or isinstance(n, bool) or n < 0
            or not je_broj(c.get("Tmin_C")) or not je_broj(c.get("Tmax_C"))
            or c["Tmax_C"] < c["Tmin_C"]
        ):
            return Nalaz("CIKLUSI", None, "broj ≥ 0, Tmax ≥ Tmin")
        try:
            pocetak = date.fromisoformat(c["pocetak_razdoblja"])
            kraj = date.fromisoformat(c["kraj_razdoblja"])
        except (KeyError, TypeError, ValueError):
            return Nalaz("CIKLUSI", None, "datumi razdoblja")
        if pocetak > kraj or kraj != datum:
            return Nalaz("CIKLUSI", None, "razdoblje mora završiti na datum pregleda")
    return None


def _provjeri_signal_sadrzaj(p: dict, k: dict, s: Signal) -> Nalaz | None:
    granica = k["granica_zasicenja_V"]
    if any(abs(a) >= granica for a in s.amplituda_V):
        return Nalaz("ZASICENJE", None, f"|amplituda| ≥ {granica} V")
    od, do = k["prozor_odjeka_us"]
    u_prozoru = [a for t, a in zip(s.vrijeme_us, s.amplituda_V) if od <= t <= do]
    if not u_prozoru or all(a == 0 for a in u_prozoru):
        return Nalaz("NEMA_ODJEKA", None, f"prozor {od}–{do} µs")
    kvaliteta = (p.get("ultrazvuk") or {}).get("kvaliteta")
    if kvaliteta == "nevaljano":
        return Nalaz("ISKLUCI_UT_ZADRZI_CIKLUSE", None, p.get("napomena_kvalitete", ""))
    if kvaliteta == "zasiceno":
        return Nalaz("ZASICENJE", None, "kvaliteta = zasiceno")
    if kvaliteta != "valjano":
        return Nalaz("KVALITETA", None, f"kvaliteta = {kvaliteta!r}")
    return None


def provjeri_par(json_putanja: Path, pravila: dict, ocekivana_uloga: str | None = None):
    """Provjerava par i vraća Pregled ili Nalaz (ako se par izdvaja).

    Isključeni pregled (npr. NEVALJANA_TEMPERATURA) i dalje se vraća kao
    Pregled sa signalom, da ga korisnik može pogledati (6.4: "vidljiv").
    """
    json_putanja = Path(json_putanja)
    try:
        p = ucitaj_json(json_putanja)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        return Nalaz("JSON", None, str(e))
    if not isinstance(p, dict):
        return Nalaz("JSON", None, "vršni element nije objekt")

    k = postavke_komponente(pravila, p.get("komponenta_id"))
    nalaz_json = _provjeri_json(p, k, ocekivana_uloga)
    if nalaz_json and nalaz_json.stanje == Stanje.IZDVOJEN:
        return nalaz_json

    # Uparivanje JSON -> CSV
    ime = p.get("signal_datoteka")
    if not isinstance(ime, str) or Path(ime).name != ime or not ime.lower().endswith(".csv"):
        return Nalaz("PUTANJA_CSV", None, f"signal_datoteka = {ime!r}")
    csv_putanja = json_putanja.parent / ime
    if not csv_putanja.is_file():
        return Nalaz("NEDOSTAJE_CSV", None, f"traženo: {ime}")

    signal, nalaz_csv = procitaj_signal(csv_putanja)
    if nalaz_csv:
        return nalaz_csv
    nalaz_mreza = _provjeri_mrezu(signal, k)
    if nalaz_mreza:
        return nalaz_mreza

    nalaz = nalaz_json or _provjeri_signal_sadrzaj(p, k, signal)
    return Pregled(json_putanja, csv_putanja, p, signal, nalaz)
