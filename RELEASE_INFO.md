# CarenDMR 0.2.1.130

Autostart beim Booten (systemd).

Einmalig auf dem Pi einrichten:

  cd ~/CarenDMR
  git pull
  sudo bash packaging/install_box_service.sh

Danach startet die Box beim Einschalten automatisch und meldet sich per Ansage –
ohne SSH/Anmelden. In der Web-Verwaltung (System) gibt es „Betrieb neu starten"
(nur die Software) neben „Box neu starten"/„Herunterfahren" (ganzer Pi).

Anleitung: docs/CARENDMR_BOX_PI_EINRICHTUNG.md Abschnitt 9.
