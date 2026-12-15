"""0.2.1.310: Fernwartung der Box über Tailscale (Platz 4 + Kreis 3 s) und Diagnose-Seite."""
from __future__ import annotations

import json
from pathlib import Path

from carendmr.box import diagnostics
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.box.keypad.controller import (
    FAV,
    FAV4_POWER,
    MAINTENANCE_HOLD_SECONDS,
    POWER,
    KeypadController,
)
from carendmr.box.remote_maintenance import (
    BUSY_TEXT,
    END_IDLE_TEXT,
    END_NO_PEER_TEXT,
    END_REMOTE_TEXT,
    END_TEXT,
    HINT_START,
    HINT_STOP,
    NOT_INSTALLED_TEXT,
    READY_TEXT,
    START_TEXT,
    RemoteMaintenance,
    TailscaleControl,
    is_tailscale_address,
)
from carendmr.box.web.app import SESSION_COOKIE, BoxWebApp, Request
from carendmr.box.web.auth import AdminAuth, SessionStore

ROOT = Path(__file__).resolve().parents[1]
TS_IP = "100.101.102.103"


# ------------------------------------------------------------------ Hilfen
class FakeTailscale:
    def __init__(self, *, installed: bool = True, fail_up: str = "", name: str = "Axel") -> None:
        self.calls: list[str] = []
        self._installed = installed
        self._fail_up = fail_up
        self._name = name

    def installed(self) -> bool:
        return self._installed

    def up(self) -> None:
        self.calls.append("up")
        if self._fail_up:
            raise RuntimeError(self._fail_up)

    def down(self) -> None:
        self.calls.append("down")

    def summary(self):
        return ("Running", "100.64.0.5", "carendmr-box.tailnet.ts.net")

    def whois(self, address: str) -> str:
        self.calls.append(f"whois {address}")
        return self._name


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _maintenance(**kwargs):
    said: list[str] = []
    events: list[str] = []
    ts = kwargs.pop("tailscale", None) or FakeTailscale()
    clock = Clock()
    m = RemoteMaintenance(announce=said.append, tailscale=ts,
                          before=lambda: events.append("funk aus"),
                          after=lambda: events.append("funk an"),
                          background=lambda f: f(), clock=clock, **kwargs)
    return m, said, events, ts, clock


# ------------------------------------------------------- Tailscale-Adressen
def test_tailscale_adressen_erkannt():
    assert is_tailscale_address("100.64.0.1")
    assert is_tailscale_address("100.127.255.254")
    assert is_tailscale_address("::ffff:100.100.1.2")
    assert is_tailscale_address("fd7a:115c:a1e0::1")
    assert not is_tailscale_address("192.168.178.20")
    assert not is_tailscale_address("100.128.0.1")
    assert not is_tailscale_address("10.42.0.5")
    assert not is_tailscale_address("")
    assert not is_tailscale_address("kein-ip")


# --------------------------------------------------------- Ablauf Wartung
def test_start_funk_aus_tailscale_an_und_ansagen():
    m, said, events, ts, _ = _maintenance()
    assert not m.active
    m.hint()
    m.start()
    assert events == ["funk aus"]
    assert ts.calls == ["up"]
    assert m.state == m.WAITING and m.reachable
    assert said == [HINT_START, START_TEXT, READY_TEXT]


def test_verbindung_wird_mit_namen_angesagt_nur_einmal():
    m, said, _events, ts, _ = _maintenance()
    m.start()
    m.seen(TS_IP)
    m.seen(TS_IP)
    assert m.state == m.CONNECTED
    assert said[-1] == "Fernwartung verbunden mit Axel."
    assert said.count("Fernwartung verbunden mit Axel.") == 1
    assert ts.calls.count(f"whois {TS_IP}") == 1
    assert m.peers() == ["Axel"]


def test_ohne_namen_neutrale_ansage():
    m, said, *_ = _maintenance(tailscale=FakeTailscale(name=""))
    m.start()
    m.seen(TS_IP)
    assert said[-1] == "Fernwartung verbunden."


def test_zweiter_griff_beendet_und_funk_wieder_an():
    m, said, events, ts, _ = _maintenance()
    m.toggle()
    m.hint()
    assert said[-1] == HINT_STOP
    m.toggle()
    assert not m.active
    assert ts.calls == ["up", "down"]
    assert events == ["funk aus", "funk an"]
    assert said[-1] == END_TEXT


def test_aus_der_ferne_beenden():
    m, said, events, *_ = _maintenance()
    m.start()
    m.end_remote()
    assert not m.active and said[-1] == END_REMOTE_TEXT and events[-1] == "funk an"


def test_ohne_tailscale_keine_wartung_und_funk_bleibt():
    m, said, events, ts, _ = _maintenance(tailscale=FakeTailscale(installed=False))
    m.start()
    assert not m.active and said == [NOT_INSTALLED_TEXT] and events == [] and ts.calls == []


def test_fehlstart_meldet_und_funk_wieder_an():
    m, said, events, *_ = _maintenance(tailscale=FakeTailscale(fail_up="nicht angemeldet"))
    m.start()
    assert not m.active
    assert events == ["funk aus", "funk an"]
    assert "nicht angemeldet" in said[-1]


def test_niemand_verbindet_sich_zeitlimit():
    m, said, events, ts, clock = _maintenance(wait_timeout=900, idle_timeout=1800)
    m.start()
    clock.now += 899
    m.tick()
    assert m.active
    clock.now += 2
    m.tick()
    assert not m.active and said[-1] == END_NO_PEER_TEXT and ts.calls[-1] == "down"
    assert events[-1] == "funk an"


def test_ruhende_verbindung_endet_aktivitaet_verlaengert():
    m, said, _events, _ts, clock = _maintenance(wait_timeout=900, idle_timeout=1800)
    m.start()
    m.seen(TS_IP)
    clock.now += 1700
    m.seen(TS_IP)           # Seite offen (Ping) → verlängert
    clock.now += 1700
    m.tick()
    assert m.active
    clock.now += 200
    m.tick()
    assert not m.active and said[-1] == END_IDLE_TEXT


def test_nach_ende_wird_niemand_mehr_angenommen():
    m, said, *_ = _maintenance()
    m.start()
    m.stop()
    before = list(said)
    m.seen(TS_IP)
    assert said == before and not m.reachable


def test_abbruch_waehrend_des_startens_schaltet_tailscale_wieder_aus():
    queued = []
    said: list[str] = []
    ts = FakeTailscale()
    m = RemoteMaintenance(announce=said.append, tailscale=ts, background=queued.append)
    m.start()
    m.stop()                 # noch bevor der Start im Hintergrund lief
    for job in queued:
        job()
    assert ts.calls[-1] == "down" and not m.active


def test_beim_boxstart_tailscale_aus():
    m, _said, _events, ts, _ = _maintenance()
    m.ensure_closed()
    assert ts.calls == ["down"]


def test_tailscale_kommandos():
    seen: list[list[str]] = []

    def runner(args):
        seen.append(list(args))
        if args[1:3] == ["whois", "--json"]:
            return 0, json.dumps({"UserProfile": {"DisplayName": "Axel Baruschke"}}), ""
        if args[1:3] == ["status", "--json"]:
            return 0, json.dumps({"BackendState": "Running",
                                  "Self": {"TailscaleIPs": ["fd7a:115c:a1e0::9", "100.80.1.2"],
                                           "DNSName": "carendmr-box.xy.ts.net."}}), ""
        return 0, "", ""

    ts = TailscaleControl(runner=runner)
    ts.up()
    ts.down()
    assert seen[0] == ["sudo", "-n", "tailscale", "up"]
    assert seen[1] == ["sudo", "-n", "tailscale", "down"]
    assert ts.whois(TS_IP) == "Axel Baruschke"
    assert ts.summary() == ("Running", "100.80.1.2", "carendmr-box.xy.ts.net")


def test_tailscale_fehler_wird_gemeldet():
    ts = TailscaleControl(runner=lambda args: (1, "", "Logged out."))
    try:
        ts.up()
    except RuntimeError as error:
        assert "Logged out" in str(error)
    else:
        raise AssertionError("up() hätte scheitern müssen")
    assert ts.whois(TS_IP) == ""
    assert ts.status() == {}


# -------------------------------------------------------------- Tastengriff
class _Actions:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def announcing(self) -> bool:
        return False

    def __getattr__(self, name):
        return lambda *a, **k: self.calls.append(name)

    def relevant(self) -> list[str]:
        return [c for c in self.calls if c != "clear_receive_mute"]


def test_platz4_und_kreis_halten_startet_fernwartung():
    actions = _Actions()
    ctl = KeypadController(actions)
    ctl.feed(FAV[3], True, 0.0)
    ctl.feed(POWER, True, 0.05)
    assert actions.relevant() == ["maintenance_hint"]
    ctl.tick(2.9)
    assert "maintenance_toggle" not in actions.relevant()
    ctl.tick(0.05 + MAINTENANCE_HOLD_SECONDS + 0.01)
    ctl.feed(FAV[3], False, 3.2)
    ctl.feed(POWER, False, 3.25)
    for t in (3.5, 4.0, 7.0):
        ctl.tick(t)
    # Weder Platz 4 speichern/wählen noch Herunterfahren oder Neustart.
    assert actions.relevant() == ["maintenance_hint", "maintenance_toggle"]


def test_platz4_und_kreis_frueh_loslassen_bricht_ab():
    actions = _Actions()
    ctl = KeypadController(actions)
    ctl.feed(FAV[3], True, 0.0)
    ctl.feed(POWER, True, 0.05)
    ctl.tick(1.0)
    ctl.feed(POWER, False, 1.5)
    ctl.feed(FAV[3], False, 1.6)
    for t in (2.0, 3.5, 5.0):
        ctl.tick(t)
    assert actions.relevant() == ["maintenance_hint"]


def test_griff_ist_eigene_kombination():
    from carendmr.box.keypad.controller import DEFAULT_COMBOS

    assert DEFAULT_COMBOS[FAV4_POWER] == (FAV[3], POWER)
    assert list(DEFAULT_COMBOS.values()).count((FAV[3], POWER)) == 1


# ------------------------------------------------- Sperren im Tastenbetrieb
class _Say:
    def __init__(self) -> None:
        self.texts: list[str] = []

    def announce(self, text, interrupt=True):
        self.texts.append(text)

    def silence(self):
        pass

    def say_blocking(self, text):
        self.texts.append(text)


class _Op:
    ready = True
    transmitting = False

    def __init__(self) -> None:
        self.calls: list[str] = []

    def start_tx(self):
        self.calls.append("tx")

    def connect(self, *args):
        self.calls.append("connect")
        return True


class _Active:
    active = True

    def __init__(self) -> None:
        self.toggled = 0
        self.hints = 0

    def hint(self):
        self.hints += 1

    def toggle(self):
        self.toggled += 1


def _actions_with(maintenance):
    say, op = _Say(), _Op()
    from types import SimpleNamespace

    actions = BoxKeypadActions(op, SimpleNamespace(), say, background=lambda f: f(),
                               wifi_setup_action=lambda: op.calls.append("hotspot"),
                               network_switch=lambda: ("fm", op, "FM"),
                               maintenance=maintenance)
    return actions, say, op


def test_waehrend_wartung_kein_senden_verbinden_netzwechsel_hotspot():
    actions, say, op = _actions_with(_Active())
    actions.ptt_start()
    actions._connect(type("C", (), {"talkgroup": 262, "timeslot": 2, "call_type": "group"})())
    actions.switch_network()
    actions.wifi_setup()
    assert op.calls == []
    assert say.texts == [BUSY_TEXT] * 4


def test_ohne_wartung_bleibt_alles_wie_bisher():
    inactive = _Active()
    inactive.active = False
    actions, _say, op = _actions_with(inactive)
    actions.ptt_start()
    assert op.calls == ["tx"]


def test_griff_reicht_an_die_wartung_weiter():
    m = _Active()
    actions, _say, _op = _actions_with(m)
    actions.maintenance_hint()
    actions.maintenance_toggle()
    assert (m.hints, m.toggled) == (1, 1)


def test_griff_ohne_wartung_sagt_nicht_eingerichtet():
    actions, say, _op = _actions_with(None)
    actions.maintenance_hint()
    actions.maintenance_toggle()
    assert say.texts == [NOT_INSTALLED_TEXT]


# ------------------------------------------------------------ Web-Verwaltung
def _app(tmp_path: Path, maintenance=None):
    return BoxWebApp(tmp_path, auth=AdminAuth(tmp_path), sessions=SessionStore(),
                     maintenance=maintenance,
                     diagnostics=lambda: [("CPU-Temperatur", "48,3 °C")])


def _login(app, *, ip: str = "192.168.178.30") -> dict:
    response = app.handle(Request("POST", "/anmelden", {
        "first_time": "1", "password": "geheim1", "password2": "geheim1"}, client_ip=ip))
    assert response.set_cookie
    return {SESSION_COOKIE: response.set_cookie}


def test_tailscale_zugriff_ohne_wartung_gesperrt(tmp_path):
    app = _app(tmp_path)
    response = app.handle(Request("GET", "/", client_ip=TS_IP))
    assert response.status == 403 and "nicht eingeschaltet" in response.body
    m, *_ = _maintenance()
    app.attach_maintenance(m)
    assert app.handle(Request("GET", "/", client_ip=TS_IP)).status == 403  # Wartung aus


def test_tailscale_zugriff_waehrend_wartung_mit_kennwort(tmp_path):
    m, said, *_ = _maintenance()
    app = _app(tmp_path, m)
    m.start()
    # Kennwort gilt weiterhin: ohne Anmeldung nur die Anmeldeseite.
    first = app.handle(Request("GET", "/diagnose", client_ip=TS_IP))
    assert first.status == 200 and "Anmelden" in first.body
    assert said[-1] == "Fernwartung verbunden mit Axel."
    cookies = _login(app, ip=TS_IP)
    page = app.handle(Request("GET", "/diagnose", cookies=cookies, client_ip=TS_IP))
    assert "48,3 °C" in page.body and "Fernwartung beenden" in page.body
    assert "verbunden" in page.body and "Axel" in page.body


def test_heimnetz_unveraendert(tmp_path):
    app = _app(tmp_path)
    cookies = _login(app)
    page = app.handle(Request("GET", "/diagnose", cookies=cookies, client_ip="192.168.178.30"))
    assert page.status == 200 and "Diagnose" in page.body
    assert "Fernwartung beenden" not in page.body
    assert '<a href="/diagnose">Diagnose</a>' in page.body


def test_fernwartung_im_browser_beenden(tmp_path):
    m, said, events, *_ = _maintenance()
    app = _app(tmp_path, m)
    m.start()
    cookies = _login(app, ip=TS_IP)
    session = app._sessions  # noqa: SLF001 – CSRF-Token der Sitzung
    csrf = session.csrf_token(cookies[SESSION_COOKIE])
    page = app.handle(Request("POST", "/diagnose", {"csrf": csrf, "aktion": "wartung_beenden"},
                              cookies=cookies, client_ip=TS_IP))
    assert not m.active and said[-1] == END_REMOTE_TEXT and events[-1] == "funk an"
    assert "Fernwartung beendet" in page.body


def test_beenden_ohne_csrf_wird_abgelehnt(tmp_path):
    m, *_ = _maintenance()
    app = _app(tmp_path, m)
    m.start()
    cookies = _login(app, ip=TS_IP)
    app.handle(Request("POST", "/diagnose", {"aktion": "wartung_beenden"},
                       cookies=cookies, client_ip=TS_IP))
    assert m.active


def test_log_herunterladen_und_letzte_zeilen(tmp_path):
    log = tmp_path / "logs" / "box_keypad.log"
    log.parent.mkdir()
    log.write_text("".join(f"Zeile {i}\n" for i in range(200)), encoding="utf-8")
    app = _app(tmp_path)
    cookies = _login(app)
    page = app.handle(Request("GET", "/diagnose", cookies=cookies))
    assert "Zeile 199" in page.body and "Zeile 100\n" not in page.body
    download = app.handle(Request("GET", "/diagnose", {"log": "1"}, cookies=cookies))
    assert download.download_name == "carendmr-box.log" and "Zeile 0\n" in download.body
    ping = app.handle(Request("GET", "/diagnose", {"ping": "1"}, cookies=cookies))
    assert ping.body == "ok"


# ---------------------------------------------------------------- Diagnose
def test_diagnose_werte_aus_dateien(tmp_path):
    proc = tmp_path / "proc"
    proc.mkdir()
    (proc / "uptime").write_text("93784.12 1000.0\n")
    (proc / "meminfo").write_text("MemTotal:  3884000 kB\nMemFree: 100 kB\nMemAvailable: 2048000 kB\n")
    thermal = tmp_path / "temp"
    thermal.write_text("48312\n")

    def run(cmd):
        if cmd[0] == "nmcli":
            return "no:Nachbar:40\nyes:Heim\\:netz:72"
        if cmd[0] == "hostname":
            return "192.168.178.40 100.80.1.2"
        return ""

    rows = dict(diagnostics.collect(tmp_path, runner=run, radio=("connected", "Verbunden mit TG 262"),
                                    proc=proc, thermal=thermal))
    assert rows["Laufzeit seit Start"] == "1 Tg. 2 Std. 3 Min."
    assert rows["CPU-Temperatur"] == "48,3 °C"
    assert rows["Arbeitsspeicher"] == "2000 MB frei von 3792 MB"
    assert rows["WLAN"] == "Heim:netz, Signal 72 %"
    assert rows["IP-Adressen"] == "192.168.178.40, 100.80.1.2"
    assert rows["Funk"] == "connected" and rows["Letzte Funkmeldung"] == "Verbunden mit TG 262"
    assert "GB frei" in rows["Speicherkarte"]


def test_diagnose_ohne_quellen_unbekannt(tmp_path):
    rows = dict(diagnostics.collect(tmp_path, runner=lambda cmd: "", proc=tmp_path / "fehlt",
                                    thermal=tmp_path / "fehlt"))
    assert rows["Laufzeit seit Start"] == rows["CPU-Temperatur"] == "unbekannt"
    assert rows["WLAN"] == rows["IP-Adressen"] == rows["Arbeitsspeicher"] == "unbekannt"
    assert diagnostics.log_tail(tmp_path) == ""


# ------------------------------------------------------- Installation / Doku
def test_sudoers_nur_tailscale_up_und_down():
    script = (ROOT / "packaging" / "install_box_service.sh").read_text(encoding="utf-8")
    assert "NOPASSWD: ${TAILSCALE} up, ${TAILSCALE} down" in script


def test_handbuch_beschreibt_griff():
    text = (ROOT / "docs" / "box" / "CARENDMR_BOX_HANDBUCH.md").read_text(encoding="utf-8")
    assert "Platz 4 und Kreis zusammen 3 s halten: Fernwartung" in text
