"""DigiFunk-Sprachtest: ``python main.py --digifunk-sprachtest`` (0.2.1.236).

Prüft am Pi genau den Weg des Sprachassistenten (Mikrofon der Audio-Seite,
Vosk, Weckwort „Hey Digi“, Befehle), ohne DigiFunk und ohne zu funken:

- laufend der Mikrofon-Pegel (alle paar Sekunden),
- jeder gehörte Satz frei erkannt, mit Sicherheit je Wort und „Weckwort: ja/nein“,
- nach dem Weckwort der erkannte Befehl und die Quittung, die DigiFunk zeigen würde
  (ausgeführt wird nichts).

„Hey Digi“ schreibt Vosk ohne festen Wortschatz z. B. als „hey d“ oder „handy“ (0.2.1.237).
Ende mit Strg+C. DigiFunk muss vorher beendet sein (das Mikrofon geht nur einmal auf).
"""
from __future__ import annotations

import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Callable

from carendmr.box.voice import commands as box
from carendmr.digifunk.i18n import tr

LEVEL_SECONDS = 3.0

# Quittung, wie DigiFunk sie zeigen würde (ohne Funk auszuführen)
_PREVIEW = {
    box.VOLUME_LEVEL: lambda c: tr("voice.volume", "de", value=c.value),
    box.TALKGROUP: lambda c: tr("voice.talkgroup", "de", talkgroup=c.value),
    box.FAVORITE: lambda c: tr("voice.talkgroup", "de", talkgroup=c.value),
    box.HOTLIST: lambda c: f"FAV {c.value}",
    box.AGC_ON: lambda c: tr("voice.agc_on", "de"),
    box.AGC_OFF: lambda c: tr("voice.agc_off", "de"),
    box.MUTE: lambda c: tr("voice.muted", "de"),
    box.UNMUTE: lambda c: tr("voice.unmuted", "de"),
}


def describe(command) -> str:
    if command is None:
        return "nicht verstanden"
    preview = _PREVIEW.get(command.kind)
    text = f"{command.kind} {command.value}".rstrip()
    return f"{text} → Quittung „{preview(command)}“" if preview else text


def level_bar(peak: float, width: int = 20) -> str:
    filled = max(0, min(width, int(round(peak * width))))
    return "█" * filled + "·" * (width - filled)


def run_test(assistant, *, out: Callable[[str], None] = print,
             stop: threading.Event | None = None, max_seconds: float | None = None) -> int:
    """Sprachtest mit einem fertigen ``VoiceAssistant`` (einspritzbar für Tests)."""
    stop = stop or threading.Event()

    def sentence(words, wake: bool, peak: float) -> None:
        if not words:
            return
        shown = ", ".join(f"{w} {c:.2f}" for w, c in words)
        out(f"Gehört: „{' '.join(w for w, _ in words)}“  (Pegel {peak:.2f})")
        out(f"   Wörter: {shown}")
        out(f"   Weckwort: {'Kandidat – Bestätigung folgt' if wake else 'nein'}")

    assistant.on_sentence = sentence
    assistant.apply_settings()
    started = last_level = time.monotonic()
    announced = False
    try:
        while not stop.is_set():
            if assistant.ready and not announced:
                announced = True
                out("Bereit – jetzt sprechen.")
            for event in assistant.take_events():
                if event.kind == "listening":
                    out("   → Ich höre … (jetzt den Befehl sprechen, bis 5 s)")
                elif event.kind == "quiet":
                    out("   (nach dem Weckwort nichts verstanden – DigiFunk bliebe still)")
                elif event.kind == "error":
                    out(f"FEHLER: {event.text}")
                    return 1
                else:
                    out(f"   Befehl erkannt: „{event.text}“ → {describe(event.command)}")
            now = time.monotonic()
            if now - last_level >= LEVEL_SECONDS:
                peak, assistant.level_peak = assistant.level_peak, 0.0
                if assistant.ready:
                    out(f"Mikrofon-Pegel {level_bar(peak)} {peak:.2f}")
                last_level = now
            if max_seconds is not None and now - started >= max_seconds:
                break
            time.sleep(0.05)
    except KeyboardInterrupt:
        pass
    finally:
        assistant.close()
    return 0


def run_voice_test(project_root: Path, *, out: Callable[[str], None] = print) -> int:
    """``--digifunk-sprachtest``: Funkkern (ohne Verbindung) und Assistent bauen, dann testen."""
    from carendmr.box.voice.recognizer import resolve_model_path
    from carendmr.digifunk.instance import InstanceLock, lock_path

    lock = InstanceLock(lock_path(project_root))
    if not lock.acquire():
        out("DigiFunk läuft gerade und belegt das Mikrofon – erst beenden "
            "(Menü „Programm beenden“ oder  pkill -f \"main.py --digifunk\").")
        return 1
    try:
        model = resolve_model_path(project_root)
        out(f"Sprachmodell: {model}" + ("" if model.is_dir() else "  – FEHLT (install_digifunk.sh --sprache)"))
        from carendmr.bootstrap import build_radio_core
        from carendmr.box.operation import BoxOperation
        from carendmr.digifunk.menu_services import AudioControls
        from carendmr.digifunk.radio import apply_saved_audio
        from carendmr.digifunk.voice_listener import build_assistant

        core = build_radio_core(project_root)
        operation = BoxOperation(project_root, core=core, say=lambda *_: None,
                                 announce_tx=False, announce_connect=False)
        apply_saved_audio(project_root, operation)
        audio = AudioControls(core, operation)
        out(f"Mikrofon: {audio.microphone_name() or 'unbekannt'} · Mikrofon-Pegel "
            f"{audio.mic_gain_db():+.0f} dB (wie beim Senden)")
        settings = SimpleNamespace(voice_enabled=True, voice_wake_word=True)
        favorites = []
        try:
            from carendmr.box.favorites import BoxFavoritesService

            favorites = [(f.name, str(f.talkgroup)) for f in BoxFavoritesService(project_root).favorites("dmr")
                         if f.name]
        except Exception:
            favorites = []
        assistant = build_assistant(project_root, audio, settings=lambda: settings,
                                    busy=lambda: False, favorites=lambda: favorites)
        out("Echo-Unterdrückung (für „Hey Digi“ beim Empfang): " +
            ("bereit" if assistant.echo_available else "fehlt – install_digifunk.sh --sprache"))
        out("Sprachmodell wird geladen … Danach „Hey Digi, Lautstärke achtzig“ o. ä. sagen. "
            "Ende mit Strg+C.")
        out("Hinweis: „Hey Digi“ erscheint z. B. als „hey d“, „hey die g“ oder „handy“ – "
            "das ist richtig so; bestätigt wird mit der Befehlserkennung.")
        try:
            return run_test(assistant, out=out)
        finally:
            try:
                operation.close()
            except Exception:
                pass
    finally:
        lock.release()
