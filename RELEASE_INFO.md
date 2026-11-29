# CarenDMR 0.2.1.157

Box: Das Installationsskript richtet jetzt eine sudoers-Regel ein, damit der
Box-Benutzer nmcli und systemctl ohne Passwort nutzen darf. Ohne das scheiterten
im Hintergrund das WLAN-Onboarding (Hotspot/Verbinden über nmcli) und
Neustart/Herunterfahren (systemctl). Nach dem Update einmal
`sudo bash packaging/install_box_service.sh` erneut ausführen.
