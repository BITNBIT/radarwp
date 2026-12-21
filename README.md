![RadarWP: il tuo sito WordPress è esposto a PHP2Shell e phpAfterShell? Controllo gratuito in 1 clic](.github/copertina.png)

# RadarWP: controllo PHP2Shell, phpAfterShell e falle critiche di PHP per WordPress

**Il tuo sito è esposto a PHP2Shell (CVE-2026-109618, CVE-2026-109619), phpAfterShell (CVE-2026-126714) e alle falle critiche di PHP di dicembre 2026?**
RadarWP te lo dice in un clic con un semaforo, ti prepara il **messaggio da mandare all'hosting** con la versione esatta da chiedere e controlla se qualcuno è **già entrato**.
Gratuito, open source, in italiano. **Si aggiorna da solo** ogni giorno.

[![Test](https://github.com/BITNBIT/radarwp/actions/workflows/test.yml/badge.svg)](https://github.com/BITNBIT/radarwp/actions/workflows/test.yml)
[![Regole aggiornate ogni giorno](https://github.com/BITNBIT/radarwp/actions/workflows/regole.yml/badge.svg)](https://github.com/BITNBIT/radarwp/actions/workflows/regole.yml)
[![Ultima versione](https://img.shields.io/github/v/release/BITNBIT/radarwp?label=versione)](https://github.com/BITNBIT/radarwp/releases/latest)
[![Licenza MIT](https://img.shields.io/badge/licenza-MIT-blue)](LICENSE)

☕ [Offrimi un caffè](https://buymeacoffee.com/bitnbit) · ▶️ [YouTube @bitnbit](https://www.youtube.com/@bitnbit) · 🌐 [bitnbit.com](https://bitnbit.com)

*Free WordPress plugin and tool: checks if your PHP is vulnerable to PHP2Shell, phpAfterShell and the critical PHP flaws of late 2026, writes the request for your hosting provider and looks for signs of compromise. [English below](#-english).*

---

## Perché serve, adesso

Tra ottobre e dicembre 2026 il team di PHP ha corretto tre ondate di falle critiche:

| Data | Falle | Cosa permettono |
|---|---|---|
| 21 ottobre | **PHP2Shell**: CVE-2026-109618, CVE-2026-109619 | eseguire comandi sul server **senza password** |
| 19 novembre | **phpAfterShell** CVE-2026-126714, CVE-2026-115560, CVE-2026-129289 e altre 4 | esecuzione di codice in configurazioni comuni (sessioni su file, PHP-FPM) |
| 17 dicembre | CVE-2026-128988, CVE-2026-151070, CVE-2026-151113, CVE-2026-150630, CVE-2026-150691 | iniezione di comandi e SQL, corruzione della memoria (mod_php, JIT) |

E il **31 dicembre 2026 PHP 8.2 esce dal supporto**: da gennaio nessuna nuova falla verrà più corretta.

Queste falle stanno **dentro PHP**, non in WordPress: l'attacco avviene mentre PHP legge la richiesta, prima che WordPress parta. Per questo **Wordfence e gli altri plugin di sicurezza non possono bloccarle**. L'unica soluzione è aggiornare PHP, e sui siti in hosting lo fa l'hosting. RadarWP ti dice se devi chiederlo e ti scrive la richiesta.

## Per tutti: il plugin WordPress (3 passi, nessuna competenza tecnica)

1. Scarica **[radarwp.zip](https://github.com/BITNBIT/radarwp/releases/latest/download/radarwp.zip)**.
2. In WordPress: **Plugin → Aggiungi nuovo → Carica plugin** → scegli il file → **Installa** → **Attiva**.
3. Apri **RadarWP** nel menu a sinistra. Se il semaforo è rosso premi **Copia il messaggio** e incollalo in un ticket al tuo hosting.

![RadarWP nella bacheca di WordPress: semaforo, messaggio pronto per l'hosting e dettaglio delle vulnerabilità](docs/plugin-wordpress.png)

Cosa fa il plugin:

- 🚦 **Semaforo**: *a rischio*, *da verificare*, *tutto a posto*. Anche nella bacheca, in **Strumenti → Salute del sito** e con un avviso in alto finché il problema resta.
- ✉️ **Messaggio per l'hosting** già scritto, con la versione giusta per il tuo ramo di PHP (per esempio *8.3.38 o superiore*) e le protezioni da attivare nell'attesa. Pulsanti **Copia** e **Invia per email**.
- 🔍 **Guarda la configurazione vera**, non solo il numero di versione: FPM, mod_php o LiteSpeed, `session.upload_progress.enabled`, sessioni su file, JIT di OPcache. Ti avvisa se una protezione messa in `.user.ini` **non protegge** (deve stare nel php.ini o nel pool FPM).
- 🕵️ **Il sito è già stato violato?** Cerca file PHP negli upload (webshell), file eseguiti prima di ogni pagina (`auto_prepend_file`), amministratori creati dopo il 17/10/2026, plugin nascosti in mu-plugins, file di WordPress modificati rispetto agli originali.
- 🤖 **Ci pensa da solo**: scrivi una volta l'email dell'assistenza del tuo hosting e RadarWP manda lui la richiesta, con te in copia e un sollecito ogni 7 giorni finché non è risolto. Sugli hosting con **cPanel** cambia la versione di PHP in un clic: prova il sito con la versione nuova e, se qualcosa non va, torna indietro da solo.
- 🔄 **Si aggiorna da solo**: ogni giorno scarica le regole nuove da questo repository e ti manda un'**email se il sito diventa a rischio**. Le nuove versioni del plugin compaiono in **Bacheca → Aggiornamenti** come per qualsiasi plugin.
- 🔒 **Privacy**: nessun dato del sito viene inviato a nessuno.

Requisiti: WordPress 5.8 o successivo, PHP 7.2 o successivo (anche i PHP vecchi, cioè proprio quelli più a rischio).

## Siti senza WordPress: la sonda che si cancella da sola

Per Joomla, PrestaShop, Laravel o siti fatti a mano:

1. Scarica **[radarwp-sonda.php](https://github.com/BITNBIT/radarwp/releases/latest/download/radarwp-sonda.php)** e caricala nella cartella principale del sito (FTP o file manager).
2. Aprila dal browser: `https://tuosito.it/radarwp-sonda.php`. Scarichi un file JSON e **la sonda si cancella da sola**.
3. Trascina il JSON su `RadarWP.cmd` (vedi sotto) per il semaforo e il messaggio per l'hosting.

## Per agenzie e tecnici: il programma portatile

Scarica **RadarWP-3.0.0-portatile.zip** dalla [pagina delle release](https://github.com/BITNBIT/radarwp/releases/latest), estrailo e **trascina file o cartelle su `RadarWP.cmd`**: capisce da solo cosa fare. Windows, macOS e Linux, serve solo [Python 3.9+](https://www.python.org/downloads/), nessun pacchetto da installare.

| Comando | A cosa serve |
|---|---|
| `controlla cartella-dei-json/` | **tutti i siti dei clienti in una tabella**: esporta il JSON dal plugin (o dalla sonda) di ogni sito, mettili in una cartella, ottieni il rapporto e un messaggio per l'hosting per ciascuno |
| `controlla --php 8.3.30 --sapi fpm-fcgi` | controllo veloce senza installare niente |
| `log access.log` | cerca nei **log di accesso** gli scanner PHP2Shell, le richieste a file PHP negli upload, le pagine phpinfo esposte, le raffiche di errori 500 (anche `.gz` e cartelle intere) |
| `scansiona cartella-del-sito/ --checksum` | **segni di intrusione** su una copia o sul server: webshell, `auto_prepend_file`, file PHP negli upload, file di WordPress diversi dagli originali di wordpress.org |
| `officina prepara/verifica/pacchetto/recupera` | correggere un tema o un plugin **su una copia** con backup, impronte SHA-256 e diff, senza toccare il sito |
| `importa report.json` | rapporto leggibile da Composer audit, npm audit, PHPCS, PHPStan |

```bash
python3 radarwp.py controlla esempi/siti          # prova con 4 siti di esempio
python3 radarwp.py log /var/log/nginx/            # tutti i log della cartella
python3 radarwp.py scansiona /var/www/html --checksum
```

Codici di uscita per gli script e la CI: `0` tutto a posto, `1` da verificare, `2` a rischio, `3` errore.

![Rapporto di più siti: stato, versione di PHP e versione da chiedere all'hosting](docs/controllo-siti.png)

## Cosa controlla

| Vulnerabilità | CVE | Corretta in |
|---|---|---|
| PHP2Shell: memoria esaurita durante la richiesta | CVE-2026-109618 | 8.2.35 · 8.3.36 · 8.4.27 · 8.5.12 |
| PHP2Shell: stato di sessione riusato (upload progress) | CVE-2026-109619 | 8.2.35 · 8.3.36 · 8.4.27 · 8.5.12 |
| Sessione letta con un formato diverso | CVE-2026-115560 | 8.2.36 · 8.3.37 · 8.4.28 · 8.5.13 |
| phpAfterShell: file di sessione scritto a metà | CVE-2026-126714 | 8.2.36 · 8.3.37 · 8.4.28 · 8.5.13 |
| PHP-FPM: richiesta nascosta (request smuggling) | CVE-2026-129289 | 8.2.36 · 8.3.37 · 8.4.28 · 8.5.13 |
| Cache dei fusi orari, chiusura sessione, backtrace (8.5) | CVE-2026-129496, CVE-2026-129481, CVE-2026-129182, CVE-2026-129474 | 8.2.36 · 8.3.37 · 8.4.28 · 8.5.13 |
| Comandi di sistema con codifiche multibyte | CVE-2026-128988 | 8.2.37 · 8.3.38 · 8.4.29 · 8.5.14 · 8.6.1 |
| SQL injection con connessione gb18030 | CVE-2026-151070 | 8.2.37 · 8.3.38 · 8.4.29 · 8.5.14 · 8.6.1 |
| mod_php: ErrorDocument e virtual()/SSI | CVE-2026-151113, CVE-2026-150630 | 8.2.37 · 8.3.38 · 8.4.29 · 8.5.14 · 8.6.1 |
| OPcache JIT dopo un crash | CVE-2026-150691 | 8.2.37 · 8.3.38 · 8.4.29 · 8.5.14 · 8.6.1 |
| Fine del supporto (8.2 il 31/12/2026, 8.1 e precedenti già fuori) | – | – |

Ogni verdetto spiega il **perché**: per esempio una falla di mod_php risulta *non applicabile* su PHP-FPM, e una versione di Ubuntu o Debian con le correzioni riportate risulta *da verificare* invece che *a rischio*.

## Come si aggiorna da solo

```
php.net ──(ogni giorno, GitHub Actions)──▶ regole/php-runtime.json ──▶ plugin e programma su ogni sito
```

- Un [workflow giornaliero](.github/workflows/regole.yml) legge i rilasci ufficiali di php.net: nuove versioni, nuovi rami, nuovi rilasci di sicurezza. Se c'è una novità aggiorna le regole, esegue i test e le pubblica.
- Il plugin scarica le regole ogni giorno, le valida e ti scrive se il sito diventa a rischio. Il programma le scarica a ogni avvio (`--offline` per evitarlo).
- Le regole sono **dati, non codice**: vengono validate in modo rigido e usate solo se più recenti di quelle incluse.
- Il plugin e il programma usano due motori (PHP e Python) che i [test](tests/test_regole.py) obbligano a dare **risultati identici** su decine di combinazioni di versioni e configurazioni.

## Domande frequenti

**Basta mettere `session.upload_progress.enabled = 0`?**
No. Chiude i percorsi d'attacco conosciuti di PHP2Shell, non tutte le varianti, e non serve contro le altre falle. Va messo nel php.ini o nel pool FPM: in `.user.ini` o con `ini_set()` arriva troppo tardi. RadarWP te lo segnala.

**Ho Wordfence (o Sucuri, iThemes, All-In-One Security): sono protetto?**
Non da queste falle. Girano dentro WordPress, mentre l'attacco colpisce PHP prima. Un firewall di rete come Cloudflare (anche gratuito) blocca gli attacchi noti nell'attesa dell'aggiornamento.

**L'hosting dice che è tutto aggiornato ma RadarWP dice "da verificare".**
Debian, Ubuntu e altre distribuzioni riportano le correzioni senza cambiare il numero di versione. RadarWP lo riconosce: chiedi all'hosting di confermare che il pacchetto PHP include le CVE elencate.

**Come capisco se sono già stato attaccato?**
Nel plugin premi **Controlla i segni di intrusione**. Con accesso al server usa `log` sui log di accesso e `scansiona` sulla cartella del sito.

**È affidabile?**
RadarWP confronta la tua versione e la tua configurazione con gli avvisi ufficiali di PHP. Non attacca il sito e non sostituisce un'analisi professionale: un esito verde non certifica che il sito sia sicuro.

## 🇬🇧 English

**RadarWP checks whether a WordPress (or any PHP) site runs a PHP version exposed to PHP2Shell (CVE-2026-109618, CVE-2026-109619), phpAfterShell (CVE-2026-126714) and the other critical PHP flaws fixed in October, November and December 2026**, plus the PHP 8.2 end of life on 31 December 2026.

- **WordPress plugin**: traffic light, ready-to-send request for your hosting provider, checks for signs of compromise (PHP files in uploads, `auto_prepend_file`, new admins, modified core files), daily rule updates from GitHub, email alert, updates through the normal WordPress update screen. No site data is sent anywhere.
- **Self-deleting probe** for non-WordPress PHP sites.
- **Portable tool** (Windows, macOS, Linux, Python 3.9+, no dependencies): fleet report for agencies, access-log analysis for PHP2Shell scanners and webshells, webshell scan, safe patch workshop. Exit codes for CI.
- It reads the **real configuration**, not just the version: SAPI (FPM, mod_php, LiteSpeed), `session.upload_progress.enabled` (and whether it is only set in `.user.ini`, which does not protect), session handler, OPcache JIT, distro backports.

Install: download [radarwp.zip](https://github.com/BITNBIT/radarwp/releases/latest/download/radarwp.zip) → Plugins → Add New → Upload Plugin. The interface is in Italian.

---

**Parole chiave / Keywords:** PHP2Shell, CVE-2026-109618, CVE-2026-109619, phpAfterShell, CVE-2026-126714, CVE-2026-115560, CVE-2026-129289, CVE-2026-150691, CVE-2026-151113, vulnerabilità PHP 2026, controllo sicurezza WordPress, PHP 8.2 fine supporto, aggiornare PHP hosting, session.upload_progress.enabled, webshell WordPress, sito WordPress hackerato, check PHP vulnerability, WordPress security plugin, PHP-FPM request smuggling, PHP RCE 2026.

☕ Offrimi un caffè: https://buymeacoffee.com/bitnbit · YouTube: https://www.youtube.com/@bitnbit · Sito: https://bitnbit.com

Licenza [MIT](LICENSE) · [Sicurezza](SECURITY.md) · [Novità](CHANGELOG.md) · altri strumenti gratuiti su [github.com/BITNBIT](https://github.com/BITNBIT)
