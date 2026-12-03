"""0.2.1.202: X + Info zusammen 3 s halten löscht den angesagten Favoriten."""
from __future__ import annotations

from carendmr.box.favorites import BoxChannel, BoxFavoritesService
from carendmr.box.keypad.actions import DELETE_CONFIRM, DELETE_NONE, BoxKeypadActions
from carendmr.box.keypad.controller import (
    DELETE_HOLD_SECONDS,
    INFO,
    X,
    X_INFO,
    KeypadController,
)


class _Spy:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def clear_receive_mute(self) -> bool:
        return False

    def announcing(self) -> bool:
        return False

    def tg_entry_start(self) -> bool:
        self.calls.append("tg_entry_start")
        return True

    def __getattr__(self, name):
        return lambda *a, **k: self.calls.append(name)


def test_combo_name():
    assert X_INFO == "x+info"


def test_halten_loescht():
    spy = _Spy()
    ctl = KeypadController(spy)
    ctl.feed(X, True, 0.0)
    ctl.feed(INFO, True, 0.05)
    assert spy.calls == ["delete_hint"]
    ctl.tick(2.9)
    assert "delete_favorite" not in spy.calls
    ctl.tick(0.05 + DELETE_HOLD_SECONDS + 0.01)
    ctl.feed(INFO, False, 3.2)
    ctl.feed(X, False, 3.25)
    for t in (3.5, 4.0, 7.0):
        ctl.tick(t)
    # Weder Nummerneingabe noch „Wer war das?“/Status.
    assert spy.calls == ["delete_hint", "delete_favorite"]


def test_info_zuerst_geht_auch():
    spy = _Spy()
    ctl = KeypadController(spy)
    ctl.feed(INFO, True, 0.0)
    ctl.feed(X, True, 0.1)
    ctl.tick(3.2)
    assert spy.calls == ["delete_hint", "delete_favorite"]


def test_frueh_loslassen_loescht_nicht():
    spy = _Spy()
    ctl = KeypadController(spy)
    ctl.feed(X, True, 0.0)
    ctl.feed(INFO, True, 0.05)
    ctl.tick(1.0)
    ctl.feed(INFO, False, 1.5)
    ctl.feed(X, False, 1.6)
    for t in (2.0, 4.0, 8.0):
        ctl.tick(t)
    assert spy.calls == ["delete_hint"]


def test_info_waehrend_nummerneingabe_bleibt_ziffer_null():
    spy = _Spy()
    ctl = KeypadController(spy)
    ctl.feed(X, True, 0.0)
    ctl.tick(0.8)                      # Nummerneingabe läuft
    ctl.feed(INFO, True, 1.0)
    ctl.feed(INFO, False, 1.05)
    ctl.feed(X, False, 1.2)
    assert "delete_hint" not in spy.calls
    assert "tg_entry_digit" in spy.calls


# ---------------------------------------------------------------- Aktionen

class _Say:
    def __init__(self) -> None:
        self.said: list[str] = []

    def announce(self, text, **_):
        self.said.append(text)


class _Op:
    talkgroup = None
    ready = False


def _setup(tmp_path):
    fav = BoxFavoritesService(tmp_path)
    fav.add_favorite("dmr", BoxChannel(262, "Deutschland"))
    fav.add_favorite("dmr", BoxChannel(9931, "Testgruppe"))
    fav.add_favorite("dmr", BoxChannel(91, ""))
    fav.assign_hotlist("dmr", 2, 1)
    vib = []
    say, op = _Say(), _Op()
    acts = BoxKeypadActions(op, fav, say, background=lambda f: f(),
                            vibrate=lambda: vib.append(1))
    return acts, fav, say, op, vib


def test_angesagten_favoriten_loeschen_und_platz_frei(tmp_path):
    acts, fav, say, op, vib = _setup(tmp_path)
    acts.browse(+1)
    acts.browse(+1)                     # Testgruppe angesagt
    say.said.clear()
    acts.delete_hint()
    assert say.said == [f"Favorit Testgruppe, 9931 löschen? {DELETE_CONFIRM}"]
    acts.delete_favorite()
    fav.load()
    assert [c.talkgroup for c in fav.favorites("dmr")] == [262, 91]
    assert fav.hotlist("dmr")[1] is None
    assert say.said[-1] == "Testgruppe gelöscht. Platz 2 ist jetzt frei."
    assert vib == [1]


def test_ohne_blaettern_der_verbundene(tmp_path):
    acts, fav, say, op, vib = _setup(tmp_path)
    op.talkgroup = 91
    acts.delete_hint()
    acts.delete_favorite()
    fav.load()
    assert [c.talkgroup for c in fav.favorites("dmr")] == [262, 9931]
    assert say.said[-1] == "Talkgroup 91 gelöscht."


def test_nichts_gewaehlt(tmp_path):
    acts, fav, say, op, vib = _setup(tmp_path)
    acts.delete_hint()
    acts.delete_favorite()
    assert say.said == [DELETE_NONE]
    fav.load()
    assert len(fav.favorites("dmr")) == 3
    assert vib == []


def test_ohne_hinweis_kein_loeschen(tmp_path):
    acts, fav, say, op, vib = _setup(tmp_path)
    acts.browse(+1)
    acts.delete_favorite()              # LONG ohne vorheriges COMBO
    fav.load()
    assert len(fav.favorites("dmr")) == 3


def test_nach_nummerneingabe_neue_tg_loeschbar(tmp_path):
    acts, fav, say, op, vib = _setup(tmp_path)
    op.connect = lambda *a: True
    acts.tg_entry_finish("2623")
    acts.delete_hint()
    assert "Talkgroup 2623 löschen?" in say.said[-1]
    acts.delete_favorite()
    fav.load()
    assert 2623 not in [c.talkgroup for c in fav.favorites("dmr")]
