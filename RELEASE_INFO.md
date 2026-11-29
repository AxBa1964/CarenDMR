# CarenDMR 0.2.1.140

Dienst-Logging live im journal: carendmr-box.service setzt PYTHONUNBUFFERED=1,
damit alle Ausgaben sofort in journalctl -u carendmr-box erscheinen.

Auf dem Pi aktualisieren:
  cd ~/CarenDMR && git pull
  sudo bash packaging/install_box_service.sh
  sudo systemctl restart carendmr-box
