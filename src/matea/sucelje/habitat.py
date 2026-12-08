"""Prikaz habitata (vizuali/habitat_M01_M04.png iz paketa) s klikabilnim statusima M01–M04.

Slika se čita iz nastavnikovog paketa i ne kopira se u aplikaciju. Na točke
koje na slici označavaju komponente crta se oznaka statusa; boja uvijek ima i
tekst (E-NF03). Klik na oznaku bira komponentu.
"""
from __future__ import annotations

from pathlib import Path

import math

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

# Točke komponenata na izvornoj slici 1672 × 941 px i pomak oznake od točke.
SIDRA = {
    "M01": ((508, 563), (26, -84)),
    "M02": ((632, 378), (-1, 22)),
    "M03": ((1178, 598), (-1, 14)),
    "M04": ((1146, 298), (26, 34)),
}
IZVORNA_VELICINA = (1672, 941)


class HabitatWidget(QWidget):
    odabrana = Signal(str)

    def __init__(self, parent=None, staklo: bool = False):
        super().__init__(parent)
        self.staklo = staklo                 # tema staklo: zaobljeni okvir, blaga vinjeta, bez tamne podloge
        self.slika: QPixmap | None = None
        self.oznake: dict[str, tuple[str, str, str]] = {}   # kid -> (boja, naslov, podnaslov)
        self.odabrana_kid: str | None = None
        self._pogoci: dict[str, QRectF] = {}
        self._lebdi: str | None = None
        self.setMouseTracking(True)
        self._sat = QElapsedTimer()
        self._sat.start()
        self._takt = QTimer(self)
        self._takt.setInterval(33)            # ~30 fps, samo dok je prozor vidljiv
        self._takt.timeout.connect(self.update)
        self.setMinimumSize(560, 320)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def postavi_sliku(self, putanja: Path | None):
        self.slika = QPixmap(str(putanja)) if putanja and Path(putanja).is_file() else None
        if self.slika is not None and self.slika.isNull():
            self.slika = None
        self.update()

    def postavi_oznake(self, oznake: dict[str, tuple[str, str, str]]):
        self.oznake = oznake
        self.update()

    def postavi_odabranu(self, kid: str | None):
        self.odabrana_kid = kid
        self.update()

    def showEvent(self, e):
        self._takt.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self._takt.stop()
        super().hideEvent(e)

    # -------------------------------------------------------------- crtanje
    def _okvir_slike(self) -> QRectF:
        sw, sh = IZVORNA_VELICINA
        if self.slika is not None:
            sw, sh = self.slika.width(), self.slika.height()
        m = min(self.width() / sw, self.height() / sh)
        w, h = sw * m, sh * m
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        if not self.staklo:
            p.fillRect(self.rect(), QColor("#0b1626"))
        okvir = self._okvir_slike()
        put = QPainterPath()
        radijus = 16 if self.staklo else 12
        put.addRoundedRect(okvir, radijus, radijus)
        p.setClipPath(put)
        if self.slika is not None:
            p.drawPixmap(okvir, self.slika, QRectF(self.slika.rect()))
            if self.staklo:
                # blago zatamnjenje rubova (vinjeta) da slika „sjedne” u staklo
                v = QRadialGradient(okvir.center(), max(okvir.width(), okvir.height()) * 0.72)
                v.setColorAt(0.55, QColor(5, 12, 24, 0))
                v.setColorAt(1.0, QColor(5, 12, 24, 120))
                p.fillRect(okvir, v)
        else:
            p.setPen(QColor("#8fa3bb"))
            p.setFont(QFont("Segoe UI", 12))
            p.drawText(okvir, Qt.AlignCenter,
                       "Slika habitata nije pronađena.\nOdaberite mapu paketa MATEA_STUDENTI_v1_0 (vizuali/habitat_M01_M04.png).")
        p.setClipping(False)
        if self.staklo:
            p.setPen(QPen(QColor(255, 255, 255, 70), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(okvir.adjusted(0.5, 0.5, -0.5, -0.5), radijus, radijus)

        mjerilo = okvir.width() / IZVORNA_VELICINA[0]
        self._pogoci.clear()
        for kid, ((x, y), (dx, dy)) in SIDRA.items():
            if kid not in self.oznake:
                continue
            boja, naslov, podnaslov = self.oznake[kid]
            c = QColor(boja)
            tocka = QPointF(okvir.left() + x * mjerilo, okvir.top() + y * mjerilo)
            odabrana = kid == self.odabrana_kid
            lebdi = kid == self._lebdi

            # točka s "aureolom"
            r = max(7.0, 13 * mjerilo)
            halo = QColor(c)
            halo.setAlpha(90)
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            puls = 0.5 + 0.5 * math.sin(self._sat.elapsed() / 1000 * 2 * math.pi * 0.8)
            faktor = (1.8 + 0.6 * puls) if odabrana else (1.9 if lebdi else 1.6)
            if odabrana:
                halo.setAlpha(int(60 + 70 * (1 - puls)))
                p.setBrush(halo)
            p.drawEllipse(tocka, r * faktor, r * faktor)
            p.setBrush(c)
            p.setPen(QPen(QColor("white"), max(2.0, 3 * mjerilo)))
            p.drawEllipse(tocka, r, r)

            # oznaka statusa
            sirina, visina = 350 * mjerilo, 62 * mjerilo
            rect = QRectF(tocka.x() + dx * mjerilo, tocka.y() + dy * mjerilo, sirina, visina)
            if dx < 0:
                rect.moveRight(tocka.x() - 22 * mjerilo)
            p.setPen(QPen(c, max(1.5, 2.5 * mjerilo)))
            p.drawLine(tocka, QPointF(rect.left() if dx > 0 else rect.right(), rect.center().y()))
            pozadina = QColor(255, 255, 255, 245 if (odabrana or lebdi) else 225)
            p.setBrush(pozadina)
            p.setPen(QPen(QColor("white") if not odabrana else QColor("#0f2742"), 3 if odabrana else 1))
            p.drawRoundedRect(rect, 9 * mjerilo, 9 * mjerilo)
            traka = QRectF(rect.left(), rect.top(), 10 * mjerilo, rect.height())
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            tp = QPainterPath()
            tp.addRoundedRect(traka, 5 * mjerilo, 5 * mjerilo)
            p.drawPath(tp)

            f1 = QFont("Segoe UI")
            f1.setPixelSize(max(9, int(19 * mjerilo)))
            f1.setBold(True)
            p.setFont(f1)
            p.setPen(QColor("#0f2742"))
            tekst_rect = rect.adjusted(18 * mjerilo, 5 * mjerilo, -8 * mjerilo, -visina / 2)
            p.drawText(tekst_rect, Qt.AlignLeft | Qt.AlignVCenter, kid)
            sirina_kid = p.fontMetrics().horizontalAdvance(kid + "  ")
            p.setPen(c)
            # dugi status (npr. „PREGLED DO OŽUJKA 2034.”) smanji da stane u oznaku umjesto da se odreže
            mjesto = tekst_rect.width() - sirina_kid
            while f1.pixelSize() > 8 and p.fontMetrics().horizontalAdvance(naslov) > mjesto:
                f1.setPixelSize(f1.pixelSize() - 1)
                p.setFont(f1)
            p.drawText(tekst_rect.adjusted(sirina_kid, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, naslov)
            f2 = QFont("Segoe UI")
            f2.setPixelSize(max(8, int(15 * mjerilo)))
            p.setFont(f2)
            p.setPen(QColor("#334155"))
            p.drawText(rect.adjusted(18 * mjerilo, visina / 2, -8 * mjerilo, -5 * mjerilo),
                       Qt.AlignLeft | Qt.AlignVCenter, podnaslov)
            self._pogoci[kid] = rect.united(QRectF(tocka.x() - r * 2, tocka.y() - r * 2, r * 4, r * 4))
        p.end()

    # -------------------------------------------------------------- miš
    def _kid_na(self, pos) -> str | None:
        for kid, rect in self._pogoci.items():
            if rect.contains(QPointF(pos)):
                return kid
        return None

    def mouseMoveEvent(self, e):
        kid = self._kid_na(e.position())
        if kid != self._lebdi:
            self._lebdi = kid
            self.setCursor(Qt.PointingHandCursor if kid else Qt.ArrowCursor)
            self.update()

    def leaveEvent(self, _):
        self._lebdi = None
        self.update()

    def mousePressEvent(self, e):
        kid = self._kid_na(e.position())
        if kid:
            self.odabrana.emit(kid)
