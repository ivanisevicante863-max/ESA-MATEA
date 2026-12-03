"""Vizualni stil aplikacije (boje prema nastavnikovom oglednom nadzornom prikazu)."""

NAVY = "#0f2742"
NAVY_2 = "#16365a"
TEAL = "#12a596"
NARANCASTA = "#f07c1e"
POZADINA = "#eef2f6"
KARTICA = "#ffffff"
RUB = "#d6dde6"
TEKST = "#13263d"
TEKST_2 = "#5b6b7f"

from pathlib import Path as _Path

STRELICA = (_Path(__file__).parent / "strelica.svg").as_posix()

BOJA_PRIHVACEN = "#2e7d32"
BOJA_ISKLJUCEN = "#b45309"
BOJA_IZDVOJEN = "#c62828"

QSS = f"""
QMainWindow {{ background: {POZADINA}; }}
QWidget#korijen {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #e8f1f8, stop:0.5 #eef2f6, stop:1 #f3efe9); }}
QTabWidget > QWidget, QStackedWidget#qt_tabwidget_stackedwidget {{ background: transparent; }}
QFrame#sazetak {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {NAVY}, stop:0.6 #17456e, stop:1 {TEAL});
                  border-radius: 12px; }}
QLabel#sazetakNaslov {{ color: white; }}
QWidget {{ font-family: 'Segoe UI', 'Helvetica Neue', Arial; font-size: 10pt; color: {TEKST}; }}

QFrame#zaglavlje {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {NAVY}, stop:1 {NAVY_2});
                    border-bottom: 3px solid {TEAL}; }}
QLabel#logo {{ color: {TEAL}; font-size: 20pt; font-weight: 800; letter-spacing: 2px; }}
QLabel#logo2 {{ color: white; font-size: 20pt; font-weight: 300; letter-spacing: 2px; }}
QLabel#podnaslov {{ color: #c9d6e6; font-size: 9.5pt; }}
QLabel#oznakaPodataka {{ color: #ffd7b0; background: rgba(240,124,30,0.18); border: 1px solid {NARANCASTA};
                         border-radius: 4px; padding: 2px 8px; font-size: 8.5pt; font-weight: 600; }}
QLabel#profil {{ color: #c9d6e6; font-size: 9pt; }}
QFrame#zaglavlje QLabel#oznakaScen {{ color: #c9d6e6; font-size: 9pt; }}
QComboBox#scenarij {{ background: #1d3f66; color: white; border: 1px solid #3c5b80;
                      border-radius: 6px; padding: 5px 30px 5px 12px; min-width: 230px; font-weight: 600; }}
QComboBox#scenarij:hover {{ border-color: {TEAL}; background: #23497a; }}
QComboBox#scenarij:on {{ border-color: {TEAL}; border-bottom-left-radius: 0; border-bottom-right-radius: 0; }}
QComboBox#scenarij::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 26px;
                                 border: none; border-left: 1px solid #3c5b80; }}
QComboBox#scenarij::down-arrow {{ image: url({STRELICA}); width: 12px; height: 8px; }}
QListView#scenarijPopis {{ background: white; color: {TEKST}; border: 1px solid {TEAL}; outline: 0;
                           padding: 4px; font-weight: 600; }}
QListView#scenarijPopis::item {{ color: {TEKST}; background: white; padding: 8px 12px; border-radius: 5px; }}
QListView#scenarijPopis::item:hover {{ background: #e3f6f3; color: {NAVY}; }}
QListView#scenarijPopis::item:selected {{ background: {TEAL}; color: white; }}
QFrame#zaglavlje QPushButton {{ background: rgba(255,255,255,0.08); color: white; border: 1px solid #3c5b80;
                                 border-radius: 6px; padding: 6px 14px; font-weight: 600; }}
QFrame#zaglavlje QPushButton:hover {{ background: rgba(18,165,150,0.35); border-color: {TEAL}; }}
QFrame#zaglavlje QPushButton#glavni {{ background: {TEAL}; border-color: {TEAL}; }}
QFrame#zaglavlje QPushButton#glavni:hover {{ background: #18bfae; }}
QFrame#zaglavlje QPushButton:disabled {{ color: #7f93ab; border-color: #2a4566; background: transparent; }}

QTabWidget::pane {{ border: none; background: {POZADINA}; }}
QFrame#trakaKartica {{ background: {NAVY}; border-bottom: 1px solid #0a1c30; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ background: {NAVY}; color: #aebfd3; padding: 9px 20px; border: none; font-weight: 600; }}
QTabBar::tab:selected {{ color: white; border-bottom: 3px solid {NARANCASTA};
                          background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {NAVY}, stop:1 #1d4a73); }}
QTabBar::tab:hover {{ color: white; }}

QFrame.panel, QFrame#panel {{ background: {KARTICA}; border: 1px solid {RUB}; border-top: 3px solid {TEAL}; border-radius: 12px; }}
QLabel.naslovPanela, QLabel#naslovPanela {{ font-size: 11pt; font-weight: 800; color: {NAVY};
                                             border-left: 4px solid {NARANCASTA}; padding-left: 8px; }}
QLabel#sitno {{ color: {TEKST_2}; font-size: 8.5pt; }}

QPushButton#segment {{ background: white; border: 1px solid {RUB}; padding: 6px 16px; font-weight: 700; color: {NAVY}; }}
QPushButton#segment:checked {{ background: {NAVY}; color: white; border-color: {NAVY}; }}
QPushButton#segment:hover:!checked {{ border-color: {TEAL}; }}
QPushButton#veza {{ background: transparent; border: none; color: {TEAL}; font-weight: 700; text-align: left; }}
QPushButton#veza:hover {{ text-decoration: underline; }}

QTableWidget, QTreeWidget, QTextBrowser {{ background: white; border: 1px solid {RUB}; border-radius: 8px;
                                         gridline-color: #edf0f4; selection-background-color: #d7f2ef;
                                         selection-color: {TEKST}; alternate-background-color: #f7f9fb; }}
QHeaderView::section {{ background: #f1f4f8; color: {TEKST_2}; border: none; border-bottom: 1px solid {RUB};
                        padding: 5px 6px; font-weight: 600; }}
QStatusBar {{ background: {NAVY}; color: #c9d6e6; }}
QStatusBar QLabel {{ color: #c9d6e6; }}
QToolTip {{ background: {NAVY}; color: white; border: 1px solid {TEAL}; padding: 4px; }}
QSplitter::handle {{ background: {POZADINA}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{ background: #c3cdd8; border-radius: 4px; min-height: 30px; min-width: 30px; }}
QScrollBar::handle:hover {{ background: {TEAL}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QPushButton {{ border-radius: 6px; }}
QPushButton:pressed {{ padding-top: 7px; }}
KarticaKomponente:hover {{ background: #f7fbfd; }}
"""


def mpl_stil():
    import matplotlib as mpl
    mpl.rcParams.update({
        "font.family": ["Segoe UI", "DejaVu Sans"],
        "font.size": 9,
        "axes.edgecolor": "#9aa8b8",
        "axes.labelcolor": TEKST,
        "axes.titleweight": "bold",
        "axes.titlesize": 10.5,
        "axes.titlecolor": NAVY,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": TEKST_2,
        "ytick.color": TEKST_2,
        "grid.color": "#e3e8ee",
        "figure.facecolor": "white",
        "legend.frameon": False,
        "legend.fontsize": 8.5,
    })
