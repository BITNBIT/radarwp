<?php
/**
 * RadarWP Sonda - https://github.com/BITNBIT/radarwp
 *
 * Per siti PHP senza WordPress (Joomla, PrestaShop, Laravel, siti fatti a mano).
 * 1. Carica questo file nella cartella principale del sito (via FTP o file manager).
 * 2. Aprilo dal browser: https://tuosito.it/radarwp-sonda.php
 * 3. Scarica il file JSON: la sonda si cancella da sola subito dopo.
 * 4. Apri il JSON con RadarWP (trascinalo su RadarWP.cmd) per il verdetto.
 *
 * Non invia dati a nessuno, non legge database, password o file del sito.
 * Lo stesso codice raccoglie i dati anche dentro il plugin WordPress.
 *
 * Licenza MIT.
 */

if ( ! function_exists( 'radarwp_fatti' ) ) {
	/**
	 * Raccoglie le informazioni sul runtime PHP che decidono l'esposizione.
	 *
	 * @return array
	 */
	function radarwp_fatti() {
		$chiavi = array(
			'session.upload_progress.enabled',
			'session.upload_progress.name',
			'session.save_handler',
			'session.serialize_handler',
			'opcache.enable',
			'opcache.jit',
			'opcache.jit_buffer_size',
			'fatal_error_backtraces',
			'zend.exception_ignore_args',
			'error_log',
			'log_errors',
			'memory_limit',
			'post_max_size',
			'mail.force_extra_parameters',
			'auto_prepend_file',
			'auto_append_file',
			'default_charset',
		);
		$tutte = function_exists( 'ini_get_all' ) ? @ini_get_all( null, true ) : false;
		$ini   = array();
		foreach ( $chiavi as $k ) {
			if ( is_array( $tutte ) ) {
				if ( isset( $tutte[ $k ] ) && is_array( $tutte[ $k ] ) ) {
					$ini[ $k ] = array(
						'globale' => isset( $tutte[ $k ]['global_value'] ) ? (string) $tutte[ $k ]['global_value'] : '',
						'locale'  => isset( $tutte[ $k ]['local_value'] ) ? (string) $tutte[ $k ]['local_value'] : '',
					);
				} else {
					$ini[ $k ] = null;
				}
			} else {
				$v         = @ini_get( $k );
				$ini[ $k ] = false === $v ? null : array( 'locale' => (string) $v );
			}
		}
		$estensioni = array();
		foreach ( array( 'Zend OPcache', 'session', 'mysqlnd', 'mysqli', 'pdo_mysql', 'soap', 'date' ) as $e ) {
			if ( extension_loaded( $e ) ) {
				$estensioni[] = $e;
			}
		}
		$locale = function_exists( 'setlocale' ) ? @setlocale( LC_CTYPE, 0 ) : false;
		return array(
			'schema'      => 'radarwp/2',
			'generato'    => gmdate( 'Y-m-d\TH:i:s\Z' ),
			'php'         => array(
				'versione'   => PHP_VERSION,
				'sapi'       => PHP_SAPI,
				'os'         => defined( 'PHP_OS_FAMILY' ) ? PHP_OS_FAMILY : PHP_OS,
				'zts'        => (bool) ZEND_THREAD_SAFE,
				'mysqlnd'    => extension_loaded( 'mysqlnd' ),
				'estensioni' => $estensioni,
			),
			'server'      => array(
				'software' => isset( $_SERVER['SERVER_SOFTWARE'] ) ? substr( preg_replace( '/[^\x20-\x7e]/', '', (string) $_SERVER['SERVER_SOFTWARE'] ), 0, 120 ) : '',
			),
			'locale_ctype' => false === $locale ? '' : (string) $locale,
			'ini'         => $ini,
		);
	}
}

if ( ! defined( 'RADARWP_INCLUSO' ) && isset( $_SERVER['SCRIPT_FILENAME'] ) && realpath( (string) $_SERVER['SCRIPT_FILENAME'] ) === realpath( __FILE__ ) ) {
	$radarwp_dati = radarwp_fatti();
	$radarwp_host = isset( $_SERVER['HTTP_HOST'] ) ? strtolower( preg_replace( '/[^A-Za-z0-9.\-:]/', '', (string) $_SERVER['HTTP_HOST'] ) ) : '';
	$radarwp_dati['sito'] = array(
		'nome'        => $radarwp_host,
		'indirizzo'   => $radarwp_host,
		'piattaforma' => 'PHP',
	);
	if ( 'cli' === PHP_SAPI ) {
		$radarwp_dati['avviso'] = 'Eseguita da riga di comando: le impostazioni possono essere diverse da quelle del sito. Aprila dal browser per il dato reale.';
		echo json_encode( $radarwp_dati, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ), "\n";
		exit;
	}
	$radarwp_dati['sonda_eliminata'] = @unlink( __FILE__ );
	header( 'Content-Type: application/json; charset=utf-8' );
	header( 'Content-Disposition: attachment; filename="radarwp-' . ( '' !== $radarwp_host ? preg_replace( '/[^a-z0-9.\-]/', '-', $radarwp_host ) : 'sito' ) . '.json"' );
	header( 'Cache-Control: no-store, max-age=0' );
	header( 'X-Robots-Tag: noindex, nofollow' );
	header( 'X-Content-Type-Options: nosniff' );
	echo json_encode( $radarwp_dati, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE );
	exit;
}
