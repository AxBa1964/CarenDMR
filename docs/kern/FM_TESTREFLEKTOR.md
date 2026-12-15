# Test-SvxReflector auf dem DigiFunk-Pi

Stand 0.2.1.366. Eigener SvxReflector (Original-SvxLink, Debian-Paket) im Heimnetz,
damit der FM-Client (`carendmr/svxreflector`, Kennung CarenFM, Protokoll 2.0) getestet
werden kann, ohne das echte FM-Funknetz zu belasten (Vorgabe DJ1JAY: Tests nur TG 20,
eigener Testreflektor empfohlen). Allgemeines zum FM-Client: `docs/kern/FM_FUNKNETZ.md`.

## Was läuft wo

| Was | Wert |
|---|---|
| Rechner | DigiFunk-Pi 5 (`digifunk.local`, Raspberry Pi OS Trixie) |
| Programm | Paket `svxreflector` 24.02 (Protokoll 2.0, Passwort/HMAC), Dienst `svxreflector` |
| Port | 5300 TCP und UDP; Status `http://digifunk.local:8095/status` (JSON) |
| Talkgroup | 20 |
| Benutzer | `DK7EE-TEST` (PC, Empfang), `DK7EE-SENDER` (Testsender auf dem Pi), `DK7EE-ECHO` (Echo TG 9990), `DK7EE-REF` (Referenzstation Original-SvxLink, ab 0.2.1.366), Gruppe `CarenTest` |
| Echo | TG 9990, Dienst `carendmr-fm-echo` (ab 0.2.1.361) |
| Passwort | zufällig beim Einrichten erzeugt, steht nur auf dem Pi in `/etc/svxlink/svxreflector.conf` und `~/CarenDMR/config/fm_testreflektor.local.json` |
| Vorlage | `packaging/fm_testreflektor.conf` |
| Log | `/var/log/svxreflector` |
| Dashboard | `http://digifunk.local:8096/` – Dienst `carendmr-fm-dashboard` (ab 0.2.1.359) |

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

Opus muss installiert sein (`docs/kern/FM_FUNKNETZ.md`, Schritt 1). Die eigene Datei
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

## Dashboard (ab 0.2.1.359)

`tools/fm_testreflektor_dashboard.py` zeigt im Browser, was im Testreflektor passiert:

- **Jetzt:** wer spricht (Eingang) auf welcher TG und seit wann, und an wen der Ton geht
  (Ausgang = alle Stationen auf derselben TG oder mit dieser TG als Mithör-TG).
- **Verbundene Stationen:** Rufzeichen, TG, Mithör-TGs, Software und Version, Protokoll,
  dazu die vollständige Nodeinfo zum Aufklappen.
- **Zuletzt gehört:** Zeit, Rufzeichen, TG, Dauer, gehört von.
- **Ereignisse:** verbunden, getrennt, TG-Wechsel, spricht, fertig.
- **Reflektor-Log:** die letzten 100 Zeilen aus `/var/log/svxreflector` (Anmeldungen, abgelehnte Zugänge).

Datenquellen nur lokal: Status-Schnittstelle `http://127.0.0.1:8095/status` (einmal pro
Sekunde) und das Log. Der Browser wird per Server-Sent Events sofort aktualisiert. Nur
Python-Standardbibliothek, läuft mit dem System-Python als Benutzer des Pi; das
Einrichtungsskript legt den Dienst `carendmr-fm-dashboard` an. Ist der Reflektor schon
eingerichtet, reicht für das Dashboard:

```bash
cd ~/CarenDMR
git pull
bash packaging/fm_testreflektor_einrichten.sh --installieren
```

Das Passwort bleibt dabei erhalten. Prüfen: `systemctl status carendmr-fm-dashboard --no-pager`.
Bleibt der Log-Kasten leer, ist das Log für den Benutzer nicht lesbar
(`ls -l /var/log/svxreflector`).

## Leitung mitlesen (ab 0.2.1.361)

Der Abschnitt „Leitung“ im Dashboard zeigt, was zwischen Stationen und Reflektor über
Port 5300 läuft – mit Zeit, Richtung (→ Reflektor / ← Reflektor), Station, TCP oder UDP:

- **TCP-Nachrichten** mit Namen und Feldern: ProtoVer, AuthChallenge, AuthResponse, AuthOk,
  ServerInfo, NodeInfo (aufklappbar), SelectTG, TgMonitor, TalkerStart/Stop, NodeJoined/Left,
  Error, Heartbeat (ausblendbar). Challenge und HMAC werden nie angezeigt, nur ihre Länge.
- **UDP-Sprache** je Durchgang zusammengefasst: Pakete, Folgenummern, mittlere Größe, Pakete
  pro Sekunde (50/s bei 20-ms-Rahmen); dazu FlushSamples/AllSamplesFlushed und Heartbeats.

Technik: `tools/fm_testreflektor_mitschnitt.py` liest passiv über einen Linux-Raw-Socket mit
(kein tcpdump, keine Zusatzpakete). Dafür bekommt nur der Dashboard-Dienst die Fähigkeit
`CAP_NET_RAW`; er läuft weiter als normaler Benutzer und greift nicht in den Verkehr ein.
Ohne diese Fähigkeit steht dort „Mitschnitt nicht möglich“, der Rest des Dashboards geht.

## Messung am Reflektor (ab 0.2.1.366)

Die Tabelle „Durchgänge“ im Dashboard misst jede Sendung, die beim Reflektor ankommt –
egal von welcher Station (CarenFM, Echo, Testsender, Referenzstation). Export für das
Prüfprotokoll: `http://digifunk.local:8096/api/durchgaenge.csv` (Semikolon, deutsches Komma).

| Spalte | Bedeutung |
|---|---|
| Spitze dBFS | Opus dekodiert (16 kHz, int16), `20·log10(max abs(x) / 32768)` |
| Mittel dBFS | RMS über den ganzen Durchgang, `20·log10(RMS / 32768)` |
| Dauer, Pakete | erstes bis letztes Audiopaket (+20 ms), Anzahl Pakete |
| verloren | Lücken in den UDP-Folgenummern. Eine Station zählt Audio, Heartbeat und Flush mit einem gemeinsamen Zähler (wie SvxLink); ein Heartbeat mitten im Durchgang ist daher kein Verlust (ab 0.2.1.369). Die Hinweise nennen fehlende Nummern und andere UDP-Nachrichten im Durchgang; echten Verlust meldet auch das Reflektor-Log („UDP frame(s) lost“) |
| Ende | „sauber“ = Station schickt `FlushSamples`; „ohne Flush“ = nach 1 s Ruhe beendet |
| Hinweise | länger als 120 s, Pakete verloren, Ende ohne FlushSamples, Übersteuerung (Spitze ≥ −0,5 dBFS), sehr leise (Mittel < −50 dBFS) |

Gleiche Definition wie die Pegelanzeige im Box-Simulator (Client-Seite), damit beide
Seiten vergleichbar sind. Die Spitze enthält Einschwingvorgänge des Opus-Codecs; für
Vergleiche zählt vor allem das Mittel. Geprüft: Sinus 800 Hz mit Amplitude 6000 ergibt
Spitze ≈ −14,7 und Mittel ≈ −17,7 dBFS (Test `tests/test_fm_testreflektor_pegel_021366.py`).
Braucht `libopus0` auf dem Pi (DigiFunk hat es); ohne Opus steht „ohne Pegel“ da.

**Zielpegel:** nennt Jens (DJ1JAY) – hier wird nichts angenommen. Zum Vergleich dient eine
**Referenzstation mit Original-SvxLink** (`svxlink-server`, Trixie 24.02) an einem anderen
Rechner mit Funkgerät oder Soundkarte, angemeldet als `DK7EE-REF` (steht schon in der
Reflektor-Vorlage, gleiches Passwort). Ausschnitt aus deren `/etc/svxlink/svxlink.conf`
(Schlüssel laut SvxLink-24.02-Vorlage):

```ini
[ReflectorLogic]
TYPE=Reflector
HOSTS=digifunk.local
HOST_PORT=5300
CALLSIGN="DK7EE-REF"
AUTH_KEY="<Passwort aus config/fm_testreflektor.local.json>"
DEFAULT_TG=20
```

Dieselbe Ansage (z. B. die Pieptöne oder ein gesprochener Satz) einmal über die
Referenzstation und einmal über CarenFM senden und die Mittel-Werte in der Tabelle
vergleichen. Alternativ kann ein Sysop mit Original-SvxLink-Relais sich kurz anmelden.

## Echo TG 9990 (ab 0.2.1.361)

`tools/fm_testecho.py` (Dienst `carendmr-fm-echo`) meldet sich als `DK7EE-ECHO` auf TG 9990 an,
nimmt jede Sendung auf (höchstens 60 s) und spielt sie eine Sekunde nach dem Ende zurück –
dieselben Opus-Pakete, ohne Umkodieren. Sendet nur ins Heimnetz. Ausprobieren ohne
PC-Senden: am PC auf TG 9990 hören, auf dem Pi den Testsender auf 9990 schicken – jeder
Durchgang ist dann zweimal zu hören (Original und Echo):

```powershell
cd C:\ABDevelop\CarenDMR
.\.venv\Scripts\python.exe main.py --fm-listen --fm-config config\fm_testreflektor.local.json --tg 9990 --duration 120
```

```bash
cd ~/CarenDMR
.venv/bin/python tools/fm_testsender.py --tg 9990 --durchgaenge 2 --pause 8
```

## Prüfprotokoll für Jens

Vorlage und Ablauf: `docs/kern/FM_PRUEFPROTOKOLL.md`.

## Ergebnis Empfangstest 14.12.2026 (0.2.1.355)

Bestanden: Reflektor 24.02 auf dem DigiFunk-Pi (Trixie), PC (Windows 11) mit
`--fm-listen --fm-config config\fm_testreflektor.local.json`, Testsender auf dem Pi –
3 × 3 Pieptöne am PC gehört. Am PC war vorher Opus nachzuinstallieren
(`docs/kern/FM_FUNKNETZ.md`, Schritt 1: `pacman … mingw-w64-ucrt-x86_64-opus`, DLL in
`C:\msys64\ucrt64\bin`).

## 4. Entfernen

```bash
cd ~/CarenDMR
bash packaging/fm_testreflektor_entfernen.sh
```
