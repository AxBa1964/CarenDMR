"""0.2.1.214: Hotspot-Kennung mit Gerätezusatz (DMR-ID + 01…99).

Angemeldet wird mit der 9-stelligen Kennung (RPTL/RPTK/RPTC/Ping/Close und
Repeater-ID der DMRD-Pakete), gesendet wird weiter mit der 7-stelligen DMR-ID
als Absender. Ohne Zusatz bleibt alles wie bisher.
"""
from __future__ import annotations

import json
import socket
from unittest.mock import patch

import pytest

from carendmr.application.station_settings_service import StationSettingsService
from carendmr.brandmeister import BrandMeisterClient, BrandMeisterConfig, LoginState
from carendmr.brandmeister.config import BrandMeisterConfigStore, split_hotspot_id
from carendmr.brandmeister.dmrd import DmrdCallType, parse_dmrd_packet
from carendmr.brandmeister.dynamic_subscription import build_dynamic_tg_packets
from carendmr.brandmeister.live_voice_transmit import execute_live_voice_once
from carendmr.brandmeister.protocol import (
    build_auth_packet,
    build_close_packet,
    build_login_packet,
    build_ping_packet,
)
from carendmr.network import ResolvedEndpoint

BASE = {
    "host": "master.example.net",
    "port": 62031,
    "password": "secret",
    "callsign": "DK7EE",
}


def _config(dmr_id: int, **extra) -> BrandMeisterConfig:
    return BrandMeisterConfig.from_dict({**BASE, "dmr_id": dmr_id, **extra})


# --- Konfiguration -------------------------------------------------------

def test_neunstellige_kennung_wird_in_dmr_id_und_zusatz_geteilt():
    config = _config(263219802)
    assert config.dmr_id == 2632198
    assert config.hotspot_suffix == 2
    assert config.hotspot_id == 263219802


def test_siebenstellige_id_bleibt_wie_bisher():
    config = _config(2632198)
    assert config.dmr_id == 2632198
    assert config.hotspot_suffix == 0
    assert config.hotspot_id == 2632198


def test_zusatz_als_eigenes_feld():
    config = _config(2632198, hotspot_suffix=5)
    assert config.hotspot_id == 263219805


def test_zusatz_00_ist_ungueltig():
    with pytest.raises(ValueError):
        _config(263219800)


def test_zusatz_ausserhalb_1_bis_99_ist_ungueltig():
    with pytest.raises(ValueError):
        BrandMeisterConfig(host="h", port=62031, dmr_id=2632198, password="x",
                           callsign="DK7EE", hotspot_suffix=100).validate()


def test_split_hotspot_id_laesst_kurze_werte_unveraendert():
    assert split_hotspot_id(2632198) == (2632198, 0)
    assert split_hotspot_id(2632198, 3) == (2632198, 3)
    assert split_hotspot_id(263219803) == (2632198, 3)


def test_speichern_und_laden_behaelt_zusatz(tmp_path):
    store = BrandMeisterConfigStore(tmp_path / "brandmeister.local.json")
    store.save(_config(263219802))
    data = json.loads((tmp_path / "brandmeister.local.json").read_text(encoding="utf-8"))
    assert data["dmr_id"] == 2632198
    assert data["hotspot_suffix"] == 2
    assert store.load().hotspot_id == 263219802


def test_alte_datei_ohne_zusatzfeld_laedt_weiter(tmp_path):
    path = tmp_path / "brandmeister.local.json"
    path.write_text(json.dumps({**BASE, "dmr_id": 2632198}), encoding="utf-8")
    config = BrandMeisterConfigStore(path).load()
    assert config.hotspot_suffix == 0 and config.hotspot_id == 2632198


# --- Stationseinrichtung (Desktop, Box-Web) ------------------------------

def _station(tmp_path, dmr_id):
    (tmp_path / "config").mkdir()
    BrandMeisterConfigStore(tmp_path / "config" / "brandmeister.local.json").save(_config(dmr_id))
    return StationSettingsService(tmp_path)


def _values(dmr_id):
    return dict(callsign="DK7EE", dmr_id=dmr_id, password="secret",
                host="master.example.net", port=62031)


def test_einrichtung_zeigt_volle_kennung(tmp_path):
    assert _station(tmp_path, 263219802).draft()["dmr_id"] == 263219802


def test_einrichtung_unveraendert_speichern_behaelt_zusatz(tmp_path):
    service = _station(tmp_path, 263219802)
    assert service.build_config(**_values(263219802)).hotspot_id == 263219802


def test_einrichtung_mit_sieben_stellen_entfernt_zusatz(tmp_path):
    service = _station(tmp_path, 263219802)
    config = service.build_config(**_values(2632198))
    assert config.hotspot_suffix == 0 and config.hotspot_id == 2632198


# --- Anmeldung ------------------------------------------------------------

class _FakeTransport:
    instances: list = []
    replies: list = []

    def __init__(self, endpoint, timeout_seconds):
        self.sent = []
        self.closed = False
        _FakeTransport.instances.append(self)

    def open(self):
        pass

    def send(self, packet):
        self.sent.append(packet)
        return len(packet)

    def receive(self):
        return _FakeTransport.replies.pop(0)

    def close(self):
        self.closed = True


@patch("carendmr.brandmeister.client.resolve_udp_endpoint")
def test_anmeldung_ping_und_abmeldung_mit_hotspot_kennung(resolve):
    config = _config(263219802)
    resolve.return_value = ResolvedEndpoint(host=config.host, port=config.port,
                                            family=socket.AF_INET,
                                            sockaddr=("192.0.2.1", config.port))
    challenge = bytes.fromhex("11223344")
    _FakeTransport.instances = []
    _FakeTransport.replies = [b"RPTACK" + challenge, b"RPTACK", b"RPTACK",
                              b"MSTPONG" + (263219802).to_bytes(4, "big")]
    client = BrandMeisterClient(config, transport_factory=_FakeTransport)
    result = client.login()
    sent = _FakeTransport.instances[0].sent
    assert result.state is LoginState.CONNECTED
    assert sent[0] == build_login_packet(263219802)
    assert sent[1] == build_auth_packet(263219802, challenge, "secret")
    assert sent[2][4:8] == (263219802).to_bytes(4, "big")  # RPTC
    assert client.ping() is True
    assert sent[-1] == build_ping_packet(263219802)
    client.close()
    assert sent[-1] == build_close_packet(263219802)


# --- Senden: Absender 7-stellig, Repeater-ID = Hotspot-Kennung -------------

def test_dynamische_talkgroup_absender_und_repeater():
    packets = build_dynamic_tg_packets(dmr_id=2632198, repeater_id=263219802,
                                       talkgroup=262, timeslot=2)
    for raw in packets:
        packet = parse_dmrd_packet(raw)
        assert packet.source_id == 2632198
        assert packet.repeater_id == 263219802


def test_dynamische_talkgroup_ohne_zusatz_wie_bisher():
    packet = parse_dmrd_packet(build_dynamic_tg_packets(dmr_id=2632198, talkgroup=262,
                                                        timeslot=2)[0])
    assert packet.repeater_id == 2632198


class _Encoder:
    def encode_2450x1150(self, frame):
        return bytes(9)


class _Client:
    def __init__(self):
        self.state = LoginState.CONNECTED
        self.transport = _FakeTransport(None, 1.0)

    def close(self, **_):
        pass


def test_sprachsendung_absender_dmr_id_repeater_hotspot_kennung():
    client = _Client()
    clock = iter(i * 0.001 for i in range(1_000_000))
    execute_live_voice_once(
        _config(263219802), destination_id=9990, timeslot=2,
        call_type=DmrdCallType.PRIVATE, pcm_chunks=[(0,) * 480],
        encoder=_Encoder(), lead_in_seconds=0.0, existing_client=client,
        preserve_client=True, monotonic=lambda: next(clock), sleep=lambda _s: None,
    )
    packets = [parse_dmrd_packet(raw) for raw in client.transport.sent if raw[:4] == b"DMRD"]
    assert packets
    assert {p.source_id for p in packets} == {2632198}
    assert {p.repeater_id for p in packets} == {263219802}
