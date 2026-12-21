<?php
/**
 * RadarWP in automatico.
 *
 * 1. Richiesta all'hosting: l'email dell'assistenza si scrive una volta; quando il sito
 *    diventa a rischio RadarWP manda da solo la richiesta, con il proprietario in copia,
 *    e ripete un promemoria ogni 7 giorni (al massimo 3 volte) finché il problema resta.
 * 2. Cambio di PHP sugli hosting cPanel: la versione si sceglie con una riga del file
 *    .htaccess. RadarWP la cambia, apre il sito con la versione nuova e, se qualcosa non
 *    va, rimette subito il file com'era.
 *
 * Le funzioni pure (senza WordPress) sono in cima: i test le provano da riga di comando.
 */

/* ----------------------------------------------------------------- funzioni pure */

/**
 * Riga cPanel che sceglie PHP nel .htaccess.
 *
 * @return array|null famiglia (ea-php | alt-php), versione (es. "81"), suffisso.
 */
function radarwp_cpanel_handler( $testo ) {
	if ( ! preg_match( '/^[ \t]*AddHandler[ \t]+application\/x-httpd-(ea-php|alt-php)(\d{2,3})(___lsphp)?[ \t]/mi', (string) $testo, $m ) ) {
		return null;
	}
	return array(
		'famiglia' => strtolower( $m[1] ),
		'versione' => $m[2],
		'suffisso' => isset( $m[3] ) ? $m[3] : '',
	);
}

/**
 * Sostituisce la versione nella riga cPanel (e nel commento del blocco), nient'altro.
 */
function radarwp_cpanel_sostituisci( $testo, $nuova ) {
	$h = radarwp_cpanel_handler( $testo );
	if ( ! $h || ! preg_match( '/^\d{2,3}$/', (string) $nuova ) ) {
		return null;
	}
	$vecchio = $h['famiglia'] . $h['versione'];
	$nuovo   = $h['famiglia'] . $nuova;
	$fuori   = preg_replace(
		'/(AddHandler[ \t]+application\/x-httpd-)' . preg_quote( $vecchio, '/' ) . '((?:___lsphp)?[ \t])/i',
		'${1}' . $nuovo . '${2}',
		$testo,
		1
	);
	return preg_replace( '/(Set the .)' . preg_quote( $vecchio, '/' ) . '(. package)/u', '${1}' . $nuovo . '${2}', $fuori );
}

/**
 * "84" -> "8.4".
 */
function radarwp_ramo_da_cpanel( $versione ) {
	return substr( $versione, 0, 1 ) . '.' . substr( $versione, 1 );
}

/**
 * Impronta del problema: cambia solo se cambiano la versione di PHP o le falle aperte.
 */
function radarwp_firma_problema( $risultato ) {
	$ids = array();
	foreach ( $risultato['esiti'] as $e ) {
		if ( in_array( $e['verdetto'], array( 'esposto', 'possibile', 'attenzione' ), true ) ) {
			$ids[] = $e['id'];
		}
	}
	sort( $ids );
	return md5( $risultato['php'] . '|' . implode( ',', $ids ) );
}

/**
 * Decide se mandare la richiesta all'hosting adesso.
 *
 * @param array $stato  Ultimo invio: firma, data (timestamp), volte.
 * @return bool
 */
function radarwp_da_inviare( $firma, $stato, $adesso ) {
	if ( ! is_array( $stato ) || empty( $stato['firma'] ) || $stato['firma'] !== $firma ) {
		return true;
	}
	$volte = isset( $stato['volte'] ) ? (int) $stato['volte'] : 1;
	$data  = isset( $stato['data'] ) ? (int) $stato['data'] : 0;
	return $volte < 4 && $adesso - $data >= 7 * 86400;
}

if ( ! defined( 'ABSPATH' ) ) {
	return;
}

/* ----------------------------------------------------------------- richiesta all'hosting */

function radarwp_invia_hosting( $forza = false ) {
	$email = sanitize_email( (string) get_option( 'radarwp_hosting_email', '' ) );
	if ( ! is_email( $email ) ) {
		return 'Scrivi prima l\'email dell\'assistenza del tuo hosting.';
	}
	$r = radarwp_risultato( true );
	if ( '' === $r['ticket'] ) {
		delete_option( 'radarwp_hosting_inviato' );
		return 'Non c\'è niente da chiedere all\'hosting: il sito non risulta a rischio.';
	}
	$firma = radarwp_firma_problema( $r );
	$stato = json_decode( (string) get_option( 'radarwp_hosting_inviato', '' ), true );
	if ( ! $forza && ! radarwp_da_inviare( $firma, $stato, time() ) ) {
		return 'Richiesta già inviata di recente.';
	}
	$admin   = get_option( 'admin_email' );
	$righe   = explode( "\n", $r['ticket'] );
	$oggetto = preg_replace( '/^Oggetto:\s*/', '', $righe[0] );
	$volte   = ( is_array( $stato ) && isset( $stato['firma'] ) && $stato['firma'] === $firma ) ? (int) $stato['volte'] + 1 : 1;
	if ( $volte > 1 ) {
		$oggetto = 'Sollecito: ' . $oggetto;
	}
	$corpo  = trim( implode( "\n", array_slice( $righe, 1 ) ) );
	$corpo .= "\n\n--\nRichiesta inviata da RadarWP per conto del proprietario del sito. Per rispondere scrivete a " . $admin . '.';
	$ok     = wp_mail( $email, $oggetto, $corpo, array( 'Reply-To: ' . $admin, 'Cc: ' . $admin ) );
	if ( ! $ok ) {
		return 'Il sito non è riuscito a mandare l\'email: controlla che WordPress possa inviare posta (per esempio con un plugin SMTP).';
	}
	update_option(
		'radarwp_hosting_inviato',
		wp_json_encode(
			array(
				'firma' => $firma,
				'data'  => time(),
				'volte' => $volte,
			)
		),
		false
	);
	return sprintf( 'Richiesta inviata a %s (tu sei in copia).', $email );
}

/* ----------------------------------------------------------------- cambio di PHP (cPanel) */

function radarwp_file_htaccess() {
	return ABSPATH . '.htaccess';
}

/**
 * Versioni installate sul server per la stessa famiglia (ea-php o alt-php).
 */
function radarwp_cpanel_disponibili( $famiglia ) {
	$base = 'ea-php' === $famiglia ? '/opt/cpanel/ea-php%s' : '/opt/alt/php%s';
	$out  = array();
	foreach ( array( '82', '83', '84', '85', '86' ) as $v ) {
		if ( @is_dir( sprintf( $base, $v ) ) ) { // phpcs:ignore WordPress.PHP.NoSilencedErrors -- open_basedir
			$out[] = $v;
		}
	}
	return $out;
}

/**
 * Cosa si può fare su questo hosting.
 *
 * @return array|null attuale, scelte (versione => etichetta), consigliata.
 */
function radarwp_cambio_php_possibile() {
	$file = radarwp_file_htaccess();
	if ( ! is_file( $file ) || ! is_readable( $file ) || ! wp_is_writable( $file ) ) {
		return null;
	}
	$h = radarwp_cpanel_handler( (string) file_get_contents( $file ) ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents
	if ( ! $h ) {
		return null;
	}
	$doc    = radarwp_regole();
	$scelte = array();
	foreach ( radarwp_cpanel_disponibili( $h['famiglia'] ) as $v ) {
		$ramo = radarwp_ramo_da_cpanel( $v );
		if ( $v === $h['versione'] || ! isset( $doc['rami'][ $ramo ] ) || gmdate( 'Y-m-d' ) > $doc['rami'][ $ramo ]['fine_supporto'] ) {
			continue;
		}
		$scelte[ $v ] = 'PHP ' . $ramo;
	}
	if ( ! $scelte ) {
		return null;
	}
	$cons = str_replace( '.', '', isset( $doc['consigliata'] ) ? $doc['consigliata'] : '' );
	if ( ! isset( $scelte[ $cons ] ) ) {
		$chiavi = array_keys( $scelte );
		$cons   = $chiavi[0];
	}
	return array(
		'attuale'    => radarwp_ramo_da_cpanel( $h['versione'] ),
		'scelte'     => $scelte,
		'consigliata' => $cons,
	);
}

/**
 * Risposta per la prova del sito con la versione nuova: solo con il codice monouso.
 */
add_action(
	'init',
	function () {
		if ( empty( $_GET['radarwp_verifica'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification
			return;
		}
		$atteso = get_transient( 'radarwp_verifica' );
		$dato   = sanitize_text_field( wp_unslash( $_GET['radarwp_verifica'] ) ); // phpcs:ignore WordPress.Security.NonceVerification
		if ( ! $atteso || ! hash_equals( (string) $atteso, $dato ) ) {
			return;
		}
		nocache_headers();
		wp_send_json( array( 'php' => PHP_VERSION ) );
	},
	0
);

/**
 * Cambia la versione di PHP, prova il sito e, se non risponde bene, torna indietro.
 */
function radarwp_cambia_php( $nuova ) {
	$poss = radarwp_cambio_php_possibile();
	if ( ! $poss || ! isset( $poss['scelte'][ $nuova ] ) ) {
		return array( false, 'Su questo hosting la versione di PHP non si può cambiare da qui.' );
	}
	$file   = radarwp_file_htaccess();
	$prima  = (string) file_get_contents( $file ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents
	$dopo   = radarwp_cpanel_sostituisci( $prima, $nuova );
	$ramo   = radarwp_ramo_da_cpanel( $nuova );
	if ( null === $dopo || $dopo === $prima ) {
		return array( false, 'Non ho trovato la riga da cambiare nel file .htaccess.' );
	}
	update_option( 'radarwp_htaccess_backup', $prima, false );
	if ( false === file_put_contents( $file, $dopo, LOCK_EX ) ) { // phpcs:ignore WordPress.WP.AlternativeFunctions.file_system_operations_file_put_contents
		return array( false, 'Il file .htaccess non è scrivibile.' );
	}
	$codice = wp_generate_password( 24, false );
	set_transient( 'radarwp_verifica', $codice, 300 );
	$esito    = false;
	$visto    = '';
	for ( $i = 0; $i < 3 && ! $esito; $i++ ) {
		if ( $i ) {
			sleep( 2 );
		}
		$risposta = wp_remote_get(
			add_query_arg( 'radarwp_verifica', $codice, home_url( '/' ) ),
			array(
				'timeout'   => 20,
				'sslverify' => apply_filters( 'https_local_ssl_verify', false ),
				'headers'   => array( 'Cache-Control' => 'no-cache' ),
			)
		);
		if ( ! is_wp_error( $risposta ) && 200 === (int) wp_remote_retrieve_response_code( $risposta ) ) {
			$dati  = json_decode( wp_remote_retrieve_body( $risposta ), true );
			$visto = is_array( $dati ) && isset( $dati['php'] ) ? (string) $dati['php'] : '';
			$esito = 0 === strpos( $visto, $ramo . '.' );
		}
	}
	delete_transient( 'radarwp_verifica' );
	if ( ! $esito ) {
		file_put_contents( $file, $prima, LOCK_EX ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_system_operations_file_put_contents
		return array( false, sprintf( 'Con PHP %s il sito non ha risposto come previsto%s: ho rimesso tutto com\'era. Chiedi all\'hosting.', $ramo, $visto ? ' (risponde PHP ' . $visto . ')' : '' ) );
	}
	return array( true, sprintf( 'Fatto: il sito ora usa PHP %s. Se noti problemi, premi «Torna alla versione di prima».', $visto ) );
}

function radarwp_ripristina_php() {
	$prima = get_option( 'radarwp_htaccess_backup', '' );
	if ( '' === $prima ) {
		return 'Non c\'è una versione precedente salvata.';
	}
	file_put_contents( radarwp_file_htaccess(), $prima, LOCK_EX ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_system_operations_file_put_contents
	delete_option( 'radarwp_htaccess_backup' );
	return 'Ho rimesso la versione di PHP di prima.';
}

/* ----------------------------------------------------------------- azioni dalla pagina */

add_action(
	'admin_post_radarwp_hosting',
	function () {
		radarwp_verifica_richiesta( 'radarwp_hosting' );
		$email = isset( $_POST['email'] ) ? sanitize_email( wp_unslash( $_POST['email'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification
		update_option( 'radarwp_hosting_email', $email, false );
		update_option( 'radarwp_hosting_auto', isset( $_POST['auto'] ) ? '1' : '0', false ); // phpcs:ignore WordPress.Security.NonceVerification
		$msg = $email && ! is_email( $email ) ? 'L\'email non sembra valida.' : 'Impostazioni salvate.';
		if ( isset( $_POST['invia'] ) && is_email( $email ) ) { // phpcs:ignore WordPress.Security.NonceVerification
			$msg = radarwp_invia_hosting( true );
		} elseif ( '1' === get_option( 'radarwp_hosting_auto' ) && is_email( $email ) ) {
			$msg .= ' ' . radarwp_invia_hosting( false );
		}
		radarwp_torna( 'automatico', $msg );
	}
);

add_action(
	'admin_post_radarwp_php',
	function () {
		radarwp_verifica_richiesta( 'radarwp_php' );
		if ( function_exists( 'set_time_limit' ) ) {
			@set_time_limit( 120 ); // phpcs:ignore WordPress.PHP.NoSilencedErrors
		}
		if ( isset( $_POST['ripristina'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification
			radarwp_torna( 'automatico', radarwp_ripristina_php() );
		}
		$v = isset( $_POST['versione'] ) ? preg_replace( '/\D/', '', wp_unslash( $_POST['versione'] ) ) : ''; // phpcs:ignore WordPress.Security.NonceVerification
		list( , $msg ) = radarwp_cambia_php( $v );
		radarwp_torna( 'automatico', $msg );
	}
);

/**
 * Riquadro nella pagina di RadarWP.
 */
function radarwp_riquadro_automatico( $r ) {
	$email = (string) get_option( 'radarwp_hosting_email', '' );
	$auto  = '1' === get_option( 'radarwp_hosting_auto', '0' );
	$stato = json_decode( (string) get_option( 'radarwp_hosting_inviato', '' ), true );
	$poss  = radarwp_cambio_php_possibile();
	echo '<div class="rw-card" id="automatico"><h2>Pensaci tu, RadarWP</h2>';
	if ( $poss ) {
		echo '<p><strong>Il tuo hosting usa cPanel: puoi cambiare la versione di PHP da qui.</strong> Ora usi PHP ' . esc_html( $poss['attuale'] ) . '. RadarWP prova subito il sito con la versione nuova e, se qualcosa non va, rimette tutto com\'era da solo.</p>';
		echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '">';
		wp_nonce_field( 'radarwp_php' );
		echo '<input type="hidden" name="action" value="radarwp_php">';
		foreach ( $poss['scelte'] as $v => $etichetta ) {
			$cons = (string) $v === (string) $poss['consigliata'];
			echo '<button type="submit" name="versione" value="' . esc_attr( $v ) . '" class="button ' . ( $cons ? 'button-primary button-hero' : 'button-hero' ) . '" style="margin:0 8px 8px 0">Passa a ' . esc_html( $etichetta ) . ( $cons ? ' (consigliata)' : '' ) . '</button>';
		}
		if ( get_option( 'radarwp_htaccess_backup', '' ) ) {
			echo '<button type="submit" name="ripristina" value="1" class="button">Torna alla versione di prima</button>';
		}
		echo '</form><hr>';
	}
	echo '<p><strong>Richiesta automatica all\'hosting.</strong> Scrivi una volta l\'email dell\'assistenza del tuo hosting: quando il sito diventa a rischio, RadarWP manda da solo il messaggio con te in copia, e un sollecito ogni 7 giorni finché non è risolto (al massimo 3).</p>';
	echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '">';
	wp_nonce_field( 'radarwp_hosting' );
	echo '<input type="hidden" name="action" value="radarwp_hosting">';
	echo '<p><label>Email dell\'assistenza dell\'hosting<br><input type="email" name="email" class="regular-text" placeholder="assistenza@tuohosting.it" value="' . esc_attr( $email ) . '"></label></p>';
	echo '<p><label><input type="checkbox" name="auto" value="1" ' . checked( $auto, true, false ) . '> Invia da solo la richiesta quando serve</label></p>';
	echo '<p><button type="submit" class="button button-primary">Salva</button> ';
	if ( $r['ticket'] ) {
		echo '<button type="submit" name="invia" value="1" class="button">Salva e invia adesso</button>';
	}
	echo '</p></form>';
	if ( is_array( $stato ) && ! empty( $stato['data'] ) ) {
		echo '<p class="description">Ultima richiesta inviata il ' . esc_html( wp_date( 'd/m/Y H:i', (int) $stato['data'] ) ) . ( (int) $stato['volte'] > 1 ? ' (sollecito n. ' . esc_html( (string) ( (int) $stato['volte'] - 1 ) ) . ')' : '' ) . '.</p>';
	}
	echo '<p class="description">Non conosci l\'email? Di solito è nella pagina «Assistenza» o «Contatti» del tuo hosting. Se l\'hosting accetta solo ticket dal pannello, usa «Copia il messaggio» qui sopra.</p></div>';
}
