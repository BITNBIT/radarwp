#!/usr/bin/env python3
"""Crea i pacchetti da pubblicare nella release: plugin, programma portatile e sonda.

Uso: python3 strumenti/costruisci.py  -> cartella dist/
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from radarwp import VERSIONE  # noqa: E402

SALTA = re.compile(r"(__pycache__|\.pyc$|\.DS_Store$|/_caso\.json$)")
DATA = (2026, 12, 21, 0, 0, 0)


def aggiungi(z, sorgente, nome):
    info = zipfile.ZipInfo(nome, DATA)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = (0o755 if nome.endswith((".py", ".sh")) else 0o644) << 16
    z.writestr(info, sorgente.read_bytes())


def cartella(z, radice, prefisso):
    for p in sorted(radice.rglob("*")):
        rel = p.relative_to(radice).as_posix()
        if p.is_file() and not SALTA.search("/" + rel):
            aggiungi(z, p, prefisso + rel)


def main():
    dist = BASE / "dist"
    if dist.exists():
        shutil.rmtree(dist)
    dist.mkdir()
    with zipfile.ZipFile(dist / "radarwp.zip", "w") as z:
        cartella(z, BASE / "plugin" / "radarwp", "radarwp/")
    nome = "RadarWP-%s-portatile" % VERSIONE
    with zipfile.ZipFile(dist / (nome + ".zip"), "w") as z:
        for f in ["RadarWP.cmd", "radarwp.py", "README.md", "LICENSE", "CHANGELOG.md"]:
            aggiungi(z, BASE / f, nome + "/" + f)
        for d in ["radarwp", "regole", "sonda", "esempi"]:
            cartella(z, BASE / d, "%s/%s/" % (nome, d))
        aggiungi(z, dist / "radarwp.zip", nome + "/plugin-wordpress/radarwp.zip")
    shutil.copy(BASE / "sonda" / "radarwp-sonda.php", dist / "radarwp-sonda.php")
    for p in sorted(dist.iterdir()):
        print("%-40s %8d byte" % (p.name, p.stat().st_size))


if __name__ == "__main__":
    main()
