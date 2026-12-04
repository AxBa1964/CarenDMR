"""0.2.1.212: Verbindung der Box – Grund ansagen, selbst neu verbinden, Testzweig.

Ohne Netz, ohne Audio; Git-Teile mit Wegwerf-Repositories.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from carendmr.application.receive_service import ReceiveService
from carendmr.brandmeister.config import BrandMeisterConfig
from carendmr.brandmeister.listen import ConnectionLostError, listen_receive_only
from carendmr.brandmeister.protocol import LoginState
from carendmr.box import connection_watch as cw
from carendmr.box.favorites import BoxFavoritesService
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.box.keypad.announce import Announcer, FakeVoice
from carendmr.box.operation import BoxOperation
from carendmr.box.updater import BRANCH, BoxUpdater, run_switch_branch
from carendmr.network import NetworkReceiveTimeout

DMR_ID = 1_234_567


# ------------------------------------------------- Wächter in der Empfangsschleife
class FakeTransport:
    def __init__(self, packets):
        self.packets = list(packets)

    def send(self, packet):
        pass

    def receive(self):
        if self.packets:
            return self.packets.pop(0)
        raise NetworkReceiveTimeout("nichts")


class FakeClient:
    def __init__(self, config, packets):
        self.config = config
        self.transport = FakeTransport(packets)
        self.state = LoginState.DISCONNECTED

    def login(self):
        self.state = LoginState.CONNECTED

    def send_ping(self):
        pass

    def close(self):
        self.transport = None
        self.state = LoginState.DISCONNECTED


class FakeOutput:
    def __init__(self, **_):
        self.is_open = False

    def start(self):
        self.is_open = True

    def write(self, samples):
        pass

    def close(self):
        self.is_open = False


class Clock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        self.value += 0.05
        return self.value


def _listen(packets, **kw):
    config = BrandMeisterConfig(host="example.invalid", port=62031, dmr_id=DMR_ID,
                                password="fixture", callsign="N0TEST")
    return listen_receive_only(config, client_factory=lambda _c: FakeClient(config, packets),
                               output_factory=FakeOutput, decoder_factory=lambda: None,
                               monotonic=Clock(), sleep=lambda _s: None, **kw)


def test_ohne_waechter_wie_bisher():
    result = _listen([], seconds=5.0)
    assert result.authenticated and result.closed


def test_waechter_meldet_schweigenden_server():
    with pytest.raises(ConnectionLostError, match="antwortet nicht mehr"):
        _listen([], seconds=None, link_timeout_seconds=10.0)


def test_waechter_meldet_beendete_verbindung():
    with pytest.raises(ConnectionLostError, match="beendet"):
        _listen([b"MSTCL" + DMR_ID.to_bytes(4, "big")], seconds=None, link_timeout_seconds=10.0)


def test_pong_haelt_verbindung_am_leben():
    pong = b"MSTPONG" + DMR_ID.to_bytes(4, "big")
    result = _listen([pong] * 3, seconds=4.0, link_timeout_seconds=10.0)
    assert result.closed


def test_receive_service_gibt_waechter_weiter(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "brandmeister.local.json").write_text(json.dumps({
        "host": "example.invalid", "port": 62031, "dmr_id": DMR_ID, "password": "x",
        "callsign": "N0TEST"}), encoding="utf-8")
    seen = []

    def listen(config, **kwargs):
        seen.append(kwargs.get("link_timeout_seconds"))
        raise ConnectionLostError("Der Server antwortet nicht mehr.")

    service = ReceiveService(tmp_path, listen_function=listen)
    service.start()
    service.wait(5)
    service.set_link_timeout(30.0)
    service.start()
    service.wait(5)
    assert seen == [None, 30.0]
    assert service.state_store.get().message == "Der Server antwortet nicht mehr."


# ------------------------------------------------------------ Gründe
@pytest.mark.parametrize("message, reason", [
    ("Der Servername 'master2.bm262.de' konnte nicht aufgelöst werden.", cw.NO_INTERNET),
    ("Das UDP-Paket konnte nicht gesendet werden.", cw.NO_INTERNET),
    ("Der BrandMeister-Master hat die Anmeldung nicht bestätigt. Das Zeitlimit wurde überschritten.",
     cw.SERVER_SILENT),
    ("Der Server antwortet nicht mehr (seit 30 Sekunden keine Antwort).", cw.SERVER_SILENT),
    ("… nicht bestätigt. Der Server antwortete mit MSTNAK.", cw.REJECTED),
    ("Der Server hat die Verbindung beendet.", cw.SERVER_ENDED),
    ("Die Datei 'config/brandmeister.local.json' fehlt.", cw.STATION_MISSING),
    ("Das BrandMeister-Hotspot-Passwort fehlt.", cw.STATION_MISSING),
    ("irgendwas Neues", cw.UNKNOWN),
])
def test_grund_aus_meldung(message, reason):
    assert cw.reason_text(message) == reason


def test_ansage_je_zustand():
    assert cw.explain_not_connected("connecting", "") == f"{cw.NOT_CONNECTED} {cw.CONNECTING}"
    assert cw.explain_not_connected("error", "Zeitlimit") == f"{cw.NOT_CONNECTED} {cw.SERVER_SILENT}"
    assert "Talkgroup wählen" in cw.explain_not_connected("disconnected", "")


# -------------------------------------------------------- Box-Betrieb
class FakeController:
    def __init__(self):
        self.state = "disconnected"
        self.connects = []

    def snapshot(self):
        from carendmr.application.radio_state_machine import RadioState, RadioStateSnapshot

        return RadioStateSnapshot(RadioState(self.state))

    def connect(self, tg, ts, call_type):
        self.connects.append(tg)
        self.state = "connected"

    def disconnect(self, wait_timeout=None):
        self.state = "disconnected"


class FakeStore:
    def __init__(self):
        self.message = ""

    def get(self):
        return type("S", (), {"message": self.message})()


class FakeCore:
    def __init__(self):
        self.controller = FakeController()
        self.receive_service = type("R", (), {})()
        self.receive_service.state_store = FakeStore()
        self.link = None
        self.receive_service.set_link_timeout = lambda s: setattr(self, "link", s)


def test_operation_zustand_grund_und_wunsch():
    core = FakeCore()
    op = BoxOperation(Path("."), core=core, say=lambda _t: None, announce_connect=False)
    assert not op.wants_connection
    op.set_link_timeout(30.0)
    assert core.link == 30.0
    assert op.connect(262, wait_seconds=0.5) and op.wants_connection
    core.controller.state = "error"
    core.receive_service.state_store.message = "Das UDP-Paket konnte nicht gesendet werden."
    assert op.connection_state() == ("error", "Das UDP-Paket konnte nicht gesendet werden.")
    assert op.not_ready_reason == f"{cw.NOT_CONNECTED} {cw.NO_INTERNET}"
    assert op.reconnect() and core.controller.connects == [262, 262]
    op.disconnect()
    assert not op.wants_connection


def test_sendetaste_sagt_grund(tmp_path):
    class Op:
        ready = False
        transmitting = False
        not_ready_reason = f"{cw.NOT_CONNECTED} {cw.REJECTED}"

    out = FakeVoice()
    actions = BoxKeypadActions(Op(), BoxFavoritesService(tmp_path), Announcer(out, synchronous=True),
                               background=lambda f: f())
    actions.ptt_start()
    assert out.spoken[-1] == f"{cw.NOT_CONNECTED} {cw.REJECTED}"


# ------------------------------------------------------------ Wächter
class WatchOp:
    def __init__(self):
        self.wants_connection = True
        self.talkgroup = 262
        self.state = "connected"
        self.message = ""
        self.reconnect_result = False
        self.reconnects = 0

    def connection_state(self):
        return self.state, self.message

    def reconnect(self):
        self.reconnects += 1
        if self.reconnect_result:
            self.state = "connected"
        return self.reconnect_result


class TClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def _watcher(op, said, clock):
    return cw.ConnectionWatcher(op, said.append, clock=clock, retry_delays=(5.0, 10.0),
                                run_async=lambda f: f(), label=lambda: "Deutschland, 262")


def test_verlust_ansagen_neu_verbinden_wieder_verbunden():
    op, said, clock = WatchOp(), [], TClock()
    watcher = _watcher(op, said, clock)
    watcher.tick()
    assert said == []
    op.state, op.message = "error", "Der Server antwortet nicht mehr."
    watcher.tick()
    assert said == [f"Verbindung verloren. {cw.SERVER_SILENT} Ich versuche es weiter."]
    watcher.tick()                      # noch keine 5 s
    assert op.reconnects == 0
    clock.now = 6.0
    watcher.tick()                      # 1. Versuch scheitert, nächster nach 10 s
    assert op.reconnects == 1 and len(said) == 1
    clock.now = 10.0
    watcher.tick()
    assert op.reconnects == 1
    clock.now = 17.0
    op.reconnect_result = True
    watcher.tick()
    assert op.reconnects == 2 and said[-1] == "Wieder verbunden: Deutschland, 262."
    assert not watcher.lost


def test_ohne_verbindungswunsch_nichts_tun():
    op, said, clock = WatchOp(), [], TClock()
    op.wants_connection = False            # z. B. FM-Netz aktiv
    op.state = "error"
    watcher = _watcher(op, said, clock)
    clock.now = 100.0
    watcher.tick()
    assert said == [] and op.reconnects == 0


def test_beim_start_keine_verbindung():
    op, said, clock = WatchOp(), [], TClock()
    op.state, op.message = "error", "konnte nicht aufgelöst werden"
    _watcher(op, said, clock).tick()
    assert said == [f"Keine Verbindung. {cw.NO_INTERNET} Ich versuche es weiter."]


def test_von_selbst_wieder_da():
    # Nutzer wählt währenddessen selbst eine Talkgroup und es klappt
    op, said, clock = WatchOp(), [], TClock()
    watcher = _watcher(op, said, clock)
    op.state = "error"
    watcher.tick()
    op.state = "connected"
    watcher.tick()
    assert said[-1] == "Wieder verbunden: Deutschland, 262."


# ------------------------------------------------------------ Testzweig
needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git fehlt")


def _git(cwd: Path, *args: str) -> str:
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t", "PATH": os.environ["PATH"], "HOME": str(cwd)}
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                          env=env).stdout.strip()


def _commit(repo: Path, version: str) -> None:
    (repo / "carendmr").mkdir(exist_ok=True)
    (repo / "carendmr" / "version.py").write_text(f'__version__ = "{version}"\n', encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", version)


@needs_git
def test_zweig_main_und_zurueck(tmp_path):
    upstream = tmp_path / "up"
    upstream.mkdir()
    _git(upstream, "init", "-q", "-b", "box-stabil")
    _commit(upstream, "0.2.1.211")
    _git(upstream, "checkout", "-q", "-b", "main")
    _commit(upstream, "0.2.1.212")
    _git(upstream, "checkout", "-q", "box-stabil")
    box = tmp_path / "box"
    _git(tmp_path, "clone", "-q", str(upstream), str(box))
    lines, restarts = [], []
    assert run_switch_branch(box, "main", say=lines.append,
                             restart=lambda: restarts.append(1)) == 0
    assert "Version 0.2.1.212 (vorher 0.2.1.211)" in lines[0] and restarts == [1]
    assert _git(box, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert run_switch_branch(box, "stabil", say=lines.append, restart=lambda: None) == 0
    assert _git(box, "rev-parse", "--abbrev-ref", "HEAD") == BRANCH
    assert BoxUpdater(box).check().installed == "0.2.1.211"


def test_zweig_unbekannt(tmp_path):
    lines = []
    assert run_switch_branch(tmp_path, "quatsch", say=lines.append) == 2
    assert "Erlaubt" in lines[0]
