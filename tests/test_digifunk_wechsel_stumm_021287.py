"""DigiFunk – Spektrum-Wechsel ohne Rückfrage einstellbar; TG-Wechsel hebt Stumm auf (Wünsche 07.12.2026, 0.2.1.287)."""
from __future__ import annotations

from carendmr.digifunk import window as window_module
from carendmr.digifunk.actions import Action
from carendmr.digifunk.radio import Channel
from carendmr.digifunk.settings import SettingsStore
from tests.test_digifunk_menu_021221 import make_window
from tests.test_digifunk_panel_021225 import qt  # noqa: F401


def test_setting_default_and_saved(tmp_path):
    assert SettingsStore(tmp_path).settings.spectrum_confirm
    SettingsStore(tmp_path).update(spectrum_confirm=False)
    assert not SettingsStore(tmp_path).settings.spectrum_confirm


def test_spectrum_switch_without_question(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, radio = make_window(tmp_path)
    window.trigger(Action.HOTLIST_1)
    asked = []
    monkeypatch.setattr(window_module.ConfirmDialog, "ask",
                        staticmethod(lambda *a: asked.append(a) or False))
    window.ask_spectrum_switch(2623)
    assert asked and radio.channel.talkgroup != 2623                 # Vorgabe: fragen
    window.settings.update(spectrum_confirm=False)
    window.ask_spectrum_switch(2623)
    assert len(asked) == 1 and radio.channel.talkgroup == 2623       # sofort


def test_list_page_toggle(qt, tmp_path):  # noqa: F811
    from carendmr.digifunk import pages

    window, _backend, radio = make_window(tmp_path)
    page = pages.SpectrumListPage(None, "de", window.settings, radio.favorites)
    assert page.confirm_button.text() == "Wechsel: nach Rückfrage" and page.confirm_button.isChecked()
    page.confirm_button.click()
    assert page.confirm_button.text() == "Wechsel: sofort" and not window.settings.settings.spectrum_confirm
    page.reject()
    window.close()


class Speech:
    def __init__(self):
        self.beeps = 0

    def beep(self):
        self.beeps += 1

    def say(self, text, lang):
        pass


def test_deliberate_change_unmutes_automatic_beeps(qt, tmp_path, monkeypatch):  # noqa: F811
    window, backend, radio = make_window(tmp_path)
    speech = Speech()
    window.speech = speech
    monkeypatch.setattr(window, "beep", lambda: speech.beep())
    window.trigger(Action.HOTLIST_1)
    window.refresh()
    backend.set_muted(True)
    window.refresh()
    assert backend.muted()                                           # ohne Wechsel bleibt Stumm
    window.trigger(Action.HOTLIST_3)                                 # bewusst gewechselt
    window.refresh()
    assert not backend.muted() and window.message_label.text() == "Stumm aufgehoben – neue TG."
    backend.set_muted(True)
    window._auto_switch = True                                       # z. B. Hauskanal-Sprung
    radio.visit_talkgroup(2623)
    window.refresh()
    assert backend.muted() and speech.beeps == 1
    window.refresh()
    assert speech.beeps == 1
    radio.select(Channel(262))                                       # danach wieder bewusst
    window.refresh()
    assert not backend.muted() and speech.beeps == 1
    window.close()
