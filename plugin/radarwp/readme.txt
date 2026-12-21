=== RadarWP - PHP2Shell, phpAfterShell e falle critiche di PHP ===
Contributors: bitnbit
Tags: security, php, php2shell, vulnerability, hosting
Requires at least: 5.8
Tested up to: 6.9
Requires PHP: 7.2
Stable tag: 3.1.0
License: MIT
License URI: https://opensource.org/licenses/MIT

Il PHP del tuo sito è esposto a PHP2Shell (CVE-2026-109618, CVE-2026-109619), phpAfterShell (CVE-2026-126714) e alle falle critiche di PHP di dicembre 2026? Semaforo in un clic e messaggio pronto per l'hosting.

== Description ==

Tra ottobre e dicembre 2026 il team di PHP ha corretto molte falle critiche che permettono di prendere il controllo di un server **senza password**. Colpiscono PHP stesso, prima che WordPress parta: **nessun plugin di sicurezza può bloccarle**. Serve aggiornare PHP, e lo fa l'hosting.

RadarWP ti dice in un clic se il tuo sito è a rischio e ti prepara il messaggio da mandare all'hosting.

* **Semaforo chiaro**: a rischio, da verificare, tutto a posto.
* **Messaggio per l'hosting già scritto**, con la versione esatta da chiedere. Copia, incolla, fatto.
* **Controlla la configurazione reale**: versione, tipo di PHP (FPM, mod_php, LiteSpeed), impostazioni come `session.upload_progress.enabled`, JIT, sessioni. Ti avvisa se una protezione messa in `.user.ini` in realtà non protegge.
* **Il sito è già stato violato?** Cerca file PHP negli upload, file eseguiti prima di ogni pagina, amministratori creati dopo il 17/10/2026, file di WordPress modificati.
* **Ci pensa da solo**: scrivi una volta l'email dell'assistenza del tuo hosting e RadarWP manda lui la richiesta quando serve. Sugli hosting con cPanel cambia la versione di PHP in un clic, prova il sito e torna indietro da solo se qualcosa non va.
* **Si aggiorna da solo**: ogni giorno scarica le regole aggiornate da GitHub e ti manda un'email se il sito diventa a rischio. Le nuove versioni del plugin compaiono in Bacheca → Aggiornamenti.
* **Privacy**: nessun dato del sito viene inviato. Il plugin scarica soltanto il file delle regole.

Vulnerabilità controllate: CVE-2026-109618, CVE-2026-109619 (PHP2Shell), CVE-2026-115560, CVE-2026-126714 (phpAfterShell), CVE-2026-129289, CVE-2026-129496, CVE-2026-129481, CVE-2026-129182, CVE-2026-129474, CVE-2026-128988, CVE-2026-151070, CVE-2026-151113, CVE-2026-150630, CVE-2026-150691 e la fine del supporto di PHP 8.2 (31/12/2026).

Codice, programma per agenzie (controllo di molti siti, analisi dei log) e sonda per siti senza WordPress: https://github.com/BITNBIT/radarwp

== Installation ==

1. Scarica `radarwp.zip` da https://github.com/BITNBIT/radarwp/releases/latest
2. Bacheca → Plugin → Aggiungi nuovo → Carica plugin → scegli il file → Installa → Attiva.
3. Apri **RadarWP** nel menu a sinistra.

== Frequently Asked Questions ==

= Basta disattivare session.upload_progress? =
No. Riduce i percorsi d'attacco conosciuti ma non chiude tutte le varianti. Serve l'aggiornamento di PHP.

= Wordfence o un altro plugin di sicurezza mi protegge? =
Non da queste falle: avvengono mentre PHP legge la richiesta, prima che qualunque plugin venga caricato. Un firewall di rete come Cloudflare riduce il rischio nell'attesa.

= L'hosting dice che è tutto aggiornato ma RadarWP dice "da verificare". =
Alcune distribuzioni Linux correggono le falle senza cambiare il numero di versione. RadarWP lo riconosce e te lo segnala: chiedi all'hosting di confermare che il pacchetto contiene le correzioni.

= Il plugin rallenta il sito? =
No. Lavora solo nella bacheca e una volta al giorno in background.

== Changelog ==

= 3.1.0 =
* Richiesta automatica all'hosting: email dell'assistenza scritta una volta, invio con il proprietario in copia e sollecito ogni 7 giorni.
* Hosting con cPanel: cambio della versione di PHP in un clic, con prova del sito e ripristino automatico.

= 3.0.0 =
* Prima versione pubblica: regole di ottobre, novembre e dicembre 2026, messaggio per l'hosting, controlli di intrusione, aggiornamento automatico da GitHub.
