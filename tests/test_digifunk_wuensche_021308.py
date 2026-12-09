"""0.2.1.308: DigiFunk – Sendezeit-Uhr, Spektrum-TGs verschieben, Knopf „QSO loggen“, Verlauf (Wünsche 08./09.12.2026)."""
from __future__ import annotations

import os
from datetime import datetime

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from carendmr.digifunk.actions import Action  # noqa: E402
from carendmr.digifunk.i18n import tr  # noqa: E402
from carendmr.digifunk.look import KEY_ICONS, UI_DIR  # noqa: E402
from carendmr.digifunk.radio import Heard  # noqa: E402
from carendmr.digifunk.spectrum import move_talkgroup  # noqa: E402
from carendmr.digifunk.tx_warning import TxWarning, format_tx_time  # noqa: E402
from carendmr.digifunk.window import HISTORY_ROWS, RECENT_ROWS  # noqa: E402
from tests.test_digifunk_core import FakeBackend  # noqa: E402
from tests.test_digifunk_window import make_window  # noqa: E402


@pytest.fixture()
def qt():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


# ------------------------------------------------------------------ 1. Sendezeit-Uhr

def test_tx_time_format_and_elapsed():
    assert format_tx_time(0) == "0:00" and format_tx_time(9.9) == "0:09"
    assert format_tx_time(61) == "1:01" and format_tx_time(-3) == "0:00"
    clock = Clock()
    warning = TxWarning(lambda: 0, lambda: 10, clock=clock)
    assert warning.elapsed() is None
    warning.start()
    clock.now += 75
    assert warning.elapsed() == 75
    warning.stop()
    assert warning.elapsed() is None


def test_window_shows_running_time_without_limit(qt, tmp_path):
    window, backend, _settings = make_window(tmp_path)
    backend.tx_limit_seconds = lambda: 0                      # kein Limit: trotzdem Uhr
    clock = Clock()
    window.tx_warning = TxWarning(lambda: 0, lambda: 10, clock=clock)
    window.ptt_down()
    assert window.call_label.text().endswith("0:00")
    clock.now += 64
    window.refresh()
    assert window.call_label.text().endswith("1:04")
    assert "noch" not in window.call_label.text()
    window.ptt_up()
    window.close()


# ------------------------------------------------------------------ 2. Spektrum-TGs verschieben

def test_move_talkgroup_helper():
    assert move_talkgroup((1, 2, 3), 2, -1) == ((1, 3, 2), 1)
    assert move_talkgroup((1, 2, 3), 0, 1) == ((2, 1, 3), 1)
    assert move_talkgroup((1, 2, 3), 0, -1) == ((1, 2, 3), 0)      # am Rand bleibt alles
    assert move_talkgroup((1, 2, 3), 2, 1) == ((1, 2, 3), 2)
    assert move_talkgroup((1, 2, 3), 5, 1) == ((1, 2, 3), 5)


def test_spectrum_page_moves_selected_talkgroup(qt, tmp_path):
    from carendmr.digifunk import pages
    from tests.test_digifunk_menu_021221 import make_window as make_menu_window

    assert KEY_ICONS["spec.up"] == "up" and KEY_ICONS["spec.down"] == "down"
    assert (UI_DIR / "up.svg").is_file() and (UI_DIR / "down.svg").is_file()
    window, _backend, radio = make_menu_window(tmp_path)
    window.settings.update(spectrum_talkgroups=(91, 262, 2623))
    page = pages.SpectrumListPage(None, "de", window.settings, radio.favorites)
    assert not page.up_button.isEnabled() and not page.down_button.isEnabled()   # nichts gewählt
    page.mark(2)
    assert page.up_button.isEnabled() and not page.down_button.isEnabled()
    page.up_button.click()
    assert window.settings.settings.spectrum_talkgroups == (91, 2623, 262)
    assert page.selected == 1 and page.list_buttons[1].isChecked()
    page.up_button.click()
    assert window.settings.settings.spectrum_talkgroups == (2623, 91, 262)
    assert not page.up_button.isEnabled()
    page.down_button.click()
    assert window.settings.settings.spectrum_talkgroups == (91, 2623, 262)
    page.reject()
    window.close()


def test_moving_from_favorites_makes_own_list(qt, tmp_path):
    from carendmr.digifunk import pages
    from tests.test_digifunk_menu_021221 import make_window as make_menu_window

    window, _backend, radio = make_menu_window(tmp_path)
    assert window.settings.settings.spectrum_talkgroups == ()     # „wie Meine Gruppen“
    page = pages.SpectrumListPage(None, "de", window.settings, radio.favorites)
    before = page.talkgroups()
    assert len(before) >= 2
    page.mark(1)
    page.up_button.click()
    assert window.settings.settings.spectrum_talkgroups == (before[1], before[0]) + before[2:]
    page.reject()
    window.close()


# ------------------------------------------------------------------ 3. Knopf „QSO loggen“

def test_log_button_next_to_record_triggers_log(qt, tmp_path):
    window, _backend, _settings = make_window(tmp_path)
    button = window.log_button
    assert button.objectName() == "logbutton" and not button.icon().isNull()
    assert button.accessibleName() == tr("log.button", "de") == "QSO loggen"
    assert button.width() == window.record_button.width()
    bar = window.record_button.parentWidget()
    assert button.parentWidget() is bar                          # gleiche Statusleiste
    seen = []
    window.trigger = lambda action: seen.append(action)          # Knopf ruft die Aktion
    button.click()
    assert seen == [Action.LOG_QSO]
    window.close()


# ------------------------------------------------------------------ 4. Verlauf „Zuletzt gehört“

def _heard(count):
    return tuple(Heard(f"DL{i}ABC", "Name", "Ort", seconds=float(i * 30)) for i in range(count))


def test_main_view_keeps_history_rows_scrollable(qt, tmp_path, monkeypatch):
    monkeypatch.setattr(FakeBackend, "recent", lambda self, count: _heard(min(count, 12)))
    window, _backend, _settings = make_window(tmp_path)
    window.show()
    window.refresh()
    assert RECENT_ROWS == 3 and HISTORY_ROWS == 30 and len(window.recent_rows) == HISTORY_ROWS
    assert window.recent_rows[11][0].text().startswith("DL11ABC")
    assert not window.recent_rows[12][0].isVisible()              # leere Zeilen nicht schiebbar
    assert window.recent_area.widget().isAncestorOf(window.recent_rows[0][0])
    hint = window.centralWidget().minimumSizeHint()
    assert hint.height() <= 600, hint                             # passt weiter auf 1024 × 600
    window.close()


def test_double_tap_clock_opens_history_single_tap_switches(qt, tmp_path):
    window, _backend, settings = make_window(tmp_path)
    window.set_main_tab("spectrum")
    opened = []
    window.tab_buttons["recent"].on_double = lambda: opened.append(True)
    QTest.mouseClick(window.tab_buttons["recent"], Qt.MouseButton.LeftButton)
    assert settings.settings.main_tab == "recent" and opened == []        # einfach: nur Reiter
    QTest.mouseDClick(window.tab_buttons["recent"], Qt.MouseButton.LeftButton)
    assert opened == [True] and settings.settings.main_tab == "recent"
    QTest.mouseClick(window.tab_buttons["spectrum"], Qt.MouseButton.LeftButton)
    assert settings.settings.main_tab == "spectrum"                         # Wechsel geht weiter
    window.close()


def test_history_page_live_with_clock_time(qt):
    from carendmr.digifunk import pages

    entries = [_heard(4)]
    page = pages.HistoryPage(None, "de", lambda count: entries[0][:count],
                             lambda heard: heard.callsign, count=30)
    shown = [text.text() for text, _age in page.rows if not text.isHidden()]
    assert len(shown) == 4 and shown[0].endswith("DL0ABC")
    assert shown[0][2] == ":" and shown[0][5:8] == "   "                 # „HH:MM   Rufzeichen“
    assert page.rows[1][1].text() == tr("just_now", "de")
    assert page.rows[2][1].text() == tr("minutes_ago", "de", n=1)
    entries[0] = (Heard("DK7EE", seconds=0.0),) + _heard(4)        # neue Station kommt oben dazu
    page.refresh_rows()
    assert page.rows[0][0].text().endswith("DK7EE") and not page.rows[4][0].isHidden()
    assert page.back_button.text() == tr("back", "de")             # „Zurück“ unten
    page.reject()
    assert not page._timer.isActive()


def test_heard_clock():
    from carendmr.digifunk.pages import heard_clock

    now = datetime(2026, 12, 9, 14, 32, 10)
    assert heard_clock(0, now) == "14:32" and heard_clock(180, now) == "14:29"
    assert heard_clock(-5, now) == "14:32"
