# Promjene

## v0.2.0 – 3. 12. 2026.
- Analiza: A i t u prozoru odjeka, L, Lkor (korekcija samo unutar raspona), kumulativni Nekv po primjerku
  (i za nevaljan UT), provjera kontinuiteta izloženosti.
- Model: OLS, zadnjih 6 valjanih za vremensku provjeru, MAE ≤ 0,30 dB, ponovna prilagodba svima, b ≥ 0 uz toleranciju 10⁻⁹.
- Prognoza za 2034. iz osnovnog, blažeg ili pojačanog scenarija; prag s tolerancijom 10⁻⁶ dB; statusi
  PREGLED SADA / PREGLED DO MJESECA / BEZ PRELASKA PRAGA / NEMA PROGNOZE s obrazloženjem.
- Novo sučelje: nadzorni prikaz habitata M01–M04, kartice Signali, Prognoza, Izvori temperature, Izvješće o uvozu, Povijest izračuna.
- Povijest izračuna, uvoz novog pregleda u radnu pohranu, izvoz HTML/CSV izvješća.
- Popravci: konfiguracija se čita iz mape aplikacije (bug 1), neispravna konfiguracija ne ruši aplikaciju (bug 2),
  odabir izdvojenog para prikazuje razlog umjesto starog grafa (bug 3), lokalni git repozitorij s .gitignore (bug 5).
- 30 novih testova (ukupno 54).

## v0.1.1 – 3. 12. 2026. (Windows)
- `pokreni.bat`: postavljanje okruženja izvan OneDrivea i pokretanje jednim klikom; radna mapa je uvijek mapa aplikacije.
- `requirements-lock.txt`: zaključane verzije provjerene na Windows 11 (Python 3.12.16, PySide6 6.12.1, matplotlib 3.11.2).
- Svijetla tema (Fusion) neovisno o temi sustava; u tamnoj temi Windowsa 11 oznake stanja bile su nečitljive.
- Početna mapa dijaloga: `~/Desktop/proging` ako postoji, inače osobna mapa (bug 6 iz Technical Manuala).
- PROCITAJ_ME: provjerene upute za Windows i poznate zamke.

## v0.1.0 – 10. 11. 2026.
- Uvoz paketa MATEA_STUDENTI_v1_0 (E-F09), provjera profila (E-F08), provjera CSV-a (E-F10) i polja JSON-a (6.4).
- Provjera da svaki JSON ima svoj CSV i svaki CSV svoj JSON.
- Prikaz ultrazvučnog signala s prozorom odjeka i tablicom metapodataka; izvješće o uvozu.
- Testovi: T01-a, T01–T14 iz paketa, E-F08, uparivanje, E-NF02.
