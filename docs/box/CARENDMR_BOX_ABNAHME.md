# CarenDMR-Box – Abnahme vor der Übergabe

Checkliste für den Betreuer, bevor die Box an Caren geht (erste Übergabe
15.12.2026, Version **0.2.1.350** auf `box-stabil`). Auch nach jedem Update oder
Umbau wieder durchgehen. Bedienung: `docs/box/CARENDMR_BOX_HANDBUCH.md`,
Einrichtung und Stolpersteine: `docs/box/software/CARENDMR_BOX_PI_EINRICHTUNG.md`.

Datum: ________  Version: ________  geprüft von: ________

## A. Stand der Software (per SSH)

| ✓ | Prüfung | Erwartet |
|---|---|---|
| ☐ | `cd ~/CarenDMR && git status -sb` | Zweig `box-stabil`, keine Änderungen |
| ☐ | Sprachbefehl „Prüfe Update“ (◀ + ▶ halten) | „Kein Update, Version 0.2.1.350 ist aktuell“ |
| ☐ | `systemctl is-active carendmr-box` | `active` |
| ☐ | `systemctl is-enabled carendmr-box` | `enabled` (startet beim Booten) |

## B. Ton (I2S)

| ✓ | Prüfung | Erwartet |
|---|---|---|
| ☐ | `aplay -l` und `arecord -l` | Karte `sndrpigooglevoi` erscheint |
| ☐ | `cat /etc/asound.conf` | keine Datei **oder** nur Kartenname, keine Nummer wie `hw:1,0` |
| ☐ | Web-Verwaltung → Audio | Lautsprecher und Mikrofon gewählt, Probeton hörbar |
| ☐ | Papagei 9990: kurz sprechen | eigene Stimme kommt klar und laut genug zurück |

## C. Neustart und Startansage (der Fehler vom 14.12.)

| ✓ | Prüfung | Erwartet |
|---|---|---|
| ☐ | Neustart über Tasten (Platz 1 + großer Kreis halten) | Ansage „Die Box startet neu …“ |
| ☐ | nach ca. 1 Minute | „Box bereit. Tasten sind aktiv.“, danach Talkgroup verbunden |
| ☐ | Strom ziehen, wieder stecken (Kaltstart) | wieder „Box bereit …“ |
| ☐ | Herunterfahren (großer Kreis 3 s) | Ansage, danach Abschalt-Ton |

## D. Funk

| ✓ | Prüfung | Erwartet |
|---|---|---|
| ☐ | Web-Verwaltung → DMR-Station | Carens Rufzeichen, **7-stellige** DMR-ID, „Verbindung testen“ ok |
| ☐ | Info kurz | sagt Talkgroup und Status |
| ☐ | Empfang auf TG 262 oder 91 | Ton hörbar, + / − ändern die Lautstärke |
| ☐ | Hotlist-Plätze 1–4 | jede Taste wechselt auf die eingetragene TG |
| ☐ | PTT | Vibration beim Drücken und Loslassen, Senden klappt |

## D2. YSF (erst ab 0.2.1.353, sonst überspringen)

| ✓ | Prüfung | Erwartet |
|---|---|---|
| ☐ | X doppelt | „Wechsle zu YSF.“, dann „Netz YSF, Deutschland, Raum 63.“ |
| ☐ | Platz 2, PTT, kurz sprechen | „Echo, Raum 99“; die eigene Stimme kommt zurück |
| ☐ | Info kurz, X kurz | „Netz YSF. Reflektor 26200, Raum …“; Rufzeichen der letzten Station |
| ☐ | X doppelt | zurück: „Netz DMR, Talkgroup …“, DMR-Empfang wieder da |

## E. Tasten und Vibration

| ✓ | Prüfung | Erwartet |
|---|---|---|
| ☐ | `sudo systemctl stop carendmr-box`, dann `.venv/bin/python main.py --box-selftest` → 3 Tasten | alle 12 Tasten werden gemeldet |
| ☐ | Selbsttest 4 Vibration | Modul vibriert |
| ☐ | danach `sudo systemctl start carendmr-box` | Box spricht wieder |

## F. Netz und Fernwartung

| ✓ | Prüfung | Erwartet |
|---|---|---|
| ☐ | großer Kreis dreimal kurz | Box sagt Adresse und IP |
| ☐ | Web-Verwaltung im Browser erreichbar | Anmeldung mit Verwaltungskennwort |
| ☐ | Carens WLAN eingetragen (Handbuch Abschnitt 10) | Box verbindet sich nach Neustart selbst |
| ☐ | Fernwartung (Tailscale), falls eingerichtet | Box aus der Ferne per SSH erreichbar |

## G. Übergabe

| ✓ | Prüfung |
|---|---|
| ☐ | Sicherung: Web-Verwaltung → System → „Einstellungen als Datei speichern“, Datei beim Betreuer ablegen |
| ☐ | Kurzanleitung `docs/box/CarenDMR-Box_Kurzanleitung.pdf` beilegen |
| ☐ | Netzteil beigelegt |
| ☐ | Caren kennt: Einschalten per Stecker, Ausschalten mit großem Kreis 3 s |
