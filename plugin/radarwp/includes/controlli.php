<?php
/**
 * Controlli rapidi dei segni di intrusione lasciati da attacchi come PHP2Shell.
 *
 * Solo lettura: nessun file viene modificato o cancellato.
 */

defined( 'ABSPATH' ) || exit;

/**
 * File PHP innocui che molti plugin mettono nelle cartelle (index.php vuoti).
 */
function radarwp_file_innocuo( $percorso ) {
	if ( filesize( $percorso ) > 300 ) {
		return false;
	}
	$c = (string) file_get_contents( $percorso ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents
	$c = preg_replace( '#/\*.*?\*/#s', '', $c );
	$c = preg_replace( '#(//|\#)[^\n]*#', '', $c );
	return (bool) preg_match( '#^\s*(<\?php)?\s*(\?>)?\s*$#i', $c );
}

/**
 * Elenca i file eseguibili come PHP dentro la cartella degli upload.
 */
function radarwp_php_in_upload( $limite_secondi = 8 ) {
	$dir = wp_upload_dir( null, false );
	$base = isset( $dir['basedir'] ) ? $dir['basedir'] : '';
	$trovati = array();
	$htaccess = array();
	$parziale = false;
	if ( ! $base || ! is_dir( $base ) ) {
		return array( $trovati, $htaccess, $parziale );
	}
	$inizio = microtime( true );
	$n      = 0;
	try {
		$it = new RecursiveIteratorIterator(
			new RecursiveDirectoryIterator( $base, FilesystemIterator::SKIP_DOTS ),
			RecursiveIteratorIterator::SELF_FIRST,
			RecursiveIteratorIterator::CATCH_GET_CHILD
		);
		foreach ( $it as $f ) {
			if ( ++$n > 200000 || microtime( true ) - $inizio > $limite_secondi ) {
				$parziale = true;
				break;
			}
			if ( $f->isLink() || ! $f->isFile() ) {
				continue;
			}
			$nome = $f->getFilename();
			$rel  = ltrim( str_replace( '\\', '/', substr( $f->getPathname(), strlen( $base ) ) ), '/' );
			if ( preg_match( '/\.(php\d?|phtml|phar|pht|phps|pgif|shtml)$/i', $nome ) ) {
				if ( ! radarwp_file_innocuo( $f->getPathname() ) ) {
					$trovati[] = $rel . ' (' . gmdate( 'd/m/Y', $f->getMTime() ) . ')';
				}
			} elseif ( '.htaccess' === $nome || '.user.ini' === $nome ) {
				$c = (string) file_get_contents( $f->getPathname(), false, null, 0, 65536 ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents
				if ( preg_match( '/(SetHandler|AddHandler|AddType|ForceType)[^\n]*(php|x-httpd)|auto_(prepend|append)_file|php_value|php_flag/i', $c ) ) {
					$htaccess[] = $rel;
				}
			}
			if ( count( $trovati ) >= 100 ) {
				$parziale = true;
				break;
			}
		}
	} catch ( Exception $e ) {
		$parziale = true;
	}
	return array( $trovati, $htaccess, $parziale );
}

/**
 * File in auto_prepend_file / auto_append_file: eseguiti prima di ogni pagina.
 */
function radarwp_prepend() {
	$out = array();
	foreach ( array( 'auto_prepend_file', 'auto_append_file' ) as $k ) {
		$v = (string) ini_get( $k );
		if ( '' !== $v ) {
			$out[] = array( $k, $v );
		}
	}
	foreach ( array( '.user.ini', 'php.ini', '.htaccess' ) as $f ) {
		$p = ABSPATH . $f;
		if ( is_file( $p ) && is_readable( $p ) ) {
			$c = (string) file_get_contents( $p, false, null, 0, 262144 ); // phpcs:ignore WordPress.WP.AlternativeFunctions.file_get_contents_file_get_contents
			if ( preg_match_all( '/auto_(prepend|append)_file\s*=?\s*["\']?([^"\'\s]+)/i', $c, $m, PREG_SET_ORDER ) ) {
				foreach ( $m as $x ) {
					$out[] = array( $f, $x[2] );
				}
			}
		}
	}
	return $out;
}

/**
 * Confronta i file del core con le impronte ufficiali di wordpress.org.
 */
function radarwp_integrita_core( $limite_secondi = 15 ) {
	global $wp_version;
	require_once ABSPATH . 'wp-admin/includes/update.php';
	$locale    = get_locale();
	$checksums = get_core_checksums( $wp_version, $locale ? $locale : 'en_US' );
	if ( ! is_array( $checksums ) && 'en_US' !== $locale ) {
		$checksums = get_core_checksums( $wp_version, 'en_US' );
	}
	if ( ! is_array( $checksums ) ) {
		return null;
	}
	$modificati = array();
	$estranei   = array();
	$inizio     = microtime( true );
	foreach ( $checksums as $file => $md5 ) {
		if ( 0 === strpos( $file, 'wp-content/' ) ) {
			continue;
		}
		$p = ABSPATH . $file;
		if ( is_file( $p ) && md5_file( $p ) !== $md5 ) {
			$modificati[] = $file;
		}
		if ( microtime( true ) - $inizio > $limite_secondi ) {
			break;
		}
	}
	foreach ( array( 'wp-admin', 'wp-includes' ) as $cartella ) {
		$base = ABSPATH . $cartella;
		if ( ! is_dir( $base ) ) {
			continue;
		}
		try {
			$it = new RecursiveIteratorIterator( new RecursiveDirectoryIterator( $base, FilesystemIterator::SKIP_DOTS ), RecursiveIteratorIterator::LEAVES_ONLY, RecursiveIteratorIterator::CATCH_GET_CHILD );
			foreach ( $it as $f ) {
				if ( microtime( true ) - $inizio > $limite_secondi * 2 ) {
					break;
				}
				if ( $f->isFile() && preg_match( '/\.(php\d?|phtml|phar)$/i', $f->getFilename() ) ) {
					$rel = $cartella . str_replace( '\\', '/', substr( $f->getPathname(), strlen( $base ) ) );
					if ( ! isset( $checksums[ $rel ] ) ) {
						$estranei[] = $rel;
					}
				}
				if ( count( $estranei ) > 100 ) {
					break;
				}
			}
		} catch ( Exception $e ) {
			continue;
		}
	}
	return array( $modificati, $estranei );
}

/**
 * Esegue tutti i controlli. Ogni voce: livello (alta, media, info), titolo, dettaglio, elementi.
 */
function radarwp_controlli_compromissione() {
	$voci = array();

	list( $php, $htaccess, $parziale ) = radarwp_php_in_upload();
	if ( $php ) {
		$voci[] = array( 'alta', 'File PHP nella cartella degli upload', 'Nella cartella delle immagini non dovrebbero esserci programmi PHP: è il posto preferito per nascondere una "webshell" (un pannello di controllo per gli intrusi).', $php );
	}
	if ( $htaccess ) {
		$voci[] = array( 'alta', 'Regole che rendono eseguibili i file negli upload', 'Un file .htaccess o .user.ini negli upload cambia come vengono eseguiti i file: tecnica usata per far girare una webshell.', $htaccess );
	}
	if ( $parziale ) {
		$voci[] = array( 'info', 'Controllo degli upload parziale', 'La cartella è molto grande: sono stati controllati i file possibili nel tempo disponibile.', array() );
	}

	foreach ( radarwp_prepend() as $p ) {
		if ( false !== stripos( $p[1], 'wordfence-waf.php' ) ) {
			$voci[] = array( 'info', 'Firewall di Wordfence caricato prima del sito', 'Normale se usi Wordfence.', array( $p[0] . ': ' . $p[1] ) );
		} else {
			$voci[] = array( 'alta', 'File eseguito prima di ogni pagina', 'auto_prepend_file/auto_append_file fa eseguire un file a ogni richiesta. Se non l\'hai impostato tu o il tuo firewall, è un segno di intrusione.', array( $p[0] . ': ' . $p[1] ) );
		}
	}

	$admin = get_users(
		array(
			'role'       => 'administrator',
			'date_query' => array(
				array(
					'after'     => RADARWP_DATA_ATTACCHI,
					'inclusive' => true,
					'column'    => 'user_registered',
				),
			),
			'number'     => 50,
		)
	);
	if ( $admin ) {
		$el = array();
		foreach ( $admin as $u ) {
			$el[] = $u->user_login . ' (' . mysql2date( 'd/m/Y', $u->user_registered ) . ')';
		}
		$voci[] = array( 'media', 'Amministratori creati dopo il ' . radarwp_data_it( RADARWP_DATA_ATTACCHI ), 'Gli intrusi spesso creano un amministratore nascosto. Controlla di riconoscere ogni nome.', $el );
	}

	$mu = function_exists( 'get_mu_plugins' ) ? get_mu_plugins() : array();
	if ( $mu ) {
		$el = array();
		foreach ( $mu as $file => $d ) {
			$p    = WPMU_PLUGIN_DIR . '/' . $file;
			$el[] = $file . ( ! empty( $d['Name'] ) ? ' - ' . $d['Name'] : '' ) . ( is_file( $p ) ? ' (' . gmdate( 'd/m/Y', filemtime( $p ) ) . ')' : '' );
		}
		$voci[] = array( 'info', 'Plugin obbligatori (mu-plugins)', 'Si caricano sempre e non compaiono nella lista dei plugin: verifica di riconoscerli.', $el );
	}

	$core = radarwp_integrita_core();
	if ( null === $core ) {
		$voci[] = array( 'info', 'Integrità dei file di WordPress non verificata', 'Impossibile scaricare le impronte ufficiali da wordpress.org.', array() );
	} else {
		if ( $core[0] ) {
			$voci[] = array( 'alta', 'File di WordPress modificati', 'Questi file sono diversi dagli originali di wordpress.org. Reinstalla WordPress da Bacheca → Aggiornamenti → Reinstalla.', $core[0] );
		}
		if ( $core[1] ) {
			$voci[] = array( 'alta', 'File PHP estranei nelle cartelle di WordPress', 'File che non fanno parte di WordPress dentro wp-admin o wp-includes.', $core[1] );
		}
		if ( ! $core[0] && ! $core[1] ) {
			$voci[] = array( 'info', 'File di WordPress integri', 'I file di wp-admin e wp-includes corrispondono agli originali.', array() );
		}
	}

	$ordine = array( 'alta' => 0, 'media' => 1, 'info' => 2 );
	usort(
		$voci,
		function ( $a, $b ) use ( $ordine ) {
			return $ordine[ $a[0] ] - $ordine[ $b[0] ];
		}
	);
	$out = array();
	foreach ( $voci as $v ) {
		$out[] = array(
			'livello'   => $v[0],
			'titolo'    => $v[1],
			'dettaglio' => $v[2],
			'elementi'  => $v[3],
		);
	}
	return array(
		'data' => gmdate( 'Y-m-d H:i' ),
		'voci' => $out,
	);
}
