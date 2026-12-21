#!/usr/bin/env python3
"""Avvio di RadarWP: python3 radarwp.py [comando] [opzioni]. Senza argomenti apre il menu."""
import os
import sys
from pathlib import Path

if sys.version_info < (3, 9):
    raise SystemExit("RadarWP richiede Python 3.9 o successivo: https://www.python.org/downloads/")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from radarwp.cli import main  # noqa: E402

COMANDI = {"controlla", "log", "scansiona", "officina", "importa", "regole", "auto"}

if __name__ == "__main__":
    argomenti = sys.argv[1:]
    if argomenti and argomenti[0] not in COMANDI and not argomenti[0].startswith("-"):
        argomenti = ["auto"] + argomenti
    codice = main(argomenti)
    if os.environ.get("RADARWP_PAUSA"):
        try:
            input("\nPremi Invio per chiudere...")
        except EOFError:
            pass
    raise SystemExit(codice)
