<?php
// Prova delle funzioni pure di includes/automatico.php (senza WordPress).
require __DIR__ . '/../plugin/radarwp/includes/automatico.php';
$ht = "# BEGIN WordPress\nRewriteEngine On\n# END WordPress\n\n# php -- BEGIN cPanel-generated handler, do not edit\n# Set the \xe2\x80\x9cea-php81\xe2\x80\x9d package as the default \xe2\x80\x9cPHP\xe2\x80\x9d programming language.\n<IfModule mime_module>\n  AddHandler application/x-httpd-ea-php81 .php .php8 .phtml\n</IfModule>\n# php -- END cPanel-generated handler, do not edit\n";
$out = array();
$out['handler'] = radarwp_cpanel_handler( $ht );
$out['nuovo'] = radarwp_cpanel_sostituisci( $ht, '84' );
$out['nuovo_handler'] = radarwp_cpanel_handler( $out['nuovo'] );
$out['alt'] = radarwp_cpanel_handler( "AddHandler application/x-httpd-alt-php74___lsphp .php .php7 .phtml\n" );
$out['alt_nuovo'] = radarwp_cpanel_sostituisci( "AddHandler application/x-httpd-alt-php74___lsphp .php .php7 .phtml\n", '83' );
$out['nessuno'] = radarwp_cpanel_handler( "RewriteEngine On\n# AddHandler application/x-httpd-ea-php81 .php\n" );
$out['ramo'] = radarwp_ramo_da_cpanel( '84' );
$r1 = array( 'php' => '8.3.30', 'esiti' => array( array( 'id' => 'a', 'verdetto' => 'esposto' ), array( 'id' => 'b', 'verdetto' => 'corretto' ) ) );
$r2 = array( 'php' => '8.3.38', 'esiti' => array( array( 'id' => 'a', 'verdetto' => 'corretto' ) ) );
$f = radarwp_firma_problema( $r1 );
$out['firma_cambia'] = $f !== radarwp_firma_problema( $r2 );
$t = 1800000000;
$out['primo'] = radarwp_da_inviare( $f, null, $t );
$out['subito_dopo'] = radarwp_da_inviare( $f, array( 'firma' => $f, 'data' => $t, 'volte' => 1 ), $t + 3600 );
$out['dopo_7_giorni'] = radarwp_da_inviare( $f, array( 'firma' => $f, 'data' => $t, 'volte' => 1 ), $t + 7 * 86400 );
$out['quarto_sollecito'] = radarwp_da_inviare( $f, array( 'firma' => $f, 'data' => $t, 'volte' => 4 ), $t + 30 * 86400 );
$out['problema_nuovo'] = radarwp_da_inviare( 'altra', array( 'firma' => $f, 'data' => $t, 'volte' => 4 ), $t + 60 );
echo json_encode( $out, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES );
