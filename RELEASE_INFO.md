# CarenDMR 0.2.1.152

Box: WLAN-Sicherheitsnetz. Man kann das WLAN jetzt über eine Textdatei auf der
Boot-Partition der SD-Karte setzen – am Windows/Mac-PC editierbar, ohne LAN,
ohne Monitor.

Datei „carendmr-wlan.txt" auf der Boot-Partition anlegen, zwei Zeilen: Netzname
und Passwort (oder SSID=… / PASSWORT=…). Die Box liest sie beim Start, verbindet
sich und löscht die Datei danach (Passwort nicht im Klartext lassen). Bei Fehler
bleibt die Datei liegen und die Box sagt es an. So kommt man nach einem
Fehlversuch jederzeit wieder ins Netz.
