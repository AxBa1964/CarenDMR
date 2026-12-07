"""0.2.1.299: Automatik (Hauskanal, Funkrunde) wechselt nie selbst das Netz – meldet und bietet an."""
from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

from carendmr.digifunk.radio import Channel
from carendmr.digifunk.rounds import Round
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_scanner_021265 import Clock, event
from tests.test_digifunk_tg_waechter_021286 import Speech
from tests.test_digifunk_ysf_netz_021290 import DEFAULT_YSF_CHANNELS, Net


def _in_ysf(tmp_path):
    window, backend, radio = make_window(tmp_path)
    ysf = Net("ysf", DEFAULT_YSF_CHANNELS)
    radio._backends["ysf"] = ysf
    radio.use_network("ysf", disconnect=True)
    radio.select(Channel(26200, "DE-Deutschland"))
    return window, backend, radio, ysf


def test_hauskanal_im_ysf_netz_meldet_statt_zu_wechseln(qt, tmp_path):  # noqa: F811
    window, backend, radio, ysf = _in_ysf(tmp_path)
    window.feed_hub._factory = lambda on_activity, on_state: SimpleNamespace(
        start=lambda: on_state("on"), stop=lambda: None)
    clock = Clock()
    window.board._clock = clock
    speech = Speech()
    window.speech = speech
    window.settings.update(spectrum_home=26538)
    window.refresh()
    window.board.on_activity(event(26538, call="DL1ABC"))
    clock.now += 4
    window.refresh()
    assert radio.network == "ysf" and radio.channel.talkgroup == 26200      # bleibt im YSF-Netz
    text = window.message_label.text()
    assert text.startswith("Hauskanal TG 26538") and "du bist im Netz YSF. Hinwechseln?" in text
    assert speech.said and "Hinwechseln?" in speech.said[-1]
    assert window._offer_talkgroup == 26538
    window.go_to_offer()                                                    # bewusst: jetzt wechseln
    assert radio.network == "dmr" and radio.channel.talkgroup == 26538
    assert radio.return_network == "ysf"
    window.close()


def test_funkrunde_im_ysf_netz_meldet_statt_zu_wechseln(qt, tmp_path):  # noqa: F811
    window, backend, radio, ysf = _in_ysf(tmp_path)
    window.rounds.store.put(Round("Rundspruch NI", 2623, days=(0,), start="19:30", record_minutes=30))
    window.check_rounds(datetime(2026, 12, 7, 19, 30))
    assert radio.network == "ysf" and radio.channel.talkgroup == 26200
    assert "Rundspruch NI beginnt jetzt auf TG 2623 im DMR-Netz" in window.message_label.text()
    assert window._offer_talkgroup == 2623
    assert window._recording() is None                                      # keine Aufnahme im YSF-Netz
    window.check_rounds(datetime(2026, 12, 7, 19, 31))
    assert radio.network == "ysf"                                           # nicht nochmal
    window.close()


def test_im_dmr_netz_bleibt_alles_wie_bisher(qt, tmp_path):  # noqa: F811
    window, backend, radio = make_window(tmp_path)
    window.rounds.store.put(Round("Rundspruch NI", 2623, days=(0,), start="19:30"))
    radio.select(Channel(262, "Deutschland"))
    window.check_rounds(datetime(2026, 12, 7, 19, 30))
    assert radio.channel.talkgroup == 2623
    window.close()
