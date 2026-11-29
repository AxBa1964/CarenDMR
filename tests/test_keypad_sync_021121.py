"""0.2.1.121: Ansagen synchronisieren – PTT ohne Sprach-Leak, Empfang während
der Ansage dämpfen (Ducking)."""
from __future__ import annotations

from carendmr.box.favorites import BoxFavoritesService
from carendmr.box.keypad.actions import BoxKeypadActions
from carendmr.box.keypad.announce import Announcer, FakeVoice


class FakeOperation:
    def __init__(self, *, ready: bool = True) -> None:
        self.talkgroup = None
        self.timeslot = 2
        self.call_type = "group"
        self.tx: list[str] = []
        self.transmitting = False
        self._ready = ready

    @property
    def ready(self) -> bool:
        return self._ready

    def start_tx(self) -> None:
        self.tx.append("start")
        if self._ready:
            self.transmitting = True

    def stop_tx(self) -> None:
        self.tx.append("stop")
        self.transmitting = False


def test_announcer_brackets_speaking_with_on_speaking():
    events: list[bool] = []
    voice = FakeVoice()
    announcer = Announcer(voice, synchronous=True, on_speaking=events.append)
    announcer.announce("Hallo")
    assert voice.spoken == ["Hallo"]
    assert events == [True, False]      # Empfang vorher aus, nachher wieder an


def test_ptt_plays_cue_tone_before_opening_mic(tmp_path):
    favorites = BoxFavoritesService(tmp_path)
    operation = FakeOperation(ready=True)
    voice = FakeVoice()
    order: list[str] = []
    actions = BoxKeypadActions(
        operation, favorites, Announcer(voice, synchronous=True),
        vibrate=lambda: order.append("vib"),
        ptt_tone=lambda: order.append("tone"),
        background=lambda f: f(),
    )
    actions.ptt_start()
    actions.ptt_stop()
    # Keine Sprachansage beim Senden (würde sonst mitgesendet)
    assert voice.spoken == []
    # Reihenfolge: erst Piep (Mikro noch zu), dann Senden, dann Vibration
    assert order == ["tone", "vib", "vib"]
    assert operation.tx == ["start", "stop"]


def test_shutdown_speaks_before_powering_off(tmp_path):
    """Die Abschalt-Ansage muss fertig sein, bevor der Pi ausgeht."""
    favorites = BoxFavoritesService(tmp_path)
    order: list[str] = []

    class RecordingVoice(FakeVoice):
        def speak(self, text, stop):
            order.append("speak")
            super().speak(text, stop)

    actions = BoxKeypadActions(
        FakeOperation(), favorites, Announcer(RecordingVoice(), synchronous=True),
        shutdown_action=lambda: order.append("poweroff"), background=lambda f: f(),
    )
    actions.shutdown()
    assert order == ["speak", "poweroff"]


def test_shutdown_plays_tone_between_announce_and_poweroff(tmp_path):
    favorites = BoxFavoritesService(tmp_path)
    order: list[str] = []

    class RecordingVoice(FakeVoice):
        def speak(self, text, stop):
            order.append("speak")
            super().speak(text, stop)

    actions = BoxKeypadActions(
        FakeOperation(), favorites, Announcer(RecordingVoice(), synchronous=True),
        shutdown_action=lambda: order.append("poweroff"),
        shutdown_tone=lambda: order.append("tone"),
        background=lambda f: f(),
    )
    actions.shutdown()
    # Erst Ansage fertig, dann Ton, dann Herunterfahren.
    assert order == ["speak", "tone", "poweroff"]


def test_ptt_end_tone_ducks_receive(tmp_path):
    """Beim End-Doppelton wird der Empfang kurz stumm (duck True/False)."""
    favorites = BoxFavoritesService(tmp_path)
    operation = FakeOperation(ready=True)
    order: list[str] = []
    actions = BoxKeypadActions(
        operation, favorites, Announcer(FakeVoice(), synchronous=True),
        ptt_end_tone=lambda: order.append("tone"),
        duck=lambda active: order.append("duck_on" if active else "duck_off"),
        background=lambda f: f(),
    )
    actions.ptt_start()
    actions.ptt_stop()
    assert order == ["duck_on", "tone", "duck_off"]


def test_ptt_tone_order_tone_before_tx(tmp_path):
    """Der Piep muss vor start_tx kommen (sonst wird er mitgesendet)."""
    favorites = BoxFavoritesService(tmp_path)
    events: list[str] = []

    class Op(FakeOperation):
        def start_tx(self):
            events.append("start_tx")
            super().start_tx()

    operation = Op(ready=True)
    actions = BoxKeypadActions(
        operation, favorites, Announcer(FakeVoice(), synchronous=True),
        ptt_tone=lambda: events.append("tone"), background=lambda f: f(),
    )
    actions.ptt_start()
    assert events == ["tone", "start_tx"]


def test_ptt_not_connected_announces_hint(tmp_path):
    favorites = BoxFavoritesService(tmp_path)
    operation = FakeOperation(ready=False)     # nicht sendebereit
    voice = FakeVoice()
    actions = BoxKeypadActions(
        operation, favorites, Announcer(voice, synchronous=True),
        vibrate=lambda: None, background=lambda f: f(),
    )
    actions.ptt_start()
    assert voice.spoken == ["Noch nicht verbunden."]   # statt Konsolen-Altlast


def test_boxoperation_announce_tx_can_be_disabled():
    """BoxOperation(announce_tx=False) sagt beim Senden nichts an."""
    spoken: list[str] = []

    class Snapshot:
        can_transmit = True
        can_edit_parameters = True

    class Controller:
        def snapshot(self):
            return Snapshot()

        def start_ptt(self):
            pass

        def stop_ptt(self):
            pass

    class Core:
        controller = Controller()
        events = None

    from carendmr.box.operation import BoxOperation

    op = BoxOperation(".", core=Core(), say=spoken.append, announce_tx=False)
    op.start_tx()
    op.stop_tx()
    assert spoken == []                 # keine „Sendung läuft"/„Sendung beendet"
    assert op.transmitting is False
