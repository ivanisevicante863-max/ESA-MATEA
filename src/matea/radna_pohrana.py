"""Radna pohrana aplikacije: povijest izračuna i novi pregledi.

Nastavnikov paket se nikad ne mijenja (E-NF02). Sve što aplikacija zapisuje
ide u zasebnu mapu (zadano %USERPROFILE%\\MATEA_radna_pohrana, ili varijabla
okoline MATEA_RADNA_POHRANA):

    izracuni/<vrijeme>_<scenarij>.json   jedan zapis po izračunu (čuvaju se svi)
    novi_pregledi/<paket_id>/...         JSON + CSV novih događaja
    izvoz/                               izvezena izvješća (HTML, CSV)
"""
from __future__ import annotations

import json
import os
import re
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

from .analiza import RezultatKomponente
from .model import IzvjesceUvoza, Nalaz, Pregled
from .provjera import provjeri_par, ucitaj_json
from .uvoz_paketa import _uvezi_mapu


def mapa_pohrane() -> Path:
    mapa = Path(os.environ.get("MATEA_RADNA_POHRANA") or Path.home() / "MATEA_radna_pohrana")
    mapa.mkdir(parents=True, exist_ok=True)
    return mapa


def _paket_id(iz: IzvjesceUvoza) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", str(iz.pravila.get("paket_id", "paket")))


# ------------------------------------------------------------ povijest izračuna
def zapis_izracuna(iz: IzvjesceUvoza, scenarij, rezultati: dict[str, RezultatKomponente], razlog: str) -> dict:
    komponente = {}
    for kid, r in rezultati.items():
        komponente[kid] = {
            "primjerak_id": r.komponenta.get("primjerak_id"),
            "status": r.status.value,
            "preporuka": r.preporuka,
            "razlog": r.razlog,
            "prag_dB": r.prag,
            "referenca": r.referenca.pregled_id if r.referenca else None,
            "Aref_V": r.Aref,
            "a": r.a, "b": r.b, "MAE_dB": r.MAE,
            "a_prilagodba": r.a_prilagodba, "b_prilagodba": r.b_prilagodba,
            "broj_valjanih": r.n_valjanih,
            "Nekv_presjek": r.Nekv_presjek,
            "zadnji_valjani_Lkor_dB": r.zadnji_Lkor,
            "zadnji_valjani_pregled": r.zadnji_pregled,
            "koristena_mjerenja": [
                {"pregled_id": t.pregled_id, "skup": t.skup, "Nekv": t.Nekv, "Lkor_dB": t.Lkor}
                for t in r.tocke if t.u_modelu
            ],
            "iskljucena_mjerenja": [
                {"pregled_id": t.pregled_id, "razlog": t.razlog} for t in r.tocke if not t.u_modelu
            ],
            "prognoza": [
                {"mjesec": m.mjesec, "delta_Nekv": m.delta_Nekv, "Nekv": m.Nekv, "Lpred_dB": m.Lpred,
                 "doseze_prag": m.dosegnut} for m in r.prognoza
            ],
            "prvi_mjesec_dosezanja": r.prvi_mjesec,
            "rok": r.rok,
            "upozorenja": r.upozorenja,
        }
    return {
        "datum_izracuna": datetime.now().isoformat(timespec="seconds"),
        "razlog_izracuna": razlog,
        "paket_id": iz.pravila.get("paket_id"),
        "mapa_paketa": str(iz.mapa),
        "verzija_pravila": iz.pravila.get("verzija_pravila"),
        "presjek_povijesti": iz.pravila.get("presjek_povijesti"),
        "scenarij_id": scenarij.scenarij_id if scenarij else None,
        "scenarij_verzija": scenarij.podaci.get("verzija") if scenarij else None,
        "scenarij_izvor": (scenarij.podaci.get("izvor") or {}).get("model_temperature_verzija") if scenarij else None,
        "broj_povijesnih": len(iz.povijest),
        "novi_pregledi": [p.pregled_id for p in iz.povijest if "novi_pregledi" in p.json_putanja.parts],
        "komponente": komponente,
    }


def spremi_izracun(zapis: dict) -> Path:
    mapa = mapa_pohrane() / "izracuni"
    mapa.mkdir(exist_ok=True)
    vrijeme = zapis["datum_izracuna"].replace(":", "-")
    ime = f"{vrijeme}_{zapis.get('scenarij_id') or 'bez_scenarija'}.json"
    putanja = mapa / ime
    n = 1
    while putanja.exists():          # nikad ne prepisuj prethodni izračun
        n += 1
        putanja = mapa / ime.replace(".json", f"_{n}.json")
    putanja.write_text(json.dumps(zapis, ensure_ascii=False, indent=1), encoding="utf-8")
    return putanja


def ucitaj_povijest_izracuna() -> list[dict]:
    mapa = mapa_pohrane() / "izracuni"
    zapisi = []
    for p in sorted(mapa.glob("*.json")) if mapa.is_dir() else []:
        try:
            z = json.loads(p.read_text(encoding="utf-8"))
            z["_datoteka"] = str(p)
            zapisi.append(z)
        except (OSError, ValueError):
            continue
    return zapisi


def prethodni_izracun(zapis: dict) -> dict | None:
    """Zadnji spremljeni izračun istog paketa prije zadanog (za usporedbu)."""
    for z in reversed(ucitaj_povijest_izracuna()):
        if z.get("paket_id") == zapis.get("paket_id") and z.get("datum_izracuna") < zapis.get("datum_izracuna"):
            return z
    return None


# ------------------------------------------------------------ novi pregledi
class OdbijenNoviPregled(ValueError):
    pass


def mapa_novih(iz: IzvjesceUvoza) -> Path:
    return mapa_pohrane() / "novi_pregledi" / _paket_id(iz)


def dodaj_nove_preglede(iz: IzvjesceUvoza) -> list[Pregled]:
    """Učitava ranije prihvaćene nove preglede iz radne pohrane u izvješće uvoza."""
    mapa = mapa_novih(iz)
    if not mapa.is_dir():
        return []
    novi = _uvezi_mapu(mapa, "povijest", iz.pravila, iz, rekurzivno=True)
    postojeci = {p.pregled_id for p in iz.pregledi}
    dodani = [p for p in novi if p.pregled_id not in postojeci]
    iz.povijest.extend(dodani)
    iz.povijest.sort(key=lambda p: (p.komponenta_id, str(p.podaci.get("datum_pregleda"))))
    return dodani


def uvezi_novi_pregled(iz: IzvjesceUvoza, json_putanja: Path) -> Pregled:
    """Provjerava novi događaj i kopira ga (JSON + CSV) u radnu pohranu.

    Uvjeti: par prolazi iste provjere kao paket, pregled_id je nov, primjerak je
    aktualni, razdoblje ciklusa počinje dan nakon zadnjeg poznatog razdoblja te
    komponente i završava na datum pregleda.
    """
    json_putanja = Path(json_putanja)
    r = provjeri_par(json_putanja, iz.pravila, ocekivana_uloga="povijest")
    if isinstance(r, Nalaz):
        raise OdbijenNoviPregled(f"Par je izdvojen: {r.tekst()}")
    p: Pregled = r
    if any(x.pregled_id == p.pregled_id for x in iz.pregledi):
        raise OdbijenNoviPregled(f"pregled_id {p.pregled_id} već postoji")
    k = next((k for k in iz.pravila["komponente"] if k["komponenta_id"] == p.komponenta_id), None)
    if p.podaci.get("primjerak_id") != k.get("primjerak_id"):
        raise OdbijenNoviPregled("Drugi primjerak: zamjena zahtijeva novu referencu i zaseban niz (nova specifikacija).")
    c = p.podaci.get("ciklusi") or {}
    krajevi = [
        (x.podaci.get("ciklusi") or {}).get("kraj_razdoblja")
        for x in iz.povijest if x.komponenta_id == p.komponenta_id
    ]
    krajevi = [k_ for k_ in krajevi if isinstance(k_, str)]
    if krajevi:
        ocekivano = (date.fromisoformat(max(krajevi)) + timedelta(days=1)).isoformat()
        if c.get("pocetak_razdoblja") != ocekivano:
            raise OdbijenNoviPregled(
                f"Razdoblje ciklusa mora početi {ocekivano} (dan nakon zadnjeg poznatog razdoblja), "
                f"a počinje {c.get('pocetak_razdoblja')}.")
    cilj = mapa_novih(iz) / p.komponenta_id
    cilj.mkdir(parents=True, exist_ok=True)
    for izvor in (p.json_putanja, p.csv_putanja):
        if (cilj / izvor.name).exists():
            raise OdbijenNoviPregled(f"{izvor.name} već postoji u radnoj pohrani")
    for izvor in (p.json_putanja, p.csv_putanja):
        shutil.copy2(izvor, cilj / izvor.name)
    return p


def ukloni_nove_preglede(iz: IzvjesceUvoza) -> int:
    """Briše samo kopije novih pregleda iz radne pohrane (nikad izvornik paketa)."""
    mapa = mapa_novih(iz)
    if not mapa.is_dir():
        return 0
    n = len(list(mapa.rglob("*.json")))
    shutil.rmtree(mapa)
    return n
