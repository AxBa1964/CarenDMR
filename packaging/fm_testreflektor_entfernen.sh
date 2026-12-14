#!/usr/bin/env bash
# Test-SvxReflector wieder entfernen (docs/FM_TESTREFLEKTOR.md).
#   cd ~/CarenDMR && bash packaging/fm_testreflektor_entfernen.sh
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
if [ -f /etc/systemd/system/carendmr-fm-dashboard.service ]; then
  sudo systemctl disable --now carendmr-fm-dashboard || true
  sudo rm -f /etc/systemd/system/carendmr-fm-dashboard.service
  sudo systemctl daemon-reload
fi
if dpkg -s svxreflector >/dev/null 2>&1; then
  sudo systemctl disable --now svxreflector || true
  sudo apt-get purge -y svxreflector
fi
if [ -f /etc/systemd/system/carendmr-fm-testreflektor.service ]; then
  sudo systemctl disable --now carendmr-fm-testreflektor || true
  sudo rm -f /etc/systemd/system/carendmr-fm-testreflektor.service
  sudo systemctl daemon-reload
  sudo rm -rf /opt/carendmr-svxreflector
fi
rm -f "$REPO/config/fm_testreflektor.local.json"
echo "Testreflektor entfernt. DigiFunk ist unverändert."
