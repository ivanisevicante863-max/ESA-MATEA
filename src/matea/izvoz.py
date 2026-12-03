"""Izvoz izvješća izračuna: HTML (za čitanje i ispis u PDF) i CSV mjesečnih vrijednosti.

Izvješće sadrži datum izračuna, ID scenarija, verziju pravila, korištena
mjerenja, a, b, MAE, mjesečne vrijednosti i obrazloženje preporuke.
"""
from __future__ import annotations

import csv
import html
from pathlib import Path

from .analiza import Status, naziv_mjeseca


def _f(v, n=3, jed=""):
    if v is None:
        return "—"
    return f"{v:.{n}f}{jed}".replace(".", ",")


def izvezi_csv(zapis: dict, putanja: Path) -> Path:
    with open(putanja, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["datum_izracuna", "scenarij_id", "verzija_pravila", "komponenta_id", "primjerak_id",
                    "mjesec", "delta_Nekv", "Nekv", "Lpred_dB", "prag_dB", "doseze_prag", "a", "b", "MAE_dB", "status"])
        for kid, k in zapis["komponente"].items():
            if not k["prognoza"]:
                w.writerow([zapis["datum_izracuna"], zapis["scenarij_id"], zapis["verzija_pravila"], kid,
                            k["primjerak_id"], "", "", "", "", k["prag_dB"], "", k["a"], k["b"], k["MAE_dB"], k["status"]])
            for m in k["prognoza"]:
                w.writerow([zapis["datum_izracuna"], zapis["scenarij_id"], zapis["verzija_pravila"], kid,
                            k["primjerak_id"], m["mjesec"], f"{m['delta_Nekv']:.6f}", f"{m['Nekv']:.6f}",
                            f"{m['Lpred_dB']:.6f}", k["prag_dB"], "da" if m["doseze_prag"] else "ne",
                            f"{k['a']:.6f}", f"{k['b']:.6f}", f"{k['MAE_dB']:.6f}", k["status"]])
    return putanja


def izvezi_html(zapis: dict, putanja: Path, prethodni: dict | None = None) -> Path:
    e = html.escape
    dijelovi = [f"""<!DOCTYPE html><html lang="hr"><head><meta charset="utf-8">
<title>MATEA – izvješće {e(zapis['datum_izracuna'])}</title>
<style>
body{{font-family:'Segoe UI',Arial,sans-serif;margin:32px;color:#0f2742;}}
h1{{margin:0;color:#0f2742}} h1 span{{color:#12a596}}
.meta{{color:#555;margin:6px 0 18px}}
.oznaka{{display:inline-block;background:#fff3e0;color:#8a4b00;border:1px solid #f0b36b;border-radius:4px;padding:2px 8px;font-size:12px}}
.k{{border:1px solid #d9dee5;border-left:8px solid #999;border-radius:8px;padding:14px 18px;margin:16px 0;page-break-inside:avoid}}
.k h2{{margin:0 0 4px;font-size:18px}} .st{{font-weight:700}}
table{{border-collapse:collapse;margin-top:8px;font-size:13px}} td,th{{border:1px solid #d9dee5;padding:3px 8px;text-align:right}}
th{{background:#f1f4f8}} td:first-child,th:first-child{{text-align:left}}
.hit{{background:#fff3e0;font-weight:600}} .mala{{font-size:12px;color:#555}}
</style></head><body>
<h1><span>MATEA</span> · izvješće izračuna</h1>
<div class="meta">Datum izračuna: <b>{e(zapis['datum_izracuna'])}</b> · Razlog: {e(zapis.get('razlog_izracuna',''))}<br>
Paket: {e(str(zapis['paket_id']))} · Pravila v{e(str(zapis['verzija_pravila']))} · Presjek povijesti: {e(str(zapis['presjek_povijesti']))}<br>
Scenarij: <b>{e(str(zapis['scenarij_id']))}</b> (verzija {e(str(zapis['scenarij_verzija']))}, model temperature {e(str(zapis['scenarij_izvor']))})<br>
Povijesnih pregleda: {zapis['broj_povijesnih']}{' · novi pregledi: ' + e(', '.join(zapis['novi_pregledi'])) if zapis['novi_pregledi'] else ''}</div>
<span class="oznaka">Sintetički nastavni UT podaci · modelirane temperature · prognoza pokazatelja, ne potvrda sigurnosti</span>
"""]
    for kid, k in zapis["komponente"].items():
        st = Status(k["status"])
        prom = ""
        if prethodni and kid in prethodni.get("komponente", {}):
            pk = prethodni["komponente"][kid]
            if pk["status"] != k["status"] or pk.get("prvi_mjesec_dosezanja") != k.get("prvi_mjesec_dosezanja"):
                prom = (f"<div class='mala'>Promjena prema izračunu {e(prethodni['datum_izracuna'])} "
                        f"({e(str(prethodni.get('scenarij_id')))}): {e(pk['preporuka'])} → {e(k['preporuka'])}</div>")
        dijelovi.append(f"""<div class="k" style="border-left-color:{st.boja}">
<h2>{e(kid)} · {e(str(k['primjerak_id']))}</h2>
<div class="st" style="color:{st.boja}">{e(k['preporuka'])} <span class="mala">({st.naziv_boje})</span></div>
<div>{e(k['razlog'])}</div>{prom}
<div class="mala">Prag {_f(k['prag_dB'],2,' dB')} · referenca {e(str(k['referenca']))} (Aref {_f(k['Aref_V'],4,' V')}) ·
valjanih mjerenja {k['broj_valjanih']} · a = {_f(k['a'],4)} dB · b = {_f(k['b'],5)} dB/Nekv · MAE = {_f(k['MAE_dB'],3,' dB')} ·
Nekv na presjeku {_f(k['Nekv_presjek'],2)} · zadnji valjani Lkor {_f(k['zadnji_valjani_Lkor_dB'],2,' dB')} ({e(str(k['zadnji_valjani_pregled']))})</div>""")
        for u in k.get("upozorenja", []):
            dijelovi.append(f"<div class='mala'>⚠ {e(u)}</div>")
        if k["prognoza"]:
            dijelovi.append("<table><tr><th>Mjesec</th><th>ΔNekv</th><th>Nekv</th><th>Lpred [dB]</th><th>≥ prag</th></tr>")
            for m in k["prognoza"]:
                kl = " class='hit'" if m["mjesec"] == k.get("prvi_mjesec_dosezanja") else ""
                dijelovi.append(f"<tr{kl}><td>{e(naziv_mjeseca(m['mjesec']))}</td><td>{_f(m['delta_Nekv'],2)}</td>"
                                f"<td>{_f(m['Nekv'],2)}</td><td>{_f(m['Lpred_dB'],3)}</td>"
                                f"<td>{'da' if m['doseze_prag'] else 'ne'}</td></tr>")
            dijelovi.append("</table>")
        kor = k["koristena_mjerenja"]
        if kor:
            dijelovi.append("<div class='mala' style='margin-top:6px'>Korištena mjerenja (prilagodba / provjera): "
                            + e(", ".join(f"{m['pregled_id']}{'*' if m['skup']=='provjera' else ''}" for m in kor))
                            + " &nbsp;(* = provjerni skup)</div>")
        if k["iskljucena_mjerenja"]:
            dijelovi.append("<div class='mala'>Isključena: " + e("; ".join(
                f"{m['pregled_id']} – {m['razlog']}" for m in k["iskljucena_mjerenja"])) + "</div>")
        dijelovi.append("</div>")
    dijelovi.append("<p class='mala'>MAE nije interval pouzdanosti. Pragovi, kT i eksponent 2 su zadana nastavna pravila. "
                    "Kontekst: NASA/LRO (LROC, Diviner); UT signali i temperature komponenti su sintetički/modelirani.</p>"
                    "</body></html>")
    putanja.write_text("\n".join(dijelovi), encoding="utf-8")
    return putanja
