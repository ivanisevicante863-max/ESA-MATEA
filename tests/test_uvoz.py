"""Testovi uvoza i provjere parova (E-F08, E-F09, E-F10, E-NF02).

Testovi nad pravim paketom traže mapu MATEA_STUDENTI_v1_0. Putanja se zadaje
varijablom okoline MATEA_PAKET; bez nje se ti testovi preskaču.
Paket se ne kopira u repozitorij (poglavlje 10).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

import pytest

from matea.konfiguracija import Profil
from matea.model import Nalaz, Pregled, Stanje
from matea.provjera import provjeri_par, ucitaj_json
from matea.uvoz_paketa import NemaPravaUvoza, uvezi_paket

PAKET = Path(os.environ.get("MATEA_PAKET", "")) if os.environ.get("MATEA_PAKET") else None
treba_paket = pytest.mark.skipif(PAKET is None or not PAKET.is_dir(), reason="MATEA_PAKET nije zadan")


@pytest.fixture(scope="module")
def izvjesce():
    return uvezi_paket(PAKET, Profil.ISTRAZIVAC)


# ---------------------------------------------------------------- T01-a / E-F09
@treba_paket
def test_paket_144_plus_4(izvjesce):
    assert len(izvjesce.povijest) == 144
    assert len(izvjesce.reference) == 4
    assert izvjesce.izdvojeni == []


@treba_paket
def test_140_valjanih_4_iskljucena(izvjesce):
    valjani = [p for p in izvjesce.povijest if p.stanje == Stanje.PRIHVACEN]
    assert len(valjani) == 140
    assert len(izvjesce.iskljuceni) == 4
    assert {p.nalaz.kod for p in izvjesce.iskljuceni} == {"ISKLUCI_UT_ZADRZI_CIKLUSE"}


@treba_paket
def test_36_po_komponenti_i_1001_tocka(izvjesce):
    for kid in ("M01", "M02", "M03", "M04"):
        assert sum(p.komponenta_id == kid for p in izvjesce.povijest) == 36
    assert all(len(p.signal) == 1001 for p in izvjesce.pregledi)


@treba_paket
def test_testovi_ulazi_nisu_dio_glavnog_uvoza(izvjesce):
    assert not any("testovi" in p.json_putanja.parts for p in izvjesce.pregledi)


# -------------------------------------------------------- T01–T14 iz paketa
def _slucajevi():
    if PAKET is None or not PAKET.is_dir():
        return []
    oc = ucitaj_json(PAKET / "testovi" / "OCEKIVANJA_UVOZA.json")
    return [(s["slucaj"], s["datoteka"], s["ocekivanje"]) for s in oc["slucajevi"]]


@treba_paket
@pytest.mark.parametrize("slucaj,datoteka,ocekivanje", _slucajevi())
def test_izolirani_ulazi(slucaj, datoteka, ocekivanje):
    pravila = ucitaj_json(PAKET / "pravila_analize.json")
    r = provjeri_par(PAKET / "testovi" / datoteka, pravila)
    if isinstance(r, Pregled):
        stvarno = "PRIHVACENO" if r.nalaz is None else r.nalaz.kod
    else:
        stvarno = r.kod
    assert stvarno == ocekivanje, slucaj


# ------------------------------------------------------------ E-F08 profil
def test_voditeljica_nema_pravo_uvoza(tmp_path):
    # mapa ne postoji: dokaz da se ništa ne čita prije provjere profila
    with pytest.raises(NemaPravaUvoza, match="Profil nema pravo uvoza"):
        uvezi_paket(tmp_path / "ne_postoji", Profil.VODITELJICA)


# --------------------------------------------- uparivanje JSON <-> CSV (umjetni paket)
@pytest.fixture
def mali_paket(tmp_path):
    """Paket s jednim ispravnim parom, izveden iz pravog paketa."""
    if PAKET is None or not PAKET.is_dir():
        pytest.skip("MATEA_PAKET nije zadan")
    cilj = tmp_path / "paket"
    (cilj / "podaci" / "povijest" / "2031" / "01").mkdir(parents=True)
    (cilj / "podaci" / "reference").mkdir(parents=True)
    shutil.copy(PAKET / "pravila_analize.json", cilj)
    izvor = PAKET / "podaci" / "povijest" / "2031" / "01"
    for ime in ("UT-2031-01-M01.json", "UT-2031-01-M01.csv"):
        shutil.copy(izvor / ime, cilj / "podaci" / "povijest" / "2031" / "01" / ime)
    return cilj


def test_csv_bez_jsona_se_izdvaja(mali_paket):
    mapa = mali_paket / "podaci" / "povijest" / "2031" / "01"
    shutil.copy(mapa / "UT-2031-01-M01.csv", mapa / "VISAK.csv")
    iz = uvezi_paket(mali_paket, Profil.ISTRAZIVAC)
    assert len(iz.povijest) == 1
    assert [(d.putanja.name, d.nalaz.kod) for d in iz.izdvojeni] == [("VISAK.csv", "BEZ_JSON")]


def test_json_bez_csva_se_izdvaja(mali_paket):
    (mali_paket / "podaci" / "povijest" / "2031" / "01" / "UT-2031-01-M01.csv").unlink()
    iz = uvezi_paket(mali_paket, Profil.ISTRAZIVAC)
    assert iz.povijest == []
    assert [d.nalaz.kod for d in iz.izdvojeni] == ["NEDOSTAJE_CSV"]


def test_isti_pregled_id_dvaput(mali_paket):
    mapa = mali_paket / "podaci" / "povijest" / "2031" / "01"
    shutil.copy(mapa / "UT-2031-01-M01.json", mapa / "KOPIJA.json")
    shutil.copy(mapa / "UT-2031-01-M01.csv", mapa / "KOPIJA.csv")
    p = json.loads((mapa / "KOPIJA.json").read_text(encoding="utf-8"))
    p["signal_datoteka"] = "KOPIJA.csv"
    (mapa / "KOPIJA.json").write_text(json.dumps(p), encoding="utf-8")
    iz = uvezi_paket(mali_paket, Profil.ISTRAZIVAC)
    assert len(iz.povijest) == 1
    assert [d.nalaz.kod for d in iz.izdvojeni] == ["DUPLIKAT_ID"]


def test_redak_s_greskom_ima_broj_retka(mali_paket):
    csv_p = mali_paket / "podaci" / "povijest" / "2031" / "01" / "UT-2031-01-M01.csv"
    retci = csv_p.read_text(encoding="utf-8").splitlines()
    retci[14] = "0.52000000;abc"          # redak 15 u datoteci
    csv_p.write_text("\n".join(retci) + "\n", encoding="utf-8")
    iz = uvezi_paket(mali_paket, Profil.ISTRAZIVAC)
    nalaz = iz.izdvojeni[0].nalaz
    assert (nalaz.kod, nalaz.redak) == ("CSV_BROJ", 15)


# ---------------------------------------------------------- E-NF02 izvornik
@treba_paket
def test_uvoz_ne_mijenja_izvornik():
    def otisak():
        h = hashlib.sha256()
        for p in sorted((PAKET / "podaci").rglob("*")):
            if p.is_file():
                h.update(p.read_bytes())
        return h.hexdigest()

    prije = otisak()
    uvezi_paket(PAKET, Profil.ISTRAZIVAC)
    assert otisak() == prije
