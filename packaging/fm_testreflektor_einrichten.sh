#!/usr/bin/env bash
# Test-SvxReflector (Original-SvxLink) auf dem DigiFunk-Pi einrichten.
# Anleitung: docs/kern/FM_TESTREFLEKTOR.md
#
#   cd ~/CarenDMR
#   bash packaging/fm_testreflektor_einrichten.sh                  # nur prüfen
#   bash packaging/fm_testreflektor_einrichten.sh --installieren   # Paket (Trixie: 24.02)
#   bash packaging/fm_testreflektor_einrichten.sh --aus-quellcode  # Bookworm: 24.02 selbst bauen
#
# Das Bookworm-Paket (19.09.2 = SvxReflector 1.0.2) spricht nur Protokoll 1.0 und
# lehnt CarenFM (2.0) ab – geprüft 14.12.2026. Trixie liefert 24.02 (Protokoll 2.0).
#
# Fasst DigiFunk nicht an: kein Audio, keine DigiFunk-Dienste, nur Port 5300
# (TCP/UDP), 8095 (Status) und 8096 (Dashboard). Ohne Zusatz wird nichts verändert.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
VORLAGE="$REPO/packaging/fm_testreflektor.conf"
CLIENT_CFG="$REPO/config/fm_testreflektor.local.json"
PORT=5300
STATUS_PORT=8095
DASH_PORT=8096
DASH_DIENST=carendmr-fm-dashboard
ECHO_DIENST=carendmr-fm-echo
SVX_TAG=24.02
QUELL_DIR="$HOME/svxlink-quellcode"
OPT=/opt/carendmr-svxreflector
QUELL_DIENST=carendmr-fm-testreflektor
MODUS="pruefen"
case "${1:-}" in
  --installieren) MODUS="paket" ;;
  --aus-quellcode) MODUS="quellcode" ;;
  "") ;;
  *) echo "Unbekannte Option: $1"; exit 2 ;;
esac

echo "== System"
grep PRETTY /etc/os-release || true
uname -m

echo "== Paket svxreflector"
KANDIDAT="$(LANG=C apt-cache policy svxreflector | awk '/Candidate:/ {print $2}')"
echo "Paketquelle bietet: ${KANDIDAT:-(nichts)}"
PAKET_OK=0
case "$KANDIDAT" in
  ""|"(none)") echo "Kein Paket verfügbar." ;;
  1[0-9].*) echo "Zu alt: spricht nur Protokoll 1.0 – CarenFM braucht 2.0. Weg: --aus-quellcode" ;;
  *) PAKET_OK=1; echo "Passt (Protokoll 2.0; 25.05+ zusätzlich 3.0)." ;;
esac

echo "== Ports $PORT (TCP/UDP), $STATUS_PORT und $DASH_PORT (TCP)"
BELEGT=0
for spec in "-tlnp sport = :$PORT" "-ulnp sport = :$PORT" "-tlnp sport = :$STATUS_PORT" "-tlnp sport = :$DASH_PORT"; do
  # shellcheck disable=SC2086
  zeilen="$(sudo ss -H $spec 2>/dev/null || true)"
  if [ -n "$zeilen" ]; then
    if echo "$zeilen" | grep -q svxreflector \
       || { echo "$zeilen" | grep -q python3 && systemctl is-active --quiet "$DASH_DIENST"; }; then
      echo "belegt vom Testreflektor selbst (wird neu gestartet): $spec"
    else
      echo "BELEGT: $spec"; echo "$zeilen"; BELEGT=1
    fi
  fi
done
[ "$BELEGT" = 1 ] && { echo "FEHLER: Port belegt – nichts verändert."; exit 1; }
echo "ok"

echo "== DigiFunk-Dienste vorher"
systemctl list-units --type=service --no-pager --no-legend 'carendmr*' 'digifunk*' 2>/dev/null || true

if [ "$MODUS" = "pruefen" ]; then
  echo
  if [ "$PAKET_OK" = 1 ]; then
    echo "Was apt installieren würde:"
    sudo apt-get install --simulate --no-install-recommends svxreflector | grep -E '^Inst' || echo "(schon installiert)"
    echo "Prüfung fertig, nichts verändert. Weiter mit: bash packaging/fm_testreflektor_einrichten.sh --installieren"
  else
    echo "Prüfung fertig, nichts verändert. Weiter mit: bash packaging/fm_testreflektor_einrichten.sh --aus-quellcode"
  fi
  exit 0
fi

# Kennwort: vorhandenes weiterverwenden, sonst neu erzeugen (steht nur auf dem Pi)
PASSWORT=""
if [ -f "$CLIENT_CFG" ]; then
  PASSWORT="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["auth_key"])' "$CLIENT_CFG")"
fi
[ -n "$PASSWORT" ] || PASSWORT="$(python3 -c 'import secrets; print(secrets.token_urlsafe(12))')"
TMP="$(mktemp)"
sed "s|@PASSWORT@|$PASSWORT|" "$VORLAGE" > "$TMP"

if [ "$MODUS" = "paket" ]; then
  [ "$PAKET_OK" = 1 ] || { rm -f "$TMP"; echo "FEHLER: Paket ungeeignet – --aus-quellcode verwenden."; exit 1; }
  echo "== Paket installieren"
  if sudo apt-get install --simulate --no-install-recommends svxreflector | grep -E '^Inst (svxlink-server|pipewire|pulseaudio)'; then
    rm -f "$TMP"; echo "FEHLER: apt würde Audio-Dienste oder svxlink-server mitbringen – abgebrochen."; exit 1
  fi
  sudo apt-get install -y --no-install-recommends svxreflector
  ZIEL=/etc/svxlink/svxreflector.conf
  [ -f "$ZIEL" ] && [ ! -f "$ZIEL.orig" ] && sudo cp -p "$ZIEL" "$ZIEL.orig"
  sudo install -m 640 -o root -g svxlink "$TMP" "$ZIEL"
  DIENST=svxreflector
  LOG=/var/log/svxreflector
else
  echo "== SvxLink $SVX_TAG aus dem Quellcode bauen (Pi 5: etwa 10 Minuten)"
  sudo apt-get install -y --no-install-recommends git cmake make g++ libsigc++-2.0-dev libpopt-dev \
    libgcrypt20-dev libopus-dev libgsm1-dev libspeex-dev tcl-dev libasound2-dev \
    libcurl4-openssl-dev libjsoncpp-dev libogg-dev
  if [ ! -d "$QUELL_DIR/.git" ]; then
    git clone --depth 1 --branch "$SVX_TAG" https://github.com/sm0svx/svxlink.git "$QUELL_DIR"
  fi
  mkdir -p "$QUELL_DIR/build"
  cd "$QUELL_DIR/build"
  cmake -DUSE_QT=OFF -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$OPT" \
    -DSYSCONF_INSTALL_DIR="$OPT/etc" -DLOCAL_STATE_DIR="$OPT/var" ../src
  make -j4
  sudo make install
  cd "$REPO"
  sudo mkdir -p "$OPT/etc/svxlink"
  sudo install -m 644 "$TMP" "$OPT/etc/svxlink/svxreflector.conf"
  sudo tee /etc/systemd/system/$QUELL_DIENST.service >/dev/null <<UNIT
[Unit]
Description=CarenDMR Test-SvxReflector $SVX_TAG (nur Heimnetz, docs/kern/FM_TESTREFLEKTOR.md)
After=network-online.target
Wants=network-online.target

[Service]
DynamicUser=yes
Environment=LD_LIBRARY_PATH=$OPT/lib:$OPT/lib64
ExecStart=$OPT/bin/svxreflector --config=$OPT/etc/svxlink/svxreflector.conf
Restart=on-failure

[Install]
WantedBy=multi-user.target
UNIT
  sudo systemctl daemon-reload
  DIENST=$QUELL_DIENST
  LOG="journalctl -u $QUELL_DIENST"
fi
rm -f "$TMP"

mkdir -p "$REPO/config"
( umask 077; cat > "$CLIENT_CFG" <<JSON
{
  "callsign": "DK7EE-SENDER",
  "auth_key": "$PASSWORT",
  "host": "127.0.0.1",
  "port": $PORT,
  "talkgroup": 20,
  "monitor_talkgroups": [],
  "timeout_seconds": 10.0,
  "software_name": "CarenFM"
}
JSON
)

sudo systemctl enable "$DIENST"
sudo systemctl restart "$DIENST"
sleep 2
systemctl --no-pager --lines=5 status "$DIENST" || true

echo "== Dashboard (Port $DASH_PORT)"
sudo tee /etc/systemd/system/$DASH_DIENST.service >/dev/null <<UNIT
[Unit]
Description=CarenDMR Dashboard für den Test-SvxReflector (docs/kern/FM_TESTREFLEKTOR.md)
After=network-online.target $DIENST.service

[Service]
User=$(id -un)
# nur zum passiven Mitlesen von Port 5300 (Abschnitt „Leitung“)
AmbientCapabilities=CAP_NET_RAW
CapabilityBoundingSet=CAP_NET_RAW
ExecStart=/usr/bin/python3 $REPO/tools/fm_testreflektor_dashboard.py --port $DASH_PORT
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable "$DASH_DIENST"
sudo systemctl restart "$DASH_DIENST"

echo "== Echo (Papagei) DK7EE-ECHO auf TG 9990"
sudo tee /etc/systemd/system/$ECHO_DIENST.service >/dev/null <<UNIT
[Unit]
Description=CarenDMR Echo TG 9990 für den Test-SvxReflector (docs/kern/FM_TESTREFLEKTOR.md)
After=network-online.target $DIENST.service

[Service]
User=$(id -un)
ExecStart=/usr/bin/python3 $REPO/tools/fm_testecho.py
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable "$ECHO_DIENST"
sudo systemctl restart "$ECHO_DIENST"

echo "== Ports danach"
sudo ss -tulpn | grep -E ":($PORT|$STATUS_PORT|$DASH_PORT)\b" || echo "WARNUNG: Port $PORT/$STATUS_PORT/$DASH_PORT nicht offen – Log: $LOG"

echo "== DigiFunk-Dienste nachher"
systemctl list-units --type=service --no-pager --no-legend 'carendmr*' 'digifunk*' 2>/dev/null || true

NAME="$(hostname).local"
cat <<TEXT

Fertig. Testreflektor ($DIENST) läuft auf Port $PORT (TCP/UDP), TG 20.
Log: $LOG
Status: http://$NAME:$STATUS_PORT/status
Dashboard: http://$NAME:$DASH_PORT/
Echo: TG 9990 (DK7EE-ECHO) spielt jede Sendung zurück

Für den PC – Datei config\\fm_testreflektor.local.json:
{
  "callsign": "DK7EE-TEST",
  "auth_key": "$PASSWORT",
  "host": "$NAME",
  "port": $PORT,
  "talkgroup": 20,
  "software_name": "CarenFM"
}
Testsender hier auf dem Pi: .venv/bin/python tools/fm_testsender.py
TEXT
