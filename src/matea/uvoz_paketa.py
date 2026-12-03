"""Uvoz paketa MATEA_STUDENTI_v1_0 (E-F08, E-F09).

uvezi_paket(mapa, profil) -> IzvjesceUvoza

* Prije čitanja ijedne datoteke provjerava aktivni profil (E-F08).
* Glavna povijest čita se samo iz podaci/povijest, reference samo iz
  podaci/reference. Ostale mape (testovi, scenariji, sheme ...) nikad se ne
  uvoze kao pregledi.
* Svaki JSON mora imati svoj CSV (polje signal_datoteka) i svaki CSV mora
  pripadati nekom JSON-u. CSV bez JSON-a izdvaja se s kodom BEZ_JSON.
* Izvornik se samo čita (E-NF02).
"""
from __future__ import annotations

from pathlib import Path

from .konfiguracija import Profil
from .model import IzdvojenaDatoteka, IzvjesceUvoza, Nalaz, Pregled
from .provjera import GreskaJson, provjeri_par, ucitaj_json

MAPA_POVIJEST = Path("podaci") / "povijest"
MAPA_REFERENCE = Path("podaci") / "reference"
DATOTEKA_PRAVILA = "pravila_analize.json"


class NemaPravaUvoza(PermissionError):
    def __init__(self):
        super().__init__("Profil nema pravo uvoza")


class NeispravanPaket(ValueError):
    pass


def _datoteke(mapa: Path, nastavak: str, rekurzivno: bool) -> list[Path]:
    uzorak = mapa.rglob("*") if rekurzivno else mapa.glob("*")
    return sorted(
        p for p in uzorak
        if p.is_file() and p.suffix.lower() == nastavak and not p.name.startswith(".")
    )


def _uvezi_mapu(mapa: Path, uloga: str, pravila: dict, izvjesce: IzvjesceUvoza,
                rekurzivno: bool) -> list[Pregled]:
    pregledi: list[Pregled] = []
    jsoni = _datoteke(mapa, ".json", rekurzivno)
    csvovi = set(_datoteke(mapa, ".csv", rekurzivno))
    upareni_csv: set[Path] = set()

    for j in jsoni:
        rezultat = provjeri_par(j, pravila, ocekivana_uloga=uloga)
        if isinstance(rezultat, Nalaz):
            izvjesce.izdvojeni.append(IzdvojenaDatoteka(j, rezultat))
            # CSV koji JSON imenuje i dalje se smatra uparenim
            try:
                ime = ucitaj_json(j).get("signal_datoteka")
                if isinstance(ime, str):
                    upareni_csv.add(j.parent / ime)
            except (OSError, ValueError, GreskaJson, AttributeError):
                pass
            continue
        if rezultat.csv_putanja in upareni_csv:
            izvjesce.izdvojeni.append(IzdvojenaDatoteka(
                j, Nalaz("PUTANJA_CSV", None, f"CSV {rezultat.csv_putanja.name} već pripada drugom JSON-u")))
            continue
        upareni_csv.add(rezultat.csv_putanja)
        pregledi.append(rezultat)

    for c in sorted(csvovi - upareni_csv):
        izvjesce.izdvojeni.append(IzdvojenaDatoteka(c, Nalaz("BEZ_JSON", None, c.name)))
    return pregledi


def uvezi_paket(mapa: str | Path, profil: Profil) -> IzvjesceUvoza:
    """Uvozi paket iz odabrane mape i vraća izvješće o uvozu."""
    if not profil.smije_uvoziti:
        raise NemaPravaUvoza()          # datoteka se ne čita (E-F08)

    mapa = Path(mapa)
    putanja_pravila = mapa / DATOTEKA_PRAVILA
    if not putanja_pravila.is_file():
        raise NeispravanPaket(f"U mapi nema {DATOTEKA_PRAVILA}. Odaberite mapu MATEA_STUDENTI_v1_0.")
    try:
        pravila = ucitaj_json(putanja_pravila)
    except (OSError, ValueError) as e:
        raise NeispravanPaket(f"{DATOTEKA_PRAVILA} se ne može pročitati: {e}") from e
    if not (mapa / MAPA_POVIJEST).is_dir():
        raise NeispravanPaket(f"U mapi nema {MAPA_POVIJEST.as_posix()}.")

    izvjesce = IzvjesceUvoza(mapa=mapa, pravila=pravila)
    izvjesce.povijest = _uvezi_mapu(mapa / MAPA_POVIJEST, "povijest", pravila, izvjesce, rekurzivno=True)
    if (mapa / MAPA_REFERENCE).is_dir():
        izvjesce.reference = _uvezi_mapu(mapa / MAPA_REFERENCE, "referenca", pravila, izvjesce, rekurzivno=False)

    # Jedinstven pregled_id u cijelom paketu
    vidjeni: set[str] = set()
    jedinstveni_pov, jedinstvene_ref = [], []
    for popis, cilj in ((izvjesce.povijest, jedinstveni_pov), (izvjesce.reference, jedinstvene_ref)):
        for p in popis:
            if p.pregled_id in vidjeni:
                izvjesce.izdvojeni.append(IzdvojenaDatoteka(p.json_putanja, Nalaz("DUPLIKAT_ID", None, p.pregled_id)))
            else:
                vidjeni.add(p.pregled_id)
                cilj.append(p)
    izvjesce.povijest, izvjesce.reference = jedinstveni_pov, jedinstvene_ref
    izvjesce.povijest.sort(key=lambda p: (p.komponenta_id, str(p.podaci.get("datum_pregleda"))))
    return izvjesce
