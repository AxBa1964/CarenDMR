# CarenDMR 0.2.1.153

Box: WLAN-Verbinden robust gemacht. Der Fehler „802-11-wireless-security.key-mgmt:
property is missing" ist behoben: Die Box legt jetzt ein eigenes NetworkManager-
Profil mit explizit gesetzter WPA-Verschlüsselung an, statt sich auf „nmcli device
wifi connect" zu verlassen. Das bestehende WLAN-Profil wird dabei nie angefasst.
Betrifft die WLAN-Datei auf der Boot-Partition und (später) den Hotspot-Weg.
