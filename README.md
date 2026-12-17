# ESA-MATEA

MATEA – uvoz paketa i prikaz ultrazvučnog signala (prototip, HKS PI), Python + PySide6.

- **macOS:** dvoklik na `pokreni.command` (ili `./pokreni.command [mapa_paketa]`)
- **Windows:** dvoklik na `pokreni.bat`

AKTUALNI FEATUREI: još nema novih značajki

Detaljne upute, testovi i struktura: [PROCITAJ_ME.md](PROCITAJ_ME.md). Promjene: [PROMJENE.md](PROMJENE.md).

## Pravila za ulazni CSV

1. Prvi redak mora biti zaglavlje `vrijeme_us;amplituda_V`, stupci se odvajaju točkom sa zarezom (`;`), a datoteka je spremljena u kodiranju UTF-8.
2. Svaki sljedeći redak ima točno dvije brojčane vrijednosti s decimalnom točkom (npr. `0.25;-0.013`), bez praznih ćelija i bez praznih redaka između podataka.
3. Vrijeme (`vrijeme_us`) mora strogo rasti od retka do retka: ne smije se ponoviti ni smanjiti.


