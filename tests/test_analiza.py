"""Testovi analize, modela, prognoze, preporuke, radne pohrane i konfiguracije.

T02–T06 sa slajda 20 (MATEA_ZADATAK.pptx), javni testovi iz
testovi/TESTOVI_RACUNA.json i dodatni slučajevi iz 04_ISPORUKA_I_PRIHVACANJE.md.
Testovi nad pravim paketom traže varijablu MATEA_PAKET.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from matea.analiza import (
    GreskaAnalize, Status, analiziraj, analiziraj_komponentu, delta_nekv, dosegnut, gubitak_L,
    korigirani_L, odjek_u_prozoru, ols,
)
from matea.izvoz import izvezi_csv, izvezi_html
from matea.konfiguracija import NeispravnaKonfiguracija, Profil, ucitaj_profil
from matea.model import Signal
from matea.provjera import ucitaj_json
from matea.radna_pohrana import (
    OdbijenNoviPregled, dodaj_nove_preglede, spremi_izracun, ucitaj_povijest_izracuna,
    uvezi_novi_pregled, zapis_izracuna,
)
from matea.scenarij import pronadi_scenarije, ucitaj_scenarij
from matea.uvoz_paketa import uvezi_paket

PAKET = Path(os.environ["MATEA_PAKET"]) if os.environ.get("MATEA_PAKET") else None
treba_paket = pytest.mark.skipif(PAKET is None or not PAKET.is_dir(), reason="MATEA_PAKET nije zadan")
KOMP = ["M01", "M02", "M03", "M04"]


@pytest.fixture(autouse=True)
def privremena_pohrana(tmp_path, monkeypatch):
    monkeypatch.setenv("MATEA_RADNA_POHRANA", str(tmp_path / "pohrana"))


def _testovi_racuna():
    put = (PAKET / "testovi" / "TESTOVI_RACUNA.json") if PAKET else None
    if put and put.is_file():
        return {t["id"]: t for t in ucitaj_json(put)["testovi"]}
    return None


# ------------------------------------------------------------ T02 prozor odjeka
def test_T02_veci_vrh_izvan_prozora_ne_mijenja_A_ni_t():
    t = [i * 0.04 for i in range(101)]
    a = [0.0] * 101
    a[5] = 1.9            # početni impuls (0,20 µs), izvan prozora
    a[60] = -0.7          # odjek u prozoru 2,0–3,0 µs (2,40 µs), negativan
    s = Signal(t, a)
    A, tt = odjek_u_prozoru(s, (2.0, 3.0))
    assert A == pytest.approx(0.7) and tt == pytest.approx(2.4)


def test_T02_izjednacenje_uzima_raniju_tocku_i_granice_su_zatvorene():
    t = [i * 0.5 for i in range(9)]           # 0 … 4 µs
    a = [0, 0, 0.5, 0, -0.5, 0, 0, 0, 0]       # ista |A| na 1,0 i 2,0 µs
    assert odjek_u_prozoru(Signal(t, a), (1.0, 2.0)) == (0.5, 1.0)


def test_T05_A_nula_u_prozoru_nema_rezultata():
    s = Signal([0, 1, 2, 3], [1.0, 0.0, 0.0, 1.0])
    with pytest.raises(GreskaAnalize, match="A = 0"):
        odjek_u_prozoru(s, (1, 2))
    with pytest.raises(GreskaAnalize):
        odjek_u_prozoru(s, (10, 20))      # prazan prozor


# ------------------------------------------------------------ T03 pokazatelj i temperatura
def test_T03_L_i_Lkor():
    assert gubitak_L(1.0, 0.5) == pytest.approx(6.020599913279624, abs=1e-6)
    assert gubitak_L(1.0, 0.8) == pytest.approx(1.94, abs=0.005)
    assert gubitak_L(1.0, 1.0) == 0
    assert korigirani_L(2.70, 0.010, 50.0, 20.0) == pytest.approx(2.40, abs=1e-9)
    with pytest.raises(GreskaAnalize):
        gubitak_L(1.0, 0.0)


# ------------------------------------------------------------ T04 ciklusi
def test_T04_delta_Nekv():
    assert delta_nekv(2, 0, 80, 40) == pytest.approx(8.0)
    assert delta_nekv(2, 0, 20, 40) == pytest.approx(0.5)
    assert delta_nekv(2, 0, 40, 40) == pytest.approx(2.0)
    assert delta_nekv(0, -50, 50, 40) == 0        # 0 ciklusa je valjana nula
    with pytest.raises(GreskaAnalize):
        delta_nekv(1, 0, 10, 0)


# ------------------------------------------------------------ regresija
def test_REG01_pravac():
    a, b = ols([0, 2, 4, 6, 8, 10], [0, 0.2, 0.4, 0.6, 0.8, 1.0])
    assert a == pytest.approx(0.0, abs=1e-9) and b == pytest.approx(0.1)


def test_X_konstantan_nema_pravca():
    with pytest.raises(GreskaAnalize, match="ne varira"):
        ols([1] * 6, [0, 0.1, 0.2, 0.3, 0.4, 0.5])


def test_PRAG01_jednakost_je_dosezanje():
    assert dosegnut(3.0, 3.0)
    assert dosegnut(3.0 - 5e-7, 3.0)          # tolerancija 10⁻⁶ dB
    assert not dosegnut(3.0 - 2e-6, 3.0)


# ------------------------------------------------------------ sintetički paket za model
def _komponenta(**izmjene):
    k = {
        "komponenta_id": "M02", "naziv": "Test", "materijal": "CFRP", "primjerak_id": "M02-SN001",
        "mjerno_mjesto_id": "MP01", "postupak_id": "UT-M02-v1", "temperatura_referentna_C": 20.0,
        "kT_dB_po_C": 0.01, "temperatura_korekcija_min_C": -20, "temperatura_korekcija_max_C": 60,
        "prag_pregleda_dB": 3.0, "delta_T_referentna_C": 40.0, "Nekv_pocetni": 0.0,
        "datum_pocetka_pracenja": "2031-01-01", "prozor_odjeka_us": [2.0, 3.0],
    }
    k.update(izmjene)
    return k


class _P:
    """Minimalni Pregled za testove modela (bez datoteka)."""

    def __init__(self, i, A, n=1, Tmin=0.0, Tmax=40.0, T=20.0, nalaz=None, primjerak="M02-SN001", gap=False):
        from datetime import date, timedelta
        from matea.model import Nalaz
        g, m = 2031 + i // 12, i % 12 + 1
        poc = date(g, m, 1)
        kraj = (date(g + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
        if gap:
            poc = poc + timedelta(days=3)
        self.pregled_id = f"UT-{g}-{m:02d}-M02"
        self.komponenta_id = "M02"
        self.json_putanja = Path(self.pregled_id + ".json")
        self.csv_putanja = Path(self.pregled_id + ".csv")
        self.podaci = {"pregled_id": self.pregled_id, "komponenta_id": "M02", "primjerak_id": primjerak,
                       "datum_pregleda": kraj.isoformat(), "temperatura_mjerenja_C": T,
                       "ciklusi": {"broj": n, "Tmin_C": Tmin, "Tmax_C": Tmax,
                                   "pocetak_razdoblja": poc.isoformat(), "kraj_razdoblja": kraj.isoformat()}}
        self.signal = Signal([1.0, 2.5, 4.0], [1.5, A, 0.0])
        self.nalaz = Nalaz(nalaz) if nalaz else None

    @property
    def stanje(self):
        from matea.model import Stanje
        return Stanje.PRIHVACEN if self.nalaz is None else self.nalaz.stanje


class _Ref(_P):
    def __init__(self):
        super().__init__(0, 1.0)
        self.pregled_id = "REF-M02"
        self.podaci = {"pregled_id": "REF-M02", "komponenta_id": "M02", "primjerak_id": "M02-SN001",
                       "uloga_zapisa": "referenca", "temperatura_mjerenja_C": 20.0}


def _izvjesce(pregledi, k=None):
    from matea.model import IzvjesceUvoza
    k = k or _komponenta()
    iz = IzvjesceUvoza(mapa=Path("."), pravila={
        "presjek_povijesti": max(p.podaci["ciklusi"]["kraj_razdoblja"] for p in pregledi), "komponente": [k],
        "analiza": {"broj_provjernih_zapisa": 6, "minimalno_trening_zapisa": 6, "MAE_max_dB": 0.3,
                    "nagib_negativan_tolerancija": 1e-9, "tolerancija_praga_dB": 1e-6, "eksponent_ciklusa": 2}})
    iz.povijest = pregledi
    iz.reference = [_Ref()]
    return iz, k


def _scen(dn=1.0, n=12):
    # n ciklusa s rasponom koji daje ΔNekv = dn mjesečno uz ΔTref 40
    raspon = 40 * dn ** 0.5
    return [{"mjesec": f"2032-{m:02d}", "primjerak_id": "M02-SN001", "broj_ciklusa": 1,
             "Tmin_C": 0.0, "Tmax_C": raspon} for m in range(1, n + 1)]


def _L_u_A(L):
    return 10 ** (-L / 20)


def _linearno(b=0.1, a=0.5, n=12, **kw):
    return [_P(i, _L_u_A(a + b * (i + 1)), **kw) for i in range(n)]


def test_model_i_prognoza_pregled_do_mjeseca():
    iz, k = _izvjesce(_linearno(b=0.2, a=0.0))           # Lkor = 0,2·Nekv, Nekv_presjek = 12 → 2,4 dB
    r = analiziraj_komponentu(iz, k, _scen(dn=1.0))
    assert r.model_prihvacen and r.b == pytest.approx(0.2) and r.MAE == pytest.approx(0, abs=1e-9)
    assert r.Nekv_presjek == pytest.approx(12)
    assert r.status == Status.PREGLED_DO_MJESECA and r.prvi_mjesec == "2032-03" and r.rok == "2032-03-01"


def test_PROG_M02_brojcani_primjer_ozujak():
    """2,40 dB na presjeku, b = 0,10, +2 Nekv mjesečno, prag 3,00 → ožujak, rok 1. 3."""
    iz, k = _izvjesce(_linearno(b=0.1, a=2.4 - 0.1 * 12))
    r = analiziraj_komponentu(iz, k, _scen(dn=2.0))
    assert r.a + r.b * r.Nekv_presjek == pytest.approx(2.4)
    assert [round(m.Lpred, 6) for m in r.prognoza[:3]] == [2.6, 2.8, 3.0]
    assert r.prvi_mjesec.endswith("-03") and r.rok.endswith("-03-01")


def test_bez_prelaska_praga_ne_tvrdi_sigurnost():
    iz, k = _izvjesce(_linearno(b=0.01, a=0.1))
    r = analiziraj_komponentu(iz, k, _scen())
    assert r.status == Status.BEZ_PRELASKA_PRAGA
    assert r.preporuka == "Model ne predviđa prelazak praga u zadanom scenariju"
    assert "sigurn" not in r.preporuka.lower()


def test_pregled_sada_koristi_zadnji_valjani_Lkor_cak_i_bez_prognoze():
    pregledi = _linearno(b=0.3, a=0.0, n=10)          # premalo za model, ali zadnji Lkor = 3,0 ≥ prag
    iz, k = _izvjesce(pregledi)
    r = analiziraj_komponentu(iz, k, _scen())
    assert r.status == Status.PREGLED_SADA and r.preporuka == "Potreban pregled sada"
    assert not r.model_prihvacen and "premalo valjanih" in r.razlog   # alarm i nedostupnost su dvije informacije


def test_T05_premalo_valjanih_nema_lazne_prognoze():
    iz, k = _izvjesce(_linearno(n=11))
    r = analiziraj_komponentu(iz, k, _scen())
    assert r.status == Status.NEMA_PROGNOZE and r.prognoza == []
    assert "premalo valjanih mjerenja (11 < 12)" in r.razlog


def test_T06_MAE_iznad_praga_blokira_prognozu():
    Ls = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 2.6, 2.7, 2.8, 2.9, 3.0, 3.1]
    pregledi = [_P(i, _L_u_A(L)) for i, L in enumerate(Ls)]
    k = _komponenta(prag_pregleda_dB=10.0)
    iz, k = _izvjesce(pregledi, k)
    r = analiziraj_komponentu(iz, k, _scen())
    assert r.MAE == pytest.approx(2.0, abs=1e-6)
    assert r.status == Status.NEMA_PROGNOZE and "MAE" in r.razlog and r.prognoza == []


def test_REG_NEG_negativan_b_odbija_model():
    iz, k = _izvjesce(_linearno(b=-0.02, a=1.0))
    r = analiziraj_komponentu(iz, k, _scen())
    assert r.status == Status.NEMA_PROGNOZE and "Model nije prikladan za prognozu" in r.razlog


def test_b_numericka_nula_postaje_nula():
    iz, k = _izvjesce([_P(i, _L_u_A(1.0)) for i in range(12)])
    r = analiziraj_komponentu(iz, k, _scen())
    assert r.model_prihvacen and r.b == 0.0 and r.a == pytest.approx(1.0)


def test_nevaljan_UT_zadrzava_cikluse():
    pregledi = _linearno(b=0.1, a=0.0, n=13)
    pregledi[5].nalaz = __import__("matea.model", fromlist=["Nalaz"]).Nalaz("ISKLUCI_UT_ZADRZI_CIKLUSE")
    iz, k = _izvjesce(pregledi)
    r = analiziraj_komponentu(iz, k, _scen())
    assert r.n_valjanih == 12
    assert r.tocke[5].Nekv == pytest.approx(6) and not r.tocke[5].u_modelu
    assert r.Nekv_presjek == pytest.approx(13)          # ciklusi nevaljanog UT-a su pribrojeni


def test_praznina_izlozenosti_blokira_prognozu():
    pregledi = _linearno(n=12)
    pregledi[4] = _P(4, pregledi[4].signal.amplituda_V[1], gap=True)
    iz, k = _izvjesce(pregledi)
    r = analiziraj_komponentu(iz, k, _scen())
    assert r.status in (Status.NEMA_PROGNOZE, Status.PREGLED_SADA) and "praznina izloženosti" in r.razlog


def test_drugi_primjerak_ne_ulazi_u_model():
    pregledi = _linearno(n=12)
    pregledi[-1] = _P(11, 0.5, primjerak="M02-SN002")
    iz, k = _izvjesce(pregledi)
    r = analiziraj_komponentu(iz, k, _scen())
    assert not r.tocke[-1].u_modelu and "drugi primjerak" in r.tocke[-1].razlog
    assert r.status == Status.NEMA_PROGNOZE


def test_temperatura_izvan_raspona_nema_korekcije():
    pregledi = _linearno(n=12)
    pregledi[3].podaci["temperatura_mjerenja_C"] = 80.0
    iz, k = _izvjesce(pregledi)
    r = analiziraj_komponentu(iz, k, _scen())
    assert r.tocke[3].L is not None and r.tocke[3].Lkor is None and not r.tocke[3].u_modelu


# ------------------------------------------------------------ pravi paket
@treba_paket
def test_javni_testovi_racuna_iz_paketa():
    t = _testovi_racuna()
    assert gubitak_L(t["LOG-01"]["Aref_V"], t["LOG-01"]["A_V"]) == pytest.approx(t["LOG-01"]["L_dB"], abs=1e-6)
    tt = t["TEMP-01"]
    assert korigirani_L(tt["Lizm_dB"], tt["kT_dB_po_C"], tt["T_C"], tt["Tref_C"]) == pytest.approx(tt["Lkor_dB"])
    n = t["N-01"]
    assert delta_nekv(n["n"], n["Tmin_C"], n["Tmax_C"], n["delta_T_ref_C"]) == pytest.approx(n["delta_Nekv"])
    a, b = ols(t["REG-01"]["Nekv"], t["REG-01"]["Lkor_dB"])
    assert (a, b) == (pytest.approx(t["REG-01"]["a"], abs=1e-9), pytest.approx(t["REG-01"]["b"]))
    assert dosegnut(t["PRAG-01"]["vrijednost_dB"], t["PRAG-01"]["prag_dB"]) is t["PRAG-01"]["dosegnut"]


@pytest.fixture(scope="module")
def iz_paketa():
    if PAKET is None or not PAKET.is_dir():
        pytest.skip("MATEA_PAKET nije zadan")
    return uvezi_paket(PAKET, Profil.ISTRAZIVAC)


def _scenarij(ime="temperaturni_scenarij_2034.json"):
    p = next(p for p in pronadi_scenarije(PAKET) if p.name == ime)
    return ucitaj_scenarij(p, 2034, KOMP)


@treba_paket
def test_scenariji_su_valjani():
    s = [ucitaj_scenarij(p, 2034, KOMP) for p in pronadi_scenarije(PAKET)]
    assert [x.scenarij_id for x in s] == ["SC-2034-OSNOVNI", "SC-2034-BLAZI", "SC-2034-POJACANI"]
    assert all(x.greska is None for x in s)


@treba_paket
def test_paket_odgovara_oglednom_prikazu_slajda_18(iz_paketa):
    r = analiziraj(iz_paketa, _scenarij())
    ocek = {"M01": (Status.BEZ_PRELASKA_PRAGA, 1.16), "M02": (Status.PREGLED_DO_MJESECA, 4.80),
            "M03": (Status.BEZ_PRELASKA_PRAGA, 0.74), "M04": (Status.BEZ_PRELASKA_PRAGA, 2.80)}
    for kid, (st, kraj) in ocek.items():
        assert r[kid].status == st, kid
        assert r[kid].L_kraj == pytest.approx(kraj, abs=0.005), kid
        assert r[kid].n_valjanih == 35 and r[kid].MAE <= 0.30
    assert r["M02"].prvi_mjesec == "2034-03" and r["M02"].rok == "2034-03-01"


@treba_paket
def test_promjena_scenarija_mijenja_rok(iz_paketa):
    blazi = analiziraj(iz_paketa, _scenarij("temperaturni_scenarij_2034_blazi.json"))
    pojacani = analiziraj(iz_paketa, _scenarij("temperaturni_scenarij_2034_pojacani.json"))
    assert blazi["M02"].prvi_mjesec > "2034-03" > pojacani["M02"].prvi_mjesec


@treba_paket
def test_ponovljivost_izracuna(iz_paketa):
    a = analiziraj(iz_paketa, _scenarij())
    b = analiziraj(uvezi_paket(PAKET, Profil.ISTRAZIVAC), _scenarij())
    for kid in KOMP:
        assert (a[kid].a, a[kid].b, a[kid].MAE, [m.Lpred for m in a[kid].prognoza]) == \
               (b[kid].a, b[kid].b, b[kid].MAE, [m.Lpred for m in b[kid].prognoza])


@treba_paket
def test_povijest_izracuna_se_cuva_i_izvoz(iz_paketa, tmp_path):
    sc = _scenarij()
    z1 = zapis_izracuna(iz_paketa, sc, analiziraj(iz_paketa, sc), "uvoz paketa")
    sc2 = _scenarij("temperaturni_scenarij_2034_pojacani.json")
    z2 = zapis_izracuna(iz_paketa, sc2, analiziraj(iz_paketa, sc2), "promjena scenarija")
    p1, p2 = spremi_izracun(z1), spremi_izracun(z2)
    assert p1 != p2 and p1.exists() and p2.exists()
    povijest = ucitaj_povijest_izracuna()
    assert [z["scenarij_id"] for z in povijest] == ["SC-2034-OSNOVNI", "SC-2034-POJACANI"]
    m02 = z1["komponente"]["M02"]
    assert z1["verzija_pravila"] == "1.0" and z1["scenarij_id"] == "SC-2034-OSNOVNI"
    assert len(m02["prognoza"]) == 12 and m02["a"] is not None and m02["MAE_dB"] is not None
    assert len(m02["koristena_mjerenja"]) == 35
    h = izvezi_html(z1, tmp_path / "izvj.html", z2)
    c = izvezi_csv(z1, tmp_path / "izvj.csv")
    assert "SC-2034-OSNOVNI" in h.read_text(encoding="utf-8")
    assert len(c.read_text(encoding="utf-8-sig").strip().splitlines()) == 1 + 4 * 12


@treba_paket
def test_novi_pregled_u_radnu_pohranu_i_ponovni_izracun(tmp_path):
    iz = uvezi_paket(PAKET, Profil.ISTRAZIVAC)
    izvor = PAKET / "podaci" / "povijest" / "2033" / "12"
    novi = tmp_path / "novi"
    novi.mkdir()
    p = json.loads((izvor / "UT-2033-12-M02.json").read_text(encoding="utf-8"))
    p.update(pregled_id="UT-2034-01-M02", datum_pregleda="2034-01-31", signal_datoteka="UT-2034-01-M02.csv")
    p["ciklusi"].update(pocetak_razdoblja="2034-01-01", kraj_razdoblja="2034-01-31")
    (novi / "UT-2034-01-M02.json").write_text(json.dumps(p), encoding="utf-8")
    shutil.copy(izvor / "UT-2033-12-M02.csv", novi / "UT-2034-01-M02.csv")
    otisak = (izvor / "UT-2033-12-M02.json").read_bytes()

    uvezi_novi_pregled(iz, novi / "UT-2034-01-M02.json")
    iz2 = uvezi_paket(PAKET, Profil.ISTRAZIVAC)
    dodani = dodaj_nove_preglede(iz2)
    assert [d.pregled_id for d in dodani] == ["UT-2034-01-M02"]
    r = analiziraj(iz2, _scenarij())["M02"]
    assert r.n_valjanih == 36 and r.prognoza[0].mjesec == "2034-02" and len(r.prognoza) == 11
    assert (izvor / "UT-2033-12-M02.json").read_bytes() == otisak          # izvornik nepromijenjen

    with pytest.raises(OdbijenNoviPregled, match="već postoji"):
        uvezi_novi_pregled(iz2, novi / "UT-2034-01-M02.json")


@treba_paket
def test_novi_pregled_s_rupom_u_razdoblju_se_odbija(tmp_path):
    iz = uvezi_paket(PAKET, Profil.ISTRAZIVAC)
    izvor = PAKET / "podaci" / "povijest" / "2033" / "12"
    p = json.loads((izvor / "UT-2033-12-M01.json").read_text(encoding="utf-8"))
    p.update(pregled_id="UT-2034-03-M01", datum_pregleda="2034-03-31", signal_datoteka="X.csv")
    p["ciklusi"].update(pocetak_razdoblja="2034-03-01", kraj_razdoblja="2034-03-31")
    (tmp_path / "X.json").write_text(json.dumps(p), encoding="utf-8")
    shutil.copy(izvor / "UT-2033-12-M01.csv", tmp_path / "X.csv")
    with pytest.raises(OdbijenNoviPregled, match="mora početi 2034-01-01"):
        uvezi_novi_pregled(iz, tmp_path / "X.json")


# ------------------------------------------------------------ konfiguracija (bugovi 1 i 2)
def test_konfiguracija_se_ne_cita_iz_radne_mape(tmp_path, monkeypatch):
    (tmp_path / "konfiguracija.json").write_text('{"aktivni_profil": "Istrazivac"}', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    from matea import konfiguracija
    assert konfiguracija.DATOTEKA.parent != tmp_path


def test_neispravna_konfiguracija_ne_rusi(tmp_path):
    k = tmp_path / "konfiguracija.json"
    k.write_text("{nije json", encoding="utf-8")
    with pytest.raises(NeispravnaKonfiguracija):
        ucitaj_profil(k)
    k.write_text('{"aktivni_profil": "Voditeljica"}', encoding="utf-8")
    assert ucitaj_profil(k) == Profil.VODITELJICA
