"""0.2.1.134: Abschalt-Ton über den Dienst-Wrapper – Box beendet sich sauber,
das Startscript spielt den Ton und fährt erst danach herunter."""
from __future__ import annotations

from carendmr.app import _build_parser
from carendmr.box.favorites import BoxFavoritesService
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.box.keypad.announce import Announcer, FakeVoice
from carendmr.box.keypad.runner import SHUTDOWN_EXIT_CODE, play_shutdown_signal


class FakeOp:
    talkgroup = None
    timeslot = 2
    call_type = "group"
    ready = True
    transmitting = False

    def start_tx(self):
        self.transmitting = True

    def stop_tx(self):
        self.transmitting = False


def test_parser_has_shutdown_signal():
    args = _build_parser().parse_args(["--box-shutdown-signal"])
    assert args.box_shutdown_signal is True


def test_managed_shutdown_requests_exit_without_poweroff(tmp_path):
    """Verwalteter Modus: Taste → Ansage, dann Exit-Signal; kein eigener poweroff/Ton."""
    import threading

    requested = threading.Event()
    voice = FakeVoice()
    actions = BoxKeypadActions(
        FakeOp(), BoxFavoritesService(tmp_path), Announcer(voice, synchronous=True),
        shutdown_action=requested.set,      # wie im verwalteten Modus
        shutdown_tone=None,                  # Ton macht das Startscript
        background=lambda f: f(),
    )
    actions.shutdown()
    assert requested.is_set()                # Box beendet sich
    assert any("heruntergefahren" in t for t in voice.spoken)


def test_shutdown_message_is_configurable(tmp_path):
    voice = FakeVoice()
    actions = BoxKeypadActions(
        FakeOp(), BoxFavoritesService(tmp_path), Announcer(voice, synchronous=True),
        shutdown_action=lambda: None,
        shutdown_message="Die Box wird heruntergefahren. Nach dem Ton können Sie den Strom ziehen.",
        background=lambda f: f(),
    )
    actions.shutdown()
    assert voice.spoken[0].endswith("Nach dem Ton können Sie den Strom ziehen.")


def test_shutdown_exit_code_is_42():
    assert SHUTDOWN_EXIT_CODE == 42


def test_play_shutdown_signal_is_safe(tmp_path):
    # Ohne Audiogerät darf nichts abstürzen; Rückgabe 0.
    assert play_shutdown_signal(tmp_path) == 0
