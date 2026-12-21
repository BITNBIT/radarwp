<?php
/**
 * Motore di valutazione delle regole sul runtime PHP.
 *
 * Stesso algoritmo di radarwp/regole.py: i test del progetto confrontano i due
 * motori sugli stessi casi. Nessuna dipendenza da WordPress.
 *
 * Compatibile con PHP 7.2 e successivi.
 */

if ( ! defined( 'RADARWP_SCONOSCIUTO' ) ) {
	define( 'RADARWP_SCONOSCIUTO', "\0radarwp-sconosciuto\0" );
}

function radarwp_ordine() {
	return array( 'esposto', 'possibile', 'attenzione', 'mitigato', 'non_applicabile', 'corretto', 'non_interessato' );
}

function radarwp_etichette() {
	return array(
		'esposto'         => 'A rischio',
		'possibile'       => 'Da verificare',
		'attenzione'      => 'Attenzione',
		'mitigato'        => 'Mitigato',
		'non_applicabile' => 'Non applicabile',
		'corretto'        => 'Corretto',
		'non_interessato' => 'Non riguarda',
	);
}

function radarwp_titoli() {
	return array(
		'esposto'         => 'Il sito è a rischio',
		'possibile'       => 'Il sito potrebbe essere a rischio',
		'attenzione'      => 'Serve un intervento a breve',
		'mitigato'        => 'Nessun rischio noto',
		'non_applicabile' => 'Nessun rischio noto',
		'corretto'        => 'Nessun rischio noto',
		'non_interessato' => 'Nessun rischio noto',
	);
}

function radarwp_versione( $testo ) {
	if ( ! preg_match( '/^\s*(\d+)\.(\d+)\.(\d+)(.*)$/s', (string) $testo, $m ) ) {
		return null;
	}
	$resto  = $m[4];
	$pre    = (bool) preg_match( '/^[-.]?(alpha|beta|rc|dev)/i', $resto );
	$distro = '' !== $resto && ! $pre;
	return array(
		'tupla'  => array( (int) $m[1], (int) $m[2], (int) $m[3], $pre ? 0 : 1 ),
		'ramo'   => $m[1] . '.' . $m[2],
		'numero' => $m[1] . '.' . $m[2] . '.' . $m[3],
		'distro' => $distro,
		'extra'  => $resto,
	);
}

function radarwp_confronta_tuple( $a, $b ) {
	for ( $i = 0; $i < 4; $i++ ) {
		if ( $a[ $i ] !== $b[ $i ] ) {
			return $a[ $i ] < $b[ $i ] ? -1 : 1;
		}
	}
	return 0;
}

function radarwp_ramo_num( $ramo ) {
	$p = explode( '.', $ramo );
	return ( (int) $p[0] ) * 1000 + (int) $p[1];
}

function radarwp_ordina_rami( $rami ) {
	$rami = array_values( array_unique( $rami ) );
	usort(
		$rami,
		function ( $a, $b ) {
			return radarwp_ramo_num( $a ) - radarwp_ramo_num( $b );
		}
	);
	return $rami;
}

function radarwp_testo( $v ) {
	if ( null === $v ) {
		return '';
	}
	if ( is_bool( $v ) ) {
		return $v ? '1' : '';
	}
	return (string) $v;
}

function radarwp_booleano( $v ) {
	if ( is_bool( $v ) ) {
		return $v;
	}
	if ( null === $v ) {
		return false;
	}
	if ( is_int( $v ) || is_float( $v ) ) {
		return 0 != $v; // phpcs:ignore Universal.Operators.StrictComparisons
	}
	$s = strtolower( trim( radarwp_testo( $v ) ) );
	if ( in_array( $s, array( '1', 'on', 'yes', 'true' ), true ) ) {
		return true;
	}
	if ( in_array( $s, array( '0', 'off', 'no', 'false', '', 'none' ), true ) ) {
		return false;
	}
	if ( is_numeric( $s ) ) {
		return 0.0 !== (float) $s;
	}
	return true;
}

function radarwp_byte( $v ) {
	if ( null === $v ) {
		return 0;
	}
	$s = strtolower( trim( radarwp_testo( $v ) ) );
	if ( ! preg_match( '/^(-?\d+)\s*([kmg]?)/', $s, $m ) ) {
		return 0;
	}
	$mult = array(
		''  => 1,
		'k' => 1024,
		'm' => 1048576,
		'g' => 1073741824,
	);
	return (int) $m[1] * $mult[ $m[2] ];
}

function radarwp_ini_effettivo( $fatti, $chiave ) {
	if ( ! isset( $fatti['ini'] ) || ! is_array( $fatti['ini'] ) || ! array_key_exists( $chiave, $fatti['ini'] ) ) {
		return RADARWP_SCONOSCIUTO;
	}
	$voce = $fatti['ini'][ $chiave ];
	if ( null === $voce ) {
		return null;
	}
	if ( is_array( $voce ) ) {
		$sapi = isset( $fatti['php']['sapi'] ) ? strtolower( (string) $fatti['php']['sapi'] ) : '';
		if ( 'apache2handler' === $sapi && array_key_exists( 'locale', $voce ) ) {
			return $voce['locale'];
		}
		if ( array_key_exists( 'globale', $voce ) ) {
			return $voce['globale'];
		}
		return array_key_exists( 'locale', $voce ) ? $voce['locale'] : null;
	}
	return $voce;
}

function radarwp_fatto( $fatti, $nome ) {
	if ( 0 === strpos( $nome, 'ini.' ) ) {
		return radarwp_ini_effettivo( $fatti, substr( $nome, 4 ) );
	}
	$nodo = $fatti;
	foreach ( explode( '.', $nome ) as $p ) {
		if ( ! is_array( $nodo ) || ! array_key_exists( $p, $nodo ) ) {
			return RADARWP_SCONOSCIUTO;
		}
		$nodo = $nodo[ $p ];
	}
	return $nodo;
}

/**
 * @return bool|null True, false oppure null se non si può sapere.
 */
function radarwp_condizione( $c, $fatti ) {
	if ( isset( $c['una_di'] ) ) {
		$esiti = array();
		foreach ( $c['una_di'] as $x ) {
			$esiti[] = radarwp_condizione( $x, $fatti );
		}
		if ( in_array( true, $esiti, true ) ) {
			return true;
		}
		if ( in_array( null, $esiti, true ) ) {
			return null;
		}
		return false;
	}
	$v = radarwp_fatto( $fatti, $c['fatto'] );
	if ( RADARWP_SCONOSCIUTO === $v ) {
		return null;
	}
	$t      = $c['test'];
	$atteso = isset( $c['valore'] ) ? $c['valore'] : null;
	$s      = strtolower( trim( radarwp_testo( $v ) ) );
	$lista  = array();
	if ( is_array( $atteso ) ) {
		foreach ( $atteso as $x ) {
			$lista[] = strtolower( radarwp_testo( $x ) );
		}
	}
	switch ( $t ) {
		case 'vero':
			return radarwp_booleano( $v );
		case 'falso':
			return ! radarwp_booleano( $v );
		case 'uguale':
			return null !== $v && strtolower( radarwp_testo( $atteso ) ) === $s;
		case 'in':
			return null !== $v && in_array( $s, $lista, true );
		case 'non_in':
			return null !== $v && ! in_array( $s, $lista, true );
		case 'contiene_uno':
			if ( null === $v ) {
				return false;
			}
			foreach ( $lista as $x ) {
				if ( '' === $x || false !== strpos( $s, $x ) ) {
					return true;
				}
			}
			return false;
		case 'byte_maggiore':
			return null !== $v && radarwp_byte( $v ) > (int) $atteso;
		case 'log_su_file':
			return null !== $v && '' !== $s && 'syslog' !== $s;
	}
	return null;
}

function radarwp_chiavi_ini( $regola ) {
	$out  = array();
	$tutt = array_merge(
		isset( $regola['condizioni'] ) ? $regola['condizioni'] : array(),
		isset( $regola['mitigazioni'] ) ? $regola['mitigazioni'] : array()
	);
	$coda = $tutt;
	while ( $coda ) {
		$c = array_shift( $coda );
		if ( isset( $c['una_di'] ) ) {
			foreach ( $c['una_di'] as $x ) {
				$coda[] = $x;
			}
		} elseif ( isset( $c['fatto'] ) && 0 === strpos( $c['fatto'], 'ini.' ) ) {
			$out[] = substr( $c['fatto'], 4 );
		}
	}
	return $out;
}

function radarwp_data_it( $iso ) {
	$p = explode( '-', $iso );
	return $p[2] . '/' . $p[1] . '/' . $p[0];
}

function radarwp_giorni( $da, $a ) {
	return (int) floor( ( strtotime( $a . ' 00:00:00 UTC' ) - strtotime( $da . ' 00:00:00 UTC' ) ) / 86400 );
}

function radarwp_esito( $r, $verdetto, $motivo, $note = array(), $corretta = null ) {
	$et = radarwp_etichette();
	return array(
		'id'          => $r['id'],
		'nome'        => $r['nome'],
		'cve'         => isset( $r['cve'] ) ? $r['cve'] : array(),
		'gravita'     => isset( $r['gravita'] ) ? $r['gravita'] : '',
		'verdetto'    => $verdetto,
		'etichetta'   => $et[ $verdetto ],
		'motivo'      => $motivo,
		'note'        => $note,
		'spiegazione' => isset( $r['spiegazione'] ) ? $r['spiegazione'] : '',
		'cosa_fare'   => isset( $r['cosa_fare'] ) ? $r['cosa_fare'] : '',
		'fonti'       => isset( $r['fonti'] ) ? $r['fonti'] : array(),
		'corretta_in' => $corretta,
	);
}

function radarwp_valuta_regola( $r, $fatti, $doc, $oggi ) {
	$pv = radarwp_fatto( $fatti, 'php.versione' );
	$v  = radarwp_versione( RADARWP_SCONOSCIUTO === $pv || null === $pv ? '' : $pv );
	if ( ! $v ) {
		return radarwp_esito( $r, 'possibile', 'Versione di PHP non indicata.' );
	}
	$rami = $doc['rami'];
	$noti = radarwp_ordina_rami( array_keys( $rami ) );

	if ( isset( $r['tipo'] ) && 'supporto' === $r['tipo'] ) {
		if ( isset( $rami[ $v['ramo'] ] ) ) {
			$fine = $rami[ $v['ramo'] ]['fine_supporto'];
			if ( $oggi > $fine ) {
				return radarwp_esito( $r, 'esposto', sprintf( 'PHP %s non riceve più correzioni di sicurezza dal %s.', $v['ramo'], radarwp_data_it( $fine ) ) );
			}
			if ( radarwp_giorni( $oggi, $fine ) <= 60 ) {
				return radarwp_esito( $r, 'attenzione', sprintf( 'PHP %s smette di ricevere correzioni il %s: pianifica il passaggio a una versione più recente.', $v['ramo'], radarwp_data_it( $fine ) ) );
			}
			return radarwp_esito( $r, 'corretto', sprintf( 'PHP %s riceve correzioni fino al %s.', $v['ramo'], radarwp_data_it( $fine ) ) );
		}
		if ( radarwp_ramo_num( $v['ramo'] ) < radarwp_ramo_num( $noti[0] ) ) {
			return radarwp_esito( $r, 'esposto', sprintf( 'PHP %s è fuori supporto: nessuna correzione di sicurezza.', $v['ramo'] ) );
		}
		return radarwp_esito( $r, 'corretto', sprintf( 'PHP %s è più recente delle versioni note.', $v['ramo'] ) );
	}

	$sapi = radarwp_fatto( $fatti, 'php.sapi' );
	if ( ! empty( $r['solo_web'] ) && RADARWP_SCONOSCIUTO !== $sapi && in_array( strtolower( radarwp_testo( $sapi ) ), array( 'cli', 'phpdbg', 'embed' ), true ) ) {
		return radarwp_esito( $r, 'non_applicabile', 'PHP da riga di comando: la falla riguarda le richieste web.' );
	}

	$corretta_in    = isset( $r['corretta_in'] ) ? $r['corretta_in'] : array();
	$fuori_supporto = false;
	if ( isset( $corretta_in[ $v['ramo'] ] ) ) {
		$fix = radarwp_versione( $corretta_in[ $v['ramo'] ] );
		if ( radarwp_confronta_tuple( $v['tupla'], $fix['tupla'] ) >= 0 ) {
			return radarwp_esito( $r, 'corretto', sprintf( 'Corretta in PHP %s: la tua versione %s la include.', $corretta_in[ $v['ramo'] ], $v['numero'] ), array(), $corretta_in[ $v['ramo'] ] );
		}
		$base = sprintf( 'PHP %s non contiene la correzione (serve %s o superiore).', $v['numero'], $corretta_in[ $v['ramo'] ] );
	} else {
		$tutti = radarwp_ordina_rami( array_merge( $noti, array_keys( $corretta_in ) ) );
		if ( radarwp_ramo_num( $v['ramo'] ) > radarwp_ramo_num( $tutti[ count( $tutti ) - 1 ] ) ) {
			return radarwp_esito( $r, 'corretto', sprintf( 'PHP %s è più recente delle versioni interessate.', $v['ramo'] ) );
		}
		if ( radarwp_ramo_num( $v['ramo'] ) >= radarwp_ramo_num( $noti[0] ) ) {
			return radarwp_esito( $r, 'non_interessato', sprintf( 'Non riguarda PHP %s.', $v['ramo'] ) );
		}
		$vecchi = isset( $r['rami_vecchi'] ) ? $r['rami_vecchi'] : 'possibile';
		if ( 'no' === $vecchi ) {
			return radarwp_esito( $r, 'non_interessato', sprintf( 'Non riguarda PHP %s.', $v['ramo'] ) );
		}
		$fuori_supporto = true;
		$base           = sprintf( 'PHP %s è fuori supporto: questa falla non verrà mai corretta.', $v['ramo'] );
	}

	$note   = array();
	$falsi  = array();
	$ignoti = array();
	foreach ( isset( $r['condizioni'] ) ? $r['condizioni'] : array() as $c ) {
		$e = radarwp_condizione( $c, $fatti );
		if ( false === $e ) {
			$falsi[] = $c;
		} elseif ( null === $e ) {
			$ignoti[] = $c;
		}
	}
	if ( $falsi ) {
		$verdetto = 'non_applicabile';
		$motivo   = $base . ' Manca una condizione necessaria: ' . ( isset( $falsi[0]['testo'] ) ? $falsi[0]['testo'] : '' ) . '.';
		$note[]   = 'Aggiorna comunque PHP: la configurazione può cambiare.';
	} elseif ( $ignoti ) {
		$testi = array();
		foreach ( $ignoti as $c ) {
			$testi[] = isset( $c['testo'] ) ? $c['testo'] : '';
		}
		$verdetto = 'possibile';
		$motivo   = $base . ' Da verificare: ' . implode( '; ', $testi ) . '.';
	} else {
		$verdetto = 'esposto';
		$motivo   = $base;
	}
	if ( $fuori_supporto && isset( $r['rami_vecchi'] ) && 'possibile' === $r['rami_vecchi'] && 'esposto' === $verdetto ) {
		$verdetto = 'possibile';
		$motivo  .= ' Il team di PHP non indica se il ramo è interessato.';
	}

	if ( in_array( $verdetto, array( 'esposto', 'possibile' ), true ) ) {
		foreach ( isset( $r['mitigazioni'] ) ? $r['mitigazioni'] : array() as $m ) {
			if ( true === radarwp_condizione( $m, $fatti ) ) {
				$testo_m = isset( $m['testo'] ) ? $m['testo'] : '';
				if ( isset( $m['efficacia'] ) && 'piena' === $m['efficacia'] ) {
					$verdetto = 'mitigato';
					$motivo   = $base . ' Protezione attiva: ' . $testo_m . '.';
					break;
				}
				$note[] = 'Mitigazione parziale attiva: ' . $testo_m;
				if ( 'esposto' === $verdetto ) {
					$verdetto = 'possibile';
				}
			}
		}
	}

	if ( $v['distro'] && in_array( $verdetto, array( 'esposto', 'possibile' ), true ) && ! $fuori_supporto ) {
		$note[] = sprintf( 'Versione di una distribuzione (%s): la correzione potrebbe essere stata riportata senza cambiare numero. Controlla il changelog del pacchetto.', trim( $v['extra'], '-+~' ) );
		if ( 'esposto' === $verdetto ) {
			$verdetto = 'possibile';
		}
	}

	$sapi_s = RADARWP_SCONOSCIUTO === $sapi ? '' : strtolower( radarwp_testo( $sapi ) );
	$ini    = isset( $fatti['ini'] ) && is_array( $fatti['ini'] ) ? $fatti['ini'] : array();
	foreach ( radarwp_chiavi_ini( $r ) as $k ) {
		$voce = isset( $ini[ $k ] ) ? $ini[ $k ] : null;
		if ( is_array( $voce ) && 'apache2handler' !== $sapi_s && array_key_exists( 'locale', $voce ) && array_key_exists( 'globale', $voce )
			&& radarwp_testo( $voce['locale'] ) !== radarwp_testo( $voce['globale'] ) ) {
			$loc    = radarwp_testo( $voce['locale'] );
			$note[] = sprintf( '%s vale %s solo per cartella (.user.ini o ini_set): non protegge, va impostato nel php.ini o nel pool PHP-FPM.', $k, '' !== $loc ? $loc : '0' );
		}
	}
	return radarwp_esito( $r, $verdetto, $motivo, $note, isset( $corretta_in[ $v['ramo'] ] ) ? $corretta_in[ $v['ramo'] ] : null );
}

function radarwp_peggiore( $verdetti ) {
	$ordine = radarwp_ordine();
	$meglio = null;
	foreach ( $verdetti as $x ) {
		if ( 'non_interessato' === $x ) {
			continue;
		}
		if ( null === $meglio || array_search( $x, $ordine, true ) < array_search( $meglio, $ordine, true ) ) {
			$meglio = $x;
		}
	}
	return null === $meglio ? 'corretto' : $meglio;
}

function radarwp_obiettivo( $fatti, $doc, $oggi ) {
	$v    = radarwp_versione( isset( $fatti['php']['versione'] ) ? $fatti['php']['versione'] : '' );
	$rami = $doc['rami'];
	if ( $v && isset( $rami[ $v['ramo'] ] ) && radarwp_giorni( $oggi, $rami[ $v['ramo'] ]['fine_supporto'] ) > 60 ) {
		return $rami[ $v['ramo'] ]['ultima'];
	}
	$ordinati = radarwp_ordina_rami( array_keys( $rami ) );
	$cons     = isset( $doc['consigliata'] ) ? $doc['consigliata'] : $ordinati[ count( $ordinati ) - 1 ];
	return $rami[ $cons ]['ultima'];
}

function radarwp_valuta( $fatti, $doc, $oggi = null ) {
	$oggi   = $oggi ? $oggi : gmdate( 'Y-m-d' );
	$ordine = radarwp_ordine();
	$esiti  = array();
	$i      = 0;
	foreach ( $doc['regole'] as $r ) {
		$e        = radarwp_valuta_regola( $r, $fatti, $doc, $oggi );
		$e['_i']  = $i++;
		$esiti[]  = $e;
	}
	usort(
		$esiti,
		function ( $a, $b ) use ( $ordine ) {
			$d = array_search( $a['verdetto'], $ordine, true ) - array_search( $b['verdetto'], $ordine, true );
			return 0 !== $d ? $d : $a['_i'] - $b['_i'];
		}
	);
	$verdetti = array();
	foreach ( $esiti as $k => $e ) {
		unset( $esiti[ $k ]['_i'] );
		$verdetti[] = $e['verdetto'];
	}
	$stato  = radarwp_peggiore( $verdetti );
	$titoli = radarwp_titoli();
	$sito   = isset( $fatti['sito'] ) && is_array( $fatti['sito'] ) ? $fatti['sito'] : array();
	$nome   = ! empty( $sito['nome'] ) ? $sito['nome'] : ( ! empty( $sito['indirizzo'] ) ? $sito['indirizzo'] : 'Sito senza nome' );
	return array(
		'sito'             => $nome,
		'indirizzo'        => isset( $sito['indirizzo'] ) ? $sito['indirizzo'] : '',
		'php'              => isset( $fatti['php']['versione'] ) ? $fatti['php']['versione'] : '?',
		'sapi'             => isset( $fatti['php']['sapi'] ) ? $fatti['php']['sapi'] : '?',
		'stato'            => $stato,
		'titolo'           => $titoli[ $stato ],
		'obiettivo'        => radarwp_obiettivo( $fatti, $doc, $oggi ),
		'esiti'            => $esiti,
		'regole_versione'  => isset( $doc['versione'] ) ? $doc['versione'] : null,
		'regole_data'      => isset( $doc['aggiornate'] ) ? $doc['aggiornate'] : null,
		'ticket'           => radarwp_ticket( $fatti, $esiti, $doc, $oggi ),
	);
}

function radarwp_ticket( $fatti, $esiti, $doc, $oggi ) {
	$gravi = array();
	foreach ( $esiti as $e ) {
		if ( in_array( $e['verdetto'], array( 'esposto', 'possibile', 'attenzione' ), true ) ) {
			$gravi[] = $e;
		}
	}
	if ( ! $gravi ) {
		return '';
	}
	$s     = isset( $fatti['sito'] ) && is_array( $fatti['sito'] ) ? $fatti['sito'] : array();
	$sito  = ! empty( $s['indirizzo'] ) ? $s['indirizzo'] : ( ! empty( $s['nome'] ) ? $s['nome'] : 'il mio sito' );
	$php   = isset( $fatti['php'] ) ? $fatti['php'] : array();
	$ver   = isset( $php['versione'] ) ? $php['versione'] : '?';
	$sapi  = isset( $php['sapi'] ) ? $php['sapi'] : '?';
	$righe = array(
		'Oggetto: aggiornamento di sicurezza PHP urgente per ' . $sito,
		'',
		'Buongiorno,',
		sprintf( 'il sito %s usa PHP %s (%s). Questa versione è interessata da vulnerabilità corrette dal team di PHP:', $sito, $ver, $sapi ),
		'',
	);
	$ids = array();
	foreach ( $gravi as $e ) {
		$righe[] = '- ' . $e['nome'] . ( $e['cve'] ? ' (' . implode( ', ', $e['cve'] ) . ')' : '' );
		$ids[]   = $e['id'];
	}
	$righe[] = '';
	$righe[] = 'Vi chiedo di:';
	$righe[] = sprintf( '1. aggiornare PHP alla versione %s o superiore e riavviare PHP;', radarwp_obiettivo( $fatti, $doc, $oggi ) );
	$n       = 2;
	$up      = radarwp_ini_effettivo( $fatti, 'session.upload_progress.enabled' );
	if ( array_intersect( $ids, array( 'php2shell-upload-progress', 'upload-progress-serializer', 'phpaftershell' ) ) && ( RADARWP_SCONOSCIUTO === $up || radarwp_booleano( $up ) ) ) {
		$righe[] = sprintf( "%d. fino all'aggiornamento, impostare session.upload_progress.enabled = 0 nel php.ini o nel pool PHP-FPM (non in .user.ini);", $n );
		$n++;
	}
	if ( in_array( 'fpm-request-smuggling', $ids, true ) ) {
		$righe[] = sprintf( '%d. verificare che il riuso delle connessioni FastCGI sia disattivato (nginx fastcgi_keep_conn off, Apache enablereuse=off);', $n );
		$n++;
	}
	$righe[] = sprintf( "%d. confermarmi la versione installata quando l'intervento è completato.", $n );
	$righe[] = '';
	$righe[] = 'Grazie.';
	$righe[] = '';
	$righe[] = sprintf( 'Controllo eseguito con RadarWP (regole del %s): https://github.com/BITNBIT/radarwp', radarwp_data_it( $doc['aggiornate'] ) );
	return implode( "\n", $righe );
}

/**
 * Validazione rigorosa di un file di regole scaricato.
 *
 * @return array|null Il documento se valido, altrimenti null.
 */
function radarwp_valida_regole( $doc ) {
	if ( ! is_array( $doc ) || ! isset( $doc['schema'] ) || 'radarwp-regole/1' !== $doc['schema'] ) {
		return null;
	}
	if ( ! isset( $doc['versione'] ) || ! is_int( $doc['versione'] ) || ! isset( $doc['aggiornate'] ) || ! preg_match( '/^\d{4}-\d{2}-\d{2}$/', (string) $doc['aggiornate'] ) ) {
		return null;
	}
	if ( empty( $doc['rami'] ) || ! is_array( $doc['rami'] ) || count( $doc['rami'] ) >= 50 ) {
		return null;
	}
	foreach ( $doc['rami'] as $k => $v ) {
		if ( ! preg_match( '/^\d+\.\d+$/', (string) $k ) || ! is_array( $v ) || ! isset( $v['fine_supporto'], $v['ultima'] )
			|| ! preg_match( '/^\d{4}-\d{2}-\d{2}$/', (string) $v['fine_supporto'] ) || ! radarwp_versione( $v['ultima'] ) ) {
			return null;
		}
	}
	if ( isset( $doc['consigliata'] ) && ! isset( $doc['rami'][ $doc['consigliata'] ] ) ) {
		return null;
	}
	if ( empty( $doc['regole'] ) || ! is_array( $doc['regole'] ) || count( $doc['regole'] ) > 500 ) {
		return null;
	}
	$test = array( 'vero', 'falso', 'uguale', 'in', 'non_in', 'contiene_uno', 'byte_maggiore', 'log_su_file' );
	$ok   = function ( $c ) use ( &$ok, $test ) {
		if ( ! is_array( $c ) ) {
			return false;
		}
		if ( isset( $c['una_di'] ) ) {
			if ( ! is_array( $c['una_di'] ) || ! $c['una_di'] ) {
				return false;
			}
			foreach ( $c['una_di'] as $x ) {
				if ( ! $ok( $x ) ) {
					return false;
				}
			}
			return true;
		}
		return isset( $c['fatto'], $c['test'] ) && is_string( $c['fatto'] ) && preg_match( '/^[a-z_]+(\.[A-Za-z0-9_.]+)?$/', $c['fatto'] ) && in_array( $c['test'], $test, true );
	};
	$ids = array();
	foreach ( $doc['regole'] as $r ) {
		if ( ! is_array( $r ) || ! isset( $r['id'], $r['nome'] ) || ! preg_match( '/^[a-z0-9-]{1,64}$/', (string) $r['id'] ) || isset( $ids[ $r['id'] ] ) || ! is_string( $r['nome'] ) ) {
			return null;
		}
		$ids[ $r['id'] ] = true;
		if ( isset( $r['tipo'] ) ) {
			if ( 'supporto' !== $r['tipo'] ) {
				return null;
			}
			continue;
		}
		if ( empty( $r['corretta_in'] ) || ! is_array( $r['corretta_in'] ) ) {
			return null;
		}
		foreach ( $r['corretta_in'] as $k => $v ) {
			$pv = radarwp_versione( $v );
			if ( ! $pv || $pv['ramo'] !== (string) $k ) {
				return null;
			}
		}
		if ( isset( $r['rami_vecchi'] ) && ! in_array( $r['rami_vecchi'], array( 'si', 'possibile', 'no' ), true ) ) {
			return null;
		}
		foreach ( array( 'condizioni', 'mitigazioni' ) as $campo ) {
			foreach ( isset( $r[ $campo ] ) ? (array) $r[ $campo ] : array() as $c ) {
				if ( ! $ok( $c ) ) {
					return null;
				}
				if ( 'mitigazioni' === $campo && ( ! isset( $c['efficacia'] ) || ! in_array( $c['efficacia'], array( 'piena', 'parziale' ), true ) ) ) {
					return null;
				}
			}
		}
	}
	return $doc;
}
