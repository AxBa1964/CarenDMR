"""0.2.1.448: DigiFunkPortable – LTE: Auflegen vor dem Wählen, Empfangsbalken, „LTE prüfen“, Protokoll."""
import logging
import os
import time
from pathlib import Path

from carendmr.box.display.status import DisplayStatus
from carendmr.portable import pages
from carendmr.portable.internet import InternetWatch, reconnect_dmr
from carendmr.portable.lte_signal import LteSignal, bars_of, dbm_of, last_csq, parse_probe, signal_text
from carendmr.portable.render import BAR_EMPTY, MENU_ZONE, layout

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "packaging" / "install_portable_internet.sh").read_text(encoding="utf-8")

# Antworten vom 30.12.2026 (Axel, externe Antenne)
PROBE_OK = """OK
+CPIN: READY
OK
+CSQ: 18,99
OK
+CPSI: LTE,Online,262-01,0x94AF,39022085,272,EUTRAN-BAND8,3749,3,0,12,28,30,-3
OK
+CEREG: 0,1
OK
+COPS: 0,2,"26201",7
OK
+CGDCONT: 1,"IP","internet.telekom","",0,0,,,,
OK
+CGATT: 1
OK
"""


def _now(job):
    job()


def test_waehlskript_legt_zuerst_auf_und_merkt_empfang():
    chat = SCRIPT.split("/etc/chatscripts/carendmr-lte", 1)[1]
    assert chat.index("+++") < chat.index("ATH") < chat.index('ABORT "BUSY"') < chat.index("ATD*99#")
    assert 'REPORT "+CSQ:"' in chat and "AT+CSQ" in chat
    assert "chat -v -r /run/carendmr-lte.report" in SCRIPT
    assert "PROBE=/usr/local/sbin/carendmr-lte-pruefen" in SCRIPT
    assert "NOPASSWD: ${PROBE} pruefen, ${PROBE} empfang" in SCRIPT
    assert "NOPASSWD" in SCRIPT


def test_balken_und_dbm():
    assert [bars_of(v) for v in (None, 99, 1, 5, 12, 18, 25)] == [0, 0, 0, 1, 2, 3, 4]
    assert dbm_of(18) == -77 and signal_text(18) == "3 von 4, -77 dBm"
    assert signal_text(99) == "kein Empfang"
    assert last_csq("chat:  Dec 30 +CSQ: 15,99\nchat:  Dec 30 +CSQ: 18,99\n") == 18


def test_pruefen_alles_in_ordnung():
    result = parse_probe(PROBE_OK)
    lines = dict(result.lines)
    assert result.ok and result.summary == "LTE in Ordnung" and result.rssi == 18
    assert lines["SIM"] == "in Ordnung" and lines["Empfang"] == "3 von 4, -77 dBm"
    assert lines["Netz"] == "LTE Band 8, Telekom" and lines["Anmeldung"] == "angemeldet"
    assert lines["APN"] == "internet.telekom"


def test_pruefen_nennt_ursache():
    assert parse_probe("").summary.startswith("Modul antwortet nicht")
    no_signal = PROBE_OK.replace("+CSQ: 18,99", "+CSQ: 99,99")
    assert parse_probe(no_signal).summary.startswith("kein Empfang")
    pin = PROBE_OK.replace("+CPIN: READY", "+CPIN: SIM PIN")
    assert not parse_probe(pin).ok and "PIN" in parse_probe(pin).summary
    denied = PROBE_OK.replace("+CEREG: 0,1", "+CEREG: 0,3")
    assert parse_probe(denied).summary == "Netz: abgelehnt"


def test_signal_aus_einwahl_grau(tmp_path):
    report = tmp_path / "report"
    report.write_text("chat:  Dec 30 18:26:20 +CSQ: 18,99\nchat:  Dec 30 18:26:20 +COPS: 0,2,\"26201\",7\n")
    signal = LteSignal(runner=lambda a: (1, ""), run=_now, report=report, usb_port=tmp_path / "usb")
    assert signal.value() == (3, False)
    assert signal.line().startswith("3 von 4, -77 dBm (Einwahl ") and signal.operator == "Telekom"


def test_signal_live_mit_usb(tmp_path):
    usb = tmp_path / "ttyUSB1"
    usb.write_text("")
    calls = []

    def runner(args):
        calls.append(list(args))
        return 0, "+CSQ: 23,99\nOK\n"
    signal = LteSignal(runner=runner, run=_now, report=tmp_path / "fehlt", usb_port=usb)
    assert signal.value() == (4, True)
    assert calls[0][-1] == "empfang" and "(live)" in signal.line()


def test_lte_pruefen_aktualisiert_balken(tmp_path):
    seen = []

    def runner(args):
        seen.append(list(args))
        return 0, PROBE_OK
    signal = LteSignal(runner=runner, run=_now, report=tmp_path / "fehlt", usb_port=tmp_path / "usb")
    assert signal.value() is None
    assert signal.probe()
    assert seen[0] == ["sudo", "-n", "/usr/local/sbin/carendmr-lte-pruefen", "pruefen"]
    assert signal.message == "LTE in Ordnung" and signal.value() == (3, False)
    assert "geprüft" in signal.line()


def test_lte_pruefen_ohne_helfer(tmp_path):
    signal = LteSignal(runner=lambda a: (1, ""), run=_now, report=tmp_path / "fehlt", usb_port=tmp_path / "usb")
    signal.probe()
    assert signal.result is None and "install_portable_internet.sh" in signal.message


def _bars(ops):
    menu = MENU_ZONE
    return [op for op in ops if type(op).__name__ == "Box" and op.h <= 13 and menu.x - 80 < op.x < menu.x - 40]


def test_balken_nur_bei_lte_und_ohne_ueberlappung():
    status = DisplayStatus(talkgroup=262, talkgroup_name="Deutschland", ready=True, clock="18:45")
    assert _bars(layout(status, internet="WLAN", lte_bars=(3, False))) == []
    ops = layout(status, internet="LTE", lte_bars=(3, False))
    bars = _bars(ops)
    assert len(bars) == 4
    assert [b.color for b in bars].count(BAR_EMPTY) == 1
    texts = {op.text: op for op in ops if hasattr(op, "text")}
    assert texts["LTE"].x < bars[0].x                      # Text rechtsbündig links der Balken
    assert bars[-1].x + bars[-1].w <= MENU_ZONE.x - 60     # Platz bis zur Uhr
    live = _bars(layout(status, internet="LTE", lte_bars=(3, True)))
    assert live[0].color != bars[0].color                  # live farbig, sonst grau


def test_lte_seite_mit_knopf_passt(tmp_path):
    from carendmr.portable.lte import PortableLte
    from carendmr.portable.ui import LTE_CHECK_ACTION

    view = pages.UiView(pages.LTE, lines=(("Zustand", "verbunden 10.134.175.145"),
                                          ("Empfang", "3 von 4, -77 dBm (Einwahl 18:26)"),
                                          ("APN", "internet.telekom"), ("Daten", "empf. 1,2 MB / ges. 0,3 MB")),
                        buttons=tuple((f"do:mode:{m}", m, True, False) for m in ("a", "b", "c", "d"))
                        + ((LTE_CHECK_ACTION, "LTE prüfen", True, False),))
    for op in pages.page_layout(view, "12:00"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
    result = pages.UiView(pages.LTE_CHECK, lines=(("Ergebnis", "LTE in Ordnung"),) + parse_probe(PROBE_OK).lines,
                          buttons=((LTE_CHECK_ACTION, "Nochmal prüfen", True),))
    for op in pages.page_layout(result, "12:00"):
        assert op.x + getattr(op, "w", 0) <= 480 and op.y + getattr(op, "h", 0) <= 320
    assert PortableLte  # importierbar


def test_wegwechsel_und_neuanmeldung_im_protokoll(caplog):
    class Operation:
        transmitting = False

        def reconnect(self):
            return False

    class Actions:
        operation = Operation()

    paths = iter(["WLAN", "LTE"])
    done = []
    run = reconnect_dmr(Actions())

    def on_change(old, new):
        run(old, new)
        done.append(new)
    watch = InternetWatch(on_change, probe=lambda: next(paths))
    with caplog.at_level(logging.INFO, logger="carendmr.portable"):
        watch.check()
        watch.check()
        for _ in range(50):
            if any("Neuanmeldung" in r.getMessage() for r in caplog.records):
                break
            time.sleep(0.02)
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "Internet: WLAN → LTE" in text
    assert "Neuanmeldung bei BrandMeister nach Wegwechsel WLAN → LTE fehlgeschlagen" in text


def test_protokoll_landet_in_box_datei(tmp_path):
    from carendmr.box.keypad import runner
    from carendmr.portable.hardware import SHARED_LOGGERS, share_logging

    saved = list(runner._log.handlers)
    try:
        for handler in saved:
            runner._log.removeHandler(handler)
        share_logging(tmp_path)
        logging.getLogger("carendmr.portable").info("Internet: WLAN → LTE")
        for handler in runner._log.handlers:
            handler.flush()
        assert "Internet: WLAN → LTE" in (tmp_path / "logs" / "box_keypad.log").read_text(encoding="utf-8")
    finally:
        for name in SHARED_LOGGERS:
            target = logging.getLogger(name)
            for handler in list(runner._log.handlers):
                target.removeHandler(handler)
            target.propagate = True
        for handler in list(runner._log.handlers):
            runner._log.removeHandler(handler)
            handler.close()
        for handler in saved:
            runner._log.addHandler(handler)
    assert os.sep  # Plattform egal
