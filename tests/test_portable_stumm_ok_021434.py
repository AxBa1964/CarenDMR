"""0.2.1.434: DigiFunkPortable – Stumm-Feld auf der Funkseite, OK zweimal = Funkseite."""
from types import SimpleNamespace

from carendmr.box.display.status import DisplayStatus
from carendmr.portable import pages, render
from carendmr.portable.pages import FAVS, KEYBOARD, MAIN, MENU, SETTINGS, SOUND
from carendmr.portable.render import ENTRY_KEY, HEARD_KEY, MUTE_KEY, Icon, zones
from carendmr.portable.ui import DOUBLE_OK_SECONDS, PortableUi


class _Actions:
    def __init__(self):
        self.muted = False
        self.calls = []
        self.operation = SimpleNamespace(talkgroup=262, recent_heard=lambda n=5: [])

    def _favorites(self):
        return [SimpleNamespace(talkgroup=91, name="Welt", call_type="group")]

    def toggle_receive_mute(self):
        self.muted = not self.muted
        self.calls.append("toggle")

    def clear_receive_mute(self):
        was, self.muted = self.muted, False
        return was

    def select_browsed(self):
        self.calls.append(("select", self._browse_index))

    def tg_entry_finish(self, digits):
        self.calls.append(("entry", digits))


def _ui(clock):
    actions, fed = _Actions(), []
    ui = PortableUi(actions, lambda *a: fed.append(a), clock=lambda: clock[0], run=lambda job: job())
    return ui, actions, fed


def test_stumm_feld_in_der_mitte_und_alles_passt():
    zone = dict(zones())
    entry, mute, heard = zone[ENTRY_KEY], zone[MUTE_KEY], zone[HEARD_KEY]
    assert entry.x + entry.w < mute.x and mute.x + mute.w < heard.x and heard.x + heard.w <= 480 - 6
    assert mute.w == 60 and abs((mute.x + mute.w / 2) - 240) <= 2
    for muted in (False, True):
        ops = render.layout(DisplayStatus(muted=muted))
        icon = next(op for op in ops if isinstance(op, Icon))
        assert icon.crossed is muted
        box = next(op for op in ops if hasattr(op, "w") and op.x == mute.x and op.y == mute.y)
        assert (box.color == render.RED) is muted
        image = render.render_image(DisplayStatus(muted=muted))
        assert image.size == (480, 320)
        assert (image.getpixel((mute.x + 3, mute.y + 3)) == render.RED) is muted


def test_tippen_schaltet_nur_empfang_ohne_controller():
    clock = [0.0]
    ui, actions, fed = _ui(clock)
    box = dict(zones())[MUTE_KEY]
    ui.press(box.x + 5, box.y + 5)
    ui.release()
    assert actions.muted and fed == []                  # kein POWER (3 s halten = aus) an den Controller
    ui.press(box.x + 5, box.y + 5)
    assert not actions.muted


def test_tg_wechsel_ueber_seiten_hebt_stumm_auf():
    clock = [0.0]
    ui, actions, _ = _ui(clock)
    actions.muted = True
    ui._open(FAVS)
    ui._choose(0)
    assert not actions.muted and actions.calls[-1] == ("select", 0)
    actions.muted = True
    ui._open(pages.ENTRY)
    ui.digits = "2623"
    ui._do("ok")
    assert not actions.muted and actions.calls[-1] == ("entry", "2623")


def test_ok_zweimal_direkt_auf_funkseite():
    clock = [0.0]
    ui, *_ = _ui(clock)
    ui._open(SOUND)
    ui.key("menu", True)                               # einmal: eine Ebene zurück (sofort)
    assert ui.page == MENU
    clock[0] = 0.3
    ui.key("menu", True)                               # zweites Mal schnell: Funkseite
    assert ui.page == MAIN
    ui._open(SETTINGS)
    clock[0] = 5.0
    ui.key("menu", True)
    clock[0] = 6.0                                     # zu langsam: normal eine Ebene zurück
    ui.key("menu", True)
    assert ui.page == MAIN                             # Einstellungen → Menü → Funkseite


def test_ok_einmal_auf_funkseite_oeffnet_menue_doppelt_bleibt_funkseite():
    clock = [0.0]
    ui, *_ = _ui(clock)
    ui.key("menu", True)
    assert ui.page == MENU
    clock[0] = DOUBLE_OK_SECONDS / 2
    ui.key("menu", True)
    assert ui.page == MAIN


def test_ok_doppelt_nicht_nach_kennwort():
    clock = [0.0]
    ui, *_ = _ui(clock)
    ui._open(KEYBOARD)
    ui.kb_text = "geheim123"
    ui.key("menu", True)
    page = ui.page
    clock[0] = 0.2
    ui.key("menu", True)
    assert ui.page != MAIN or page == MAIN


# ---------------------------------------------------------------- Empfang extra, Version oben
import numpy as np  # noqa: E402

from carendmr.box.audio_output import BoxMixerOutput  # noqa: E402
from carendmr.portable.rx_boost import RxBoost, install_rx_boost, load_rx_extra_db  # noqa: E402
from carendmr.portable.settings import PortableSettings  # noqa: E402


def _mixer(agc=False, volume=4.0):
    mixer = BoxMixerOutput.__new__(BoxMixerOutput)
    mixer._agc_gain = 1.0
    mixer._out_rate = 48000
    mixer._rx_agc_enabled = lambda: agc
    mixer._rx_volume = lambda: volume
    mixer._rx_level_callback = None
    return mixer


def _speech(rate=48000, seconds=0.5, amp=4000.0):
    t = np.arange(int(rate * seconds)) / rate
    return (amp * np.sin(2 * np.pi * 1000 * t) + amp * np.sin(2 * np.pi * 80 * t)).astype(np.float32)


def _rms(x):
    return float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)))


def test_empfang_extra_stufen_und_speichern(tmp_path):
    boost = RxBoost(tmp_path, load_rx_extra_db(tmp_path))
    assert boost.db == 3 and boost.label() == "+3 dB"
    assert boost.cycle() == 6 and load_rx_extra_db(tmp_path) == 6
    assert boost.cycle() == 0 and boost.label() == "Aus"
    assert RxBoost(tmp_path, load_rx_extra_db(tmp_path)).db == 0


def test_empfang_extra_lauter_ohne_ueberlauf_und_ohne_tiefen(tmp_path):
    from scipy.signal import welch

    base, boosted = _mixer(), _mixer()
    boost = RxBoost(tmp_path, 6)
    install_rx_boost(boosted, boost)
    signal = _speech(amp=1500.0)
    plain = BoxMixerOutput._process_rx(base, signal.copy())
    out = boosted._process_rx(signal.copy())
    f, p_plain = welch(plain, 48000, nperseg=4096)
    _f, p_out = welch(out, 48000, nperseg=4096)
    k1000, k80 = int(np.argmin(abs(f - 1000))), int(np.argmin(abs(f - 80)))
    assert p_out[k1000] / p_plain[k1000] > 3.0                    # +6 dB bei 1 kHz (Leistung ×4)
    assert p_out[k80] < p_plain[k80]                              # Bässe gedämpft
    assert float(np.max(np.abs(out))) <= 32767 * 0.98 + 1        # weicher Begrenzer greift
    boost.db = 0
    zero = boosted._process_rx(signal.copy())
    assert np.allclose(zero, BoxMixerOutput._process_rx(_mixer(), signal.copy()))   # 0 dB = Box


def test_empfang_extra_auch_mit_agc(tmp_path):
    a, b = _mixer(agc=True), _mixer(agc=True)
    install_rx_boost(b, RxBoost(tmp_path, 6))
    signal = _speech(amp=600.0)
    for _ in range(40):                                           # AGC einschwingen lassen
        plain = BoxMixerOutput._process_rx(a, signal[:960].copy())
        out = b._process_rx(signal[:960].copy())
    assert _rms(out) > _rms(plain) * 1.4


def test_klang_hat_empfang_extra_und_passt(tmp_path):
    class _A:
        operation = SimpleNamespace(agc_enabled=True)
        volume_level = (10, 10)

    boost = RxBoost(tmp_path, 3)
    settings = PortableSettings(_A(), rx_boost=boost)
    values = {k: v for k, v, _ in settings.values()}
    assert values["rxextra"] == "+3 dB"
    settings.change("rxextra")
    assert boost.db == 6
    view = pages.UiView(SOUND, settings=settings.values())
    for op in pages.page_layout(view, "12:00"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
        if hasattr(op, "text"):
            op.text.encode("latin-1")
    boxes = [box for _a, box in pages.page_zones(view)[1:]]
    assert all(b.h >= 32 for b in boxes)
    for i, x in enumerate(boxes):
        for y in boxes[i + 1:]:
            assert x.x + x.w <= y.x or y.x + y.w <= x.x or x.y + x.h <= y.y or y.y + y.h <= x.y


def test_version_klein_in_der_kopfzeile():
    from carendmr.version import __version__

    short = render.short_version()
    assert short == "v" + __version__.rsplit(".", 1)[-1]
    ops = render.layout(DisplayStatus(clock="12:00"), internet="offline")
    text = next(op for op in ops if getattr(op, "text", None) == short)
    assert text.y < render.HEADER_H and text.size <= 12
    state = next(op for op in ops if getattr(op, "text", "") == "offline")
    width = render._font(text.size, text.bold).getlength(short)
    assert text.x <= state.x - render._font(state.size, state.bold).getlength("offline")  # kein Überlappen
    assert text.x - width > 64 + 100                               # Platz für den Verbindungsstatus
