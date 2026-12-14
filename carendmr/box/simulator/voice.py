"""Stimmen für den Box-Simulator am PC.

Reihenfolge: Piper (wenn ``piper`` installiert und das Box-Stimmmodell da ist –
klingt dann genau wie die Box) → Windows-Sprachausgabe (SAPI, über eine dauerhaft
laufende PowerShell) → espeak-ng (falls installiert) → nur Text im Fenster.

Alle Stimmen schreiben den Ansagetext zusätzlich ins Fenster-Protokoll und spielen
über den Box-Mischer (``player``) – also über denselben Weg wie auf der Box.
"""
from __future__ import annotations

import base64
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Callable

from carendmr.box.keypad.announce import EspeakVoice, ResidentPiperVoice, _play_wav_bytes

_log = logging.getLogger("carendmr.box.keypad")

PIPER_MODEL_NAME = "de_DE-thorsten-medium.onnx"

# PowerShell-Schleife: je Zeile „Text|Zielpfad“ (beides Base64/UTF-8) → WAV-Datei.
# Base64 umgeht alle Kodierungsprobleme mit Umlauten zwischen Python und PowerShell.
SAPI_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'de*' } | Select-Object -First 1
if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }
$name = $s.Voice.Name
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
[Console]::Out.WriteLine('READY ' + $name)
[Console]::Out.Flush()
while ($true) {
  $line = [Console]::In.ReadLine()
  if ($line -eq $null -or $line -eq 'QUIT') { break }
  try {
    $parts = $line.Split('|')
    $text = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($parts[0]))
    $path = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($parts[1]))
    $s.SetOutputToWaveFile($path, $fmt)
    $s.Speak($text)
    $s.SetOutputToNull()
    [Console]::Out.WriteLine('OK')
  } catch {
    try { $s.SetOutputToNull() } catch {}
    [Console]::Out.WriteLine('ERR ' + $_.Exception.Message)
  }
  [Console]::Out.Flush()
}
"""


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def encode_request(text: str, path: str) -> str:
    """Eine Anfragezeile für die PowerShell-Schleife."""
    return f"{_b64(text)}|{_b64(path)}\n"


class SapiVoice:
    """Windows-Sprachausgabe (System.Speech) – eine PowerShell bleibt geladen."""

    def __init__(self, player, *, popen=subprocess.Popen) -> None:
        self._player = player
        self._lock = threading.Lock()
        encoded = base64.b64encode(SAPI_SCRIPT.encode("utf-16-le")).decode("ascii")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self._proc = popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
             "-EncodedCommand", encoded],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="ascii", errors="replace", creationflags=flags,
        )
        first = (self._proc.stdout.readline() or "").strip()
        if not first.startswith("READY"):
            self.close()
            raise RuntimeError(f"Windows-Sprachausgabe startet nicht ({first or 'keine Antwort'})")
        self.name = first[5:].strip() or "Windows"

    def synthesize(self, text: str) -> bytes:
        fd, path = tempfile.mkstemp(suffix=".wav", prefix="carendmr_sim_")
        os.close(fd)
        try:
            with self._lock:
                self._proc.stdin.write(encode_request(text, path))
                self._proc.stdin.flush()
                answer = (self._proc.stdout.readline() or "").strip()
            if answer != "OK":
                raise RuntimeError(answer or "keine Antwort der Windows-Sprachausgabe")
            return Path(path).read_bytes()
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass

    def speak(self, text: str, stop: threading.Event) -> None:
        if stop.is_set() or not text.strip():
            return
        try:
            wav = self.synthesize(text)
        except Exception as error:
            _log.warning("Windows-Sprachausgabe: %s", error)
            return
        if not stop.is_set():
            _play_wav_bytes(wav, player=self._player, stop=stop)

    def close(self) -> None:
        proc = getattr(self, "_proc", None)
        if proc is None:
            return
        try:
            proc.stdin.write("QUIT\n")
            proc.stdin.flush()
        except Exception:
            pass
        try:
            proc.wait(timeout=2)
        except Exception:
            proc.kill()


class TextOnlyVoice:
    """Keine Stimme verfügbar: Ansage erscheint nur im Fenster."""

    name = "nur Text"

    def speak(self, text: str, stop: threading.Event) -> None:
        return None


class LoggingVoice:
    """Schreibt jede Ansage ins Protokoll und gibt sie an die echte Stimme weiter."""

    def __init__(self, inner, log: Callable[[str], None]) -> None:
        self._inner = inner
        self._log = log

    def speak(self, text: str, stop: threading.Event) -> None:
        try:
            self._log(text)
        except Exception:
            pass
        self._inner.speak(text, stop)

    def __getattr__(self, name):
        return getattr(self._inner, name)


def find_piper_model(project_root: Path, tts) -> Path | None:
    """Box-Stimmmodell: aus keypad.local.json, sonst ``voices/de_DE-thorsten-medium.onnx``."""
    if getattr(tts, "piper_model", ""):
        configured = Path(tts.piper_model)
        if configured.is_file():
            return configured
    candidate = Path(project_root) / "voices" / PIPER_MODEL_NAME
    return candidate if candidate.is_file() else None


def build_pc_voice(project_root: Path, tts, player, say: Callable[[str], None], *,
                   platform: str = sys.platform):
    """Beste verfügbare Stimme am PC (siehe Modul-Beschreibung)."""
    model = find_piper_model(project_root, tts)
    if model is not None:
        try:
            voice = ResidentPiperVoice(model, player=player)
            ok, error = voice.selftest()
            if ok:
                say(f"Sprachausgabe: Piper ({model.name}) – wie auf der Box.")
                return voice
            say(f"Piper-Selbsttest fehlgeschlagen: {error}")
        except Exception as error:
            say(f"Piper nicht nutzbar ({error}).")
    if platform.startswith("win"):
        try:
            voice = SapiVoice(player)
            say(f"Sprachausgabe: Windows ({voice.name}). Klingt anders als die Box (Piper).")
            return voice
        except Exception as error:
            say(f"Windows-Sprachausgabe nicht nutzbar: {error}")
    if shutil.which("espeak-ng"):
        say("Sprachausgabe: espeak-ng.")
        return EspeakVoice(language=tts.espeak_language, words_per_minute=tts.espeak_wpm,
                           player=player)
    say("Keine Sprachausgabe gefunden – Ansagen nur als Text im Fenster.")
    return TextOnlyVoice()
