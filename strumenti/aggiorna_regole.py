#!/usr/bin/env python3
"""Aggiornamento automatico delle regole dai rilasci ufficiali di php.net.

Eseguito ogni giorno da GitHub Actions (.github/workflows/regole.yml):
- aggiorna l'ultima versione di ogni ramo di PHP;
- aggiunge i rami nuovi con la data di fine supporto (31 dicembre, 4 anni dopo l'uscita);
- per ogni nuovo rilascio di sicurezza aggiunge una regola provvisoria, così i siti
  che non hanno ancora aggiornato vengono segnalati subito. I dettagli delle singole
  falle si aggiungono poi a mano nella regola.

Uso: python3 strumenti/aggiorna_regole.py [--file regole.json] [--da-file rilasci.json] [--oggi AAAA-MM-GG]
Esce con 0 se ha cambiato qualcosa, 10 se non c'era niente di nuovo.
"""
import argparse
import datetime as dt
import json
import sys
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from radarwp import regole  # noqa: E402

URL = "https://www.php.net/releases/index.php?json&version=8&max=400"


def scarica(url=URL):
    req = urllib.request.Request(url, headers={"User-Agent": "RadarWP-aggiornamento-regole"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def data_rilascio(testo):
    for fmt in ("%d %b %Y", "%d %B %Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(str(testo).strip(), fmt).date()
        except ValueError:
            continue
    return None


def rilasci(dati):
    """{versione: {"data": date, "sicurezza": bool}} dalle risposte di php.net."""
    if not isinstance(dati, dict) or not dati:
        raise ValueError("Risposta di php.net non riconosciuta")
    out = {}
    for ver, info in dati.items():
        v = regole.versione(ver)
        if not v or v["distro"] or v["tupla"][3] == 0 or not isinstance(info, dict):
            continue
        d = data_rilascio(info.get("date", ""))
        if not d:
            continue
        tags = info.get("tags") or []
        out[v["numero"]] = {"data": d, "sicurezza": "security" in [str(t).lower() for t in tags]}
    if not out:
        raise ValueError("Nessun rilascio valido nella risposta di php.net")
    return out


def applica(doc, ril, oggi):
    cambiato = []
    doc = json.loads(json.dumps(doc))
    per_ramo = {}
    for ver, info in ril.items():
        r = regole.versione(ver)["ramo"]
        per_ramo.setdefault(r, []).append((regole.versione(ver)["tupla"], ver, info))
    for ramo, lista in per_ramo.items():
        lista.sort()
        ultima = lista[-1][1]
        if regole.ramo_num(ramo) < regole.ramo_num(min(doc["rami"], key=regole.ramo_num)):
            continue
        if ramo not in doc["rami"]:
            primo = min(x[2]["data"] for x in lista)
            doc["rami"][ramo] = {"fine_supporto": "%d-12-31" % (primo.year + 4), "ultima": ultima}
            cambiato.append("nuovo ramo %s" % ramo)
        elif regole.versione(ultima)["tupla"] > regole.versione(doc["rami"][ramo]["ultima"])["tupla"]:
            cambiato.append("%s -> %s" % (doc["rami"][ramo]["ultima"], ultima))
            doc["rami"][ramo]["ultima"] = ultima

    noti = {}
    for r in doc["regole"]:
        for ramo, ver in r.get("corretta_in", {}).items():
            t = regole.versione(ver)["tupla"]
            noti[ramo] = max(noti.get(ramo, t), t)
    per_data = {}
    for ver, info in ril.items():
        if not info["sicurezza"]:
            continue
        v = regole.versione(ver)
        if v["ramo"] not in doc["rami"]:
            continue
        if v["ramo"] in noti and v["tupla"] <= noti[v["ramo"]]:
            continue
        per_data.setdefault(info["data"], {})[v["ramo"]] = ver
    for giorno in sorted(per_data):
        rid = "rilascio-sicurezza-%s" % giorno.isoformat()
        if any(r["id"] == rid for r in doc["regole"]):
            continue
        corretta = dict(sorted(per_data[giorno].items(), key=lambda x: regole.ramo_num(x[0])))
        doc["regole"].append({
            "id": rid,
            "nome": "Correzioni di sicurezza PHP del %s" % regole.data_it(giorno.isoformat()),
            "cve": [],
            "gravita": "alta",
            "pubblicata": giorno.isoformat(),
            "corretta_in": corretta,
            "rami_vecchi": "possibile",
            "solo_web": False,
            "condizioni": [{"fatto": "app.dettagli_in_arrivo", "test": "vero", "testo": "I dettagli delle singole falle sono in fase di analisi"}],
            "mitigazioni": [],
            "spiegazione": "Il team di PHP ha pubblicato correzioni di sicurezza il %s. Le versioni precedenti non le contengono." % regole.data_it(giorno.isoformat()),
            "cosa_fare": "Aggiorna PHP alla versione indicata o successiva.",
            "fonti": ["https://www.php.net/ChangeLog-%s.php" % next(iter(corretta.values())).split(".")[0]],
        })
        cambiato.append("nuova regola %s" % rid)
    if cambiato:
        base = int(oggi.strftime("%Y%m%d")) * 100
        doc["versione"] = max(doc["versione"] + 1, base + 1)
        doc["aggiornate"] = oggi.isoformat()
    regole.valida(doc)
    return doc, cambiato


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(BASE / "regole" / "php-runtime.json"))
    ap.add_argument("--da-file", help="usa un JSON di php.net salvato invece di scaricarlo")
    ap.add_argument("--oggi", type=dt.date.fromisoformat, default=dt.date.today())
    a = ap.parse_args()
    percorso = Path(a.file)
    doc = json.loads(percorso.read_text(encoding="utf-8"))
    dati = json.loads(Path(a.da_file).read_text(encoding="utf-8")) if a.da_file else scarica()
    nuovo, cambiato = applica(doc, rilasci(dati), a.oggi)
    if not cambiato:
        print("Nessuna novità.")
        return 10
    testo = json.dumps(nuovo, ensure_ascii=False, indent=2) + "\n"
    percorso.write_text(testo, encoding="utf-8")
    copia = BASE / "plugin" / "radarwp" / "regole" / "php-runtime.json"
    if percorso.resolve() == (BASE / "regole" / "php-runtime.json").resolve() and copia.parent.is_dir():
        copia.write_text(testo, encoding="utf-8")
    print("Aggiornate:", "; ".join(cambiato))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
