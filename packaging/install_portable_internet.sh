#!/usr/bin/env bash
# Internet-Automatik des DigiFunkPortable: WLAN hat Vorrang, LTE übernimmt (0.2.1.421).
#
#   sudo bash packaging/install_portable_internet.sh             einrichten (APN internet.telekom)
#   sudo bash packaging/install_portable_internet.sh --apn NAME  einrichten mit anderem APN
#   sudo bash packaging/install_portable_internet.sh --pruefen   nur anzeigen, nichts ändern
#   sudo bash packaging/install_portable_internet.sh --entfernen alles wieder zurück
#
# Was es tut:
#   - LTE-Dienst carendmr-lte: pppd über /dev/serial0 (A7670E), läuft ständig mit, wählt nach
#     einem Abbruch selbst neu. Eigene Dateien /etc/ppp/peers/carendmr-lte und
#     /etc/chatscripts/carendmr-lte – die Handdateien „lte“ vom 20.12. bleiben unberührt.
#   - Internetweg über LTE mit Metrik 900; WLAN hat bei NetworkManager 600 = Vorrang.
#   - DNS: NetworkManager schreibt /etc/resolv.conf nicht mehr selbst (dns=none); das Skript
#     /usr/local/sbin/carendmr-dns schreibt sie bei jedem Wechsel passend zum aktiven Weg.
#   - Die WLAN-Verbindungen selbst werden NICHT verändert (SSH über WLAN bleibt).
set -euo pipefail

PEER=/etc/ppp/peers/carendmr-lte
CHAT=/etc/chatscripts/carendmr-lte
UP=/etc/ppp/ip-up.d/carendmr-lte
DOWN=/etc/ppp/ip-down.d/carendmr-lte
DNS=/usr/local/sbin/carendmr-dns
DISPATCH=/etc/NetworkManager/dispatcher.d/90-carendmr-dns
NMCONF=/etc/NetworkManager/conf.d/carendmr-dns.conf
UNIT=/etc/systemd/system/carendmr-lte.service
RESOLV_BACKUP=/etc/resolv.conf.carendmr-alt
SUDOERS=/etc/sudoers.d/carendmr-lte
SERIAL=/dev/serial0
APN="internet.telekom"
MODE=install

while [ $# -gt 0 ]; do
  case "$1" in
    --apn) APN="${2:?APN fehlt}"; shift 2 ;;
    --pruefen) MODE=check; shift ;;
    --entfernen) MODE=remove; shift ;;
    *) echo "Unbekannt: $1" >&2; exit 2 ;;
  esac
done

if [ "$(id -u)" -ne 0 ]; then
  echo "Bitte mit sudo starten: sudo bash packaging/install_portable_internet.sh" >&2
  exit 1
fi

nm_reload() {
  # Konfiguration neu lesen, ohne NetworkManager neu zu starten (WLAN/SSH bleibt stehen).
  nmcli general reload conf >/dev/null 2>&1 || systemctl reload NetworkManager >/dev/null 2>&1 || true
}

check() {
  echo "== LTE-Dienst"
  systemctl is-enabled carendmr-lte 2>/dev/null || echo "(nicht eingerichtet)"
  systemctl is-active carendmr-lte 2>/dev/null || true
  echo "== pppd";            pgrep -a pppd || echo "(läuft nicht)"
  echo "== Schnittstellen";  ip -br addr
  echo "== Internetwege";    ip route show default || true
  echo "== Aktiver Weg";     ip -o route get 9.9.9.9 2>/dev/null || echo "(offline)"
  echo "== DNS";             grep -v '^#' /etc/resolv.conf 2>/dev/null || true
  echo "== WLAN";            nmcli -t -f DEVICE,STATE,CONNECTION device 2>/dev/null || true
  echo "== Letzte LTE-Meldungen"
  journalctl -u carendmr-lte -n 15 --no-pager 2>/dev/null || true
}

remove() {
  systemctl disable --now carendmr-lte 2>/dev/null || true
  rm -f "$UNIT" "$PEER" "$CHAT" "$UP" "$DOWN" "$DISPATCH" "$NMCONF" "$DNS" "$SUDOERS"
  systemctl daemon-reload
  if [ -e "$RESOLV_BACKUP" ] || [ -L "$RESOLV_BACKUP" ]; then
    rm -f /etc/resolv.conf
    mv "$RESOLV_BACKUP" /etc/resolv.conf
  fi
  nm_reload
  echo "Internet-Automatik entfernt. WLAN läuft wie vorher über NetworkManager."
}

case "$MODE" in
  check) check; exit 0 ;;
  remove) remove; exit 0 ;;
esac

# ------------------------------------------------------------------ Vorprüfung
if ! systemctl is-active --quiet NetworkManager; then
  echo "NetworkManager läuft nicht – dieses Skript passt nur zu Pi OS Bookworm mit NetworkManager." >&2
  exit 1
fi
if [ ! -e "$SERIAL" ]; then
  echo "$SERIAL fehlt. In /boot/firmware/config.txt muss enable_uart=1 (und dtoverlay=disable-bt) stehen." >&2
  exit 1
fi
if ! command -v pppd >/dev/null 2>&1; then
  echo "pppd fehlt – wird installiert (dazu muss das WLAN laufen) …"
  apt-get install -y ppp
fi
CMDLINE=/boot/firmware/cmdline.txt
if [ -f "$CMDLINE" ] && grep -qE 'console=(serial0|ttyS0|ttyAMA0)' "$CMDLINE"; then
  echo "WARNUNG: In $CMDLINE steht eine serielle Konsole (console=serial0…)." >&2
  echo "         Sie stört das LTE-Modul. Mit raspi-config abschalten: Interface Options → Serial Port →" >&2
  echo "         Login-Shell NEIN, Schnittstelle JA. Danach neu starten." >&2
fi
if systemctl list-unit-files lte.service >/dev/null 2>&1 && systemctl is-enabled --quiet lte.service 2>/dev/null; then
  echo "Alter Dienst lte.service wird abgeschaltet (sonst doppelt auf $SERIAL)."
  systemctl disable --now lte.service || true
fi
if pgrep -x pppd >/dev/null && ! systemctl is-active --quiet carendmr-lte; then
  echo "Von Hand gestartetes pppd wird beendet (sonst doppelt auf $SERIAL)."
  pkill -x pppd || true
  sleep 2
fi

# ------------------------------------------------------------------ PPP
install -d /etc/chatscripts /etc/ppp/peers /etc/ppp/ip-up.d /etc/ppp/ip-down.d
cat > "$CHAT" <<CHATEOF
# DigiFunkPortable (install_portable_internet.sh) – A7670E, APN ${APN}
ABORT "BUSY"
ABORT "NO CARRIER"
ABORT "NO DIALTONE"
ABORT "ERROR"
ABORT "NO ANSWER"
TIMEOUT 30
"" AT
OK ATE0
OK AT+CGDCONT=1,"IP","${APN}"
OK ATD*99#
CONNECT ""
CHATEOF

cat > "$PEER" <<'PEEREOF'
# DigiFunkPortable (install_portable_internet.sh) – LTE über /dev/serial0
/dev/serial0
115200
connect "/usr/sbin/chat -v -f /etc/chatscripts/carendmr-lte"
noauth
local
nocrtscts
noipdefault
usepeerdns
# Internetweg setzt ip-up.d/carendmr-lte mit Metrik 900 (WLAN hat Vorrang)
nodefaultroute
persist
maxfail 0
holdoff 15
lcp-echo-interval 30
lcp-echo-failure 4
PEEREOF

cat > "$UP" <<'UPEOF'
#!/bin/sh
# DigiFunkPortable: LTE-Internetweg mit Metrik 900 (WLAN 600 hat Vorrang)
case "$PPP_IFACE" in ppp*) ;; *) exit 0 ;; esac
ip route replace default dev "$PPP_IFACE" metric 900
[ -x /usr/local/sbin/carendmr-dns ] && /usr/local/sbin/carendmr-dns
exit 0
UPEOF
cat > "$DOWN" <<'DOWNEOF'
#!/bin/sh
# DigiFunkPortable: nach LTE-Abbruch DNS neu wählen
[ -x /usr/local/sbin/carendmr-dns ] && /usr/local/sbin/carendmr-dns
exit 0
DOWNEOF
chmod 0755 "$UP" "$DOWN"

# ------------------------------------------------------------------ DNS
cat > "$DNS" <<'DNSEOF'
#!/bin/sh
# DigiFunkPortable: /etc/resolv.conf passend zum aktiven Internetweg schreiben.
dev=$(ip -o route get 9.9.9.9 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p')
servers=""
case "$dev" in
  ppp*) [ -f /etc/ppp/resolv.conf ] && servers=$(awk '/^nameserver/{print $2}' /etc/ppp/resolv.conf) ;;
  "")   ;;
  *)    servers=$(nmcli -g IP4.DNS device show "$dev" 2>/dev/null | tr '|' ' ') ;;
esac
tmp=$(mktemp /etc/resolv.conf.XXXXXX)
{
  echo "# DigiFunkPortable (carendmr-dns) – Weg: ${dev:-offline}"
  echo "options timeout:2 attempts:2"
  n=0
  for s in $servers; do
    [ $n -lt 2 ] || break
    echo "nameserver $s"; n=$((n + 1))
  done
  echo "nameserver 9.9.9.9"
} > "$tmp"
chmod 0644 "$tmp"
mv -f "$tmp" /etc/resolv.conf
DNSEOF
chmod 0755 "$DNS"

cat > "$DISPATCH" <<'DISPEOF'
#!/bin/sh
# DigiFunkPortable: nach jedem WLAN-Wechsel DNS neu wählen
[ -x /usr/local/sbin/carendmr-dns ] && /usr/local/sbin/carendmr-dns
exit 0
DISPEOF
chmod 0755 "$DISPATCH"

if [ ! -e "$RESOLV_BACKUP" ] && [ ! -L "$RESOLV_BACKUP" ]; then
  cp -P /etc/resolv.conf "$RESOLV_BACKUP" 2>/dev/null || true
fi
[ -L /etc/resolv.conf ] && rm -f /etc/resolv.conf
cat > "$NMCONF" <<'NMEOF'
# DigiFunkPortable (install_portable_internet.sh): resolv.conf schreibt carendmr-dns
[main]
dns=none
NMEOF
nm_reload
"$DNS"

# ------------------------------------------------------------------ Dienst
cat > "$UNIT" <<'UNITEOF'
[Unit]
Description=DigiFunkPortable LTE (A7670E über /dev/serial0, pppd)
After=network.target
Wants=network.target

[Service]
Type=simple
ExecStart=/usr/sbin/pppd call carendmr-lte nodetach
Restart=always
RestartSec=20
# pppd legt beim Herunterfahren schnell auf, statt bis zu 90 s zu warten (0.2.1.430)
TimeoutStopSec=5

[Install]
WantedBy=multi-user.target
UNITEOF
systemctl daemon-reload
systemctl enable --now carendmr-lte

# ------------------------------------------------------------------ Rechte für die LTE-Seite
# Einstellungen → Verbindung → LTE (0.2.1.424): Modus Automatisch / Nur WLAN / Nur LTE.
USER_NAME="${SUDO_USER:-}"
if [ -n "$USER_NAME" ] && [ "$USER_NAME" != "root" ]; then
  SYSTEMCTL="$(command -v systemctl || echo /usr/bin/systemctl)"
  NMCLI="$(command -v nmcli || echo /usr/bin/nmcli)"
  SUDO_TMP="$(mktemp)"
  cat > "$SUDO_TMP" <<SUDOEOF
# DigiFunkPortable (install_portable_internet.sh): Internet-Modus am Gerät
${USER_NAME} ALL=(root) NOPASSWD: ${SYSTEMCTL} enable --now carendmr-lte, ${SYSTEMCTL} disable --now carendmr-lte
${USER_NAME} ALL=(root) NOPASSWD: ${NMCLI} radio wifi on, ${NMCLI} radio wifi off
SUDOEOF
  if visudo -cf "$SUDO_TMP" >/dev/null 2>&1; then
    install -m 0440 -o root -g root "$SUDO_TMP" "$SUDOERS"
  else
    echo "WARNUNG: sudoers-Regel für die LTE-Seite war ungültig und wurde NICHT installiert." >&2
  fi
  rm -f "$SUDO_TMP"
fi

echo
echo "Fertig. LTE läuft jetzt ständig mit, WLAN hat Vorrang (APN: ${APN})."
echo "Prüfen:      sudo bash packaging/install_portable_internet.sh --pruefen"
echo "Meldungen:   journalctl -u carendmr-lte -f"
echo "Rückgängig:  sudo bash packaging/install_portable_internet.sh --entfernen"
