"""Podatkovni model uvoza paketa MATEA (poglavlje 4 i 6.4 specifikacije v0.5).

Pregled = jedan JSON (opis) + jedan CSV (signal). Izračunate značajke
(A, t, L, Lkor) ovdje se namjerno ne čuvaju; njih računa modul Analiza signala.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class Stanje(str, Enum):
    """Stanje pregleda nakon uvoza (slika 11)."""

    PRIHVACEN = "prihvaćen"      # ulazi u model
    ISKLJUCEN = "isključen"      # vidljiv u aplikaciji, ali ne ulazi u model
    IZDVOJEN = "izdvojen"        # ne ulazi u aplikaciju, samo u izvješće o uvozu


# Kod -> (stanje, tekst za korisnika). Tekst je obavezan (E-NF03: ne samo boja).
KODOVI: dict[str, tuple[Stanje, str]] = {
    # izdvaja se (par ne ulazi u aplikaciju)
    "JSON": (Stanje.IZDVOJEN, "JSON se ne može pročitati"),
    "JSON_POLJE": (Stanje.IZDVOJEN, "nedostaje ili je neispravno obvezno polje JSON-a"),
    "DATUM": (Stanje.IZDVOJEN, "datum pregleda nije ispravan ISO datum (GGGG-MM-DD)"),
    "NEPOZNATA_KOMPONENTA": (Stanje.IZDVOJEN, "komponenta nije M01–M04"),
    "DUPLIKAT_ID": (Stanje.IZDVOJEN, "pregled_id se ponavlja"),
    "PUTANJA_CSV": (Stanje.IZDVOJEN, "signal_datoteka nije naziv CSV-a u mapi JSON-a"),
    "NEDOSTAJE_CSV": (Stanje.IZDVOJEN, "JSON nema svoj CSV"),
    "BEZ_JSON": (Stanje.IZDVOJEN, "CSV nema svoj JSON"),
    "ZAGLAVLJE": (Stanje.IZDVOJEN, "zaglavlje CSV-a nije 'vrijeme_us;amplituda_V'"),
    "CSV_STUPCI": (Stanje.IZDVOJEN, "redak nema točno 2 vrijednosti"),
    "CSV_BROJ": (Stanje.IZDVOJEN, "vrijednost nije broj"),
    "NEKONACAN_BROJ": (Stanje.IZDVOJEN, "vrijednost nije konačan broj (NaN/beskonačno)"),
    "VRIJEME_NE_RASTE": (Stanje.IZDVOJEN, "vrijeme ne raste strogo"),
    "BROJ_TOCAKA": (Stanje.IZDVOJEN, "signal nema propisan broj točaka"),
    "MREZA_VREMENA": (Stanje.IZDVOJEN, "vremena nisu na mreži postupka (0–40 µs, korak 0,04 µs)"),
    "CSV": (Stanje.IZDVOJEN, "CSV se ne može pročitati"),
    # isključen (vidljiv, ali ne ulazi u model)
    "IDENTITET": (Stanje.ISKLJUCEN, "primjerak ili mjerno mjesto ne odgovara pravilima"),
    "NEUSPOREDIV_POSTUPAK": (Stanje.ISKLJUCEN, "postupak, frekvencija, pojačanje ili sprezanje ne odgovara pravilima"),
    "NEVALJANA_TEMPERATURA": (Stanje.ISKLJUCEN, "temperatura mjerenja nije broj unutar raspona korekcije"),
    "CIKLUSI": (Stanje.ISKLJUCEN, "podaci o ciklusima nisu ispravni"),
    "ZASICENJE": (Stanje.ISKLJUCEN, "signal je zasićen (|amplituda| ≥ granica zasićenja)"),
    "NEMA_ODJEKA": (Stanje.ISKLJUCEN, "u prozoru odjeka nema signala"),
    "ISKLUCI_UT_ZADRZI_CIKLUSE": (Stanje.ISKLJUCEN, "kvaliteta UT mjerenja je 'nevaljano' (ciklusi se zadržavaju)"),
    "KVALITETA": (Stanje.ISKLJUCEN, "nepoznata oznaka kvalitete"),
}


@dataclass
class Nalaz:
    """Jedan nalaz provjere: kod, opcionalni broj retka i detalj."""

    kod: str
    redak: int | None = None
    detalj: str = ""

    @property
    def stanje(self) -> Stanje:
        return KODOVI.get(self.kod, (Stanje.IZDVOJEN, ""))[0]

    def tekst(self) -> str:
        opis = KODOVI.get(self.kod, (None, self.kod))[1]
        dijelovi = [f"{self.kod}: {opis}"]
        if self.redak is not None:
            dijelovi.append(f"redak {self.redak}")
        if self.detalj:
            dijelovi.append(self.detalj)
        return " – ".join(dijelovi)


@dataclass
class Signal:
    """Mjerni podaci jednog CSV-a: vrijeme u µs, amplituda u V."""

    vrijeme_us: list[float]
    amplituda_V: list[float]

    def __len__(self) -> int:
        return len(self.vrijeme_us)


@dataclass
class Pregled:
    """Uvezen par JSON + CSV."""

    json_putanja: Path
    csv_putanja: Path | None
    podaci: dict                     # sadržaj JSON-a, ne mijenja se
    signal: Signal | None
    nalaz: Nalaz | None = None       # None = prihvaćen

    @property
    def pregled_id(self) -> str:
        return str(self.podaci.get("pregled_id", self.json_putanja.stem))

    @property
    def komponenta_id(self) -> str:
        return str(self.podaci.get("komponenta_id", "?"))

    @property
    def uloga(self) -> str:
        return str(self.podaci.get("uloga_zapisa", "?"))

    @property
    def stanje(self) -> Stanje:
        return Stanje.PRIHVACEN if self.nalaz is None else self.nalaz.stanje


@dataclass
class IzdvojenaDatoteka:
    """Datoteka ili par koji nije ušao u aplikaciju, s razlogom."""

    putanja: Path
    nalaz: Nalaz


@dataclass
class IzvjesceUvoza:
    """Rezultat uvoza paketa (E-F09): što je učitano, isključeno i izdvojeno."""

    mapa: Path
    pravila: dict
    povijest: list[Pregled] = field(default_factory=list)
    reference: list[Pregled] = field(default_factory=list)
    izdvojeni: list[IzdvojenaDatoteka] = field(default_factory=list)

    @property
    def pregledi(self) -> list[Pregled]:
        return self.povijest + self.reference

    @property
    def iskljuceni(self) -> list[Pregled]:
        return [p for p in self.pregledi if p.stanje == Stanje.ISKLJUCEN]

    def sazetak(self) -> str:
        n_pov = len(self.povijest)
        n_ref = len(self.reference)
        n_ok = sum(1 for p in self.povijest if p.stanje == Stanje.PRIHVACEN)
        return (
            f"Povijesni parovi: {n_pov}, reference: {n_ref}, "
            f"valjani povijesni: {n_ok}, isključeni: {len(self.iskljuceni)}, "
            f"izdvojeni: {len(self.izdvojeni)}"
        )
