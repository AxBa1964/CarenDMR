"""0.2.1.206: Das Box-Handbuch nennt dieselben Werte wie der Code."""
from pathlib import Path

from carendmr.box import wifi
from carendmr.box.keypad import actions, controller, gestures
from carendmr.box.web import auth, server

ROOT = Path(__file__).resolve().parents[1]
HANDBUCH = " ".join((ROOT / "docs" / "box" / "CARENDMR_BOX_HANDBUCH.md").read_text(encoding="utf-8").split())
SPRACHE = (ROOT / "docs" / "box" / "software" / "CARENDMR_BOX_SPRACHERKENNUNG.md").read_text(encoding="utf-8")


def test_handbuch_hotspot_und_adressen():
    assert wifi.HOTSPOT_SSID in HANDBUCH
    assert f"Passwort **{wifi.HOTSPOT_PASSWORD}**" in HANDBUCH
    assert f"http://{wifi.HOTSPOT_ADDRESS}:{wifi.HOTSPOT_PORT}" in HANDBUCH
    assert f"http://carendmr-box.local:{server.DEFAULT_PORT}" in HANDBUCH
    assert "carendmr-wlan.txt" in HANDBUCH
    assert any(p.endswith("carendmr-wlan.txt") for p in wifi.BOOT_WIFI_CANDIDATES)


def test_handbuch_zeiten_und_kennwort():
    assert f"mindestens {auth.MIN_PASSWORD_LENGTH} Zeichen" in HANDBUCH
    assert f"{str(gestures.DEFAULT_LONG_SECONDS).replace('.', ',')} Sekunden" in HANDBUCH
    assert f"{str(gestures.DEFAULT_DOUBLE_WINDOW).replace('.', ',')} Sekunden" in HANDBUCH
    assert controller.POWER_LONG_SECONDS == 3.0 and "3 Sekunden" in HANDBUCH


def test_handbuch_ansagen_wie_im_code():
    for text in (actions.REBOOT_HINT, actions.REBOOT_MESSAGE, actions.TG_ENTRY_START,
                 actions.TG_ENTRY_CANCEL, actions.DEFAULT_SHUTDOWN_MESSAGE):
        assert " ".join(text.split()) in HANDBUCH, text


def test_handbuch_ziffern_der_nummerneingabe():
    namen = {"fav1": "1", "fav2": "2", "fav3": "3", "fav4": "4", "power": "5",
             "prev": "6", "next": "7", "quieter": "8", "louder": "9", "info": "0"}
    assert controller.DIGIT_KEYS == namen
    assert f"höchstens {controller.MAX_TG_DIGITS} Ziffern" in HANDBUCH


def test_spracherkennung_griff_belegt_und_beschrieben():
    # Seit 0.2.1.208 ist ◀ + ▶ die Sprechtaste der Spracherkennung.
    assert controller.DEFAULT_COMBOS[controller.VOICE] == (controller.PREV, controller.NEXT)
    assert "◀ und ▶ zusammen halten" in SPRACHE
    assert "◀ und ▶ zusammen halten" in HANDBUCH
