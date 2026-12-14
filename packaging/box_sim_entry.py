"""Startpunkt der Windows-Exe „CarenDMR-Box-Simulator“ (eigenes ZIP, ohne Python).

Startet immer den Box-Simulator (``--box-sim``) und reicht weitere Schalter
durch, z. B. ``--nur-fm --fm-config config\\fm_funknetz.local.json``.
Die Daten liegen tragbar neben der Exe im Ordner ``daten`` – nicht in
``%LOCALAPPDATA%\\CarenDMR``, damit sich Simulator und ein installiertes
CarenDMR nicht gegenseitig die Einstellungen überschreiben.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from carendmr.app import run
from carendmr.app_paths import DATA_DIR_ENV


def simulator_argv(argv: list[str]) -> list[str]:
    args = [arg for arg in argv if arg != "--box-sim"]
    return ["--box-sim", *args]


def portable_data_dir(executable: str) -> Path:
    return Path(executable).resolve().parent / "daten"


def main() -> int:
    if getattr(sys, "frozen", False) and not os.environ.get(DATA_DIR_ENV, "").strip():
        os.environ[DATA_DIR_ENV] = str(portable_data_dir(sys.executable))
    return run(simulator_argv(sys.argv[1:]))


if __name__ == "__main__":
    raise SystemExit(main())
