"""Temperaturni scenarij za godinu prognoze (temperaturni_scenarij_2034.json i scenariji/*.json).

Scenarij se samo čita. Provjera: točno jedan redak po (komponenta, mjesec) za
12 mjeseci godine prognoze, broj ciklusa nenegativan cijeli broj, Tmax ≥ Tmin.
Redoslijed u datoteci nije ugovor: retci se sortiraju po mjesecu.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .provjera import je_broj, ucitaj_json


@dataclass
class Scenarij:
    putanja: Path
    podaci: dict
    redovi: dict[str, list[dict]] = field(default_factory=dict)   # komponenta -> 12 redaka
    greska: str | None = None

    @property
    def scenarij_id(self) -> str:
        return str(self.podaci.get("scenarij_id", self.putanja.stem))

    @property
    def opis(self) -> str:
        kljuc = self.scenarij_id.rsplit("-", 1)[-1].upper()
        ime = {"OSNOVNI": "Osnovni", "BLAZI": "Blaži", "POJACANI": "Pojačani"}.get(kljuc, kljuc.capitalize())
        return f"{ime} ({self.scenarij_id})"

    def za_komponentu(self, kid: str) -> list[dict] | None:
        return self.redovi.get(kid)


def ucitaj_scenarij(putanja: Path, godina: int, komponente: list[str]) -> Scenarij:
    putanja = Path(putanja)
    try:
        podaci = ucitaj_json(putanja)
    except (OSError, ValueError) as e:
        return Scenarij(putanja, {}, greska=f"{putanja.name} se ne može pročitati: {e}")
    s = Scenarij(putanja, podaci)
    if podaci.get("godina") != godina:
        s.greska = f"scenarij je za godinu {podaci.get('godina')}, a prognoza za {godina}"
        return s
    ocekivani = [f"{godina}-{m:02d}" for m in range(1, 13)]
    vidjeni: set[tuple[str, str]] = set()
    for red in podaci.get("mjeseci", []):
        kid, mj = red.get("komponenta_id"), red.get("mjesec")
        n = red.get("broj_ciklusa")
        if (kid, mj) in vidjeni:
            s.greska = f"ponovljen redak {kid} {mj}"
            return s
        vidjeni.add((kid, mj))
        if mj not in ocekivani:
            s.greska = f"mjesec {mj!r} nije u godini {godina}"
            return s
        if (not isinstance(n, int) or isinstance(n, bool) or n < 0
                or not je_broj(red.get("Tmin_C")) or not je_broj(red.get("Tmax_C"))
                or red["Tmax_C"] < red["Tmin_C"]):
            s.greska = f"neispravan redak {kid} {mj} (broj ciklusa ≥ 0, Tmax ≥ Tmin)"
            return s
        s.redovi.setdefault(kid, []).append(red)
    for kid in komponente:
        mjeseci = sorted(r["mjesec"] for r in s.redovi.get(kid, []))
        if mjeseci != ocekivani:
            s.greska = f"za {kid} nema svih 12 mjeseci"
            return s
        s.redovi[kid].sort(key=lambda r: r["mjesec"])
    return s


def pronadi_scenarije(paket: Path) -> list[Path]:
    """Glavni scenarij prvi, zatim alternativni iz mape scenariji."""
    paket = Path(paket)
    popis = sorted(paket.glob("temperaturni_scenarij_*.json"))
    if (paket / "scenariji").is_dir():
        popis += sorted((paket / "scenariji").glob("*.json"))
    return popis
