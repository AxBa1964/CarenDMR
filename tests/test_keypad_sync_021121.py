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


def test_ptt_silences_and_vibrates_without_speech(tmp_path):
    favorites = BoxFavoritesService(tmp_path)
    operation = FakeOperation()
    voice = FakeVoice()
    pulses: list[str] = []
    actions = BoxKeypadActions(
        operation, favorites, Announcer(voice, synchronous=True),
        vibrate=lambda: pulses.append("vib"), background=lambda f: f(),
    )
    actions.ptt_start()
    actions.ptt_stop()
    # Keine Sprachansage beim Senden (würde sonst mitgesendet)
    assert voice.spoken == []
    # Vibration als Rückmeldung bei Start und Ende
    assert pulses == ["vib", "vib"]
    assert operation.tx == ["start", "stop"]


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
