"""Riga di comando e menu di RadarWP.

Senza argomenti apre un menu. Trascinando file o cartelle su RadarWP.cmd capisce
da solo cosa fare (controllo, log, scansione, report).
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

from . import VERSIONE, controlla, log, officina, regole, scansione
from .comuni import apri

SIMBOLI = {"esposto": "✖", "possibile": "?", "attenzione": "!", "mitigato": "~", "non_applicabile": "·", "corretto": "✔", "non_interessato": "·"}


def stampa(*parti):
    testo = " ".join(str(p) for p in parti)
    try:
        print(testo)
    except UnicodeEncodeError:
        print(testo.encode("ascii", "replace").decode("ascii"))


def data(testo):
    try:
        return dt.date.fromisoformat(testo)
    except ValueError:
        raise argparse.ArgumentTypeError("Data non valida, usa AAAA-MM-GG: %s" % testo)


# ---------------------------------------------------------------- comandi

def cmd_controlla(a):
    manuali = controlla.fatti_manuali(a.php, a.sapi, a.ini, a.nome) if a.php else None
    if not manuali and not a.percorsi:
        raise ValueError("Indica uno o più file JSON del plugin o della sonda, oppure --php VERSIONE.")
    cartella, risultati, avvisi = controlla.esegui(a.percorsi, manuali, a.offline, a.uscita)
    if a.json:
        stampa(json.dumps({"cartella": str(cartella), "siti": [{k: v for k, v in r.items() if not k.startswith("_")} for r in risultati], "avvisi": avvisi}, ensure_ascii=False, indent=2))
    else:
        for r in sorted(risultati, key=lambda x: regole.ORDINE.index(x["stato"])):
            n = sum(1 for x in r["esiti"] if x["verdetto"] == "esposto")
            stampa("%s %-40s PHP %-22s %s%s" % (SIMBOLI[r["stato"]], r["sito"][:40], r["php"], r["titolo"], " (%d %s)" % (n, "falla" if n == 1 else "falle") if n else ""))
            if r["ticket"]:
                stampa("    → chiedi all'hosting PHP %s o superiore" % r["obiettivo"])
        for x in avvisi:
            stampa("Avviso:", x)
        stampa("\nRapporto:", cartella / "index.html")
    if not a.no_apri:
        apri(cartella / "index.html")
    return controlla.codice_uscita(risultati)


def cmd_log(a):
    cartella, esito = log.esegui(a.percorsi, a.dal, a.uscita)
    stampa("%d righe lette, %d analizzate dal %s." % (esito["righe"], esito["analizzate"], a.dal.strftime("%d/%m/%Y")))
    for v in esito["voci"]:
        stampa(" [%s] %s" % (v["livello"].upper(), v["titolo"]))
    if not esito["voci"]:
        stampa(" Nessun indizio trovato.")
    stampa("\nRapporto:", cartella / "index.html")
    if not a.no_apri:
        apri(cartella / "index.html")
    return 2 if any(v["livello"] == "alta" for v in esito["voci"]) else 0


def cmd_scansiona(a):
    cartella, esito = scansione.esegui(a.cartella, a.dal, a.checksum, a.uscita)
    stampa("%d file controllati in %s" % (esito["file"], esito["cartella"]))
    for v in esito["voci"]:
        stampa(" [%s] %s" % (v["livello"].upper(), v["titolo"]))
    if not esito["voci"]:
        stampa(" Nessun segno di intrusione trovato.")
    stampa("\nRapporto:", cartella / "index.html")
    if not a.no_apri:
        apri(cartella / "index.html")
    return 2 if any(v["livello"] == "alta" for v in esito["voci"]) else 0


def cmd_officina(a):
    if a.azione == "prepara":
        if not a.sito:
            raise ValueError("Indica il nome del sito con --sito.")
        d = officina.prepare(a.percorso, a.sito, a.autofix)
        stampa("Lavoro creato:", d, "\nModifica i file dentro la cartella 'copia', poi esegui: officina verifica", d)
        pagina = d / "controlli.html"
    elif a.azione == "verifica":
        d = officina.compare(a.percorso)
        stampa("Revisione:", d)
        pagina = d / "verifica.html"
    elif a.azione == "pacchetto":
        d = officina.compare(a.percorso, True)
        stampa("Pacchetto per lo staging:", d / "solo-staging.zip")
        pagina = d / "verifica.html"
    else:
        d = officina.restore(a.percorso)
        stampa("Originali recuperati in:", d)
        pagina = d
    if not a.no_apri:
        apri(pagina)
    return 0


def cmd_importa(a):
    d = officina.imported(a.file)
    stampa("Rapporto:", d / "report.html")
    if not a.no_apri:
        apri(d / "report.html")
    return 0


def cmd_regole(a):
    doc = regole.carica_regole(offline=a.offline)
    stampa("Regole versione %s del %s (%s)" % (doc["versione"], regole.data_it(doc["aggiornate"]), {"github": "scaricate ora da GitHub", "cache": "dalla cache", "incluse": "incluse nel programma"}[doc["_origine"]]))
    stampa("Ultime versioni sicure: " + ", ".join("%s" % v["ultima"] for k, v in sorted(doc["rami"].items(), key=lambda x: regole.ramo_num(x[0]))))
    for r in doc["regole"]:
        stampa(" - %-28s %s %s" % (r["id"], r["nome"], ", ".join(r.get("cve", []))))
    return 0


# ---------------------------------------------------------------- riconoscimento automatico

def tipo_percorso(p):
    p = Path(p)
    if p.is_dir():
        if (p / "wp-includes").is_dir() or (p / "wp-config.php").is_file() or (p / "index.php").is_file():
            return "scansiona"
        nomi = [x.name.lower() for x in p.iterdir()]
        if any(n.endswith(".json") for n in nomi):
            return "controlla"
        if any("access" in n or ".log" in n for n in nomi):
            return "log"
        return "scansiona"
    n = p.name.lower()
    if n.endswith(".json"):
        try:
            dati = json.loads(p.read_text(encoding="utf-8-sig"))
        except (ValueError, OSError):
            return None
        if isinstance(dati, dict) and str(dati.get("schema", "")).startswith("radarwp/"):
            return "controlla"
        return "importa"
    if "access" in n or n.endswith("_log") or re.search(r"\.log(\.\d+)?(\.gz)?$", n):
        return "log"
    return None


def auto(percorsi, no_apri=False):
    gruppi = {}
    for p in percorsi:
        t = tipo_percorso(p)
        if not t:
            stampa("Non so cosa fare con:", p)
            continue
        gruppi.setdefault(t, []).append(p)
    codice = 0
    if "controlla" in gruppi:
        codice = max(codice, main(["controlla", *gruppi["controlla"]] + (["--no-apri"] if no_apri else [])))
    if "log" in gruppi:
        codice = max(codice, main(["log", *gruppi["log"]] + (["--no-apri"] if no_apri else [])))
    for p in gruppi.get("scansiona", []):
        codice = max(codice, main(["scansiona", p] + (["--no-apri"] if no_apri else [])))
    for p in gruppi.get("importa", []):
        codice = max(codice, main(["importa", p] + (["--no-apri"] if no_apri else [])))
    return codice


def chiedi(domanda):
    try:
        return input(domanda).strip().strip('"').strip("'").strip()
    except EOFError:
        return ""


def menu():
    stampa("\n  ◎ RadarWP %s · sicurezza di PHP per WordPress e siti PHP\n" % VERSIONE)
    stampa("  1  Controlla uno o più siti (file JSON del plugin o della sonda)")
    stampa("  2  Controllo veloce: scrivi la versione di PHP")
    stampa("  3  Cerca attacchi nei log di accesso")
    stampa("  4  Cerca segni di intrusione in una cartella del sito")
    stampa("  5  Mostra le regole in uso")
    stampa("  0  Esci\n")
    stampa("  Suggerimento: puoi trascinare file e cartelle direttamente sopra RadarWP.cmd.\n")
    scelta = chiedi("  Scelta: ")
    if scelta == "1":
        p = chiedi("  Trascina qui il file o la cartella e premi Invio: ")
        return main(["controlla", p]) if p else 0
    if scelta == "2":
        v = chiedi("  Versione di PHP (per esempio 8.3.30): ")
        return main(["controlla", "--php", v]) if v else 0
    if scelta == "3":
        p = chiedi("  Trascina qui il log o la cartella dei log: ")
        return main(["log", p]) if p else 0
    if scelta == "4":
        p = chiedi("  Trascina qui la cartella del sito: ")
        if not p:
            return 0
        c = chiedi("  Verificare anche i file di WordPress con wordpress.org? (s/N): ").lower() == "s"
        return main(["scansiona", p] + (["--checksum"] if c else []))
    if scelta == "5":
        return main(["regole"])
    return 0


# ---------------------------------------------------------------- argomenti

def parser():
    ap = argparse.ArgumentParser(prog="radarwp", description="RadarWP %s: vulnerabilità di PHP (PHP2Shell, phpAfterShell e successive), log e segni di intrusione." % VERSIONE)
    ap.add_argument("--versione", action="version", version="RadarWP " + VERSIONE)
    sub = ap.add_subparsers(dest="comando")

    def comuni(p):
        p.add_argument("--uscita", help="cartella dove salvare il rapporto")
        p.add_argument("--no-apri", action="store_true", help="non aprire il rapporto nel browser")

    p = sub.add_parser("controlla", help="controlla uno o più siti")
    p.add_argument("percorsi", nargs="*", help="file JSON del plugin/sonda o cartelle che li contengono")
    p.add_argument("--php", help="controllo manuale: versione di PHP, es. 8.3.30")
    p.add_argument("--sapi", help="controllo manuale: fpm-fcgi, apache2handler, cgi-fcgi, litespeed")
    p.add_argument("--ini", action="append", help="controllo manuale: impostazione, es. session.upload_progress.enabled=0")
    p.add_argument("--nome", help="nome del sito per il controllo manuale")
    p.add_argument("--offline", action="store_true", help="non scaricare le regole aggiornate da GitHub")
    p.add_argument("--json", action="store_true", help="risultato in JSON sullo schermo")
    comuni(p)
    p.set_defaults(fn=cmd_controlla)

    p = sub.add_parser("log", help="cerca attacchi PHP2Shell e webshell nei log di accesso")
    p.add_argument("percorsi", nargs="+")
    p.add_argument("--dal", type=data, default=dt.date(2026, 10, 17), help="data di inizio (predefinita 2026-10-17)")
    comuni(p)
    p.set_defaults(fn=cmd_log)

    p = sub.add_parser("scansiona", help="cerca segni di intrusione in una cartella del sito")
    p.add_argument("cartella")
    p.add_argument("--dal", type=data, default=dt.date(2026, 10, 17))
    p.add_argument("--checksum", action="store_true", help="confronta i file di WordPress con le impronte di wordpress.org")
    comuni(p)
    p.set_defaults(fn=cmd_scansiona)

    p = sub.add_parser("officina", help="correzioni sicure su una copia di un tema o plugin")
    p.add_argument("azione", choices=["prepara", "verifica", "pacchetto", "recupera"])
    p.add_argument("percorso")
    p.add_argument("--sito", help="nome del sito (per prepara)")
    p.add_argument("--autofix", action="store_true", help="rimuove il BOM prima di <?php nella copia")
    p.add_argument("--no-apri", action="store_true")
    p.set_defaults(fn=cmd_officina)

    p = sub.add_parser("importa", help="rapporto da Composer audit, npm audit, PHPCS o PHPStan")
    p.add_argument("file")
    p.add_argument("--no-apri", action="store_true")
    p.set_defaults(fn=cmd_importa)

    p = sub.add_parser("regole", help="mostra le regole in uso")
    p.add_argument("--offline", action="store_true")
    p.set_defaults(fn=cmd_regole)

    p = sub.add_parser("auto", help="riconosce da solo file e cartelle (trascina e rilascia)")
    p.add_argument("percorsi", nargs="+")
    p.add_argument("--no-apri", action="store_true")
    p.set_defaults(fn=lambda a: auto(a.percorsi, a.no_apri))
    return ap


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        return menu()
    a = parser().parse_args(argv)
    if not getattr(a, "fn", None):
        return menu()
    try:
        return a.fn(a)
    except (ValueError, OSError, zipfile_error()) as err:
        stampa("Operazione fermata:", str(err)[:400])
        return 3


def zipfile_error():
    import zipfile
    return zipfile.BadZipFile
