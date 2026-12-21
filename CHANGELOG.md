# Changelog

## [3.1.0] - 2026-12-21

- **Richiesta automatica all'hosting**: l'email dell'assistenza si scrive una volta; quando il sito diventa a rischio RadarWP manda da solo la richiesta con il proprietario in copia, e un sollecito ogni 7 giorni finché il problema resta (al massimo 3).
- **Cambio di PHP in un clic sugli hosting cPanel**: RadarWP cambia la riga del file .htaccess, apre il sito con la versione nuova e, se non risponde come previsto, rimette subito il file com'era. Pulsante «Torna alla versione di prima».

## [3.0.0] - 2026-12-21

Prima versione pubblica di RadarWP 3.

- **Plugin WordPress**: semaforo, messaggio pronto per l'hosting, dettaglio delle vulnerabilità, controllo dei segni di intrusione, rapporto JSON per il tecnico, avviso in bacheca, test in Salute del sito, email quando il sito diventa a rischio.
- **Regole** per PHP2Shell (CVE-2026-109618, CVE-2026-109619), CVE-2026-115560, phpAfterShell (CVE-2026-126714) e le altre falle critiche di novembre, le cinque falle critiche del 17 dicembre 2026 e la fine del supporto di PHP 8.2.
- **Aggiornamento automatico**: regole scaricate ogni giorno da GitHub, nuove versioni del plugin in Bacheca → Aggiornamenti, workflow giornaliero che legge i rilasci di php.net.
- **Sonda** che si cancella da sola per i siti PHP senza WordPress.
- **Programma portatile** (Windows, macOS, Linux): controllo di molti siti, analisi dei log di accesso, ricerca di webshell, officina per correggere temi e plugin su una copia.
- Stesso motore di valutazione in PHP e in Python, con test che verificano risultati identici.
