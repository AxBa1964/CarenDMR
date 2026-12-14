# Test-SvxReflector auf dem DigiFunk-Pi

Stand 0.2.1.355. Eigener SvxReflector (Original-SvxLink, Debian-Paket) im Heimnetz,
damit der FM-Client (`carendmr/svxreflector`, Kennung CarenFM, Protokoll 2.0) getestet
werden kann, ohne das echte FM-Funknetz zu belasten (Vorgabe DJ1JAY: Tests nur TG 20,
eigener Testreflektor empfohlen). Allgemeines zum FM-Client: `docs/FM_FUNKNETZ.md`.

## Was läuft wo

| Was | Wert |
|---|---|
| Rechner | DigiFunk-Pi 5 (`digifunk.local`, Raspberry Pi OS Trixie) |
| Programm | Paket `svxreflector` 24.02 (Protokoll 2.0, Passwort/HMAC), Dienst `svxreflector` |
| Port | 5300 TCP und UDP; Status `http://digifunk.local:8095/status` (JSON) |
| Talkgroup | 20 |
| Benutzer | `DK7EE-TEST` (PC, Empfang), `DK7EE-SENDER` (Testsender auf dem Pi), Gruppe `CarenTest` |
| Passwort | zufällig beim Einrichten erzeugt, steht nur auf dem Pi in `/etc/svxlink/svxreflector.conf` und `~/CarenDMR/config/fm_testreflektor.local.json` |
| Vorlage | `packaging/fm_testreflektor.conf` |
| Log | `/var/log/svxreflector` |

DigiFunk bleibt unberührt: Der Reflektor nutzt kein Audio, keine GPIO und keinen
DigiFunk-Dienst. DigiFunk belegt 8080 (Verwaltung) und 8090 (Studio) – daher 8095 für
den Status. Das Paket legt nur den Systembenutzer `svxlink` an.

**Versionen (geprüft 14.12.2026):** Bookworm liefert 19.09.2 (SvxReflector 1.0.2) – der
spricht nur Protokoll 1.0 und lehnt CarenFM ab („Unsupported protocol version 2.0“).
Trixie liefert 24.02 (Protokoll 2.0) – passt. Ab SvxLink 25.05 gibt es Protokoll 3.0
mit TLS, 2.0-Clients werden dort weiter angenommen. Für einen Bookworm-Rechner baut das
Skript mit `--aus-quellcode` SvxLink 24.02 nach `/opt/carendmr-svxreflector`
(Dienst `carendmr-fm-testreflektor`) – dieser Weg ist noch nicht erprobt.

## 1. Einrichten (auf dem Pi, per SSH)

```bash
cd ~/CarenDMR
git pull
bash packaging/fm_testreflektor_einrichten.sh
```

Ohne Zusatz wird nur geprüft (Paketversion, freie Ports, was apt installieren würde,
DigiFunk-Dienste) – es wird nichts verändert. Dann:

```bash
cd ~/CarenDMR
bash packaging/fm_testreflektor_einrichten.sh --installieren
```

Am Ende steht der Inhalt für die Zugangsdatei des PCs (mit Passwort). Erneutes Ausführen
behält das Passwort.

## 2. PC vorbereiten

Opus muss installiert sein (`docs/FM_FUNKNETZ.md`, Schritt 1). Die eigene Datei
`config\fm_funknetz.local.json` bleibt unverändert; der Test nutzt eine eigene Datei:

```powershell
cd C:\ABDevelop\CarenDMR
notepad config\fm_testreflektor.local.json
```

Den Block aus Schritt 1 hineinkopieren und speichern (gitignored, wird nie eingecheckt).

## 3. Empfangstest

Am PC empfangen:

```powershell
cd C:\ABDevelop\CarenDMR
.\.venv\Scripts\python.exe main.py --fm-listen --fm-config config\fm_testreflektor.local.json --duration 120
```

Gleichzeitig auf dem Pi (zweites SSH-Fenster) den Testsender starten:

```bash
cd ~/CarenDMR
.venv/bin/python tools/fm_testsender.py
```

Der Testsender meldet sich als `DK7EE-SENDER` an und schickt drei Durchgänge mit je
drei Pieptönen (800 Hz, leise) auf TG 20. Er sendet nur an Adressen im Heimnetz und nie
ins FM-Funknetz. Erwartet am PC: „DK7EE-SENDER spricht (Talkgroup 20)“, Pieptöne aus
dem Lautsprecher, am Ende Audiopakete > 0 und keine Dekodierfehler.

Prüfen auf dem Pi:

```bash
systemctl status svxreflector --no-pager
sudo tail -n 30 /var/log/svxreflector
curl -s http://localhost:8095/status
```

## Ergebnis Empfangstest 14.12.2026 (0.2.1.355)

Bestanden: Reflektor 24.02 auf dem DigiFunk-Pi (Trixie), PC (Windows 11) mit
`--fm-listen --fm-config config\fm_testreflektor.local.json`, Testsender auf dem Pi –
3 × 3 Pieptöne am PC gehört. Am PC war vorher Opus nachzuinstallieren
(`docs/FM_FUNKNETZ.md`, Schritt 1: `pacman … mingw-w64-ucrt-x86_64-opus`, DLL in
`C:\msys64\ucrt64\bin`).

## 4. Entfernen

```bash
cd ~/CarenDMR
bash packaging/fm_testreflektor_entfernen.sh
```
