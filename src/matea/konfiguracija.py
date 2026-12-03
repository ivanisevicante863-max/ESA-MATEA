"""Testna konfiguracija prototipa: aktivni profil (E-F08).

Stvarna prijava nije dio prototipa. Profil se čita iz konfiguracija.json u
MAPI APLIKACIJE (ne iz trenutne radne mape, pa se E-F08 ne može zaobići
pokretanjem iz druge mape). Bez datoteke vrijedi profil Istraživač.
Neispravna datoteka ne ruši aplikaciju: javlja NeispravnaKonfiguracija, a
sučelje tada radi s profilom bez prava uvoza (Voditeljica).
"""
from __future__ import annotations

import json
from enum import Enum
from pathlib import Path

MAPA_APLIKACIJE = Path(__file__).resolve().parents[2]
DATOTEKA = MAPA_APLIKACIJE / "konfiguracija.json"


class Profil(str, Enum):
    ISTRAZIVAC = "Istrazivac"
    VODITELJICA = "Voditeljica"

    @property
    def smije_uvoziti(self) -> bool:
        return self is Profil.ISTRAZIVAC

    @property
    def naziv(self) -> str:
        return {"Istrazivac": "Istraživač", "Voditeljica": "Voditeljica"}[self.value]


class NeispravnaKonfiguracija(ValueError):
    pass


def ucitaj_profil(putanja: str | Path | None = None) -> Profil:
    putanja = Path(putanja) if putanja is not None else DATOTEKA
    if not putanja.is_file():
        return Profil.ISTRAZIVAC
    try:
        podaci = json.loads(putanja.read_text(encoding="utf-8-sig"))
        if not isinstance(podaci, dict):
            raise ValueError("vršni element nije objekt")
    except (OSError, ValueError) as e:
        raise NeispravnaKonfiguracija(f"{putanja.name} nije ispravan JSON: {e}") from e
    vrijednost = str(podaci.get("aktivni_profil", "Istrazivac")).replace("ž", "z").replace("Ž", "Z")
    for p in Profil:
        if p.value.lower() == vrijednost.lower():
            return p
    raise NeispravnaKonfiguracija(f"Nepoznat profil u {putanja.name}: {vrijednost!r}")
