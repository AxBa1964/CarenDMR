"""0.2.1.201: X halten = Talkgroup-Nummer eingeben, beim Loslassen verbinden.

Ziffern: Platz 1–4 = 1–4, Kreis = 5, ◀ = 6, ▶ = 7, − = 8, + = 9, Info = 0;
PTT löscht die letzte Ziffer. Netz wechseln liegt jetzt auf X doppelt.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from carendmr.box.favorites import BoxChannel, BoxFavoritesService
from carendmr.box.keypad.actions import (
    TG_ENTRY_CANCEL,
    TG_ENTRY_FM,
    TG_ENTRY_START,
    BoxKeypadActions,
)
from carendmr.box.keypad.controller import (
    DIGIT_KEYS,
    FAV,
    INFO,
    LOUDER,
    NEXT,
    POWER,
    PREV,
    PTT,
    QUIETER,
    X,
    KeypadController,
)
from carendmr.box.talkgroup_names import NAMES_FILE, TalkgroupNames

ROOT = Path(__file__).resolve().parents[1]
KEY_FOR = {digit: key for key, digit in DIGIT_KEYS.items()}


class _Spy:
    def __init__(self, accept: bool = True) -> None:
        self.calls: list[tuple] = []
        self.accept = accept

    def clear_receive_mute(self) -> bool:
        return False

    def tg_entry_start(self) -> bool:
        self.calls.append(("tg_entry_start",))
        return self.accept

    def __getattr__(self, name):
        return lambda *a: self.calls.append((name, *a))


def _enter(ctl, number: str, *, start=0.0, extra=None):
    ctl.feed(X, True, start)
    ctl.tick(start + 0.8)                         # X lang → Eingabe beginnt
    t = start + 1.0
    for item in (extra or list(number)):
        key = PTT if item == "<" else KEY_FOR[item]
        ctl.feed(key, True, t)
        ctl.feed(key, False, t + 0.05)
        t += 0.2
    ctl.feed(X, False, t)
    for later in (t + 0.5, t + 1.0, t + 4.0):
        ctl.tick(later)


def test_ziffernbelegung_wie_gewuenscht():
    assert DIGIT_KEYS == {FAV[0]: "1", FAV[1]: "2", FAV[2]: "3", FAV[3]: "4", POWER: "5",
                          PREV: "6", NEXT: "7", QUIETER: "8", LOUDER: "9", INFO: "0"}


def test_eingabe_9931():
    spy = _Spy()
    ctl = KeypadController(spy)
    _enter(ctl, "9931")
    assert spy.calls == [
        ("tg_entry_start",),
        ("tg_entry_digit", "9", "9"), ("tg_entry_digit", "9", "99"),
        ("tg_entry_digit", "3", "993"), ("tg_entry_digit", "1", "9931"),
        ("tg_entry_finish", "9931"),
    ]


def test_tasten_loesen_waehrend_eingabe_nichts_aus():
    spy = _Spy()
    ctl = KeypadController(spy)
    _enter(ctl, "", extra=list("1234567890"))
    names = [c[0] for c in spy.calls]
    assert set(names) == {"tg_entry_start", "tg_entry_digit", "tg_entry_finish"}
    assert spy.calls[-1] == ("tg_entry_finish", "1234567")   # höchstens 7 Ziffern


def test_ptt_loescht_letzte_ziffer_und_sendet_nicht():
    spy = _Spy()
    ctl = KeypadController(spy)
    _enter(ctl, "", extra=["2", "6", "3", "<", "2"])
    assert ("tg_entry_delete", "26") in spy.calls
    assert not any(c[0].startswith("ptt") for c in spy.calls)
    assert spy.calls[-1] == ("tg_entry_finish", "262")


def test_loslassen_einer_ziffer_nach_x_wird_verschluckt():
    spy = _Spy()
    ctl = KeypadController(spy)
    ctl.feed(X, True, 0.0)
    ctl.tick(0.8)
    ctl.feed(FAV[0], True, 1.0)
    ctl.feed(X, False, 1.1)           # X zuerst los, Platz 1 noch gedrückt
    ctl.feed(FAV[0], False, 1.2)
    ctl.tick(3.0)
    assert spy.calls[-1] == ("tg_entry_finish", "1")
    assert ("select_hotlist", 1) not in spy.calls


def test_nach_eingabe_tasten_wieder_normal():
    spy = _Spy()
    ctl = KeypadController(spy)
    _enter(ctl, "91")
    spy.calls.clear()
    ctl.feed(FAV[1], True, 10.0)
    ctl.feed(FAV[1], False, 10.1)
    assert spy.calls == [("select_hotlist", 2)]


def test_fm_ohne_eingabe():
    spy = _Spy(accept=False)
    ctl = KeypadController(spy)
    ctl.feed(X, True, 0.0)
    ctl.tick(0.8)
    ctl.feed(FAV[0], True, 1.0)
    ctl.feed(FAV[0], False, 1.05)
    ctl.feed(X, False, 1.2)
    assert ("tg_entry_finish", "1") not in spy.calls


def test_x_kurz_und_doppelt():
    spy = _Spy()
    ctl = KeypadController(spy)
    ctl.feed(X, True, 0.0)
    ctl.feed(X, False, 0.05)
    ctl.tick(1.0)
    ctl.feed(X, True, 2.0)
    ctl.feed(X, False, 2.05)
    ctl.feed(X, True, 2.2)
    ctl.feed(X, False, 2.25)
    ctl.tick(3.0)
    assert spy.calls == [("who_was_that",), ("switch_network",)]


# ------------------------------------------------------------------ Aktionen

class _Say:
    def __init__(self) -> None:
        self.said: list[str] = []

    def announce(self, text, **_):
        self.said.append(text)

    def confirm(self):
        pass


class _Op:
    def __init__(self) -> None:
        self.talkgroup = None
        self.ready = False
        self.connected: list[tuple] = []

    def connect(self, tg, ts, call_type):
        self.connected.append((tg, ts, call_type))
        return True


def _actions(tmp_path, *, names=None, network="dmr"):
    fav = BoxFavoritesService(tmp_path)
    fav.add_favorite("dmr", BoxChannel(262, "Deutschland"))
    say, op = _Say(), _Op()
    acts = BoxKeypadActions(op, fav, say, network=network, background=lambda f: f(),
                            talkgroup_name=names)
    return acts, fav, say, op


def test_neue_tg_wird_favorit_mit_namen_und_verbunden(tmp_path):
    acts, fav, say, op = _actions(tmp_path, names=lambda tg: "Testgruppe" if tg == 9931 else "")
    assert acts.tg_entry_start() is True
    acts.tg_entry_finish("9931")
    fav.load()
    added = fav.favorites("dmr")[-1]
    assert (added.talkgroup, added.name, added.timeslot, added.call_type) == (9931, "Testgruppe", 2, "group")
    assert op.connected == [(9931, 2, "group")]
    assert say.said == [TG_ENTRY_START, "Talkgroup 9931.",
                        "Testgruppe, neu in den Favoriten, verbinde.", "Bereit."]
    # Danach direkt mit Platz lang speicherbar (Blätter-Zeiger steht darauf).
    acts.save_hotlist(3)
    fav.load()
    assert fav.hotlist("dmr")[2].talkgroup == 9931


def test_neue_tg_ohne_namen(tmp_path):
    acts, fav, say, op = _actions(tmp_path, names=lambda tg: "")
    acts.tg_entry_finish("91")
    fav.load()
    assert fav.favorites("dmr")[-1] == BoxChannel(91, "", 2, "group")
    assert "neu in den Favoriten, verbinde." in say.said


def test_papagei_wird_privatruf(tmp_path):
    acts, fav, say, op = _actions(tmp_path)
    acts.tg_entry_finish("9990")
    assert op.connected == [(9990, 2, "private")]


def test_vorhandene_tg_wird_nur_gewaehlt(tmp_path):
    acts, fav, say, op = _actions(tmp_path)
    acts.tg_entry_finish("262")
    fav.load()
    assert len(fav.favorites("dmr")) == 1
    assert op.connected == [(262, 2, "group")]
    assert say.said[0] == "Deutschland, 262, verbinde."


def test_leer_und_null_brechen_ab(tmp_path):
    acts, fav, say, op = _actions(tmp_path)
    acts.tg_entry_finish("")
    acts.tg_entry_finish("000")
    assert say.said == [TG_ENTRY_CANCEL, "Ungültige Nummer. Eingabe abgebrochen."]
    assert op.connected == []


def test_fm_sagt_nur_dmr(tmp_path):
    acts, *_rest = _actions(tmp_path, network="fm")
    say = _rest[1]
    assert acts.tg_entry_start() is False
    assert say.said == [TG_ENTRY_FM]


def test_ziffer_und_loeschen_ansage(tmp_path):
    acts, fav, say, op = _actions(tmp_path)
    acts.tg_entry_digit("9", "9")
    acts.tg_entry_delete("99")
    acts.tg_entry_delete("")
    assert say.said == ["9", "Gelöscht. 9 9", "Gelöscht. Leer."]


def test_runner_verdrahtet_namensliste():
    runner = (ROOT / "carendmr" / "box" / "keypad" / "runner.py").read_text(encoding="utf-8")
    assert "talkgroup_name=TalkgroupNames(project_root).lookup," in runner


# ------------------------------------------------------------- Namensliste

def test_namen_laden_speichern_und_wiederverwenden(tmp_path):
    calls = []

    def fetch(timeout):
        calls.append(timeout)
        return {"9931": "Test  Gruppe", "262": "Deutschland", "abc": "x"}

    names = TalkgroupNames(tmp_path, fetch=fetch)
    assert names.lookup(9931) == "Test Gruppe"
    assert names.lookup(262) == "Deutschland"
    assert names.lookup(1) == ""
    assert len(calls) == 1                      # danach aus der Datei
    stored = json.loads((tmp_path / "config" / NAMES_FILE).read_text(encoding="utf-8"))
    assert "abc" not in stored


def test_ohne_internet_alte_liste_oder_leer(tmp_path):
    def broken(timeout):
        raise OSError("kein Netz")

    assert TalkgroupNames(tmp_path, fetch=broken).lookup(9931) == ""
    path = tmp_path / "config" / NAMES_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"9931": "Alt"}), encoding="utf-8")
    old = path.stat().st_mtime - 30 * 24 * 3600
    os.utime(path, (old, old))
    assert TalkgroupNames(tmp_path, fetch=broken).lookup(9931) == "Alt"


def test_namensdatei_ist_gitignored():
    assert NAMES_FILE.endswith(".local.json")
