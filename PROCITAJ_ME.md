# MATEA analitika – aplikacija v0.2.0

Grafička aplikacija prema zadatku *MATEA_ZADATAK.pptx* i paketu **MATEA_STUDENTI_v1_0**: uvoz i provjera
podataka, analiza ultrazvučnih signala, model opterećenja, trend, provjera modela, prognoza za 2034. i
obrazložena preporuka pregleda za komponente M01–M04 lunarnog habitata.

## Što radi
- **Komponente** – slika habitata iz paketa (`vizuali/habitat_M01_M04.png`) s klikabilnim statusom svake
  komponente i četiri kartice statusa (zeleno / narančasto / crveno / sivo, uvijek i tekstom).
- **Signali** – tablica pregleda odabrane komponente (T, A, t, L, Lkor, Nekv, stanje), izvorni signal s
  prozorom odjeka, točkom A i referencom za usporedbu, metapodaci JSON-a. Izdvojeni par umjesto grafa
  prikazuje razlog (kod, datoteka, broj retka).
- **Prognoza** – povijesni Lkor (skup za prilagodbu i provjerni skup), pravac `Lkor = a + b·Nekv`, 12 mjeseci
  prognoze, prag, rok i panel „Zašto preporuka?” (a, b, MAE, broj mjerenja, razdoblje prilagodbe, upozorenje o ekstrapolaciji).
- **Izvori temperature** – odabrani scenarij (osnovni, blaži, pojačani), mjesečna tablica i jasno razdvajanje
  stvarnih NASA/LRO izvora od modeliranih podataka.
- **Izvješće o uvozu** i **Povijest izračuna** – svaki izračun (uvoz, promjena scenarija, novi pregled) sprema se
  i nikad ne prepisuje.
- **Novi pregled…** – novi JSON/CSV par se provjerava (isti primjerak, razdoblje počinje dan nakon zadnjeg)
  i kopira u radnu pohranu; izvornik paketa se ne mijenja.
- **Izvoz izvješća** – HTML (za čitanje i ispis u PDF) i CSV s datumom izračuna, scenarijem, verzijom pravila,
  korištenim mjerenjima, a, b, MAE i mjesečnim vrijednostima.

Rezultat na paketu v1.0 i osnovnom scenariju (isto kao nastavnikov ogledni prikaz, slajd 18):

| Komponenta | Status | Lkor zadnji → prosinac 2034. | Prag |
|---|---|---|---|
| M01 aluminij | bez prelaska praga | 0,79 → 1,16 dB | 6,00 dB |
| M02 CFRP | **pregled do početka ožujka 2034.** (rok 2034-03-01) | 2,42 → 4,80 dB | 3,00 dB |
| M03 titanij | bez prelaska praga | 0,51 → 0,74 dB | 4,00 dB |
| M04 regolit | bez prelaska praga | 1,58 → 2,80 dB | 5,00 dB |

Blaži scenarij pomiče M02 na kolovoz 2034., pojačani na veljaču 2034.

## Radna pohrana
Sve što aplikacija zapisuje ide u `%USERPROFILE%\MATEA_radna_pohrana` (ili mapu iz varijable `MATEA_RADNA_POHRANA`):
`izracuni\` (povijest izračuna), `novi_pregledi\` (kopije novih događaja), `izvoz\` (izvješća).

## Pokretanje (macOS)
Dvoklik na `pokreni.command` u mapi aplikacije, ili iz Terminala:
```bash
./pokreni.command                                   # prazna aplikacija
./pokreni.command ~/Desktop/proging/MATEA_STUDENTI_v1_0   # odmah učitaj paket
```
Prvo pokretanje stvara okruženje u `~/venvs/matea` (venv NE smije biti na Desktopu: iCloud skriva
datoteke u njemu i Qt se ruši) i instalira verzije iz `requirements-lock.txt`. Treba Python 3.12+
(python.org ili `brew install python@3.12`); drugi Python se bira varijablom `MATEA_PYTHON`.
Ako macOS javi da datoteku ne može otvoriti: desni klik → **Otvori**, ili jednom `chmod +x pokreni.command`.

Ručno, bez skripte:
```bash
python3 -m venv ~/venvs/matea && ~/venvs/matea/bin/pip install -r requirements-lock.txt   # samo prvi put
PYTHONPATH=src ~/venvs/matea/bin/python -m matea [mapa_paketa]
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
(~400 MB, nekoliko minuta). Sljedeća pokretanja su odmah. Bez argumenta otvara se zadnji korišteni paket; prvi put mapu birate gumbom **Otvori paket…**
(može se odabrati i vanjska mapa raspakiranog ZIP-a).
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
- Izgled ne ovisi o temi Windowsa/macOS-a (Fusion + vlastite boje), pa oznake stanja ostaju čitljive.

## Izgled (tema)
Zadana je tema **staklo** („Liquid Glass”): tamne staklene ploče nad šarenom pozadinom, bočna navigacija,
gornja traka po ekranu i statusna pilula. Klasična svijetla tema ostala je ista. Bira se u `konfiguracija.json`:
```json
{"aktivni_profil": "Istrazivac", "tema": "staklo", "smanji_prozirnost": false}
```
- `"tema": "klasicna"` – stari izgled (tamna traka kartica, svijetle kartice).
- `"smanji_prozirnost": true` – neprozirne ploče (bolja čitljivost, manje crtanja na slabijim računalima).
- Za brzu probu bez mijenjanja datoteke: `$env:MATEA_TEMA="klasicna"` prije pokretanja.
Oznake stanja uvijek imaju i tekst i boju; na staklu se koriste svjetlije inačice istih boja (kontrast ≥ 4,5 : 1).
Snimke: `snimke_liquid_glass\`. Kod teme: `src/matea/sucelje/tema.py`.

## Testovi
```powershell
$env:MATEA_PAKET="C:\HKS\MATEA_STUDENTI_v1_0"
& $env:USERPROFILEenvs\matea\Scripts\python.exe -m pytest -v
```
54 testa (zadnji rezultat u `docs/rezultati_testova.txt`, 54/54 prolazi): uvoz (T01, izolirani T01–T14, E-F08,
uparivanje, E-NF02) i analiza – T02 maksimum u prozoru i izjednačenje, T03 L i Lkor, T04 ΔNekv, javni testovi
iz `TESTOVI_RACUNA.json`, PROG-M02 (ožujak), T05 A = 0 i premalo podataka, T06 MAE > 0,30 dB, b < 0, b kao
numerička nula, granica ≥ praga, pregled sada bez prognoze, nevaljan UT zadržava cikluse, praznina izloženosti,
promjena primjerka, temperatura izvan raspona, rezultati slajda 18, promjena scenarija, ponovljivost,
čuvanje povijesti izračuna, izvoz, novi pregled i konfiguracija.

## Struktura
```
src/matea/
  model.py            Pregled, Signal, Nalaz, kodovi i stanja
  provjera.py         provjera jednog para JSON + CSV
  uvoz_paketa.py      uvoz paketa, uparivanje, izvješće o uvozu
  analiza.py          A, t, L, Lkor, Nekv, OLS, MAE, prognoza, prag i preporuka
  scenarij.py         učitavanje i provjera temperaturnog scenarija
  radna_pohrana.py    povijest izračuna i novi pregledi (izvan paketa)
  izvoz.py            HTML i CSV izvješće
  konfiguracija.py    aktivni profil (iz mape aplikacije)
  sucelje/            PySide6 + matplotlib: glavni_prozor, habitat, stil (klasična tema), tema (staklo)
tests/test_uvoz.py, tests/test_analiza.py
```

## Profil
`konfiguracija.json` u mapi aplikacije (ne u trenutnoj radnoj mapi):
```json
{"aktivni_profil": "Istrazivac"}
```
Za *Voditeljica* uvoz se odbija porukom „Profil nema pravo uvoza”. Neispravna datoteka više ne ruši
aplikaciju: javlja se poruka i aplikacija radi bez prava uvoza.
