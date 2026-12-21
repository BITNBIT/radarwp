<?php
/**
 * Aggiornamento automatico da GitHub.
 *
 * - Regole: ogni giorno scarica regole/php-runtime.json dal repository, lo valida
 *   e lo usa solo se è più recente di quello incluso. Sono dati, non codice.
 * - Plugin: le nuove versioni pubblicate come release su GitHub compaiono nella
 *   normale schermata Aggiornamenti di WordPress.
 *
 * Per disattivare: define( 'RADARWP_SENZA_AGGIORNAMENTI', true ); in wp-config.php.
 * Nessun dato del sito viene inviato: sono semplici download.
 */

defined( 'ABSPATH' ) || exit;

function radarwp_regole_incluse() {
	static $doc = null;
	if ( null === $doc ) {
		$json = file_get_contents( RADARWP_DIR . '/regole/php-runtime.json' ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents
		$doc  = radarwp_valida_regole( json_decode( (string) $json, true ) );
	}
	return $doc;
}

/**
 * Regole in uso: le più recenti fra quelle incluse e quelle scaricate.
 */
function radarwp_regole() {
	$incluse = radarwp_regole_incluse();
	$salvate = get_option( 'radarwp_regole', '' );
	$salvate = $salvate ? radarwp_valida_regole( json_decode( $salvate, true ) ) : null;
	if ( $salvate && ( ! $incluse || $salvate['versione'] > $incluse['versione'] ) ) {
		$salvate['_origine'] = 'github';
		return $salvate;
	}
	$incluse['_origine'] = 'incluse';
	return $incluse;
}

/**
 * Scarica le regole da GitHub.
 *
 * @param bool $forza Ignora l'intervallo minimo fra due controlli.
 * @return string Esito leggibile.
 */
function radarwp_aggiorna_regole( $forza = false ) {
	if ( defined( 'RADARWP_SENZA_AGGIORNAMENTI' ) && RADARWP_SENZA_AGGIORNAMENTI ) {
		return 'Aggiornamenti disattivati in wp-config.php.';
	}
	$ultimo = (int) get_option( 'radarwp_regole_controllo', 0 );
	if ( ! $forza && time() - $ultimo < 6 * HOUR_IN_SECONDS ) {
		return 'Controllo già eseguito di recente.';
	}
	update_option( 'radarwp_regole_controllo', time(), false );
	$risposta = wp_remote_get(
		RADARWP_URL_REGOLE,
		array(
			'timeout'             => 8,
			'limit_response_size' => 2000000,
			'user-agent'          => 'RadarWP/' . RADARWP_VERSIONE,
		)
	);
	if ( is_wp_error( $risposta ) || 200 !== (int) wp_remote_retrieve_response_code( $risposta ) ) {
		return 'GitHub non raggiungibile: restano in uso le regole attuali.';
	}
	$corpo = wp_remote_retrieve_body( $risposta );
	$doc   = radarwp_valida_regole( json_decode( $corpo, true ) );
	if ( ! $doc ) {
		return 'Il file scaricato non è valido: restano in uso le regole attuali.';
	}
	$attuali = radarwp_regole();
	if ( $doc['versione'] <= $attuali['versione'] ) {
		return 'Le regole sono già le più recenti.';
	}
	update_option( 'radarwp_regole', $corpo, false );
	return 'Regole aggiornate al ' . radarwp_data_it( $doc['aggiornate'] ) . '.';
}

/* ----------------------------------------------------------------- aggiornamento del plugin */

/**
 * Ultima release pubblicata su GitHub (in cache per 6 ore).
 *
 * @return array|null
 */
function radarwp_ultima_release() {
	$cache = get_site_transient( 'radarwp_release' );
	if ( is_array( $cache ) ) {
		return $cache ? $cache : null;
	}
	$risposta = wp_remote_get(
		'https://api.github.com/repos/' . RADARWP_REPO . '/releases/latest',
		array(
			'timeout'    => 8,
			'user-agent' => 'RadarWP/' . RADARWP_VERSIONE,
			'headers'    => array( 'Accept' => 'application/vnd.github+json' ),
		)
	);
	$dati = array();
	if ( ! is_wp_error( $risposta ) && 200 === (int) wp_remote_retrieve_response_code( $risposta ) ) {
		$json = json_decode( wp_remote_retrieve_body( $risposta ), true );
		if ( is_array( $json ) && ! empty( $json['tag_name'] ) && empty( $json['draft'] ) && empty( $json['prerelease'] ) ) {
			foreach ( isset( $json['assets'] ) ? (array) $json['assets'] : array() as $a ) {
				if ( isset( $a['name'], $a['browser_download_url'] ) && 'radarwp.zip' === $a['name']
					&& 0 === strpos( $a['browser_download_url'], 'https://github.com/' . RADARWP_REPO . '/releases/download/' ) ) {
					$dati = array(
						'versione' => ltrim( (string) $json['tag_name'], 'vV' ),
						'pacchetto' => $a['browser_download_url'],
						'note'     => isset( $json['body'] ) ? (string) $json['body'] : '',
						'data'     => isset( $json['published_at'] ) ? (string) $json['published_at'] : '',
					);
				}
			}
		}
	}
	set_site_transient( 'radarwp_release', $dati, 6 * HOUR_IN_SECONDS );
	return $dati ? $dati : null;
}

add_filter(
	'update_plugins_github.com',
	function ( $aggiornamento, $dati_plugin, $file_plugin ) {
		if ( plugin_basename( RADARWP_FILE ) !== $file_plugin || ( defined( 'RADARWP_SENZA_AGGIORNAMENTI' ) && RADARWP_SENZA_AGGIORNAMENTI ) ) {
			return $aggiornamento;
		}
		$rel = radarwp_ultima_release();
		if ( ! $rel || ! preg_match( '/^\d+\.\d+\.\d+$/', $rel['versione'] ) ) {
			return $aggiornamento;
		}
		return array(
			'id'           => 'https://github.com/' . RADARWP_REPO,
			'slug'         => 'radarwp',
			'version'      => $rel['versione'],
			'url'          => 'https://github.com/' . RADARWP_REPO,
			'package'      => version_compare( $rel['versione'], RADARWP_VERSIONE, '>' ) ? $rel['pacchetto'] : '',
			'requires_php' => '7.2',
		);
	},
	10,
	3
);

add_filter(
	'plugins_api',
	function ( $risultato, $azione, $argomenti ) {
		if ( 'plugin_information' !== $azione || ! isset( $argomenti->slug ) || 'radarwp' !== $argomenti->slug ) {
			return $risultato;
		}
		$rel = radarwp_ultima_release();
		return (object) array(
			'name'          => 'RadarWP',
			'slug'          => 'radarwp',
			'version'       => $rel ? $rel['versione'] : RADARWP_VERSIONE,
			'author'        => '<a href="https://bitnbit.com">BITNBIT</a>',
			'homepage'      => 'https://github.com/' . RADARWP_REPO,
			'requires_php'  => '7.2',
			'last_updated'  => $rel ? $rel['data'] : '',
			'download_link' => $rel ? $rel['pacchetto'] : '',
			'sections'      => array(
				'description' => '<p>Controlla se il PHP del sito è esposto a PHP2Shell, phpAfterShell e alle altre falle critiche di PHP. Semaforo, messaggio per l\'hosting, controllo dei segni di intrusione, regole aggiornate ogni giorno da GitHub.</p>',
				'changelog'   => $rel ? wpautop( esc_html( $rel['note'] ) ) : '',
			),
		);
	},
	10,
	3
);
