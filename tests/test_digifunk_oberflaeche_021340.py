"""0.2.1.340: Pi-Test 13.12. – WLAN-Seite, Symbole, Gruppen, Update-Pakete, digifunk.local."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from carendmr.digifunk.mdns import MAX_RESTARTS, MdnsGuard, name_from_dbus, name_from_proc
from carendmr.digifunk.wifi_profiles import WifiProfiles, display_name
from tests.test_digifunk_panel_021225 import qt  # noqa: F401
from tests.test_digifunk_wlan_021336 import FakeNmcli, SyncJob

ROOT = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------ WLAN-Namen
def _netplan_manager():
    fake = FakeNmcli()
    fake.profiles["u-home"].update(name="netplan-wlan0-Minimaus24", ssid="Minimaus24")
    return WifiProfiles(runner=fake, which=lambda name: "/usr/bin/nmcli"), fake


def test_netplan_namen_als_netzname():
    assert display_name("netplan-wlan0-Minimaus24", "Minimaus24") == "Minimaus24"
    assert display_name("netplan-wlan0-Minimaus24") == "Minimaus24"
    assert display_name("Zuhause", "FritzBox") == "Zuhause"
    assert display_name("", "Cafe") == "Cafe"
    manager, _fake = _netplan_manager()
    assert [p.name for p in manager.profiles()] == ["Minimaus24", "Handy"]
    assert manager.state().profile == "Minimaus24"


def test_wlan_seite_passt_auf_den_bildschirm(qt):
    from carendmr.digifunk.pages import WifiPage

    manager, _fake = _netplan_manager()
    page = WifiPage(None, "de", manager, job=SyncJob())
    page.poll()
    assert page.current_label.text() == "Verbunden mit „Minimaus24“"      # ohne doppelten Netznamen
    assert not page.current_label.wordWrap()
    page.show_message("Verbinden mit „netplan-wlan0-Minimaus24“ (Minimaus24) … " * 4)
    page.resize(1024, 600)
    page.show()
    qt.processEvents()
    assert page.minimumSizeHint().height() <= 600
    assert page.message_label.maximumHeight() <= 3 * page.message_label.fontMetrics().lineSpacing()
    # sehr langer Name: gekürzt, einzeilig
    from carendmr.digifunk.pages import short_text, wifi_profile_text
    from carendmr.digifunk.wifi_profiles import WifiProfile

    assert short_text("A" * 50, 10) == "A" * 9 + "…"
    text = wifi_profile_text(WifiProfile("u", "Ein sehr sehr langer Name", "Noch ein langes Netz XYZ"), 0, "de")
    assert "…" in text and len(text) < 60
    # Knöpfe paarweise: Bevorzugen/Nach hinten und Ändern/Entfernen je in einer Zeile
    assert page.up_button.y() == page.down_button.y() and page.up_button.x() < page.down_button.x()
    assert page.edit_button.y() == page.remove_button.y()
    assert page.add_button.y() < page.connect_button.y() < page.up_button.y() < page.edit_button.y()
    page.close()


class _Pending:
    running = True

    def start(self, name, work):
        self.started = name
        return True

    def take_result(self):
        return None


def test_wlan_seite_liest_erst_statt_kein_wlan(qt):
    from carendmr.digifunk.pages import WifiPage
    from carendmr.digifunk.i18n import tr

    manager, _fake = _netplan_manager()
    page = WifiPage(None, "de", manager, job=_Pending())
    assert page.current_label.text() == tr("wifi.reading", "de")
    texts = [w.text() for w in page.findChildren(type(page.current_label))]
    assert tr("wifi.none", "de") not in texts and tr("wifi.current_none", "de") not in texts
    assert not page.add_button.isEnabled()


def test_wlan_seite_gespeicherte_netze_zuerst_dann_suche(qt):
    from carendmr.digifunk.pages import WifiPage

    manager, fake = _netplan_manager()
    page = WifiPage(None, "de", manager, job=SyncJob())
    scans = [c for c in fake.calls if "IN-USE,SSID,SIGNAL,SECURITY" in c]
    assert scans == []                       # erstes Ergebnis ohne Neusuche
    page.poll()
    assert page.loaded and [b.text().split(" · ")[0] for b in page.list_buttons] == ["1. Minimaus24", "2. Handy"]
    page.poll()                              # Neusuche lief danach
    assert [c for c in fake.calls if "IN-USE,SSID,SIGNAL,SECURITY" in c]
    assert page.add_button.isEnabled()


# ------------------------------------------------------------------ Gruppen
def test_einrichtung_in_gruppen(qt, tmp_path):
    from carendmr.digifunk.pages import SettingsPage
    from carendmr.digifunk.settings import SettingsStore
    from carendmr.digifunk.wifi_profiles import WifiState

    manager, _fake = _netplan_manager()
    web = SimpleNamespace(running=lambda: True, configured=lambda: True,
                          addresses=lambda: ["http://digifunk.local:8090"], error=lambda: "",
                          set_password=None, sync=lambda: True, pair=None)
    page = SettingsPage(None, "de", SettingsStore(tmp_path), section="setup", wifi=manager, web=web,
                        wifi_state=lambda: WifiState(True, "Minimaus24", 70, "Minimaus24"),
                        on_contacts=lambda: None, on_tg_names=lambda: None)
    assert list(page.group_frames) == ["grp.connect", "grp.station", "grp.data", "grp.restart"]
    connect = page.group_frames["grp.connect"]
    assert page.wifi_button.parent() is connect and page.web_pair_button.parent() is connect
    assert page.contacts_button.parent() is page.group_frames["grp.data"]
    assert page.setup_button.parent() is page.group_frames["grp.restart"]
    assert page.group_frames["grp.station"].isHidden()          # ohne Stationen/Standort/Server leer
    assert not connect.isHidden()
    assert page.wifi_button.text() == "WLAN: Minimaus24 …"
    assert page._first_visible() is page.wifi_button
    for key in page.SECTIONS["setup"]:                           # nichts geht verloren
        assert any(key in names for _t, names in page.GROUPS["setup"])


# ------------------------------------------------------------------ Symbole
# Knöpfe, die ihr Symbol im Code selbst bekommen oder als Reiter gezeichnet werden
EXPLICIT = {"ptt", "qso.button", "tg_button", "log.tab_heard", "log.tab_log"}


def test_alle_menueknoepfe_haben_ein_symbol():
    from carendmr.digifunk.i18n import TEXTS
    from carendmr.digifunk.look import key_for

    source = "".join((ROOT / "carendmr" / "digifunk" / f"{name}.py").read_text(encoding="utf-8")
                     for name in ("pages", "dialogs", "window", "menu_services"))
    keys = set(re.findall(r'QPushButton\(\s*tr\("([a-z_.0-9]+)"', source))
    keys |= set(re.findall(r'_button\.setText\(tr\("([a-z_.0-9]+)"', source))
    missing = []
    for key in sorted(keys - EXPLICIT):
        sample = re.sub(r"\{[a-z_]+\}", "X", TEXTS.get(key, {}).get("de", ""))
        if sample and key_for(sample, "de") is None:
            missing.append(sample)
    assert missing == []
    for name in ("wifi", "qr", "station"):
        assert (ROOT / "carendmr" / "digifunk" / "icons" / "ui" / f"{name}.svg").is_file()


# ------------------------------------------------------------------ Update
def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                          env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                               "GIT_COMMITTER_EMAIL": "t@t", "PATH": __import__("os").environ["PATH"],
                               "HOME": str(cwd)}).stdout


def _commit(repo: Path, version: str, extra: dict[str, str] | None = None) -> None:
    (repo / "carendmr").mkdir(exist_ok=True)
    (repo / "carendmr" / "version.py").write_text(f'__version__ = "{version}"\n', encoding="utf-8")
    for name, text in (extra or {}).items():
        (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", version)


@pytest.mark.skipif(shutil.which("git") is None, reason="git fehlt")
def test_update_installiert_auch_digifunk_pakete(tmp_path):
    from carendmr.digifunk.menu_services import digifunk_updater

    upstream = tmp_path / "up"
    upstream.mkdir()
    _git(upstream, "init", "-q", "-b", "main")
    _commit(upstream, "0.2.1.1", {"requirements-box.txt": "a\n", "requirements-digifunk.txt": "-r requirements-box.txt\n"})
    box = tmp_path / "pi"
    _git(tmp_path, "clone", "-q", str(upstream), str(box))
    pip_calls = []

    def runner(args, cwd, timeout):
        if args[0] != "git":
            pip_calls.append(list(args))
            return 0, "Successfully installed segno-1.6.1\n", ""
        proc = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)
        return proc.returncode, proc.stdout, proc.stderr

    updater = digifunk_updater(box, runner=runner, python="py", branch="main")
    assert "aktuell" in updater.install() and pip_calls == []
    _commit(upstream, "0.2.1.2")                       # keine Paketliste geändert – trotzdem prüfen
    text = updater.install()
    assert text.startswith("Update von 0.2.1.1 auf 0.2.1.2 installiert.")
    assert "DigiFunk-Pakete nachinstalliert" in text
    assert pip_calls == [["py", "-m", "pip", "install", "-r", "requirements-digifunk.txt"]]


def test_systempanel_nutzt_digifunk_updater(tmp_path):
    from carendmr.digifunk.menu_services import SystemPanel

    panel = SystemPanel(tmp_path)
    assert type(panel._updater).__name__ == "DigiFunkUpdater"


# ------------------------------------------------------------------ digifunk.local
def test_name_aus_prozesstitel_und_dbus(tmp_path):
    (tmp_path / "self").mkdir()
    (tmp_path / "12").mkdir()
    (tmp_path / "12" / "cmdline").write_bytes(b"/usr/bin/python\0main.py\0")
    (tmp_path / "713").mkdir()
    (tmp_path / "713" / "cmdline").write_bytes(b"avahi-daemon: running [digifunk-2.local]\0")
    assert name_from_proc(tmp_path) == "digifunk-2.local"
    assert name_from_proc(tmp_path / "fehlt") == ""
    assert name_from_dbus(lambda args: (0, "('digifunk.local',)\n", "")) == "digifunk.local"
    assert name_from_dbus(lambda args: (1, "", "kein avahi")) == ""


class FakeAvahi:
    def __init__(self, names, *, deny=False, restart_ok=True):
        self.names = list(names)
        self.calls = []
        self.deny = deny
        self.restart_ok = restart_ok

    def __call__(self, args):
        args = list(args)
        self.calls.append(args)
        if args[0] == "gdbus":
            return 0, f"('{self.names[0]}',)\n", ""
        if args[:1] == ["systemctl"] and self.deny:
            return 1, "", "Failed to restart avahi-daemon.service: Access denied"
        if self.restart_ok and len(self.names) > 1:
            self.names.pop(0)
        return (0, "", "") if self.restart_ok else (1, "", "Fehler")


def _guard(fake, tmp_path, now=None):
    clock = now or [0.0]
    return MdnsGuard(runner=fake, hostname=lambda: "digifunk", proc=tmp_path / "leer",
                     clock=lambda: clock[0], sleep=lambda s: None)


def test_mdns_ok_ohne_neustart(tmp_path):
    fake = FakeAvahi(["digifunk.local"])
    assert _guard(fake, tmp_path).check() == "ok"
    assert all(c[0] == "gdbus" for c in fake.calls)


def test_mdns_konflikt_wird_behoben(tmp_path):
    fake = FakeAvahi(["digifunk-2.local", "digifunk.local"])
    guard = _guard(fake, tmp_path)
    assert guard.check() == "fixed" and guard.name == "digifunk.local"
    assert ["systemctl", "restart", "avahi-daemon"] in fake.calls


def test_mdns_mit_sudo_wenn_abgelehnt(tmp_path):
    fake = FakeAvahi(["digifunk-2.local", "digifunk.local"], deny=True)
    assert _guard(fake, tmp_path).check() == "fixed"
    assert ["sudo", "-n", "systemctl", "restart", "avahi-daemon"] in fake.calls


def test_mdns_zweites_geraet_hoechstens_drei_neustarts(tmp_path):
    fake = FakeAvahi(["digifunk-2.local"])           # bleibt: wirklich ein zweites Gerät
    clock = [0.0]
    guard = _guard(fake, tmp_path, clock)
    results = [guard.check() for _ in range(MAX_RESTARTS + 2)]
    assert results == ["conflict"] * (MAX_RESTARTS + 2)
    restarts = [c for c in fake.calls if "restart" in c]
    assert len(restarts) == MAX_RESTARTS
    clock[0] = 4000.0                                # nach einer Stunde wieder ein Versuch
    guard.check()
    assert len([c for c in fake.calls if "restart" in c]) == MAX_RESTARTS + 1


def test_mdns_ohne_avahi_nichts_tun(tmp_path):
    fake = lambda args: (1, "", "gdbus fehlt")      # noqa: E731
    assert _guard(fake, tmp_path).check() == ""


def test_adressen_mit_gemeldetem_namen():
    from carendmr.digifunk.web import addresses

    assert addresses(8090, "digifunk-2.local")[0] == "http://digifunk-2.local:8090"
    assert addresses(8090)[0].endswith(".local:8090")


def test_fenster_prueft_namen_nach_wlan_wechsel():
    source = (ROOT / "carendmr" / "digifunk" / "window.py").read_text(encoding="utf-8")
    assert "self.mdns_tick(now)" in source and "MDNS_AFTER_SWITCH_SECONDS" in source
    assert "addresses(self.web_server.port, self.mdns.name)" in source
