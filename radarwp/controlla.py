"""Controllo di uno o più siti a partire dai file JSON del plugin o della sonda."""
import datetime as dt
import json
import re
from pathlib import Path

from . import regole, report
from .comuni import cartella_uscita, scrivi


def fatti_da_json(dati, nome_file):
    if not isinstance(dati, dict):
        raise ValueError("formato non riconosciuto")
    schema = dati.get("schema")
    if schema == "radarwp/2":
        if not isinstance(dati.get("php"), dict) or not dati["php"].get("versione"):
            raise ValueError("versione di PHP assente")
        dati.setdefault("sito", {})
        if not dati["sito"].get("nome") and not dati["sito"].get("indirizzo"):
            dati["sito"]["nome"] = nome_file
        return dati
    if schema == "radarwp/1":
        return {"sito": {"nome": nome_file}, "php": {"versione": str(dati.get("php", ""))}}
    raise ValueError("non è un file di RadarWP (plugin o sonda)")


def fatti_manuali(php, sapi=None, ini=None, nome=None):
    if not regole.versione(php):
        raise ValueError("Versione di PHP non valida: %s" % php)
    fatti = {"sito": {"nome": nome or "Controllo manuale"}, "php": {"versione": php}}
    if sapi:
        fatti["php"]["sapi"] = sapi
    if ini:
        fatti["ini"] = {}
        for voce in ini:
            if "=" not in voce:
                raise ValueError("Usa chiave=valore per --ini: %s" % voce)
            k, v = voce.split("=", 1)
            fatti["ini"][k.strip()] = v.strip()
    return fatti


def raccogli(percorsi):
    file = []
    for p in percorsi:
        p = Path(p)
        if p.is_dir():
            file += sorted(x for x in p.rglob("*.json") if x.is_file() and x.stat().st_size < 5_000_000)
        elif p.is_file():
            file.append(p)
        else:
            raise ValueError("Non trovato: %s" % p)
    return file


def nome_sicuro(testo):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", testo).strip("-")[:60] or "sito"


def esegui(percorsi=None, manuali=None, offline=False, uscita=None, oggi=None):
    """Restituisce (cartella, risultati, avvisi)."""
    doc = regole.carica_regole(offline=offline)
    oggi = oggi or dt.date.today()
    avvisi = []
    elenco = []
    if manuali:
        elenco.append(("manuale", manuali))
    for f in raccogli(percorsi or []):
        try:
            dati = json.loads(f.read_text(encoding="utf-8-sig"))
            elenco.append((f.stem, fatti_da_json(dati, f.stem)))
            if dati.get("sonda_eliminata") is False:
                avvisi.append("%s: la sonda non è riuscita a cancellarsi. Elimina a mano radarwp-sonda.php dal sito." % f.name)
        except (ValueError, OSError) as err:
            avvisi.append("%s ignorato: %s" % (f.name, err))
    if not elenco:
        raise ValueError("Nessun file di RadarWP da controllare.")
    cartella = cartella_uscita("controllo", uscita)
    risultati = []
    usati = set()
    for nome, fatti in elenco:
        r = regole.valuta(fatti, doc, oggi)
        base = nome_sicuro(r["indirizzo"] or r["sito"] or nome)
        while base in usati:
            base += "-1"
        usati.add(base)
        r["_file"] = base + ".html"
        scrivi(cartella / r["_file"], report.pagina(r["sito"], report.sito(r), "PHP %s · %s" % (r["php"], r["indirizzo"] or nome)))
        if r["ticket"]:
            scrivi(cartella / (base + "-messaggio-hosting.txt"), r["ticket"] + "\n")
        risultati.append(r)
    if len(risultati) > 1:
        scrivi(cartella / "index.html", report.pagina("Controllo di %d siti" % len(risultati), report.flotta(risultati),
                                                       "Regole del %s (versione %s)" % (regole.data_it(doc["aggiornate"]), doc["versione"])))
    else:
        (cartella / "index.html").write_bytes((cartella / risultati[0]["_file"]).read_bytes())
    report.salva_json(cartella / "risultati.json", {"regole": doc["versione"], "origine_regole": doc.get("_origine"), "siti": risultati})
    return cartella, risultati, avvisi


def codice_uscita(risultati):
    stati = {r["stato"] for r in risultati}
    if "esposto" in stati:
        return 2
    if stati & {"possibile", "attenzione"}:
        return 1
    return 0
