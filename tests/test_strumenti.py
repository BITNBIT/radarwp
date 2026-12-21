"""Log, scansione, riga di comando e coerenza fra plugin, sonda e programma."""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from radarwp import VERSIONE, cli, log, scansione  # noqa: E402


class Log(unittest.TestCase):
    def test_esempio(self):
        e = log.analizza([BASE / "esempi" / "access.log"])
        titoli = " ".join(v["titolo"] for v in e["voci"])
        self.assertEqual(e["voci"][0]["livello"], "alta")
        self.assertIn("upload", titoli)
        self.assertIn("Scanner PHP2Shell (5)", titoli)
        self.assertIn("phpinfo", titoli)
        self.assertIn("Raffiche", titoli)
        self.assertEqual(e["non_riconosciute"], 1)
        self.assertFalse(any("vecchio.php" in x for v in e["voci"] for x in v["elementi"]))

    def test_gzip_e_data(self):
        import gzip
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "access.log.1.gz"
            with gzip.open(p, "wt") as f:
                f.write((BASE / "esempi" / "access.log").read_text())
            self.assertEqual(log.analizza([Path(t)], dal=dt.date(2026, 12, 1))["voci"], [])
            self.assertTrue(log.analizza([Path(t)])["voci"])


class Scansione(unittest.TestCase):
    def test_sito_demo(self):
        e = scansione.scansiona(BASE / "esempi" / "sito-demo")
        titoli = [v["titolo"] for v in e["voci"]]
        self.assertTrue(any("upload" in t for t in titoli))
        self.assertTrue(any("prima di ogni pagina" in t for t in titoli))
        self.assertFalse(any("index.php" in x for v in e["voci"] for x in v["elementi"]))

    def test_firme(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "plugin.php").write_text("<?php\n" + "ev" + "al(base64" + "_decode($x));\n")
            (d / "pulito.php").write_text("<?php\necho esc_html($titolo);\n")
            e = scansione.scansiona(d)
            el = [x for v in e["voci"] for x in v["elementi"]]
            self.assertTrue(any(x.startswith("plugin.php:2") for x in el))
            self.assertFalse(any("pulito.php" in x for x in el))


class RigaDiComando(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)

    def esegui(self, *argomenti):
        env = dict(os.environ, HOME=self.t.name, USERPROFILE=self.t.name)
        return subprocess.run([sys.executable, "-I", "-B", str(BASE / "radarwp.py"), *argomenti], capture_output=True, text=True, env=env, encoding="utf-8")

    def test_flotta(self):
        p = self.esegui("controlla", str(BASE / "esempi" / "siti"), "--offline", "--no-apri", "--uscita", self.t.name + "/out")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertTrue((Path(self.t.name) / "out" / "index.html").is_file())
        self.assertTrue((Path(self.t.name) / "out" / "negozio.example-messaggio-hosting.txt").is_file())
        r = json.loads((Path(self.t.name) / "out" / "risultati.json").read_text(encoding="utf-8"))
        self.assertEqual(len(r["siti"]), 4)

    def test_manuale_e_json(self):
        p = self.esegui("controlla", "--php", "8.4.29", "--offline", "--no-apri", "--json", "--uscita", self.t.name + "/m")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(json.loads(p.stdout)["siti"][0]["stato"], "corretto")

    def test_trascina_e_rilascia(self):
        self.assertEqual(cli.tipo_percorso(BASE / "esempi" / "access.log"), "log")
        self.assertEqual(cli.tipo_percorso(BASE / "esempi" / "siti"), "controlla")
        self.assertEqual(cli.tipo_percorso(BASE / "esempi" / "sito-demo"), "scansiona")
        self.assertEqual(cli.tipo_percorso(BASE / "esempi" / "siti" / "blog.example.json"), "controlla")
        p = self.esegui(str(BASE / "esempi" / "access.log"), "--no-apri")
        self.assertIn("Scanner PHP2Shell", p.stdout)

    def test_errore_chiaro(self):
        p = self.esegui("controlla", "--php", "otto", "--offline", "--no-apri")
        self.assertEqual(p.returncode, 3)
        self.assertIn("Versione di PHP non valida", p.stdout)


class Coerenza(unittest.TestCase):
    def test_copie_identiche(self):
        self.assertEqual((BASE / "regole" / "php-runtime.json").read_bytes(), (BASE / "plugin" / "radarwp" / "regole" / "php-runtime.json").read_bytes())
        self.assertEqual((BASE / "sonda" / "radarwp-sonda.php").read_bytes(), (BASE / "plugin" / "radarwp" / "includes" / "radarwp-sonda.php").read_bytes())

    def test_versioni_allineate(self):
        plugin = (BASE / "plugin" / "radarwp" / "radarwp.php").read_text(encoding="utf-8")
        readme = (BASE / "plugin" / "radarwp" / "readme.txt").read_text(encoding="utf-8")
        self.assertIn("Version:           " + VERSIONE, plugin)
        self.assertIn("define( 'RADARWP_VERSIONE', '%s' );" % VERSIONE, plugin)
        self.assertIn("Stable tag: " + VERSIONE, readme)
        self.assertIn("## [%s]" % VERSIONE, (BASE / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_nessun_riferimento_esterno_nei_rapporti(self):
        from radarwp import report
        self.assertNotRegex(report.CSS + report.pagina("x", "y"), r"https?://(?!github\.com/BITNBIT)")

    @unittest.skipUnless(shutil.which("php"), "PHP non installato")
    def test_sonda(self):
        p = subprocess.run(["php", str(BASE / "sonda" / "radarwp-sonda.php")], capture_output=True, text=True, encoding="utf-8", check=True)
        d = json.loads(p.stdout)
        self.assertEqual(d["schema"], "radarwp/2")
        self.assertIn("session.upload_progress.enabled", d["ini"])
        self.assertTrue(re.match(r"^\d+\.\d+\.\d+", d["php"]["versione"]))



@unittest.skipUnless(shutil.which("php"), "PHP non installato")
class Automatico(unittest.TestCase):
    def test_funzioni_pure(self):
        p = subprocess.run(["php", str(BASE / "tests" / "automatico.php")], capture_output=True, text=True, encoding="utf-8", check=True)
        o = json.loads(p.stdout)
        self.assertEqual(o["handler"], {"famiglia": "ea-php", "versione": "81", "suffisso": ""})
        self.assertIn("AddHandler application/x-httpd-ea-php84 .php .php8 .phtml", o["nuovo"])
        self.assertIn("“ea-php84” package", o["nuovo"])
        self.assertIn("RewriteEngine On", o["nuovo"])
        self.assertEqual(o["nuovo_handler"]["versione"], "84")
        self.assertEqual(o["alt"], {"famiglia": "alt-php", "versione": "74", "suffisso": "___lsphp"})
        self.assertIn("x-httpd-alt-php83___lsphp .php", o["alt_nuovo"])
        self.assertIsNone(o["nessuno"])
        self.assertEqual(o["ramo"], "8.4")
        self.assertTrue(o["firma_cambia"])
        self.assertEqual([o[k] for k in ("primo", "subito_dopo", "dopo_7_giorni", "quarto_sollecito", "problema_nuovo")],
                         [True, False, True, False, True])


if __name__ == "__main__":
    unittest.main(verbosity=2)
