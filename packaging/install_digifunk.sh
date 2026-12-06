#!/usr/bin/env bash
# DigiFunk mit einem Befehl einrichten (Raspberry Pi 5, Pi OS 64 Bit mit Desktop).
#
# Erledigt: System-Pakete, Quellcode (git clone bzw. git pull), Python-Umgebung,
# Codec-Bridge bauen, Autostart nach der Desktop-Anmeldung, Symbol auf dem Desktop. Firmware des
# Sprach-Codecs, Station und Audio richtet danach die Ersteinrichtung am
# Touchscreen ein. WLAN wird über den Pi-Desktop eingerichtet.
#
# Aufruf als normaler Benutzer (nicht mit sudo; sudo wird nur für apt gefragt):
#   bash install_digifunk.sh                 alles einrichten
#   bash install_digifunk.sh --ohne-autostart  ohne Autostart
#   bash install_digifunk.sh --bridge-neu      Codec-Bridge neu bauen
#   bash install_digifunk.sh --probelauf       nur zeigen, was passieren würde
#   bash install_digifunk.sh --sprache         Sprachassistent: Vosk, Piper, Modelle
#
# Mehrfach aufrufen schadet nicht. Ordner: ~/CarenDMR (oder DIGIFUNK_DIR).
# Der Pi holt nur von GitHub, er schreibt nie zurück. Box-Dienste werden hier
# NICHT eingerichtet (kein carendmr-box.service, kein Hotspot).
set -Eeuo pipefail

REPO_URL="https://github.com/AxBa1964/CarenDMR.git"
BRANCH="main"
TARGET="${DIGIFUNK_DIR:-$HOME/CarenDMR}"
LOG="${DIGIFUNK_LOG:-$HOME/digifunk-install.log}"
APT_PACKAGES=(git cmake ninja-build g++ libboost-dev python3-venv python3-dev alsa-utils
              libopus0 libportaudio2 swig liblgpio-dev curl unzip espeak-ng)

AUTOSTART=1
REBUILD_BRIDGE=0
DRY_RUN=0
VOICE=0
for arg in "$@"; do
    case "$arg" in
        --ohne-autostart) AUTOSTART=0 ;;
        --bridge-neu) REBUILD_BRIDGE=1 ;;
        --probelauf) DRY_RUN=1 ;;
        --sprache) VOICE=1 ;;
        -h|--hilfe|--help) sed -n '2,18p' "$0" 2>/dev/null | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unbekannte Angabe: $arg (Hilfe: --hilfe)" >&2; exit 2 ;;
    esac
done

step=0
say() { printf '%s\n' "$*"; }
step() { step=$((step + 1)); say ""; say "== Schritt $step: $* =="; }
fail() { say "FEHLER: $*" >&2; say "Protokoll: $LOG" >&2; exit 1; }
run() {
    say "  \$ $*"
    if [ "$DRY_RUN" -eq 0 ]; then
        "$@"
    fi
}

if [ "$DRY_RUN" -eq 0 ]; then
    exec > >(tee -a "$LOG") 2>&1
fi
trap 'say "FEHLER in Schritt $step – abgebrochen. Nach dem Beheben einfach erneut starten. Protokoll: $LOG" >&2' ERR
say "DigiFunk-Einrichtung $(date '+%d.%m.%Y %H:%M') – Ordner $TARGET"
[ "$DRY_RUN" -eq 1 ] && say "(Probelauf: es wird nichts verändert)"

# ------------------------------------------------------------------ Prüfen
step "System prüfen"
if [ "$(id -u)" -eq 0 ]; then
    if [ "$DRY_RUN" -eq 0 ]; then
        fail "Bitte NICHT mit sudo starten, sondern als normaler Benutzer: bash install_digifunk.sh"
    fi
    say "  Hinweis: als root gestartet – echt nur als normaler Benutzer."
fi
if [ "$(uname -s)" != "Linux" ]; then
    fail "DigiFunk wird auf dem Raspberry Pi (Linux) eingerichtet."
fi
ARCH="$(uname -m)"
case "$ARCH" in
    aarch64) ;;
    x86_64) say "  Hinweis: kein Raspberry Pi ($ARCH) – Probe-Einrichtung, GPIO entfällt." ;;
    *) fail "Nicht unterstützt: $ARCH. Bitte Raspberry Pi OS 64 Bit verwenden." ;;
esac
if ! command -v apt-get >/dev/null 2>&1; then
    fail "apt-get fehlt – erwartet wird Raspberry Pi OS (Debian)."
fi
if [ -z "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ]; then
    say "  Hinweis: kein Desktop in dieser Sitzung (SSH?). Die Einrichtung geht trotzdem;"
    say "  DigiFunk erscheint nach der Anmeldung am Pi-Desktop."
fi
say "  ok: $(uname -m), $(. /etc/os-release 2>/dev/null && echo "${PRETTY_NAME:-Linux}")"

# --------------------------------------------------------------- Pakete
step "System-Pakete installieren (sudo fragt evtl. nach dem Kennwort)"
run sudo apt-get update
run sudo apt-get install -y "${APT_PACKAGES[@]}"

# ------------------------------------------------------------- Quellcode
step "Quellcode holen"
if [ -d "$TARGET/.git" ]; then
    origin="$(git -C "$TARGET" remote get-url origin 2>/dev/null || true)"
    case "$origin" in
        *AxBa1964/CarenDMR*) ;;
        *) fail "$TARGET ist ein anderes Git-Projekt ($origin). Bitte DIGIFUNK_DIR setzen." ;;
    esac
    current="$(git -C "$TARGET" rev-parse --abbrev-ref HEAD)"
    if [ "$current" != "$BRANCH" ]; then
        fail "$TARGET steht auf Zweig „$current“, erwartet „$BRANCH“. Bitte von Hand umstellen."
    fi
    if [ -n "$(git -C "$TARGET" status --porcelain --untracked-files=no)" ]; then
        fail "In $TARGET gibt es lokale Änderungen (git status). Bitte erst klären."
    fi
    run git -C "$TARGET" pull --ff-only origin "$BRANCH"
elif [ -e "$TARGET" ]; then
    fail "$TARGET existiert, ist aber kein Git-Ordner. Bitte umbenennen oder DIGIFUNK_DIR setzen."
else
    run git clone --branch "$BRANCH" "$REPO_URL" "$TARGET"
fi

# Ab hier im Programmordner arbeiten (Python findet dort ``carendmr``).
if [ -d "$TARGET" ]; then
    cd "$TARGET"
fi

# --------------------------------------------------------- Python-Umgebung
step "Python-Umgebung einrichten (PySide6 ist groß, das dauert etwas)"
PY="$TARGET/.venv/bin/python"
if [ ! -x "$PY" ]; then
    run python3 -m venv "$TARGET/.venv"
fi
run "$PY" -m pip install --upgrade pip
run "$PY" -m pip install -r "$TARGET/requirements-digifunk.txt"
if [ "$ARCH" = "aarch64" ]; then
    # GPIO für das Bedienfeld (Tischaufbau). Scheitert es, läuft DigiFunk trotzdem.
    if ! run "$PY" -m pip install lgpio gpiozero; then
        say "  Warnung: lgpio/gpiozero nicht installiert – nur für das Bedienfeld nötig."
    fi
fi

# ----------------------------------------------------------- Codec-Bridge
step "Codec-Bridge bauen (beim ersten Mal dauert das länger)"
BRIDGE="$TARGET/native/libcarendmr_md380_bridge.so"
if [ -f "$BRIDGE" ] && [ "$REBUILD_BRIDGE" -eq 0 ]; then
    say "  vorhanden: $BRIDGE (neu bauen mit --bridge-neu)"
else
    run bash "$TARGET/native/build_md380_dynarmic_linux.sh"
fi

# ------------------------------------------------------- Sprachassistent
# Nur mit --sprache (0.2.1.235): Spracherkennung Vosk (Modell 45 MB, Apache 2.0)
# und Sprachausgabe Piper (Stimme thorsten, 63 MB). Fehler brechen nicht ab.
VOSK_MODEL="vosk-model-small-de-0.15"
VOSK_URL="https://alphacephei.com/vosk/models/$VOSK_MODEL.zip"
PIPER_URL="https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx"
if [ "$VOICE" -eq 1 ]; then
    step "Sprachassistent (Vosk, Piper, Modelle)"
    VOICES="$TARGET/voices"
    run mkdir -p "$VOICES"
    if ! run "$PY" -m pip install vosk piper-tts livekit; then
        say "  Warnung: vosk/piper-tts/livekit nicht installiert – Sprachassistent nicht nutzbar."
    fi
    if [ -d "$VOICES/$VOSK_MODEL" ]; then
        say "  vorhanden: $VOICES/$VOSK_MODEL"
    elif run curl -fL -o "$VOICES/$VOSK_MODEL.zip" "$VOSK_URL" \
            && run unzip -q -o "$VOICES/$VOSK_MODEL.zip" -d "$VOICES"; then
        run rm -f "$VOICES/$VOSK_MODEL.zip"
    else
        say "  Warnung: Sprachmodell nicht geladen ($VOSK_URL)."
    fi
    for suffix in "" ".json"; do
        file="$VOICES/de_DE-thorsten-medium.onnx$suffix"
        if [ ! -f "$file" ] && ! run curl -fL -o "$file" "$PIPER_URL$suffix"; then
            say "  Warnung: Piper-Stimme nicht geladen – Quittung spricht dann espeak-ng."
        fi
    done
fi

# -------------------------------------------------------------- Autostart
step "Autostart nach der Desktop-Anmeldung"
if [ "$AUTOSTART" -eq 1 ]; then
    run "$PY" -c "from carendmr.digifunk.autostart import Autostart; print('  Autostart:', Autostart().enable())"
else
    say "  übersprungen (--ohne-autostart); später unter Menü → System einschaltbar."
fi

# ------------------------------------------------------- Desktop-Symbol
step "Symbol auf den Desktop und ins Pi-Menü"
run "$PY" -c "from carendmr.digifunk.device_mode import install_icons; [print('  Symbol:', p) for p in install_icons()]"

# -------------------------------------------------------------- Prüfung
step "Prüfen"
run "$PY" -c "import PySide6, carendmr.digifunk.window; from carendmr.version import get_version; print('  DigiFunk', get_version(), '· PySide6', PySide6.__version__)"

say ""
say "Fertig. DigiFunk starten:"
say "  cd $TARGET && .venv/bin/python main.py --digifunk"
say "Beim ersten Start führt die Ersteinrichtung durch Station, Sprach-Codec und Audio."
[ "$AUTOSTART" -eq 1 ] && say "Nach einem Neustart des Pi startet DigiFunk von selbst."
say "Ohne sichtbaren Desktop (Gerätebetrieb): bash packaging/digifunk_geraetebetrieb.sh einrichten"
[ "$DRY_RUN" -eq 0 ] && say "Protokoll: $LOG"
exit 0
