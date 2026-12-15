"""0.2.1.372: Box-Simulator als Windows-ZIP für FM-Prüfer (--nur-fm, tragbare Daten)."""
from __future__ import annotations

import importlib.util
import threading
import time
from pathlib import Path
from unittest import mock

from carendmr.box.hardware import PI_HARDWARE, BoxHardware
from carendmr.box.simulator import voice as sim_voice
from carendmr.box.simulator.hardware import SimBridge, build_sim_hardware
from carendmr.box.simulator.run import simulator_settings

ROOT = Path(__file__).resolve().parents[1]
SPEC = (ROOT / "packaging" / "BoxSimulator.spec").read_text(encoding="utf-8")
BUILD = (ROOT / "packaging" / "build_box_sim.ps1").read_text(encoding="utf-8")
BAT = (ROOT / "packaging" / "box_sim" / "CarenFM-Simulator starten.bat").read_text(encoding="utf-8")
GUIDE = (ROOT / "docs" / "box" / "software" / "CARENFM_SIMULATOR_ANLEITUNG.md").read_text(encoding="utf-8")


def _entry():
    spec = importlib.util.spec_from_file_location("box_sim_entry", ROOT / "packaging" / "box_sim_entry.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------ Schalter
def test_pi_startet_weiter_im_dmr_netz():
    assert PI_HARDWARE.start_in_second_network is False


def test_kommandozeile_nur_fm(monkeypatch, capsys):
    from carendmr import app

    calls = []
    monkeypatch.setattr("carendmr.box.simulator.run.run_box_simulator",
                        lambda root, **kw: calls.append(kw) or 0)
    assert app.run(["--box-sim", "--nur-fm", "--fm-config", "config/fm_funknetz.local.json"]) == 0
    assert calls[-1] == {"fm": False, "fm_config": "config/fm_funknetz.local.json", "only_fm": True}
    assert app.run(["--nur-fm"]) == 2
    assert "--nur-fm ist nur zusammen mit --box-sim" in capsys.readouterr().err


def test_nur_fm_stellt_zweites_netz_auf_fm(tmp_path):
    second, path, extra = simulator_settings(tmp_path, fm=False, fm_config=None, only_fm=True)
    assert second == "fm" and path is not None and extra.startswith("nur FM")
    hw = build_sim_hardware(tmp_path, SimBridge(), second_network=second,
                            fm_config_path=path, only_fm=True)
    assert hw.start_in_second_network is True
    assert hw.fm_transmit is True   # gesperrt bleibt es außerhalb des Heimnetzes
    normal = build_sim_hardware(tmp_path, SimBridge(), second_network="fm", fm_config_path=path)
    assert normal.start_in_second_network is False


# ------------------------------------- ganze Box, Start gleich im FM-Netz
def test_box_startet_ohne_dmr_station_im_fm_netz(tmp_path, monkeypatch):
    import carendmr.application.station_settings_service as station_module
    import carendmr.box.audio_output as audio_module
    import carendmr.box.operation as operation_module
    import carendmr.box.web.server as web_module
    from carendmr.box.keypad import runner

    op = mock.MagicMock()
    op.talkgroup = None
    op.transmitting = False
    op.ready = True
    op.output_volume_percent = 100
    op.receive_muted = False
    op.current_call.return_value = None
    op.recent_heard.return_value = ()
    op.connection_state.return_value = ("disconnected", "")
    monkeypatch.setattr(operation_module, "BoxOperation", lambda *a, **k: op)
    monkeypatch.setattr(operation_module, "default_talkgroup", lambda root: 262)
    monkeypatch.setattr(audio_module, "BoxMixerOutput", lambda *a, **k: mock.MagicMock())
    monkeypatch.setattr(web_module, "make_server",
                        mock.Mock(side_effect=OSError("Port belegt (Test)")))
    station = mock.MagicMock()
    station.load.side_effect = AssertionError("DMR-Station darf nicht nötig sein")
    monkeypatch.setattr(station_module, "StationSettingsService", lambda root: station)
    monkeypatch.setattr(sim_voice.shutil, "which", lambda name: None)
    monkeypatch.setattr(sim_voice.sys, "platform", "linux")

    bridge = SimBridge()
    announced, logs = [], []
    ready = threading.Event()
    bridge.on_announce = announced.append
    bridge.on_log = logs.append
    bridge.on_ready = ready.set
    bridge.status_display = lambda root, actions, controller=None: (lambda message="": None)
    missing = tmp_path / "config" / "fm_funknetz.local.json"   # Zugang fehlt noch
    hw = build_sim_hardware(tmp_path, bridge, second_network="fm",
                            fm_config_path=missing, only_fm=True)
    hw = BoxHardware(**{**hw.__dict__, "status_display": bridge.status_display})
    result = {}

    def run():
        result["code"] = runner.run_box_keypad(tmp_path, say=logs.append, hardware=hw)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    try:
        assert ready.wait(20), logs
        deadline = time.monotonic() + 5
        while not any("FM-Zugangsdatei" in text for text in announced) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert any("FM-Zugangsdatei" in text for text in announced), announced
        station.load.assert_not_called()
        op.connect.assert_not_called()   # kein DMR-Anmeldeversuch beim Start
    finally:
        bridge.stop_event.set()
        thread.join(10)
    assert not thread.is_alive()
    assert result["code"] == 0


# ------------------------------------------------------------ Paket
def test_exe_startet_immer_den_simulator_mit_tragbaren_daten(tmp_path):
    entry = _entry()
    assert entry.simulator_argv(["--nur-fm"]) == ["--box-sim", "--nur-fm"]
    assert entry.simulator_argv(["--box-sim", "--fm"]) == ["--box-sim", "--fm"]
    exe = tmp_path / "CarenDMR-Box-Simulator.exe"
    assert entry.portable_data_dir(str(exe)) == tmp_path.resolve() / "daten"


def test_bauplan_ohne_firmware_zugangsdaten_und_webengine():
    assert "box_sim_entry.py" in SPEC
    assert '".local." in Path(source).name' in SPEC
    assert "firmware/" not in SPEC.lower()
    for module in ("carendmr.ui_qt", "carendmr.digifunk", "PySide6.QtWebEngineCore"):
        assert f'"{module}"' in SPEC
    assert "libopus-0.dll" in SPEC
    assert '"qpdf")' in SPEC   # Plugin braucht das weggelassene Qt6Pdf
    assert 'name="CarenDMR-Box-Simulator"' in SPEC


def test_build_skript_prueft_und_packt():
    assert "carendmr_md380_init_files" in BUILD          # Bridge ohne Firmware
    assert '"*.local.json"' in BUILD                      # Zugangsdaten-Sperre
    assert "check_dependencies.py" in BUILD
    assert "BoxSimulator.spec" in BUILD
    assert "Compress-Archive" in BUILD
    assert "CarenDMR-Box-Simulator-$version.zip" in BUILD
    assert "SHA-256" in BUILD
    assert "CarenFM-Simulator_Anleitung.pdf" in BUILD and "CarenFM-Anleitung.pdf" in BUILD


def test_startdatei_und_anleitung():
    assert "--nur-fm --fm-config config\\fm_funknetz.local.json" in BAT
    assert "http://localhost:8080" in GUIDE
    assert "empfängt im FM-Funknetz nur" in GUIDE
    assert "github.com/AxBa1964/CarenDMR" in GUIDE
    overview = (ROOT / "docs" / "DOKU_UEBERSICHT.md").read_text(encoding="utf-8")
    assert "CARENFM_SIMULATOR_ANLEITUNG.md" in overview


# ------------------------------------------- Messwerte als CSV (Prüfprotokoll)
def test_messwerte_csv_wie_dashboard(tmp_path):
    from carendmr.svxreflector.transmit import CSV_HEADER, TxReport, append_report_csv

    dashboard = (ROOT / "tools" / "fm_testreflektor_mitschnitt.py").read_text(encoding="utf-8")
    assert f'"{CSV_HEADER}"' in dashboard   # gleiche Spalten wie /api/durchgaenge.csv
    path = tmp_path / "logs" / "fm_tx_messwerte.csv"
    append_report_csv(path, TxReport(4.25, 212, -9.84, -27.31, 0, "PTT losgelassen"),
                      station="DK7EE-TEST", talkgroup=20, when=0)
    append_report_csv(path, TxReport(120.0, 6000, float("-inf"), float("-inf"), 3, "Zeitlimit 120 Sekunden"),
                      station="DK7EE-TEST", talkgroup=9990, when=0)
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and raw.count(b"\xef\xbb\xbf") == 1
    lines = raw.decode("utf-8-sig").split("\r\n")
    assert lines[0] == CSV_HEADER
    first = lines[1].split(";")
    assert first[1:] == ["DK7EE-TEST", "20", "4,2", "212", "", "-9,8", "-27,3", "PTT losgelassen", ""]
    second = lines[2].split(";")
    assert second[2] == "9990" and second[6] == "" and second[9] == "3 Werte begrenzt"


def test_box_schreibt_messwerte_in_logs():
    source = (ROOT / "carendmr" / "box" / "fm_operation.py").read_text(encoding="utf-8")
    assert 'TX_CSV = Path("logs") / "fm_tx_messwerte.csv"' in source
    assert "append_report_csv(" in source


def test_udp_folgenummern_auch_bei_zwei_threads_eindeutig():
    """Heartbeat- und Sende-Thread dürfen keine Folgenummer doppelt vergeben."""
    import struct

    from carendmr.svxreflector import client as client_module

    sent = []

    class Udp:
        def send(self, datagram):
            time.sleep(0)   # Thread-Wechsel provozieren
            sent.append(struct.unpack(">HHH", datagram[:6])[2])

    client = client_module.SvxReflectorClient.__new__(client_module.SvxReflectorClient)
    client._udp = Udp()
    client._client_id = 1
    client._udp_sequence = 0
    client._udp_lock = threading.Lock()
    threads = [threading.Thread(target=lambda: [client.send_audio(b"x") for _ in range(500)])
               for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(sent) == list(range(2000))
