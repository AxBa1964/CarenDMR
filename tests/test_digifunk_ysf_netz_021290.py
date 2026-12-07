"""0.2.1.290: DigiFunk – YSF als zweites Netz (Taste „Netz“), nur Empfang."""
from __future__ import annotations

import json
import time
from pathlib import Path

from carendmr.digifunk.net_favorites import YSF_FAVORITES_FILE, NetworkFavorites
from carendmr.digifunk.radio import Channel, DigiFunkRadio
from carendmr.digifunk.ysf_backend import DEFAULT_YSF_CHANNELS, YsfBackend, make_ysf_backend, own_callsign
from carendmr.ysf import protocol as p
from carendmr.ysf.config import YsfConfig
from carendmr.ysf.hosts import FALLBACK_HOSTS, YsfHostBook, parse_hosts
from tests.test_ysf_021270 import FakeDecoder, FakeOutput, FakeReflector, _codewords

ROOT = Path(__file__).resolve().parents[1]

HOSTS_TEXT = "# YSF_Hosts.txt\n" + "\n".join(
    [f"{10000 + i};Test{i};Beschreibung;10.0.0.{i};42000;000;" for i in range(12)]
    + ["26200;DE-Deutschland;Multistream D;85.215.138.68;42000;000;",
       "26237;DE-Nordsee;YSF Nordsee;85.215.138.68;42337;000;",
       "kaputt;zeile", "99999;Ohne Port;x;h;;0;"]) + "\n"


def _now(start: float = 1000.0):
    value = [start]
    return value, (lambda: value[0])


# --- Reflektorliste -------------------------------------------------------------

def test_reflektorliste_wird_gelesen() -> None:
    hosts = parse_hosts(HOSTS_TEXT)
    assert hosts[26237].host == "85.215.138.68" and hosts[26237].port == 42337
    assert hosts[26200].name == "DE-Deutschland"
    assert 99999 not in hosts and len(hosts) == 14
    assert hosts[26237].label() == "26237 DE-Nordsee"


def test_reflektorliste_laden_und_notbehelf(tmp_path: Path) -> None:
    book = YsfHostBook(tmp_path, fetch=lambda timeout: HOSTS_TEXT, run_async=lambda job: job())
    assert book.is_due()
    assert book.lookup(26200) == FALLBACK_HOSTS[0]     # ohne Liste: eingebauter Eintrag
    assert book.cached(26237) == ""
    assert book.start_if_due()
    assert book.path.name == "ysf_hosts.local.txt" and book.path.is_file()
    assert book.cached(26237) == "DE-Nordsee" and book.count() == 14
    assert not book.is_due()


def test_reflektorliste_fehler_behaelt_alte_liste(tmp_path: Path) -> None:
    book = YsfHostBook(tmp_path, fetch=lambda timeout: HOSTS_TEXT, run_async=lambda job: job())
    book.start()

    def broken(timeout):
        raise OSError("kein Netz")

    book2 = YsfHostBook(tmp_path, fetch=broken, run_async=lambda job: job())
    book2.start()
    assert "kein Netz" in book2.error and book2.cached(26237) == "DE-Nordsee"


def test_reflektorliste_ist_gitignored() -> None:
    assert "*.local.txt" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()


# --- Netz-Baustein ----------------------------------------------------------------

class FakeReceiver:
    instances: list["FakeReceiver"] = []

    def __init__(self, config, *, decoder, output, say, on_talker_start, on_talker_end) -> None:
        import threading

        self.config = config
        self.start_talker = on_talker_start
        self.end_talker = on_talker_end
        self.disconnected = threading.Event()
        self.closed = False
        self.fail = False
        FakeReceiver.instances.append(self)

    def start(self):
        if self.config.host == "nicht-da":
            from carendmr.ysf.client import YsfConnectionError

            raise YsfConnectionError("Der Reflektor X hat nicht geantwortet.")

    def process(self, timeout):
        time.sleep(0.01)

    def close(self):
        self.closed = True


class FakeHosts:
    def __init__(self, hosts) -> None:
        self.hosts = hosts

    def lookup(self, number):
        return self.hosts.get(int(number))

    def cached(self, number):
        host = self.lookup(number)
        return host.name if host else ""


class FakeDmr:
    audio = "audio"

    def __init__(self) -> None:
        self._volume, self._muted = 80, False

    def volume(self):
        return self._volume

    def set_volume(self, value):
        self._volume = value
        return value

    def muted(self):
        return self._muted

    def set_muted(self, value):
        self._muted = value


def _backend(tmp_path: Path, *, local=None, clock=None, wall=None, threads=None):
    FakeReceiver.instances.clear()
    hosts = FakeHosts(parse_hosts(HOSTS_TEXT))
    return YsfBackend(tmp_path, callsign="dk7ee", hosts=hosts, dmr=FakeDmr(),
                      decoder_factory=FakeDecoder, output_factory=FakeOutput,
                      receiver_factory=FakeReceiver, local_config=local,
                      clock=clock or time.monotonic, wall=wall or time.time,
                      start_thread=(threads.append if threads is not None else None))


def test_verbindet_mit_reflektor_aus_der_liste(tmp_path: Path) -> None:
    threads: list = []
    backend = _backend(tmp_path, threads=threads)
    assert backend.connect(Channel(26237))
    config = FakeReceiver.instances[0].config
    assert (config.host, config.port, config.callsign, config.options) == ("85.215.138.68", 42337, "DK7EE", "")
    assert backend.state() == ("connected", "DE-Nordsee") and len(threads) == 1
    assert backend.channel_name(26237) == "DE-Nordsee" and backend.start_tx() is False
    backend.disconnect()
    assert FakeReceiver.instances[0].closed and backend.state()[0] == "disconnected"


def test_dg_ids_nur_fuer_den_eigenen_reflektor(tmp_path: Path) -> None:
    local = YsfConfig(callsign="DK7EE", host="85.215.138.68", port=42000, options="63")
    backend = _backend(tmp_path, local=local, threads=[])
    backend.connect(Channel(26200))
    assert FakeReceiver.instances[-1].config.options == "63"
    backend.connect(Channel(26237))                       # gleicher Rechner, anderer Port
    assert FakeReceiver.instances[-1].config.options == ""
    assert FakeReceiver.instances[0].closed               # alter Reflektor getrennt


def test_unbekannter_reflektor_und_fehler(tmp_path: Path) -> None:
    backend = _backend(tmp_path, threads=[])
    assert not backend.connect(Channel(12345))
    state, message = backend.state()
    assert state == "error" and "12345" in message and "Reflektorliste" in message
    backend.hosts.hosts[11111] = backend.hosts.hosts[26200].__class__(11111, "X", "", "nicht-da", 42000)
    assert not backend.connect(Channel(11111))
    assert backend.state()[0] == "error" and FakeReceiver.instances[-1].closed


def test_sprecher_laufend_und_zuletzt_gehoert(tmp_path: Path) -> None:
    clock, now = _now()
    wall_value, wall = _now(5000.0)
    backend = _backend(tmp_path, clock=now, wall=wall, threads=[])
    backend.connect(Channel(26200))
    receiver = FakeReceiver.instances[-1]
    receiver.start_talker("DL1XYZ")
    clock[0] += 3.0
    heard = backend.current()
    assert heard.callsign == "DL1XYZ" and heard.talkgroup == 26200 and heard.seconds == 3.0
    receiver.end_talker("DL1XYZ", 3.0)
    wall_value[0] += 60.0
    assert backend.current() is None
    (entry,) = backend.recent(5)
    assert (entry.callsign, entry.duration, entry.seconds) == ("DL1XYZ", 3.0, 60.0)


def test_lautstaerke_und_stumm_gemeinsam_mit_dmr(tmp_path: Path) -> None:
    backend = _backend(tmp_path)
    assert backend.volume() == 80 and backend.set_volume(120) == 120
    backend.set_muted(True)
    assert backend._dmr.muted() and backend.audio == "audio"
    assert backend.default_channels == DEFAULT_YSF_CHANNELS == ((26200, "DE-Deutschland", 2, "group"),)


def test_ohne_rufzeichen_kein_ysf(tmp_path: Path) -> None:
    assert own_callsign(tmp_path) == ""
    assert make_ysf_backend(tmp_path, hosts=FakeHosts({})) is None
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "ysf.local.json").write_text(
        json.dumps({"callsign": "DK7EE", "host": "85.215.138.68", "options": "63"}), encoding="utf-8")
    backend = make_ysf_backend(tmp_path, hosts=FakeHosts({}))
    assert backend is not None and backend.callsign == "DK7EE" and backend._local.options == "63"


def test_ende_zu_ende_gegen_nachgebauten_reflektor(tmp_path: Path) -> None:
    from carendmr.ysf.hosts import YsfHost

    reflector = FakeReflector()
    reflector.start()
    output = FakeOutput()
    hosts = FakeHosts({30000: YsfHost(30000, "Testraum", "", "127.0.0.1", reflector.port)})
    backend = YsfBackend(tmp_path, callsign="DK7EE", hosts=hosts, dmr=FakeDmr(),
                         decoder_factory=FakeDecoder, output_factory=lambda: output)
    try:
        assert backend.connect(Channel(30000))
        frame = p.build_dn_frame(p.Fich(fi=p.FI_COMMUNICATIONS), _codewords(5))
        reflector.send(p.build_data("DB0ABC", "DL1XYZ", "ALL", 1, False, frame))
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and backend.current() is None:
            time.sleep(0.02)
        assert backend.current().callsign == "DL1XYZ"
        reflector.send(p.build_data("DB0ABC", "DL1XYZ", "ALL", 2, True,
                                    p.build_dn_frame(p.Fich(fi=p.FI_TERMINATOR), _codewords(5))))
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and not backend.recent(1):
            time.sleep(0.02)
        assert backend.recent(1)[0].callsign == "DL1XYZ" and output.samples
    finally:
        backend.close()
        time.sleep(0.2)
        reflector.close()
    assert output.closed and reflector.received[-1][:4] == b"YSFU"


# --- Favoriten je Netz ------------------------------------------------------------

def test_ysf_favoriten_in_eigener_datei(tmp_path: Path) -> None:
    from carendmr.box.favorites import FAVORITES_FILE, BoxChannel

    favorites = NetworkFavorites(tmp_path)
    favorites.add_favorite("ysf", BoxChannel(26200, "DE-Deutschland", 1, "private"))
    favorites.assign_hotlist("ysf", 1, 0)
    favorites.add_favorite("dmr", BoxChannel(91, "World"))
    assert [c.talkgroup for c in favorites.favorites("ysf")] == [26200]
    assert [c.talkgroup for c in favorites.favorites("dmr")] == [91]
    assert favorites.hotlist("ysf")[0].name == "DE-Deutschland"
    saved = json.loads((tmp_path / "config" / YSF_FAVORITES_FILE).read_text(encoding="utf-8"))
    assert saved["fm"]["favorites"] == [{"talkgroup": 26200, "name": "DE-Deutschland"}]
    box = json.loads((tmp_path / "config" / FAVORITES_FILE).read_text(encoding="utf-8"))
    assert box["dmr"]["favorites"][0]["talkgroup"] == 91 and box["fm"]["favorites"] == []
    assert [c.talkgroup for c in NetworkFavorites(tmp_path).favorites("ysf")] == [26200]


def test_favoriten_editor_belegt_ysf_vor(tmp_path: Path) -> None:
    from carendmr.digifunk.menu_services import FavoritesEditor

    favorites = NetworkFavorites(tmp_path)
    editor = FavoritesEditor(favorites, "ysf", defaults=DEFAULT_YSF_CHANNELS)
    assert editor.seed_defaults()
    assert [c.talkgroup for c in editor.favorites()] == [26200]
    assert favorites.favorites("dmr") == ()


# --- Funkteil: Netzwechsel ----------------------------------------------------------

class Net:
    def __init__(self, name: str, defaults=None) -> None:
        self.name = name
        self.connected: list[int] = []
        self.disconnects = 0
        if defaults is not None:
            self.default_channels = defaults

    def connect(self, channel):
        self.connected.append(channel.talkgroup)
        return True

    def disconnect(self):
        self.disconnects += 1

    def channel_name(self, number):
        return ""

    def state(self):
        return ("connected", "")

    def current(self):
        return None

    def recent(self, count):
        return ()

    def volume(self):
        return 100

    def muted(self):
        return False

    def close(self):
        pass


def _radio():
    dmr, ysf = Net("dmr"), Net("ysf", DEFAULT_YSF_CHANNELS)
    radio = DigiFunkRadio({"dmr": dmr, "ysf": ysf}, run_async=lambda job: job())
    return radio, dmr, ysf


def test_netzwechsel_und_vorbelegung_je_netz() -> None:
    radio, dmr, ysf = _radio()
    assert radio.favorites()[0].talkgroup == 91
    radio.select(Channel(262))
    assert radio.switch_network() == "ysf" and dmr.disconnects == 1 and radio.channel is None
    assert [c.talkgroup for c in radio.favorites()] == [26200]
    radio.select(radio.hotlist()[0])
    assert ysf.connected == [26200]


def test_dmr_tg_aus_spektrum_wechselt_ins_dmr_netz_und_zurueck() -> None:
    radio, dmr, ysf = _radio()
    radio.use_network("ysf")
    radio.select(Channel(26200, "DE-Deutschland"))
    radio.visit_talkgroup(262)
    assert radio.network == "dmr" and dmr.connected == [262] and ysf.disconnects == 1
    assert radio.return_channel.talkgroup == 26200 and radio.return_network == "ysf"
    back = radio.return_to_previous()
    assert back.talkgroup == 26200 and radio.network == "ysf" and ysf.connected == [26200, 26200]
    assert radio.return_channel is None


def test_rueckruf_ist_immer_dmr() -> None:
    radio, dmr, ysf = _radio()
    radio.use_network("ysf")
    radio.call_private(2621234, "DL1XYZ")
    assert radio.network == "dmr" and dmr.connected == [2621234]


def test_use_network_unbekannt_bleibt() -> None:
    radio, dmr, _ysf = _radio()
    assert radio.use_network("m17") == "dmr" and dmr.disconnects == 0


def test_scanner_springt_nur_im_dmr_netz() -> None:
    source = (ROOT / "carendmr/digifunk/scanner.py").read_text(encoding="utf-8")
    assert 'getattr(self.radio, "network", "dmr") != "dmr"' in source


def test_ausweichserver_nur_im_dmr_netz() -> None:
    from carendmr.digifunk.connection import ConnectionWatch

    class Switcher:
        enabled = True

        def switch(self):
            raise AssertionError("darf bei YSF nicht umschalten")

    radio, _dmr, _ysf = _radio()
    radio.use_network("ysf")
    watch = ConnectionWatch(radio)
    watch.switcher = Switcher()
    watch._attempt = 99
    assert watch._try_other_server() is False


# --- Fenster ------------------------------------------------------------------------

def test_fenster_baut_ysf_netz_und_merkt_das_netz() -> None:
    source = (ROOT / "carendmr/digifunk/window.py").read_text(encoding="utf-8")
    assert "def build_backends(root: Path)" in source and "make_ysf_backend(root, dmr)" in source
    assert "NetworkFavorites(root)" in source
    assert "radio.use_network(last.network)" in source
    assert "def change_network(self)" in source and "self.change_network()" in source
    assert 'network="dmr")' in source                        # Funkrunde ist DMR


def test_kanalbezeichnung_je_netz() -> None:
    from carendmr.digifunk.i18n import tr
    from carendmr.digifunk.window import channel_prefix

    assert channel_prefix("ysf", 844) == "YSF 00844" and channel_prefix("dmr", 262) == "TG 262"
    assert tr("network_switched", "de", network="YSF") == "Netz: YSF"
    assert "nur Empfang" in tr("ysf_no_tx", "de")


def test_digifunk_ysf_ist_qt_frei() -> None:
    for name in ("carendmr/digifunk/ysf_backend.py", "carendmr/digifunk/net_favorites.py",
                 "carendmr/ysf/hosts.py"):
        assert "PySide6" not in (ROOT / name).read_text(encoding="utf-8")
