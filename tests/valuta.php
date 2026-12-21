<?php
// Uso: php tests/valuta.php regole.json caso.json  -> stampa il risultato in JSON
require __DIR__ . '/../plugin/radarwp/includes/motore.php';
$doc  = json_decode( file_get_contents( $argv[1] ), true );
$caso = json_decode( file_get_contents( $argv[2] ), true );
if ( ! radarwp_valida_regole( $doc ) ) { fwrite( STDERR, "regole non valide\n" ); exit( 3 ); }
echo json_encode( radarwp_valuta( $caso['fatti'], $doc, $caso['oggi'] ), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES );
