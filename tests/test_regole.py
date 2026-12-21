"""Motore delle regole: parità Python/PHP, validazione, casi limite, aggiornamento automatico."""
import copy
import datetime as dt
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "strumenti"))
from radarwp import regole  # noqa: E402
import aggiorna_regole  # noqa: E402

DOC = regole.valida(json.loads((BASE / "regole" / "php-runtime.json").read_text(encoding="utf-8")))
OGGI = dt.date(2026, 12, 21)
PHP = shutil.which("php")


def caso(versione, sapi="fpm-fcgi", **ini):
    f = {"php": {"versione": versione, "sapi": sapi, "os": "Linux", "zts": False}, "ini": {}}
    for k, v in ini.items():
        f["ini"][k.replace("__", ".")] = v
    return f


def esito(r, rid):
    return next(e for e in r["esiti"] if e["id"] == rid)


class Motore(unittest.TestCase):
    def test_versioni(self):
        self.assertEqual(regole.versione("8.3.6-1ubuntu1.2")["distro"], True)
        self.assertEqual(regole.versione("8.6.0RC3")["tupla"], (8, 6, 0, 0))
        self.assertLess(regole.versione("8.6.0RC3")["tupla"], regole.versione("8.6.0")["tupla"])
        self.assertIsNone(regole.versione("otto"))

    def test_php2shell_esposto_e_corretto(self):
        self.assertEqual(esito(regole.valuta(caso("8.3.35"), DOC, OGGI), "php2shell-oom")["verdetto"], "esposto")
        self.assertEqual(esito(regole.valuta(caso("8.3.36"), DOC, OGGI), "php2shell-oom")["verdetto"], "corretto")

    def test_riga_di_comando(self):
        self.assertEqual(esito(regole.valuta(caso("8.3.1", "cli"), DOC, OGGI), "php2shell-oom")["verdetto"], "non_applicabile")

    def test_user_ini_non_protegge(self):
        r = regole.valuta(caso("8.3.30", session__upload_progress__enabled={"globale": "1", "locale": "0"}), DOC, OGGI)
        e = esito(r, "php2shell-upload-progress")
        self.assertEqual(e["verdetto"], "esposto")
        self.assertTrue(any(".user.ini" in n for n in e["note"]))

    def test_mod_php_conta_il_valore_locale(self):
        r = regole.valuta(caso("8.3.30", "apache2handler", session__upload_progress__enabled={"globale": "1", "locale": "0"}), DOC, OGGI)
        self.assertEqual(esito(r, "php2shell-upload-progress")["verdetto"], "possibile")
        self.assertEqual(esito(r, "upload-progress-serializer")["verdetto"], "non_applicabile")

    def test_distribuzione_da_verificare(self):
        r = regole.valuta(caso("8.3.6-0ubuntu0.24.04.5"), DOC, OGGI)
        self.assertEqual(esito(r, "php2shell-oom")["verdetto"], "possibile")

    def test_fine_supporto(self):
        self.assertEqual(esito(regole.valuta(caso("8.2.37"), DOC, OGGI), "fine-supporto")["verdetto"], "attenzione")
        self.assertEqual(esito(regole.valuta(caso("8.2.37"), DOC, dt.date(2027, 1, 1)), "fine-supporto")["verdetto"], "esposto")
        self.assertEqual(esito(regole.valuta(caso("7.4.33"), DOC, OGGI), "fine-supporto")["verdetto"], "esposto")
        self.assertEqual(regole.valuta(caso("8.2.37"), DOC, OGGI)["obiettivo"], "8.4.29")

    def test_mitigazione_piena(self):
        f = caso("8.5.12", fatal_error_backtraces="0")
        self.assertEqual(esito(regole.valuta(f, DOC, OGGI), "fatal-backtrace-ini")["verdetto"], "mitigato")

    def test_rami_non_interessati(self):
        self.assertEqual(esito(regole.valuta(caso("8.4.1"), DOC, OGGI), "fatal-backtrace-ini")["verdetto"], "non_interessato")
        self.assertEqual(esito(regole.valuta(caso("8.7.0"), DOC, OGGI), "fatal-backtrace-ini")["verdetto"], "corretto")

    def test_jit(self):
        acceso = caso("8.4.28", opcache__enable="1", opcache__jit="tracing", opcache__jit_buffer_size="64M")
        spento = caso("8.4.28", opcache__enable="1", opcache__jit="disable", opcache__jit_buffer_size="64M")
        self.assertEqual(esito(regole.valuta(acceso, DOC, OGGI), "opcache-jit-stale")["verdetto"], "possibile")
        self.assertEqual(esito(regole.valuta(spento, DOC, OGGI), "opcache-jit-stale")["verdetto"], "non_applicabile")

    def test_messaggio_hosting(self):
        r = regole.valuta(caso("8.3.30", session__upload_progress__enabled="1"), DOC, OGGI)
        self.assertIn("8.3.38", r["ticket"])
        self.assertIn("session.upload_progress.enabled = 0", r["ticket"])
        self.assertEqual(regole.valuta(caso("8.4.29"), DOC, OGGI)["ticket"], "")

    def test_validazione(self):
        for guasto in [lambda d: d.update(schema="altro"), lambda d: d["regole"].append(copy.deepcopy(d["regole"][1])),
                       lambda d: d["regole"][1]["condizioni"].append({"fatto": "x", "test": "esegui"}),
                       lambda d: d["regole"][1]["corretta_in"].update({"8.3": "8.4.1"}), lambda d: d.update(versione="1")]:
            d = copy.deepcopy(DOC)
            guasto(d)
            with self.assertRaises((ValueError, KeyError)):
                regole.valida(d)

    def test_cache_piu_recente_vince(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            nuovo = copy.deepcopy(DOC)
            nuovo["versione"] += 5
            c = Path(t) / "php-runtime.json"
            c.write_text(json.dumps(nuovo), encoding="utf-8")
            d = regole.carica_regole(offline=True, cache=c)
            self.assertEqual((d["versione"], d["_origine"]), (nuovo["versione"], "cache"))
            c.write_text("{rotto", encoding="utf-8")
            self.assertEqual(regole.carica_regole(offline=True, cache=c)["_origine"], "incluse")


def esegui_php(dati):
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(dati, f)
    try:
        return subprocess.run([PHP, str(BASE / "tests" / "valuta.php"), str(BASE / "regole" / "php-runtime.json"), f.name],
                              capture_output=True, check=True)
    finally:
        Path(f.name).unlink()


@unittest.skipUnless(PHP, "PHP non installato")
class Parita(unittest.TestCase):
    """Il plugin (PHP) e il programma (Python) devono dare lo stesso identico risultato."""

    def confronta(self, fatti, oggi):
        out = esegui_php({"fatti": fatti, "oggi": oggi.isoformat()}).stdout
        ph = json.loads(out.decode("utf-8"))
        py = regole.valuta(fatti, DOC, oggi)
        self.assertEqual(json.dumps(py, sort_keys=True, ensure_ascii=False), json.dumps(ph, sort_keys=True, ensure_ascii=False))

    def test_casi(self):
        casi = sorted((BASE / "tests" / "casi").glob("*.json")) + sorted((BASE / "esempi" / "siti").glob("*.json"))
        self.assertGreater(len(casi), 10)
        for p in casi:
            dati = json.loads(p.read_text(encoding="utf-8"))
            fatti, oggi = (dati["fatti"], dt.date.fromisoformat(dati["oggi"])) if "fatti" in dati else (dati, OGGI)
            with self.subTest(caso=p.name):
                self.confronta(fatti, oggi)

    def test_versioni_a_tappeto(self):
        for ver in ["7.0.33", "8.0.30", "8.1.31", "8.2.34", "8.2.36", "8.3.35", "8.3.37", "8.4.0RC1", "8.4.27", "8.5.11", "8.5.13", "8.6.0", "8.6.1", "9.0.0"]:
            for sapi in ["fpm-fcgi", "apache2handler", "litespeed", "cli"]:
                with self.subTest(ver=ver, sapi=sapi):
                    self.confronta(caso(ver, sapi, session__upload_progress__enabled={"globale": "1", "locale": "0"}), OGGI)

    def test_validazione_php_accetta_le_regole(self):
        self.assertEqual(esegui_php({"fatti": caso("8.3.1"), "oggi": "2026-12-21"}).returncode, 0)


class AggiornamentoAutomatico(unittest.TestCase):
    RISPOSTA = {
        "8.3.39": {"date": "14 Jan 2027", "tags": ["security"]},
        "8.4.30": {"date": "14 Jan 2027", "tags": ["security"]},
        "8.5.15": {"date": "14 Jan 2027", "tags": []},
        "8.3.38": {"date": "17 Dec 2026", "tags": ["security"]},
        "8.7.0": {"date": "18 Nov 2027", "tags": []},
        "8.1.31": {"date": "21 Nov 2024", "tags": ["security"]},
    }

    def test_nuovo_rilascio(self):
        nuovo, cambi = aggiorna_regole.applica(DOC, aggiorna_regole.rilasci(self.RISPOSTA), dt.date(2027, 1, 15))
        self.assertEqual(nuovo["rami"]["8.3"]["ultima"], "8.3.39")
        self.assertEqual(nuovo["rami"]["8.7"], {"fine_supporto": "2031-12-31", "ultima": "8.7.0"})
        self.assertNotIn("8.1", nuovo["rami"])
        r = next(x for x in nuovo["regole"] if x["id"] == "rilascio-sicurezza-2027-01-14")
        self.assertEqual(r["corretta_in"], {"8.3": "8.3.39", "8.4": "8.4.30"})
        self.assertGreater(nuovo["versione"], DOC["versione"])
        e = esito(regole.valuta(caso("8.3.38"), nuovo, dt.date(2027, 1, 15)), "rilascio-sicurezza-2027-01-14")
        self.assertEqual(e["verdetto"], "possibile")
        self.assertFalse(any("8.3.38" in c and "rilascio" in c for c in cambi))

    def test_niente_di_nuovo(self):
        attuali = {v["ultima"]: {"date": "17 Dec 2026", "tags": ["security"]} for v in DOC["rami"].values()}
        _, cambi = aggiorna_regole.applica(DOC, aggiorna_regole.rilasci(attuali), dt.date(2026, 12, 22))
        self.assertEqual(cambi, [])

    def test_risposta_strana(self):
        with self.assertRaises(ValueError):
            aggiorna_regole.rilasci({"errore": "x"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
