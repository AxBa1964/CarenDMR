# CarenDMR 0.2.1.136

Herunterfahren noch sicherer für die SD-Karte: Das Startscript sichert die Daten
vor dem Abschalt-Ton jetzt mit doppeltem sync. Nach dem Ton sind die Daten
geschrieben – der Strom darf gezogen werden; das Nachblinken der grünen Lampe ist
kein SD-Schreibzugriff mehr.

Aktualisieren:
  cd ~/CarenDMR && git pull
  sudo bash packaging/install_box_service.sh
  sudo systemctl restart carendmr-box
