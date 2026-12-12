"""0.2.1.322: QSO-Modus, „der Letzte gewinnt“ beim Tastenbelegen, Logbuch-Reiter mit Anrufen/Beobachten."""
from __future__ import annotations

import types

from carendmr.digifunk.actions import ASSIGNABLE_ACTIONS, Action, label
from carendmr.digifunk.qso_mode import CompassWidget, QsoPage, QsoPartner
from carendmr.digifunk.radio import Heard
from carendmr.qrz.service import QrzProfile
from tests.test_digifunk_panel_021225 import make_panel_window, qt  # noqa: F401

PROFILE = QrzProfile("EA4ABC", first_name="Juan", last_name="García", city="Madrid", country="Spain",
                     grid="IN80DK", latitude=40.4, longitude=-3.7, image_url="https://example.invalid/a.jpg",
                     cq_zone="14", itu_zone="37", lotw="1")


class FakeInfo:
    def __init__(self, profile=PROFILE, own=(52.27, 10.52), configured=True):
        self._profile, self._own, self._configured = profile, own, configured

    def profile(self, _call):
        return self._profile

    def photo(self, _call):
        return None

    def qrz_configured(self):
        return self._configured

    def own_position(self):
        return self._own


class FakeLogbook:
    def __init__(self, info):
        self.station_info = info

    def stations(self):
        return ()


class FakeRadio:
    def __init__(self, info, current=None):
        self._logbook = FakeLogbook(info)
        self.current = current

    def logbook(self):
        return self._logbook

    def status(self):
        return types.SimpleNamespace(current=self.current, transmitting=False)


def make_page(info=None, current=None, partner=None):
    from PySide6.QtWidgets import QWidget

    host = QWidget()
    host.language = "de"
    host.radio = FakeRadio(info or FakeInfo(), current)
    page = QsoPage(host, partner or QsoPartner("EA4ABC", 2141234, "Juan", "Madrid", "Spanien", 91))
    page._host = host
    return page


# ------------------------------------------------------------------ Partner
def test_partner_matches_by_id_then_callsign():
    partner = QsoPartner("EA4ABC", 2141234)
    assert partner.matches(Heard("EA4ABC", source_id=2141234))
    assert not partner.matches(Heard("DL1ABC", source_id=2621234))
    assert not partner.matches(Heard("EA4ABC", source_id=999))        # ID entscheidet
    assert QsoPartner("EA4ABC").matches(Heard("ea4abc"))
    assert not partner.matches(None)


def test_qso_mode_is_assignable():
    assert Action.QSO_MODE in ASSIGNABLE_ACTIONS
    assert label(Action.QSO_MODE) == "QSO-Modus"


# ------------------------------------------------------------------ Seite
def test_page_shows_qrz_data_and_compass(qt):  # noqa: F811
    page = make_page(current=Heard("EA4ABC", source_id=2141234))
    assert "QSO mit EA4ABC" in page.title_label.text() and "TG 91" in page.title_label.text()
    assert page.name_label.text() == "Juan García"
    assert page.place_label.text() == "Madrid, Spain"
    assert "IN80DK" in page.extra_label.text() and "CQ 14" in page.extra_label.text()
    assert "LoTW ✓" in page.extra_label.text()
    assert page.compass.bearing is not None and 200 < page.compass.bearing < 240   # Madrid von Braunschweig: SW
    assert "km" in page.distance_label.text() and "SW" in page.distance_label.text()
    assert page.speaking_label.text() == "● spricht gerade"
    assert page.back_button.text() == "QSO beenden"


def test_other_station_does_not_appear(qt):  # noqa: F811
    page = make_page(current=Heard("DL1ABC", name="Hans", source_id=2621234))
    assert page.speaking_label.text() == ""
    assert "DL1ABC" not in page.title_label.text() and page.name_label.text() == "Juan García"


def test_without_qrz_uses_received_data(qt):  # noqa: F811
    page = make_page(FakeInfo(profile=None, configured=False))
    assert page.name_label.text() == "Juan"
    assert page.place_label.text() == "Madrid, Spanien"
    assert "QRZ.com" in page.extra_label.text()
    assert page.compass.bearing is None and page.distance_label.text() == "Richtung unbekannt"


def test_without_own_locator(qt):  # noqa: F811
    page = make_page(FakeInfo(own=None))
    assert page.compass.bearing is None and page.distance_label.text() == "eigener Locator fehlt"


def test_compass_paints_with_and_without_bearing(qt):  # noqa: F811
    widget = CompassWidget("de")
    widget.grab()
    widget.set_bearing(225.0)
    assert not widget.grab().isNull()


# ------------------------------------------------------------------ Fenster
def test_qso_button_only_while_someone_talks(qt, tmp_path):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    window.refresh()
    assert window.qso_button.isVisibleTo(window) is (window._last_status.current is not None)


def test_qso_mode_opens_for_speaking_station_and_without_question(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    window.refresh()
    opened = []
    monkeypatch.setattr(QsoPage, "exec", lambda self: opened.append(self.partner) or 0)
    window.trigger(Action.QSO_MODE)
    assert opened and opened[0].callsign == "DL1ABC"
    assert window.qso_page is None                 # nach „QSO beenden“ wieder normal


def test_qso_mode_without_anyone(qt, tmp_path, monkeypatch):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    monkeypatch.setattr(window, "buddy_station", lambda: None)
    window._qso_heard = None
    assert window.open_qso_mode() is None
    assert "niemand" in window.message_label.text()


# ------------------------------------------------------------------ Tasten belegen
def test_last_assignment_wins(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages

    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    page = window.build_page("keys")
    bindings = page.bindings
    bindings.assign("F8", "short", Action.LOG_QSO)
    bindings.assign("SAVE", "short", Action.NONE)
    if "SAVE" not in page.buttons or "F8" not in page.buttons:
        page.buttons = tuple(page.buttons) + tuple(b for b in ("SAVE", "F8") if b not in page.buttons)

    class Choice:
        def __init__(self, *a, **k):
            self.choice = Action.LOG_QSO.value

        def exec(self):
            return 1

    monkeypatch.setattr(pages, "ChoiceDialog", Choice)
    monkeypatch.setattr(page, "refresh", lambda: None)
    page.slot_buttons.setdefault(("SAVE", "short"), page.back_button)
    page.choose("SAVE", "short")
    assert bindings.action_for("SAVE", "short") is Action.LOG_QSO
    assert bindings.action_for("F8", "short") is Action.NONE
    assert "entfernt" in page.message_label.text() and "F8" in page.message_label.text()


def test_none_is_not_taken_away(qt, tmp_path):  # noqa: F811
    window, _backend, _panel, _hw = make_panel_window(tmp_path)
    page = window.build_page("keys")
    assert page.take_from_others(Action.NONE, ("F1", "short")) == []


# ------------------------------------------------------------------ Reiter „Logbuch“
def test_log_tab_has_call_and_watch(qt, tmp_path, monkeypatch):  # noqa: F811
    from carendmr.digifunk import pages
    from carendmr.digifunk.blocklist import Blocklist
    from tests.test_digifunk_logbuch_021240 import heard, window_with_logbook

    window, book, history = window_with_logbook(tmp_path)
    heard(history)
    book.log_qso(book.stations()[0], adif=False, qrz=False)
    page = pages.LogbookPage(window, "de", book, radio=window.radio, blocklist=Blocklist(tmp_path),
                             callwatch=window.callwatch)
    page.show_tab("log")
    assert page.log_call_button.parent() is page.log_side and page.log_watch_button.parent() is page.log_side
    assert page.log_call_button.isEnabled() and page.log_watch_button.isEnabled()
    assert not hasattr(page, "log_block_button")             # sperren nur in der Empfangshistorie
    page.watch_qso()
    assert "DO4ADK" in page.message_label.text()
    calls = []
    monkeypatch.setattr(page, "_call", lambda *a: calls.append(a))
    page.call_qso()
    assert calls and calls[0][0] == 2621234 and calls[0][1] == "DO4ADK"
    page.reject()


def test_station_info_keeps_profile(tmp_path):
    from carendmr.digifunk.station_info import StationInfo

    asked = []

    class Lookup:
        def lookup(self, call):
            asked.append(call)
            return PROFILE

    info = StationInfo(tmp_path, None, lookup=Lookup(), run_async=lambda job: job())
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "qrz.local.json").write_text('{"username": "x", "password": "y"}', encoding="utf-8")
    assert info.profile("ea4abc") is PROFILE
    assert info.profile("EA4ABC") is PROFILE and asked == ["EA4ABC"]      # nur einmal gefragt
    assert info.grid("EA4ABC") == "IN80DK"
    assert info.profile("2141234") is None


# ------------------------------------------------------------------ 0.2.1.323: Foto
def _info_with(tmp_path, url):
    from carendmr.digifunk.station_info import StationInfo

    class Lookup:
        def lookup(self, call):
            return QrzProfile(call, image_url=url)

    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "qrz.local.json").write_text('{"username": "x", "password": "y"}', encoding="utf-8")
    return StationInfo(tmp_path, None, lookup=Lookup(), run_async=lambda job: job())


def test_photo_also_from_http_address(tmp_path, monkeypatch):
    import urllib.request

    seen = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, _n):
            return b"JPEGDATA"

    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout: seen.append(req.full_url) or Response())
    info = _info_with(tmp_path, "http://cdn-xml.qrz.com/z/zl1star/martin.jpg")
    assert info.photo("ZL1STAR") is None                   # erster Aufruf startet das Laden
    assert info.photo("ZL1STAR") == b"JPEGDATA"
    assert seen == ["http://cdn-xml.qrz.com/z/zl1star/martin.jpg"]


def test_photo_failure_and_missing_are_shown(qt, tmp_path, monkeypatch):  # noqa: F811
    import urllib.request

    def broken(req, timeout):
        raise OSError("403 Forbidden")

    monkeypatch.setattr(urllib.request, "urlopen", broken)
    failing = _info_with(tmp_path, "https://cdn-xml.qrz.com/z/zl1star/martin.jpg")
    page = make_page(failing, partner=QsoPartner("ZL1STAR", 5300001, "Martin"))
    page.refresh()
    assert page.photo_label.text() == "Foto nicht ladbar"
    nothing = make_page(FakeInfo(profile=QrzProfile("ZL1STAR")), partner=QsoPartner("ZL1STAR"))
    assert nothing.photo_label.text() == "kein Foto"


def test_unreadable_image_does_not_crash(qt):  # noqa: F811
    class Info(FakeInfo):
        def photo(self, _call):
            return b"not an image"

    page = make_page(Info())
    assert page.photo_label.text() == "Foto nicht ladbar"


# ------------------------------------------------------------------ 0.2.1.326: Foto groß
def _png_bytes(width=120, height=90):
    from PySide6.QtCore import QBuffer, QByteArray
    from PySide6.QtGui import QColor, QPixmap

    pixmap = QPixmap(width, height)
    pixmap.fill(QColor("#806040"))
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    pixmap.save(buffer, "PNG")
    return bytes(data)


def test_tap_photo_toggles_fullscreen(qt):  # noqa: F811
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication

    image = _png_bytes()

    class Info(FakeInfo):
        def photo(self, _call):
            return image

    page = make_page(Info())
    page.resize(1024, 600)
    page.show()
    QApplication.processEvents()
    assert page.photo_pixmap is not None and not page.big_photo.isVisible()

    def tap(widget):
        for kind in (QMouseEvent.Type.MouseButtonPress, QMouseEvent.Type.MouseButtonRelease):
            QApplication.sendEvent(widget, QMouseEvent(kind, QPointF(5, 5), QPointF(5, 5), Qt.MouseButton.LeftButton,
                                                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))

    tap(page.photo_label)
    assert page.big_photo.isVisible() and page.big_photo.geometry() == page.rect()
    shown = page.big_photo.pixmap()
    assert shown.height() == page.height() or shown.width() == page.width()     # füllt den Schirm
    tap(page.big_photo)
    assert not page.big_photo.isVisible()
    page.close()


def test_tap_without_photo_does_nothing(qt):  # noqa: F811
    page = make_page()
    assert page.toggle_photo() is False and not page.big_photo.isVisible()


# ------------------------------------------------------------------ 0.2.1.327: Reiterwechsel
def test_tab_switch_keeps_page_on_600_pixel(qt, tmp_path):  # noqa: F811
    """Pi 12.12.: nach Logbuch → Empfangshistorie lag „Zurück“ unter dem Bildrand (Seite 726 px)."""
    from PySide6.QtWidgets import QApplication

    from carendmr.digifunk import pages
    from carendmr.digifunk.blocklist import Blocklist
    from tests.test_digifunk_logbuch_021240 import heard, window_with_logbook

    window, book, history = window_with_logbook(tmp_path)
    for index in range(12):
        heard(history, source_id=2621000 + index, callsign=f"DL{index}ABC")
    book.log_qso(book.stations()[0], adif=False, qrz=False)
    page = pages.LogbookPage(window, "de", book, radio=window.radio, blocklist=Blocklist(tmp_path),
                             callwatch=window.callwatch)
    page.resize(1024, 600)
    page.show()
    QApplication.processEvents()
    for tab in ("log", "heard", "log", "heard"):
        page.show_tab(tab)
        QApplication.processEvents()
        assert page.height() <= 600, tab
        assert page.back_button.mapTo(page, page.back_button.rect().bottomLeft()).y() < 600, tab
    page.reject()
