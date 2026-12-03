@echo off
rem MATEA v0.1.0 - pokretanje na Windowsima (dvoklik ili: pokreni.bat [mapa_paketa])
rem Virtualno okruzenje je u %USERPROFILE%\venvs\matea, IZVAN OneDrivea.
setlocal
cd /d "%~dp0"
set "VENV=%USERPROFILE%\venvs\matea"

if not exist "%VENV%\Scripts\python.exe" (
    echo Prvo pokretanje: stvaram okruzenje u %VENV% ...
    if defined MATEA_PYTHON (
        "%MATEA_PYTHON%" -m venv "%VENV%" || goto :greska
    ) else (
        py -3.12 -m venv "%VENV%" || goto :greska
    )
    "%VENV%\Scripts\python.exe" -m pip install -r requirements-lock.txt || goto :greska
)

set "PYTHONPATH=%~dp0src"
"%VENV%\Scripts\python.exe" -m matea %*
exit /b %errorlevel%

:greska
echo.
echo GRESKA: okruzenje nije postavljeno. Instalirajte Python 3.12 (python.org ili
echo "winget install Python.Python.3.12") pa ponovno pokrenite pokreni.bat.
echo Vidi PROCITAJ_ME.md, poglavlje "Pokretanje (Windows)".
pause
exit /b 1
