"""Analisi dei log di accesso (Apache/nginx) alla ricerca di tentativi PHP2Shell e webshell.

I log non contengono il corpo delle richieste: questi sono indizi da verificare,
non prove. Un indizio "alta" merita sempre un controllo dei file del sito.
"""
import datetime as dt
import gzip
import re
from collections import defaultdict
from pathlib import Path

from . import report
from .comuni import cartella_uscita, scrivi

RIGA = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+) (\S+)(?: [^"]*)?" (\d{3}) \S+(?: "[^"]*" "([^"]*)")?')
MESI = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
UA_SCANNER = re.compile(r"php2shell|php-upload-progress-scan", re.I)
PHP_UPLOAD = re.compile(r"/wp-content/uploads/[^?#\s]*\.(php\d?|phtml|phar|pht|phps)(\?|$)", re.I)
PHPINFO = re.compile(r"/(phpinfo|php_info|info|pi|i)\.php(\?|$)", re.I)
WEBSHELL = re.compile(r"/(wso|alfa|alfa-rex|c99|c100|r57|b374k|marijuana|shell|cmd|webshell|filesman|gelay|tinyfilemanager)\.php(\?|$)", re.I)
PROGRESS = re.compile(r"PHP_SESSION_UPLOAD_PROGRESS", re.I)


def data_log(testo):
    m = re.match(r"(\d{2})/(\w{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2})", testo)
    if not m or m.group(2) not in MESI:
        return None
    return dt.datetime(int(m.group(3)), MESI[m.group(2)], int(m.group(1)), int(m.group(4)), int(m.group(5)), int(m.group(6)))


def apri_log(p):
    p = Path(p)
    if p.suffix == ".gz":
        return gzip.open(p, "rt", encoding="utf-8", errors="replace")
    return open(p, "r", encoding="utf-8", errors="replace")


def file_log(percorsi):
    out = []
    for p in percorsi:
        p = Path(p)
        if p.is_dir():
            for x in sorted(p.rglob("*")):
                n = x.name.lower()
                if x.is_file() and ("access" in n or n.endswith("_log") or re.search(r"\.log(\.\d+)?(\.gz)?$", n)):
                    out.append(x)
        elif p.is_file():
            out.append(p)
        else:
            raise ValueError("Non trovato: %s" % p)
    return out


def analizza(percorsi, dal=dt.date(2026, 10, 17)):
    limite = dt.datetime.combine(dal, dt.time())
    gruppi = defaultdict(list)
    errori_post = defaultdict(list)
    ip_scanner = defaultdict(int)
    righe = lette = scartate = 0
    for f in file_log(percorsi):
        with apri_log(f) as fh:
            for riga in fh:
                righe += 1
                m = RIGA.match(riga)
                if not m:
                    scartate += 1
                    continue
                quando = data_log(m.group(2))
                if quando is None or quando < limite:
                    continue
                lette += 1
                ip, metodo, url, stato, ua = m.group(1), m.group(3), m.group(4), int(m.group(5)), m.group(6) or ""
                campione = "%s  %s  %s %s  %d  %s" % (quando.strftime("%d/%m/%Y %H:%M:%S"), ip, metodo, url[:180], stato, ua[:80])
                ok = 200 <= stato < 300
                if PHP_UPLOAD.search(url):
                    gruppi[("alta" if ok else "media", "upload")].append(campione)
                if WEBSHELL.search(url) and ok:
                    gruppi[("alta", "webshell")].append(campione)
                if UA_SCANNER.search(ua):
                    gruppi[("media", "scanner")].append(campione)
                    ip_scanner[ip] += 1
                if PROGRESS.search(url):
                    gruppi[("media", "progress")].append(campione)
                if PHPINFO.search(url) and ok:
                    gruppi[("media", "phpinfo")].append(campione)
                if metodo == "POST" and stato >= 500:
                    errori_post[ip].append((quando, campione))
    raffiche = []
    for ip, ev in errori_post.items():
        ev.sort()
        for i in range(len(ev)):
            j = i
            while j < len(ev) and ev[j][0] - ev[i][0] <= dt.timedelta(minutes=10):
                j += 1
            if j - i >= 5:
                raffiche += [c for _, c in ev[i:j]]
                break
    if raffiche:
        gruppi[("bassa", "raffiche")] = raffiche
    testi = {
        "upload": ("Richieste a file PHP negli upload", "La cartella degli upload contiene immagini: una richiesta riuscita (codice 200) a un file PHP lì dentro è il segno tipico di una webshell. Controlla subito il file indicato."),
        "webshell": ("Richieste riuscite a nomi tipici di webshell", "Nomi di file usati spesso dai pannelli degli intrusi. Verifica se esistono sul server."),
        "scanner": ("Scanner PHP2Shell", "Strumenti automatici che cercano server PHP2Shell vulnerabili. Indicano che il sito è stato sondato, non che è stato violato."),
        "progress": ("Campo PHP_SESSION_UPLOAD_PROGRESS nell'indirizzo", "Il campo usato dagli attacchi PHP2Shell compare nell'indirizzo della richiesta."),
        "phpinfo": ("Pagina phpinfo raggiungibile", "Una pagina phpinfo mostra versione e configurazione di PHP: gli attaccanti la cercano per preparare l'attacco. Cancellala."),
        "raffiche": ("Raffiche di errori 500 su richieste POST", "Molti errori del server in pochi minuti dallo stesso indirizzo: possibili tentativi di far esaurire la memoria a PHP."),
    }
    voci = []
    for (livello, chiave), campioni in sorted(gruppi.items(), key=lambda x: ["alta", "media", "bassa"].index(x[0][0])):
        titolo, dettaglio = testi[chiave]
        voci.append({"livello": livello, "titolo": "%s (%d)" % (titolo, len(campioni)), "dettaglio": dettaglio, "elementi": campioni[:500]})
    return {"righe": righe, "analizzate": lette, "non_riconosciute": scartate, "dal": dal.isoformat(),
            "voci": voci, "ip_scanner": sorted(ip_scanner.items(), key=lambda x: -x[1])[:50]}


def esegui(percorsi, dal=dt.date(2026, 10, 17), uscita=None):
    esito = analizza(percorsi, dal)
    cartella = cartella_uscita("log", uscita)
    sotto = "%d righe lette, %d dal %s analizzate, %d non riconosciute." % (esito["righe"], esito["analizzate"], dal.strftime("%d/%m/%Y"), esito["non_riconosciute"])
    corpo = report.segnalazioni(esito["voci"], "Nessun indizio di PHP2Shell o webshell nei log.")
    if esito["ip_scanner"]:
        corpo += report.tabella(["Indirizzo IP degli scanner", "Richieste"], esito["ip_scanner"])
    scrivi(cartella / "index.html", report.pagina("Analisi dei log di accesso", corpo, sotto))
    report.salva_json(cartella / "risultati.json", esito)
    return cartella, esito
