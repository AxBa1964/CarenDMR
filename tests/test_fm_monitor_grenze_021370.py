"""0.2.1.370: Vorgaben FM-Funknetz – höchstens 30 Monitor-TGs, Software-Name fest CarenFM."""
import json

import pytest

from carendmr.svxreflector import protocol as p
from carendmr.svxreflector.config import (
    MAX_MONITOR_TALKGROUPS, FmConfigError, FmFunknetzConfig, load_fm_config, save_fm_config,
)


def test_limit_is_30():
    assert MAX_MONITOR_TALKGROUPS == p.MAX_MONITOR_TALKGROUPS == 30


def test_30_monitor_tgs_allowed_31_refused():
    FmFunknetzConfig("DK7EE-APP", "k", monitor_talkgroups=tuple(range(1, 31))).validate()
    with pytest.raises(FmConfigError, match="Höchstens 30"):
        FmFunknetzConfig("DK7EE-APP", "k", monitor_talkgroups=tuple(range(1, 32))).validate()


def test_duplicates_count_once():
    FmFunknetzConfig("DK7EE-APP", "k", monitor_talkgroups=tuple(range(1, 31)) + (5, 6)).validate()


def test_protocol_refuses_more_than_30():
    assert len(p.encode_tg_monitor(list(range(1, 31)))) == 4 + 30 * 4
    with pytest.raises(p.ProtocolError):
        p.encode_tg_monitor(list(range(1, 32)))


def test_file_with_too_many_monitor_tgs_refused(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "fm_funknetz.local.json").write_text(json.dumps({
        "callsign": "DK7EE-APP", "auth_key": "k", "monitor_talkgroups": list(range(1, 40))}))
    with pytest.raises(FmConfigError, match="Höchstens 30"):
        load_fm_config(tmp_path)


def test_save_writes_fixed_name(tmp_path):
    save_fm_config(tmp_path, callsign="DK7EE-APP", auth_key="k", host="fm-funknetz.de",
                   port=5308, talkgroup=20)
    data = json.loads((tmp_path / "config" / "fm_funknetz.local.json").read_text())
    assert data["software_name"] == "CarenFM"
