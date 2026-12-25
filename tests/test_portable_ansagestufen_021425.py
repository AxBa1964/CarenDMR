"""0.2.1.425: DigiFunkPortable – Ansagen Aus / Wesentlich / Alles."""
import json
import threading
from types import SimpleNamespace

from carendmr.portable.config import load_portable_config
from carendmr.portable.sound import AnnounceSetting, SwitchableVoice, is_essential


def test_wesentlich_nur_verbindung_und_fehler():
    for text in ("TG 262 Deutschland, bereit.", "TG 91, verbinde.", "Wieder verbunden mit TG 262.",
                 "Die Box erreicht das Internet nicht. Bitte WLAN und Router prüfen.",
                 "Der BrandMeister-Server antwortet nicht.", "Noch nicht verbunden."):
        assert is_essential(text), text
    for text in ("Lautstärke 5.", "Platz 2 ist frei.", "Es spricht DL1ABC.", "AGC eingeschaltet.",
                 "Zuletzt gehört: DK7EE.", "7"):
        assert not is_essential(text), text


def test_stufen_reihum_und_gespeichert(tmp_path):
    setting = AnnounceSetting(tmp_path)
    assert setting.level == "aus" and not setting.enabled
    assert setting.cycle() == "wesentlich" and setting.enabled
    config = load_portable_config(tmp_path)
    assert config.announce_level == "wesentlich" and config.announcements is True
    assert setting.cycle() == "alles" and setting.cycle() == "aus"
    data = json.loads((tmp_path / "config" / "portable.local.json").read_text(encoding="utf-8"))
    assert data == {"announcements": False, "announce_level": "aus"}


def test_alter_stand_ein_heisst_alles(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "portable.local.json").write_text('{"announcements": true}', encoding="utf-8")
    assert load_portable_config(tmp_path).announce_level == "alles"


def test_stimme_filtert_bei_wesentlich(tmp_path):
    setting = AnnounceSetting(tmp_path, level="wesentlich")
    spoken = []
    voice = SwitchableVoice(setting, lambda: SimpleNamespace(speak=lambda text, stop: spoken.append(text)))
    stop = threading.Event()
    voice.speak("Lautstärke 4.", stop)
    voice.speak("TG 262, bereit.", stop)
    assert spoken == ["TG 262, bereit."]
