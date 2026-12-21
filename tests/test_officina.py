"""Officina: copia isolata, verifica, pacchetto e recupero (test della versione 2, adattati)."""
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from radarwp import officina as r  # noqa: E402


class Officina(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name).resolve()
        self._home = r.HOME
        r.HOME = self.root / "sessioni"
        self.addCleanup(setattr, r, "HOME", self._home)
        self.src = self.root / "negozio"
        shutil.copytree(BASE / "esempi" / "plugin-demo", self.src)
        self.php = self.src / "negozio.php"

    def work(self):
        return r.prepare(self.src, "<script>test</script>", True)

    def test_andata_e_ritorno(self):
        prima = self.php.read_bytes()
        self.assertTrue(prima.startswith(r.BOM))
        p = self.work()
        self.assertNotIn("<script>test", (p / "controlli.html").read_text(encoding="utf8"))
        self.assertEqual(self.php.read_bytes(), prima)
        self.assertEqual((p / "copia" / "negozio.php").read_bytes(), prima[3:])
        with self.assertRaises(ValueError):
            r.compare(p, True)
        d = r.compare(p)
        self.assertIn("negozio.php", (d / "differenze.diff").read_text(encoding="utf8"))
        z = r.compare(p, True) / "solo-staging.zip"
        with zipfile.ZipFile(z) as f:
            self.assertEqual(f.read("negozio/negozio.php"), prima[3:])
        self.assertEqual((r.restore(p) / "negozio.php").read_bytes(), prima)

    def test_sorgente_cambiato(self):
        p = self.work()
        self.php.write_bytes(self.php.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            r.compare(p)

    def test_modifica_dopo_verifica(self):
        p = self.work()
        r.compare(p)
        f = p / "copia" / "negozio.php"
        f.write_bytes(f.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            r.compare(p, True)

    def test_json_rotto(self):
        (self.src / "block.json").write_text("{")
        p = self.work()
        r.compare(p)
        with self.assertRaises(ValueError):
            r.compare(p, True)

    def test_file_aggiunto(self):
        p = self.work()
        (p / "copia" / "altro.js").touch()
        with self.assertRaises(ValueError):
            r.compare(p)

    def test_backup_alterato(self):
        p = self.work()
        (p / "originale.zip").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            r.restore(p)

    def test_niente_wp_config(self):
        (self.src / "wp-config.php").touch()
        with self.assertRaises(ValueError):
            self.work()

    def test_link(self):
        try:
            (self.src / "file").symlink_to(self.php)
        except OSError:
            self.skipTest("Link non consentiti")
        with self.assertRaises(ValueError):
            self.work()

    def test_tema(self):
        self.php.unlink()
        (self.src / "style.css").write_text("/*\nTheme Name: Demo\n*/\n")
        d = self.work()
        self.assertEqual(r.read_json(d / "sessione.json")["kind"], "tema")

    def test_report_importati(self):
        for dati in [{"vulnerabilities": {"pkg": {"severity": "low"}}}, {"advisories": {"p": [{"title": "test"}]}},
                     {"totals": {}, "files": {"f.php": {"messages": [{"line": 4, "message": "test"}]}}}]:
            path = self.root / "r.json"
            path.write_text(json.dumps(dati))
            self.assertEqual(len(r.read_json(r.imported(path) / "righe.json")), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
