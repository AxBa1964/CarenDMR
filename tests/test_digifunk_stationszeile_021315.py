"""0.2.1.315: Ausguck und Funkfreunde zeigen „DO4ADK   Andreas, Ort (Locator)“."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from carendmr.digifunk import station_line as sl
from carendmr.digifunk.friends import Friend


def _contacts(root: Path) -> Path:
    from carendmr.digifunk.callback import CONTACTS_DB

    db = root / CONTACTS_DB
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE contacts (dmr_id INTEGER, callsign TEXT, first_name TEXT, last_name TEXT, "
                "city TEXT, state TEXT, country TEXT, remarks TEXT)")
    con.execute("INSERT INTO contacts VALUES (2632226, 'DO4ADK', 'Andreas', 'X', 'Braunschweig', "
                "'Niedersachsen', 'Germany', '')")
    con.commit()
    con.close()
    return root


def test_zeile_rufzeichen_zuerst_mit_name_ort_locator(tmp_path):
    sl.forget_contacts()
    root = _contacts(tmp_path)
    line = sl.station_line("DO4ADK", 0, project_root=root, locator=lambda call: "jo52jg")
    assert line == "DO4ADK   Andreas, Braunschweig (JO52JG)"


def test_eigener_name_vor_kontaktdaten_und_fehlendes_entfaellt(tmp_path):
    sl.forget_contacts()
    root = _contacts(tmp_path)
    assert sl.station_line("DO4ADK", name="Andi", project_root=root) == "DO4ADK   Andi, Braunschweig"
    assert sl.station_line("DK1XX", project_root=root) == "DK1XX"
    assert sl.station_line("", 2621234) == "ID 2621234"
    assert sl.station_line("DK1XX", locator=lambda c: "JO40") == "DK1XX   (JO40)"


def test_locator_fehler_bricht_nichts(tmp_path):
    def boom(call):
        raise RuntimeError("kein Netz")

    assert sl.station_line("DK1XX", locator=boom) == "DK1XX"


def test_funkfreund_label_rufzeichen_zuerst():
    assert Friend("DO4ADK", 0, "Andreas").label() == "DO4ADK · Andreas"


def test_seiten_nutzen_stationszeile():
    source = Path("carendmr/digifunk/pages.py").read_text(encoding="utf-8")
    assert source.count("station_line(") >= 2 and "refresh_lines" in source
    window = Path("carendmr/digifunk/window.py").read_text(encoding="utf-8")
    assert "locator=self.station_locator" in window and "def station_locator" in window


def test_station_info_grid_ohne_qrz_leer(tmp_path):
    from carendmr.digifunk.station_info import StationInfo

    info = StationInfo(tmp_path, None)
    assert info.grid("DO4ADK") == "" and info.grid("") == ""
