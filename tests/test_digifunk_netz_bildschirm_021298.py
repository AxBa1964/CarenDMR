"""0.2.1.298: Netz am Bildschirm wechseln – Statuszeile antippen, Mikrofon UP lang."""
from __future__ import annotations

from carendmr.digifunk.actions import Action
from carendmr.digifunk.bindings import KeyBindings
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401


def _two_networks(tmp_path):
    from carendmr.digifunk.radio import DigiFunkRadio
    from carendmr.digifunk.settings import SettingsStore
    from carendmr.digifunk.window import DigiFunkWindow
    from tests.test_digifunk_ysf_netz_021290 import DEFAULT_YSF_CHANNELS, Net

    dmr, ysf = Net("dmr"), Net("ysf", DEFAULT_YSF_CHANNELS)
    radio = DigiFunkRadio({"dmr": dmr, "ysf": ysf}, run_async=lambda job: job())
    window = DigiFunkWindow(radio, SettingsStore(tmp_path), bindings=KeyBindings(tmp_path))
    return window, radio, ysf


def test_werksbelegung_mikrofon_up_lang_ist_netz(tmp_path) -> None:
    bindings = KeyBindings(tmp_path)
    assert bindings.action_for("MU", "long") is Action.NETWORK
    assert bindings.action_for("MU", "short") is Action.NEXT_FAVORITE


def test_statuszeile_antippen_fragt_und_wechselt(qt, tmp_path, monkeypatch) -> None:
    from carendmr.digifunk import window as module

    window, radio, ysf = _two_networks(tmp_path)
    questions: list[str] = []
    answer = [False]

    def ask(parent, language, question):
        questions.append(question)
        return answer[0]

    monkeypatch.setattr(module.ConfirmDialog, "ask", staticmethod(ask))
    window.state_label.mousePressEvent(None)
    assert questions == ["Ins Netz YSF wechseln?"] and radio.network == "dmr"   # Nein: bleibt
    answer[0] = True
    window.state_label.mousePressEvent(None)
    assert radio.network == "ysf" and ysf.connected == [26200]
    assert window.state_label.toolTip() == "Antippen: Netz wechseln"


def test_taste_wechselt_ohne_frage(qt, tmp_path, monkeypatch) -> None:
    from carendmr.digifunk import window as module

    window, radio, _ysf = _two_networks(tmp_path)
    monkeypatch.setattr(module.ConfirmDialog, "ask",
                        staticmethod(lambda *a: (_ for _ in ()).throw(AssertionError("keine Frage"))))
    window.trigger(Action.NETWORK)
    assert radio.network == "ysf"


def test_nur_dmr_sagt_was_fehlt(qt, tmp_path) -> None:
    window, backend, _panel, _hw = make_panel_window(tmp_path)
    messages: list[str] = []
    window.show_message = lambda text, seconds=4.0: messages.append(text)
    window.state_label.mousePressEvent(None)
    assert messages and messages[-1].startswith("Nur DMR eingerichtet – YSF braucht ein Rufzeichen")
    assert window.radio.network == "dmr"
