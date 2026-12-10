#!/bin/bash
# MATEA - pokretanje na macOS-u (dvoklik u Finderu ili: ./pokreni.command [mapa_paketa])
# Virtualno okruzenje je u ~/venvs/matea, IZVAN iCloud Desktopa (iCloud skriva datoteke u venvu i Qt se rusi).
cd "$(dirname "$0")" || exit 1
VENV="$HOME/venvs/matea"

greska() {
    echo
    echo "GRESKA: okruzenje nije postavljeno. Instalirajte Python 3.12+ (python.org ili 'brew install python@3.12')"
    echo "pa ponovno pokrenite pokreni.command. Vidi PROCITAJ_ME.md, poglavlje \"Pokretanje (macOS)\"."
    read -r -p "Pritisnite Enter za izlaz..."
    exit 1
}

if [ ! -x "$VENV/bin/python" ]; then
    echo "Prvo pokretanje: stvaram okruzenje u $VENV ..."
    if [ -n "$MATEA_PYTHON" ]; then PY="$MATEA_PYTHON"
    elif command -v python3.12 >/dev/null 2>&1; then PY=python3.12
    else PY=python3
    fi
    "$PY" -m venv "$VENV" || greska
    "$VENV/bin/python" -m pip install -r requirements-lock.txt || greska
elif ! "$VENV/bin/python" -c "import PySide6, matplotlib" >/dev/null 2>&1; then
    echo "Nedostaju paketi, instaliram ..."
    "$VENV/bin/python" -m pip install -r requirements-lock.txt || greska
fi

export PYTHONPATH="$PWD/src"
exec "$VENV/bin/python" -m matea "$@"
