# CarenDMR 0.2.1.135

Der Abschalt-Ton bedeutet jetzt „Strom darf raus": Das Startscript sichert die
Daten (sync) vor dem Ton. Nach dem Ton ist alles auf der SD-Karte und der Stecker
darf gezogen werden – auch wenn die grüne Lampe noch kurz blinkt.

Aktualisieren:
  cd ~/CarenDMR && git pull
  sudo bash packaging/install_box_service.sh   # falls Dienst schon eingerichtet
  sudo systemctl restart carendmr-box
