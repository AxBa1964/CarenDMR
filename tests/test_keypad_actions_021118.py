"""0.2.1.118: Ansager, echte Tastatur-Aktionen, Status und Konfiguration (ohne Hardware)."""
from __future__ import annotations

from pathlib import Path

from carendmr.box.favorites import BoxChannel, BoxFavoritesService
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.box.keypad.announce import Announcer, FakeVoice
from carendmr.box.keypad.config import DEFAULT_GPIO, load_keypad_config
from carendmr.box.keypad.controller import KeypadController
from carendmr.box.keypad.runner import build_voice
from carendmr.box.keypad.status_info import box_status
from carendmr.box.keypad.announce import EspeakVoice, ResidentPiperVoice


# ------------------------------------------------------------- Ansager

def test_announcer_synchronous_speaks_and_repeats():
    voice = FakeVoice()
    announcer = Announcer(voice, synchronous=True)
    announcer.announce("Hallo")
    announcer.announce("")           # leer wird ignoriert
    announcer.repeat()               # wiederholt die letzte Ansage
    assert voice.spoken == ["Hallo", "Hallo"]


def test_announcer_confirm_triggers_tone_and_vibration():
    calls = []
    announcer = Announcer(FakeVoice(), synchronous=True,
                          tone=lambda: calls.append("tone"),
                          vibration=lambda: calls.append("vib"))
    announcer.confirm()
    assert calls == ["tone", "vib"]


# -------------------------------------------------------------- Status

def test_box_status_spoken_from_fake_commands():
    def runner(command):
        if command[:2] == ["hostname", "-I"]:
            return "192.168.1.50 \n"
        if command[:1] == ["iwgetid"]:
            return "MeinWLAN"
        return ""

    status = box_status(runner=runner)
    assert status.ip_address == "192.168.1.50" and status.wifi_name == "MeinWLAN"
    text = status.spoken()
    # IP hörbar mit „Punkt" statt als eine große Zahl
    assert "192 Punkt 168 Punkt 1 Punkt 50" in text
    assert "MeinWLAN" in text and "carendmr-box.local" in text


# ------------------------------------------------------- Konfiguration

def test_config_defaults(tmp_path):
    config = load_keypad_config(tmp_path)
    assert config.gpio == DEFAULT_GPIO
    assert config.vibration_gpio == 7 and config.volume_step_percent == 10   # 0.2.1.187: Pin 26
    assert config.tts.engine == "piper"


def test_config_override(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "keypad.local.json").write_text(
        '{"gpio": {"ptt": 7}, "volume_step_percent": 5, "tts": {"engine": "espeak"}}',
        encoding="utf-8",
    )
    config = load_keypad_config(tmp_path)
    assert config.gpio["ptt"] == 7          # überschrieben
    assert config.gpio["fav1"] == 17        # Rest aus den Vorgaben
    assert config.volume_step_percent == 5 and config.tts.engine == "espeak"


def test_config_bad_file_falls_back(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "keypad.local.json").write_text("kein json", encoding="utf-8")
    assert load_keypad_config(tmp_path).gpio == DEFAULT_GPIO


# ---------------------------------------------------- Stimmenwahl

def test_build_voice_uses_espeak_without_model(tmp_path):
    from carendmr.box.keypad.config import TtsConfig

    voice = build_voice(TtsConfig(engine="piper", piper_model=str(tmp_path / "fehlt.onnx")),
                        say=lambda *_: None)
    assert isinstance(voice, EspeakVoice)


def test_build_voice_uses_piper_with_model(tmp_path, monkeypatch):
    from carendmr.box.keypad import runner
    from carendmr.box.keypad.config import TtsConfig

    model = tmp_path / "de.onnx"
    model.write_bytes(b"x")

    # Seit 0.2.1.145 lädt Piper resident (Python-API) und prüft sich per Selbsttest.
    # Hier eine erfolgreiche residente Stimme simulieren, damit der Piper-Pfad greift.
    class _OkResident:
        def __init__(self, *a, **k):
            pass

        def selftest(self):
            return True, ""

    monkeypatch.setattr(runner, "ResidentPiperVoice", _OkResident)
    voice = build_voice(TtsConfig(engine="piper", piper_model=str(model)), say=lambda *_: None)
    assert isinstance(voice, _OkResident)


# ------------------------------------------------- Aktionen (Fakes)

class FakeOperation:
    def __init__(self) -> None:
        self.talkgroup = None
        self.timeslot = 2
        self.call_type = "group"
        self._volume = 100
        self.connects: list[tuple] = []
        self.tx: list[str] = []
        self.ready = False
        self.transmitting = False
        self._receive_muted = False

    @property
    def receive_muted(self) -> bool:
        return self._receive_muted

    def set_receive_muted(self, muted: bool) -> None:
        self._receive_muted = bool(muted)

    def current_call(self):
        return None

    def last_heard(self):
        return None

    @property
    def output_volume_percent(self) -> int:
        return self._volume

    def set_output_volume_percent(self, percent: int) -> int:
        self._volume = int(percent)
        return self._volume

    def start_tx(self) -> None:
        self.tx.append("start")
        if self.ready:
            self.transmitting = True

    def stop_tx(self) -> None:
        self.tx.append("stop")
        self.transmitting = False

    def connect(self, talkgroup, timeslot, call_type) -> bool:
        self.connects.append((talkgroup, timeslot, call_type))
        self.talkgroup, self.timeslot, self.call_type = talkgroup, timeslot, call_type
        self.ready = True
        return True


def _actions(tmp_path):
    favorites = BoxFavoritesService(tmp_path)
    favorites.add_favorite("dmr", BoxChannel(262, "Deutschland", 2, "group"))
    favorites.add_favorite("dmr", BoxChannel(9990, "Papagei", 2, "private"))
    operation = FakeOperation()
    voice = FakeVoice()
    announcer = Announcer(voice, synchronous=True)
    actions = BoxKeypadActions(
        operation, favorites, announcer,
        background=lambda func: func(),      # synchron für den Test
        status_runner=lambda _c: "",
    )
    return actions, operation, favorites, voice


def test_action_ptt(tmp_path):
    actions, op, _f, _v = _actions(tmp_path)
    op.ready = True                           # sendebereit
    actions.ptt_start()
    actions.ptt_stop()
    assert op.tx == ["start", "stop"]


def test_action_browse_and_select(tmp_path):
    actions, op, _f, voice = _actions(tmp_path)
    actions.browse(+1)                        # erster Favorit (Name und Nummer)
    assert voice.spoken[-1] == "Deutschland, 262"
    actions.browse(+1)                        # zweiter
    assert voice.spoken[-1] == "Papagei, 9990"
    actions.select_browsed()                  # verbindet, dann kurze Bestätigung
    assert op.connects[-1] == (9990, 2, "private")
    assert voice.spoken[-2] == "Papagei, 9990, verbinde."
    assert voice.spoken[-1] == "Bereit."


def test_action_save_hotlist_requires_browse(tmp_path):
    actions, _op, favorites, voice = _actions(tmp_path)
    actions.save_hotlist(1)                   # ohne Blättern → Hinweis
    assert "Pfeiltasten" in voice.spoken[-1]
    actions.browse(+1)                        # Deutschland gewählt
    actions.save_hotlist(2)
    assert favorites.hotlist("dmr")[1].talkgroup == 262
    assert "Platz 2 gespeichert" in voice.spoken[-1]


def test_action_select_hotlist(tmp_path):
    actions, op, favorites, voice = _actions(tmp_path)
    favorites.assign_hotlist("dmr", 1, 0)     # Platz 1 = Deutschland
    actions.select_hotlist(1)
    assert op.connects[-1] == (262, 2, "group")
    assert any("Platz 1, Deutschland, 262" in text for text in voice.spoken)
    assert voice.spoken[-1] == "Bereit."
    actions.select_hotlist(3)                 # frei
    assert "frei" in voice.spoken[-1]
    assert len(op.connects) == 1              # auf einen freien Platz wird nicht verbunden


def test_action_select_already_connected_is_instant(tmp_path):
    actions, op, favorites, voice = _actions(tmp_path)
    favorites.assign_hotlist("dmr", 1, 0)     # Platz 1 = Deutschland (262)
    op.talkgroup = 262                        # schon auf 262 verbunden und bereit
    op.ready = True
    actions.select_hotlist(1)
    assert op.connects == []                  # kein unnötiges Neu-Verbinden
    assert voice.spoken[-1] == "Platz 1, Deutschland, 262, bereit."


def test_action_volume_uses_levels(tmp_path):
    actions, op, _f, voice = _actions(tmp_path)
    # Start 100 % entspricht Stufe 2 (400/10 = 40 je Stufe); +1 -> Stufe 3 = 120 %.
    actions.volume_step(+1)
    assert op.output_volume_percent == 120 and voice.spoken[-1] == "Lautstärke 3."
    for _ in range(20):
        actions.volume_step(-1)
    assert op.output_volume_percent == 40     # Stufe 1, nicht 0
    assert voice.spoken[-1] == "Lautstärke 1."
    for _ in range(20):
        actions.volume_step(+1)
    assert op.output_volume_percent == 400    # Stufe 10 (Maximum)
    assert voice.spoken[-1] == "Lautstärke 10."


def test_action_where_am_i_and_status(tmp_path):
    actions, op, _f, voice = _actions(tmp_path)
    op.talkgroup = 262
    actions.where_am_i()
    # Lautstärke als Stufe, nicht als krummer Prozentwert (0.2.1.146).
    assert "262" in voice.spoken[-1] and "Lautstärke" in voice.spoken[-1]
    assert "Prozent" not in voice.spoken[-1]
    assert f"Lautstärke {actions._volume_level()}." in voice.spoken[-1]
    actions.full_status()
    assert "Version" in voice.spoken[-1]


def test_toggle_receive_mute_announces_and_sets(tmp_path):
    actions, op, _f, voice = _actions(tmp_path)
    assert op.receive_muted is False
    actions.toggle_receive_mute()
    assert op.receive_muted is True
    assert "stumm" in voice.spoken[-1].lower()
    actions.toggle_receive_mute()
    assert op.receive_muted is False
    assert "wieder an" in voice.spoken[-1].lower()


def test_clear_receive_mute_only_when_muted(tmp_path):
    actions, op, _f, voice = _actions(tmp_path)
    # Nicht stumm: clear macht nichts und sagt nichts.
    before = list(voice.spoken)
    assert actions.clear_receive_mute() is False
    assert voice.spoken == before
    # Stumm: clear hebt auf (ohne Ansage).
    actions.toggle_receive_mute()
    said = list(voice.spoken)
    assert actions.clear_receive_mute() is True
    assert op.receive_muted is False
    assert voice.spoken == said  # keine zusätzliche Ansage


def test_action_pending_features_announce(tmp_path):
    actions, _op, _f, voice = _actions(tmp_path)
    actions.who_was_that()
    # Ohne aktuellen/letzten Ruf: klare Rückmeldung (0.2.1.148).
    assert "Noch keine Station" in voice.spoken[-1]
    actions.switch_network()
    # Ohne Netz-Umschalter (0.2.1.196: X lang wechselt sonst DMR ↔ FM).
    assert "nicht verfügbar" in voice.spoken[-1]


def test_action_shutdown_calls_hook(tmp_path):
    favorites = BoxFavoritesService(tmp_path)
    operation = FakeOperation()
    voice = FakeVoice()
    called = []
    actions = BoxKeypadActions(
        operation, favorites, Announcer(voice, synchronous=True),
        shutdown_action=lambda: called.append(True), background=lambda f: f(),
    )
    actions.shutdown()
    assert called == [True] and "heruntergefahren" in voice.spoken[0]


# ----------------------------------------- Controller + echte Aktionen

def test_controller_with_real_actions(tmp_path):
    actions, op, favorites, voice = _actions(tmp_path)
    favorites.assign_hotlist("dmr", 1, 0)
    controller = KeypadController(actions)
    # Taste 1 kurz → Hotlist-Platz 1 wählen (verbinden)
    controller.feed("fav1", True, 0.0)
    controller.feed("fav1", False, 0.05)
    assert op.connects[-1] == (262, 2, "group")
    # PTT halten
    controller.feed("ptt", True, 1.0)
    controller.feed("ptt", False, 2.0)
    assert op.tx == ["start", "stop"]
