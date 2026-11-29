# CarenDMR 0.2.1.134

Abschalt-Ton kommt jetzt NACH dem Beenden der Box (wie gewünscht per Startscript):

Im Dienst-Betrieb beendet sich die Box über die Aus-Taste nur sauber; das
Startscript packaging/box_run.sh spielt dann den Abschalt-Ton und fährt erst
danach den Pi herunter. So weiß man hörbar, dass die Box-Software aus ist.

Bestehende Installation aktualisieren:
  cd ~/CarenDMR && git pull
  sudo bash packaging/install_box_service.sh
  sudo systemctl restart carendmr-box
