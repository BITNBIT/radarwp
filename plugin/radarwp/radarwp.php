<?php
/**
 * Plugin Name:       RadarWP
 * Plugin URI:        https://github.com/BITNBIT/radarwp
 * Description:       Controlla in un clic se il PHP del tuo sito è esposto a PHP2Shell, phpAfterShell e alle falle critiche di PHP del 2026. Semaforo chiaro, messaggio pronto per l'hosting, controllo dei segni di intrusione. Regole aggiornate ogni giorno.
 * Version:           3.1.0
 * Requires at least: 5.8
 * Requires PHP:      7.2
 * Author:            BITNBIT
 * Author URI:        https://bitnbit.com
 * License:           MIT
 * License URI:       https://opensource.org/licenses/MIT
 * Text Domain:       radarwp
 * Update URI:        https://github.com/BITNBIT/radarwp
 */

defined( 'ABSPATH' ) || exit;

define( 'RADARWP_VERSIONE', '3.1.0' );
define( 'RADARWP_FILE', __FILE__ );
define( 'RADARWP_DIR', __DIR__ );
define( 'RADARWP_REPO', 'BITNBIT/radarwp' );
define( 'RADARWP_URL_REGOLE', 'https://raw.githubusercontent.com/BITNBIT/radarwp/main/regole/php-runtime.json' );
define( 'RADARWP_DATA_ATTACCHI', '2026-10-17' );

if ( ! defined( 'RADARWP_INCLUSO' ) ) {
	define( 'RADARWP_INCLUSO', true );
}
require_once RADARWP_DIR . '/includes/radarwp-sonda.php';
require_once RADARWP_DIR . '/includes/motore.php';
require_once RADARWP_DIR . '/includes/aggiornamenti.php';
require_once RADARWP_DIR . '/includes/controlli.php';
require_once RADARWP_DIR . '/includes/pagina.php';
require_once RADARWP_DIR . '/includes/automatico.php';

/**
 * Chi può vedere e usare RadarWP.
 */
function radarwp_puo() {
	if ( is_multisite() && ! is_super_admin() ) {
		return false;
	}
	return current_user_can( 'manage_options' );
}

/**
 * Fatti del runtime arricchiti con i dati di WordPress.
 */
function radarwp_fatti_wp() {
	global $wpdb, $wp_version;
	$fatti         = radarwp_fatti();
	$fatti['sito'] = array(
		'nome'        => wp_specialchars_decode( get_bloginfo( 'name' ), ENT_QUOTES ),
		'indirizzo'   => (string) wp_parse_url( home_url(), PHP_URL_HOST ),
		'piattaforma' => 'WordPress ' . $wp_version,
	);
	$fatti['db']   = array( 'charset' => isset( $wpdb->charset ) ? (string) $wpdb->charset : '' );
	/**
	 * Permette di correggere i dati raccolti (per esempio dietro un proxy che nasconde la SAPI).
	 *
	 * @param array $fatti Dati del runtime.
	 */
	return apply_filters( 'radarwp_fatti', $fatti );
}

/**
 * Risultato della valutazione, calcolato una volta per richiesta.
 */
function radarwp_risultato( $forza = false ) {
	static $cache = null;
	if ( null === $cache || $forza ) {
		$cache = radarwp_valuta( radarwp_fatti_wp(), radarwp_regole(), gmdate( 'Y-m-d' ) );
	}
	return $cache;
}

register_activation_hook(
	__FILE__,
	function () {
		if ( ! wp_next_scheduled( 'radarwp_giornaliero' ) ) {
			wp_schedule_event( time() + 300, 'daily', 'radarwp_giornaliero' );
		}
		add_option( 'radarwp_avvisi_email', '1' );
	}
);

register_deactivation_hook(
	__FILE__,
	function () {
		wp_clear_scheduled_hook( 'radarwp_giornaliero' );
	}
);

add_action( 'radarwp_giornaliero', 'radarwp_lavoro_giornaliero' );

/**
 * Ogni giorno: scarica le regole nuove e avvisa via email se il sito diventa a rischio.
 */
function radarwp_lavoro_giornaliero() {
	radarwp_aggiorna_regole( true );
	$r     = radarwp_risultato( true );
	$prima = get_option( 'radarwp_ultimo_stato', '' );
	update_option( 'radarwp_ultimo_stato', $r['stato'], false );
	if ( '1' === get_option( 'radarwp_hosting_auto', '0' ) ) {
		radarwp_invia_hosting( false );
	}
	if ( '1' !== get_option( 'radarwp_avvisi_email', '1' ) ) {
		return;
	}
	if ( in_array( $r['stato'], array( 'esposto', 'possibile' ), true ) && $prima !== $r['stato'] ) {
		$ordine = radarwp_ordine();
		if ( '' !== $prima && array_search( $prima, $ordine, true ) <= array_search( $r['stato'], $ordine, true ) ) {
			return;
		}
		$corpo = sprintf(
			"%s\n\nPHP %s sul sito %s.\nApri RadarWP per i dettagli: %s\n\nMessaggio pronto da inoltrare al tuo hosting:\n\n%s\n\n--\nPuoi disattivare questi avvisi dalla pagina di RadarWP.",
			$r['titolo'],
			$r['php'],
			$r['indirizzo'],
			admin_url( 'admin.php?page=radarwp' ),
			$r['ticket']
		);
		wp_mail( get_option( 'admin_email' ), '[RadarWP] ' . $r['titolo'] . ' - ' . $r['indirizzo'], $corpo );
	}
}

/* ----------------------------------------------------------------- avviso in bacheca */

add_action(
	'admin_notices',
	function () {
		if ( ! radarwp_puo() ) {
			return;
		}
		$schermo = function_exists( 'get_current_screen' ) ? get_current_screen() : null;
		if ( $schermo && 'toplevel_page_radarwp' === $schermo->id ) {
			return;
		}
		$r = radarwp_risultato();
		if ( 'esposto' !== $r['stato'] ) {
			return;
		}
		$fino = (int) get_user_meta( get_current_user_id(), 'radarwp_nascosto_fino', true );
		if ( $fino > time() ) {
			return;
		}
		$nascondi = wp_nonce_url( admin_url( 'admin-post.php?action=radarwp_nascondi' ), 'radarwp_nascondi' );
		printf(
			'<div class="notice notice-error"><p><strong>RadarWP:</strong> %s. PHP %s ha falle di sicurezza critiche. <a class="button button-primary" href="%s">Vedi cosa fare</a> <a href="%s" style="margin-left:8px">Nascondi per 7 giorni</a></p></div>',
			esc_html( $r['titolo'] ),
			esc_html( $r['php'] ),
			esc_url( admin_url( 'admin.php?page=radarwp' ) ),
			esc_url( $nascondi )
		);
	}
);

add_action(
	'admin_post_radarwp_nascondi',
	function () {
		if ( ! radarwp_puo() ) {
			wp_die( 'Operazione non consentita.', '', array( 'response' => 403 ) );
		}
		check_admin_referer( 'radarwp_nascondi' );
		update_user_meta( get_current_user_id(), 'radarwp_nascosto_fino', time() + 7 * DAY_IN_SECONDS );
		wp_safe_redirect( wp_get_referer() ? wp_get_referer() : admin_url() );
		exit;
	}
);

/* ----------------------------------------------------------------- bacheca e Salute del sito */

add_action(
	'wp_dashboard_setup',
	function () {
		if ( radarwp_puo() ) {
			wp_add_dashboard_widget( 'radarwp_widget', 'RadarWP: sicurezza di PHP', 'radarwp_widget' );
		}
	}
);

function radarwp_widget() {
	$r = radarwp_risultato();
	printf(
		'<p style="display:flex;align-items:center;gap:10px;font-size:15px"><span style="width:16px;height:16px;border-radius:50%%;background:%s;display:inline-block"></span><strong>%s</strong></p><p>PHP %s · regole del %s</p><p><a class="button button-primary" href="%s">Apri RadarWP</a></p>',
		esc_attr( radarwp_colore( $r['stato'] ) ),
		esc_html( $r['titolo'] ),
		esc_html( $r['php'] ),
		esc_html( radarwp_data_it( $r['regole_data'] ) ),
		esc_url( admin_url( 'admin.php?page=radarwp' ) )
	);
}

add_filter(
	'site_status_tests',
	function ( $tests ) {
		$tests['direct']['radarwp'] = array(
			'label' => 'RadarWP: vulnerabilità di PHP',
			'test'  => 'radarwp_salute',
		);
		return $tests;
	}
);

function radarwp_salute() {
	$r     = radarwp_risultato();
	$mappa = array(
		'esposto'    => 'critical',
		'possibile'  => 'recommended',
		'attenzione' => 'recommended',
	);
	$stato = isset( $mappa[ $r['stato'] ] ) ? $mappa[ $r['stato'] ] : 'good';
	return array(
		'label'       => 'good' === $stato ? 'PHP non ha vulnerabilità note aperte' : 'RadarWP: ' . $r['titolo'],
		'status'      => $stato,
		'badge'       => array(
			'label' => 'Sicurezza',
			'color' => 'good' === $stato ? 'blue' : 'red',
		),
		'description' => '<p>' . esc_html( sprintf( 'PHP %s (%s). Regole del %s.', $r['php'], $r['sapi'], radarwp_data_it( $r['regole_data'] ) ) ) . '</p>',
		'actions'     => '<p><a href="' . esc_url( admin_url( 'admin.php?page=radarwp' ) ) . '">Apri RadarWP</a></p>',
		'test'        => 'radarwp',
	);
}

function radarwp_colore( $stato ) {
	$c = array(
		'esposto'    => '#d63638',
		'possibile'  => '#dba617',
		'attenzione' => '#dba617',
	);
	return isset( $c[ $stato ] ) ? $c[ $stato ] : '#00a32a';
}

add_filter(
	'plugin_action_links_' . plugin_basename( __FILE__ ),
	function ( $links ) {
		array_unshift( $links, '<a href="' . esc_url( admin_url( 'admin.php?page=radarwp' ) ) . '">Apri</a>' );
		return $links;
	}
);
