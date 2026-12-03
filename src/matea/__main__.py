"""Pokretanje: python -m matea [mapa_paketa]"""
import sys
from pathlib import Path


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from .konfiguracija import ucitaj_profil
    from .sucelje.glavni_prozor import GlavniProzor

    app = QApplication(sys.argv)
    # Isti svijetli izgled na Windowsima i macOS-u: u tamnoj temi Windowsa 11
    # tamnozelene/smeđe oznake stanja bile bi slabo čitljive (E-NF03).
    app.setStyle("Fusion")
    try:
        from PySide6.QtCore import Qt
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except AttributeError:      # Qt < 6.8
        pass
    prozor = GlavniProzor(ucitaj_profil())
    prozor.show()
    if len(sys.argv) > 1:
        prozor.ucitaj(Path(sys.argv[1]))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
