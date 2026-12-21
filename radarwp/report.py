"""Rapporti HTML autonomi: nessuna risorsa esterna, si stampano in PDF dal browser."""
import datetime as dt
import html
import json

from . import VERSIONE

COLORI = {"esposto": "#d63638", "possibile": "#b58300", "attenzione": "#b58300", "mitigato": "#2271b1",
          "non_applicabile": "#8c8f94", "non_interessato": "#8c8f94", "corretto": "#00a32a",
          "alta": "#d63638", "media": "#b58300", "bassa": "#2271b1", "info": "#8c8f94"}

CSS = """
*{box-sizing:border-box}body{margin:0;background:#f0f2f4;color:#1d2327;font:15px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header{background:#102a3a;color:#fff;padding:18px 5%}header b{font-size:20px;letter-spacing:-.5px}header span{color:#8fd8c3;margin-left:10px;font-size:13px}
main{max-width:1100px;margin:auto;padding:20px 16px 40px}h1{font-size:26px;margin:8px 0 4px}h2{font-size:19px;margin:0 0 10px}
.card{background:#fff;border:1px solid #dcdcde;border-radius:12px;padding:18px 22px;margin:14px 0}
.stato{display:flex;gap:18px;align-items:center}.luce{width:52px;height:52px;border-radius:50%;flex:none}
.pill{display:inline-block;padding:2px 10px;border-radius:20px;font-size:12px;font-weight:600;color:#fff;white-space:nowrap}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px 10px;border-bottom:1px solid #eee;vertical-align:top;overflow-wrap:anywhere}
th{background:#f6f7f7;font-size:13px}small,.muted{color:#646970}pre{white-space:pre-wrap;background:#f6f7f7;padding:14px;border-radius:8px;font:13px/1.5 Consolas,Menlo,monospace}
button{font:inherit;padding:9px 16px;border-radius:8px;border:0;background:#2271b1;color:#fff;font-weight:600;cursor:pointer}
details summary{cursor:pointer;color:#2271b1}a{color:#2271b1}.voce{border-left:4px solid #8c8f94;background:#f6f7f7;padding:10px 14px;margin:8px 0;border-radius:4px}
@media print{header{background:#fff;color:#000}button{display:none}.card{break-inside:avoid}}
"""

COPIA = """<script>document.querySelectorAll('[data-copia]').forEach(function(b){b.addEventListener('click',function(){
var t=document.getElementById(b.getAttribute('data-copia'));var r=document.createRange();r.selectNodeContents(t);var s=getSelection();s.removeAllRanges();s.addRange(r);
try{navigator.clipboard.writeText(t.innerText)}catch(e){document.execCommand('copy')}b.textContent='Copiato ✓';});});</script>"""


def e(x):
    return html.escape("" if x is None else str(x))


def pill(verdetto, testo):
    return '<span class="pill" style="background:%s">%s</span>' % (COLORI.get(verdetto, "#8c8f94"), e(testo))


def pagina(titolo, corpo, sottotitolo=""):
    return ("<!doctype html><html lang=\"it\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'\">"
            "<title>%s · RadarWP</title><style>%s</style><header><b>◎ RadarWP</b><span>%s · %s</span></header><main><h1>%s</h1>%s%s"
            "<p class=\"muted\">Un esito senza segnalazioni non certifica la sicurezza. Rapporto generato in locale: nessun dato è stato inviato. "
            "<a href=\"https://github.com/BITNBIT/radarwp\">github.com/BITNBIT/radarwp</a></p></main>%s</html>"
            ) % (e(titolo), CSS, e("v" + VERSIONE), e(dt.datetime.now().strftime("%d/%m/%Y %H:%M")), e(titolo),
                 '<p class="muted">%s</p>' % e(sottotitolo) if sottotitolo else "", corpo, COPIA)


def sito(r):
    from .regole import data_it
    conta = {}
    for x in r["esiti"]:
        conta[x["verdetto"]] = conta.get(x["verdetto"], 0) + 1
    c = COLORI.get(r["stato"], "#00a32a")
    out = ['<div class="card stato" style="border-left:8px solid %s"><div class="luce" style="background:%s"></div><div><h2>%s</h2>'
           '<div>PHP <b>%s</b> (%s) · %d a rischio · %d da verificare · regole del %s</div></div></div>'
           % (c, c, e(r["titolo"]), e(r["php"]), e(r["sapi"]), conta.get("esposto", 0), conta.get("possibile", 0), e(data_it(r["regole_data"])))]
    if r["ticket"]:
        out.append('<div class="card"><h2>Messaggio pronto per l\'hosting</h2><p>Copialo e incollalo in un ticket di assistenza del tuo hosting, '
                   'oppure mandalo per email. Quando ti rispondono, ripeti il controllo.</p><p><button data-copia="ticket">Copia il messaggio</button></p>'
                   '<pre id="ticket">%s</pre></div>' % e(r["ticket"]))
    else:
        out.append('<div class="card"><h2>Nessuna azione necessaria</h2><p>La versione di PHP contiene tutte le correzioni note.</p></div>')
    principali = [x for x in r["esiti"] if x["verdetto"] in ("esposto", "possibile", "attenzione", "mitigato")]
    altri = [x for x in r["esiti"] if x["verdetto"] in ("non_applicabile", "corretto")]
    corpo = _tabella_esiti(principali) if principali else "<p>Nessuna vulnerabilità aperta.</p>"
    if altri:
        corpo += '<details style="margin-top:12px"><summary>Altre %d vulnerabilità controllate che non riguardano questo sito</summary>%s</details>' % (len(altri), _tabella_esiti(altri))
    out.append('<div class="card"><h2>Dettaglio</h2>%s</div>' % corpo)
    return "".join(out)


def _tabella_esiti(esiti):
    righe = []
    for x in esiti:
        note = "".join("<br><em>%s</em>" % e(n) for n in x["note"])
        fonti = "".join('<a href="%s">%s</a><br>' % (e(f), e(f)) for f in x["fonti"])
        righe.append("<tr><td>%s</td><td><b>%s</b><br><small>%s</small></td><td>%s%s<details><summary>Spiegazione e rimedio</summary>"
                     "<p>%s</p><p><b>Cosa fare:</b> %s</p>%s</details></td></tr>"
                     % (pill(x["verdetto"], x["etichetta"]), e(x["nome"]), e(", ".join(x["cve"])), e(x["motivo"]), note,
                        e(x["spiegazione"]), e(x["cosa_fare"]), fonti))
    return "<table><tr><th>Stato</th><th>Vulnerabilità</th><th>Perché</th></tr>%s</table>" % "".join(righe)


def flotta(risultati):
    from .regole import ETICHETTE, ORDINE
    ordinati = sorted(risultati, key=lambda x: (ORDINE.index(x["stato"]), x["sito"].lower()))
    conta = {}
    for r in risultati:
        conta[r["stato"]] = conta.get(r["stato"], 0) + 1
    riepilogo = " · ".join("%d %s" % (conta[k], ETICHETTE[k].lower()) for k in ORDINE if k in conta)
    righe = []
    for r in ordinati:
        n = sum(1 for x in r["esiti"] if x["verdetto"] == "esposto")
        p = sum(1 for x in r["esiti"] if x["verdetto"] == "possibile")
        righe.append('<tr><td>%s</td><td><a href="%s">%s</a><br><small>%s</small></td><td>%s<br><small>%s</small></td><td>%d / %d</td><td>%s</td></tr>'
                     % (pill(r["stato"], ETICHETTE[r["stato"]]), e(r["_file"]), e(r["sito"]), e(r["indirizzo"]), e(r["php"]), e(r["sapi"]),
                        n, p, e(r["obiettivo"]) if r["ticket"] else "-"))
    return ('<div class="card"><h2>%d siti · %s</h2><table><tr><th>Stato</th><th>Sito</th><th>PHP</th><th>A rischio / da verificare</th>'
            '<th>Versione da chiedere</th></tr>%s</table></div>' % (len(risultati), e(riepilogo), "".join(righe)))


def segnalazioni(voci, vuoto="Nessun segnale trovato."):
    if not voci:
        return '<div class="card"><h2>%s</h2></div>' % e(vuoto)
    out = []
    for v in voci:
        el = v.get("elementi") or []
        extra = "<pre>%s</pre>" % e("\n".join(el[:200])) if el else ""
        if len(el) > 200:
            extra += "<small>… e altri %d elementi nel file JSON.</small>" % (len(el) - 200)
        out.append('<div class="voce" style="border-left-color:%s">%s <b>%s</b><br>%s%s</div>'
                   % (COLORI.get(v["livello"], "#8c8f94"), pill(v["livello"], v["livello"].upper()), e(v["titolo"]), e(v["dettaglio"]), extra))
    return '<div class="card">%s</div>' % "".join(out)


def tabella(titoli, righe):
    return '<div class="card"><table><tr>%s</tr>%s</table></div>' % (
        "".join("<th>%s</th>" % e(t) for t in titoli),
        "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % e(c) for c in r) for r in righe))


def salva_json(percorso, dati):
    percorso.write_text(json.dumps(dati, ensure_ascii=False, indent=2), encoding="utf-8")
