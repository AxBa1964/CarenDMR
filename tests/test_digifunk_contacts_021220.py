"""0.2.1.220: DigiFunk lädt die RadioID-Kontaktdaten (ID → Rufzeichen, Name, Ort)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import pytest

from carendmr.digifunk.contacts import MAX_AGE, ContactUpdater, format_updated

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


@dataclass
class Info:
    record_count: int = 0
    updated_at: str = ""


class FakeService:
    def __init__(self, count=0, updated_at="", fail=None):
        self.current = Info(count, updated_at)
        self.fail = fail
        self.updates = 0

    def info(self):
        return self.current

    def update(self):
        self.updates += 1
        if self.fail:
            raise OSError(self.fail)
        self.current = Info(270123, NOW.isoformat())
        return self.current.record_count, self.current.updated_at


def make(service, run_async=None):
    return ContactUpdater(".", service=service, now=lambda: NOW,
                          run_async=run_async or (lambda job: job()))


def test_missing_database_is_due_and_loads():
    service = FakeService()
    updater = make(service)
    assert updater.is_due()
    assert updater.start_if_due()
    assert service.updates == 1
    finished = updater.take_finished()
    assert finished.count == 270123 and not finished.error and not finished.running
    assert updater.take_finished() is None
    assert not updater.is_due()


def test_age_decides_when_due():
    fresh = FakeService(100, (NOW - timedelta(days=2)).isoformat())
    assert not make(fresh).is_due()
    assert not make(fresh).start_if_due()
    assert fresh.updates == 0
    old = FakeService(100, (NOW - MAX_AGE - timedelta(minutes=1)).isoformat())
    assert make(old).is_due()
    assert make(FakeService(100, "kaputt")).is_due()


def test_failure_is_reported_and_old_data_kept():
    service = FakeService(100, (NOW - timedelta(days=30)).isoformat(), fail="Netz weg")
    updater = make(service)
    assert updater.start()
    finished = updater.take_finished()
    assert finished.error == "Netz weg"
    assert finished.count == 100          # alte Datenbank bleibt nutzbar
    assert updater.state().error == "Netz weg"


def test_no_second_run_while_running():
    jobs = []
    updater = make(FakeService(), run_async=jobs.append)
    assert updater.start()
    assert updater.state().running
    assert not updater.start()
    assert not updater.start_if_due()
    jobs[0]()
    assert not updater.state().running
    assert updater.start()


def test_broken_database_counts_as_not_loaded():
    class Broken(FakeService):
        def info(self):
            raise ValueError("kaputt")
    assert make(Broken()).state().count == 0


def test_format_updated():
    assert format_updated("") == ""
    assert format_updated("kaputt") == ""
    assert format_updated("2026-12-04T12:00:00+00:00").endswith(".2026")


# ------------------------------------------------------------------ Fenster

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def qt():
    widgets = pytest.importorskip("PySide6.QtWidgets")
    return widgets.QApplication.instance() or widgets.QApplication([])


def make_window(tmp_path, service, run_async=None):
    from carendmr.digifunk.radio import DigiFunkRadio
    from carendmr.digifunk.settings import SettingsStore
    from carendmr.digifunk.window import DigiFunkWindow
    from tests.test_digifunk_core import FakeBackend

    radio = DigiFunkRadio({"dmr": FakeBackend()}, run_async=lambda job: job())
    updater = make(service, run_async)
    return DigiFunkWindow(radio, SettingsStore(tmp_path), updater), updater


def test_window_loads_missing_contacts_at_start(qt, tmp_path):
    service = FakeService()
    window, _ = make_window(tmp_path, service)
    assert service.updates == 1
    window.refresh()
    assert "270.123" in window.message_label.text()
    window.close()


def test_window_shows_failure(qt, tmp_path):
    window, _ = make_window(tmp_path, FakeService(fail="RadioID nicht erreichbar"))
    window.refresh()
    assert "RadioID nicht erreichbar" in window.message_label.text()
    window.close()


def test_menu_entry_shows_count_and_updates(qt, tmp_path):
    from carendmr.digifunk.window import MenuDialog, contacts_label

    service = FakeService(270123, (NOW - timedelta(days=1)).isoformat())
    window, updater = make_window(tmp_path, service)
    assert service.updates == 0            # frisch → kein Download beim Start
    label = contacts_label(updater.state(), "de")
    assert label.startswith("Kontakte aktualisieren (270.123 · ") and label.endswith(".2026)")
    assert contacts_label(make(FakeService()).state(), "en") == "Update contacts (none yet)"
    menu = MenuDialog(window, "de", updater.state())
    assert "contacts" not in menu.buttons and menu.buttons["friends"].text() == "Funkfreunde"  # 0.2.1.276
    assert window.contacts_text().startswith("Kontakte aktualisieren (270.123")   # Knopf unter System
    window.update_contacts()
    assert service.updates == 1
    window.close()
