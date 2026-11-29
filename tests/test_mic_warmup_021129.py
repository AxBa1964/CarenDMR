"""0.2.1.129: Mikrofon beim Start aufwärmen, damit der erste PTT nicht die ersten
Wortanfänge verliert (ALSA/dmix-Kaltstart)."""
from __future__ import annotations

from types import SimpleNamespace

from carendmr.application.audio_send_service import AudioSendService


class FakeBackend:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def stream_input_blocks_until(self, *, input_index, stop_event, max_duration_seconds,
                                  sample_rate, channels, block_callback, level_callback):
        self.calls.append({
            "input_index": input_index,
            "max_duration_seconds": max_duration_seconds,
            "sample_rate": sample_rate,
        })
        # ein Block, damit der Callback-Pfad geprüft ist
        block_callback([0.0, 0.0])


def test_warm_up_input_opens_microphone_once(tmp_path):
    backend = FakeBackend()
    service = AudioSendService(tmp_path, backend=backend)
    service._selected_input = SimpleNamespace(index=3, name="USB", host_api="ALSA")
    assert service.warm_up_input(0.4) is True
    assert len(backend.calls) == 1
    assert backend.calls[0]["input_index"] == 3
    assert backend.calls[0]["max_duration_seconds"] == 0.4
    assert backend.calls[0]["sample_rate"] == AudioSendService.SAMPLE_RATE


def test_warm_up_input_without_microphone_is_safe(tmp_path):
    backend = FakeBackend()
    service = AudioSendService(tmp_path, backend=backend)
    service._selected_input = None
    # Kein Mikrofon auflösbar (Fake-Backend hat keine Geräte) -> kein Absturz.
    service.manager.scan = lambda: None
    service.manager.list_devices = lambda direction: []
    assert service.warm_up_input(0.4) is False
    assert backend.calls == []
