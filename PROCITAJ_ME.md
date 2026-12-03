# MATEA – aplikacija (v0.1.0, prvi inkrement)

Prvi korak prototipa prema specifikaciji v0.5: **uvoz paketa, provjera parova JSON ↔ CSV i prikaz ultrazvučnog signala**.
Analiza signala (A, L, Lkor), model i prognoza dolaze u sljedećim inkrementima.

## Što radi
- Odabir mape paketa `MATEA_STUDENTI_v1_0` (paket se ne kopira i ne mijenja – E-NF02).
- Prije uvoza provjerava profil (E-F08): uvozi samo *Istraživač*. Profil se zadaje u `konfiguracija.json`.
- Učitava samo `podaci/povijest` (144 para) i `podaci/reference` (4 para) – E-F09.
- Svaki JSON mora imati svoj CSV (`signal_datoteka`), a svaki CSV svoj JSON. Neupareni se izdvajaju (`NEDOSTAJE_CSV`, `BEZ_JSON`).
- Provjera CSV-a (E-F10): zaglavlje, 2 broja po retku, konačni brojevi, vrijeme strogo raste, mreža 1 001 točka 0–40 µs. Pogreška navodi kod i broj retka.
- Provjere JSON-a prema tablici 6.4: *izdvojen* (ne ulazi u aplikaciju) ili *isključen* (vidljiv, ne ulazi u model), uvijek s kodom i tekstom.
- Prikaz signala (vrijeme [µs], amplituda [V]) s označenim prozorom odjeka komponente iz `pravila_analize.json`, stanje pregleda i tablica metapodataka.
- Kartica *Izvješće o uvozu*: broj parova, isključeni i izdvojeni s razlozima.

Na paketu v1.0: 144 + 4 para, 140 valjanih, 4 isključena (nevaljana kvaliteta), 0 izdvojenih – isto kao `provjeri_paket.py`.

## Pokretanje (macOS)
```bash
cd ~/Desktop/proging/MATEA_aplikacija
# venv NE smije biti na Desktopu: iCloud skriva datoteke u .venv i Qt se ruši
python3 -m venv ~/venvs/matea          # samo prvi put
source ~/venvs/matea/bin/activate
pip install -r requirements.txt        # samo prvi put
PYTHONPATH=src python -m matea ~/Desktop/proging/MATEA_STUDENTI_v1_0
```
Bez argumenta aplikacija se otvara prazna; mapu paketa birate gumbom **Odaberi mapu paketa…**.

## Pokretanje (Windows 10/11) – provjereno 3. 12. 2026.
Provjereno na Windows 11 Home (26300), Python 3.12.16, PySide6 6.12.1, matplotlib 3.11.2
(sve verzije u `requirements-lock.txt`). Mapa aplikacije je smjela biti u OneDriveu i imati „ž” u putanji.

**1. Python 3.12 (samo prvi put).** Službeni instalacijski program s python.org ili u PowerShellu:
```powershell
winget install Python.Python.3.12
```
Pri instalaciji s python.org uključite *py launcher*. Nakon instalacije otvorite novi prozor.

**2. Pokretanje.** Dvoklik na `pokreni.bat` u mapi `matea_aplikacija`, ili iz PowerShella/cmd-a:
```powershell
.\pokreni.bat C:\HKS\MATEA_STUDENTI_v1_0
```
Prvo pokretanje stvara okruženje u `%USERPROFILE%\venvs\matea` i instalira zaključane verzije
(~400 MB, nekoliko minuta). Sljedeća pokretanja su odmah. Bez argumenta prozor se otvara prazan,
a mapu paketa birate gumbom **Odaberi mapu paketa…** (dijalog kreće iz osobne mape).
`pokreni.bat` se sam prebaci u mapu aplikacije, pa se uvijek čita njezin `konfiguracija.json`.

**Ručno (ekvivalent skripte):**
```powershell
py -3.12 -m venv $env:USERPROFILE\venvs\matea
& $env:USERPROFILE\venvs\matea\Scripts\python.exe -m pip install -r requirements-lock.txt
$env:PYTHONPATH="src"; & $env:USERPROFILE\venvs\matea\Scripts\python.exe -m matea C:\HKS\MATEA_STUDENTI_v1_0
```
Namjerno se ne koristi `Activate.ps1` (PowerShell ga često blokira zbog *execution policy*).

**Poznate zamke na Windowsima**
- Okruženje (venv) **ne stavljati u OneDrive** (npr. `Dokumenti`, `Radna površina`): sinkronizacija
  tisuća datoteka PySide6 usporava ili kvari instalaciju – isti problem kao iCloud na macOS-u.
- *Smart App Control / Application Control* može blokirati nepotpisani `python.exe` (greška
  „An Application Control policy has blocked this file”). Tada koristite službeni Python s python.org
  (potpisan) i okruženje napravljeno s `python -m venv`, ne s `uv venv`.
- Ako se `py` ne prepoznaje, a `python` otvara Microsoft Store, Python nije instaliran (korak 1).
  Druga instalacija Pythona može se zadati s `set MATEA_PYTHON=C:\put\do\python.exe` prije `pokreni.bat`.
- Aplikacija uvijek koristi svijetlu temu (Fusion), da oznake stanja ostanu čitljive i u tamnoj temi Windowsa.

## Testovi
```bash
MATEA_PAKET=~/Desktop/proging/MATEA_STUDENTI_v1_0 python -m pytest -q
```
(Windows: `$env:MATEA_PAKET="C:\HKS\MATEA_STUDENTI_v1_0"; python -m pytest -q`)

Testovi pokrivaju T01-a (144 + 4, 140 valjanih, 4 isključena), izolirane ulaze T01–T14 iz `testovi/OCEKIVANJA_UVOZA.json`,
E-F08 (Voditeljica), uparivanje JSON ↔ CSV, broj retka u poruci i nepromijenjen izvornik (SHA-256).

## Struktura
```
src/matea/
  model.py            Pregled, Signal, Nalaz, kodovi i stanja
  provjera.py         provjera jednog para JSON + CSV
  uvoz_paketa.py      uvoz paketa, uparivanje, izvješće
  konfiguracija.py    aktivni profil (testna konfiguracija)
  sucelje/            PySide6 + matplotlib prozor
tests/test_uvoz.py
```

## Profil
`konfiguracija.json` u mapi iz koje se pokreće aplikacija:
```json
{"aktivni_profil": "Istrazivac"}
```
Za *Voditeljica* uvoz se odbija porukom „Profil nema pravo uvoza”.
