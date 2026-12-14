"""Start des Box-Simulators: ``python main.py --box-sim [--fm] [--nur-fm] [--fm-config DATEI]``."""
from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Callable


def simulator_settings(project_root: Path, *, fm: bool, fm_config: str | None,
                       only_fm: bool = False) -> tuple[str | None, Path | None, str]:
    """(zweites Netz, FM-Zugangsdatei, Titelzusatz) aus den Startschaltern."""
    from .hardware import resolve_fm_config

    if not fm and not fm_config and not only_fm:
        return None, None, ""
    path = resolve_fm_config(project_root, fm_config)
    if only_fm:
        return "fm", path, f"nur FM ({path.name})"
    return "fm", path, f"zweites Netz FM ({path.name})"


def run_box_simulator(project_root: Path, *, fm: bool = False, fm_config: str | None = None,
                      only_fm: bool = False, say: Callable[[str], None] = print) -> int:
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        say("Für den Box-Simulator fehlt PySide6 (pip install -r requirements.txt).")
        return 2

    from carendmr.box.keypad.runner import run_box_keypad

    from .hardware import SimBridge, build_sim_hardware
    from .window import BoxSimulatorWindow

    second, fm_path, extra = simulator_settings(project_root, fm=fm, fm_config=fm_config,
                                               only_fm=only_fm)
    bridge = SimBridge()
    hardware = build_sim_hardware(project_root, bridge, second_network=second,
                                  fm_config_path=fm_path, only_fm=only_fm)

    app = QApplication.instance() or QApplication(sys.argv[:1])
    window = BoxSimulatorWindow(bridge, title_extra=extra)
    window.resize(1100, 720)
    window.show()
    window.log("Simulator startet die Box-Software (gleicher Code wie auf dem Pi) …")
    if fm_path is not None:
        window.log(f"X doppelt wechselt ins FM-Netz über {fm_path}. Senden (PTT) nur, wenn "
                   "dieser Reflektor im Heimnetz liegt (Testreflektor), sonst nur Empfang.")
    try:
        from .testdata import seed_box_test_data

        seed_box_test_data(project_root, say=window.log)
    except Exception as error:
        window.log(f"Testdaten nicht angelegt: {error}")
    result = {"code": 0}

    def box_main() -> None:
        def log(text: str) -> None:
            window.log(text)
            say(text)
        try:
            result["code"] = run_box_keypad(project_root, say=log, hardware=hardware)
        except Exception as error:   # nie still sterben – im Fenster zeigen
            window.log(f"Box-Software abgebrochen: {error}")
            result["code"] = 2
        window.notify_finished(result["code"])

    thread = threading.Thread(target=box_main, name="CarenDMR-BoxSim", daemon=True)
    thread.start()
    app.exec()
    bridge.stop_event.set()
    thread.join(timeout=10.0)
    code = result["code"]
    # 42 = Aus-Taste (wie auf der Box); für den PC ist das ein normales Ende.
    return 0 if code == 42 else code
