"""Officina: correzioni manuali sicure su una copia di un tema o plugin.

prepara  -> copia isolata con backup e impronte SHA-256 (AutoFix opzionale del BOM)
verifica -> diff fra originale e copia, controlli residui
pacchetto-> ZIP per lo staging, solo dopo una verifica senza modifiche successive
recupera -> estrae gli originali dal backup in una cartella separata
importa  -> legge report di Composer audit, npm audit, PHPCS, PHPStan o inventari RadarWP 1

Non esegue il codice del progetto e non si collega a nessun sito.
"""
import datetime as dt, difflib, hashlib, io, json, re, stat, tempfile, zipfile
from pathlib import Path

from . import report as _report
from .comuni import LAVORI

HOME = LAVORI
LIMIT = 150*1024**2
BOM = b'\xef\xbb\xbf'


def need(condition,message):
    if not condition: raise ValueError(message)


def report(title,heads,rows,subtitle):
    return _report.pagina(title,_report.tabella(heads,rows),subtitle)


def local(path):
    s=str(path)
    need(not s.startswith(('\\\\','//')) and '://' not in s,'Usa una cartella su disco locale.')
    p=Path(path).absolute()
    for part in (p,*p.parents):
        if part.exists() or part.is_symlink():
            st=part.lstat()
            need(not stat.S_ISLNK(st.st_mode) and not getattr(st,'st_file_attributes',0)&1024,'Link o junction non consentiti')
    return p.resolve()

def digest(b): return hashlib.sha256(b).hexdigest()
def manifest(files): return {k:digest(v) for k,v in files.items()}
def dumps(x): return json.dumps(x,ensure_ascii=False,indent=2)
def read_json(path):
    p=local(path)
    need(p.is_file() and p.stat().st_size<8_000_000,'JSON assente o troppo grande')
    return json.loads(p.read_text(encoding='utf-8-sig'))

def valid_name(n):
    need(n and not re.search(r'[<>:"/\\|?*\x00-\x1f\u202a-\u202e]',n) and n.rstrip('. ')==n and
         n.lower().split('.')[0] not in {'con','prn','aux','nul',*['com'+str(i) for i in range(10)],*['lpt'+str(i) for i in range(10)]},
         'Nome file non portabile')

def snapshot(root):
    root=local(root)
    need(root.is_dir(),'Cartella assente')
    files={}; size=0; seen=set()
    def walk(folder,level):
        nonlocal size
        need(level<=35,'Albero troppo profondo')
        for p in sorted(folder.iterdir()):
            valid_name(p.name)
            n=p.name.lower()
            need(n not in {'.git','.svn','.hg','node_modules','wp-config.php','wp-admin','wp-includes','wp-content','uploads','.npmrc','auth.json','id_rsa','id_ed25519','.htpasswd','php.ini','.user.ini'}
                 and not n.startswith('.env') and not n.endswith(('.sql','.pem','.key','.pfx','.bak','.zip','.gz','.log','.sqlite','.db','.p12','.7z','.rar')),
                 'Materiale escluso. Prepara una copia pulita del solo tema/plugin senza archivi, dati o segreti. Elemento: '+p.name)
            need(local(p)==p,'Percorso ambiguo')
            rel=p.relative_to(root).as_posix()
            need(rel.casefold() not in seen and len(seen)<15000,'Troppi file o nomi duplicati')
            seen.add(rel.casefold())
            if p.is_dir(): walk(p,level+1); continue
            st=p.stat()
            need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'File speciale o collegato')
            size+=st.st_size
            need(size<=LIMIT and st.st_size<=35*1024**2,'Limite 150 MiB totali, 35 MiB per file')
            files[rel]=p.read_bytes()
    walk(root,0)
    need(files,'Cartella vuota')
    return files

def classify(files):
    def header(b,label):
        return re.search(r'(?im)^[ \t/*#@]*'+label+r':[ \t]*([^\r\n]+)',b[:8192].decode('utf-8-sig','replace'))
    theme=header(files.get('style.css',b''),'Theme Name')
    plugins=[k for k,v in files.items() if '/' not in k and k.endswith('.php') and header(v,'Plugin Name')]
    need(bool(theme)+len(plugins)==1,'Seleziona un solo tema con style.css o plugin con intestazione Plugin Name.')
    return ('tema','style.css') if theme else ('plugin',plugins[0])

def inspect(files):
    kind,entry=classify(files);notes=[];fixes={}
    def add(f,line,what,action): notes.append([f,str(line),what,action])
    if kind=='tema' and not {'index.php','templates/index.html'}&files.keys():
        add(entry,1,'Template principale assente','Controllare se è un tema figlio con genitore installato.')
    if not re.search(rb'(?im)^[ \t/*#@]*Version:[ \t]*\S',files[entry][:8192]):
        add(entry,1,'Versione non dichiarata','Confermare la versione con il responsabile del rilascio.')
    for f,b in files.items():
        name=f.split('/')[-1]
        if f.endswith('.php') and b.startswith(BOM+b'<?php') and not b'__halt_compiler' in b:
            fixes[f]=b[3:]
            add(f,1,'BOM prima di PHP','AutoFix disponibile. Rimuove solo i tre byte iniziali.')
        if name in ('theme.json','block.json','composer.json','package.json','composer.lock','package-lock.json','wp-env.json'):
            try: json.loads(b.decode('utf-8-sig'))
            except json.JSONDecodeError as e: add(f,e.lineno,'JSON non valido',e.msg)
            except (UnicodeError,RecursionError): add(f,1,'JSON non leggibile','Verificare codifica e struttura.')
        if name in ('composer.json','package.json'):
            lock=['composer.lock'] if name=='composer.json' else ['package-lock.json','yarn.lock','pnpm-lock.yaml','bun.lock']
            if not any(f[:-len(name)]+l in files for l in lock):
                add(f,1,'File di blocco assente','Verificare politica di rilascio e riproducibilità delle dipendenze.')
    return notes,fixes

def archive(files,slug):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
        for f,b in files.items(): z.writestr(slug+'/'+f,b)
    return stream.getvalue()

def out(prefix):
    base=local(HOME);base.mkdir(parents=True,exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix+'-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'-',dir=base))

def write(root,name,txt):
    with (root/name).open('x',encoding='utf-8',newline='') as f:f.write(txt)

def prepare(src,site,autofix=False):
    need(site.strip() and len(site)<=100 and not any(x in site for x in '\n\r\t'),'Usa un nome breve')
    src=local(src);valid_name(src.name)
    need(not local(HOME).is_relative_to(src) and not src.is_relative_to(local(HOME)),'Scegli una copia separata da RadarWP-Lavori')
    files=snapshot(src);kind,entry=classify(files)
    notes,fixes=inspect(files)
    backup=archive(files,src.name)
    folder=out('lavoro')
    (folder/'originale.zip').write_bytes(backup)
    for k,b in files.items():
        f=folder/'copia'/k; f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(fixes.get(k,b) if autofix else b)
    info=dict(site=site,src=str(src),kind=kind,entry=entry,hashes=manifest(files),backup=digest(backup),autofix=list(fixes) if autofix else [])
    write(folder,'sessione.json',dumps(info))
    write(folder,'controlli.html',report(site+' / '+kind,['File','Riga','Osservazione','Intervento'],notes,
        f'{len(files)} file. {len(notes)} segnalazioni iniziali. Correzioni BOM eseguite sulla copia: {len(info["autofix"])}.'))
    write(folder,'esiti.json',dumps(notes))
    return folder

def load(folder):
    folder=local(folder)
    need(folder.parent==local(HOME) and folder.name.startswith('lavoro-'),'Seleziona un lavoro creato da RadarWP.')
    m=read_json(folder/'sessione.json')
    src=local(m['src']);files=snapshot(src)
    need(manifest(files)==m['hashes'],'Sorgente cambiato. Crea un nuovo lavoro aggiornato.')
    z=local(folder/'originale.zip')
    need(z.stat().st_size<LIMIT+15_000_000 and digest(z.read_bytes())==m['backup'],'Backup alterato')
    return folder,m,files

def compare(folder,pack=False):
    folder,m,files=load(folder)
    curr=snapshot(folder/'copia')
    need(files.keys()==curr.keys(),'Aggiunte o rimozioni bloccate. Rivedi manualmente la struttura.')
    need(classify(curr)==(m['kind'],m['entry']),'Intestazione o tipo cambiato')
    delta=[];rows=[]
    for f,b in files.items():
        after=curr[f]
        if b==after: continue
        need(Path(f).suffix.lower() in {'.php','.js','.css','.html','.json','.md','.txt','.scss'} and
             max(len(after),len(b))<=1024**2 and b'\x00' not in b+after and after.strip(),'Modifica non supportata: '+f)
        a,b2=[v.decode('utf-8').splitlines(keepends=True) for v in (b,after)]
        need(len(a)+len(b2)<30000,'Modifica troppo estesa')
        delta.extend(difflib.unified_diff(a,b2,'originale/'+f,'copia/'+f))
        rows.append([f,digest(b)[:12],digest(after)[:12]])
    notes,_=inspect(curr)
    need(not pack or rows,'Nessuna variazione da confezionare')
    need(not pack or not any('JSON' in x[2] for x in notes),'Risolvi i problemi JSON prima della consegna.')
    fingerprint=digest(dumps(manifest(curr)).encode())
    if pack:
        need(any(not x.is_symlink() and x.is_file() and local(x).stat().st_size==64 and x.read_text('ascii')==fingerprint for x in folder.glob('revisione-*/controllato.sha256')),
            'Copia nuova o modificata dopo il confronto. Usa prima Confronta sulla versione attuale.')
    d=Path(tempfile.mkdtemp(prefix='revisione-',dir=folder))
    write(d,'differenze.diff',''.join(delta))
    write(d,'verifica.html',report(m['site']+' / '+str(len(rows))+' file modificati',['File','Prima SHA-256','Dopo SHA-256'],rows,
             'Confronto con il sorgente. Controlli residui: '+str(len(notes))+'. Vedi residui.json. Nessuna pubblicazione.'))
    write(d,'residui.json',dumps(notes))
    if not pack:
        write(d,'controllato.sha256',fingerprint)
    if pack:
        (d/'solo-staging.zip').write_bytes(archive(curr,Path(m['src']).name))
    return d

def restore(folder):
    folder=local(folder)
    need(folder.parent==local(HOME) and folder.name.startswith('lavoro-'),'Lavoro non valido')
    m=read_json(folder/'sessione.json')
    z=local(folder/'originale.zip')
    need(z.stat().st_size<LIMIT+15_000_000 and digest(z.read_bytes())==m['backup'],'Backup alterato')
    with zipfile.ZipFile(z) as f:
        need(sum(i.file_size for i in f.infolist())<=LIMIT,'Archivio eccessivo')
        data={}
        for i in f.infolist():
            parts=i.filename.split('/')
            need(len(parts)>1 and not i.is_dir(),'Struttura non valida')
            for n in parts:valid_name(n)
            k='/'.join(parts[1:])
            need(k not in data,'Duplicato')
            data[k]=f.read(i)
    need(manifest(data)==m['hashes'],'Manifest non corrispondente')
    d=Path(tempfile.mkdtemp(prefix='recupero-',dir=folder))
    for k,v in data.items():
        p=d/k;p.parent.mkdir(exist_ok=True,parents=True)
        with p.open('xb') as f:f.write(v)
    return d

def imported(path):
    x=read_json(path);rows=[]
    need(isinstance(x,dict),'Formato JSON non riconosciuto')
    if x.get('schema')=='radarwp/1':
        title='Inventario WordPress'
        for k in ('utc','wordpress','php','environment','db','updates_utc','debug_display','file_editor'):
            rows.append(['Ambiente',k,x.get(k,'n.d.'),'Dato dichiarato dal sito'])
        for c in x['components']:
            rows.append([c['type'],c['name'],c['version'],('Versione proposta da WP '+str(c['update'])) if c.get('update') else 'Nessun dato di aggiornamento nella cache'])
    elif isinstance(x.get('vulnerabilities'),dict):
        title='Avvisi npm audit'
        for name,c in x['vulnerabilities'].items():
            rows.append([c.get('severity','n.d.'),name,c.get('range','n.d.'),'Correzione indicata' if c.get('fixAvailable') else 'Verificare il fornitore'])
    elif isinstance(x.get('advisories'),(dict,list)):
        title='Avvisi Composer'
        advisories=x['advisories']
        need(isinstance(advisories,dict) or not advisories,'Formato Composer non supportato')
        for name,group in (advisories or {}).items():
            for a in group:rows.append([a.get('severity','n.d.'),name,a.get('cve') or a.get('advisoryId'),a.get('title','')])
        for name in x.get('abandoned',{}):rows.append(['Manutenzione',name,'Abbandonato','Valutare sostituzione'])
    elif 'totals' in x and 'files' in x:
        title='Diagnostica PHP'
        for k,v in x['files'].items():
            for a in v['messages']:
                if isinstance(a,dict):rows.append([a.get('type','PHP'),Path(k.replace('\\','/')).name,a.get('line'),a.get('message')])
                else:rows.append(['PHP',Path(k.replace('\\','/')).name,'',a])
    else: raise ValueError('Atteso inventario RadarWP o report npm audit, Composer, PHPCS, PHPStan.')
    need(len(rows)<15000,'Report troppo esteso')
    d=out('report')
    write(d,'report.html',report(title,['Tipo','Voce','Valore / riga','Nota'],rows,'Importazione del report selezionato. Nessun aggiornamento eseguito. I dati possono essere incompleti o superati.'))
    write(d,'righe.json',dumps(rows))
    return d

