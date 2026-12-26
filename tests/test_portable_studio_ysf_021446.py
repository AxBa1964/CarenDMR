"""0.2.1.446: Studio am Portable – YSF (Netzwahl, Gruppen, Wählen) und Aufnahmen."""
from __future__ import annotations

import time
import wave
from types import SimpleNamespace

from carendmr.portable.studio import PortableStudio

from test_portable_studio_021440 import FakeActions, call, pair, runner


class YsfActions(FakeActions):
    def __init__(self, root):
        super().__init__()
        from carendmr.box.ysf_favorites import BoxFavorites

        self._fav = BoxFavorites(root)
        self._fav.load()
        self.network = "dmr"
        self.switches = 0

    def switch_network(self):
        self.switches += 1
        self.network = "ysf" if self.network == "dmr" else "dmr"


class FakeYsf:
    def __init__(self):
        self.connected = []

    def name_of(self, number):
        return {12345: "DE Germany"}.get(number, "")

    def connect(self, number, name, room):
        self.connected.append((number, name, room))


def _studio(tmp_path):
    studio = PortableStudio(tmp_path, port=0, runner=runner, hostname=lambda: "digifunk-portable")
    actions = YsfActions(tmp_path)
    studio.attach(actions)
    studio._sleep = lambda s: None
    return studio, actions


def _wait(check, seconds=3.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not check():
        time.sleep(0.02)
    return check()


def test_ohne_ysf_nur_dmr(tmp_path):
    studio, _actions = _studio(tmp_path)
    device = call(studio.app, "/api/v1/session")[1]["device"]
    assert "netze" not in device["features"] and "aufnahmen" not in device["features"]
    token, _csrf = pair(studio)
    assert call(studio.app, "/api/v1/favorites", query="network=ysf", token=token)[0].status == 400


def test_ysf_netz_gruppen_und_waehlen(tmp_path):
    studio, actions = _studio(tmp_path)
    studio.ysf = FakeYsf()                      # setzt das Gerät nach attach (hardware.py)
    assert "netze" in call(studio.app, "/api/v1/session")[1]["device"]["features"]
    token, csrf = pair(studio)
    response, data = call(studio.app, "/api/v1/favorites", query="network=ysf", token=token)
    assert response.status == 200 and data["networks"] == ["dmr", "ysf"]
    response, data = call(studio.app, "/api/v1/favorites",
                          {"network": "ysf", "action": "add", "talkgroup": 12345, "name": "DE Germany"},
                          token=token, csrf=csrf)
    assert response.status == 200, data
    assert data["items"][-1]["talkgroup"] == 12345           # Räume wählt man am Gerät (wie beim DigiFunk)
    index = len(data["items"]) - 1
    response, _ = call(studio.app, "/api/v1/tune", {"network": "ysf", "index": index}, token=token, csrf=csrf)
    assert response.status == 200
    assert _wait(lambda: ("select", index) in actions.calls)
    assert actions.network == "ysf" and actions.switches == 1          # vorher ins YSF-Netz gewechselt
    snap = studio.snapshot()
    assert snap["network"] == "ysf" and snap["networks"] == ["dmr", "ysf"]
    # Nummer eintippen = Reflektor
    call(studio.app, "/api/v1/tune", {"talkgroup": 12345}, token=token, csrf=csrf)
    assert studio.ysf.connected == [(12345, "DE Germany", 0)]
    # Netzwahl zurück
    call(studio.app, "/api/v1/network", {"network": "dmr"}, token=token, csrf=csrf)
    assert _wait(lambda: actions.network == "dmr")


def test_aufnahmen_im_studio(tmp_path):
    studio, _actions = _studio(tmp_path)
    folder = tmp_path / "Mitschnitte"
    folder.mkdir()
    for name in ("Aufnahme_2026-12-26_18-00-00.wav", "Aufnahme_2026-12-26_19-00-00.wav"):
        with wave.open(str(folder / name), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\0\0" * 8000)
    running = folder / "Aufnahme_2026-12-26_19-00-00.wav"
    studio.recording = SimpleNamespace(recorder=SimpleNamespace(path=running, active=True))
    assert "aufnahmen" in call(studio.app, "/api/v1/session")[1]["device"]["features"]
    token, csrf = pair(studio)
    response, data = call(studio.app, "/api/v1/recordings", token=token)
    assert response.status == 200 and len(data["items"]) == 2
    assert [i["active"] for i in data["items"]].count(True) == 1
    response, _ = call(studio.app, "/api/v1/recordings", {"action": "remove", "id": f"r:{running.name}"},
                       token=token, csrf=csrf)
    assert response.status == 409 and running.is_file()                 # läuft noch → nicht löschen
    response, data = call(studio.app, "/api/v1/recordings",
                          {"action": "remove", "id": "r:Aufnahme_2026-12-26_18-00-00.wav"}, token=token, csrf=csrf)
    assert response.status == 200 and len(data["items"]) == 1
