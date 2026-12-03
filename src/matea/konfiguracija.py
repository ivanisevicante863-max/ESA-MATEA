"""Testna konfiguracija prototipa: aktivni profil (E-F08).

Stvarna prijava nije dio prototipa. Profil se čita iz konfiguracija.json
(u radnoj mapi aplikacije), npr. {"aktivni_profil": "Istrazivac"}.
Bez datoteke vrijedi profil Istraživač.
"""
from __future__ import annotations

import json
from enum import Enum
from pathlib import Path


class Profil(str, Enum):
    ISTRAZIVAC = "Istrazivac"
    VODITELJICA = "Voditeljica"

    @property
    def smije_uvoziti(self) -> bool:
        return self is Profil.ISTRAZIVAC

    @property
    def naziv(self) -> str:
        return {"Istrazivac": "Istraživač", "Voditeljica": "Voditeljica"}[self.value]


def ucitaj_profil(putanja: str | Path = "konfiguracija.json") -> Profil:
    putanja = Path(putanja)
    if not putanja.is_file():
        return Profil.ISTRAZIVAC
    podaci = json.loads(putanja.read_text(encoding="utf-8"))
    vrijednost = str(podaci.get("aktivni_profil", "Istrazivac")).replace("ž", "z").replace("Ž", "Z")
    for p in Profil:
        if p.value.lower() == vrijednost.lower():
            return p
    raise ValueError(f"Nepoznat profil u {putanja}: {vrijednost!r}")
