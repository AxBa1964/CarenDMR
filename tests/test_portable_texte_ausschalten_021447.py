"""0.2.1.447: Portable – Texte passen in Knöpfe (alle Seiten), Zeichen zum Ausschalten."""

from __future__ import annotations

import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

from carendmr.box.display.status import DisplayStatus, Speaker
from carendmr.portable import farewell, pages, qso as Q, render
from carendmr.portable.render import Box, Text, fit_texts, text_room, text_width
from carendmr.portable.ui import PortableUi

import test_portable_aufnahme_ysf_tasten_021445 as T

ROOT = Path(__file__).resolve().parents[1]


def _overflow(ops) -> list[str]:
    bad, boxes = [], []
    for op in ops:
        if isinstance(op, Box):
            boxes.append(op)
        elif isinstance(op, Text) and op.text:
            if text_width(op.text, op.size, op.bold) > text_room(op, boxes) + 0.5:
                bad.append(f"{op.text!r} ({op.size} pt)")
    return bad


# ------------------------------------------------------------------ Texte
def test_zu_langer_text_wird_kleiner_und_notfalls_gekuerzt():
    breit = Box(10, 10, 200, 50, (0, 0, 200))
    ops = fit_texts([breit, Text(110, 35, "Ins Logbuch + QRZ", 24, (255, 255, 255), True, "mm")])
    assert ops[1].size < 24 and ops[1].text == "Ins Logbuch + QRZ" and not _overflow(ops)
    knopf = Box(10, 10, 150, 50, (0, 0, 200))
    ops = fit_texts([knopf, Text(85, 35, "Sehr langer Text, der nie passt " * 3, 24, (255,) * 3, True, "mm")])
    assert ops[1].size == 14 and ops[1].text.endswith("..") and not _overflow(ops)
    kurz = Text(85, 35, "OK", 24, (255,) * 3, True, "mm")
    assert fit_texts([knopf, kurz])[1] is kurz                       # passt = unverändert


class _QrzKey:
    pass


def _qso_ui(tmp_path):
    rec, _t = T._recording(tmp_path)
    qso = Q.PortableQso(tmp_path, info=T._Info())
    contact = SimpleNamespace(callsign="ve6mos", display_name="Shaun E Morgan", city="Calgary, Alberta",
                              country="Canada")
    actions = T._actions()
    actions.operation.current_call = lambda: SimpleNamespace(source_id=3021111, talkgroup=91, contact=contact)
    stations = SimpleNamespace(qrz_enabled=True, qrz_key_set=lambda: True, message="")
    ui = PortableUi(actions, lambda *a: None, run=lambda j: j(), clock=lambda: 0.0, qso=qso, recording=rec)
    return ui, rec


def test_qso_maske_wie_auf_axels_foto(tmp_path):
    ui, rec = _qso_ui(tmp_path)
    assert ui.start_qso()
    ui._do(pages.REC_ACTION)
    rec.started_at = -3600 * 2.5                                      # lange Aufnahme: „REC 150:00“
    view = ui.view()
    labels = [b[1] for b in view.buttons]
    assert "Stopp REC" in labels and "QSO beenden" in labels
    ops = pages.page_layout(view, "19:58")
    assert _overflow(ops) == []
    texts = [op.text for op in ops if isinstance(op, Text)]
    assert "QSO beenden" in texts                                   # verkleinert, nicht gekürzt


def test_kein_text_laeuft_raus_auf_allen_seiten(tmp_path):
    ui, rec = _qso_ui(tmp_path)
    rec.start()
    seen = 0
    for name in dir(pages):
        value = getattr(pages, name)
        if not name.isupper() or not isinstance(value, str) or ":" in value or len(value) > 14:
            continue
        try:
            ui._open(value)
            view = ui.view()
            ops = pages.page_layout(view, "19:58")
        except Exception:
            continue
        seen += 1
        assert _overflow(ops) == [], value
    assert seen >= 25
    status = DisplayStatus(talkgroup=26232323, talkgroup_name="Ein sehr langer Talkgroup-Name Deutschland",
                           ready=True, clock="19:58", network="YSF",
                           speaker=Speaker(callsign="DL1ABCDEF", name="Maximilian Mustermann-Langname",
                                           city="Garmisch-Partenkirchen"))
    ops = render.layout(status, internet="offline", rec="240:00", friend="Funkfreund DL9XYZ auf TG 26232323")
    assert _overflow(ops) == []


# ------------------------------------------------------------------ Ausschalten
class _Fb:
    width, height, device = 480, 320, Path("/dev/fb0")

    def encode(self, image):
        return image.convert("RGB").tobytes()


def test_zeichen_zum_ausschalten_wird_vorbereitet(tmp_path):
    assert farewell.prepare(tmp_path, _Fb(), 270)
    folder = tmp_path / "config" / "ausschalten"
    assert (folder / "geraet").read_text().strip() == "/dev/fb0"
    data = (folder / "bild.fb").read_bytes()
    assert len(data) == 480 * 320 * 3
    assert data[0:3] == bytes(render.GREEN)                         # ganz grün
    with wave.open(str(folder / "ton.wav"), "rb") as handle:
        seconds = handle.getnframes() / handle.getframerate()
        assert handle.getnchannels() == 2 and 0.35 < seconds < 0.5
    stamp = (folder / "bild.fb").stat().st_mtime_ns
    farewell.prepare(tmp_path, _Fb(), 270)
    assert (folder / "bild.fb").stat().st_mtime_ns == stamp         # unverändert = nicht neu schreiben


def test_meldungen_beim_ausschalten():
    from carendmr.portable.hardware import SHUTDOWN_MESSAGE

    assert "Strom ziehen" not in SHUTDOWN_MESSAGE and "Doppelton" in SHUTDOWN_MESSAGE
    title, hints = pages.NOTICES["shutdown"]
    assert "Doppelton" in " ".join(hints) and "grüne Lampe" not in " ".join(hints)
    assert pages.NOTICES["off"][0] == "Jetzt ausschalten"
    ops = pages.notice_layout("off")
    assert ops[0].color == render.GREEN and _overflow(fit_texts(ops)) == []


def test_box_bleibt_beim_alten_text():
    from carendmr.box.hardware import PI_HARDWARE

    assert PI_HARDWARE.shutdown_message is None
    runner = (ROOT / "carendmr" / "box" / "keypad" / "runner.py").read_text(encoding="utf-8")
    assert "Nach dem Ton können Sie" in runner and "hw.shutdown_message" in runner


def test_skripte_ausschalten():
    hook = (ROOT / "packaging" / "portable_ausschalten.sh").read_text(encoding="utf-8")
    assert "konsole)" in hook and "poweroff|halt)" in hook and "vtconsole" in hook
    assert "plughw:CARD=Device" in hook and "python" not in hook.lower().split("kein python")[0]
    run = (ROOT / "packaging" / "portable_run.sh").read_text(encoding="utf-8")
    assert run.index("carendmr-portable.shutdown konsole") < run.index("sudo systemctl poweroff")
    install = (ROOT / "packaging" / "install_portable_service.sh").read_text(encoding="utf-8")
    assert "/usr/lib/systemd/system-shutdown/carendmr-portable.shutdown" in install
    assert "${HOOK} konsole" in install
    assert "config/ausschalten/" in (ROOT / ".gitignore").read_text(encoding="utf-8")


def test_anleitung():
    doc = (ROOT / "docs" / "portable" / "software" / "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    assert "0.2.1.447" in doc and "Jetzt ausschalten" in doc
