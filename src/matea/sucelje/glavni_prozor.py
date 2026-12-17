"""Glavni prozor MATEA v0.2: nadzorni prikaz habitata, signali, prognoza,
izvori temperature, izvješće o uvozu i povijest izračuna.

Sučelje samo prikazuje: podatke dobiva od uvoz_paketa, analiza, scenarij i
radna_pohrana (odvojeni uvoz, provjera, analiza, model i sučelje).
"""
from __future__ import annotations

import html
import json
from datetime import date, datetime
from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import QSettings, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QBrush, QColor, QCursor, QDesktopServices, QFont, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QListView, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMessageBox, QPushButton, QScrollArea,
    QSizePolicy, QSplitter, QStackedWidget, QTabBar, QTableWidget, QTableWidgetItem, QTabWidget,
    QTextBrowser, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .. import __version__
from ..analiza import RezultatKomponente, Status, analiziraj, naziv_mjeseca
from ..izvoz import izvezi_csv, izvezi_html
from ..konfiguracija import Profil
from ..model import IzvjesceUvoza, Pregled, Stanje
from ..provjera import postavke_komponente, ucitaj_json
from ..radna_pohrana import (
    OdbijenNoviPregled, dodaj_nove_preglede, mapa_pohrane, prethodni_izracun, spremi_izracun,
    ucitaj_povijest_izracuna, uvezi_novi_pregled, zapis_izracuna,
)
from ..scenarij import Scenarij, pronadi_scenarije, ucitaj_scenarij
from ..uvoz_paketa import NemaPravaUvoza, NeispravanPaket, uvezi_paket
from . import stil, tema
from .habitat import HabitatWidget

BOJE_STANJA = {
    Stanje.PRIHVACEN: QColor(stil.BOJA_PRIHVACEN),
    Stanje.ISKLJUCEN: QColor(stil.BOJA_ISKLJUCEN),
    Stanje.IZDVOJEN: QColor(stil.BOJA_IZDVOJEN),
}
KRATKI_MATERIJAL = {"M01": "ALUMINIJ", "M02": "CFRP", "M03": "TITANIJ", "M04": "REGOLIT"}
BOJA_KOMPONENTE = {"M01": "#2563eb", "M02": "#ea580c", "M03": "#7c3aed", "M04": "#0d9488"}


def _svijetla(boja: str, alfa: float) -> str:
    c = QColor(boja)
    return f"rgba({c.red()},{c.green()},{c.blue()},{alfa})"


def _f(v, n=2, jed="") -> str:
    if v is None:
        return "—"
    return f"{v:.{n}f}".replace(".", ",") + jed


def _ravnaj(podaci: dict, prefiks: str = "") -> list[tuple[str, str]]:
    retci = []
    for k, v in podaci.items():
        if isinstance(v, dict):
            retci.extend(_ravnaj(v, f"{prefiks}{k}."))
        else:
            retci.append((f"{prefiks}{k}", "NEDOSTAJE (null)" if v is None else str(v)))
    return retci


def _panel(naslov: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    okvir = QFrame()
    okvir.setObjectName("panel")
    tema.ostakli(okvir)
    lay = QVBoxLayout(okvir)
    lay.setContentsMargins(14, 12, 14, 12)
    lay.setSpacing(8)
    if naslov:
        lab = QLabel(naslov)
        lab.setObjectName("naslovPanela")
        lay.addWidget(lab)
    return okvir, lay


def _stavka(tekst: str, desno: bool = False, boja: str | None = None, podebljano: bool = False) -> QTableWidgetItem:
    s = QTableWidgetItem(tekst)
    s.setFlags(s.flags() & ~Qt.ItemIsEditable)
    if desno:
        s.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
    if boja:
        s.setForeground(QBrush(QColor(tema.b(boja))))
    if podebljano:
        f = s.font()
        f.setBold(True)
        s.setFont(f)
    return s


class Kartice(QWidget):
    """Traka kartica preko cijele širine (tamna) + stog stranica, bez animacija koje ostavljaju trag."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        traka = QFrame()
        traka.setObjectName("trakaKartica")
        tl = QHBoxLayout(traka)
        tl.setContentsMargins(8, 0, 8, 0)
        self.traka = QTabBar()
        self.traka.setDrawBase(False)
        self.traka.setExpanding(False)
        self.traka.setCursor(Qt.PointingHandCursor)
        tl.addWidget(self.traka)
        tl.addStretch()
        self.stog = QStackedWidget()
        lay.addWidget(traka)
        lay.addWidget(self.stog, 1)
        self.traka.currentChanged.connect(self.stog.setCurrentIndex)

    def addTab(self, w: QWidget, naslov: str):
        self.stog.addWidget(w)
        self.traka.addTab(naslov)

    def setCurrentIndex(self, i: int):
        self.traka.setCurrentIndex(i)

    def currentIndex(self) -> int:
        return self.traka.currentIndex()

    def widget(self, i: int) -> QWidget:
        return self.stog.widget(i)


class KarticeStaklo(QStackedWidget):
    """Tema staklo: isti API kao Kartice (addTab, setCurrentIndex, currentIndex, widget),
    a stranice se biraju gumbima u bočnoj traci."""

    promjena = Signal(int, str)

    def __init__(self, raspored_gumba: QVBoxLayout):
        super().__init__()
        self._raspored = raspored_gumba
        self._grupa = QButtonGroup(self)
        self._grupa.setExclusive(True)
        self._nazivi: list[str] = []

    def addTab(self, w: QWidget, naslov: str, ikona: str = ""):
        i = self.count()
        self.addWidget(w)
        b = QPushButton(naslov)
        b.setObjectName("nav")
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        if ikona:
            b.setIcon(tema.ikona(ikona))
            b.setIconSize(QSize(20, 20))
        b.clicked.connect(lambda _=False, i=i: self.setCurrentIndex(i))
        self._grupa.addButton(b, i)
        self._raspored.addWidget(b)
        self._nazivi.append(naslov)
        if i == 0:
            b.setChecked(True)

    def setCurrentIndex(self, i: int):
        super().setCurrentIndex(i)
        b = self._grupa.button(i)
        if b is not None:
            b.setChecked(True)
        if 0 <= i < len(self._nazivi):
            self.promjena.emit(i, self._nazivi[i])


class KarticaKomponente(QFrame):
    """Kartica statusa jedne komponente (slajd 18)."""

    def __init__(self, kid: str, klik):
        super().__init__()
        self.kid = kid
        self._klik = klik
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 10, 12, 10)
        lay.setSpacing(2)
        red = QHBoxLayout()
        self.naslov = QLabel(kid)
        self.naslov.setStyleSheet("font-size: 12pt; font-weight: 800;")
        self.status = QLabel()
        self.status.setStyleSheet("font-weight: 700; padding: 2px 8px; border-radius: 4px;")
        red.addWidget(self.naslov)
        red.addStretch()
        red.addWidget(self.status)
        lay.addLayout(red)
        self.vrijednosti = QLabel()
        self.vrijednosti.setStyleSheet("font-size: 15pt; font-weight: 700;")
        self.detalj = QLabel()
        self.detalj.setObjectName("sitno")
        self.detalj.setWordWrap(True)
        self.razlog = QLabel()
        self.razlog.setWordWrap(True)
        self.razlog.setStyleSheet("font-size: 8.5pt; color: #334155;")
        lay.addWidget(self.vrijednosti)
        self.mjerac = None
        if tema.staklo():
            self.mjerac = tema.Mjerac()
            self.mjerac.setToolTip("Traka: zadnji Lkor (puno) → prognoza krajem godine (svjetlije); crvena crta je prag.")
            lay.addWidget(self.mjerac)
            tema.ostakli(self, 18, lebdenje=True)
        lay.addWidget(self.detalj)
        lay.addWidget(self.razlog)
        self.postavi(None, False)

    def _postavi_staklo(self, r: RezultatKomponente | None, odabrana: bool):
        boja = r.status.boja if r else "#9aa8b8"
        self.setStyleSheet("KarticaKomponente { background: transparent; border: none; }")
        rub = {Status.PREGLED_SADA: "#ff7a7a", Status.PREGLED_DO_MJESECA: "#ff9f43"}.get(r.status if r else None)
        if rub is None and odabrana:
            rub = "#c8ffffff"
        self.setProperty("staklo_rub", rub)
        self.setProperty("staklo_naglasak", tema.b(boja))
        self.setProperty("staklo_jacina", 1.7 if odabrana else 1.0)
        self.naslov.setStyleSheet(f"font-size: 12pt; font-weight: 800; color: {tema.b(BOJA_KOMPONENTE.get(self.kid, stil.NAVY))};")
        self.status.setStyleSheet(f"font-size: 8.5pt; font-weight:700; padding:3px 9px; border-radius:11px; {tema.ispuna(boja)}")
        self.vrijednosti.setStyleSheet(f"font-size: 15pt; font-weight: 700; color: {tema.TEKST};")
        self.razlog.setStyleSheet("font-size: 8.5pt; color: #d5dee8;")
        if r is None:
            self.naslov.setText(f"{self.kid}  {KRATKI_MATERIJAL.get(self.kid, '')}")
            self.status.setText("NEMA PODATAKA")
            self.vrijednosti.setText("—")
            self.detalj.setText("Odaberite mapu paketa.")
            self.razlog.setText("")
            self.mjerac.postavi(None, None, None, boja)
        else:
            self.naslov.setText(f"{self.kid}  {r.komponenta.get('naziv', '')}")
            self.status.setText(r.kratki_status)
            if r.L_kraj is not None:
                self.vrijednosti.setText(f"{_f(r.zadnji_Lkor)} → {_f(r.L_kraj)} dB")
            else:
                self.vrijednosti.setText(f"{_f(r.zadnji_Lkor)} dB")
            mae = f" · MAE {_f(r.MAE, 3)} dB" if r.MAE is not None else ""
            self.detalj.setText(f"Prag: {_f(r.prag)} dB · {r.n_valjanih} valjanih mjerenja{mae} · {r.komponenta.get('materijal', '')}")
            self.razlog.setText(f"<b>{html.escape(r.preporuka)}.</b> {html.escape(r.razlog)}")
            self.mjerac.postavi(r.zadnji_Lkor, r.L_kraj, r.prag, tema.b(boja))
        self.update()

    def postavi(self, r: RezultatKomponente | None, odabrana: bool):
        if self.mjerac is not None:
            self._postavi_staklo(r, odabrana)
            return
        boja = r.status.boja if r else "#9aa8b8"
        pozadina = (f"qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {_svijetla(boja, 0.13)}, stop:0.55 white, stop:1 white)")
        self.setStyleSheet(
            f"KarticaKomponente {{ background: {pozadina}; border: {'2px solid ' + boja if odabrana else '1px solid #d6dde6'};"
            f" border-left: 8px solid {boja}; border-radius: 12px; }}"
            f"KarticaKomponente:hover {{ border: 2px solid {boja}; border-left: 8px solid {boja}; }}")
        self.naslov.setStyleSheet(f"font-size: 12pt; font-weight: 800; color: {BOJA_KOMPONENTE.get(self.kid, stil.NAVY)};")
        if r is None:
            self.naslov.setText(f"{self.kid}  {KRATKI_MATERIJAL.get(self.kid, '')}")
            self.status.setText("NEMA PODATAKA")
            self.status.setStyleSheet("font-weight:700; padding:2px 8px; border-radius:4px; color:white; background:#9aa8b8;")
            self.vrijednosti.setText("—")
            self.detalj.setText("Odaberite mapu paketa.")
            self.razlog.setText("")
            return
        self.naslov.setText(f"{self.kid}  {r.komponenta.get('naziv', '')}")
        self.status.setText(r.kratki_status)
        self.status.setStyleSheet(f"font-weight:700; padding:2px 8px; border-radius:4px; color:white; background:{boja};")
        if r.L_kraj is not None:
            self.vrijednosti.setText(f"{_f(r.zadnji_Lkor)} → {_f(r.L_kraj)} dB")
        else:
            self.vrijednosti.setText(f"{_f(r.zadnji_Lkor)} dB")
        self.vrijednosti.setStyleSheet(f"font-size: 15pt; font-weight: 700; color: {stil.NAVY};")
        mae = f" · MAE {_f(r.MAE, 3)} dB" if r.MAE is not None else ""
        self.detalj.setText(f"Prag: {_f(r.prag)} dB · {r.n_valjanih} valjanih mjerenja{mae} · {r.komponenta.get('materijal', '')}")
        self.razlog.setText(f"<b>{html.escape(r.preporuka)}.</b> {html.escape(r.razlog)}")

    def mousePressEvent(self, _):
        self._klik(self.kid)


class GlavniProzor(QMainWindow):
    def __init__(self, profil: Profil, pocetna_mapa: Path | None = None, upozorenje: str | None = None):
        super().__init__()
        tema.postavi(*tema.ucitaj_postavke())
        if tema.staklo():
            tema.mpl_stil()
            tema.primijeni_paletu(QApplication.instance())
            for st in list(BOJE_STANJA):
                BOJE_STANJA[st] = QColor(tema.b(BOJE_STANJA[st].name()))
        else:
            stil.mpl_stil()
        self.profil = profil
        self.upozorenje_konfiguracije = upozorenje
        self.izvjesce: IzvjesceUvoza | None = None
        self.scenariji: list[Scenarij] = []
        self.scenarij: Scenarij | None = None
        self.rezultati: dict[str, RezultatKomponente] = {}
        self.zapis: dict | None = None
        self.kid = "M01"
        self.postavke = QSettings("HKS-PI", "MATEA")
        zadnja = self.postavke.value("zadnja_mapa", "")
        if pocetna_mapa is None:
            pocetna_mapa = Path(zadnja).parent if zadnja and Path(zadnja).parent.is_dir() else Path.home()
        self.pocetna_mapa = pocetna_mapa

        self.setWindowTitle(f"MATEA analitika v{__version__}   [profil: {profil.naziv}]")
        self.resize(1440, 900)
        if tema.staklo():
            self._izgradi_staklo()
            return
        self.setStyleSheet(stil.QSS)

        korijen = QWidget()
        korijen.setObjectName("korijen")
        lay = QVBoxLayout(korijen)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._zaglavlje())
        self.kartice = Kartice()
        self.kartice.addTab(self._kartica_komponente(), "Komponente")
        self.kartice.addTab(self._kartica_signali(), "Signali")
        self.kartice.addTab(self._kartica_prognoza(), "Prognoza")
        self.kartice.addTab(self._kartica_izvori(), "Izvori temperature")
        self.kartice.addTab(self._kartica_uvoz(), "Izvješće o uvozu")
        self.kartice.addTab(self._kartica_povijest(), "Povijest izračuna")
        lay.addWidget(self.kartice)
        self.setCentralWidget(korijen)
        for w in self.findChildren(QAbstractItemView):
            w.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
            w.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.statusBar().showMessage("Odaberite mapu paketa MATEA_STUDENTI_v1_0.")
        self._osvjezi_sve()
        self._popuni_povijest()

    # ================================================================ tema staklo
    def _izgradi_staklo(self):
        """Isti sadržaj i logika kao klasični prozor; drugačiji okvir: bočna staklena traka,
        gornja traka po ekranu i plutajuća statusna pilula."""
        self.setStyleSheet(tema.QSS)
        korijen = tema.Pozadina()
        lay = QHBoxLayout(korijen)
        lay.setContentsMargins(16, 16, 16, 14)
        lay.setSpacing(16)
        lay.addWidget(self._bocna_traka())
        desno = QVBoxLayout()
        desno.setContentsMargins(0, 0, 0, 0)
        desno.setSpacing(6)
        desno.addWidget(self._gornja_traka())
        self.kartice = KarticeStaklo(self.navigacija)
        self.kartice.promjena.connect(lambda _i, naslov: self.naslov_ekrana.setText(naslov))
        self.kartice.addTab(self._kartica_komponente(), "Komponente", "komponente")
        self.kartice.addTab(self._kartica_signali(), "Signali", "signali")
        self.kartice.addTab(self._kartica_prognoza(), "Prognoza", "prognoza")
        self.kartice.addTab(self._kartica_izvori(), "Izvori temperature", "izvori")
        self.kartice.addTab(self._kartica_uvoz(), "Izvješće o uvozu", "uvoz")
        self.kartice.addTab(self._kartica_povijest(), "Povijest izračuna", "povijest")
        desno.addWidget(self.kartice, 1)
        pilula = QFrame()
        pilula.setObjectName("statusPilula")
        tema.ostakli(pilula, 15)
        pl = QHBoxLayout(pilula)
        pl.setContentsMargins(14, 6, 14, 6)
        pl.setSpacing(8)
        tocka = QLabel("●")
        tocka.setStyleSheet(f"color: {tema.TEAL_SVIJETLA}; font-size: 8pt;")
        self.status_tekst = QLabel()
        self.status_tekst.setObjectName("statusTekst")
        self.status_tekst.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        pl.addWidget(tocka)
        pl.addWidget(self.status_tekst, 1)
        desno.addWidget(pilula)
        lay.addLayout(desno, 1)
        self.setCentralWidget(korijen)
        # Logika i dalje piše u statusBar(); pilula prikazuje istu poruku.
        self.statusBar().messageChanged.connect(self.status_tekst.setText)
        self.statusBar().hide()
        for w in self.findChildren(QAbstractItemView):
            w.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
            w.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.statusBar().showMessage("Odaberite mapu paketa MATEA_STUDENTI_v1_0.")
        self._osvjezi_sve()
        self._popuni_povijest()

    def _bocna_traka(self) -> QFrame:
        b = QFrame()
        b.setObjectName("bocna")
        b.setFixedWidth(236)
        tema.ostakli(b, 22, sjena=True)
        lay = QVBoxLayout(b)
        lay.setContentsMargins(16, 22, 14, 18)
        lay.setSpacing(4)
        logo = QLabel("MATEA")
        logo.setObjectName("logo")
        logo2 = QLabel("Analitika")
        logo2.setObjectName("logo2")
        pod = QLabel("Lunarni habitat · nadzor komponenata M01–M04")
        pod.setObjectName("bocnaPodnaslov")
        pod.setWordWrap(True)
        for w in (logo, logo2):
            w.setContentsMargins(4, 0, 0, 0)
            lay.addWidget(w)
        pod.setContentsMargins(4, 4, 0, 0)
        lay.addWidget(pod)
        lay.addSpacing(18)
        self.navigacija = QVBoxLayout()
        self.navigacija.setSpacing(4)
        lay.addLayout(self.navigacija)
        lay.addStretch()
        crta = QFrame()
        crta.setFixedHeight(1)
        crta.setStyleSheet("background: rgba(255,255,255,0.16); border: none;")
        lay.addWidget(crta)
        lay.addSpacing(8)
        nas = QLabel("PROFIL I PAKET")
        nas.setObjectName("bocnaInfoNaslov")
        nas.setContentsMargins(4, 0, 0, 0)
        lay.addWidget(nas)
        self.bocna_info = QLabel()
        self.bocna_info.setObjectName("bocnaInfo")
        self.bocna_info.setWordWrap(True)
        self.bocna_info.setTextFormat(Qt.RichText)
        self.bocna_info.setContentsMargins(4, 2, 0, 0)
        lay.addWidget(self.bocna_info)
        return b

    def _osvjezi_bocnu(self):
        iz = self.izvjesce
        pravo = "smije uvoziti" if self.profil.smije_uvoziti else "bez prava uvoza"
        retci = [f"<b style='color:{tema.TEKST}'>Profil:</b> {html.escape(self.profil.naziv)} ({pravo})"]
        if iz is not None:
            retci += [f"<b style='color:{tema.TEKST}'>Paket:</b> {html.escape(str(iz.pravila.get('paket_id')))}",
                      f"<b style='color:{tema.TEKST}'>Pravila:</b> v{html.escape(str(iz.pravila.get('verzija_pravila')))}"
                      f" · presjek {html.escape(str(iz.pravila.get('presjek_povijesti')))}"]
        else:
            retci.append("Paket nije učitan.")
        retci.append(f"<span style='color:{tema.TEKST_2}'>MATEA v{__version__}</span>")
        self.bocna_info.setText("<br>".join(retci))

    def _gornja_traka(self) -> QWidget:
        z = QWidget()
        z.setObjectName("gornja")
        vl = QVBoxLayout(z)
        vl.setContentsMargins(6, 0, 2, 0)
        vl.setSpacing(2)
        lay = QHBoxLayout()
        lay.setSpacing(10)
        self.naslov_ekrana = QLabel("Komponente")
        self.naslov_ekrana.setObjectName("naslovEkrana")
        lay.addWidget(self.naslov_ekrana, 0, Qt.AlignVCenter)
        lay.addStretch(1)
        oznaka = QLabel("Sintetički nastavni podaci")
        oznaka.setObjectName("oznakaPodataka")
        oznaka.setToolTip("UT signali i temperature komponenti su sintetički/modelirani. NASA/LRO izvori daju samo kontekst.")
        self.izbor_scenarija = QComboBox()
        self.izbor_scenarija.setObjectName("scenarij")
        self.izbor_scenarija.setToolTip("Temperaturni scenarij za 2034.")
        popis = QListView()
        popis.setObjectName("scenarijPopis")
        self.izbor_scenarija.setView(popis)
        self.izbor_scenarija.setCursor(Qt.PointingHandCursor)
        self.izbor_scenarija.currentIndexChanged.connect(self._promjena_scenarija)
        self.gumb_paket = QPushButton("Otvori paket…")
        self.gumb_paket.clicked.connect(self.odaberi_mapu)
        self.gumb_novi = QPushButton("Novi pregled…")
        self.gumb_novi.setToolTip("Uvoz novog JSON/CSV para u radnu pohranu i ponovni izračun")
        self.gumb_novi.clicked.connect(self.novi_pregled)
        self.gumb_izvoz = QPushButton("Izvoz izvješća")
        self.gumb_izvoz.setObjectName("glavni")
        self.gumb_izvoz.clicked.connect(self.izvoz)
        for w in (oznaka, self.izbor_scenarija, self.gumb_paket, self.gumb_novi, self.gumb_izvoz):
            w.setCursor(Qt.PointingHandCursor)
            lay.addWidget(w, 0, Qt.AlignVCenter)
        if not self.profil.smije_uvoziti:
            self.gumb_paket.setToolTip("Profil nema pravo uvoza")
        vl.addLayout(lay)
        self.podnaslov = QLabel("Paket nije učitan")
        self.podnaslov.setObjectName("podnaslov")
        self.podnaslov.setWordWrap(True)
        self.podnaslov.setMinimumWidth(200)
        self.podnaslov.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        vl.addWidget(self.podnaslov)
        return z

    # ================================================================ zaglavlje
    def _zaglavlje(self) -> QFrame:
        z = QFrame()
        z.setObjectName("zaglavlje")
        lay = QHBoxLayout(z)
        lay.setContentsMargins(18, 10, 18, 10)
        lay.setSpacing(12)
        logo = QLabel("MATEA")
        logo.setObjectName("logo")
        logo2 = QLabel("ANALITIKA")
        logo2.setObjectName("logo2")
        lijevo = QVBoxLayout()
        lijevo.setSpacing(0)
        red = QHBoxLayout()
        red.setSpacing(8)
        red.addWidget(logo)
        red.addWidget(logo2)
        red.addStretch()
        lijevo.addLayout(red)
        self.podnaslov = QLabel("Paket nije učitan")
        self.podnaslov.setObjectName("podnaslov")
        # Dugi podnaslov se lomi u retke umjesto da širi prozor preko ruba manjeg zaslona.
        self.podnaslov.setWordWrap(True)
        self.podnaslov.setMinimumWidth(200)
        self.podnaslov.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        lijevo.addWidget(self.podnaslov)
        lay.addLayout(lijevo, 1)
        oznaka = QLabel("SINTETIČKI NASTAVNI PODACI")
        oznaka.setObjectName("oznakaPodataka")
        oznaka.setToolTip("UT signali i temperature komponenti su sintetički/modelirani. NASA/LRO izvori daju samo kontekst.")
        red.insertWidget(2, oznaka, 0, Qt.AlignVCenter)

        lab = QLabel("Scenarij 2034.")
        lab.setObjectName("oznakaScen")
        self.izbor_scenarija = QComboBox()
        self.izbor_scenarija.setObjectName("scenarij")
        popis = QListView()
        popis.setObjectName("scenarijPopis")
        self.izbor_scenarija.setView(popis)
        self.izbor_scenarija.setCursor(Qt.PointingHandCursor)
        pal = popis.palette()
        pal.setColor(pal.ColorRole.Text, QColor(stil.TEKST))
        pal.setColor(pal.ColorRole.Base, QColor("white"))
        pal.setColor(pal.ColorRole.Highlight, QColor(stil.TEAL))
        pal.setColor(pal.ColorRole.HighlightedText, QColor("white"))
        popis.setPalette(pal)
        self.izbor_scenarija.currentIndexChanged.connect(self._promjena_scenarija)
        self.gumb_paket = QPushButton("Otvori paket…")
        self.gumb_paket.setObjectName("glavni")
        self.gumb_paket.clicked.connect(self.odaberi_mapu)
        self.gumb_novi = QPushButton("Novi pregled…")
        self.gumb_novi.setToolTip("Uvoz novog JSON/CSV para u radnu pohranu i ponovni izračun")
        self.gumb_novi.clicked.connect(self.novi_pregled)
        self.gumb_izvoz = QPushButton("Izvoz izvješća")
        self.gumb_izvoz.clicked.connect(self.izvoz)
        for w in (lab, self.izbor_scenarija, self.gumb_paket, self.gumb_novi, self.gumb_izvoz):
            lay.addWidget(w, 0, Qt.AlignVCenter)
        prof = QLabel(f"Profil: {self.profil.naziv}")
        prof.setObjectName("profil")
        lay.addWidget(prof, 0, Qt.AlignVCenter)
        if not self.profil.smije_uvoziti:
            self.gumb_paket.setToolTip("Profil nema pravo uvoza")
        return z

    # ================================================================ komponente
    def _kartica_komponente(self) -> QWidget:
        vanjski = QWidget()
        vl = QVBoxLayout(vanjski)
        vl.setContentsMargins(16, 14, 16, 16)
        vl.setSpacing(12)
        self.sazetak = QFrame()
        self.sazetak.setObjectName("sazetak")
        tema.ostakli(self.sazetak, 18)
        sl = QHBoxLayout(self.sazetak)
        sl.setContentsMargins(18, 10, 18, 10)
        sl.setSpacing(12)
        self.sazetak_naslov = QLabel("Otvorite paket MATEA_STUDENTI_v1_0")
        self.sazetak_naslov.setObjectName("sazetakNaslov")
        self.sazetak_naslov.setWordWrap(True)
        self.sazetak_naslov.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.sazetak_naslov.setMinimumWidth(220)
        sl.addWidget(self.sazetak_naslov, 1)
        self.brojaci: dict[Status, QLabel] = {}
        for st in (Status.PREGLED_SADA, Status.PREGLED_DO_MJESECA, Status.BEZ_PRELASKA_PRAGA, Status.NEMA_PROGNOZE):
            lab = QLabel()
            lab.setStyleSheet(f"{tema.ispuna(st.boja)} border-radius: 14px; padding: 5px 14px; font-weight: 700;")
            self.brojaci[st] = lab
            sl.addWidget(lab)
        vl.addWidget(self.sazetak)
        w = QWidget()
        vl.addWidget(w, 1)
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)
        lijevo, ll = _panel()
        ll.setContentsMargins(8, 8, 8, 8)
        self.habitat = HabitatWidget(staklo=tema.staklo())
        self.habitat.odabrana.connect(self._odaberi_i_otvori)
        ll.addWidget(self.habitat, 1)
        self.napomena_habitata = QLabel(
            "Klik na oznaku komponente otvara signal, povijest i prognozu. Status vrijedi za model i odabrani scenarij. "
            "Slika: nastavni koncept, nije službeni dizajn NASA-e ili ESA-e.")
        self.napomena_habitata.setObjectName("sitno")
        self.napomena_habitata.setWordWrap(True)
        ll.addWidget(self.napomena_habitata)
        lay.addWidget(lijevo, 3)

        desno = QVBoxLayout()
        desno.setSpacing(10)
        desno.setContentsMargins(0, 0, 12, 0)
        self.kartice_komp: dict[str, KarticaKomponente] = {}
        for kid in ("M01", "M02", "M03", "M04"):
            k = KarticaKomponente(kid, self._odaberi_i_otvori)
            self.kartice_komp[kid] = k
            desno.addWidget(k)
        legenda, ll2 = _panel("Značenje boja")
        for st, tekst in (
            (Status.PREGLED_SADA, "Posljednji valjani nalaz već doseže prag – pregled sada."),
            (Status.PREGLED_DO_MJESECA, "Prognoza doseže prag – pregled do početka navedenog mjeseca."),
            (Status.BEZ_PRELASKA_PRAGA, "Model ne predviđa prelazak praga u scenariju (nije potvrda sigurnosti)."),
            (Status.NEMA_PROGNOZE, "Nema prihvatljive prognoze ili podataka – uz razlog."),
        ):
            l = QLabel(f"<span style='color:{tema.b(st.boja)}; font-size:13pt'>●</span> <b>{st.naziv_boje}</b> – {tekst}")
            l.setWordWrap(True)
            l.setStyleSheet("font-size: 8.5pt;")
            ll2.addWidget(l)
        desno.addWidget(legenda)
        desno.addStretch()
        omot = QWidget()
        omot.setObjectName("desniStupac")
        omot.setLayout(desno)
        # Klizni stupac: na manjim zaslonima kartice i legenda zadržavaju punu visinu (bez zgnječenog teksta).
        klizac = QScrollArea()
        klizac.setWidget(omot)
        klizac.setWidgetResizable(True)
        klizac.setFrameShape(QFrame.NoFrame)
        klizac.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        klizac.setStyleSheet("QScrollArea, QWidget#desniStupac { background: transparent; }")
        klizac.setMinimumWidth(420)
        klizac.setMaximumWidth(tema.k(490, 540))
        lay.addWidget(klizac, 2)
        return vanjski

    def _odaberi_i_otvori(self, kid: str):
        self.odaberi_komponentu(kid)
        self.kartice.setCurrentIndex(2)

    def _segmenti(self) -> tuple[QHBoxLayout, QButtonGroup]:
        red = QHBoxLayout()
        red.setSpacing(0)
        grupa = QButtonGroup(self)
        grupa.setExclusive(True)
        kapsula = None
        if tema.staklo():
            # segmentirana kapsula: staklena podloga, odabrani segment svjetliji
            kapsula = QFrame()
            kapsula.setObjectName("segmentKapsula")
            tema.ostakli(kapsula, 19)
            kl = QHBoxLayout(kapsula)
            kl.setContentsMargins(4, 4, 4, 4)
            kl.setSpacing(2)
            red.addWidget(kapsula)
        for kid in ("M01", "M02", "M03", "M04"):
            b = QPushButton(f"●  {kid}  {KRATKI_MATERIJAL[kid]}")
            b.setObjectName("segment")
            bk = BOJA_KOMPONENTE[kid]
            if kapsula is not None:
                b.setStyleSheet(
                    f"QPushButton#segment {{ color: {tema.b(bk)}; background: transparent; border: 1px solid transparent;"
                    f" border-radius: 15px; padding: 6px 16px; font-weight: 800; }}"
                    f"QPushButton#segment:hover:!checked {{ background: rgba(255,255,255,0.08); }}"
                    f"QPushButton#segment:checked {{ color: #ffffff; border: 1px solid rgba(255,255,255,0.42);"
                    f" background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(255,255,255,0.32), stop:1 rgba(255,255,255,0.16)); }}")
                b.setCheckable(True)
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _=False, k=kid: self.odaberi_komponentu(k))
                grupa.addButton(b)
                b.setProperty("kid", kid)
                kl.addWidget(b)
                continue
            b.setStyleSheet(
                f"QPushButton#segment {{ color: {bk}; background: white; border: 1px solid #d6dde6; padding: 7px 18px;"
                f" font-weight: 800; }}"
                f"QPushButton#segment:hover:!checked {{ background: {_svijetla(bk, 0.10)}; border-color: {bk}; }}"
                f"QPushButton#segment:checked {{ color: white; background: {bk}; border-color: {bk}; }}")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=kid: self.odaberi_komponentu(k))
            grupa.addButton(b)
            b.setProperty("kid", kid)
            red.addWidget(b)
        red.addStretch()
        return red, grupa

    # ================================================================ signali
    def _kartica_signali(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 16)
        red, self.segmenti_signali = self._segmenti()
        lay.addLayout(red)
        dij = QSplitter()
        lijevo, ll = _panel("Pregledi komponente")
        self.stablo = QTreeWidget()
        self.stablo.setHeaderLabels(["Pregled", "Datum", "T [°C]", "A [V]", "t [µs]", "L [dB]", "Lkor [dB]", "Nekv", "Stanje"])
        self.stablo.setAlternatingRowColors(True)
        self.stablo.setRootIsDecorated(True)
        self.stablo.setUniformRowHeights(True)
        self.stablo.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.stablo.currentItemChanged.connect(self._odabran_pregled)
        ll.addWidget(self.stablo)
        dij.addWidget(lijevo)

        desno, dl = _panel()
        self.naslov_signala = QLabel("Nema odabranog pregleda")
        self.naslov_signala.setStyleSheet(f"font-size: 12pt; font-weight: 700; color: {tema.b(stil.NAVY)};")
        self.naslov_signala.setWordWrap(True)
        dl.addWidget(self.naslov_signala)
        self.broj_tocaka = QLabel("Broj točaka: —")
        dl.addWidget(self.broj_tocaka)
        self.stog_signala = QStackedWidget()
        # stranica 0: graf
        s0 = QWidget()
        s0l = QVBoxLayout(s0)
        s0l.setContentsMargins(0, 0, 0, 0)
        self.fig_signal = Figure(figsize=(7, 3.6), layout="constrained")
        self.os_signal = self.fig_signal.add_subplot(111)
        self.platno_signal = FigureCanvasQTAgg(self.fig_signal)
        red_alat = QHBoxLayout()
        alati = NavigationToolbar2QT(self.platno_signal, self)
        if tema.staklo():
            tema.prozirno_platno(self.platno_signal)
            tema.alatna_traka(alati)
        red_alat.addWidget(alati)
        red_alat.addStretch()
        self.prikazi_ref = QCheckBox("Prikaži referencu")
        self.prikazi_ref.setChecked(True)
        self.prikazi_ref.toggled.connect(lambda _: self._ponovi_signal())
        red_alat.addWidget(self.prikazi_ref)
        s0l.addLayout(red_alat)
        s0l.addWidget(self.platno_signal, 1)
        self.znacajke = QLabel()
        self.znacajke.setWordWrap(True)
        self.znacajke.setTextFormat(Qt.RichText)
        s0l.addWidget(self.znacajke)
        self.meta_tablica = QTableWidget(0, 2)
        self.meta_tablica.setHorizontalHeaderLabels(["Polje JSON-a", "Vrijednost"])
        self.meta_tablica.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.meta_tablica.horizontalHeader().setStretchLastSection(True)
        self.meta_tablica.verticalHeader().setVisible(False)
        self.meta_tablica.setMaximumHeight(190)
        s0l.addWidget(self.meta_tablica)
        self.stog_signala.addWidget(s0)
        # stranica 1: izdvojeno – razlog umjesto grafa
        self.izdvojeno_tekst = QTextBrowser()
        self.stog_signala.addWidget(self.izdvojeno_tekst)
        dl.addWidget(self.stog_signala, 1)
        dij.addWidget(desno)
        dij.setSizes([760, 820])
        lay.addWidget(dij, 1)
        self._trenutni_pregled: Pregled | None = None
        return w

    # ================================================================ prognoza
    def _kartica_prognoza(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 16)
        red, self.segmenti_prognoza = self._segmenti()
        lay.addLayout(red)
        self.naslov_prognoze = QLabel()
        self.naslov_prognoze.setStyleSheet(f"font-size: 13pt; font-weight: 700; color: {tema.b(stil.NAVY)};")
        lay.addWidget(self.naslov_prognoze)
        gore = QHBoxLayout()
        graf, gl = _panel()
        self.fig_prog = Figure(figsize=(8, 4), layout="constrained")
        self.os_prog = self.fig_prog.add_subplot(111)
        self.platno_prog = FigureCanvasQTAgg(self.fig_prog)
        alati = NavigationToolbar2QT(self.platno_prog, self)
        if tema.staklo():
            tema.prozirno_platno(self.platno_prog)
            tema.alatna_traka(alati)
        gl.addWidget(alati)
        gl.addWidget(self.platno_prog, 1)
        gore.addWidget(graf, 3)

        zasto, zl = _panel("Zašto preporuka?")
        self.status_prognoze = QLabel()
        self.status_prognoze.setWordWrap(True)
        self.status_prognoze.setStyleSheet("font-size: 11pt; font-weight: 800; padding: 6px 10px; border-radius: 6px; color: white;")
        zl.addWidget(self.status_prognoze)
        self.obrazlozenje = QLabel()
        self.obrazlozenje.setWordWrap(True)
        self.obrazlozenje.setTextFormat(Qt.RichText)
        zl.addWidget(self.obrazlozenje)
        self.tablica_modela = QTableWidget(0, 2)
        self.tablica_modela.horizontalHeader().setVisible(False)
        self.tablica_modela.verticalHeader().setVisible(False)
        self.tablica_modela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablica_modela.horizontalHeader().setStretchLastSection(True)
        self.tablica_modela.setShowGrid(False)
        zl.addWidget(self.tablica_modela, 1)
        zasto.setMinimumWidth(380)
        zasto.setMaximumWidth(460)
        gore.addWidget(zasto, 2)
        lay.addLayout(gore, 3)

        dolje, dl = _panel("Mjesečna prognoza")
        self.tablica_prognoze = QTableWidget(0, 13)
        self.tablica_prognoze.verticalHeader().setVisible(True)
        self.tablica_prognoze.setFixedHeight(128)
        self.tablica_prognoze.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tablica_prognoze.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        dl.addWidget(self.tablica_prognoze)
        lay.addWidget(dolje, 1)
        return w

    # ================================================================ izvori
    def _kartica_izvori(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(16)
        lijevo, ll = _panel("Odabrani scenarij i podrijetlo")
        self.tekst_izvora = QTextBrowser()
        self.tekst_izvora.setOpenExternalLinks(True)
        ll.addWidget(self.tekst_izvora, 2)
        self.tablica_scenarija = QTableWidget(0, 9)
        self.tablica_scenarija.setHorizontalHeaderLabels(
            ["Mjesec", "M01 n", "M01 ΔT", "M02 n", "M02 ΔT", "M03 n", "M03 ΔT", "M04 n", "M04 ΔT"])
        self.tablica_scenarija.verticalHeader().setVisible(False)
        self.tablica_scenarija.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        ll.addWidget(self.tablica_scenarija, 3)
        lay.addWidget(lijevo, 3)
        desno, dl = _panel("Stvarni NASA/LRO kontekst")
        self.slika_lroc = QLabel()
        self.slika_diviner = QLabel()
        for s in (self.slika_lroc, self.slika_diviner):
            s.setAlignment(Qt.AlignCenter)
            s.setMinimumHeight(220)
            s.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.opis_lroc = QLabel()
        self.opis_diviner = QLabel()
        for o in (self.opis_lroc, self.opis_diviner):
            o.setObjectName("sitno")
            o.setWordWrap(True)
        dl.addWidget(self.slika_lroc, 1)
        dl.addWidget(self.opis_lroc)
        dl.addWidget(self.slika_diviner, 1)
        dl.addWidget(self.opis_diviner)
        lay.addWidget(desno, 2)
        return w

    # ================================================================ uvoz / povijest
    def _kartica_uvoz(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        self.izvjesce_tekst = QTextBrowser()
        if tema.staklo():
            tema.ostakli(self.izvjesce_tekst, 18)
            self.izvjesce_tekst.document().setDocumentMargin(14)
        lay.addWidget(self.izvjesce_tekst)
        return w

    def _kartica_povijest(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        p, pl = _panel("Spremljeni izračuni (svaki izračun se čuva; prethodni se ne prepisuju)")
        self.tablica_povijesti = QTableWidget(0, 8)
        self.tablica_povijesti.setHorizontalHeaderLabels(
            ["Datum izračuna", "Razlog", "Scenarij", "Pravila", "M01", "M02", "M03", "M04"])
        self.tablica_povijesti.verticalHeader().setVisible(False)
        self.tablica_povijesti.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tablica_povijesti.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tablica_povijesti.horizontalHeader().setStretchLastSection(True)
        pl.addWidget(self.tablica_povijesti, 1)
        red = QHBoxLayout()
        self.lab_pohrana = QLabel()
        self.lab_pohrana.setObjectName("sitno")
        red.addWidget(self.lab_pohrana)
        red.addStretch()
        b = QPushButton("Otvori mapu radne pohrane")
        b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(mapa_pohrane()))))
        red.addWidget(b)
        pl.addLayout(red)
        lay.addWidget(p)
        return w

    # ================================================================ akcije
    def odaberi_mapu(self):
        mapa = QFileDialog.getExistingDirectory(self, "Odaberi mapu paketa MATEA_STUDENTI_v1_0", str(self.pocetna_mapa))
        if mapa:
            self.ucitaj(Path(mapa))

    def ucitaj(self, mapa: Path):
        mapa = Path(mapa)
        # ZIP raspakiran u istoimenu podmapu: prihvati i vanjsku mapu
        if not (mapa / "pravila_analize.json").is_file() and (mapa / mapa.name / "pravila_analize.json").is_file():
            mapa = mapa / mapa.name
        try:
            iz = uvezi_paket(mapa, self.profil)
        except NemaPravaUvoza as e:
            QMessageBox.warning(self, "Uvoz nije dopušten", f"{e}.\nAktivni profil: {self.profil.naziv}.")
            return
        except NeispravanPaket as e:
            QMessageBox.critical(self, "Neispravna mapa", str(e))
            return
        dodaj_nove_preglede(iz)
        self.izvjesce = iz
        self.pocetna_mapa = mapa.parent
        self.postavke.setValue("zadnja_mapa", str(mapa))
        komponente = [k["komponenta_id"] for k in iz.pravila.get("komponente", [])]
        godina = int(iz.pravila.get("godina_prognoze", 2034))
        self.scenariji = [ucitaj_scenarij(p, godina, komponente) for p in pronadi_scenarije(mapa)]
        self.izbor_scenarija.blockSignals(True)
        self.izbor_scenarija.clear()
        for s in self.scenariji:
            self.izbor_scenarija.addItem(s.opis + ("  ⚠" if s.greska else ""))
        self.izbor_scenarija.blockSignals(False)
        self.scenarij = self.scenariji[0] if self.scenariji else None
        self.habitat.postavi_sliku(mapa / "vizuali" / "habitat_M01_M04.png")
        self.izracunaj("uvoz paketa")

    def _promjena_scenarija(self, i: int):
        if self.izvjesce is None or not (0 <= i < len(self.scenariji)):
            return
        self.scenarij = self.scenariji[i]
        self.izracunaj(f"promjena scenarija: {self.scenarij.scenarij_id}")

    def izracunaj(self, razlog: str):
        QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))
        try:
            self._izracunaj(razlog)
        finally:
            QApplication.restoreOverrideCursor()

    def _izracunaj(self, razlog: str):
        self.rezultati = analiziraj(self.izvjesce, self.scenarij)
        self.zapis = zapis_izracuna(self.izvjesce, self.scenarij, self.rezultati, razlog)
        try:
            spremi_izracun(self.zapis)
        except OSError as e:
            QMessageBox.warning(self, "Izračun nije spremljen", f"Radna pohrana nije dostupna: {e}")
        self._osvjezi_sve()
        self._popuni_povijest()
        self.statusBar().showMessage(
            f"{self.izvjesce.mapa.name}: {self.izvjesce.sazetak()} · izračun {self.zapis['datum_izracuna']} ({razlog})")

    def novi_pregled(self):
        if self.izvjesce is None:
            QMessageBox.information(self, "Novi pregled", "Prvo otvorite paket.")
            return
        if not self.profil.smije_uvoziti:
            QMessageBox.warning(self, "Uvoz nije dopušten", "Profil nema pravo uvoza")
            return
        dat, _ = QFileDialog.getOpenFileName(self, "Odaberi JSON novog pregleda (CSV mora biti u istoj mapi)",
                                             str(self.pocetna_mapa), "JSON pregleda (*.json)")
        if not dat:
            return
        try:
            p = uvezi_novi_pregled(self.izvjesce, Path(dat))
        except OdbijenNoviPregled as e:
            QMessageBox.warning(self, "Novi pregled odbijen", str(e))
            return
        self.ucitaj_bez_resetiranja(f"novi pregled {p.pregled_id}")
        QMessageBox.information(self, "Novi pregled",
                                f"{p.pregled_id} je kopiran u radnu pohranu i uključen u novi izračun.\n"
                                f"Prethodni izračun je sačuvan u povijesti. Izvornik paketa nije promijenjen.")

    def ucitaj_bez_resetiranja(self, razlog: str):
        idx = self.izbor_scenarija.currentIndex()
        iz = uvezi_paket(self.izvjesce.mapa, self.profil)
        dodaj_nove_preglede(iz)
        self.izvjesce = iz
        if 0 <= idx < len(self.scenariji):
            self.scenarij = self.scenariji[idx]
        self.izracunaj(razlog)

    def izvoz(self):
        if self.zapis is None:
            QMessageBox.information(self, "Izvoz", "Nema izračuna za izvoz. Prvo otvorite paket.")
            return
        mapa = mapa_pohrane() / "izvoz"
        mapa.mkdir(exist_ok=True)
        ime = f"MATEA_izvjesce_{self.zapis['datum_izracuna'].replace(':', '-')}_{self.zapis['scenarij_id']}.html"
        dat, _ = QFileDialog.getSaveFileName(self, "Izvoz izvješća", str(mapa / ime), "HTML izvješće (*.html)")
        if not dat:
            return
        put = Path(dat)
        izvezi_html(self.zapis, put, prethodni_izracun(self.zapis))
        izvezi_csv(self.zapis, put.with_suffix(".csv"))
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(put)))
        self.statusBar().showMessage(f"Izvezeno: {put.name} i {put.with_suffix('.csv').name}")

    def odaberi_komponentu(self, kid: str):
        self.kid = kid
        for grupa in (self.segmenti_signali, self.segmenti_prognoza):
            for b in grupa.buttons():
                b.setChecked(b.property("kid") == kid)
        self.habitat.postavi_odabranu(kid)
        for k, kartica in self.kartice_komp.items():
            kartica.postavi(self.rezultati.get(k), k == kid)
        self._popuni_signale()
        self._popuni_prognozu()

    # ================================================================ osvježavanje
    def _osvjezi_sve(self):
        iz = self.izvjesce
        if iz is not None:
            self.podnaslov.setText(
                f"{iz.pravila.get('lokacija_id', 'L-01')}: Shackleton (indikativno)  ·  "
                f"paket {iz.pravila.get('paket_id')}  ·  pravila v{iz.pravila.get('verzija_pravila')}  ·  "
                f"presjek {iz.pravila.get('presjek_povijesti')}  ·  "
                f"scenarij {self.scenarij.scenarij_id if self.scenarij else '—'}")
        self.gumb_novi.setEnabled(iz is not None and self.profil.smije_uvoziti)
        self.gumb_izvoz.setEnabled(self.zapis is not None)
        self.izbor_scenarija.setEnabled(bool(self.scenariji))
        oznake = {}
        for kid, r in self.rezultati.items():
            if r.L_kraj is not None:
                pod = f"{_f(r.zadnji_Lkor)} → {_f(r.L_kraj)} dB · prag {_f(r.prag)} dB"
            else:
                pod = f"zadnji Lkor {_f(r.zadnji_Lkor)} dB · prag {_f(r.prag)} dB"
            oznake[kid] = (r.status.boja, r.kratki_status, pod)
        self.habitat.postavi_oznake(oznake)
        nazivi = {Status.PREGLED_SADA: "pregled sada", Status.PREGLED_DO_MJESECA: "pregled do roka",
                  Status.BEZ_PRELASKA_PRAGA: "bez prelaska praga", Status.NEMA_PROGNOZE: "nema prognoze"}
        for st, lab in self.brojaci.items():
            n = sum(1 for r in self.rezultati.values() if r.status == st)
            lab.setText(f"{n}  {nazivi[st]}")
            lab.setVisible(bool(self.rezultati))
        if self.rezultati:
            hitno = [r for r in self.rezultati.values() if r.status in (Status.PREGLED_SADA, Status.PREGLED_DO_MJESECA)]
            if hitno:
                prvi = min(hitno, key=lambda r: r.rok or "0000")
                self.sazetak_naslov.setText(
                    f"<span style='font-size:13pt; font-weight:800'>Najraniji pregled: {prvi.kid} – {html.escape(prvi.preporuka)}</span>"
                    f"<br><span style='color:#c9d6e6'>{self.scenarij.opis if self.scenarij else ''} · klik na komponentu za detalje</span>")
            else:
                self.sazetak_naslov.setText(
                    "<span style='font-size:13pt; font-weight:800'>Model ne predviđa prelazak praga ni za jednu komponentu</span>"
                    f"<br><span style='color:#c9d6e6'>{self.scenarij.opis if self.scenarij else ''} · to nije potvrda sigurnosti</span>")
        self.odaberi_komponentu(self.kid)
        self._popuni_izvjesce()
        self._popuni_izvore()
        if tema.staklo():
            self._osvjezi_bocnu()
        if self.upozorenje_konfiguracije:
            QMessageBox.warning(self, "Konfiguracija", self.upozorenje_konfiguracije)
            self.upozorenje_konfiguracije = None

    # ---------------------------------------------------------------- signali
    def _popuni_signale(self):
        self.stablo.blockSignals(True)
        self.stablo.clear()
        self.stablo.blockSignals(False)
        r = self.rezultati.get(self.kid)
        if self.izvjesce is None or r is None:
            self._prazan_signal()
            return
        cvor = QTreeWidgetItem([f"Povijest {self.kid} · {r.komponenta.get('primjerak_id')}", "", "", "", "", "", "", "",
                                f"{len(r.tocke)} pregleda, {r.n_valjanih} u modelu"])
        self.stablo.addTopLevelItem(cvor)
        prvi = None
        for t in r.tocke:
            p = t.pregled
            stanje = "U MODELU" if t.u_modelu else (p.stanje.value.upper() if p.nalaz else "NE ULAZI")
            if p.nalaz:
                stanje += f" – {p.nalaz.kod}"
            s = QTreeWidgetItem([p.pregled_id, str(p.podaci.get("datum_pregleda", "")),
                                 _f(t.temperatura_C, 1), _f(t.A, 4), _f(t.t_us, 2), _f(t.L, 3), _f(t.Lkor, 3),
                                 _f(t.Nekv, 2), stanje])
            s.setData(0, Qt.UserRole, p)
            boja = BOJE_STANJA[Stanje.PRIHVACEN] if t.u_modelu else BOJE_STANJA[
                p.stanje if p.stanje != Stanje.PRIHVACEN else Stanje.ISKLJUCEN]
            s.setForeground(8, QBrush(boja))
            if not t.u_modelu:
                s.setToolTip(8, t.razlog)
                for c in range(8):
                    s.setForeground(c, QBrush(QColor(tema.b("#8a6d3b"))))
            if "novi_pregledi" in p.json_putanja.parts:
                s.setText(0, p.pregled_id + "  (novi)")
            for c in range(2, 8):
                s.setTextAlignment(c, Qt.AlignRight | Qt.AlignVCenter)
            cvor.addChild(s)
            prvi = s if self._trenutni_pregled is not None and p.pregled_id == self._trenutni_pregled.pregled_id else prvi
        cvor.setExpanded(True)
        ref = QTreeWidgetItem(["Referenca", "", "", "", "", "", "", "", ""])
        self.stablo.addTopLevelItem(ref)
        if r.referenca is not None:
            p = r.referenca
            s = QTreeWidgetItem([p.pregled_id, str(p.podaci.get("datum_pregleda", "")),
                                 _f(p.podaci.get("temperatura_mjerenja_C"), 1), _f(r.Aref, 4), _f(r.tref_us, 2),
                                 "0,000", "", "", "REFERENCA (Aref)" if p.stanje == Stanje.PRIHVACEN else p.nalaz.kod])
            s.setData(0, Qt.UserRole, p)
            ref.addChild(s)
        ref.setExpanded(True)
        izd = QTreeWidgetItem(["Izdvojeno iz paketa (nije uvezeno)", "", "", "", "", "", "", "",
                               str(len(self.izvjesce.izdvojeni))])
        self.stablo.addTopLevelItem(izd)
        for d in self.izvjesce.izdvojeni:
            s = QTreeWidgetItem([d.putanja.name, "", "", "", "", "", "", "", f"IZDVOJEN – {d.nalaz.kod}"])
            s.setData(0, Qt.UserRole, d)
            s.setForeground(8, QBrush(BOJE_STANJA[Stanje.IZDVOJEN]))
            s.setToolTip(8, d.nalaz.tekst())
            izd.addChild(s)
        izd.setExpanded(bool(self.izvjesce.izdvojeni))
        if prvi is None and r.tocke:
            prvi = cvor.child(cvor.childCount() - 1)
        if prvi is not None:
            self.stablo.setCurrentItem(prvi)
            self.stablo.scrollToItem(prvi)

    def _prazan_signal(self):
        self.stog_signala.setCurrentIndex(0)
        self.os_signal.clear()
        self.os_signal.set_xlabel("vrijeme [µs]")
        self.os_signal.set_ylabel("amplituda [V]")
        self.os_signal.grid(True)
        self.platno_signal.draw_idle()
        self.naslov_signala.setText("Nema odabranog pregleda")
        self.znacajke.setText("")
        self.meta_tablica.setRowCount(0)
        self.broj_tocaka.setText("Broj točaka: —")

    def _odabran_pregled(self, stavka, _prethodna=None):
        obj = stavka.data(0, Qt.UserRole) if stavka else None
        self.broj_tocaka.setText("Broj točaka: —")
        if isinstance(obj, Pregled):
            self._trenutni_pregled = obj
            self._prikazi_signal(obj)
        elif obj is not None:          # IzdvojenaDatoteka: razlog umjesto grafa
            self._trenutni_pregled = None
            rel = obj.putanja.relative_to(self.izvjesce.mapa) if self.izvjesce.mapa in obj.putanja.parents else obj.putanja
            self.naslov_signala.setText(f"{obj.putanja.name}  ·  <span style='color:{tema.b(stil.BOJA_IZDVOJEN)}'>Izdvojeno · {obj.nalaz.kod}</span>")
            self.naslov_signala.setTextFormat(Qt.RichText)
            self.izdvojeno_tekst.setHtml(
                f"<h3 style='color:{tema.b(stil.BOJA_IZDVOJEN)}'>Par nije uvezen – graf se ne prikazuje</h3>"
                f"<p><b>Razlog:</b> {html.escape(obj.nalaz.tekst())}</p>"
                f"<p><b>Datoteka:</b> {html.escape(str(rel))}</p>"
                + (f"<p><b>Broj retka:</b> {obj.nalaz.redak}</p>" if obj.nalaz.redak else "")
                + "<p>Izdvojeni par ne ulazi u aplikaciju ni u model. Ispravite izvornu datoteku i ponovno uvezite paket.</p>")
            self.stog_signala.setCurrentIndex(1)
        else:
            self._trenutni_pregled = None

    def _ponovi_signal(self):
        if self._trenutni_pregled is not None:
            self._prikazi_signal(self._trenutni_pregled)

    def _prikazi_signal(self, p: Pregled):
        self.stog_signala.setCurrentIndex(0)
        r = self.rezultati.get(p.komponenta_id)
        k = postavke_komponente(self.izvjesce.pravila, p.komponenta_id) or {}
        t = next((x for x in (r.tocke if r else []) if x.pregled is p), None)
        s = p.signal
        self.broj_tocaka.setText(f"Broj točaka: {len(s)}")
        ax = self.os_signal
        ax.clear()
        if self.prikazi_ref.isChecked() and r and r.referenca is not None and r.referenca is not p and r.referenca.signal:
            ax.plot(r.referenca.signal.vrijeme_us, r.referenca.signal.amplituda_V, lw=0.8, color=tema.k("#b8c4d2", "#8f9fb4"),
                    label=f"referenca {r.referenca.pregled_id}")
        ax.plot(s.vrijeme_us, s.amplituda_V, lw=0.9, color=tema.k(stil.NAVY, "#7ff0de"), label="RF signal")
        prozor = k.get("prozor_odjeka_us")
        if prozor:
            ax.axvspan(prozor[0], prozor[1], color=tema.k(stil.NARANCASTA, "#ff9f43"), alpha=tema.k(0.18, 0.28),
                       label=f"prozor odjeka {_f(prozor[0])}–{_f(prozor[1])} µs")
        A, tt = (t.A, t.t_us) if t else ((r.Aref, r.tref_us) if r and p is r.referenca else (None, None))
        if A is not None:
            i = min(range(len(s.vrijeme_us)), key=lambda j: abs(s.vrijeme_us[j] - tt))
            ax.plot([tt], [s.amplituda_V[i]], "o", ms=7, mfc="none", mec=tema.k(stil.BOJA_IZDVOJEN, "#ff7a7a"), mew=2,
                    label=f"A = {_f(A, 4)} V pri t = {_f(tt)} µs")
        ax.axhline(0, color="#9aa8b8", lw=0.5)
        ax.set_xlabel("vrijeme [µs]")
        ax.set_ylabel("amplituda [V]")
        ax.grid(True)
        ax.legend(loc="upper right")
        self.platno_signal.draw_idle()

        if p.nalaz is None:
            st = f"<span style='color:{tema.b(stil.BOJA_PRIHVACEN)}'>Prihvaćen</span>"
        else:
            st = f"<span style='color:{BOJE_STANJA[p.stanje].name()}'>{p.stanje.value.capitalize()} · {html.escape(p.nalaz.tekst())}</span>"
        self.naslov_signala.setTextFormat(Qt.RichText)
        self.naslov_signala.setText(
            f"{p.pregled_id}  ·  {p.komponenta_id} {html.escape(k.get('naziv', ''))}  ·  {p.podaci.get('datum_pregleda')}  ·  {st}")
        if t is not None:
            dijelovi = [f"<b>A</b> = {_f(t.A, 4)} V", f"<b>t</b> = {_f(t.t_us)} µs", f"<b>L</b> = {_f(t.L, 3)} dB",
                        f"<b>Lkor</b> = {_f(t.Lkor, 3)} dB", f"<b>T</b> = {_f(t.temperatura_C, 1)} °C",
                        f"<b>ΔNekv</b> = {_f(t.delta_Nekv, 3)}", f"<b>Nekv</b> = {_f(t.Nekv, 2)}"]
            uloga = {"prilagodba": "skup za prilagodbu", "provjera": "provjerni skup (zadnjih 6)"}.get(t.skup, "")
            red2 = (f"<span style='color:{tema.b(stil.BOJA_PRIHVACEN)}'>Ulazi u model{(' – ' + uloga) if uloga else ''}.</span>"
                    if t.u_modelu else f"<span style='color:{tema.b(stil.BOJA_ISKLJUCEN)}'>Ne ulazi u model: {html.escape(t.razlog)}</span>")
            self.znacajke.setText(" &nbsp;·&nbsp; ".join(dijelovi) + "<br>" + red2 +
                                  f"<br><span style='color:{tema.b('#5b6b7f')}'>JSON: {p.json_putanja.name} · CSV: {p.csv_putanja.name} · "
                                  f"{len(s)} točaka · sintetički nastavni signal</span>")
        else:
            self.znacajke.setText(f"Referentni odjek: <b>Aref</b> = {_f(r.Aref if r else None, 4)} V, "
                                  f"t = {_f(r.tref_us if r else None)} µs (isti prozor kao mjerenja). "
                                  f"<span style='color:{tema.b('#5b6b7f')}'>JSON: {p.json_putanja.name} · CSV: {p.csv_putanja.name}</span>")
        retci = _ravnaj(p.podaci)
        self.meta_tablica.setRowCount(len(retci))
        for i, (polje, vr) in enumerate(retci):
            self.meta_tablica.setItem(i, 0, _stavka(polje))
            self.meta_tablica.setItem(i, 1, _stavka(vr))

    # ---------------------------------------------------------------- prognoza
    def _popuni_prognozu(self):
        r = self.rezultati.get(self.kid)
        ax = self.os_prog
        ax.clear()
        if r is None:
            self.naslov_prognoze.setText("Otvorite paket za prikaz prognoze.")
            self.status_prognoze.setText("")
            self.status_prognoze.setStyleSheet("")
            self.obrazlozenje.setText("")
            self.tablica_modela.setRowCount(0)
            self.tablica_prognoze.setRowCount(0)
            self.platno_prog.draw_idle()
            return
        k = r.komponenta
        self.naslov_prognoze.setText(
            f"{r.kid} / {k.get('primjerak_id')}   ·   {k.get('naziv')} ({k.get('materijal')})   ·   "
            f"Pravila v{self.izvjesce.pravila.get('verzija_pravila')}   ·   {self.scenarij.opis if self.scenarij else 'bez scenarija'}")
        self.status_prognoze.setText(r.preporuka)
        self.status_prognoze.setStyleSheet(
            f"font-size: 11pt; font-weight: 800; padding: 8px 10px; border-radius: {tema.k(6, 12)}px; {tema.ispuna(r.status.boja)}")
        tekst = f"<p>{html.escape(r.razlog)}</p>"
        if r.trenutni_alarm and r.status == Status.PREGLED_SADA and r.prognoza:
            tekst += f"<p>Prognoza je dostupna: {_f(r.L_kraj)} dB krajem godine.</p>"
        for u in r.upozorenja:
            tekst += f"<p style='color:{tema.b(stil.BOJA_ISKLJUCEN)}'>⚠ {html.escape(u)}</p>"
        tekst += f"<p style='color:{tema.b('#5b6b7f')}; font-size:8.5pt'>MAE nije interval pouzdanosti. Prognoza je relativni gubitak odjeka, ne čvrstoća ni vjerojatnost otkaza.</p>"
        self.obrazlozenje.setText(tekst)

        valjane = [t for t in r.tocke if t.u_modelu]
        trening = [t for t in valjane if t.skup == "prilagodba"]
        mjesec_po = (self.scenarij.za_komponentu(self.kid) or [{}])[0] if self.scenarij else {}
        dn = None
        if r.prognoza:
            dn = r.prognoza[0].delta_Nekv
        stavke = [
            ("Zadnji valjani Lkor", f"{_f(r.zadnji_Lkor)} dB ({r.zadnji_pregled or '—'})"),
            ("Prag pregleda", f"{_f(r.prag)} dB (≥, tolerancija 10⁻⁶ dB)"),
            ("Referenca / Aref", f"{r.referenca.pregled_id if r.referenca else '—'} / {_f(r.Aref, 4)} V"),
            ("Valjana mjerenja", f"{r.n_valjanih} (prilagodba {len(trening)}, provjera {len(valjane) - len(trening) if trening else 0})"),
            ("Razdoblje prilagodbe", f"{trening[0].datum} – {trening[-1].datum}" if trening else "—"),
            ("MAE na provjeri", f"{_f(r.MAE, 3)} dB (najviše 0,30)" if r.MAE is not None else "—"),
            ("Odsječak a", f"{_f(r.a, 4)} dB"),
            ("Trend b", f"{_f(r.b, 4)} dB/Nekv"),
            ("Nekv na presjeku", f"{_f(r.Nekv_presjek, 2)} ({r.presjek})"),
            ("Scenarij", f"+{_f(dn, 2)} Nekv u siječnju" if dn is not None else "—"),
            ("Prvi prijelaz", naziv_mjeseca(r.prvi_mjesec) + f" (rok {r.rok})" if r.prvi_mjesec else "nema u 12 mjeseci"),
        ]
        self.tablica_modela.setRowCount(len(stavke))
        for i, (a, b) in enumerate(stavke):
            self.tablica_modela.setItem(i, 0, _stavka(a, boja=stil.TEKST_2))
            self.tablica_modela.setItem(i, 1, _stavka(b, podebljano=True))
        self.tablica_modela.resizeRowsToContents()

        # graf: Lkor kroz vrijeme, pravac, prognoza i prag
        def d(t):
            return t.datum
        isklj = [t for t in r.tocke if not t.u_modelu and t.Lkor is not None and t.datum]
        prov = [t for t in valjane if t.skup == "provjera"]
        ostali = [t for t in valjane if t.skup != "provjera"]
        if ostali:
            ax.plot([d(t) for t in ostali], [t.Lkor for t in ostali], "o", ms=4.5, color=tema.k(stil.NAVY, "#dfe8f2"),
                    label="valjani Lkor (prilagodba)" if trening else "valjani Lkor")
        if prov:
            ax.plot([d(t) for t in prov], [t.Lkor for t in prov], "o", ms=5.5, color=tema.k(stil.TEAL, "#3fe0cb"),
                    label="provjerni skup (zadnjih 6)")
        if isklj:
            ax.plot([d(t) for t in isklj], [t.Lkor for t in isklj], "x", ms=6, color="#9aa8b8",
                    label="isključeno iz modela")
        if r.a is not None and valjane:
            ax.plot([d(t) for t in valjane], [r.a + r.b * t.Nekv for t in valjane], "--", lw=1.4,
                    color=tema.k("#475569", "#c0cad6"), label=f"pravac Lkor = {_f(r.a, 3)} + {_f(r.b, 4)}·Nekv")
        if r.prognoza:
            datumi = [date(int(m.mjesec[:4]), int(m.mjesec[5:]), 28) for m in r.prognoza]
            x0 = [valjane[-1].datum] if valjane else []
            y0 = [r.a + r.b * r.Nekv_presjek] if valjane else []
            ax.plot(x0 + datumi, y0 + [m.Lpred for m in r.prognoza], "-o", ms=4, lw=2, color=tema.k(stil.NARANCASTA, "#ff9f43"),
                    label=f"prognoza Lpred na kraju mjeseca ({self.scenarij.scenarij_id})")
            ax.axvspan(date(2034, 1, 1), date(2034, 12, 31), color=tema.k(stil.NARANCASTA, "#ff9f43"), alpha=tema.k(0.06, 0.08))
            ax.text(date(2034, 1, 10), 0.02, "ekstrapolacija", transform=ax.get_xaxis_transform(),
                    color=tema.k(stil.NARANCASTA, "#ffb36b"), fontsize=8)
            if r.prvi_mjesec:
                rok = date.fromisoformat(r.rok)
                ax.axvline(rok, color=tema.b(r.status.boja), lw=1.2, ls=":")
                ax.annotate(f"rok {r.rok}", (rok, r.prag), xytext=(6, 10), textcoords="offset points",
                            color=tema.b(r.status.boja), fontweight="bold", fontsize=9)
        ax.axhline(r.prag, color=tema.k(stil.BOJA_IZDVOJEN, "#ff7a7a"), lw=1.3, ls="--", label=f"prag {_f(r.prag)} dB")
        ax.set_ylabel("Lkor [dB]  (na Tref = 20 °C)")
        ax.set_title(f"{r.kid}: povijest 2031.–2033. i prognoza 2034.")
        ax.grid(True)
        ax.legend(loc="upper left", ncol=2)
        self.platno_prog.draw_idle()

        # mjesečna tablica
        tp = self.tablica_prognoze
        tp.clear()
        if r.prognoza:
            tp.setColumnCount(len(r.prognoza))
            tp.setRowCount(3)
            tp.setHorizontalHeaderLabels([naziv_mjeseca(m.mjesec)[:3] + " " + m.mjesec[2:4] for m in r.prognoza])
            tp.setVerticalHeaderLabels(["ΔNekv", "Nekv", "Lpred [dB]"])
            for j, m in enumerate(r.prognoza):
                boja = r.status.boja if m.dosegnut else None
                tp.setItem(0, j, _stavka(_f(m.delta_Nekv), True))
                tp.setItem(1, j, _stavka(_f(m.Nekv), True))
                tp.setItem(2, j, _stavka(_f(m.Lpred, 3), True, boja, m.dosegnut))
        else:
            tp.setColumnCount(1)
            tp.setRowCount(1)
            tp.setHorizontalHeaderLabels([""])
            tp.setVerticalHeaderLabels([""])
            tp.setItem(0, 0, _stavka(f"Prognoza nije dostupna: {r.razlog}"))

    # ---------------------------------------------------------------- izvori
    def _popuni_izvore(self):
        iz, sc = self.izvjesce, self.scenarij
        if iz is None:
            self.tekst_izvora.setHtml("<p>Otvorite paket.</p>")
            return
        e = html.escape
        dijelovi = []
        if sc is not None:
            izv = sc.podaci.get("izvor", {})
            dijelovi.append(
                f"<h3 style='color:{tema.b(stil.NAVY)}'>{e(sc.scenarij_id)} · verzija {e(str(sc.podaci.get('verzija')))}</h3>"
                f"<p><b>Vrsta podataka:</b> {e(str(sc.podaci.get('vrsta_podataka')))} · <b>lokacija</b> {e(str(sc.podaci.get('lokacija_id')))}"
                f" · <b>model temperature</b> {e(str(izv.get('model_temperature_verzija')))}</p>"
                f"<p>{e(str(izv.get('napomena', '')))}</p>")
            if sc.greska:
                dijelovi.append(f"<p style='color:{tema.b(stil.BOJA_IZDVOJEN)}'><b>Scenarij nije valjan:</b> {e(sc.greska)}</p>")
        try:
            prov = ucitaj_json(iz.mapa / "izvori" / "IZVORI_I_PODRIJETLO.json")
        except (OSError, ValueError):
            prov = {}
        raz = prov.get("jasno_razdvajanje", {})
        if raz:
            dijelovi.append(
                "<table cellpadding='4' style='margin-top:6px'>"
                f"<tr><td style='color:{tema.b(stil.BOJA_PRIHVACEN)}'><b>Stvarno</b></td><td>{e(raz.get('stvarno', ''))}</td></tr>"
                f"<tr><td style='color:{tema.b(stil.NARANCASTA)}'><b>Modelirano</b></td><td>{e(raz.get('modelirano', ''))}</td></tr>"
                f"<tr><td style='color:{tema.b(stil.BOJA_IZDVOJEN)}'><b>Nije napravljeno</b></td><td>{e(raz.get('nije_napravljeno', ''))}</td></tr>"
                "</table>")
        self.tekst_izvora.setHtml("".join(dijelovi))
        slike = {s.get("slika"): s for s in prov.get("izvori", []) if s.get("slika")}
        for lab, opis, ime in ((self.slika_lroc, self.opis_lroc, "lroc_juzni_pol.png"),
                               (self.slika_diviner, self.opis_diviner, "diviner_sezonski_maksimumi.png")):
            pm = QPixmap(str(iz.mapa / "izvori" / ime))
            if not pm.isNull():
                lab.setPixmap(pm.scaled(560, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            s = slike.get(ime, {})
            opis.setText(f"<b>{e(s.get('kredit', ime))}</b> – {e(s.get('uloga', ''))}")
        t = self.tablica_scenarija
        t.setRowCount(0)
        if sc is not None and not sc.greska:
            t.setRowCount(12)
            for i in range(12):
                for j, kid in enumerate(("M01", "M02", "M03", "M04")):
                    red = sc.za_komponentu(kid)[i]
                    if j == 0:
                        t.setItem(i, 0, _stavka(naziv_mjeseca(red["mjesec"])))
                    t.setItem(i, 1 + 2 * j, _stavka(str(red["broj_ciklusa"]), True))
                    t.setItem(i, 2 + 2 * j, _stavka(f"{_f(red['Tmin_C'], 0)} … {_f(red['Tmax_C'], 0)} °C", True))

    # ---------------------------------------------------------------- uvoz
    def _popuni_izvjesce(self):
        iz = self.izvjesce
        if iz is None:
            self.izvjesce_tekst.setHtml(
                f"<h2 style='color:{tema.b(stil.NAVY)}'>Dobro došli u MATEA analitiku</h2>"
                "<p>1. Kliknite <b>Otvori paket…</b> i odaberite mapu <b>MATEA_STUDENTI_v1_0</b> (onu u kojoj je "
                "<i>pravila_analize.json</i>).<br>2. Na kartici <b>Komponente</b> vidite habitat i status M01–M04.<br>"
                "3. Klik na komponentu otvara prognozu; kartica <b>Signali</b> prikazuje izvorni signal i prozor odjeka.</p>")
            return
        e = html.escape
        n_ok = sum(1 for p in iz.povijest if p.stanje == Stanje.PRIHVACEN)
        novi = [p for p in iz.povijest if "novi_pregledi" in p.json_putanja.parts]
        h = [f"<h2 style='color:{tema.b(stil.NAVY)}'>Izvješće o uvozu</h2>",
             f"<p><b>Mapa:</b> {e(str(iz.mapa))}<br><b>Pravila:</b> verzija {e(str(iz.pravila.get('verzija_pravila')))}, "
             f"paket {e(str(iz.pravila.get('paket_id')))}</p>",
             "<table cellpadding='6' style='font-size:11pt'><tr>"
             f"<td style='background:{tema.celija('#eef2f6')}'><b>{len(iz.povijest)}</b><br>povijesnih parova</td>"
             f"<td style='background:{tema.celija('#eef2f6')}'><b>{len(iz.reference)}</b><br>reference</td>"
             f"<td style='background:{tema.celija('#e8f5e9')}'><b>{n_ok}</b><br>valjanih</td>"
             f"<td style='background:{tema.celija('#fff3e0')}'><b>{len(iz.iskljuceni)}</b><br>isključenih</td>"
             f"<td style='background:{tema.celija('#ffebee')}'><b>{len(iz.izdvojeni)}</b><br>izdvojenih</td></tr></table>"]
        if novi:
            h.append(f"<p><b>Novi pregledi iz radne pohrane:</b> {e(', '.join(p.pregled_id for p in novi))}</p>")
        h.append(f"<h3 style='color:{tema.b(stil.BOJA_ISKLJUCEN)}'>Isključeni (vidljivi, ne ulaze u model)</h3><ul>")
        h += [f"<li><b>{e(p.pregled_id)}</b>: {e(p.nalaz.tekst())}</li>" for p in iz.iskljuceni] or ["<li>nema</li>"]
        h.append(f"</ul><h3 style='color:{tema.b(stil.BOJA_IZDVOJEN)}'>Izdvojeni (nisu uvezeni)</h3><ul>")
        h += [f"<li><b>{e(str(d.putanja.relative_to(iz.mapa)) if iz.mapa in d.putanja.parents else d.putanja.name)}</b>: "
              f"{e(d.nalaz.tekst())}</li>" for d in iz.izdvojeni] or ["<li>nema</li>"]
        upareno = not any(d.nalaz.kod in ("NEDOSTAJE_CSV", "BEZ_JSON", "PUTANJA_CSV") for d in iz.izdvojeni)
        h.append("</ul><p><b>Uparivanje JSON ↔ CSV:</b> " + ("svaki JSON ima svoj CSV i svaki CSV svoj JSON."
                 if upareno else "postoje neupareni parovi – vidi izdvojene.") + "</p>")
        self.izvjesce_tekst.setHtml("".join(h))

    def _popuni_povijest(self):
        zapisi = list(reversed(ucitaj_povijest_izracuna()))
        t = self.tablica_povijesti
        t.setRowCount(len(zapisi))
        for i, z in enumerate(zapisi):
            t.setItem(i, 0, _stavka(z.get("datum_izracuna", "").replace("T", " ")))
            t.setItem(i, 1, _stavka(z.get("razlog_izracuna", "")))
            t.setItem(i, 2, _stavka(str(z.get("scenarij_id"))))
            t.setItem(i, 3, _stavka(f"v{z.get('verzija_pravila')}"))
            for j, kid in enumerate(("M01", "M02", "M03", "M04")):
                k = z.get("komponente", {}).get(kid)
                if not k:
                    continue
                st = Status(k["status"])
                tekst = k["status"].replace("_", " ")
                if k.get("prvi_mjesec_dosezanja") and st == Status.PREGLED_DO_MJESECA:
                    tekst = f"do {k['prvi_mjesec_dosezanja']}"
                s = _stavka(tekst, boja=st.boja, podebljano=True)
                s.setToolTip(k.get("preporuka", "") + "\n" + k.get("razlog", ""))
                t.setItem(i, 4 + j, s)
        self.lab_pohrana.setText(f"Radna pohrana: {mapa_pohrane()}  ·  {len(zapisi)} izračuna")
