"""0.2.1.363: Box-Simulator am PC – Hardware-Schicht statt GPIO/I2S/HDMI."""
from __future__ import annotations

import base64
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from carendmr.box.hardware import PI_HARDWARE, BoxHardware, NoTailscale
from carendmr.box.keypad.config import TtsConfig
from carendmr.box.simulator import voice as sim_voice
from carendmr.box.simulator.hardware import (
    SimBridge,
    build_sim_hardware,
    resolve_fm_config,
)
from carendmr.box.simulator.run import simulator_settings

ROOT = Path(__file__).resolve().parents[1]
RUNNER = (ROOT / "carendmr" / "box" / "keypad" / "runner.py").read_text(encoding="utf-8")


# ------------------------------------------------------------ Pi bleibt Pi
def test_pi_hardware_ist_vorgabe_und_leer():
    assert PI_HARDWARE == BoxHardware()
    for field in ("button_source", "vibration", "voice", "status_display", "shutdown",
                  "second_network", "fm_config_path", "stop_event", "on_started"):
        assert getattr(PI_HARDWARE, field) is None
    for flag in ("network_setup", "reboot", "remote_maintenance", "self_update"):
        assert getattr(PI_HARDWARE, flag) is True


def test_runner_nimmt_ohne_hardware_die_pi_bausteine():
    assert "hw = hardware or PI_HARDWARE" in RUNNER
    assert "(hw.button_source or GpioButtonSource)(config.gpio, controller.feed)" in RUNNER
    assert "(hw.vibration or _make_vibration)(config.vibration_gpio)" in RUNNER
    assert "voice = build_voice(config.tts, device_index=None, say=say, player=box_player)" in RUNNER
    assert "from carendmr.box.display.service import start_status_display" in RUNNER
    assert "if hw.network_setup:" in RUNNER
    assert "apply_boot_wifi_file" in RUNNER and "run_box_onboarding" in RUNNER
    assert "wifi_setup_action=hotspot.toggle if hw.network_setup else None" in RUNNER
    assert "tailscale=None if hw.remote_maintenance else NoTailscale()" in RUNNER
    # Verwalteter Modus und systemctl-Abschaltung bleiben für den Pi erhalten.
    assert "elif managed:" in RUNNER
    assert "shutdown_action = system_control.shutdown" in RUNNER


def test_kommandozeile_box_keypad_unveraendert():
    app = (ROOT / "carendmr" / "app.py").read_text(encoding="utf-8")
    assert "return run_box_keypad(project_root)\n" in app


def test_no_tailscale_ist_nicht_installiert():
    ts = NoTailscale()
    assert ts.installed() is False
    with pytest.raises(RuntimeError):
        ts.up()


# ------------------------------------------------------------- Brücke
def test_bridge_tasten_gehen_an_den_controller_und_entprellen():
    times = iter([1.0, 1.1, 1.2, 1.3])
    bridge = SimBridge(clock=lambda: next(times))
    fed = []
    source = bridge.button_source({}, lambda key, pressed, now: fed.append((key, pressed, now)))
    assert bridge.ready and source.errors == []
    bridge.press("info")
    bridge.press("info")        # Tastatur-Wiederholung: ignoriert
    bridge.release("info")
    bridge.press("ptt")
    bridge.release_all()
    assert fed == [("info", True, 1.0), ("info", False, 1.1),
                   ("ptt", True, 1.2), ("ptt", False, 1.3)]
    source.close()
    assert not bridge.ready
    bridge.press("x")           # nach dem Ende: nichts
    assert len(fed) == 4


def test_bridge_ausschalten_beendet_nur_die_software():
    bridge = SimBridge()
    events = []
    bridge.on_power_off = lambda: events.append("aus")
    bridge.on_log = events.append
    bridge.shutdown()
    assert bridge.stop_event.is_set()
    assert events[-1] == "aus"
    assert "PC bleibt an" in events[0]


def test_bridge_vibration_meldet_ans_fenster():
    bridge = SimBridge()
    hits = []
    bridge.on_vibrate = lambda: hits.append(1)
    pulse, close = bridge.vibration(7)
    pulse()
    close()
    assert hits == [1]


def test_bridge_netzanzeige():
    bridge = SimBridge()
    assert bridge.network_label() == "Box startet …"
    op = SimpleNamespace(talkgroup=262, transmitting=False, ready=True)
    bridge.started({"switcher": SimpleNamespace(network="dmr", operation=op)})
    assert bridge.network_label() == "DMR · TG 262"
    op.transmitting = True
    assert bridge.network_label() == "DMR · TG 262 · SENDEN"
    fm = SimpleNamespace(talkgroup=20, transmitting=False, ready=False)
    bridge.started({"switcher": SimpleNamespace(network="fm", operation=fm)})
    assert bridge.network_label() == "FM-Funknetz · TG 20 · nicht verbunden"


def test_sim_hardware_schaltet_pi_funktionen_ab(tmp_path):
    bridge = SimBridge()
    hw = build_sim_hardware(tmp_path, bridge, second_network="fm",
                            fm_config_path=tmp_path / "x.local.json")
    assert hw.network_setup is False and hw.reboot is False
    assert hw.remote_maintenance is False and hw.self_update is False
    assert hw.stop_event is bridge.stop_event
    assert hw.second_network == "fm"
    assert hw.shutdown == bridge.shutdown


# ------------------------------------------------------------------ FM
def test_fm_vorgabe_ist_testreflektor(tmp_path):
    (tmp_path / "config").mkdir()
    assert resolve_fm_config(tmp_path, None) == tmp_path / "config" / "fm_testreflektor.local.json"
    (tmp_path / "config" / "fm_funknetz.local.json").write_text("{}", encoding="utf-8")
    assert resolve_fm_config(tmp_path, None) == tmp_path / "config" / "fm_funknetz.local.json"
    (tmp_path / "config" / "fm_testreflektor.local.json").write_text("{}", encoding="utf-8")
    assert resolve_fm_config(tmp_path, None) == tmp_path / "config" / "fm_testreflektor.local.json"
    assert resolve_fm_config(tmp_path, "eigen.local.json") == tmp_path / "eigen.local.json"


def test_simulator_ohne_fm_laesst_einstellung_der_box(tmp_path):
    assert simulator_settings(tmp_path, fm=False, fm_config=None) == (None, None, "")
    second, path, extra = simulator_settings(tmp_path, fm=True, fm_config=None)
    assert second == "fm" and path.name == "fm_testreflektor.local.json"
    assert "fm_testreflektor" in extra


def test_make_fm_operation_mit_fehlender_datei_meldet_klar(tmp_path):
    from carendmr.box.fm_operation import FmUnavailable, make_fm_operation

    with pytest.raises(FmUnavailable, match="FM-Zugangsdatei nicht nutzbar"):
        make_fm_operation(tmp_path, dmr=None, mixer=None,
                          config_path=tmp_path / "fehlt.local.json")
    with pytest.raises(FmUnavailable, match="noch nicht eingerichtet"):
        make_fm_operation(tmp_path, dmr=None, mixer=None)


def test_fm_ohne_sendeweg_bleibt_nur_empfang():
    from carendmr.box.fm_operation import TX_BLOCKED, BoxFmOperation, FmUnavailable

    fm = BoxFmOperation(SimpleNamespace(talkgroup=20), dmr=None, output=None,
                        decoder_factory=lambda: None, receiver_factory=lambda *a, **k: None)
    assert fm.tx_blocked_reason == TX_BLOCKED
    assert fm.transmitting is False
    with pytest.raises(FmUnavailable):
        fm.start_tx()


# --------------------------------------------------------------- Stimme
def test_sapi_anfrage_ist_base64_mit_umlauten():
    line = sim_voice.encode_request("Größe Übung", r"C:\Temp\ä.wav")
    text, path = line.strip().split("|")
    assert base64.b64decode(text).decode("utf-8") == "Größe Übung"
    assert base64.b64decode(path).decode("utf-8") == r"C:\Temp\ä.wav"


class _FakeProc:
    def __init__(self, answers):
        self.stdout = SimpleNamespace(readline=lambda: answers.pop(0))
        self.written = []
        self.stdin = SimpleNamespace(write=self.written.append, flush=lambda: None)

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


def test_sapi_stimme_startet_und_meldet_fehler():
    proc = _FakeProc(["READY Microsoft Hedda Desktop\n", "ERR kaputt\n"])
    voice = sim_voice.SapiVoice(lambda *a: None, popen=lambda *a, **k: proc)
    assert voice.name == "Microsoft Hedda Desktop"
    with pytest.raises(RuntimeError, match="kaputt"):
        voice.synthesize("Hallo")
    voice.close()
    assert proc.written[-1] == "QUIT\n"


def test_sapi_ohne_ready_wirft():
    proc = _FakeProc(["Fehler\n"])
    with pytest.raises(RuntimeError):
        sim_voice.SapiVoice(lambda *a: None, popen=lambda *a, **k: proc)


def test_pc_stimme_faellt_auf_text_zurueck(tmp_path, monkeypatch):
    monkeypatch.setattr(sim_voice.shutil, "which", lambda name: None)
    said = []
    voice = sim_voice.build_pc_voice(tmp_path, TtsConfig(), lambda *a: None, said.append,
                                     platform="linux")
    assert isinstance(voice, sim_voice.TextOnlyVoice)
    assert "nur als Text" in said[-1]


def test_piper_modell_wird_im_voices_ordner_gefunden(tmp_path):
    assert sim_voice.find_piper_model(tmp_path, TtsConfig()) is None
    (tmp_path / "voices").mkdir()
    model = tmp_path / "voices" / sim_voice.PIPER_MODEL_NAME
    model.write_bytes(b"x")
    assert sim_voice.find_piper_model(tmp_path, TtsConfig()) == model


def test_logging_voice_schreibt_ansage_ins_protokoll():
    seen, spoken = [], []
    inner = SimpleNamespace(speak=lambda text, stop: spoken.append(text), name="X")
    voice = sim_voice.LoggingVoice(inner, seen.append)
    voice.speak("Box bereit.", threading.Event())
    assert seen == spoken == ["Box bereit."]
    assert voice.name == "X"


# ------------------------------------------------------- Statusanzeige
def test_statusanzeige_mit_fenster_statt_hdmi(tmp_path, monkeypatch):
    pytest.importorskip("PIL")
    from carendmr.box.display import service

    monkeypatch.setattr("carendmr.box.keypad.status_info.box_status",
                        lambda: SimpleNamespace(ip_address="10.0.0.5"))
    images = []
    bridge = SimBridge()
    bridge.on_image = images.append
    op = SimpleNamespace(talkgroup=262, timeslot=2, call_type="group", ready=True,
                         transmitting=False, output_volume_percent=100, receive_muted=False,
                         agc_enabled=False, current_call=lambda: None,
                         recent_heard=lambda count=5: ())
    from carendmr.box.favorites import BoxChannel
    from carendmr.box.keypad.actions import BoxKeypadActions

    fav = SimpleNamespace(favorites=lambda network: [BoxChannel(262, "Deutschland", 2, "group")])
    actions = BoxKeypadActions(op, fav, SimpleNamespace(announce=lambda *a, **k: None),
                               background=lambda f: f())
    monkeypatch.setattr(service, "POLL_SECONDS", 0.05)
    stop = bridge.status_display(tmp_path, actions, controller=None)
    deadline = time.monotonic() + 5
    while not images and time.monotonic() < deadline:
        time.sleep(0.05)
    stop("")
    assert images, "kein Bild ans Fenster geliefert"
    from carendmr.box.display.render import HEIGHT, WIDTH

    assert images[0].size == (WIDTH, HEIGHT)


def test_ip_nur_wenn_es_eine_adresse_ist():
    from carendmr.box.keypad.status_info import box_status

    windows = box_status(runner=lambda cmd: "sethostname: Use the Network Control Panel Applet"
                         if cmd[0] == "hostname" else "")
    assert windows.ip_address == ""
    pi = box_status(runner=lambda cmd: "192.168.178.20 fd00::1" if cmd[0] == "hostname" else "Heim")
    assert pi.ip_address == "192.168.178.20" and pi.wifi_name == "Heim"


# ------------------------------------------------------ Kommandozeile
def test_kommandozeile_box_sim(monkeypatch, tmp_path, capsys):
    from carendmr import app

    calls = []
    monkeypatch.setattr("carendmr.box.simulator.run.run_box_simulator",
                        lambda root, **kw: calls.append(kw) or 0)
    assert app.run(["--box-sim", "--fm"]) == 0
    assert calls[-1] == {"fm": True, "fm_config": None, "only_fm": False}
    assert app.run(["--box-sim", "--fm-config", "config/x.local.json"]) == 0
    assert calls[-1] == {"fm": False, "fm_config": "config/x.local.json", "only_fm": False}
    assert app.run(["--fm"]) == 2
    assert "--fm ist nur zusammen mit --box-sim" in capsys.readouterr().err
    assert app.run(["--box-sim", "--gui"]) == 2


def test_startskript_vorhanden():
    bat = (ROOT / "start_box_sim.bat").read_text(encoding="utf-8")
    assert "main.py --box-sim %*" in bat


# ------------------------------------- ganze Box mit Simulator-Hardware
def test_ganze_box_laeuft_mit_simulator_hardware(tmp_path, monkeypatch):
    """run_box_keypad mit Simulator-Schicht: Begrüßung, Taste Info, Ausschalten."""
    import carendmr.box.operation as operation_module
    import carendmr.box.audio_output as audio_module
    import carendmr.box.web.server as web_module
    import carendmr.application.station_settings_service as station_module
    from carendmr.box.keypad import runner

    op = mock.MagicMock()
    op.talkgroup = 262
    op.timeslot = 2
    op.call_type = "group"
    op.transmitting = False
    op.ready = True
    op.output_volume_percent = 100
    op.receive_muted = False
    op.current_call.return_value = None
    op.recent_heard.return_value = ()
    op.connection_state.return_value = ("connected", "")
    monkeypatch.setattr(operation_module, "BoxOperation", lambda *a, **k: op)
    monkeypatch.setattr(operation_module, "default_talkgroup", lambda root: 262)
    monkeypatch.setattr(audio_module, "BoxMixerOutput", lambda *a, **k: mock.MagicMock())
    monkeypatch.setattr(web_module, "make_server",
                        mock.Mock(side_effect=OSError("Port belegt (Test)")))
    station = mock.MagicMock()
    station.station_callsign.return_value = "DL0TST"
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
    hw = build_sim_hardware(tmp_path, bridge)
    hw = BoxHardware(**{**hw.__dict__, "status_display": bridge.status_display})
    result = {}

    def run():
        result["code"] = runner.run_box_keypad(tmp_path, say=logs.append, hardware=hw)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    try:
        assert ready.wait(20), logs
        op.connect.assert_called_with(262)
        deadline = time.monotonic() + 5
        while "Box bereit. Tasten sind aktiv." not in announced and time.monotonic() < deadline:
            time.sleep(0.05)
        assert "Box bereit. Tasten sind aktiv." in announced
        # Neustart-Griff gibt es im Simulator nicht – der PC startet nie neu.
        assert hw.reboot is False
    finally:
        bridge.stop_event.set()
        thread.join(10)
    assert not thread.is_alive()
    assert result["code"] == 0
    op.close.assert_called()


# ------------------------------------------------------------- Fenster
def test_fenster_tasten_maus_tastatur_und_einrasten(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    from carendmr.box.simulator.window import KEYBOARD, KEY_LABELS, BoxSimulatorWindow

    app = QApplication.instance() or QApplication([])
    bridge = SimBridge()
    fed = []
    bridge.button_source({}, lambda key, pressed, now: fed.append((key, pressed)))
    window = BoxSimulatorWindow(bridge)
    assert set(window._buttons) == set(KEY_LABELS)
    assert set(KEYBOARD.values()) == set(KEY_LABELS)
    bridge.on_ready()
    app.processEvents()
    assert all(button.isEnabled() for button in window._buttons.values())

    window._buttons["info"].pressed.emit()
    window._buttons["info"].released.emit()
    window.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Space, Qt.NoModifier))
    window.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Space, Qt.NoModifier, "", True))
    window.keyReleaseEvent(QKeyEvent(QEvent.KeyRelease, Qt.Key_Space, Qt.NoModifier))
    window._toggle_latch("power")          # Rechtsklick: einrasten
    window._buttons["power"].released.emit()   # Maus loslassen ändert nichts
    window._toggle_latch("power")          # wieder lösen
    assert fed == [("info", True), ("info", False), ("ptt", True), ("ptt", False),
                   ("power", True), ("power", False)]

    bridge.on_announce("Box bereit.")
    bridge.on_vibrate()
    app.processEvents()
    assert "Box bereit." in window._log.toPlainText()
    bridge.on_power_off()
    app.processEvents()
    assert not window._buttons["ptt"].isEnabled()
    window.close()
    assert bridge.stop_event.is_set()
    assert not window._timer.isActive()
    window.deleteLater()
    app.processEvents()


def test_status_runner_liest_utf8_und_stuerzt_bei_fremder_codepage_nicht_ab(monkeypatch):
    """Windows: ``hostname -I`` antwortet in cp850 (0x81 = ü) – darf keinen Fehler werfen."""
    import subprocess

    from carendmr.box.keypad import status_info

    seen = {}

    def fake_run(command, **kwargs):
        seen.update(kwargs)
        raw = b"sethostname: Verwenden Sie die Systemsteuerung zum \x81ndern."
        return SimpleNamespace(stdout=raw.decode(kwargs["encoding"], kwargs["errors"]))

    monkeypatch.setattr(subprocess, "run", fake_run)
    out = status_info._default_runner(["hostname", "-I"])
    assert seen["encoding"] == "utf-8" and seen["errors"] == "replace"
    assert out.startswith("sethostname")
    assert status_info.box_status().ip_address == ""


# ------------------------------------------------------------ Testdaten
def test_testdaten_aus_pc_favoriten_und_fm_tg20(tmp_path):
    import json
    import shutil

    from carendmr.box.favorites import BoxFavoritesService
    from carendmr.box.simulator.testdata import seed_box_test_data

    (tmp_path / "config").mkdir()
    shutil.copy(ROOT / "config" / "favorites.default.json", tmp_path / "config")
    said = []
    assert seed_box_test_data(tmp_path, say=said.append) is True
    service = BoxFavoritesService(tmp_path)
    dmr = [(c.talkgroup, c.call_type) for c in service.favorites("dmr")]
    assert dmr == [(91, "group"), (9990, "private"), (262, "group"), (2623, "group")]
    assert [c.talkgroup for c in service.hotlist("dmr")] == [91, 9990, 262, 2623]
    assert [c.talkgroup if c else None for c in service.hotlist("fm")] == [20, 21, 9990, None]
    assert "localhost:8080" in said[0]
    # Zweiter Start: vorhandene Datei bleibt unberührt.
    path = tmp_path / "config" / "box_favorites.local.json"
    before = path.read_text(encoding="utf-8")
    assert seed_box_test_data(tmp_path, say=said.append) is False
    assert path.read_text(encoding="utf-8") == before
    # Datei da, aber ohne FM (z. B. vom ersten Simulatorstart): nur FM ergänzen.
    data = json.loads(before)
    data["fm"] = {"favorites": [], "hotlist": [None] * 4}
    path.write_text(json.dumps(data), encoding="utf-8")
    assert seed_box_test_data(tmp_path, say=said.append) is True
    again = BoxFavoritesService(tmp_path)
    assert [c.talkgroup for c in again.favorites("dmr")] == [91, 9990, 262, 2623]
    assert [c.talkgroup for c in again.favorites("fm")] == [20, 21, 9990]
    assert json.loads(before)["fm"]["favorites"][0]["name"] == "Test"


def test_testdaten_eigene_pc_favoriten_gehen_vor(tmp_path):
    import json

    from carendmr.box.favorites import BoxFavoritesService
    from carendmr.box.simulator.testdata import seed_box_test_data

    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "favorites.local.json").write_text(json.dumps(
        [{"target": 263, "custom_name": "Eigen", "timeslot": 2, "call_type": "group"}]), encoding="utf-8")
    (tmp_path / "config" / "favorites.default.json").write_text("[]", encoding="utf-8")
    seed_box_test_data(tmp_path, say=lambda text: None)
    service = BoxFavoritesService(tmp_path)
    assert [c.label() for c in service.favorites("dmr")] == ["Eigen (263)"]
    assert service.hotlist("dmr")[1] is None



# ------------------------------------------------- FM-Senden (Testreflektor)
def _resolver(address):
    return lambda host, port: [(None, None, None, None, (address, 0))]


def test_senden_nur_ins_heimnetz():
    from carendmr.svxreflector.transmit import FmTransmitError, ensure_home_network

    ensure_home_network("digifunk.local", resolve=_resolver("192.168.68.20"))
    ensure_home_network("localhost", resolve=_resolver("127.0.0.1"))
    with pytest.raises(FmTransmitError, match="Testreflektor"):
        ensure_home_network("reflector.example", resolve=_resolver("93.184.216.34"))
    with pytest.raises(FmTransmitError):
        ensure_home_network("svx.fm-funknetz.de", resolve=_resolver("10.0.0.1"))


def test_rahmen_mit_leisem_pegel_und_rest():
    import numpy as np

    from carendmr.svxreflector.transmit import to_frames

    rest = []
    frames = to_frames(np.full(500, 0.8, dtype="float32"), 0.5, rest)
    assert len(frames) == 1 and len(frames[0]) == 320 and len(rest) == 180
    assert frames[0][0] == int(np.int16(0.4 * 32767))
    frames = to_frames(np.full(200, 4.0, dtype="float32"), 1.0, rest)   # übersteuert → begrenzt
    assert len(frames) == 1 and max(frames[0]) == 32767 and len(rest) == 60


class _Encoder:
    def encode(self, frame):
        return bytes([len(frame) % 256])


def test_sender_sendet_nur_zwischen_start_und_stop():
    import numpy as np

    from carendmr.svxreflector.transmit import FmTransmitter

    sent, flushed, ended = [], [], []

    def microphone(stop, max_seconds, on_block):
        while not stop.is_set():
            on_block(np.zeros(320, dtype="float32"))
            stop.wait(0.02)

    tx = FmTransmitter(send_audio=sent.append, flush_audio=lambda: flushed.append(1),
                       encoder=_Encoder(), microphone=microphone, on_end=ended.append)
    assert not sent and not tx.active
    tx.start()
    time.sleep(0.15)
    assert tx.active
    tx.stop()
    count = len(sent)
    assert count >= 2 and flushed == [1] and ended == ["PTT losgelassen"]
    time.sleep(0.05)
    assert len(sent) == count and not tx.active


def test_sender_zeitlimit():
    from carendmr.svxreflector.transmit import FmTransmitter

    ended = []
    tx = FmTransmitter(send_audio=lambda b: None, flush_audio=lambda: None, encoder=_Encoder(),
                       microphone=lambda stop, max_seconds, on_block: None,
                       max_seconds=1, on_end=ended.append)
    tx.start()
    deadline = time.monotonic() + 2
    while not ended and time.monotonic() < deadline:
        time.sleep(0.01)
    assert ended == ["Zeitlimit 1 Sekunden"] and tx.stopped_by_limit
    assert not tx.active
    tx.stop()


class _TxReceiver:
    def __init__(self, *a, **k):
        from threading import Event
        self.disconnected = Event()
        self.sent = []

    def start(self):
        pass

    def process(self, timeout):
        threading.Event().wait(0.01)

    def close(self):
        pass

    def send_audio(self, data):
        self.sent.append(data)

    def flush_audio(self):
        self.sent.append(b"FLUSH")


def test_box_fm_mit_sendeweg_sendet_ueber_den_empfaenger():
    from carendmr.box.fm_operation import BoxFmOperation
    from carendmr.svxreflector.config import FmFunknetzConfig

    made = []

    def factory(receiver):
        tx = SimpleNamespace(active=False)
        tx.start = lambda: setattr(tx, "active", True)
        tx.stop = lambda: setattr(tx, "active", False)
        made.append((receiver, tx))
        return tx

    config = FmFunknetzConfig(callsign="DK7EE-TEST", auth_key="k", host="h", port=5300, talkgroup=20)
    fm = BoxFmOperation(config, dmr=None, output=None, decoder_factory=lambda: None,
                        receiver_factory=_TxReceiver, transmitter_factory=factory)
    assert fm.tx_blocked_reason == ""
    fm.connect(20)
    fm.start_tx()
    assert fm.transmitting and made[0][0] is fm._receiver
    fm.stop_tx()
    assert not fm.transmitting
    fm.start_tx()
    fm.connect(21)              # Talkgroup-Wechsel beendet das Senden
    assert not made[-1][1].active
    fm.close()


def test_make_fm_operation_sperrt_senden_ausserhalb_heimnetz(tmp_path, monkeypatch):
    from carendmr.box import fm_operation
    from carendmr.svxreflector import transmit

    monkeypatch.setattr(transmit.socket, "getaddrinfo", _resolver("93.184.216.34"))
    config = SimpleNamespace(host="svx.example")
    assert fm_operation._home_transmitter_factory(config, dmr=None, native=None) is None
    monkeypatch.setattr(transmit.socket, "getaddrinfo", _resolver("192.168.68.20"))
    assert callable(fm_operation._home_transmitter_factory(config, dmr=None, native=None))


def test_runner_reicht_senden_nur_mit_hardware_flag_durch():
    assert "config_path=hw.fm_config_path, transmit=hw.fm_transmit" in RUNNER
    assert PI_HARDWARE.fm_transmit is False


def test_mdns_name_mit_oeffentlicher_ipv6_gilt_als_heimnetz():
    from carendmr.svxreflector.transmit import FmTransmitError, ensure_home_network

    ensure_home_network("digifunk.local", resolve=_resolver("2a02:810d:1234::5"))
    with pytest.raises(FmTransmitError):
        ensure_home_network("digifunk.example.org", resolve=_resolver("2a02:810d:1234::5"))
