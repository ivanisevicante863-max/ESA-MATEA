"""Pokretanje: python -m matea [mapa_paketa]"""
import os
import sys
from pathlib import Path


def main() -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from .konfiguracija import NeispravnaKonfiguracija, Profil, ucitaj_profil
    from .sucelje.glavni_prozor import GlavniProzor

    app = QApplication(sys.argv)
    app.setApplicationName("MATEA analitika")
    # Isti svijetli izgled na Windowsima i macOS-u, neovisno o tamnoj temi sustava.
    app.setStyle("Fusion")
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except AttributeError:      # Qt < 6.8
        pass

    upozorenje = None
    try:
        profil = ucitaj_profil()
    except NeispravnaKonfiguracija as e:
        profil = Profil.VODITELJICA          # najmanje ovlasti dok se konfiguracija ne ispravi
        upozorenje = f"{e}\nAplikacija radi s profilom bez prava uvoza (Voditeljica)."

    prozor = GlavniProzor(profil, upozorenje=upozorenje)
    prozor.showMaximized()
    mapa = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MATEA_PAKET") or prozor.postavke.value("zadnja_mapa", "")
    if mapa and Path(mapa).is_dir() and profil.smije_uvoziti:
        prozor.ucitaj(Path(mapa))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
