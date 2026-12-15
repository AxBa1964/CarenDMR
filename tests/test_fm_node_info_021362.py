"""0.2.1.362: Nodeinfo nach der SvxLink-Vorlage, Quellen nur SvxLink."""
import json
from pathlib import Path

from carendmr.svxreflector import config as fm_config
from carendmr.svxreflector.client import node_info
from carendmr.version import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_node_info_uses_svxlink_fields():
    info = node_info("DK7EE-APP", "CarenFM")
    assert info == {"sw": "CarenFM", "swVer": __version__, "nodeClass": "hotspot", "sysop": "DK7EE"}
    assert "callsign" not in info and "Website" not in info


def test_node_info_location_only_when_set():
    assert node_info("DK7EE-TRX", location="  Hannover ")["nodeLocation"] == "Hannover"
    assert "nodeLocation" not in node_info("DK7EE-TRX", location=" ")


def test_location_loaded_and_kept_on_save(tmp_path):
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir()
    (cfg_dir / fm_config.CONFIG_FILE).write_text(json.dumps({
        "callsign": "DK7EE-APP", "auth_key": "k", "node_location": "Hannover",
    }), encoding="utf-8")
    assert fm_config.load_fm_config(tmp_path).node_location == "Hannover"
    fm_config.save_fm_config(tmp_path, callsign="DK7EE-APP", auth_key="", host="fm-funknetz.de",
                             port=5308, talkgroup=20)
    stored = json.loads((cfg_dir / fm_config.CONFIG_FILE).read_text(encoding="utf-8"))
    assert stored["node_location"] == "Hannover" and stored["auth_key"] == "k"


def test_sources_name_only_svxlink():
    for rel in ("carendmr/svxreflector/__init__.py", "docs/kern/FM_FUNKNETZ.md"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "SvxLink" in text and "latry" not in text.casefold()
