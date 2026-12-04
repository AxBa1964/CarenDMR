"""0.2.1.213: Update-Prüfung beim Start VOR dem Verbinden, mit kurzer Zeitgrenze."""
from __future__ import annotations

from carendmr.box.keypad.runner import announce_update_before_connect
from carendmr.box.update_offer import UpdateOffer
from carendmr.box.updater import START_FETCH_TIMEOUT, BoxUpdater, UpdateError, UpdateInfo


class FakeUpdater:
    def __init__(self, info=None, error=None):
        self.info, self.error = info, error

    def check(self):
        if self.error:
            raise self.error
        return self.info


class FakeAnnouncer:
    def __init__(self, busy_ticks=0):
        self.said = []
        self.busy_ticks = busy_ticks

    def announce(self, text, interrupt=True):
        self.said.append(text)

    @property
    def busy(self):
        if self.busy_ticks:
            self.busy_ticks -= 1
            return True
        return False


def test_update_wird_angesagt_und_abgewartet():
    offer = UpdateOffer(lambda: FakeUpdater(UpdateInfo("0.2.1.212", "0.2.1.213", 1)))
    announcer, sleeps = FakeAnnouncer(busy_ticks=3), []
    assert announce_update_before_connect(offer, announcer, sleep=sleeps.append)
    assert announcer.said[0].startswith("Ein Update auf Version")
    assert len(sleeps) == 3 and announcer.busy_ticks == 0 and offer.pending


def test_ohne_update_sofort_weiter():
    offer = UpdateOffer(lambda: FakeUpdater(UpdateInfo("0.2.1.213", "0.2.1.213", 0)))
    announcer = FakeAnnouncer(busy_ticks=5)
    assert not announce_update_before_connect(offer, announcer, sleep=lambda _s: None)
    assert announcer.said == [] and announcer.busy_ticks == 5


def test_ohne_internet_still_und_sofort_weiter():
    offer = UpdateOffer(lambda: FakeUpdater(error=UpdateError("git antwortet nicht")))
    announcer = FakeAnnouncer()
    assert not announce_update_before_connect(offer, announcer, sleep=lambda _s: None)
    assert announcer.said == []


def test_ansage_haengt_nie_laenger_als_grenze():
    offer = UpdateOffer(lambda: FakeUpdater(UpdateInfo("0.2.1.212", "0.2.1.213", 1)))
    now = [0.0]

    def sleep(seconds):
        now[0] += seconds

    announcer = FakeAnnouncer(busy_ticks=10_000)
    announce_update_before_connect(offer, announcer, max_wait=2.0, sleep=sleep,
                                   clock=lambda: now[0])
    assert 2.0 <= now[0] < 2.5


def test_start_nutzt_kurze_zeitgrenze(tmp_path):
    calls = []
    offer = UpdateOffer(project_root=tmp_path)
    quick = offer._quick_factory()
    normal = offer._factory()
    assert isinstance(quick, BoxUpdater) and quick._fetch_timeout == START_FETCH_TIMEOUT
    assert normal._fetch_timeout > START_FETCH_TIMEOUT
    # quick=True nimmt die kurze Prüfung
    offer = UpdateOffer(lambda: calls.append("normal") or FakeUpdater(UpdateInfo("1", "1", 0)),
                        quick_factory=lambda: calls.append("quick") or FakeUpdater(UpdateInfo("1", "1", 0)))
    offer.check(quiet=True, quick=True)
    offer.check()
    assert calls == ["quick", "normal"]


def test_fetch_nutzt_zeitgrenze(tmp_path):
    seen = []

    def runner(args, cwd, timeout):
        seen.append((args[1], timeout))
        if args[1] == "rev-parse":
            return 0, "box-stabil", ""
        if args[1] == "show":
            return 0, '__version__ = "0.2.1.213"', ""
        if args[1] == "rev-list":
            return 0, "0", ""
        return 0, "", ""

    (tmp_path / ".git").mkdir()
    BoxUpdater(tmp_path, runner=runner, fetch_timeout=START_FETCH_TIMEOUT).check()
    assert ("fetch", START_FETCH_TIMEOUT) in seen
