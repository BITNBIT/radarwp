"""Regole sulle vulnerabilità del runtime PHP e motore di valutazione.

Il motore è dichiarativo: le regole sono dati (regole/php-runtime.json) e qui si
valutano contro i "fatti" raccolti dalla sonda o dal plugin. Lo stesso algoritmo
è implementato in PHP nel plugin (plugin/radarwp/includes/motore.php): i test
verificano che i due motori diano lo stesso verdetto.
"""
import datetime as dt
import json
import re
import time
import urllib.request
from pathlib import Path

URL_REGOLE = "https://raw.githubusercontent.com/BITNBIT/radarwp/main/regole/php-runtime.json"
SCHEMA = "radarwp-regole/1"
BASE = Path(__file__).resolve().parent.parent
REGOLE_INCLUSE = BASE / "regole" / "php-runtime.json"

ORDINE = ["esposto", "possibile", "attenzione", "mitigato", "non_applicabile", "corretto", "non_interessato"]
ETICHETTE = {
    "esposto": "A rischio",
    "possibile": "Da verificare",
    "attenzione": "Attenzione",
    "mitigato": "Mitigato",
    "non_applicabile": "Non applicabile",
    "corretto": "Corretto",
    "non_interessato": "Non riguarda",
}
TITOLI = {
    "esposto": "Il sito è a rischio",
    "possibile": "Il sito potrebbe essere a rischio",
    "attenzione": "Serve un intervento a breve",
    "mitigato": "Nessun rischio noto",
    "non_applicabile": "Nessun rischio noto",
    "corretto": "Nessun rischio noto",
    "non_interessato": "Nessun rischio noto",
}
TEST = {"vero", "falso", "uguale", "in", "non_in", "contiene_uno", "byte_maggiore", "log_su_file"}
SAPI_CLI = {"cli", "phpdbg", "embed"}
SCONOSCIUTO = object()
ASSENTE = None


# ---------------------------------------------------------------- versioni

def versione(testo):
    """'8.3.6-1ubuntu1.2' -> dict con tupla confrontabile, ramo e build di distribuzione."""
    m = re.match(r"^\s*(\d+)\.(\d+)\.(\d+)(.*)$", str(testo or ""))
    if not m:
        return None
    resto = m.group(4)
    pre = bool(re.match(r"^[-.]?(alpha|beta|rc|dev)", resto, re.I))
    distro = bool(resto) and not pre
    tupla = (int(m.group(1)), int(m.group(2)), int(m.group(3)), 0 if pre else 1)
    return {"tupla": tupla, "ramo": "%s.%s" % (m.group(1), m.group(2)),
            "numero": "%s.%s.%s" % m.groups()[:3], "distro": distro, "extra": resto}


def ramo_num(ramo):
    a, b = ramo.split(".")
    return (int(a), int(b))


# ---------------------------------------------------------------- fatti

def booleano(v):
    if isinstance(v, bool):
        return v
    if v is None:
        return False
    if isinstance(v, (int, float)):
        return v != 0
    s = testo(v).strip().lower()
    if s in ("1", "on", "yes", "true"):
        return True
    if s in ("0", "off", "no", "false", "", "none"):
        return False
    try:
        return float(s) != 0
    except ValueError:
        return True


def byte(v):
    if v is None:
        return 0
    s = str(v).strip().lower()
    m = re.match(r"^(-?\d+)\s*([kmg]?)", s)
    if not m:
        return 0
    n = int(m.group(1))
    return n * {"": 1, "k": 1024, "m": 1024 ** 2, "g": 1024 ** 3}[m.group(2)]


def ini_effettivo(fatti, chiave):
    """Valore che vale davvero all'inizio della richiesta.

    Con mod_php le impostazioni di Apache per cartella valgono prima di leggere la
    richiesta, quindi conta il valore locale. Con FPM/CGI conta il valore globale
    (php.ini e pool): .user.ini e ini_set() arrivano troppo tardi per proteggere.
    """
    ini = fatti.get("ini")
    if not isinstance(ini, dict) or chiave not in ini:
        return SCONOSCIUTO
    voce = ini[chiave]
    if voce is None:
        return ASSENTE
    if isinstance(voce, dict):
        sapi = str(fatti.get("php", {}).get("sapi", "")).lower()
        if sapi == "apache2handler" and "locale" in voce:
            return voce.get("locale")
        if "globale" in voce:
            return voce.get("globale")
        return voce.get("locale")
    return voce


def fatto(fatti, nome):
    if nome.startswith("ini."):
        return ini_effettivo(fatti, nome[4:])
    parti = nome.split(".")
    nodo = fatti
    for p in parti:
        if not isinstance(nodo, dict) or p not in nodo:
            return SCONOSCIUTO
        nodo = nodo[p]
    return nodo


def condizione(c, fatti):
    """True, False oppure None (non si può sapere)."""
    if "una_di" in c:
        esiti = [condizione(x, fatti) for x in c["una_di"]]
        if True in esiti:
            return True
        if None in esiti:
            return None
        return False
    v = fatto(fatti, c["fatto"])
    if v is SCONOSCIUTO:
        return None
    t = c["test"]
    atteso = c.get("valore")
    s = testo(v).strip().lower()
    if t == "vero":
        return booleano(v)
    if t == "falso":
        return not booleano(v)
    if t == "uguale":
        return v is not None and s == str(atteso).lower()
    if t == "in":
        return v is not None and s in [str(x).lower() for x in atteso]
    if t == "non_in":
        return v is not None and s not in [str(x).lower() for x in atteso]
    if t == "contiene_uno":
        return v is not None and any(str(x).lower() in s for x in atteso)
    if t == "byte_maggiore":
        return v is not None and byte(v) > int(atteso)
    if t == "log_su_file":
        return v is not None and s not in ("", "syslog")
    raise ValueError("Test sconosciuto: %s" % t)


def testo(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "1" if v else ""
    return str(v)


def chiavi_ini(regola):
    out = []

    def raccogli(c):
        if "una_di" in c:
            for x in c["una_di"]:
                raccogli(x)
        elif c.get("fatto", "").startswith("ini."):
            out.append(c["fatto"][4:])

    for c in regola.get("condizioni", []) + regola.get("mitigazioni", []):
        raccogli(c)
    return out


# ---------------------------------------------------------------- valutazione

def _esito(r, verdetto, motivo, note=None, corretta=None):
    return {"id": r["id"], "nome": r["nome"], "cve": r.get("cve", []), "gravita": r.get("gravita", ""),
            "verdetto": verdetto, "etichetta": ETICHETTE[verdetto], "motivo": motivo, "note": note or [],
            "spiegazione": r.get("spiegazione", ""), "cosa_fare": r.get("cosa_fare", ""),
            "fonti": r.get("fonti", []), "corretta_in": corretta}


def data_it(iso):
    a, m, g = iso.split("-")
    return "%s/%s/%s" % (g, m, a)


def valuta_regola(r, fatti, doc, oggi):
    pv = fatto(fatti, "php.versione")
    v = versione("" if pv is SCONOSCIUTO or pv is None else pv)
    if not v:
        return _esito(r, "possibile", "Versione di PHP non indicata.")
    rami = doc["rami"]
    noti = sorted(rami, key=ramo_num)
    if r.get("tipo") == "supporto":
        info = rami.get(v["ramo"])
        if info:
            fine = dt.date.fromisoformat(info["fine_supporto"])
            if oggi > fine:
                return _esito(r, "esposto", "PHP %s non riceve più correzioni di sicurezza dal %s." % (v["ramo"], data_it(info["fine_supporto"])))
            if (fine - oggi).days <= 60:
                return _esito(r, "attenzione", "PHP %s smette di ricevere correzioni il %s: pianifica il passaggio a una versione più recente." % (v["ramo"], data_it(info["fine_supporto"])))
            return _esito(r, "corretto", "PHP %s riceve correzioni fino al %s." % (v["ramo"], data_it(info["fine_supporto"])))
        if ramo_num(v["ramo"]) < ramo_num(noti[0]):
            return _esito(r, "esposto", "PHP %s è fuori supporto: nessuna correzione di sicurezza." % v["ramo"])
        return _esito(r, "corretto", "PHP %s è più recente delle versioni note." % v["ramo"])

    sapi = fatto(fatti, "php.sapi")
    if r.get("solo_web") and sapi is not SCONOSCIUTO and str(sapi).lower() in SAPI_CLI:
        return _esito(r, "non_applicabile", "PHP da riga di comando: la falla riguarda le richieste web.")

    corretta_in = r.get("corretta_in", {})
    fuori_supporto = False
    if v["ramo"] in corretta_in:
        fix = versione(corretta_in[v["ramo"]])
        if v["tupla"] >= fix["tupla"]:
            return _esito(r, "corretto", "Corretta in PHP %s: la tua versione %s la include." % (corretta_in[v["ramo"]], v["numero"]), corretta=corretta_in[v["ramo"]])
        base = "PHP %s non contiene la correzione (serve %s o superiore)." % (v["numero"], corretta_in[v["ramo"]])
    else:
        tutti = sorted(set(noti) | set(corretta_in), key=ramo_num)
        if ramo_num(v["ramo"]) > ramo_num(tutti[-1]):
            return _esito(r, "corretto", "PHP %s è più recente delle versioni interessate." % v["ramo"])
        if ramo_num(v["ramo"]) >= ramo_num(noti[0]):
            return _esito(r, "non_interessato", "Non riguarda PHP %s." % v["ramo"])
        if r.get("rami_vecchi", "possibile") == "no":
            return _esito(r, "non_interessato", "Non riguarda PHP %s." % v["ramo"])
        fuori_supporto = True
        base = "PHP %s è fuori supporto: questa falla non verrà mai corretta." % v["ramo"]

    note = []
    esiti = [(c, condizione(c, fatti)) for c in r.get("condizioni", [])]
    falsi = [c for c, e in esiti if e is False]
    ignoti = [c for c, e in esiti if e is None]
    if falsi:
        verdetto = "non_applicabile"
        motivo = base + " Manca una condizione necessaria: " + falsi[0].get("testo", "") + "."
        note.append("Aggiorna comunque PHP: la configurazione può cambiare.")
    elif ignoti:
        verdetto = "possibile"
        motivo = base + " Da verificare: " + "; ".join(c.get("testo", "") for c in ignoti) + "."
    else:
        verdetto = "esposto"
        motivo = base
    if fuori_supporto and r.get("rami_vecchi") == "possibile" and verdetto == "esposto":
        verdetto = "possibile"
        motivo += " Il team di PHP non indica se il ramo è interessato."

    if verdetto in ("esposto", "possibile"):
        for m in r.get("mitigazioni", []):
            if condizione(m, fatti) is True:
                if m.get("efficacia") == "piena":
                    verdetto = "mitigato"
                    motivo = base + " Protezione attiva: " + m.get("testo", "") + "."
                    break
                note.append("Mitigazione parziale attiva: " + m.get("testo", ""))
                if verdetto == "esposto":
                    verdetto = "possibile"

    if v["distro"] and verdetto in ("esposto", "possibile") and not fuori_supporto:
        note.append("Versione di una distribuzione (%s): la correzione potrebbe essere stata riportata senza cambiare numero. Controlla il changelog del pacchetto." % v["extra"].strip("-+~"))
        if verdetto == "esposto":
            verdetto = "possibile"

    sapi_s = "" if sapi is SCONOSCIUTO else str(sapi).lower()
    ini = fatti.get("ini") if isinstance(fatti.get("ini"), dict) else {}
    for k in chiavi_ini(r):
        voce = ini.get(k)
        if isinstance(voce, dict) and sapi_s != "apache2handler" and "locale" in voce and "globale" in voce \
                and testo(voce["locale"]) != testo(voce["globale"]):
            note.append("%s vale %s solo per cartella (.user.ini o ini_set): non protegge, va impostato nel php.ini o nel pool PHP-FPM." % (k, testo(voce["locale"]) if testo(voce["locale"]) != "" else "0"))
    return _esito(r, verdetto, motivo, note, corretta_in.get(v["ramo"]))


def peggiore(verdetti):
    vv = [x for x in verdetti if x != "non_interessato"] or ["corretto"]
    return min(vv, key=ORDINE.index)


def obiettivo(fatti, doc, oggi):
    v = versione(fatti.get("php", {}).get("versione"))
    rami = doc["rami"]
    if v and v["ramo"] in rami:
        fine = dt.date.fromisoformat(rami[v["ramo"]]["fine_supporto"])
        if (fine - oggi).days > 60:
            return rami[v["ramo"]]["ultima"]
    return rami[doc.get("consigliata", sorted(rami, key=ramo_num)[-1])]["ultima"]


def valuta(fatti, doc=None, oggi=None):
    doc = doc or carica_regole(offline=True)
    oggi = oggi or dt.date.today()
    esiti = [valuta_regola(r, fatti, doc, oggi) for r in doc["regole"]]
    esiti.sort(key=lambda e: ORDINE.index(e["verdetto"]))
    stato = peggiore([e["verdetto"] for e in esiti])
    sito = fatti.get("sito", {}) if isinstance(fatti.get("sito"), dict) else {}
    return {"sito": sito.get("nome") or sito.get("indirizzo") or "Sito senza nome",
            "indirizzo": sito.get("indirizzo", ""), "php": fatti.get("php", {}).get("versione", "?"),
            "sapi": fatti.get("php", {}).get("sapi", "?"), "stato": stato, "titolo": TITOLI[stato],
            "obiettivo": obiettivo(fatti, doc, oggi), "esiti": esiti,
            "regole_versione": doc.get("versione"), "regole_data": doc.get("aggiornate"),
            "ticket": ticket(fatti, esiti, doc, oggi)}


def ticket(fatti, esiti, doc, oggi):
    gravi = [e for e in esiti if e["verdetto"] in ("esposto", "possibile", "attenzione")]
    if not gravi:
        return ""
    sito = (fatti.get("sito") or {}).get("indirizzo") or (fatti.get("sito") or {}).get("nome") or "il mio sito"
    php = fatti.get("php", {})
    righe = ["Oggetto: aggiornamento di sicurezza PHP urgente per %s" % sito, "",
             "Buongiorno,",
             "il sito %s usa PHP %s (%s). Questa versione è interessata da vulnerabilità corrette dal team di PHP:" % (sito, php.get("versione", "?"), php.get("sapi", "?")), ""]
    for e in gravi:
        righe.append("- %s%s" % (e["nome"], " (" + ", ".join(e["cve"]) + ")" if e["cve"] else ""))
    righe += ["", "Vi chiedo di:", "1. aggiornare PHP alla versione %s o superiore e riavviare PHP;" % obiettivo(fatti, doc, oggi)]
    n = 2
    ids = {e["id"] for e in gravi}
    up = ini_effettivo(fatti, "session.upload_progress.enabled")
    if ids & {"php2shell-upload-progress", "upload-progress-serializer", "phpaftershell"} and (up is SCONOSCIUTO or booleano(up)):
        righe.append("%d. fino all'aggiornamento, impostare session.upload_progress.enabled = 0 nel php.ini o nel pool PHP-FPM (non in .user.ini);" % n)
        n += 1
    if "fpm-request-smuggling" in ids:
        righe.append("%d. verificare che il riuso delle connessioni FastCGI sia disattivato (nginx fastcgi_keep_conn off, Apache enablereuse=off);" % n)
        n += 1
    righe.append("%d. confermarmi la versione installata quando l'intervento è completato." % n)
    righe += ["", "Grazie.", "", "Controllo eseguito con RadarWP (regole del %s): https://github.com/BITNBIT/radarwp" % data_it(doc["aggiornate"])]
    return "\n".join(righe)


# ---------------------------------------------------------------- caricamento e aggiornamento

def valida(doc):
    def need(cond, msg):
        if not cond:
            raise ValueError("Regole non valide: " + msg)

    need(isinstance(doc, dict) and doc.get("schema") == SCHEMA, "schema")
    need(isinstance(doc.get("versione"), int), "versione")
    need(re.match(r"^\d{4}-\d{2}-\d{2}$", str(doc.get("aggiornate", ""))), "data")
    rami = doc.get("rami")
    need(isinstance(rami, dict) and 0 < len(rami) < 50, "rami")
    for k, v in rami.items():
        need(re.match(r"^\d+\.\d+$", k) and isinstance(v, dict), "ramo " + str(k))
        dt.date.fromisoformat(v["fine_supporto"])
        need(versione(v["ultima"]) is not None, "ultima " + k)
    need(doc.get("consigliata", next(iter(rami))) in rami, "consigliata")
    regole = doc.get("regole")
    need(isinstance(regole, list) and 0 < len(regole) <= 500, "regole")
    ids = set()

    def cond(c):
        need(isinstance(c, dict), "condizione")
        if "una_di" in c:
            need(isinstance(c["una_di"], list) and c["una_di"], "una_di")
            for x in c["una_di"]:
                cond(x)
            return
        need(isinstance(c.get("fatto"), str) and re.match(r"^[a-z_]+(\.[A-Za-z0-9_.]+)?$", c["fatto"]), "fatto")
        need(c.get("test") in TEST, "test " + str(c.get("test")))

    for r in regole:
        need(isinstance(r, dict) and re.match(r"^[a-z0-9-]{1,64}$", str(r.get("id", ""))), "id")
        need(r["id"] not in ids, "id duplicato")
        ids.add(r["id"])
        need(isinstance(r.get("nome"), str) and len(r["nome"]) < 200, "nome")
        for campo in ("spiegazione", "cosa_fare"):
            need(isinstance(r.get(campo, ""), str) and len(r.get(campo, "")) < 2000, campo)
        need(isinstance(r.get("cve", []), list), "cve")
        if r.get("tipo") == "supporto":
            continue
        need(r.get("tipo") is None, "tipo")
        ci = r.get("corretta_in")
        need(isinstance(ci, dict) and ci, "corretta_in " + r["id"])
        for k, v in ci.items():
            need(re.match(r"^\d+\.\d+$", k) and versione(v) and versione(v)["ramo"] == k, "corretta_in " + r["id"])
        need(r.get("rami_vecchi", "possibile") in ("si", "possibile", "no"), "rami_vecchi")
        for c in r.get("condizioni", []):
            cond(c)
        for m in r.get("mitigazioni", []):
            cond(m)
            need(m.get("efficacia") in ("piena", "parziale"), "efficacia")
    return doc


def _leggi(p):
    try:
        return valida(json.loads(Path(p).read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def cartella_cache():
    return Path.home() / "RadarWP-Lavori" / "cache"


def carica_regole(offline=False, url=URL_REGOLE, timeout=6, cache=None):
    """Regole più recenti fra: incluse, cache locale, GitHub (se online)."""
    candidati = []
    inclusa = _leggi(REGOLE_INCLUSE)
    if inclusa:
        candidati.append(("incluse", inclusa))
    cache = Path(cache) if cache else cartella_cache() / "php-runtime.json"
    salvata = _leggi(cache) if cache.is_file() else None
    if salvata:
        candidati.append(("cache", salvata))
    vecchia = not cache.is_file() or time.time() - cache.stat().st_mtime > 6 * 3600
    if not offline and vecchia:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "RadarWP"})
            with urllib.request.urlopen(req, timeout=timeout) as risposta:
                dati = risposta.read(2_000_000)
            nuova = valida(json.loads(dati.decode("utf-8")))
            candidati.append(("github", nuova))
            cache.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache.with_suffix(".tmp")
            tmp.write_bytes(dati)
            tmp.replace(cache)
        except Exception:
            pass
    if not candidati:
        raise ValueError("Nessun file di regole valido disponibile.")
    origine, doc = max(candidati, key=lambda x: x[1]["versione"])
    doc = dict(doc)
    doc["_origine"] = origine
    return doc
