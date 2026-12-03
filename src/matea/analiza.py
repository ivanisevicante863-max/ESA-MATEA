"""Analiza signala, model opterećenja, trend, provjera modela i prognoza.

Slijedi upute/03_MATEMATICKA_PRAVILA.md iz paketa v1.0 i pravila_analize.json:

* A  = najveći |amplituda| u zatvorenom prozoru odjeka, t = najranija takva točka
* L  = 20·log10(Aref / A)                               [dB]
* Lkor = L − kT·(Tmjerenja − Tref)                       [dB]
* ΔNekv = n·((Tmax − Tmin)/ΔTref)²,  Nekv kumulativno po primjerku
* Lkor = a + b·Nekv (OLS), zadnjih 6 valjanih za vremensku provjeru,
  MAE ≤ 0,30 dB, ponovna prilagodba svim valjanim, b ≥ 0 (uz toleranciju)
* Lpred(m) = a + b·(Nekv_presjek + Σ budućih ΔNekv do kraja mjeseca m)

Modul ne čita i ne piše datoteke; sve dobiva od uvoza i scenarija.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum

from .model import IzvjesceUvoza, Pregled, Signal, Stanje
from .provjera import je_broj

TOLERANCIJA_PRAGA_DB = 1e-6


class GreskaAnalize(ValueError):
    """Izračun nije moguć (npr. A ≤ 0, prazan prozor). Tekst ide korisniku."""


# ------------------------------------------------------------------ signal
def odjek_u_prozoru(signal: Signal, prozor_us: tuple[float, float] | list[float]) -> tuple[float, float]:
    """Vraća (A, t): najveći |amplituda| u zatvorenom prozoru i najranije vrijeme te točke."""
    od, do = prozor_us
    najbolji: tuple[float, float] | None = None
    for t, a in zip(signal.vrijeme_us, signal.amplituda_V):
        if od <= t <= do:
            if najbolji is None or abs(a) > najbolji[0]:      # strogo veće -> kod izjednačenja ranija točka
                najbolji = (abs(a), t)
    if najbolji is None:
        raise GreskaAnalize(f"prozor {od}–{do} µs ne sadrži uzorke")
    if najbolji[0] <= 0:
        raise GreskaAnalize(f"A = 0 u prozoru {od}–{do} µs")
    return najbolji


def gubitak_L(Aref: float, A: float) -> float:
    if not (Aref > 0 and A > 0):
        raise GreskaAnalize("Aref i A moraju biti > 0")
    return 20.0 * math.log10(Aref / A)


def korigirani_L(L: float, kT: float, T: float, Tref: float) -> float:
    return L - kT * (T - Tref)


def delta_nekv(n: int, Tmin: float, Tmax: float, dTref: float, eksponent: float = 2.0) -> float:
    if dTref <= 0:
        raise GreskaAnalize("ΔTref mora biti > 0")
    return n * ((Tmax - Tmin) / dTref) ** eksponent


def ols(x: list[float], y: list[float]) -> tuple[float, float]:
    """Najmanji kvadrati sa slobodnim odsječkom. Vraća (a, b)."""
    if len(x) != len(y) or len(x) < 2:
        raise GreskaAnalize("premalo točaka za pravac")
    xs = sum(x) / len(x)
    ys = sum(y) / len(y)
    sxx = sum((xi - xs) ** 2 for xi in x)
    if sxx == 0:
        raise GreskaAnalize("Nekv ne varira u skupu za prilagodbu")
    b = sum((xi - xs) * (yi - ys) for xi, yi in zip(x, y)) / sxx
    return ys - b * xs, b


def dosegnut(vrijednost: float, prag: float, tolerancija: float = TOLERANCIJA_PRAGA_DB) -> bool:
    return vrijednost + tolerancija >= prag


# ------------------------------------------------------------------ rezultati
class Status(str, Enum):
    PREGLED_SADA = "PREGLED_SADA"
    PREGLED_DO_MJESECA = "PREGLED_DO_MJESECA"
    BEZ_PRELASKA_PRAGA = "BEZ_PRELASKA_PRAGA"
    NEMA_PROGNOZE = "NEMA_PROGNOZE"

    @property
    def boja(self) -> str:
        return {
            "PREGLED_SADA": "#c62828",
            "PREGLED_DO_MJESECA": "#ef6c00",
            "BEZ_PRELASKA_PRAGA": "#2e7d32",
            "NEMA_PROGNOZE": "#6b7280",
        }[self.value]

    @property
    def naziv_boje(self) -> str:
        return {"PREGLED_SADA": "crveno", "PREGLED_DO_MJESECA": "narančasto",
                "BEZ_PRELASKA_PRAGA": "zeleno", "NEMA_PROGNOZE": "sivo"}[self.value]


MJESECI = ["siječanj", "veljača", "ožujak", "travanj", "svibanj", "lipanj",
           "srpanj", "kolovoz", "rujan", "listopad", "studeni", "prosinac"]
MJESECI_GEN = ["siječnja", "veljače", "ožujka", "travnja", "svibnja", "lipnja",
               "srpnja", "kolovoza", "rujna", "listopada", "studenoga", "prosinca"]


def hr(v: float, n: int = 2) -> str:
    """Broj s decimalnim zarezom za tekst korisniku."""
    return f"{v:.{n}f}".replace(".", ",")


def naziv_mjeseca(mjesec: str, genitiv: bool = False) -> str:
    g, m = mjesec.split("-")
    return f"{(MJESECI_GEN if genitiv else MJESECI)[int(m) - 1]} {g}."


@dataclass
class TockaPovijesti:
    """Jedan povijesni pregled s izračunatim značajkama i Nekv na datum pregleda."""

    pregled: Pregled
    datum: date | None
    temperatura_C: float | None
    delta_Nekv: float | None = None
    Nekv: float | None = None
    A: float | None = None
    t_us: float | None = None
    L: float | None = None
    Lkor: float | None = None
    u_modelu: bool = False
    skup: str = ""                     # "prilagodba" / "provjera" / ""
    razlog: str = ""                   # zašto ne ulazi u model

    @property
    def pregled_id(self) -> str:
        return self.pregled.pregled_id


@dataclass
class MjesecPrognoze:
    mjesec: str                        # "2034-03"
    delta_Nekv: float
    Nekv: float
    Lpred: float
    dosegnut: bool


@dataclass
class RezultatKomponente:
    komponenta: dict
    status: Status = Status.NEMA_PROGNOZE
    preporuka: str = ""
    razlog: str = ""                   # obrazloženje statusa / zašto nema prognoze
    tocke: list[TockaPovijesti] = field(default_factory=list)
    referenca: Pregled | None = None
    Aref: float | None = None
    tref_us: float | None = None
    Nekv_presjek: float | None = None
    presjek: str = ""
    n_valjanih: int = 0
    a: float | None = None
    b: float | None = None
    a_prilagodba: float | None = None
    b_prilagodba: float | None = None
    MAE: float | None = None
    model_prihvacen: bool = False
    prognoza: list[MjesecPrognoze] = field(default_factory=list)
    prvi_mjesec: str | None = None
    rok: str | None = None
    trenutni_alarm: bool = False
    zadnji_Lkor: float | None = None
    zadnji_pregled: str | None = None
    upozorenja: list[str] = field(default_factory=list)

    @property
    def kid(self) -> str:
        return self.komponenta["komponenta_id"]

    @property
    def prag(self) -> float:
        return float(self.komponenta["prag_pregleda_dB"])

    @property
    def L_kraj(self) -> float | None:
        return self.prognoza[-1].Lpred if self.prognoza else None

    @property
    def kratki_status(self) -> str:
        if self.status == Status.PREGLED_SADA:
            return "PREGLED SADA"
        if self.status == Status.PREGLED_DO_MJESECA and self.prvi_mjesec:
            return f"PREGLED DO {naziv_mjeseca(self.prvi_mjesec, genitiv=True).upper()}"
        if self.status == Status.BEZ_PRELASKA_PRAGA:
            return "BEZ PRELASKA PRAGA"
        return "NEMA PROGNOZE"


# ------------------------------------------------------------------ pomoćno
def _datum(v) -> date | None:
    try:
        return date.fromisoformat(v)
    except (TypeError, ValueError):
        return None


def _provjeri_cikluse(c) -> str | None:
    if not isinstance(c, dict):
        return "nema objekta ciklusi"
    n = c.get("broj")
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        return "broj ciklusa nije nenegativan cijeli broj"
    if not je_broj(c.get("Tmin_C")) or not je_broj(c.get("Tmax_C")):
        return "Tmin/Tmax nisu konačni brojevi"
    if c["Tmax_C"] < c["Tmin_C"]:
        return "Tmax < Tmin"
    if _datum(c.get("pocetak_razdoblja")) is None or _datum(c.get("kraj_razdoblja")) is None:
        return "datumi razdoblja nisu ispravni"
    if _datum(c["pocetak_razdoblja"]) > _datum(c["kraj_razdoblja"]):
        return "početak razdoblja je nakon kraja"
    return None


def _nadi_referencu(iz: IzvjesceUvoza, k: dict) -> Pregled | None:
    for p in iz.reference:
        if p.komponenta_id == k["komponenta_id"] and p.podaci.get("primjerak_id") == k.get("primjerak_id"):
            return p
    return None


# ------------------------------------------------------------------ glavni izračun
def analiziraj_komponentu(iz: IzvjesceUvoza, k: dict, scenarij_redovi: list[dict] | None,
                          scenarij_greska: str | None = None) -> RezultatKomponente:
    pravila_an = iz.pravila.get("analiza", {})
    n_provjera = int(pravila_an.get("broj_provjernih_zapisa", 6))
    n_min_trening = int(pravila_an.get("minimalno_trening_zapisa", 6))
    mae_max = float(pravila_an.get("MAE_max_dB", 0.3))
    tol_b = float(pravila_an.get("nagib_negativan_tolerancija", 1e-9))
    tol_prag = float(pravila_an.get("tolerancija_praga_dB", TOLERANCIJA_PRAGA_DB))
    eksponent = float(pravila_an.get("eksponent_ciklusa", 2))

    r = RezultatKomponente(komponenta=k)
    r.presjek = str(iz.pravila.get("presjek_povijesti", ""))
    prozor = k["prozor_odjeka_us"]
    blokade: list[str] = []

    # 1) referenca
    ref = _nadi_referencu(iz, k)
    r.referenca = ref
    if ref is None:
        blokade.append("nema valjane reference za primjerak")
    elif ref.stanje != Stanje.PRIHVACEN:
        blokade.append(f"referenca {ref.pregled_id} nije valjana ({ref.nalaz.kod})")
    else:
        try:
            r.Aref, r.tref_us = odjek_u_prozoru(ref.signal, prozor)
        except GreskaAnalize as e:
            blokade.append(f"referenca: {e}")

    # 2) povijest aktualnog primjerka, sortirana po datumu
    pregledi = [p for p in iz.povijest if p.komponenta_id == k["komponenta_id"]]
    pregledi.sort(key=lambda p: (str(p.podaci.get("datum_pregleda")), p.pregled_id))
    Nekv = float(k.get("Nekv_pocetni", 0.0))
    ocekivani_pocetak = _datum(k.get("datum_pocetka_pracenja"))
    izlozenost_ok = True
    zadnji_kraj: date | None = None

    for p in pregledi:
        T = p.podaci.get("temperatura_mjerenja_C")
        tocka = TockaPovijesti(p, _datum(p.podaci.get("datum_pregleda")), T if je_broj(T) else None)
        r.tocke.append(tocka)

        if p.podaci.get("primjerak_id") != k.get("primjerak_id"):
            tocka.razlog = f"drugi primjerak ({p.podaci.get('primjerak_id')}); ne miješa se u model"
            continue

        # izloženost (ciklusi se broje i kad UT nije upotrebljiv)
        c = p.podaci.get("ciklusi")
        greska_c = _provjeri_cikluse(c)
        if greska_c is None:
            poc, kraj = _datum(c["pocetak_razdoblja"]), _datum(c["kraj_razdoblja"])
            if ocekivani_pocetak is not None and poc != ocekivani_pocetak:
                if poc > ocekivani_pocetak:
                    greska_c = f"praznina izloženosti {ocekivani_pocetak} – {poc - timedelta(days=1)}"
                else:
                    greska_c = f"preklapanje razdoblja od {poc}"
        if greska_c is None and izlozenost_ok:
            tocka.delta_Nekv = delta_nekv(c["broj"], c["Tmin_C"], c["Tmax_C"],
                                          float(k["delta_T_referentna_C"]), eksponent)
            Nekv += tocka.delta_Nekv
            tocka.Nekv = Nekv
            ocekivani_pocetak = kraj + timedelta(days=1)
            zadnji_kraj = kraj
        elif greska_c is not None:
            if izlozenost_ok:
                blokade.append(f"povijest izloženosti nije potpuna ({p.pregled_id}: {greska_c})")
            izlozenost_ok = False
            tocka.razlog = f"ciklusi: {greska_c}"

        # značajke signala (i za isključene, ako signal postoji – samo za prikaz)
        if p.signal is not None:
            try:
                tocka.A, tocka.t_us = odjek_u_prozoru(p.signal, prozor)
                if r.Aref:
                    tocka.L = gubitak_L(r.Aref, tocka.A)
                    if tocka.temperatura_C is not None and \
                            k["temperatura_korekcija_min_C"] <= tocka.temperatura_C <= k["temperatura_korekcija_max_C"]:
                        tocka.Lkor = korigirani_L(tocka.L, float(k["kT_dB_po_C"]), tocka.temperatura_C,
                                                  float(k["temperatura_referentna_C"]))
            except GreskaAnalize as e:
                tocka.razlog = tocka.razlog or str(e)

        if p.stanje != Stanje.PRIHVACEN:
            tocka.razlog = tocka.razlog or p.nalaz.tekst()
        elif tocka.Lkor is None:
            tocka.razlog = tocka.razlog or "Lkor nije izračunat (temperatura izvan raspona korekcije ili nema reference)"
        elif tocka.Nekv is None:
            tocka.razlog = tocka.razlog or "Nekv nije poznat (povijest izloženosti nije potpuna)"
        else:
            tocka.u_modelu = True

    presjek = _datum(r.presjek)
    if zadnji_kraj is None:
        if not blokade:
            blokade.append("nema povijesnih zapisa izloženosti")
    elif presjek is not None and zadnji_kraj < presjek and izlozenost_ok:
        blokade.append(f"povijest izloženosti završava {zadnji_kraj}, a presjek je {presjek}")
    r.Nekv_presjek = Nekv if izlozenost_ok else None

    # 3) trenutno stanje: posljednji VALJANI Lkor
    valjane = [t for t in r.tocke if t.u_modelu]
    r.n_valjanih = len(valjane)
    if valjane:
        r.zadnji_Lkor = valjane[-1].Lkor
        r.zadnji_pregled = valjane[-1].pregled_id
        r.trenutni_alarm = dosegnut(r.zadnji_Lkor, r.prag, tol_prag)

    # 4) model
    if not blokade:
        potrebno = n_min_trening + n_provjera
        if len(valjane) < potrebno:
            blokade.append(f"premalo valjanih mjerenja ({len(valjane)} < {potrebno})")
    if not blokade:
        trening, provjera = valjane[:-n_provjera], valjane[-n_provjera:]
        for t in trening:
            t.skup = "prilagodba"
        for t in provjera:
            t.skup = "provjera"
        try:
            r.a_prilagodba, r.b_prilagodba = ols([t.Nekv for t in trening], [t.Lkor for t in trening])
            r.MAE = sum(abs(r.a_prilagodba + r.b_prilagodba * t.Nekv - t.Lkor) for t in provjera) / len(provjera)
            if r.MAE > mae_max:
                blokade.append(f"MAE na provjeri {hr(r.MAE, 3)} dB > {hr(mae_max)} dB")
        except GreskaAnalize as e:
            blokade.append(str(e))
    if not blokade:
        a, b = ols([t.Nekv for t in valjane], [t.Lkor for t in valjane])
        if b < -tol_b:
            blokade.append(f"konačni nagib b = {hr(b, 4)} dB/Nekv < 0 (pokazatelj pada)")
        else:
            if b < 0:   # numerička nula
                b = 0.0
                a = sum(t.Lkor for t in valjane) / len(valjane)
            r.a, r.b = a, b
            r.model_prihvacen = True

    # 5) scenarij i prognoza
    if r.model_prihvacen:
        if scenarij_greska:
            blokade.append(f"scenarij: {scenarij_greska}")
        elif not scenarij_redovi:
            blokade.append("scenarij nema redaka za ovu komponentu")
        else:
            krivi = [s for s in scenarij_redovi if s.get("primjerak_id") != k.get("primjerak_id")]
            if krivi:
                blokade.append(f"scenarij navodi drugi primjerak ({krivi[0].get('primjerak_id')})")
    if r.model_prihvacen and not blokade:
        kumulativ = r.Nekv_presjek
        zadnji_mj = zadnji_kraj.strftime("%Y-%m") if zadnji_kraj else ""
        for s in scenarij_redovi:
            if s["mjesec"] <= zadnji_mj:
                continue        # razdoblje je već pokriveno izmjerenom poviješću (novi pregled)
            d = delta_nekv(s["broj_ciklusa"], s["Tmin_C"], s["Tmax_C"], float(k["delta_T_referentna_C"]), eksponent)
            kumulativ += d
            Lp = r.a + r.b * kumulativ
            r.prognoza.append(MjesecPrognoze(s["mjesec"], d, kumulativ, Lp, dosegnut(Lp, r.prag, tol_prag)))
        prvi = next((m for m in r.prognoza if m.dosegnut), None)
        if prvi:
            r.prvi_mjesec = prvi.mjesec
            r.rok = f"{prvi.mjesec}-01"
        if r.Nekv_presjek is not None and r.prognoza:
            maks_pov = max(t.Nekv for t in valjane)
            if r.prognoza[-1].Nekv > maks_pov:
                r.upozorenja.append(
                    f"Prognoza je ekstrapolacija: Nekv do {hr(r.prognoza[-1].Nekv, 1)}, a najveći izmjereni je {hr(maks_pov, 1)}.")

    # 6) status i preporuka
    razlog_bez = "; ".join(blokade)
    prag_txt = f"{hr(r.prag)} dB"
    if r.trenutni_alarm:
        r.status = Status.PREGLED_SADA
        r.preporuka = "Potreban pregled sada"
        r.razlog = (f"Posljednji valjani Lkor ({r.zadnji_pregled}) = {hr(r.zadnji_Lkor)} dB ≥ prag {prag_txt}.")
        if blokade:
            r.razlog += f" Prognoza nije dostupna: {razlog_bez}."
    elif blokade:
        r.status = Status.NEMA_PROGNOZE
        r.preporuka = "Prognoza nije dostupna"
        if r.model_prihvacen:
            r.razlog = f"{razlog_bez}."
        else:
            r.razlog = f"Model nije prikladan za prognozu: {razlog_bez}. Potrebna je dopuna podataka ili novo mjerenje."
    elif r.prvi_mjesec:
        r.status = Status.PREGLED_DO_MJESECA
        r.preporuka = f"Pregled do početka {naziv_mjeseca(r.prvi_mjesec, genitiv=True)} (rok {r.rok}, 00:00)"
        prvi = next(m for m in r.prognoza if m.dosegnut)
        r.razlog = (f"Prognoza prvi put doseže prag {prag_txt} u mjesecu {r.prvi_mjesec} "
                    f"(Lpred = {hr(prvi.Lpred)} dB uz Nekv = {hr(prvi.Nekv, 1)}).")
    else:
        r.status = Status.BEZ_PRELASKA_PRAGA
        r.preporuka = "Model ne predviđa prelazak praga u zadanom scenariju"
        r.razlog = (f"Najveća prognoza u 12 mjeseci je {hr(max(m.Lpred for m in r.prognoza))} dB < prag {prag_txt}. "
                    "To nije potvrda sigurnosti komponente.")
    return r


def analiziraj(iz: IzvjesceUvoza, scenarij=None) -> dict[str, RezultatKomponente]:
    """Analiza svih komponenata. `scenarij` je scenarij.Scenarij ili None."""
    rezultati = {}
    for k in iz.pravila.get("komponente", []):
        kid = k["komponenta_id"]
        if scenarij is None:
            redovi, greska = None, "scenarij nije učitan"
        else:
            redovi, greska = scenarij.za_komponentu(kid), scenarij.greska
        rezultati[kid] = analiziraj_komponentu(iz, k, redovi, greska)
    return rezultati
