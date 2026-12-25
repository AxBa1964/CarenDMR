"""0.2.1.418: Autostart-Dienst des DigiFunkPortable."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "packaging"


def test_dienst_startet_portable_und_faehrt_bei_42_herunter():
    unit = (PKG / "carendmr-portable.service").read_text(encoding="utf-8")
    assert "ExecStart=/bin/bash @REPO@/packaging/portable_run.sh" in unit and "Restart=on-failure" in unit
    run = (PKG / "portable_run.sh").read_text(encoding="utf-8")
    assert "main.py --portable" in run and '"$code" -eq 42' in run and "sudo systemctl poweroff" in run
    assert "CARENDMR_BOX_MANAGED=1" in run


def test_einrichtung_nur_poweroff_und_eigener_dienst():
    text = (PKG / "install_portable_service.sh").read_text(encoding="utf-8")
    assert "carendmr-portable.service" in text and "systemctl enable carendmr-portable.service" in text
    assert "NOPASSWD: ${SYSTEMCTL} poweroff" in text
    assert "nmcli connection" not in text and "tailscale" not in text   # nmcli nur in sudoers (0.2.1.423)


def test_box_dienst_unveraendert_und_anleitung():
    box = (PKG / "box_run.sh").read_text(encoding="utf-8")
    assert "--portable" not in box and "--box-keypad" in box
    doc = (ROOT / "docs" / "portable" / "software" / "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    for needle in ("## 8. Autostart", "sudo systemctl stop carendmr-portable",
                   "sudo systemctl start carendmr-portable", "install_portable_service.sh"):
        assert needle in doc


def test_runner_liefert_42_im_verwalteten_modus():
    from carendmr.box.keypad.runner import SHUTDOWN_EXIT_CODE

    assert SHUTDOWN_EXIT_CODE == 42
