"""0.2.1.442: Portable – Mikrofonklang, Empfangsklang hinter der AGC, Rauschfilter ohne Aussetzer, QSO-Maske."""

from __future__ import annotations

import io
import json
from types import SimpleNamespace

import numpy as np
import pytest

from carendmr.audio.tuner import TxAudioTunerSettings, preset
from carendmr.box.display.status import DisplayStatus, Speaker
from carendmr.digifunk import tx_noise
from carendmr.portable import audio_levels as al
from carendmr.portable import pages, qso as Q, render
from carendmr.portable.rx_boost import RxBoost, install_rx_boost
from carendmr.portable.settings import MIC_ROWS, MicSettings, PortableSettings
from carendmr.portable.ui import PortableUi


def _now(job):
    job()


# ------------------------------------------------------------------ Empfangsklang
def test_tiefen_hoehen_bis_12_db_mit_minus_plus(tmp_path):
    extras = al.SoundExtras(tmp_path)
    for _ in range(6):
        extras.step_tone("bass", +1)
    assert extras.bass == 12
    extras.step_tone("treble", -1)
    assert extras.treble == -3
    again = al.SoundExtras(tmp_path)
    assert (again.bass, again.treble) == (12, -3)
    (tmp_path / "config" / "portable.local.json").write_text('{"rx_bass_db": 5}', encoding="utf-8")
    assert al.SoundExtras(tmp_path).bass == 0                       # kein 3-dB-Raster = 0
    assert al.BASS_HZ == 500.0 and al.TREBLE_HZ == 2500.0


def _mixer(agc: bool):
    return SimpleNamespace(_process_rx=lambda v: v, _out_rate=8000, _rx_agc_enabled=lambda: agc,
                           _agc_gain=1.0, _rx_volume=lambda: 2.0, _rx_level_callback=None)


def _tone(freq, rate=8000, n=8000):
    return (np.sin(2 * np.pi * freq * np.arange(n) / rate) * 2000).astype(np.float32)


def test_tiefen_wirken_auch_mit_agc(tmp_path):
    pytest.importorskip("scipy")
    rms = {}
    for bass in (0, 12):
        extras = al.SoundExtras(tmp_path)
        extras.bass = bass
        mixer = _mixer(True)
        install_rx_boost(mixer, RxBoost(tmp_path, 0), extras)
        out = None
        for _ in range(30):                                           # AGC einschwingen lassen
            out = mixer._process_rx(_tone(200))
        rms[bass] = float(np.sqrt(np.mean(out[-4000:] ** 2)))
    assert rms[12] > rms[0] * 2.0                                     # +12 dB bleibt hörbar


# ------------------------------------------------------------------ Mikrofonklang
class _Audio:
    def __init__(self):
        self.tx_input_gain_db = 26.0
        self.tx_input_gain_factor = 20.0
        self.tx_audio_tuner_settings = TxAudioTunerSettings()
        self.saved = 0

    def set_tx_audio_tuner_settings(self, value):
        self.tx_audio_tuner_settings = value

    def set_agc_enabled(self, value):
        pass

    def save_settings(self):
        self.saved += 1


def _settings():
    audio = _Audio()
    op = SimpleNamespace(agc_enabled=True, _core=SimpleNamespace(audio_send_service=audio))
    return PortableSettings(SimpleNamespace(operation=op, volume_level=(10, 20))), audio


def test_klangprofil_und_baender():
    settings, audio = _settings()
    assert [key for key, _l, _k in MIC_ROWS][:5] == ["mic", "txprof", "txlow", "txpres", "txhigh"]
    values = dict((k, t) for k, t, _ in settings.mic_values())
    assert values["txprof"] == "Neutral" and values["txlow"] == "0 dB"
    settings.change("txprof")
    settings.change("txprof")
    assert audio.tx_audio_tuner_settings == preset("Warm") and audio.saved == 2
    settings.change("txhigh", -1)
    tuner = audio.tx_audio_tuner_settings
    assert tuner.profile == "Eigene" and tuner.high_db == -4.0 and tuner.low_db == 2.0
    for _ in range(10):
        settings.change("txlow", +1)
    assert audio.tx_audio_tuner_settings.low_db == 12.0
    values = dict((k, t) for k, t, _ in MicSettings(settings).values())
    assert values["txlow"] == "+12 dB" and values["txprof"] == "Eigene"
    settings.change("txprof")                                         # Eigene → wieder Neutral
    assert audio.tx_audio_tuner_settings.profile == "Neutral"


def test_mikrofonseite_passt():
    settings, _audio = _settings()
    ui = PortableUi(SimpleNamespace(operation=None), lambda *a: None, run=_now, settings=settings,
                    mic=MicSettings(settings))
    ui._open(pages.MIC)
    for op in pages.page_layout(ui.view(), "12:00"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")


# ------------------------------------------------------------------ Rauschfilter
class _Frame:
    def __init__(self, data):
        self.data = bytearray(data)


class _Processor:
    """Halbiert alles unter 0,05 (wie eine Rauschunterdrückung, die leise Teile wegnimmt)."""

    def __init__(self):
        self.peaks = []

    def process_stream(self, frame):
        values = np.frombuffer(bytes(frame.data), dtype="<i2").astype(np.float32) / 32768.0
        self.peaks.append(float(np.max(np.abs(values))))
        values = np.where(np.abs(values) < 0.05, values * 0.0, values)
        frame.data[:] = (values * 32767).astype("<i2").tobytes()


def _filter(**kwargs):
    processor = _Processor()
    flt = tx_noise.TxNoiseFilter(lambda: True, factory=lambda: tx_noise.NoiseSuppressor(processor, _Frame),
                                 **kwargs)
    return flt, processor


def test_filter_sieht_verstaerktes_signal():
    quiet = np.full(1600, 0.01, dtype=np.float32)                     # leises Handmikro (+26 dB danach)
    for gain, expect_kept in ((None, False), (lambda: 20.0, True)):
        flt, processor = _filter(gain=gain)
        got = []
        cb = flt.wrap(got.append, tx_noise.RATE)
        for _ in range(5):
            cb(quiet)
        out = np.concatenate(got[2:])
        kept = float(np.max(np.abs(out))) > 0.005
        assert kept is expect_kept
        if gain is not None:
            assert max(processor.peaks) == pytest.approx(0.2, abs=0.01)
            assert float(np.max(np.abs(out))) == pytest.approx(0.01, abs=0.002)   # danach wieder geteilt


def test_filter_zu_langsam_geht_ungefiltert_weiter():
    ticks = iter(range(0, 10_000))
    flt, processor = _filter(max_load=0.5, clock=lambda: next(ticks) * 1.0)   # jede Messung 1 s
    got = []
    cb = flt.wrap(got.append, tx_noise.RATE)
    block = np.full(1600, 0.3, dtype=np.float32)
    for _ in range(10):
        cb(block)
    assert flt.overloaded and not flt.active
    frames = len(processor.peaks)
    cb(block)
    assert len(processor.peaks) == frames and got[-1].size == 1600   # Rest ungefiltert durchgereicht


def test_ohne_neue_parameter_wie_bisher():
    flt, processor = _filter()
    got = []
    cb = flt.wrap(got.append, tx_noise.RATE)
    for _ in range(3):
        cb(np.full(1600, 0.3, dtype=np.float32))
    assert not flt.overloaded and processor.peaks and max(processor.peaks) == pytest.approx(0.3, abs=0.01)


def test_portable_filter_ohne_tiefenschnitt(monkeypatch, tmp_path):
    made = {}

    class FakeFilter:
        def __init__(self, enabled, factory=None, **kwargs):
            made.update(kwargs)
            made["factory"] = factory

        def install(self, audio):
            return True

    monkeypatch.setattr(tx_noise, "available", lambda: True)
    monkeypatch.setattr(tx_noise, "TxNoiseFilter", FakeFilter)
    captured = {}
    monkeypatch.setattr(tx_noise, "NoiseSuppressor", lambda **kw: captured.update(kw))
    audio = SimpleNamespace(tx_input_gain_factor=20.0)
    assert al.install_tx_noise(SimpleNamespace(_core=SimpleNamespace(audio_send_service=audio)),
                               al.SoundExtras(tmp_path))
    assert made["gain"]() == 20.0 and made["max_load"] == al.TX_NOISE_MAX_LOAD
    made["factory"]()
    assert captured == {"high_pass": False}


# ------------------------------------------------------------------ QSO-Maske
class _Info:
    history = None

    def __init__(self, configured=True):
        self._configured = configured

    def qrz_configured(self):
        return self._configured

    def profile(self, call):
        return SimpleNamespace(display_name="Hans Muster", city="Hannover", country="Germany",
                               grid="JO42UJ", image_url="https://example.invalid/x.jpg")

    def facts(self, call, source_id):
        return SimpleNamespace(distance_km=182.4, bearing=40.0, worked_at="", hint="")

    def photo(self, call):
        from PIL import Image

        buffer = io.BytesIO()
        Image.new("RGB", (400, 500), (180, 120, 90)).save(buffer, "JPEG")
        return buffer.getvalue()

    def forget_worked(self):
        self.forgot = True


def _call():
    contact = SimpleNamespace(callsign="dl1abc", display_name="Hans", city="Hannover", country="Germany")
    return SimpleNamespace(source_id=2621234, talkgroup=262, contact=contact)


def test_partner_aus_empfang():
    partner = Q.partner_from_call(_call())
    assert partner.callsign == "DL1ABC" and partner.source_id == 2621234 and partner.talkgroup == 262
    assert Q.partner_from_call(None) is None


def test_qso_knopf_im_gruenen_band():
    status = DisplayStatus(talkgroup=262, ready=True, clock="18:05",
                           speaker=Speaker(callsign="DL1ABC", name="Hans", city="Hannover"))
    ops = render.layout(status)
    assert "QSO" in [op.text for op in ops if hasattr(op, "text")]
    q = render.QSO_ZONE
    assert q.x + q.w <= 480 - render.PAD and render.BAND_Y <= q.y and q.y + q.h <= render.BAND_Y + render.BAND_H
    idle = render.layout(DisplayStatus(talkgroup=262, ready=True, clock="18:05"))
    assert "QSO" not in [op.text for op in idle if hasattr(op, "text")]


def test_qso_maske_oeffnen_anzeigen_beenden(tmp_path):
    info = _Info()
    qso = Q.PortableQso(tmp_path, info=info)
    actions = SimpleNamespace(operation=SimpleNamespace(current_call=_call))
    ui = PortableUi(actions, lambda *a: None, run=_now, clock=lambda: 0.0, qso=qso)
    q = render.QSO_ZONE
    ui.press(q.x + 10, q.y + 10)
    assert ui.page == pages.QSO
    view = ui.view()
    lines = dict(view.lines)
    assert lines["Name"] == "Hans Muster" and lines["Entfernung"] == "182 km NO" and lines["Gearbeitet"] == "nein"
    assert view.photo == "DL1ABC" and Q.thumbnail("DL1ABC").size == (120, 150)
    image = render.render_image((DisplayStatus(clock="18:05"), view))
    x, y, w, h = pages.QSO_PHOTO
    assert image.getpixel((x + w // 2, y + h // 2))[0] > 150             # Bild eingesetzt
    for op in pages.page_layout(view, "18:05"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")
    box = dict(pages.page_zones(view))[pages.QSO_END_ACTION]
    ui.press(box.x + 5, box.y + 5)
    assert ui.page == pages.MAIN and qso.partner is None


def test_qso_ohne_qrz_zugang(tmp_path):
    qso = Q.PortableQso(tmp_path, info=_Info(configured=False))
    qso.start(Q.QsoPartner("DL2XYZ", 2622222, "Petra", "Bonn"))
    assert qso.photo_key() == "off"
    lines = dict(qso.lines())
    assert lines["Name"] == "Petra" and lines["Entfernung"] == "QRZ-Zugang fehlt"


def test_kein_empfang_kein_qso(tmp_path):
    qso = Q.PortableQso(tmp_path, info=_Info())
    ui = PortableUi(SimpleNamespace(operation=SimpleNamespace(current_call=lambda: None)), lambda *a: None,
                    run=_now, clock=lambda: 0.0, qso=qso)
    assert ui.start_qso() is False and ui.page == pages.MAIN


def test_anleitung():
    from pathlib import Path

    doc = (Path(__file__).resolve().parents[1] / "docs" / "portable" / "software" /
           "PORTABLE_EINRICHTUNG.md").read_text(encoding="utf-8")
    assert "0.2.1.442" in doc and "qrz.local.json" in doc and "Klangprofil" in doc
