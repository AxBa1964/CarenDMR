"""0.2.1.426: DigiFunkPortable – Betrieb (Sendezeit, Vorwarnung, Serverwechsel, Display aus), Tasten F1–F4."""
import json
from types import SimpleNamespace

from carendmr.portable import pages
from carendmr.portable.config import load_portable_config
from carendmr.portable.hardware import KeyRouter
from carendmr.portable.operation_settings import KeyAssignment, OperationSettings, OperationWatch
from carendmr.portable.pages import ENTRY, HEARD, KEYS, MAIN, OPERATION, SETTINGS
from carendmr.portable.ui import PortableUi


class Audio:
    def __init__(self):
        self.tx_safety_limit_seconds, self.saved = 300, 0

    def set_tx_safety_limit_seconds(self, value):
        self.tx_safety_limit_seconds = value

    def set_agc_enabled(self, _on):
        pass

    def save_settings(self):
        self.saved += 1


def _actions(audio=None):
    core = SimpleNamespace(audio_send_service=audio or Audio())
    return SimpleNamespace(operation=SimpleNamespace(_core=core, agc_enabled=False, talkgroup=None))


def _now(job):
    job()


def _check(view):
    for op in pages.page_layout(view, "12:00"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")


def test_betrieb_werte_und_speichern(tmp_path):
    audio = Audio()
    actions = _actions(audio)
    settings = OperationSettings(tmp_path, actions)
    ui = PortableUi(actions, lambda *a: None, run=_now, operation_settings=settings)
    ui._open(SETTINGS)
    ui.key("fav2", True)                            # 0.2.1.432: System, Betrieb, Tasten
    assert ui.page == OPERATION
    _check(ui.view())
    zones = dict(pages.page_zones(ui.view()))
    for action in ("set:txlimit:-1", "set:warn", "set:server", "set:screen"):
        box = zones[action]
        ui.press(box.x + 5, box.y + 5)
    values = {k: t for k, t, _ in ui.view().settings}
    assert values == {"txlimit": "270 s", "warn": "20 s vorher", "server": "Ein", "screen": "nach 1 min",
                      "night": "Aus", "mincall": "unter 1 s", "announce": "-"}      # 0.2.1.439
    assert audio.saved == 1
    data = json.loads((tmp_path / "config" / "portable.local.json").read_text(encoding="utf-8"))
    assert data == {"tx_warning_seconds": 20, "server_auto": True, "screen_off_minutes": 1}
    again = OperationSettings(tmp_path)
    assert (again.warning, again.server_auto, again.screen) == (20, True, 1)
    audio.tx_safety_limit_seconds = 30
    settings.change("txlimit", -1)
    assert dict((k, t) for k, t, _ in settings.values())["txlimit"] == "unbegrenzt"


def test_vorwarnung_klingt_einmal(tmp_path):
    clock = [0.0]
    audio = Audio()
    audio.tx_safety_limit_seconds = 60
    settings = OperationSettings(tmp_path, _actions(audio))
    operation = SimpleNamespace(transmitting=True)
    beeps = []
    watch = OperationWatch(settings, operation, tone=lambda: beeps.append(clock[0]), clock=lambda: clock[0])
    for t in (0.0, 30.0, 49.0, 51.0, 55.0):
        clock[0] = t
        watch.tick()
    assert beeps == [51.0]


def test_serverwechsel_nach_40_s_stille(tmp_path):
    clock = [0.0]
    settings = OperationSettings(tmp_path, _actions())
    settings.server_auto = True
    reconnects = []
    operation = SimpleNamespace(transmitting=False, reconnect=lambda: reconnects.append(1),
                                connection_state=lambda: ("error", "Der Server antwortet nicht (Zeitlimit)."))

    class Switch:
        blocked = False
        switched = 0

        def switch(self):
            self.switched += 1
            return "master1.bm262.de"
    switch = Switch()
    watch = OperationWatch(settings, operation, switcher=switch, clock=lambda: clock[0])
    for t in (0.0, 20.0, 39.0):
        clock[0] = t
        watch.tick()
    assert switch.switched == 0
    clock[0] = 41.0
    watch.tick()
    assert switch.switched == 1 and switch.blocked
    clock[0] = 100.0
    watch.tick()
    assert switch.switched == 1                     # nur einmal je Sitzung


def test_display_aus_weckt_ohne_aktion(tmp_path):
    clock = [0.0]
    settings = OperationSettings(tmp_path, _actions())
    settings.screen = 1
    fed = []
    ui = PortableUi(_actions(), lambda *a: fed.append(a), clock=lambda: clock[0], run=_now,
                    operation_settings=settings)
    assert not ui.view().dark
    clock[0] = 61.0
    assert ui.view().dark
    ui.key("fav1", True)                            # weckt nur
    assert not ui.view().dark and fed == []
    ui.key("fav1", True)
    assert fed                                      # jetzt wirkt die Taste
    from carendmr.box.display.status import DisplayStatus
    from carendmr.portable.render import render_image

    clock[0] = 200.0
    image = render_image((DisplayStatus(), ui.view()))
    assert image.getbbox() is None                  # ganz schwarz


def test_tasten_frei_belegen_und_seiten_oeffnen(tmp_path):
    config = load_portable_config(tmp_path)
    router = KeyRouter(config)
    keys = KeyAssignment(tmp_path, router)
    ui = PortableUi(_actions(), lambda *a: None, run=_now, keys=keys)
    router.ui = ui
    ui._open(KEYS)
    _check(ui.view())
    for _ in range(6):                              # Platz 1 → … → Zuletzt gehört
        keys.change("F1")
    assert dict((k, t) for k, t, _ in keys.values())["F1"] == "Zuletzt gehört"
    keys.change("F2")
    keys.change("F2")
    keys.change("F2")
    keys.change("F2")
    keys.change("F2")
    keys.change("F2")                               # Platz 2 → … → TG eingeben
    assert load_portable_config(tmp_path).key_actions["F1"] == "heard"
    ui._open(MAIN)
    router.feed("key:F1", True, 0.0)
    router.feed("key:F1", False, 0.1)                # 0.2.1.445: kurz wirkt beim Loslassen
    assert ui.page == HEARD
    ui._open(MAIN)
    router.feed("key:F2", True, 0.0)
    router.feed("key:F2", False, 0.1)                # 0.2.1.445: kurz wirkt beim Loslassen
    assert ui.page == ENTRY
    ui._open(SETTINGS)
    router.feed("key:F1", True, 0.0)                # im Menü wählt F1 weiter die erste Kachel
    router.feed("key:F1", False, 0.1)                # 0.2.1.445: kurz wirkt beim Loslassen
    assert ui.page == pages.SYSTEM


def test_mikrofon_bis_30_db():
    from carendmr.portable.settings import MIC_MAX_DB

    assert MIC_MAX_DB == 30.0


def test_mikrofontest_zeigt_spitze():
    import numpy as np

    from carendmr.portable.settings import PortableSettings

    audio = SimpleNamespace(tx_input_gain_factor=2.0, tx_input_gain_db=6.0)
    operation = SimpleNamespace(_core=SimpleNamespace(audio_send_service=audio), transmitting=False,
                                agc_enabled=False,
                                record_microphone=lambda stop, seconds: np.array([0.1, -0.3, 0.2], dtype="float32"))
    settings = PortableSettings(SimpleNamespace(operation=operation, volume_level=(5, 10)))
    settings.change("mictest")
    assert dict((k, t) for k, t, _ in settings.mic_values())["mictest"] == "Spitze 60 % (gut)"
    from carendmr.portable.settings import MicSettings

    ui = PortableUi(SimpleNamespace(operation=operation), lambda *a: None, run=_now, settings=settings,
                    mic=MicSettings(settings))
    ui._open(pages.MIC)                                 # 0.2.1.439: eigene Seite Mikrofon
    _check(ui.view())
    assert "set:mictest" in dict(pages.page_zones(ui.view()))


def test_anleitung_betrieb():
    from pathlib import Path

    doc = (Path(__file__).resolve().parents[1] / "docs" / "portable" / "software" /
           "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    assert "## 13. Betrieb, Tasten, Mikrofontest" in doc
