"""Tema „staklo” (Liquid Glass): tamna staklena sučelja nad šarenom pozadinom.

Samo izgled – ne dira uvoz, provjeru, analizu ni prognozu. Klasična tema (stil.py)
ostaje nepromijenjena i bira se u konfiguracija.json:

    {"aktivni_profil": "Istrazivac", "tema": "klasicna"}

Ključevi: "tema" = "staklo" (zadano) | "klasicna"; "smanji_prozirnost" = true
daje neprozirne ploče (bolja čitljivost, manje crtanja). Za brzu probu može se
zadati i varijabla okruženja MATEA_TEMA=staklo|klasicna.

Boje statusa uvijek prate tekst (E-NF03); na tamnom staklu koriste se svjetlije
inačice istih boja da kontrast teksta bude najmanje 4,5 : 1.
"""
from __future__ import annotations

import json
import os

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (
    QBrush, QColor, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPalette, QPen, QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QSizePolicy, QWidget

from . import stil

# ------------------------------------------------------------------ postavke
_STAKLO = False
_NEPROZIRNO = False

TEKST = "#f3f7fb"
TEKST_2 = "#b9c6d4"                  # ≈ rgba(232,240,248,0.7) na staklu, kao puna boja za HTML
TEAL_SVIJETLA = "#5ee6d3"
NARANCASTA = "#ff9f43"
FONT = "'Inter', 'Segoe UI Variable Text', 'Segoe UI', '-apple-system', 'SF Pro Text', 'Helvetica Neue', Arial"
FONT_NASLOV = "'Inter', 'Segoe UI Variable Display', 'Segoe UI', '-apple-system', 'SF Pro Display', 'Helvetica Neue', Arial"


def ucitaj_postavke() -> tuple[bool, bool]:
    """(staklo, smanji_prozirnost) iz konfiguracija.json; greška ili nepoznata vrijednost → staklo."""
    from ..konfiguracija import DATOTEKA
    podaci = {}
    try:
        if DATOTEKA.is_file():
            podaci = json.loads(DATOTEKA.read_text(encoding="utf-8-sig"))
            if not isinstance(podaci, dict):
                podaci = {}
    except (OSError, ValueError):
        podaci = {}
    naziv = str(os.environ.get("MATEA_TEMA") or podaci.get("tema", "staklo")).strip().lower()
    naziv = naziv.replace("č", "c").replace("ć", "c")
    staklo = naziv != "klasicna"
    return staklo, bool(podaci.get("smanji_prozirnost", False))


def postavi(staklo: bool, neprozirno: bool = False):
    global _STAKLO, _NEPROZIRNO
    _STAKLO, _NEPROZIRNO = staklo, neprozirno


def staklo() -> bool:
    return _STAKLO


def k(klasicna, staklena):
    """Vrijednost za aktivnu temu."""
    return staklena if _STAKLO else klasicna


# Svjetlije inačice boja za tekst na tamnom staklu (u klasičnoj temi boja ostaje ista).
_SVIJETLE = {
    stil.NAVY: TEKST, stil.TEKST: TEKST, stil.TEKST_2: TEKST_2, "#334155": "#d5dee8",
    stil.BOJA_PRIHVACEN: "#6fe3a5", "#2e7d32": "#6fe3a5",
    stil.BOJA_ISKLJUCEN: "#ffb36b",
    stil.BOJA_IZDVOJEN: "#ff8f8f", "#c62828": "#ff8f8f",
    "#ef6c00": "#ffa552", stil.NARANCASTA: "#ffa552",
    "#6b7280": "#c5cdd8", "#9aa8b8": "#aab6c4",
    stil.TEAL: TEAL_SVIJETLA,
    "#8a6d3b": "#dcc59c",
    "#2563eb": "#93b6ff", "#ea580c": "#ffa36b", "#7c3aed": "#c7adff", "#0d9488": TEAL_SVIJETLA,
}


def b(boja: str) -> str:
    """Boja teksta za aktivnu temu."""
    if not _STAKLO or not boja:
        return boja
    return _SVIJETLE.get(boja.lower(), _SVIJETLE.get(boja, boja))


def ispuna(boja: str) -> str:
    """QSS ispuna oznake statusa (tekst + pozadina). Klasično: bijeli tekst na punoj boji."""
    if not _STAKLO:
        return f"color: white; background: {boja};"
    boja = boja.lower()
    if boja == "#c62828":     # pregled sada – crvena nijansa
        return "color: #ffdada; background: rgba(255,92,92,0.26); border: 1px solid rgba(255,128,128,0.65);"
    if boja == "#ef6c00":     # pregled do roka – puna narančasta, tamni tekst
        return ("color: #241304; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ffb873, stop:1 #ff8a3d);"
                " border: 1px solid rgba(255,214,170,0.75);")
    if boja == "#2e7d32":     # bez prelaska praga – zelena nijansa
        return "color: #cdf8df; background: rgba(72,214,140,0.20); border: 1px solid rgba(110,231,165,0.55);"
    return "color: #e6ebf2; background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.30);"


def celija(boja: str) -> str:
    """Pozadina ćelije u HTML izvješću."""
    if not _STAKLO:
        return boja
    return {"#eef2f6": "#26384d", "#e8f5e9": "#1f4136", "#fff3e0": "#4a3720", "#ffebee": "#4a2730"}.get(boja, "#26384d")


# ------------------------------------------------------------------ pozadina i staklo
class Pozadina(QWidget):
    """Korijen prozora: tamnoplavi gradijent s mekim sjajevima. Čuva i zamućenu kopiju
    koju staklene ploče crtaju ispod sebe (računa se samo pri promjeni veličine)."""

    aktivna: "Pozadina | None" = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("korijen")
        self._slika: QPixmap | None = None
        self.mutna: QImage | None = None
        self._velicina = None
        Pozadina.aktivna = self

    def _iscrtaj(self):
        w, h = max(1, self.width()), max(1, self.height())
        dpr = self.devicePixelRatioF()
        img = QImage(int(w * dpr), int(h * dpr), QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, w * 0.35, h)
        g.setColorAt(0, QColor("#0b1d33"))
        g.setColorAt(1, QColor("#0a1426"))
        p.fillRect(QRectF(0, 0, w, h), g)
        d = max(w, h)
        for (x, y, r, boja, alfa) in ((0.06, 0.02, 0.55, "#1fb8a6", 120),
                                      (0.95, -0.05, 0.50, "#3b6fd8", 115),
                                      (0.98, 1.05, 0.45, "#ff8a3d", 85),
                                      (0.40, 0.75, 0.40, "#3b6fd8", 40)):
            rg = QRadialGradient(QPointF(w * x, h * y), d * r)
            c = QColor(boja)
            c.setAlpha(alfa)
            rg.setColorAt(0, c)
            c2 = QColor(boja)
            c2.setAlpha(alfa // 3)
            rg.setColorAt(0.45, c2)
            c3 = QColor(boja)
            c3.setAlpha(0)
            rg.setColorAt(1, c3)
            p.fillRect(QRectF(0, 0, w, h), rg)
        p.end()
        self._slika = QPixmap.fromImage(img)
        # zamućenje: smanji pa povećaj (glatko) – dovoljno za meku pozadinu stakla
        malo = img.scaled(max(1, int(w / 14)), max(1, int(h / 14)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self.mutna = malo.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self.mutna.setDevicePixelRatio(1)        # koordinate izvora = logički pikseli prozora

    def resizeEvent(self, e):
        self._slika = None
        super().resizeEvent(e)

    def paintEvent(self, e):
        if self._slika is None or self._velicina != (self.size(), self.devicePixelRatioF()):
            self._iscrtaj()
            self._velicina = (self.size(), self.devicePixelRatioF())
        p = QPainter(self)
        p.drawPixmap(0, 0, self._slika)
        p.end()


def nacrtaj_staklo(w: QWidget, p: QPainter, radijus: float = 18, jacina: float = 1.0,
                   rub: QColor | None = None, naglasak: QColor | None = None):
    """Staklena ploča: zamućena pozadina ispod, bijeli sloj s blagim gradijentom, rub i gornji odsjaj."""
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(w.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
    put = QPainterPath()
    put.addRoundedRect(r, radijus, radijus)
    p.save()
    p.setClipPath(put)
    poz = Pozadina.aktivna
    if _NEPROZIRNO:
        p.fillRect(r, QColor("#1b2c42") if jacina <= 1.0 else QColor("#233954"))
    else:
        if poz is not None and poz.mutna is not None and poz.isAncestorOf(w):
            o = w.mapTo(poz, QPoint(0, 0))
            p.drawImage(QRectF(0, 0, w.width(), w.height()), poz.mutna, QRectF(o.x(), o.y(), w.width(), w.height()))
        g = QLinearGradient(0, 0, 0, max(1, w.height()))
        g.setColorAt(0, QColor(255, 255, 255, int(40 * jacina)))
        g.setColorAt(1, QColor(255, 255, 255, int(24 * jacina)))
        p.fillRect(r, g)
    if naglasak is not None:
        p.fillRect(QRectF(0, 0, 5, w.height()), naglasak)
    p.restore()
    # rub (gornji dio svjetliji – odsjaj)
    if rub is not None:
        p.setPen(QPen(rub, 1.4))
    else:
        rg = QLinearGradient(0, 0, 0, max(1, w.height()))
        rg.setColorAt(0, QColor(255, 255, 255, 120))
        rg.setColorAt(0.12, QColor(255, 255, 255, 62))
        rg.setColorAt(1, QColor(255, 255, 255, 46))
        p.setPen(QPen(QBrush(rg), 1))
    p.setBrush(Qt.NoBrush)
    p.drawPath(put)
    if rub is None:
        # tanki odsjaj uz gornji rub
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.drawLine(QPointF(radijus, 1.5), QPointF(w.width() - radijus, 1.5))


class _StakloFilter(QObject):
    """Prije uobičajenog crtanja widgeta nacrta staklenu podlogu (QSS widgeta je proziran)."""

    def eventFilter(self, w, e):
        if e.type() == QEvent.Paint and isinstance(w, QWidget):
            p = QPainter(w)
            rub = w.property("staklo_rub")
            nag = w.property("staklo_naglasak")
            jacina = float(w.property("staklo_jacina") or 1.0)
            if w.property("staklo_lebdenje") and w.underMouse():
                jacina += 0.35
            nacrtaj_staklo(w, p, float(w.property("staklo_radijus") or 18), jacina,
                           QColor(rub) if rub else None, QColor(nag) if nag else None)
            p.end()
        return False


_FILTER: _StakloFilter | None = None


def ostakli(w: QWidget, radijus: float = 18, sjena: bool = False, lebdenje: bool = False) -> QWidget:
    """Pretvori widget u staklenu ploču (samo u temi staklo)."""
    global _FILTER
    if not _STAKLO:
        return w
    if _FILTER is None:
        _FILTER = _StakloFilter(QApplication.instance())
    w.setProperty("staklo_radijus", radijus)
    if lebdenje:
        w.setProperty("staklo_lebdenje", True)
        w.setAttribute(Qt.WA_Hover, True)
    w.installEventFilter(_FILTER)
    if sjena and not _NEPROZIRNO:
        s = QGraphicsDropShadowEffect(w)
        s.setBlurRadius(36)
        s.setOffset(0, 10)
        s.setColor(QColor(0, 0, 0, 110))
        w.setGraphicsEffect(s)
    return w


# ------------------------------------------------------------------ paleta, QSS, matplotlib
def primijeni_paletu(app: QApplication):
    pal = QPalette()
    for uloga, boja in ((QPalette.Window, "#13233a"), (QPalette.WindowText, TEKST), (QPalette.Base, "#162840"),
                        (QPalette.AlternateBase, "#1b2f48"), (QPalette.Text, TEKST), (QPalette.Button, "#22364f"),
                        (QPalette.ButtonText, TEKST), (QPalette.Highlight, "#2f8f86"),
                        (QPalette.HighlightedText, "#ffffff"), (QPalette.ToolTipBase, "#16263c"),
                        (QPalette.ToolTipText, TEKST), (QPalette.PlaceholderText, TEKST_2),
                        (QPalette.Link, TEAL_SVIJETLA), (QPalette.BrightText, "#ffffff")):
        pal.setColor(uloga, QColor(boja))
    for uloga in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, uloga, QColor(232, 240, 248, 110))
    app.setPalette(pal)


def mpl_stil():
    import matplotlib as mpl
    mpl.rcParams.update({
        "font.family": ["Segoe UI", "DejaVu Sans"],
        "font.size": 9,
        "text.color": TEKST,
        "axes.facecolor": (0, 0, 0, 0),
        "axes.edgecolor": (1, 1, 1, 0.28),
        "axes.labelcolor": "#d5dee8",
        "axes.titleweight": "bold",
        "axes.titlesize": 10.5,
        "axes.titlecolor": TEKST,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": "#c3cfdc",
        "ytick.color": "#c3cfdc",
        "grid.color": (1, 1, 1, 0.12),
        "figure.facecolor": (0, 0, 0, 0),
        "savefig.facecolor": "#13233a",
        "legend.frameon": False,
        "legend.fontsize": 8.5,
        "legend.labelcolor": "#e3eaf2",
    })


def prozirno_platno(platno: QWidget):
    """matplotlib platno bez bijele podloge: ispod se vidi staklo."""
    platno.setAttribute(Qt.WA_OpaquePaintEvent, False)
    platno.setAttribute(Qt.WA_TranslucentBackground, True)
    platno.setAutoFillBackground(False)
    pal = platno.palette()
    pal.setColor(QPalette.Window, QColor(0, 0, 0, 0))
    pal.setColor(platno.backgroundRole(), QColor(0, 0, 0, 0))
    platno.setPalette(pal)


def alatna_traka(traka: QWidget):
    """Alatna traka matplotliba: bijele ikone u malim okruglim staklenim gumbima."""
    traka.setObjectName("grafAlati")
    pal = traka.palette()
    pal.setColor(traka.backgroundRole(), QColor("#13233a"))
    traka.setPalette(pal)
    traka.setIconSize(QSize(16, 16))


QSS = f"""
QWidget {{ font-family: {FONT}; font-size: 10pt; color: {TEKST}; }}
QMainWindow {{ background: #0b1d33; }}
QStackedWidget, QTabWidget > QWidget {{ background: transparent; }}

QFrame#bocna, QFrame#panel, QFrame#sazetak, QFrame#statusPilula, QFrame#segmentKapsula {{ background: transparent; border: none; }}
QLabel#logo {{ color: {TEAL_SVIJETLA}; font-family: {FONT_NASLOV}; font-size: 22pt; font-weight: 800; letter-spacing: 2px; }}
QLabel#logo2 {{ color: {TEKST}; font-family: {FONT_NASLOV}; font-size: 15pt; font-weight: 300; letter-spacing: 1px; }}
QLabel#bocnaPodnaslov {{ color: {TEKST_2}; font-size: 8.5pt; }}
QLabel#bocnaInfo {{ color: {TEKST_2}; font-size: 8.5pt; }}
QLabel#bocnaInfoNaslov {{ color: {TEKST}; font-size: 8.5pt; font-weight: 700; letter-spacing: 1px; }}
QPushButton#nav {{ text-align: left; padding: 9px 12px; border-radius: 12px; background: transparent;
                   border: 1px solid transparent; color: #d9e2ec; font-weight: 600; font-size: 10.5pt; }}
QPushButton#nav:hover {{ background: rgba(255,255,255,0.08); color: #ffffff; }}
QPushButton#nav:checked {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(255,255,255,0.26), stop:1 rgba(255,255,255,0.14));
                           border: 1px solid rgba(255,255,255,0.34); color: #ffffff; }}

QLabel#naslovEkrana {{ font-family: {FONT_NASLOV}; font-size: 26px; font-weight: 700; color: #ffffff; }}
QLabel#podnaslov {{ color: {TEKST_2}; font-size: 9.5pt; }}
QLabel#oznakaPodataka {{ color: #ffc799; background: rgba(255,138,61,0.12); border: 1px solid rgba(255,159,67,0.85);
                         border-radius: 13px; padding: 4px 12px; font-size: 8.5pt; font-weight: 600; }}
QLabel#statusTekst {{ color: #dfe7f0; font-size: 9pt; }}

QComboBox#scenarij {{ background: rgba(255,255,255,0.12); color: {TEKST}; border: 1px solid rgba(255,255,255,0.28);
                      border-radius: 16px; padding: 6px 30px 6px 14px; min-width: 170px; font-weight: 600; }}
QComboBox#scenarij:hover {{ background: rgba(255,255,255,0.18); border-color: rgba(255,255,255,0.42); }}
QComboBox#scenarij:disabled {{ color: rgba(232,240,248,0.45); }}
QComboBox#scenarij::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 26px; border: none; }}
QComboBox#scenarij::down-arrow {{ image: url({stil.STRELICA}); width: 12px; height: 8px; }}
QListView#scenarijPopis {{ background: #16263c; color: {TEKST}; border: 1px solid rgba(255,255,255,0.25); outline: 0;
                           padding: 4px; font-weight: 600; }}
QListView#scenarijPopis::item {{ color: {TEKST}; background: transparent; padding: 8px 12px; border-radius: 8px; }}
QListView#scenarijPopis::item:hover {{ background: rgba(94,230,211,0.18); }}
QListView#scenarijPopis::item:selected {{ background: {TEAL_SVIJETLA}; color: #062a26; }}

QPushButton {{ background: rgba(255,255,255,0.12); color: {TEKST}; border: 1px solid rgba(255,255,255,0.28);
               border-radius: 16px; padding: 7px 16px; font-weight: 600; }}
QPushButton:hover {{ background: rgba(255,255,255,0.20); border-color: rgba(255,255,255,0.45); }}
QPushButton:pressed {{ background: rgba(255,255,255,0.08); }}
QPushButton:disabled {{ color: rgba(232,240,248,0.42); border-color: rgba(255,255,255,0.12); background: rgba(255,255,255,0.05); }}
QPushButton#glavni {{ color: #052a25; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #3fe0cb, stop:1 #14a593);
                      border: 1px solid rgba(170,255,240,0.65); }}
QPushButton#glavni:hover {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #62ecd9, stop:1 #1bbba7); }}
QPushButton#glavni:disabled {{ color: rgba(232,240,248,0.45); background: rgba(63,224,203,0.14); border-color: rgba(63,224,203,0.25); }}
QPushButton#veza {{ background: transparent; border: none; color: {TEAL_SVIJETLA}; font-weight: 700; text-align: left; }}

QLabel#naslovPanela {{ font-size: 11pt; font-weight: 700; color: {TEKST}; border-left: 3px solid {NARANCASTA}; padding-left: 8px; }}
QLabel#sitno {{ color: {TEKST_2}; font-size: 8.5pt; }}

QTableWidget, QTreeWidget, QTextBrowser {{ background: transparent; border: none; gridline-color: rgba(255,255,255,0.0);
        color: {TEKST}; alternate-background-color: rgba(255,255,255,0.045);
        selection-background-color: rgba(94,230,211,0.24); selection-color: #ffffff; outline: 0; }}
QTreeView::item:selected, QTableView::item:selected {{ background: rgba(94,230,211,0.24); }}
QTreeView::item:hover, QTableView::item:hover {{ background: rgba(255,255,255,0.06); }}
QTreeView::branch {{ background: transparent; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {TEKST_2}; border: none; border-bottom: 1px solid rgba(255,255,255,0.16);
                        padding: 5px 6px; font-weight: 600; }}
QTableCornerButton::section {{ background: transparent; border: none; }}
QCheckBox {{ color: {TEKST}; spacing: 6px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 5px; border: 1px solid rgba(255,255,255,0.4);
                        background: rgba(255,255,255,0.08); }}
QCheckBox::indicator:checked {{ background: #3fe0cb; border-color: #9ff5e9; }}

QToolBar#grafAlati {{ background: transparent; border: none; spacing: 4px; }}
QToolBar#grafAlati QToolButton {{ background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.22);
                                  border-radius: 14px; padding: 4px; margin: 1px; }}
QToolBar#grafAlati QToolButton:hover {{ background: rgba(255,255,255,0.20); }}
QToolBar#grafAlati QToolButton:checked {{ background: rgba(94,230,211,0.32); border-color: rgba(160,255,240,0.6); }}
QToolBar#grafAlati QLabel {{ color: {TEKST_2}; font-size: 8.5pt; }}

QStatusBar {{ background: transparent; color: {TEKST_2}; }}
QToolTip {{ background: #16263c; color: {TEKST}; border: 1px solid rgba(255,255,255,0.3); padding: 5px; border-radius: 6px; }}
QSplitter::handle {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{ background: rgba(255,255,255,0.22); border-radius: 4px; min-height: 30px; min-width: 30px; }}
QScrollBar::handle:hover {{ background: rgba(94,230,211,0.6); }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QMessageBox, QDialog {{ background: #13233a; }}
QMessageBox QLabel {{ color: {TEKST}; }}
"""


# ------------------------------------------------------------------ ikone bočne trake
def ikona(naziv: str, boja: str = "#e6edf5") -> QIcon:
    """Jednostavne linijske ikone (20 × 20), nacrtane u kodu – bez vanjskih datoteka."""
    dpr = 2
    pm = QPixmap(20 * dpr, 20 * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(boja), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    if naziv == "komponente":
        for x, y in ((3, 3), (11, 3), (3, 11), (11, 11)):
            p.drawRoundedRect(QRectF(x, y, 6, 6), 1.8, 1.8)
    elif naziv == "signali":
        put = QPainterPath(QPointF(2, 10))
        for i, (x, y) in enumerate(((5, 10), (7, 4), (9, 16), (11, 7), (13, 12), (15, 10), (18, 10))):
            put.lineTo(x, y)
        p.drawPath(put)
    elif naziv == "prognoza":
        put = QPainterPath(QPointF(2.5, 15))
        put.lineTo(7, 10.5)
        put.lineTo(10.5, 13)
        put.lineTo(17, 5.5)
        p.drawPath(put)
        p.drawLine(QPointF(13, 5.5), QPointF(17, 5.5))
        p.drawLine(QPointF(17, 5.5), QPointF(17, 9.5))
    elif naziv == "izvori":
        p.drawRoundedRect(QRectF(8, 2.5, 4, 10.5), 2, 2)
        p.drawEllipse(QPointF(10, 15), 3.2, 3.2)
        p.drawLine(QPointF(14, 5), QPointF(16, 5))
        p.drawLine(QPointF(14, 8), QPointF(16, 8))
    elif naziv == "uvoz":
        p.drawRoundedRect(QRectF(4, 2.5, 12, 15), 2, 2)
        for y in (7, 10, 13):
            p.drawLine(QPointF(7, y), QPointF(13, y))
    elif naziv == "povijest":
        p.drawEllipse(QPointF(10, 10), 7, 7)
        p.drawLine(QPointF(10, 10), QPointF(10, 6))
        p.drawLine(QPointF(10, 10), QPointF(13, 11.5))
    p.end()
    return QIcon(pm)


# ------------------------------------------------------------------ mjerač sada → prognoza
class Mjerac(QWidget):
    """Tanka traka: trenutni Lkor (puno), prognoza do kraja godine (svjetlije) i oznaka praga."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(16)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._v = (None, None, None, "#aab6c4")

    def postavi(self, sada, kraj, prag, boja: str):
        self._v = (sada, kraj, prag, boja)
        self.setVisible(sada is not None and prag is not None)
        self.update()

    def paintEvent(self, _):
        sada, kraj, prag, boja = self._v
        if sada is None or prag is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        maks = max(prag * 1.25, (kraj or 0) * 1.05, sada * 1.05, 1e-9)
        w = self.width() - 2
        traka = QRectF(1, 5, w, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 34))
        p.drawRoundedRect(traka, 3, 3)
        c = QColor(boja)
        if kraj is not None and kraj > sada:
            c2 = QColor(c)
            c2.setAlpha(90)
            p.setBrush(c2)
            p.drawRoundedRect(QRectF(1, 5, w * min(kraj, maks) / maks, 6), 3, 3)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(1, 5, max(6.0, w * min(sada, maks) / maks), 6), 3, 3)
        x = 1 + w * prag / maks
        p.setPen(QPen(QColor("#ff8f8f"), 2))
        p.drawLine(QPointF(x, 1), QPointF(x, 15))
        p.end()
