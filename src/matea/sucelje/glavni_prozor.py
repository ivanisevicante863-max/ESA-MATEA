"""Glavni prozor: odabir mape paketa, popis pregleda, izvješće o uvozu i
prikaz ultrazvučnog signala s prozorom odjeka.

Sučelje ne provjerava podatke samo: sve dobiva od uvoz_paketa (poglavlje 5).
"""
from __future__ import annotations

from pathlib import Path

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QBrush, QColor
from PySide6.QtWidgets import (
    QFileDialog, QHeaderView, QLabel, QMainWindow, QMessageBox, QPlainTextEdit,
    QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ..konfiguracija import Profil
from ..model import IzvjesceUvoza, Pregled, Stanje
from ..provjera import postavke_komponente
from ..uvoz_paketa import NemaPravaUvoza, NeispravanPaket, uvezi_paket

# Boja je samo dodatak; stanje se uvijek piše i tekstom (E-NF03).
BOJE_STANJA = {
    Stanje.PRIHVACEN: QColor("#1b5e20"),
    Stanje.ISKLJUCEN: QColor("#8a4b00"),
    Stanje.IZDVOJEN: QColor("#b71c1c"),
}


def _fmt(v) -> str:
    if v is None:
        return "NEDOSTAJE (null)"
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def _ravnaj(podaci: dict, prefiks: str = "") -> list[tuple[str, str]]:
    retci = []
    for k, v in podaci.items():
        if isinstance(v, dict):
            retci.extend(_ravnaj(v, f"{prefiks}{k}."))
        else:
            retci.append((f"{prefiks}{k}", _fmt(v)))
    return retci


class GlavniProzor(QMainWindow):
    def __init__(self, profil: Profil, pocetna_mapa: Path | None = None):
        super().__init__()
        self.profil = profil
        self.izvjesce: IzvjesceUvoza | None = None
        if pocetna_mapa is None:
            # macOS: ~/Desktop/proging; ako ne postoji (npr. Windows), kreće se iz osobne mape
            pocetna_mapa = Path.home() / "Desktop" / "proging"
            if not pocetna_mapa.is_dir():
                pocetna_mapa = Path.home()
        self.pocetna_mapa = pocetna_mapa
        self.setWindowTitle(f"MATEA – uvoz paketa i prikaz signala   [profil: {profil.naziv}]")
        self.resize(1300, 820)

        akcija = QAction("Odaberi mapu paketa…", self)
        akcija.triggered.connect(self.odaberi_mapu)
        alati = self.addToolBar("Uvoz")
        alati.addAction(akcija)

        # Lijevo: pregledi i izvješće
        self.stablo = QTreeWidget()
        self.stablo.setHeaderLabels(["Pregled", "Datum", "Stanje"])
        self.stablo.header().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.stablo.currentItemChanged.connect(self._odabran_pregled)
        self.izvjesce_tekst = QPlainTextEdit(readOnly=True)
        lijevo = QTabWidget()
        lijevo.addTab(self.stablo, "Pregledi")
        lijevo.addTab(self.izvjesce_tekst, "Izvješće o uvozu")

        # Desno: graf, stanje i metapodaci
        self.slika = Figure(figsize=(8, 4), layout="constrained")
        self.platno = FigureCanvasQTAgg(self.slika)
        self.os = self.slika.add_subplot(111)
        self.stanje_oznaka = QLabel("Odaberite mapu paketa (MATEA_STUDENTI_v1_0).")
        self.stanje_oznaka.setWordWrap(True)
        self.stanje_oznaka.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.tablica = QTableWidget(0, 2)
        self.tablica.setHorizontalHeaderLabels(["Polje", "Vrijednost"])
        self.tablica.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tablica.horizontalHeader().setStretchLastSection(True)
        self.tablica.verticalHeader().setVisible(False)
        self.tablica.setEditTriggers(QTableWidget.NoEditTriggers)

        desno = QWidget()
        raspored = QVBoxLayout(desno)
        raspored.addWidget(NavigationToolbar2QT(self.platno, self))
        raspored.addWidget(self.platno, stretch=3)
        raspored.addWidget(self.stanje_oznaka)
        raspored.addWidget(self.tablica, stretch=2)

        dijelilo = QSplitter()
        dijelilo.addWidget(lijevo)
        dijelilo.addWidget(desno)
        dijelilo.setSizes([420, 880])
        self.setCentralWidget(dijelilo)
        self._prazan_graf()

    # ------------------------------------------------------------------ uvoz
    def odaberi_mapu(self):
        mapa = QFileDialog.getExistingDirectory(self, "Odaberi mapu paketa MATEA", str(self.pocetna_mapa))
        if mapa:
            self.ucitaj(Path(mapa))

    def ucitaj(self, mapa: Path):
        try:
            self.izvjesce = uvezi_paket(mapa, self.profil)
        except NemaPravaUvoza as e:
            QMessageBox.warning(self, "Uvoz nije dopušten", str(e))
            return
        except NeispravanPaket as e:
            QMessageBox.critical(self, "Neispravna mapa", str(e))
            return
        self.pocetna_mapa = mapa
        self._popuni_stablo()
        self._popuni_izvjesce()
        self.statusBar().showMessage(f"{mapa.name}: {self.izvjesce.sazetak()}")

    def _popuni_stablo(self):
        iz = self.izvjesce
        self.stablo.clear()
        prvi = None
        for k in iz.pravila.get("komponente", []):
            kid = k["komponenta_id"]
            pregledi = [p for p in iz.povijest if p.komponenta_id == kid]
            n_ok = sum(1 for p in pregledi if p.stanje == Stanje.PRIHVACEN)
            cvor = QTreeWidgetItem([f"{kid} – {k.get('naziv', '')}", "", f"{len(pregledi)} pregleda, {n_ok} valjanih"])
            self.stablo.addTopLevelItem(cvor)
            for p in pregledi:
                stavka = self._stavka_pregleda(p)
                cvor.addChild(stavka)
                prvi = prvi or stavka
        ref = QTreeWidgetItem(["Reference", "", f"{len(iz.reference)} para"])
        self.stablo.addTopLevelItem(ref)
        for p in iz.reference:
            ref.addChild(self._stavka_pregleda(p))
        izd = QTreeWidgetItem(["Izdvojeno (nije uvezeno)", "", f"{len(iz.izdvojeni)}"])
        self.stablo.addTopLevelItem(izd)
        for d in iz.izdvojeni:
            s = QTreeWidgetItem([d.putanja.name, "", f"IZDVOJEN – {d.nalaz.kod}"])
            s.setToolTip(2, d.nalaz.tekst())
            s.setForeground(2, QBrush(BOJE_STANJA[Stanje.IZDVOJEN]))
            izd.addChild(s)
        izd.setExpanded(bool(iz.izdvojeni))
        if prvi:
            prvi.parent().setExpanded(True)
            self.stablo.setCurrentItem(prvi)

    def _stavka_pregleda(self, p: Pregled) -> QTreeWidgetItem:
        tekst_stanja = p.stanje.value.upper() if p.nalaz is None else f"{p.stanje.value.upper()} – {p.nalaz.kod}"
        s = QTreeWidgetItem([p.pregled_id, str(p.podaci.get("datum_pregleda", "")), tekst_stanja])
        s.setData(0, Qt.UserRole, p)
        s.setForeground(2, QBrush(BOJE_STANJA[p.stanje]))
        if p.nalaz:
            s.setToolTip(2, p.nalaz.tekst())
        return s

    def _popuni_izvjesce(self):
        iz = self.izvjesce
        retci = [f"Mapa: {iz.mapa}", f"Pravila: verzija {iz.pravila.get('verzija_pravila')}, paket {iz.pravila.get('paket_id')}",
                 "", iz.sazetak(), ""]
        retci.append("ISKLJUČENI (vidljivi, ne ulaze u model):")
        retci += [f"  {p.pregled_id}: {p.nalaz.tekst()}" for p in iz.iskljuceni] or ["  nema"]
        retci.append("")
        retci.append("IZDVOJENI (nisu uvezeni):")
        retci += [f"  {d.putanja.relative_to(iz.mapa)}: {d.nalaz.tekst()}" for d in iz.izdvojeni] or ["  nema"]
        retci.append("")
        retci.append("Uparivanje JSON ↔ CSV: " + ("svaki JSON ima svoj CSV i svaki CSV svoj JSON."
                     if not any(d.nalaz.kod in ("NEDOSTAJE_CSV", "BEZ_JSON", "PUTANJA_CSV") for d in iz.izdvojeni)
                     else "postoje neupareni parovi – vidi IZDVOJENI."))
        self.izvjesce_tekst.setPlainText("\n".join(retci))

    # --------------------------------------------------------------- prikaz
    def _prazan_graf(self):
        self.os.clear()
        self.os.set_xlabel("vrijeme [µs]")
        self.os.set_ylabel("amplituda [V]")
        self.os.set_title("Nema odabranog pregleda")
        self.os.grid(True, alpha=0.3)
        self.platno.draw_idle()

    def _odabran_pregled(self, stavka, _prethodna=None):
        p = stavka.data(0, Qt.UserRole) if stavka else None
        if isinstance(p, Pregled):
            self.prikazi(p)

    def prikazi(self, p: Pregled):
        k = postavke_komponente(self.izvjesce.pravila, p.komponenta_id) or {}
        s = p.signal
        self.os.clear()
        self.os.plot(s.vrijeme_us, s.amplituda_V, lw=0.8, color="#1f4e8c", label="RF signal")
        prozor = k.get("prozor_odjeka_us")
        if prozor:
            self.os.axvspan(prozor[0], prozor[1], color="#f2a900", alpha=0.25,
                            label=f"prozor odjeka {prozor[0]}–{prozor[1]} µs")
        self.os.axhline(0, color="black", lw=0.5)
        self.os.set_xlabel("vrijeme [µs]")
        self.os.set_ylabel("amplituda [V]")
        self.os.set_title(f"{p.pregled_id}   ({k.get('materijal', '')}, {p.uloga})")
        self.os.grid(True, alpha=0.3)
        self.os.legend(loc="upper right")
        self.platno.draw_idle()

        if p.nalaz is None:
            tekst = f"Stanje: PRIHVAĆEN – par je ispravan i ulazi u model.  Točaka: {len(s)}."
        else:
            tekst = f"Stanje: {p.stanje.value.upper()} – {p.nalaz.tekst().rstrip('.')}.  Točaka: {len(s)}."
        tekst += f"\nJSON: {p.json_putanja.name}   CSV: {p.csv_putanja.name}   (sintetički nastavni signal)"
        self.stanje_oznaka.setText(tekst)
        self.stanje_oznaka.setStyleSheet(f"color: {BOJE_STANJA[p.stanje].name()}; font-weight: bold;")

        retci = _ravnaj(p.podaci)
        self.tablica.setRowCount(len(retci))
        for i, (polje, vrijednost) in enumerate(retci):
            self.tablica.setItem(i, 0, QTableWidgetItem(polje))
            self.tablica.setItem(i, 1, QTableWidgetItem(vrijednost))
