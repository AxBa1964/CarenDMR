"""DigiFunk – Gerätebetrieb ohne sichtbaren Desktop (Konzept E11, Weg A1, 0.2.1.254)."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from carendmr.digifunk.autostart import Autostart
from carendmr.digifunk.device_mode import (
    MARKER,
    DeviceMode,
    DeviceModeError,
    autologin_session,
    desktop_dir,
    flag_path,
    icon_entry,
    install_icons,
    session_desktop_entry,
    session_script,
)
from carendmr.digifunk.i18n import tr

ROOT = Path(__file__).resolve().parents[1]


def env_for(tmp_path):
    return {"HOME": str(tmp_path / "home")}


def make_mode(tmp_path, *, installed=True, session="digifunk"):
    environ = env_for(tmp_path)
    (tmp_path / "home").mkdir(exist_ok=True)
    session_file = tmp_path / "digifunk.desktop"
    if installed:
        session_file.write_text(session_desktop_entry(), encoding="utf-8")
    conf = tmp_path / "lightdm.conf"
    conf.write_text(f"[Seat:*]\n#autologin-session=alt\nautologin-user=axel\nautologin-session={session}\n",
                    encoding="utf-8")
    autostart = Autostart(environ=environ, python="/venv/python", root=ROOT, platform="linux")
    return DeviceMode(environ=environ, platform="linux", autostart=autostart,
                      session_file=session_file, lightdm_conf=conf)


# ------------------------------------------------------------- Schalter
def test_autologin_session_ignores_comments():
    text = "#autologin-session=alt\nautologin-user=axel\nautologin-session=rpd-labwc\n"
    assert autologin_session(text) == "rpd-labwc"
    assert autologin_session("# nichts\n") == ""


def test_flag_lives_in_user_config(tmp_path):
    assert flag_path(env_for(tmp_path)) == tmp_path / "home" / ".config" / "digifunk" / "geraetebetrieb"


def test_installed_needs_session_file_and_lightdm(tmp_path):
    assert make_mode(tmp_path).installed()
    (tmp_path / "a").mkdir()
    assert not make_mode(tmp_path / "a", installed=False).installed()
    (tmp_path / "b").mkdir()
    assert not make_mode(tmp_path / "b", session="rpd-labwc").installed()


def test_enable_requires_setup(tmp_path):
    mode = make_mode(tmp_path, session="rpd-labwc")
    with pytest.raises(DeviceModeError) as error:
        mode.enable()
    assert "digifunk_geraetebetrieb.sh" in str(error.value)
    assert not mode.enabled()


def test_enable_switches_autostart_off_and_back(tmp_path):
    mode = make_mode(tmp_path)
    mode.autostart.enable()
    assert mode.set_enabled(True)
    assert mode.flag.is_file() and not mode.autostart.enabled()   # sonst startet DigiFunk nach dem Desktop neu
    assert not mode.set_enabled(False)
    assert mode.autostart.enabled()                                # normaler Desktop: wie bisher


def test_only_on_linux(tmp_path):
    mode = make_mode(tmp_path)
    mode.platform = "win32"
    assert not mode.supported
    with pytest.raises(DeviceModeError):
        mode.enable()


# --------------------------------------------------------------- Sitzung
def test_session_entry_points_to_script():
    text = session_desktop_entry()
    assert "Exec=/usr/local/bin/digifunk-session" in text and "Name=DigiFunk" in text


def test_session_script_falls_back_and_keeps_pi_steps():
    text = session_script(Path("/home/axel/CarenDMR"))
    assert text.startswith("#!/bin/sh\n")
    assert "DIGIFUNK_ROOT='/home/axel/CarenDMR'" in text
    assert 'exec /usr/bin/labwc-pi "$@"' in text            # Notweg: normaler Desktop
    assert ". /usr/bin/setup_env" in text and "WLR_DRM_FORCE_LIBLIFTOFF" in text
    assert 'exec /usr/bin/labwc -m "$@"' in text
    assert '[ "$name" = autostart ] ||' in text            # Systemautostart (Leiste, Desktop) fehlt
    assert "grep kanshi /etc/xdg/labwc/autostart | sh" in text


def test_session_script_quotes_root():
    assert "DIGIFUNK_ROOT='/home/o'\\''neil/CarenDMR'" in session_script(Path("/home/o'neil/CarenDMR"))


def _simulate(tmp_path, flag: bool) -> str:
    """Sitzungsskript mit nachgebauten Systemdateien ausführen; Ausgabe des Ablaufs."""
    sim = tmp_path / "sim"
    (sim / "etc/labwc").mkdir(parents=True)
    (sim / "bin").mkdir()
    (sim / "root/packaging").mkdir(parents=True)
    (sim / "root/.venv/bin").mkdir(parents=True)
    (sim / "home/.config/digifunk").mkdir(parents=True)
    (sim / "run").mkdir()
    out = sim / "out"
    (sim / "etc/labwc/autostart").write_text(
        "/usr/bin/lwrespawn /usr/bin/wf-panel-pi &\necho kanshi-lief >> \"$OUT\"\n", encoding="utf-8")
    (sim / "etc/labwc/rc.xml").write_text("<rc/>", encoding="utf-8")
    (sim / "bin/labwc").write_text(
        "#!/bin/sh\necho \"labwc $*\" >> \"$OUT\"\nls \"$XDG_CONFIG_DIRS/labwc\" >> \"$OUT\"\n"
        "sh \"$XDG_CONFIG_DIRS/labwc/autostart\"\nsleep 0.3\n", encoding="utf-8")
    (sim / "bin/labwc-pi").write_text("#!/bin/sh\necho PI-SITZUNG >> \"$OUT\"\n", encoding="utf-8")
    (sim / "root/packaging/digifunk_kiosk.sh").write_text(
        "echo \"KIOSK XDG_CONFIG_DIRS=${XDG_CONFIG_DIRS-unset}\" >> \"$OUT\"\n", encoding="utf-8")
    (sim / "root/.venv/bin/python").write_text("", encoding="utf-8")
    for name in ("bin/labwc", "bin/labwc-pi", "root/.venv/bin/python"):
        (sim / name).chmod(0o755)
    if flag:
        (sim / "home/.config/digifunk/geraetebetrieb").write_text("ein\n", encoding="utf-8")
    text = session_script(sim / "root")
    text = (text.replace("/etc/xdg/labwc", str(sim / "etc/labwc"))
                .replace("/usr/bin/labwc-pi", str(sim / "bin/labwc-pi"))
                .replace("/usr/bin/labwc ", f"{sim / 'bin/labwc'} ")
                .replace("[ ! -x /usr/bin/labwc ]", f"[ ! -x {sim / 'bin/labwc'} ]")
                .replace("/usr/bin/setup_env", str(sim / "fehlt")))
    script = sim / "session.sh"
    script.write_text(text, encoding="utf-8")
    env = {**os.environ, "HOME": str(sim / "home"), "XDG_RUNTIME_DIR": str(sim / "run"),
           "XDG_CONFIG_DIRS": "/etc/xdg", "OUT": str(out)}
    env.pop("XDG_CONFIG_HOME", None)
    subprocess.run(["sh", str(script)], env=env, check=True, timeout=20)
    time.sleep(0.5)                   # Hintergrundstart des Kiosk-Skripts abwarten
    return out.read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("sh") is None or os.name == "nt", reason="braucht sh (Linux)")
def test_simulated_session_without_flag_starts_pi_desktop(tmp_path):
    assert _simulate(tmp_path, flag=False).strip() == "PI-SITZUNG"


@pytest.mark.skipif(shutil.which("sh") is None or os.name == "nt", reason="braucht sh (Linux)")
def test_simulated_session_with_flag_starts_only_digifunk(tmp_path):
    out = _simulate(tmp_path, flag=True)
    assert "labwc -m" in out and "PI-SITZUNG" not in out
    assert "rc.xml" in out and "autostart" in out
    assert "kanshi-lief" in out                                   # Bildschirm-Einstellung wie im System
    assert "KIOSK XDG_CONFIG_DIRS=/etc/xdg" in out                # Umgebung für Programme wiederhergestellt


def test_kiosk_script_starts_desktop_after_digifunk():
    text = (ROOT / "packaging" / "digifunk_kiosk.sh").read_text(encoding="utf-8")
    run = text.index("main.py\" --digifunk")
    desktop = text.index("grep -v kanshi /etc/xdg/labwc/autostart | sh")
    assert run < desktop                                          # erst DigiFunk, danach immer der Desktop
    assert "set -e" not in text                                   # Absturz darf den Desktop nicht verhindern


def test_setup_script_commands():
    text = (ROOT / "packaging" / "digifunk_geraetebetrieb.sh").read_text(encoding="utf-8")
    for word in ("einrichten)", "entfernen)", "status)", "lightdm.conf.digifunk-vorher",
                 "autologin-session", "install_icons", "Bitte NICHT mit sudo"):
        assert word in text
    assert os.access(ROOT / "packaging" / "digifunk_geraetebetrieb.sh", os.X_OK) or os.name == "nt"


def test_setup_script_shell_syntax():
    if shutil.which("bash") is None or os.name == "nt":
        pytest.skip("braucht bash")
    for name in ("digifunk_geraetebetrieb.sh", "digifunk_kiosk.sh"):
        subprocess.run(["bash", "-n", str(ROOT / "packaging" / name)], check=True)


# ---------------------------------------------------------- Desktop-Symbol
def test_desktop_dir_from_user_dirs(tmp_path):
    home = tmp_path / "home"
    (home / ".config").mkdir(parents=True)
    env = env_for(tmp_path)
    assert desktop_dir(env) == home / "Desktop"
    (home / ".config/user-dirs.dirs").write_text('XDG_DESKTOP_DIR="$HOME/Schreibtisch"\n', encoding="utf-8")
    assert desktop_dir(env) == home / "Schreibtisch"


def test_install_icons_desktop_and_menu(tmp_path):
    env = env_for(tmp_path)
    written = install_icons(environ=env, python="/venv/python", root=Path("/home/axel/CarenDMR"))
    home = tmp_path / "home"
    assert written == [home / "Desktop/digifunk.desktop", home / ".local/share/applications/digifunk.desktop"]
    text = written[0].read_text(encoding="utf-8")
    assert '"/home/axel/CarenDMR/main.py" --digifunk' in text and MARKER in text
    assert "icons/digifunk.svg" in text
    assert os.access(written[0], os.X_OK) or os.name == "nt"


def test_install_icons_keeps_foreign_file(tmp_path):
    env = env_for(tmp_path)
    foreign = tmp_path / "home/Desktop/digifunk.desktop"
    foreign.parent.mkdir(parents=True)
    foreign.write_text("[Desktop Entry]\nName=Fremd\n", encoding="utf-8")
    written = install_icons(environ=env, python="/p", root=Path("/r"))
    assert foreign not in written and "Fremd" in foreign.read_text(encoding="utf-8")


def test_icon_file_exists():
    assert (ROOT / "carendmr/digifunk/icons/digifunk.svg").is_file()
    assert "Icon=" in icon_entry("/p", ROOT)


def test_install_script_creates_icon():
    text = (ROOT / "packaging" / "install_digifunk.sh").read_text(encoding="utf-8")
    assert "install_icons" in text and "digifunk_geraetebetrieb.sh einrichten" in text


# ------------------------------------------------------------ Oberfläche
def test_texts():
    for key in ("device.on", "device.off", "device.unsupported", "device.now_on", "device.now_off",
                "device.off_by_autostart"):
        assert tr(key, "de") and tr(key, "en")


@pytest.fixture()
def qt():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets")
    return widgets.QApplication.instance() or widgets.QApplication([])


class FakeSystemPanel:
    update_info = None

    def take_result(self):
        return None

    @property
    def job(self):
        class Job:
            running = False
            name = ""
        return Job()


def make_page(tmp_path, mode):
    from carendmr.digifunk.pages import SystemPage

    return SystemPage(None, "de", FakeSystemPanel(), version="0", autostart=mode.autostart, device_mode=mode)


def test_system_page_toggles_device_mode(qt, tmp_path):
    mode = make_mode(tmp_path)
    mode.autostart.enable()
    page = make_page(tmp_path, mode)
    assert page.device_button.text() == tr("device.off", "de")
    page.toggle_device_mode()
    assert mode.enabled() and not mode.autostart.enabled()
    assert page.device_button.isChecked() and page.message_label.text() == tr("device.now_on", "de")
    assert page.autostart_button.text() == tr("autostart.off", "de")
    page.toggle_autostart()                                       # Autostart an → Gerätebetrieb aus
    assert mode.autostart.enabled() and not mode.enabled()
    assert page.message_label.text() == tr("device.off_by_autostart", "de")
    page.close()


def test_system_page_reports_missing_setup(qt, tmp_path):
    mode = make_mode(tmp_path, session="rpd-labwc")
    page = make_page(tmp_path, mode)
    page.toggle_device_mode()
    assert not mode.enabled() and "digifunk_geraetebetrieb.sh" in page.message_label.text()
    page.close()
