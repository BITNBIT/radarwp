# Sicurezza

## Segnalare un problema
Apri una [segnalazione privata](https://github.com/BITNBIT/radarwp/security/advisories/new) su GitHub. Non pubblicare i dettagli in una issue.

## Come lavora RadarWP
- **Plugin**: legge versione e impostazioni di PHP, non invia dati del sito. Scarica solo `regole/php-runtime.json` da questo repository e le release del plugin. Si disattiva con `define( 'RADARWP_SENZA_AGGIORNAMENTI', true );` in `wp-config.php`.
- **Regole**: sono dati, non codice. Plugin e programma le validano con regole rigide (schema, operatori ammessi, versioni) e le usano solo se più recenti di quelle incluse. Un file manomesso può al massimo produrre un verdetto sbagliato, non eseguire codice.
- **Sonda**: si cancella da sola dopo il primo download. Se non ci riesce lo scrive nel JSON e il programma te lo ricorda.
- **Programma**: non esegue il codice dei siti, legge soltanto. Si collega a GitHub per le regole (si disattiva con `--offline`) e ad api.wordpress.org solo con `scansiona --checksum`.

Un esito senza segnalazioni non certifica che un sito sia sicuro.
