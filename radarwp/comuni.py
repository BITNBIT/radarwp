"""Funzioni condivise: cartelle di lavoro, scrittura file, apertura nel browser."""
import datetime as dt
import os
import sys
import tempfile
import webbrowser
from pathlib import Path

LAVORI = Path.home() / "RadarWP-Lavori"


def cartella_uscita(prefisso, uscita=None):
    if uscita:
        d = Path(uscita)
        d.mkdir(parents=True, exist_ok=True)
        return d
    LAVORI.mkdir(parents=True, exist_ok=True)
    nome = "%s-%s-" % (prefisso, dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
    return Path(tempfile.mkdtemp(prefix=nome, dir=LAVORI))


def scrivi(percorso, testo):
    with open(percorso, "w", encoding="utf-8", newline="\n") as f:
        f.write(testo)


def apri(percorso):
    percorso = Path(percorso)
    try:
        if sys.platform == "win32":
            os.startfile(str(percorso))  # noqa: S606 - apre il rapporto locale
        else:
            webbrowser.open(percorso.resolve().as_uri())
    except Exception:
        pass
