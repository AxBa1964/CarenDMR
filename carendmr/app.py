from __future__ import annotations

import argparse
import platform
import sys
from pathlib import Path
from typing import Sequence

from carendmr.app_paths import default_data_root, is_frozen, prepare_data_root
from carendmr.brandmeister.config import BrandMeisterConfigStore
from carendmr.brandmeister.listen import (
    MAX_LISTEN_SECONDS,
    LiveCallActivity, LiveListenProgress,
    listen_receive_only,
)
from carendmr.config import ConfigError, load_config
from carendmr.logging_setup import configure_logging
from carendmr.version import __version__


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="CarenDMR",
        description="Barrierefreier BrandMeister-DMR-Client in Entwicklung.",
    )
    parser.add_argument(
        "--gui", "--gui-qt",
        action="store_true",
        help="öffnet die neue funktionale Qt-Betriebsoberfläche",
    )
    parser.add_argument(
        "--easy",
        action="store_true",
        help="öffnet die extrem reduzierte barrierefreie Easy-Oberfläche",
    )
    parser.add_argument(
        "--digifunk",
        action="store_true",
        help="startet DigiFunk (Funkgerät für Sehende, Raspberry Pi 5) im Vollbild",
    )
    parser.add_argument(
        "--digifunk-gpio-test",
        action="store_true",
        help="DigiFunk: Bedienfeld am GPIO prüfen (Tasten, Drehregler, LEDs), Ende mit Strg+C",
    )
    parser.add_argument(
        "--digifunk-sprachtest",
        action="store_true",
        help="DigiFunk: Sprachassistent prüfen (Mikrofon, Weckwort „Hey Digi“, Befehle), Ende mit Strg+C",
    )
    parser.add_argument(
        "--fenster",
        action="store_true",
        help="mit --digifunk: im Fenster statt im Vollbild (zum Testen am PC)",
    )
    parser.add_argument(
        "--tg-monitor",
        action="store_true",
        help="öffnet nur den eigenständigen TG-Monitor",
    )
    parser.add_argument(
        "--listen",
        action="store_true",
        help=(
            "startet einen rein empfangenden TG91-/Timeslot-2-Livetest; "
            "ohne --duration läuft er bis Strg+C"
        ),
    )
    parser.add_argument(
        "--duration",
        type=float,
        metavar="SEKUNDEN",
        help=(
            "begrenzt --listen, --fm-listen bzw. --ysf-listen auf 1 bis 3600 Sekunden; "
            "ohne Angabe endet der Empfang mit Strg+C"
        ),
    )
    parser.add_argument(
        "--box",
        action="store_true",
        help="Box-Betriebsart: DMR funken über die Konsole (Empfang + PTT per Tastatur)",
    )
    parser.add_argument(
        "--box-selftest",
        action="store_true",
        help="Hardware-Selbsttest der Box: Lautsprecher, Mikrofon, Tasten, Vibration (ohne Funk)",
    )
    parser.add_argument(
        "--box-voice-test",
        action="store_true",
        help="Spracherkennung der Box testen (Modell laden, aufnehmen, erkennen; mit --wav aus Datei)",
    )
    parser.add_argument(
        "--box-zweig",
        metavar="ZWEIG",
        help="Box auf „main“ (Testversion vor der Freigabe) oder zurück auf „stabil“ stellen",
    )
    parser.add_argument(
        "--box-keypad",
        action="store_true",
        help="Box-Betriebsart mit GPIO-Tasten und Sprachansagen (Raspberry Pi)",
    )
    parser.add_argument(
        "--portable",
        action="store_true",
        help="DigiFunkPortable: portable Box mit 3,5-Zoll-Touch (quer 480 × 320) und 9 Tasten, Pi Zero 2 W",
    )
    parser.add_argument(
        "--portable-drehen",
        action="store_true",
        help="DigiFunkPortable: Bild um 180° drehen (Drehung 90° ↔ 270°) und Testbild zeigen",
    )
    parser.add_argument(
        "--portable-tasten-test",
        action="store_true",
        help="DigiFunkPortable: 9 Tasten und PTT prüfen (meldet je Druck Taste, GPIO, Aktion)",
    )
    parser.add_argument(
        "--portable-touch-test",
        action="store_true",
        help="DigiFunkPortable: Touch prüfen (zeigt Punkt und Knopf je Fingerdruck)",
    )
    parser.add_argument(
        "--box-sim",
        action="store_true",
        help="Box-Simulator am PC: Bildschirm-Tastenfeld statt GPIO, PC-Ton statt I2S (gleicher Box-Code)",
    )
    parser.add_argument(
        "--fm",
        action="store_true",
        help="mit --box-sim: zweites Netz FM-Funknetz (Vorgabe Testreflektor, nur Empfang)",
    )
    parser.add_argument(
        "--nur-fm",
        action="store_true",
        help="mit --box-sim: gleich im FM-Netz starten, ohne DMR-Station (für FM-Prüfer)",
    )
    parser.add_argument(
        "--box-shutdown-signal",
        action="store_true",
        help=argparse.SUPPRESS,  # intern: Abschalt-Ton für den Dienst-Wrapper
    )
    parser.add_argument(
        "--box-web",
        action="store_true",
        help="startet die Web-Verwaltung der CarenDMR-Box (Übersicht, DMR-Station)",
    )
    parser.add_argument(
        "--box-wifi-status",
        action="store_true",
        help="zeigt den WLAN-/Netz-Status der Box (nmcli), ändert nichts",
    )
    parser.add_argument(
        "--box-wifi-hotspot",
        action="store_true",
        help="öffnet den Einrichtungs-Hotspot „CarenDMR-Setup“ (nur wenn kein WLAN aktiv)",
    )
    parser.add_argument(
        "--box-wifi-hotspot-stop",
        action="store_true",
        help="schließt den Einrichtungs-Hotspot wieder",
    )
    parser.add_argument(
        "--box-wifi-apply-file",
        action="store_true",
        help="liest die WLAN-Datei von der Boot-Partition und verbindet (löscht sie danach)",
    )
    parser.add_argument(
        "--box-onboarding",
        action="store_true",
        help="WLAN-Onboarding: bei fehlendem WLAN Hotspot + Setup-Seite starten",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="mit --box-onboarding: Hotspot auch bei bestehendem WLAN starten (nur zum Testen)",
    )
    parser.add_argument(
        "--port",
        type=int,
        metavar="PORT",
        help="Port für --box-web (Vorgabe 8080)",
    )
    parser.add_argument(
        "--fm-listen",
        action="store_true",
        help=(
            "FM-Funknetz: anmelden und empfangen (nur Empfang, sendet nichts); "
            "Zugang in config/fm_funknetz.local.json"
        ),
    )
    parser.add_argument(
        "--ysf-listen",
        action="store_true",
        help=(
            "YSF/C4FM-Reflektor: anmelden und empfangen, DN-Sprache "
            "(nur Empfang, sendet nichts); Einstellungen in config/ysf.local.json"
        ),
    )
    parser.add_argument(
        "--tg",
        type=int,
        metavar="TALKGROUP",
        help="Talkgroup für --fm-listen (Vorgabe aus der Konfiguration, sonst 20)",
    )
    parser.add_argument(
        "--fm-config",
        metavar="DATEI",
        help=(
            "andere Zugangsdatei für --fm-listen, z. B. config/fm_testreflektor.local.json "
            "(Testreflektor, docs/kern/FM_TESTREFLEKTOR.md)"
        ),
    )
    parser.add_argument(
        "--codec-benchmark",
        action="store_true",
        help="misst die Rechenzeit des Sprach-Codecs (CarenDMR.box, Raspberry Pi)",
    )
    parser.add_argument(
        "--frames",
        type=int,
        metavar="ANZAHL",
        help="Anzahl der 20-ms-Rahmen für --codec-benchmark (Vorgabe 1500 = 30 s)",
    )
    parser.add_argument(
        "--wav",
        type=Path,
        metavar="DATEI",
        help="eigenes Testsignal für --codec-benchmark (WAV, 8000 Hz, mono, 16 Bit)",
    )
    parser.add_argument(
        "--setup-codec",
        action="store_true",
        help="lädt für --codec-benchmark die MD380-Firmware, falls sie fehlt",
    )
    return parser


def _show_status(project_root: Path) -> int:
    try:
        config = load_config(project_root / "config" / "config.json")
    except ConfigError as exc:
        print(f"CarenDMR konnte nicht gestartet werden: {exc}", file=sys.stderr)
        return 2

    logger = configure_logging(project_root / config["logging"]["directory"])

    logger.info("CarenDMR startet")
    logger.info("Version: %s", __version__)
    logger.info("Betriebssystem: %s %s", platform.system(), platform.release())
    logger.info("Python: %s", platform.python_version())
    logger.info("Standard-Talkgroup: %s", config["dmr"]["default_talkgroup"])

    print("CarenDMR")
    print("-" * 40)
    print(f"Version             : {__version__}")
    print(f"Betriebssystem      : {platform.system()} {platform.release()}")
    print(f"Python              : {platform.python_version()}")
    print(f"Standard-Talkgroup  : {config['dmr']['default_talkgroup']}")
    print("Status              : Empfangsgrundlage bereit")
    print()
    print("Hinweis: BrandMeister-Login und DMR-Empfang sind implementiert.")
    print("Live-Empfang starten: python main.py --listen")
    print("Die allgemeine Bedienoberfläche und PTT sind noch nicht enthalten.")

    logger.info("CarenDMR Empfangsgrundlage ist bereit")
    return 0


def _print_progress(progress: LiveListenProgress) -> None:
    print(
        "Zwischenstand nach "
        f"{int(progress.elapsed_seconds)} s: "
        f"Datagramme {progress.datagrams}, "
        f"Sprachbursts {progress.target_voice_bursts}, "
        f"Dekodierfehler {progress.decode_errors}, "
        f"korrigierte Fehler {progress.corrected_errors}, "
        f"verdeckte Bursts {progress.concealed_bursts}, "
        f"ungültige DMRD {progress.invalid_dmrd}"
    )


def _print_call_activity(activity: LiveCallActivity) -> None:
    if activity.active:
        print(
            f"Neuer Sprecher: DMR-ID {activity.source_id}, "
            f"Talkgroup {activity.talkgroup}, Timeslot {activity.timeslot}."
        )
    else:
        print(f"Sprechdurchgang von DMR-ID {activity.source_id} beendet.")


def _run_live_listen(project_root: Path, *, seconds: float | None) -> int:
    config_path = project_root / "config" / "brandmeister.local.json"

    try:
        config = BrandMeisterConfigStore(config_path).load()
        print(f"CarenDMR {__version__} – TG91-Live-Empfang")
        print("-" * 52)
        print("Betriebsart: rein empfangend")
        print("Talkgroup:   91")
        print("Timeslot:    2")
        if seconds is None:
            print("Dauer:       unbegrenzt; Ende mit Strg+C")
        else:
            print(f"Dauer:       maximal {seconds:g} Sekunden")
        print("DMRD-Senden: technisch nicht vorgesehen")
        print()
        print("Der lokale Audioweg wird kurz geprüft.")
        print("Danach beginnt der Live-Empfang.")
        result = listen_receive_only(
            config,
            seconds=seconds,
            progress_callback=_print_progress,
            call_activity_callback=_print_call_activity,
        )
    except Exception as error:
        print(f"Live-Empfang abgebrochen: {type(error).__name__}: {error}", file=sys.stderr)
        print("Es wurde kein DMRD-Paket gesendet.", file=sys.stderr)
        return 2

    print()
    print("Live-Empfang beendet.")
    print(f"Beendigung:                {'Strg+C' if result.interrupted else 'Zeitgrenze'}")
    print(f"Laufzeit:                  {result.elapsed_seconds:.1f} Sekunden")
    print(f"Authentifiziert:            {'ja' if result.authenticated else 'nein'}")
    print(f"Audioausgabe gestartet:     {'ja' if result.audio_started else 'nein'}")
    print("DMRD gesendet:              0")
    print(f"Datagramme empfangen:       {result.datagrams}")
    print(f"TG91/TS2-Sprachbursts:      {result.target_voice_bursts}")
    print(f"AMBE-Codewörter dekodiert:  {result.decoded_codewords}")
    print(f"PCM-Samples ausgegeben:     {result.decoded_samples}")
    print(f"Dekodierfehler:             {result.decode_errors}")
    print(f"Korrigierte AMBE-Fehler:    {result.corrected_errors}")
    print(f"Verdeckte fehlende Bursts:  {result.concealed_bursts}")
    print(f"Ungültige DMRD:             {result.invalid_dmrd}")
    print(f"Socket und Audio geschlossen: {'ja' if result.closed else 'nein'}")

    return 0 if result.authenticated and result.audio_started and result.closed else 2


def run(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    # Ab 0.2.1.88: project_root ist der Datenordner. Beim Start aus dem
    # Quellcode ist das wie bisher das Projektverzeichnis, in der Exe
    # %LOCALAPPDATA%\CarenDMR (siehe carendmr/app_paths.py).
    project_root = default_data_root()
    prepare_data_root(project_root)

    if is_frozen() and not (args.gui or args.easy or args.listen or args.tg_monitor):
        # Die Exe hat keine Konsole; ohne Angabe öffnet sie das Hauptfenster.
        args.gui = True

    if args.digifunk_gpio_test:
        from carendmr.digifunk.instance import InstanceLock, lock_path
        from carendmr.digifunk.panel import run_gpio_test

        lock = InstanceLock(lock_path(project_root))
        if not lock.acquire():   # DigiFunk hält die GPIO belegt
            print("DigiFunk läuft gerade und belegt das Bedienfeld – erst beenden "
                  "(Menü „Programm beenden“ oder  pkill -f \"main.py --digifunk\").")
            return 1
        try:
            return run_gpio_test()
        finally:
            lock.release()
    if args.digifunk_sprachtest:
        from carendmr.digifunk.voice_test import run_voice_test

        return run_voice_test(project_root)
    if args.fenster and not args.digifunk:
        print("--fenster ist nur zusammen mit --digifunk zulässig.", file=sys.stderr)
        return 2
    if args.digifunk:
        if any((args.gui, args.easy, args.listen, args.tg_monitor, args.fm_listen, args.ysf_listen,
                args.codec_benchmark, args.box, args.box_web, args.box_keypad)):
            print("--digifunk kann nicht mit einer anderen Betriebsart kombiniert werden.", file=sys.stderr)
            return 2
        from carendmr.digifunk.window import run_digifunk
        return run_digifunk(project_root, windowed=args.fenster)
    if args.fm and not args.box_sim:
        print("--fm ist nur zusammen mit --box-sim zulässig.", file=sys.stderr)
        return 2
    if args.nur_fm and not args.box_sim:
        print("--nur-fm ist nur zusammen mit --box-sim zulässig.", file=sys.stderr)
        return 2
    if args.box_sim:
        if any((args.gui, args.easy, args.listen, args.tg_monitor, args.fm_listen, args.ysf_listen,
                args.codec_benchmark, args.box, args.box_web, args.box_keypad,
                args.tg is not None, args.duration is not None, args.port is not None)):
            print("--box-sim kann nicht mit einer anderen Betriebsart kombiniert werden.", file=sys.stderr)
            return 2
        from carendmr.box.simulator.run import run_box_simulator
        return run_box_simulator(project_root, fm=args.fm, fm_config=args.fm_config,
                                 only_fm=args.nur_fm)
    if args.tg_monitor and (args.gui or args.easy or args.listen):
        print("--tg-monitor kann nicht mit einer anderen Betriebsart kombiniert werden.", file=sys.stderr)
        return 2
    if (args.gui or args.easy) and args.listen:
        print("Eine GUI und --listen können nicht gleichzeitig verwendet werden.", file=sys.stderr)
        return 2
    if args.fm_listen and (args.gui or args.easy or args.listen or args.tg_monitor):
        print("--fm-listen kann nicht mit einer anderen Betriebsart kombiniert werden.", file=sys.stderr)
        return 2
    if args.ysf_listen and any((args.gui, args.easy, args.listen, args.tg_monitor, args.fm_listen,
                                args.codec_benchmark, args.box, args.box_web, args.box_keypad,
                                args.tg is not None)):
        print("--ysf-listen kann nicht mit einer anderen Betriebsart kombiniert werden.", file=sys.stderr)
        return 2
    if args.fm_config is not None and not args.fm_listen:
        print("--fm-config ist nur zusammen mit --fm-listen oder --box-sim zulässig.", file=sys.stderr)
        return 2
    if args.tg is not None and not (args.fm_listen or args.box):
        print("--tg ist nur zusammen mit --fm-listen oder --box zulässig.", file=sys.stderr)
        return 2
    if args.duration is not None and not (args.listen or args.fm_listen or args.ysf_listen):
        print("--duration ist nur zusammen mit --listen, --fm-listen oder --ysf-listen zulässig.", file=sys.stderr)
        return 2
    if args.duration is not None and not 1 <= args.duration <= MAX_LISTEN_SECONDS:
        print(
            f"--duration muss zwischen 1 und {int(MAX_LISTEN_SECONDS)} Sekunden liegen.",
            file=sys.stderr,
        )
        return 2
    benchmark_options = args.frames is not None or args.wav is not None or args.setup_codec
    if benchmark_options and not args.codec_benchmark:
        print("--frames, --wav und --setup-codec gehören zu --codec-benchmark.", file=sys.stderr)
        return 2
    if args.codec_benchmark:
        if args.gui or args.easy or args.listen or args.tg_monitor:
            print("--codec-benchmark kann nicht mit einer anderen Betriebsart kombiniert werden.", file=sys.stderr)
            return 2
        if args.frames is not None and not 100 <= args.frames <= 30000:
            print("--frames muss zwischen 100 und 30000 liegen.", file=sys.stderr)
            return 2
        from carendmr.box.codec_benchmark import DEFAULT_FRAMES, run_codec_benchmark_cli
        return run_codec_benchmark_cli(
            project_root,
            frames=args.frames or DEFAULT_FRAMES,
            wav=args.wav,
            setup_codec=args.setup_codec,
        )
    if args.box_voice_test:
        from carendmr.box.voice.cli import run_voice_test
        return run_voice_test(project_root, wav=args.wav)
    if args.box_zweig:
        from carendmr.box.updater import run_switch_branch
        return run_switch_branch(project_root, args.box_zweig)
    if args.box_selftest:
        from carendmr.box.selftest import run_selftest
        return run_selftest(project_root)
    if args.box_shutdown_signal:
        from carendmr.box.keypad.runner import play_shutdown_signal
        return play_shutdown_signal(project_root)
    if args.box_wifi_status:
        from carendmr.box.wifi import run_wifi_status
        return run_wifi_status(project_root)
    if args.box_wifi_hotspot:
        from carendmr.box.wifi import run_start_hotspot
        return run_start_hotspot(project_root)
    if args.box_wifi_hotspot_stop:
        from carendmr.box.wifi import run_stop_hotspot
        return run_stop_hotspot(project_root)
    if args.box_wifi_apply_file:
        from carendmr.box.wifi import run_apply_wifi_file
        return run_apply_wifi_file(project_root)
    if args.box_onboarding:
        from carendmr.box.onboarding import run_onboarding_command
        return run_onboarding_command(project_root, force=args.force)
    if args.portable_drehen:
        from carendmr.portable.hardware import run_rotate
        return run_rotate(project_root)
    if args.portable_tasten_test:
        from carendmr.portable.hardware import run_key_test
        return run_key_test(project_root)
    if args.portable_touch_test:
        from carendmr.portable.hardware import run_touch_test
        return run_touch_test(project_root)
    if args.portable:
        if any((args.gui, args.easy, args.listen, args.tg_monitor, args.fm_listen, args.ysf_listen,
                args.codec_benchmark, args.box, args.box_web, args.box_keypad,
                args.tg is not None)):
            print("--portable kann nicht mit einer anderen Betriebsart kombiniert werden.", file=sys.stderr)
            return 2
        from carendmr.portable.hardware import run_portable
        return run_portable(project_root)
    if args.box_keypad:
        if any((args.gui, args.easy, args.listen, args.tg_monitor, args.fm_listen,
                args.codec_benchmark, args.box, args.box_web)):
            print("--box-keypad kann nicht mit einer anderen Betriebsart kombiniert werden.", file=sys.stderr)
            return 2
        from carendmr.box.keypad.runner import run_box_keypad
        return run_box_keypad(project_root)
    if args.box:
        if any((args.gui, args.easy, args.listen, args.tg_monitor, args.fm_listen, args.codec_benchmark, args.box_web)):
            print("--box kann nicht mit einer anderen Betriebsart kombiniert werden.", file=sys.stderr)
            return 2
        if args.tg is not None and args.tg < 1:
            print("--tg muss eine positive Zahl sein.", file=sys.stderr)
            return 2
        from carendmr.box.operation import run_box_operation
        return run_box_operation(project_root, talkgroup=args.tg)
    if args.box_web:
        if any((args.gui, args.easy, args.listen, args.tg_monitor, args.fm_listen, args.codec_benchmark)):
            print("--box-web kann nicht mit einer anderen Betriebsart kombiniert werden.", file=sys.stderr)
            return 2
        port = args.port or 8080
        if not 1 <= port <= 65535:
            print("--port muss zwischen 1 und 65535 liegen.", file=sys.stderr)
            return 2
        from carendmr.box.web.server import run_box_web
        return run_box_web(project_root, port=port)
    if args.port is not None and not args.box_web:
        print("--port ist nur zusammen mit --box-web zulässig.", file=sys.stderr)
        return 2
    if args.fm_listen:
        if args.tg is not None and args.tg < 1:
            print("--tg muss eine positive Zahl sein.", file=sys.stderr)
            return 2
        from carendmr.svxreflector.listen import run_fm_listen
        return run_fm_listen(
            project_root, seconds=args.duration, talkgroup=args.tg,
            config_file=Path(args.fm_config) if args.fm_config else None,
        )
    if args.ysf_listen:
        from carendmr.ysf.listen import run_ysf_listen
        return run_ysf_listen(project_root, seconds=args.duration)
    if args.tg_monitor:
        from carendmr.tg_monitor.window import run_tg_monitor
        return run_tg_monitor(project_root)
    if args.listen:
        return _run_live_listen(project_root, seconds=args.duration)
    if args.easy:
        from carendmr.ui_qt.easy_window import run_easy_gui
        return run_easy_gui(project_root)
    if args.gui:
        from carendmr.ui_qt import run_gui
        return run_gui(project_root)

    return _show_status(project_root)
