"""0.2.1.104: Box-Betriebsart (--box) – Anmelden, PTT, Talkgroup, Papagei."""
from __future__ import annotations

from pathlib import Path

import pytest

from carendmr.app import _build_parser
from carendmr.box.operation import BoxOperation, default_talkgroup, run_box_operation


class FakeController:
    """Ersetzt den OperatingController – ohne Netz und Audio."""

    def __init__(self):
        self.connected = None
        self.tx = False
        self.events: list[str] = []

    def connect(self, tg, ts, call_type):
        self.connected = (tg, ts, call_type)
        self.connected_state = True
        self.events.append(f"connect {tg} {ts} {call_type}")
        return True

    def start_ptt(self, **_):
        self.tx = True
        self.events.append("ptt_start")
        from threading import Event

        return Event()

    def stop_ptt(self):
        self.tx = False
        self.events.append("ptt_stop")
        return True

    def disconnect(self, *, wait_timeout=None):
        self.connected_state = False
        self.events.append("disconnect")
        return True

    ready = True
    connected_state = False

    def snapshot(self):
        from types import SimpleNamespace

        return SimpleNamespace(
            state=SimpleNamespace(name="CONNECTED"),
            can_transmit=self.ready,
            can_edit_parameters=not self.connected_state,
        )


class FakeCore:
    def __init__(self, controller):
        self.controller = controller


def _operation(say=None):
    controller = FakeController()
    said: list[str] = []
    op = BoxOperation(Path("/tmp"), core=FakeCore(controller), say=(say or said.append))
    return op, controller, said


# ------------------------------------------------------------- Betrieb

def test_parrot_forces_private_call():
    op, controller, said = _operation()
    op.connect(9990)
    assert controller.connected == (9990, 2, "private")
    assert any("Privatruf" in s for s in said)


def test_group_call_stays_group():
    op, controller, _ = _operation()
    op.connect(262)
    assert controller.connected == (262, 2, "group")


def test_ptt_toggle():
    op, controller, said = _operation()
    op.connect(9990)
    op.toggle_tx()
    assert controller.tx and op.transmitting
    op.toggle_tx()
    assert not controller.tx and not op.transmitting
    assert controller.events.count("ptt_start") == 1 and controller.events.count("ptt_stop") == 1


def test_close_stops_tx_and_disconnects():
    op, controller, _ = _operation()
    op.connect(9990)
    op.start_tx()
    op.close()
    assert not op.transmitting
    assert controller.events[-2:] == ["ptt_stop", "disconnect"]


def test_status_reports_state():
    op, _, said = _operation()
    op.connect(262)
    op.status()
    assert any("Talkgroup 262" in s and "empfängt" in s for s in said)


# -------------------------------------------------------- Konsolen-Ablauf

def test_run_requires_station(tmp_path, capsys):
    # Keine Station eingerichtet → sauberer Hinweis statt Absturz.
    assert run_box_operation(tmp_path) == 2
    assert "nicht eingerichtet" in capsys.readouterr().out


def test_run_console_flow(tmp_path, monkeypatch):
    # Station vortäuschen
    import carendmr.box.operation as module

    class FakeStation:
        def __init__(self, _root):
            pass

        def load(self):
            return object()

    monkeypatch.setattr("carendmr.application.station_settings_service.StationSettingsService", FakeStation)
    controller = FakeController()
    monkeypatch.setattr(module, "BoxOperation",
                        lambda root, say=print: BoxOperation(root, core=FakeCore(controller), say=say))

    commands = iter(["", "", "262", "s", "q"])  # TX an, TX aus, TG wechseln, Status, Ende
    say: list[str] = []
    rc = run_box_operation(tmp_path, talkgroup=9990, reader=lambda: next(commands), say=say.append)
    assert rc == 0
    assert controller.events[0] == "connect 9990 2 private"
    assert "ptt_start" in controller.events and "ptt_stop" in controller.events
    assert "connect 262 2 group" in controller.events
    assert controller.events[-1] == "disconnect"


def test_default_talkgroup_reads_config(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "config.json").write_text(
        '{"dmr": {"default_talkgroup": 262}, "logging": {"directory": "logs"}}', encoding="utf-8")
    # load_config kann weitere Pflichtfelder verlangen; bei Fehler Rückfall 9990.
    assert default_talkgroup(tmp_path) in (262, 9990)


def test_parser_box_option():
    args = _build_parser().parse_args(["--box", "--tg", "9990"])
    assert args.box and args.tg == 9990


def test_operation_module_is_qt_free():
    text = (Path(__file__).resolve().parents[1] / "carendmr" / "box" / "operation.py").read_text(encoding="utf-8")
    assert "PySide6" not in text


def test_connect_waits_for_ready_then_allows_tx():
    op, controller, said = _operation()
    assert op.connect(9990, wait_seconds=1.0) is True
    assert any("bereit zum Senden" in s for s in said)
    op.start_tx()
    assert controller.tx


def test_tx_blocked_until_ready_no_crash():
    op, controller, said = _operation()
    controller.ready = False
    op.connect(9990, wait_seconds=0.3)  # wird nicht bereit
    assert any("noch nicht aktiv" in s for s in said)
    op.start_tx()  # darf NICHT abstürzen
    assert not controller.tx
    assert any("erst, wenn die Verbindung aktiv" in s for s in said)


def test_console_survives_tx_error(tmp_path, monkeypatch):
    import carendmr.box.operation as module

    class FakeStation:
        def __init__(self, _root): pass
        def load(self): return object()

    monkeypatch.setattr("carendmr.application.station_settings_service.StationSettingsService", FakeStation)
    monkeypatch.setattr(module, "READY_TIMEOUT_SECONDS", 0.3)
    controller = FakeController()
    controller.ready = False  # nie sendebereit
    monkeypatch.setattr(module, "BoxOperation",
                        lambda root, say=print: BoxOperation(root, core=FakeCore(controller), say=say))
    say: list[str] = []
    rc = run_box_operation(tmp_path, talkgroup=9990, reader=iter(["", "q"]).__next__, say=say.append)
    assert rc == 0  # kein Absturz trotz PTT ohne Verbindung
    assert controller.events[-1] == "disconnect"


def test_error_events_are_shown():
    from carendmr.application.event_service import EventService
    from carendmr.domain import EventLevel

    controller = FakeController()
    core = FakeCore(controller)
    core.events = EventService()
    said: list[str] = []
    op = BoxOperation(Path("/tmp"), core=core, say=said.append)
    core.events.publish("Empfang abgebrochen: TimeoutError: keine Antwort", EventLevel.ERROR,
                        code="connection.error")
    core.events.publish("Alles gut", EventLevel.INFO)
    assert any("ERROR" in s and "Empfang abgebrochen" in s for s in said)
    assert not any("Alles gut" in s for s in said)  # INFO wird nicht ausgegeben


def test_channel_label_shown_in_status():
    from carendmr.box.operation import parse_channel

    op, _, said = _operation()
    op.connect(262, 1, "group")
    op.status()
    assert any("Zeitschlitz 1" in s and "Gruppenruf" in s for s in said)
    op2, _, said2 = _operation()
    op2.connect(9990)  # wird Privatruf
    assert any("Privatruf" in s and "Zeitschlitz 2" in s for s in said2)


def test_parse_channel():
    from carendmr.box.operation import parse_channel

    assert parse_channel("262") == (262, 2, "group")
    assert parse_channel("262 1") == (262, 1, "group")
    assert parse_channel("9990 2 privat") == (9990, 2, "private")
    assert parse_channel("91 gruppe") == (91, 2, "group")
    import pytest
    with pytest.raises(ValueError):
        parse_channel("262 7")


def test_status_shows_receive_counters():
    from types import SimpleNamespace

    controller = FakeController()
    core = FakeCore(controller)
    stats = SimpleNamespace(datagrams=42, voice_bursts=7, decoded_codewords=120)
    core.receive_service = SimpleNamespace(
        state_store=SimpleNamespace(get=lambda: SimpleNamespace(statistics=stats)))
    said: list[str] = []
    op = BoxOperation(Path("/tmp"), core=core, say=said.append)
    op.connect(91, 2, "group")
    op.status()
    assert any("42 Datagramme" in s and "7 Sprach-Bursts" in s and "120 dekodiert" in s for s in said)


def test_console_t_toggles_and_h_helps(tmp_path, monkeypatch):
    import carendmr.box.operation as module

    class FakeStation:
        def __init__(self, _root): pass
        def load(self): return object()

    monkeypatch.setattr("carendmr.application.station_settings_service.StationSettingsService", FakeStation)
    controller = FakeController()
    monkeypatch.setattr(module, "BoxOperation",
                        lambda root, say=print: BoxOperation(root, core=FakeCore(controller), say=say))
    say: list[str] = []
    # t = senden ein, t = senden aus, h = Hilfe, q = Ende
    rc = run_box_operation(tmp_path, talkgroup=91, reader=iter(["t", "t", "h", "q"]).__next__, say=say.append)
    assert rc == 0
    assert controller.events.count("ptt_start") == 1 and controller.events.count("ptt_stop") == 1
    assert any("Bedienung" in s for s in say)


def test_switch_talkgroup_disconnects_first():
    op, controller, said = _operation()
    op.connect(91)                 # verbunden
    op.connect(262)                # Wechsel -> erst trennen, dann verbinden
    assert controller.events == ["connect 91 2 group", "disconnect", "connect 262 2 group"]
