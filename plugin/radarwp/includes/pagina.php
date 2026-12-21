<?php
/**
 * Pagina di RadarWP nella bacheca.
 */

defined( 'ABSPATH' ) || exit;

add_action(
	'admin_menu',
	function () {
		if ( ! radarwp_puo() ) {
			return;
		}
		$r      = radarwp_risultato();
		$badge  = 'esposto' === $r['stato'] ? ' <span class="awaiting-mod">!</span>' : '';
		add_menu_page( 'RadarWP', 'RadarWP' . $badge, 'manage_options', 'radarwp', 'radarwp_pagina', 'dashicons-shield', 81 );
	}
);

function radarwp_torna( $ancora = '', $messaggio = '' ) {
	$url = admin_url( 'admin.php?page=radarwp' );
	if ( $messaggio ) {
		set_transient( 'radarwp_msg_' . get_current_user_id(), $messaggio, 60 );
	}
	wp_safe_redirect( $url . ( $ancora ? '#' . $ancora : '' ) );
	exit;
}

function radarwp_verifica_richiesta( $azione ) {
	if ( ! radarwp_puo() || 'POST' !== ( isset( $_SERVER['REQUEST_METHOD'] ) ? $_SERVER['REQUEST_METHOD'] : '' ) ) { // phpcs:ignore WordPress.Security.ValidatedSanitizedInput
		wp_die( 'Operazione non consentita.', '', array( 'response' => 403 ) );
	}
	check_admin_referer( $azione );
}

add_action(
	'admin_post_radarwp_controllo',
	function () {
		radarwp_verifica_richiesta( 'radarwp_controllo' );
		if ( function_exists( 'set_time_limit' ) ) {
			@set_time_limit( 90 ); // phpcs:ignore WordPress.PHP.NoSilencedErrors
		}
		update_option( 'radarwp_compromissione', wp_json_encode( radarwp_controlli_compromissione() ), false );
		radarwp_torna( 'intrusioni', 'Controllo completato.' );
	}
);

add_action(
	'admin_post_radarwp_aggiorna',
	function () {
		radarwp_verifica_richiesta( 'radarwp_aggiorna' );
		delete_site_transient( 'radarwp_release' );
		radarwp_torna( '', radarwp_aggiorna_regole( true ) );
	}
);

add_action(
	'admin_post_radarwp_email',
	function () {
		radarwp_verifica_richiesta( 'radarwp_email' );
		$on = isset( $_POST['attivi'] ) ? '1' : '0'; // phpcs:ignore WordPress.Security.NonceVerification
		update_option( 'radarwp_avvisi_email', $on );
		radarwp_torna( 'impostazioni', '1' === $on ? 'Avvisi email attivi.' : 'Avvisi email disattivati.' );
	}
);

add_action(
	'admin_post_radarwp_esporta',
	function () {
		radarwp_verifica_richiesta( 'radarwp_esporta' );
		require_once ABSPATH . 'wp-admin/includes/plugin.php';
		$fatti   = radarwp_fatti_wp();
		$plugins = get_site_transient( 'update_plugins' );
		$temi    = get_site_transient( 'update_themes' );
		$comp    = array();
		foreach ( get_plugins() as $k => $p ) {
			$comp[] = array(
				'tipo'        => is_plugin_active( $k ) ? 'plugin attivo' : 'plugin inattivo',
				'nome'        => wp_strip_all_tags( $p['Name'] ),
				'versione'    => $p['Version'],
				'disponibile' => isset( $plugins->response[ $k ]->new_version ) ? $plugins->response[ $k ]->new_version : null,
			);
		}
		foreach ( wp_get_themes() as $k => $t ) {
			$comp[] = array(
				'tipo'        => get_stylesheet() === $k ? 'tema attivo' : 'tema installato',
				'nome'        => wp_strip_all_tags( $t->get( 'Name' ) ),
				'versione'    => $t->get( 'Version' ),
				'disponibile' => isset( $temi->response[ $k ]['new_version'] ) ? $temi->response[ $k ]['new_version'] : null,
			);
		}
		$fatti['componenti']     = $comp;
		$c                       = json_decode( (string) get_option( 'radarwp_compromissione', '' ), true );
		$fatti['compromissione'] = is_array( $c ) ? $c : null;
		$nome                    = sanitize_file_name( 'radarwp-' . ( $fatti['sito']['indirizzo'] ? $fatti['sito']['indirizzo'] : 'sito' ) . '.json' );
		nocache_headers();
		header( 'Content-Type: application/json; charset=utf-8' );
		header( 'Content-Disposition: attachment; filename="' . $nome . '"' );
		header( 'X-Content-Type-Options: nosniff' );
		echo wp_json_encode( $fatti, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES );
		exit;
	}
);

function radarwp_bottone( $azione, $testo, $classe = 'button' ) {
	echo '<form method="post" action="' . esc_url( admin_url( 'admin-post.php' ) ) . '" style="display:inline">';
	wp_nonce_field( $azione );
	echo '<input type="hidden" name="action" value="' . esc_attr( $azione ) . '">';
	echo '<button type="submit" class="' . esc_attr( $classe ) . '">' . esc_html( $testo ) . '</button></form> ';
}

function radarwp_pagina() {
	if ( ! radarwp_puo() ) {
		return;
	}
	radarwp_aggiorna_regole( false );
	$r      = radarwp_risultato( true );
	$doc    = radarwp_regole();
	$colore = radarwp_colore( $r['stato'] );
	$msg    = get_transient( 'radarwp_msg_' . get_current_user_id() );
	if ( $msg ) {
		delete_transient( 'radarwp_msg_' . get_current_user_id() );
	}
	$righe_ticket = explode( "\n", $r['ticket'] );
	$oggetto      = $r['ticket'] ? preg_replace( '/^Oggetto:\s*/', '', $righe_ticket[0] ) : '';
	$corpo        = $r['ticket'] ? trim( implode( "\n", array_slice( $righe_ticket, 1 ) ) ) : '';
	$mailto       = 'mailto:?subject=' . rawurlencode( $oggetto ) . '&body=' . rawurlencode( $corpo );
	$conteggio    = array();
	foreach ( $r['esiti'] as $e ) {
		$conteggio[ $e['verdetto'] ] = isset( $conteggio[ $e['verdetto'] ] ) ? $conteggio[ $e['verdetto'] ] + 1 : 1;
	}
	?>
	<div class="wrap radarwp">
	<style>
		.radarwp{max-width:1100px}.radarwp h1{display:flex;align-items:center;gap:10px}
		.rw-card{background:#fff;border:1px solid #dcdcde;border-radius:10px;padding:20px 24px;margin:16px 0}
		.rw-stato{display:flex;gap:18px;align-items:center;border-left:8px solid <?php echo esc_attr( $colore ); ?>}
		.rw-luce{width:54px;height:54px;border-radius:50%;background:<?php echo esc_attr( $colore ); ?>;flex:none;box-shadow:0 0 0 6px <?php echo esc_attr( $colore ); ?>22}
		.rw-stato h2{font-size:24px;margin:0 0 6px}.rw-stato p{margin:0;font-size:14px;color:#50575e}
		.rw-passi{counter-reset:p;list-style:none;margin:12px 0;padding:0}.rw-passi li{counter-increment:p;padding:8px 0 8px 44px;position:relative;font-size:15px}
		.rw-passi li:before{content:counter(p);position:absolute;left:0;top:4px;width:30px;height:30px;border-radius:50%;background:#2271b1;color:#fff;text-align:center;line-height:30px;font-weight:600}
		.rw-ticket{width:100%;min-height:220px;font:13px/1.5 Consolas,Menlo,monospace;background:#f6f7f7}
		.rw-tab{width:100%;border-collapse:collapse}.rw-tab td,.rw-tab th{padding:10px;border-bottom:1px solid #f0f0f1;text-align:left;vertical-align:top}
		.rw-pill{display:inline-block;padding:2px 10px;border-radius:20px;font-size:12px;font-weight:600;color:#fff;white-space:nowrap}
		.rw-esposto{background:#d63638}.rw-possibile,.rw-attenzione{background:#b58300}.rw-mitigato{background:#2271b1}.rw-non_applicabile,.rw-non_interessato{background:#8c8f94}.rw-corretto{background:#00a32a}
		.rw-alta{border-left:4px solid #d63638}.rw-media{border-left:4px solid #dba617}.rw-info{border-left:4px solid #8c8f94}
		.rw-voce{padding:10px 14px;margin:8px 0;background:#f6f7f7}.rw-voce code{display:block;margin-top:4px;white-space:pre-wrap}
		.rw-piede{color:#646970;font-size:12px}
		details summary{cursor:pointer}
	</style>
	<h1><span class="dashicons dashicons-shield" style="font-size:30px;width:30px;height:30px"></span> RadarWP</h1>
	<?php if ( $msg ) : ?>
		<div class="notice notice-success is-dismissible"><p><?php echo esc_html( $msg ); ?></p></div>
	<?php endif; ?>

	<div class="rw-card rw-stato">
		<div class="rw-luce" aria-hidden="true"></div>
		<div>
			<h2><?php echo esc_html( $r['titolo'] ); ?></h2>
			<p>PHP <strong><?php echo esc_html( $r['php'] ); ?></strong> (<?php echo esc_html( $r['sapi'] ); ?>)
			· <?php echo esc_html( isset( $conteggio['esposto'] ) ? $conteggio['esposto'] : 0 ); ?> a rischio
			· <?php echo esc_html( isset( $conteggio['possibile'] ) ? $conteggio['possibile'] : 0 ); ?> da verificare
			· regole del <?php echo esc_html( radarwp_data_it( $r['regole_data'] ) ); ?></p>
		</div>
	</div>

	<div class="rw-card">
	<?php if ( $r['ticket'] ) : ?>
		<h2>Cosa fare (5 minuti, nessuna competenza tecnica)</h2>
		<ol class="rw-passi">
			<li>Premi <strong>Copia il messaggio</strong>: è già scritto, con le versioni giuste.</li>
			<li>Apri l'assistenza del tuo hosting (di solito <em>Apri un ticket</em> o <em>Contatta il supporto</em>) e incollalo. Oppure premi <strong>Invia per email</strong>.</li>
			<li>Quando l'hosting ti risponde, torna qui e premi <strong>Ricontrolla</strong>.</li>
		</ol>
		<p>
			<button type="button" class="button button-primary button-hero" id="rw-copia">Copia il messaggio</button>
			<a class="button button-hero" href="<?php echo esc_attr( $mailto ); ?>">Invia per email</a>
			<a class="button button-hero" href="<?php echo esc_url( admin_url( 'admin.php?page=radarwp' ) ); ?>">Ricontrolla</a>
		</p>
		<textarea class="rw-ticket" id="rw-ticket" readonly><?php echo esc_textarea( $r['ticket'] ); ?></textarea>
		<p class="description">Nell'attesa, un firewall di rete come Cloudflare (anche gratuito) blocca gli attacchi PHP2Shell noti. Nessun plugin può farlo: l'attacco avviene prima che WordPress parta.</p>
	<?php else : ?>
		<h2>Nessuna azione necessaria</h2>
		<p>La versione di PHP del sito contiene tutte le correzioni note. RadarWP ricontrolla ogni giorno con le regole aggiornate e ti avvisa se cambia qualcosa.</p>
	<?php endif; ?>
	</div>

	<?php
	radarwp_riquadro_automatico( $r );
	$principali = array();
	$altri      = array();
	foreach ( $r['esiti'] as $e ) {
		if ( 'non_interessato' === $e['verdetto'] ) {
			continue;
		}
		if ( in_array( $e['verdetto'], array( 'esposto', 'possibile', 'attenzione', 'mitigato' ), true ) ) {
			$principali[] = $e;
		} else {
			$altri[] = $e;
		}
	}
	?>
	<div class="rw-card">
		<h2>Dettaglio delle vulnerabilità</h2>
		<?php if ( $principali ) : ?>
			<?php radarwp_tabella_esiti( $principali ); ?>
		<?php else : ?>
			<p>Nessuna vulnerabilità aperta.</p>
		<?php endif; ?>
		<?php if ( $altri ) : ?>
			<details style="margin-top:12px"><summary><?php echo esc_html( sprintf( 'Altre %d vulnerabilità controllate che non riguardano questo sito', count( $altri ) ) ); ?></summary>
				<?php radarwp_tabella_esiti( $altri ); ?>
			</details>
		<?php endif; ?>
	</div>

	<div class="rw-card" id="intrusioni">
		<h2>Il sito è già stato violato?</h2>
		<p>Chi ha usato queste falle prima dell'aggiornamento può aver lasciato file nascosti o amministratori falsi. Il controllo legge soltanto, non modifica nulla, e richiede fino a un minuto.</p>
		<?php radarwp_bottone( 'radarwp_controllo', 'Controlla i segni di intrusione', 'button button-primary' ); ?>
		<?php
		$c = json_decode( (string) get_option( 'radarwp_compromissione', '' ), true );
		if ( is_array( $c ) && isset( $c['voci'] ) ) :
			$alte = 0;
			foreach ( $c['voci'] as $v ) {
				$alte += 'alta' === $v['livello'] ? 1 : 0;
			}
			?>
			<p><strong><?php echo esc_html( $alte ? ( 1 === $alte ? '1 segnale importante trovato' : $alte . ' segnali importanti trovati' ) : 'Nessun segnale importante trovato' ); ?></strong> · controllo del <?php echo esc_html( $c['data'] ); ?> UTC</p>
			<?php foreach ( $c['voci'] as $v ) : ?>
				<div class="rw-voce rw-<?php echo esc_attr( $v['livello'] ); ?>">
					<strong><?php echo esc_html( $v['titolo'] ); ?></strong><br><?php echo esc_html( $v['dettaglio'] ); ?>
					<?php if ( $v['elementi'] ) : ?>
						<code><?php echo esc_html( implode( "\n", array_slice( $v['elementi'], 0, 50 ) ) ); ?></code>
					<?php endif; ?>
				</div>
			<?php endforeach; ?>
			<?php if ( $alte ) : ?>
				<p><strong>Se trovi segnali importanti:</strong> non cancellare nulla di fretta. Fai una copia del sito, cambia le password di amministratori, database e FTP, e fai controllare i file a un tecnico o al tuo hosting.</p>
			<?php endif; ?>
		<?php endif; ?>
	</div>

	<div class="rw-card" id="impostazioni">
		<h2>Aggiornamenti e avvisi</h2>
		<p>Le regole vengono scaricate ogni giorno da GitHub. In uso: versione <?php echo esc_html( (string) $doc['versione'] ); ?> del <?php echo esc_html( radarwp_data_it( $doc['aggiornate'] ) ); ?> (<?php echo esc_html( 'github' === $doc['_origine'] ? 'scaricate' : 'incluse nel plugin' ); ?>).</p>
		<?php radarwp_bottone( 'radarwp_aggiorna', 'Aggiorna le regole adesso' ); ?>
		<?php radarwp_bottone( 'radarwp_esporta', 'Scarica il rapporto per il tuo tecnico (JSON)' ); ?>
		<form method="post" action="<?php echo esc_url( admin_url( 'admin-post.php' ) ); ?>" style="margin-top:14px">
			<?php wp_nonce_field( 'radarwp_email' ); ?>
			<input type="hidden" name="action" value="radarwp_email">
			<label><input type="checkbox" name="attivi" value="1" <?php checked( '1', get_option( 'radarwp_avvisi_email', '1' ) ); ?>>
			Mandami un'email (<?php echo esc_html( get_option( 'admin_email' ) ); ?>) se il sito diventa a rischio</label>
			<button type="submit" class="button">Salva</button>
		</form>
	</div>

	<p class="rw-piede">RadarWP <?php echo esc_html( RADARWP_VERSIONE ); ?> · gratuito e open source · <a href="https://github.com/BITNBIT/radarwp" target="_blank" rel="noopener">GitHub</a> · <a href="https://bitnbit.com" target="_blank" rel="noopener">bitnbit.com</a> · Nessun dato del sito viene inviato: il plugin scarica soltanto le regole aggiornate. Un esito positivo non certifica la sicurezza del sito.</p>
	</div>
	<script>
	(function(){var b=document.getElementById('rw-copia');if(!b)return;b.addEventListener('click',function(){var t=document.getElementById('rw-ticket');var ok=function(){b.textContent='Copiato ✓';setTimeout(function(){b.textContent='Copia il messaggio'},2500)};if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(t.value).then(ok,function(){t.select();document.execCommand('copy');ok()})}else{t.select();document.execCommand('copy');ok()}})})();
	</script>
	<?php
}

function radarwp_tabella_esiti( $esiti ) {
	echo '<table class="rw-tab"><thead><tr><th>Stato</th><th>Vulnerabilità</th><th>Perché</th></tr></thead><tbody>';
	foreach ( $esiti as $e ) {
		echo '<tr><td><span class="rw-pill rw-' . esc_attr( $e['verdetto'] ) . '">' . esc_html( $e['etichetta'] ) . '</span></td>';
		echo '<td><strong>' . esc_html( $e['nome'] ) . '</strong><br><small>' . esc_html( implode( ', ', $e['cve'] ) ) . '</small></td><td>' . esc_html( $e['motivo'] );
		foreach ( $e['note'] as $n ) {
			echo '<br><em>' . esc_html( $n ) . '</em>';
		}
		echo '<details><summary>Spiegazione e rimedio</summary><p>' . esc_html( $e['spiegazione'] ) . '</p><p><strong>Cosa fare:</strong> ' . esc_html( $e['cosa_fare'] ) . '</p>';
		foreach ( $e['fonti'] as $f ) {
			echo '<a href="' . esc_url( $f ) . '" target="_blank" rel="noopener noreferrer">' . esc_html( $f ) . '</a><br>';
		}
		echo '</details></td></tr>';
	}
	echo '</tbody></table>';
}
