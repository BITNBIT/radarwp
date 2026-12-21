"""Ricerca dei segni di intrusione in una copia del sito o direttamente sul server.

Sola lettura. Funziona su WordPress e su qualsiasi sito PHP. Con --checksum confronta
i file di WordPress con le impronte ufficiali di api.wordpress.org.
"""
import datetime as dt
import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from . import report
from .comuni import cartella_uscita, scrivi

ESEGUIBILI = re.compile(r"\.(php\d?|phtml|phar|pht|phps|pgif|shtml)$", re.I)
INNOCUO = re.compile(r"^\s*(<\?php)?\s*(\?>)?\s*$", re.I)
FIRME = [
    ("alta", re.compile(r"eval\s*\(\s*(base64_decode|gzinflate|gzuncompress|gzdecode|str_rot13)\s*\(", re.I), "esegue codice nascosto (eval di testo codificato)"),
    ("alta", re.compile(r"\b(eval|assert|system|exec|shell_exec|passthru|popen|proc_open)\s*\(\s*(stripslashes\s*\(\s*)?\$_(POST|GET|REQUEST|COOKIE|SERVER)\b", re.I), "esegue direttamente dati inviati dal visitatore"),
    ("alta", re.compile(r"preg_replace\s*\(\s*['\"]([^\w\s])[^'\"]*\1[a-z]*e[a-z]*['\"]", re.I), "preg_replace con modificatore /e (esecuzione di codice)"),
    ("alta", re.compile(r"FilesMan|b374k|c99shell|r57shell|wso_version|WSO\s+\d\.\d", re.I), "firma di una webshell nota"),
    ("media", re.compile(r"\$_(POST|GET|REQUEST|COOKIE)\s*\[[^\]\n]{1,40}\]\s*\(", re.I), "chiama una funzione il cui nome arriva dal visitatore"),
    ("media", re.compile(r"create_function\s*\([^;\n]{0,200}\$_(POST|GET|REQUEST|COOKIE)", re.I), "crea codice con dati del visitatore"),
    ("media", re.compile(r"(move_uploaded_file|file_put_contents|fwrite)\s*\([^;\n]{0,160}\$_(POST|GET|REQUEST|FILES)[^;\n]{0,160}\.ph", re.I), "scrive file PHP con dati del visitatore"),
]
ESCLUSI = {".git", "node_modules", ".svn", ".hg", "vendor-bin"}
MAX_FILE = 3 * 1024 * 1024


def percorsi(radice, limite=300000):
    stack = [radice]
    n = 0
    while stack:
        d = stack.pop()
        try:
            voci = sorted(d.iterdir())
        except OSError:
            continue
        for p in voci:
            if p.is_symlink():
                continue
            if p.is_dir():
                if p.name not in ESCLUSI:
                    stack.append(p)
                continue
            n += 1
            if n > limite:
                return
            yield p


def versione_wp(radice):
    f = radice / "wp-includes" / "version.php"
    if not f.is_file():
        return None, None
    t = f.read_text(encoding="utf-8", errors="replace")
    v = re.search(r"\$wp_version\s*=\s*'([^']+)'", t)
    loc = re.search(r"\$wp_local_package\s*=\s*'([^']+)'", t)
    return (v.group(1) if v else None), (loc.group(1) if loc else "en_US")


def impronte_wp(versione, locale, timeout=15):
    for loc in dict.fromkeys([locale, "en_US"]):
        url = "https://api.wordpress.org/core/checksums/1.0/?" + urllib.parse.urlencode({"version": versione, "locale": loc})
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "RadarWP"}), timeout=timeout) as r:
                dati = json.loads(r.read(5_000_000).decode("utf-8"))
            if isinstance(dati.get("checksums"), dict) and dati["checksums"]:
                c = dati["checksums"]
                return c.get(versione, c) if versione in c else c
        except Exception:
            continue
    return None


def scansiona(radice, dal=dt.date(2026, 10, 17), checksum=False):
    radice = Path(radice).resolve()
    if not radice.is_dir():
        raise ValueError("Cartella non trovata: %s" % radice)
    limite = dt.datetime.combine(dal, dt.time()).timestamp()
    in_upload, regole_upload, prepend, firme, recenti, mu = [], [], [], {}, [], []
    contati = 0
    for p in percorsi(radice):
        contati += 1
        rel = p.relative_to(radice).as_posix()
        basso = rel.lower()
        nell_upload = "/uploads/" in "/" + basso
        try:
            st = p.stat()
        except OSError:
            continue
        if ESEGUIBILI.search(p.name):
            if nell_upload:
                testo = p.read_bytes()[:400].decode("utf-8", "replace") if st.st_size <= 400 else None
                pulito = testo is not None and INNOCUO.match(re.sub(r"(//|#)[^\n]*|/\*.*?\*/", "", testo, flags=re.S))
                if not pulito:
                    in_upload.append("%s (%s)" % (rel, dt.datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y")))
            if st.st_size <= MAX_FILE:
                testo = p.read_bytes().decode("utf-8", "replace")
                for livello, rx, desc in FIRME:
                    m = rx.search(testo)
                    if m:
                        riga = testo.count("\n", 0, m.start()) + 1
                        firme.setdefault(livello, []).append("%s:%d  %s" % (rel, riga, desc))
                        break
            if basso.startswith(("wp-admin/", "wp-includes/")) and st.st_mtime >= limite:
                recenti.append("%s (%s)" % (rel, dt.datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M")))
            if basso.startswith("wp-content/mu-plugins/"):
                mu.append("%s (%s)" % (rel, dt.datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y")))
        elif p.name.lower() in (".htaccess", ".user.ini", "php.ini") and st.st_size <= 1_000_000:
            t = p.read_bytes().decode("utf-8", "replace")
            for m in re.finditer(r"auto_(prepend|append)_file\s*=?\s*[\"']?([^\"'\s]+)", t, re.I):
                prepend.append("%s: %s" % (rel, m.group(2)))
            if nell_upload and re.search(r"(SetHandler|AddHandler|AddType|ForceType)[^\n]*(php|x-httpd)|php_value|php_flag", t, re.I):
                regole_upload.append(rel)

    voci = []

    def voce(livello, titolo, dettaglio, elementi):
        voci.append({"livello": livello, "titolo": titolo, "dettaglio": dettaglio, "elementi": elementi})

    if in_upload:
        voce("alta", "File PHP nella cartella degli upload (%d)" % len(in_upload), "Nella cartella delle immagini non dovrebbero esserci programmi PHP: è il nascondiglio tipico di una webshell.", in_upload)
    if regole_upload:
        voce("alta", "Regole che rendono eseguibili i file negli upload", "Un .htaccess o .user.ini negli upload che cambia come vengono eseguiti i file.", regole_upload)
    sospetti = [x for x in prepend if "wordfence-waf.php" not in x.lower()]
    if sospetti:
        voce("alta", "File eseguito prima di ogni pagina", "auto_prepend_file/auto_append_file impostato in un file di configurazione. Se non l'hai messo tu o il tuo firewall, è un segno di intrusione.", sospetti)
    if len(prepend) > len(sospetti):
        voce("info", "Firewall di Wordfence caricato prima del sito", "Normale se usi Wordfence.", [x for x in prepend if x not in sospetti])
    if firme.get("alta"):
        voce("alta", "Codice tipico delle webshell (%d file)" % len(firme["alta"]), "Istruzioni che quasi solo i programmi degli intrusi usano. Apri i file e verifica.", firme["alta"])
    if firme.get("media"):
        voce("media", "Codice sospetto da verificare (%d file)" % len(firme["media"]), "Costrutti rischiosi che a volte usano anche plugin legittimi.", firme["media"])
    if recenti:
        voce("media", "File di WordPress modificati dopo il %s (%d)" % (dal.strftime("%d/%m/%Y"), len(recenti)), "Normale dopo un aggiornamento di WordPress; altrimenti da controllare. Ha senso solo eseguendo la scansione sul server.", recenti)
    if mu:
        voce("info", "Plugin obbligatori (mu-plugins)", "Si caricano sempre e non compaiono nella lista dei plugin: verifica di riconoscerli.", mu)

    ver, loc = versione_wp(radice)
    if checksum:
        if not ver:
            voce("info", "Integrità di WordPress non verificata", "Non è un'installazione di WordPress (manca wp-includes/version.php).", [])
        else:
            imp = impronte_wp(ver, loc)
            if not imp:
                voce("info", "Integrità di WordPress non verificata", "Impossibile scaricare le impronte di WordPress %s da api.wordpress.org." % ver, [])
            else:
                modificati, estranei = [], []
                for f, md5 in imp.items():
                    if f.startswith("wp-content/"):
                        continue
                    q = radice / f
                    if q.is_file() and hashlib.md5(q.read_bytes()).hexdigest() != md5:
                        modificati.append(f)
                for cart in ("wp-admin", "wp-includes"):
                    base = radice / cart
                    if base.is_dir():
                        for q in percorsi(base):
                            r = q.relative_to(radice).as_posix()
                            if ESEGUIBILI.search(q.name) and r not in imp:
                                estranei.append(r)
                if modificati:
                    voce("alta", "File di WordPress modificati (%d)" % len(modificati), "Diversi dagli originali di wordpress.org: reinstalla WordPress.", modificati)
                if estranei:
                    voce("alta", "File PHP estranei in wp-admin o wp-includes (%d)" % len(estranei), "Non fanno parte di WordPress %s." % ver, estranei)
                if not modificati and not estranei:
                    voce("info", "File di WordPress integri", "wp-admin e wp-includes corrispondono a WordPress %s." % ver, [])
    voci.sort(key=lambda v: ["alta", "media", "bassa", "info"].index(v["livello"]))
    return {"cartella": str(radice), "file": contati, "wordpress": ver, "dal": dal.isoformat(), "voci": voci}


def esegui(radice, dal=dt.date(2026, 10, 17), checksum=False, uscita=None):
    esito = scansiona(radice, dal, checksum)
    cartella = cartella_uscita("scansione", uscita)
    sotto = "%s · %d file controllati%s" % (esito["cartella"], esito["file"], " · WordPress " + esito["wordpress"] if esito["wordpress"] else "")
    scrivi(cartella / "index.html", report.pagina("Segni di intrusione", report.segnalazioni(esito["voci"], "Nessun segno di intrusione trovato."), sotto))
    report.salva_json(cartella / "risultati.json", esito)
    return cartella, esito
