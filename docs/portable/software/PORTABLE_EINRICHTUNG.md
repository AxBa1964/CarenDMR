# DigiFunkPortable – Pi Zero 2 W einrichten

Stand 18.12.2026 (0.2.1.386). Tragbares Handgerät für Sehende: Pi Zero 2 W, 3,5"-Touch
(ILI9486/XPT2046, Steck-HAT), USB-Soundkarte, hochkant gehalten wie ein Handy.
**Eigenes Gerät** – nicht die Box, nicht DigiFunk. Die Bedienlogik ist der Box-Code
(`run_box_keypad`), ausgetauscht wird nur die Hardware-Schicht (`carendmr/portable/`).

Benutzer auf dem Gerät: `axel`, Hostname `digifunk-portable`.

## 1. Grundsystem und Programm

Pi OS Lite 64 Bit (Imager: Hostname, Benutzer, WLAN, SSH). Anmelden:

```powershell
cd C:\ABDevelop\CarenDMR
ssh axel@digifunk-portable.local
```

```bash
sudo apt update
sudo apt install -y git python3-venv alsa-utils libopus0 libportaudio2 espeak-ng fonts-dejavu-core swig python3-dev liblgpio-dev
cd ~
git clone https://github.com/AxBa1964/CarenDMR.git
cd ~/CarenDMR
python3 -m venv .venv
.venv/bin/pip install -r requirements-box.txt
.venv/bin/pip install lgpio gpiozero
```

## 2. Codec-Bridge

Auf dem Zero selbst bauen klappt mit 512 MB nicht; vom DigiFunk-Pi (64 Bit) kopieren:

```bash
cd ~/CarenDMR
scp axel@digifunk.local:CarenDMR/native/libcarendmr_md380_bridge.so native/
.venv/bin/python main.py --codec-benchmark --setup-codec --frames 3000
```

**Messung 18.12.2026:** Kodieren 99 % 12,84 ms (64 % des 20-ms-Rahmens), Dekodieren 99 %
4,69 ms (23 %). Das Programm meldet „zu langsam“, weil es beides zusammenzählt (87,7 %);
beim Funken läuft aber nie beides gleichzeitig. Papagei-Test mit USB-Soundkarte und
Elektret-Kapsel: sauber, ohne Aussetzer. **Ergebnis: Der Zero 2 W reicht.**

## 3. Display (Overlay hochkant, Bild quer)

**Seit 0.2.1.413 (portable Box):** Das Overlay bleibt bei `rotate=0`. Das Programm zeichnet quer
480 × 320 und dreht das Bild selbst (Abschnitt 7). Nicht auf `rotate=90/270` umstellen.

Nur der ältere Treiber (fbtft) zeigt ein Bild; mit `,drm` blieb das Display weiß (24 und
16 MHz geprüft). Das Overlay `piscreen` ist in Pi OS eingebaut (ILI9486 an SPI0, DC GPIO24,
Reset GPIO25, Touch ADS7846 an CE1, Interrupt GPIO17). `rotate=0` = hochkant 320 × 480;
steht das Bild auf dem Kopf, `rotate=180` nehmen.

```bash
grep -q "^dtparam=spi=on" /boot/firmware/config.txt || echo "dtparam=spi=on" | sudo tee -a /boot/firmware/config.txt
sudo sed -i '/^dtoverlay=piscreen/d' /boot/firmware/config.txt
echo "dtoverlay=piscreen,speed=16000000,rotate=0" | sudo tee -a /boot/firmware/config.txt
sudo reboot
```

Prüfen (muss `fb_ili9486` und `320,480` zeigen). Die Nummer `fb0`/`fb1` wechselt;
das Programm sucht das Display selbst über den Namen:

```bash
cat /sys/class/graphics/fb*/name
cat /sys/class/graphics/fb*/virtual_size
```

Damit Anmeldetext und Cursor nicht durch das Bild scheinen:

```bash
sudo systemctl disable --now getty@tty1
sudo sed -i 's/$/ vt.global_cursor_default=0 consoleblank=0/' /boot/firmware/cmdline.txt
cat /boot/firmware/cmdline.txt
sudo reboot
```

`cmdline.txt` muss **eine** Zeile bleiben.

## 4. Touch prüfen

Der Touch dreht nicht mit dem Bild. Die Vorgabe tauscht X/Y (gemessen hochkant 18.12.:
roh oben links ≈ 356/304, oben rechts ≈ 338/3658, unten rechts ≈ 3765/3698). Prüfen:

```bash
cd ~/CarenDMR
.venv/bin/python main.py --portable-touch-test
```

Seit 0.2.1.413 (quer): oben links tippen muss etwa `x=0 y=0` zeigen, unten rechts etwa
`x=479 y=319` und `ptt`. Der Test zeichnet die Bedienoberfläche als Testbild; jedes angetippte Feld wird genannt. Sind Werte vertauscht oder gespiegelt, in `config/portable.local.json`
einstellen (Datei anlegen, nur die abweichenden Werte):

```json
{
  "framebuffer": "",
  "ptt_gpio": 4,
  "touch": {"x_min": 240, "x_max": 3710, "y_min": 290, "y_max": 3860,
            "swap_xy": true, "invert_x": false, "invert_y": false}
}
```

## 5. Ton und Station

```bash
KARTE=$(arecord -l | grep -m1 -i usb | sed 's/^card \([0-9]*\).*/\1/')
alsamixer -c $KARTE
sudo alsactl store
cd ~/CarenDMR
scp axel@digifunk.local:CarenDMR/config/brandmeister.local.json config/
.venv/bin/python main.py --box-web
```

Im Browser `http://digifunk-portable.local:8080`: DMR-Station mit eigener Kennung
`263219803` (Zusatz 03, sonst Konflikt mit DigiFunk), Ein-/Ausgabe = USB-Karte.

## 6. Starten

```bash
cd ~/CarenDMR
.venv/bin/python main.py --portable
```

Bedienung am Bildschirm (Betriebsseite, seit 0.2.1.419 ohne − + und Stumm – dafür gibt es
die Tasten neben dem Display; seit 0.2.1.420 ohne PTT-Feld, gesendet wird mit der Sprechtaste am
Handmikro):

| Feld | Kurz tippen | Halten |
|---|---|---|
| 1–4 | Talkgroup des Platzes wählen | lang: aktive TG auf den Platz speichern |
| TG eingeben (unten links) | Ziffernblock öffnen | – |
| Zuletzt gehört | Liste der Rufer öffnen | – |
| blaues Band beim Blättern | geblätterten Favoriten verbinden | – |
| Menü (oben rechts) | Menü öffnen | – |

**Blättern** (0.2.1.419, wie die CarenDMR-Box): ◀ / ▶ zeigen den vorigen / nächsten Favoriten nur
im blauen Band, **erst OK verbindet**. Ohne Tastendruck endet das Blättern nach 8 s, dann öffnet
OK wieder das Menü.

Menü (seit 0.2.1.432; F1–F4 wählen die ersten vier Knöpfe):

- **Favoriten:** Liste mit „Auf“/„Ab“; antippen verbindet (9990 Papagei automatisch privat).
- **Klang:** Mikrofon, Lautstärke, AGC, Töne, Ansagen, Mikrofontest (siehe Abschnitt 10).
- **Verbindung:** Internet über WLAN/LTE, WLAN- und LTE-Seite.
- **Einstellungen:** System, Betrieb, Tasten.
- **Ausschalten** (rot): zweimal tippen (beim ersten Mal steht „Nochmal = aus“). Fährt wie früher
  „Stumm 3 s“ sauber herunter; erst wenn die grüne Lampe am Zero aus ist, den Schalter aus.
- **Zurück** führt jeweils eine Seite zurück.

Töne beim Senden, Quittung und Verbindung: Vorgabe **leise** (seit 0.2.1.420 Faktor 0,4 nach der
Angleichung, also etwa halb so laut wie vorher; die AGC hatte „leise“ wieder hochgezogen), gespeichert als `"tones": "leise" | "laut" | "aus"` in `config/portable.local.json`.
Sprachansagen: Vorgabe **aus** (`"announcements": true/false`).

Schrift: Ohne `fonts-dejavu-core` nimmt Pillow eine Ersatzschrift; alle Beschriftungen sind
deshalb einfache Zeichen (vorher kamen „−“ und „◯“ als Kästchen).

Die PTT-Taste am Gehäuse (Mikroschalter) hängt an **GPIO4 (Pin 7)** gegen GND.
Ansagen (nur wenn eingeschaltet) kommen über espeak-ng (ohne Piper); bei ausgeschalteten Ansagen
wird gar keine Stimme geladen. Statt Ansagen gibt es Töne (0.2.1.400, Stärke siehe oben):

| Ton | Bedeutung |
|---|---|
| heller Doppelpiep | Verbindung zum BrandMeister-Server steht (Start und nach einem Abriss) |
| tiefer Ton | Verbindung abgerissen (das Gerät verbindet selbst neu) |

Ein Talkgroup-Wechsel piept nicht. Log: `logs/box_keypad.log`.

LTE und WLAN: Abschnitt 9. Autostart: Abschnitt 8.

## 7. Querformat und 9 Tasten (0.2.1.413, portable Box)

Das Bild wird quer (480 × 320) gezeichnet und um **270°** gedreht aufs Display gegeben (seit
0.2.1.414; so steht das Display in der portablen Box, Foto Axel 24.12.: ungedrehte Konsole lief von
unten nach oben). Touch dreht mit. Steht das Bild auf dem Kopf, einmal umschalten (90° ↔ 270°, zeigt danach das
Testbild):

```bash
cd ~/CarenDMR
.venv/bin/python main.py --portable-drehen
```

Die Startmeldungen beim Hochfahren (Konsole) dreht das Programm nicht. Dafür einmalig, passend zur
Drehung: bei 270° `rotate:1` (Vorgabe), bei 90° `rotate:3`. Der Befehl entfernt einen alten Eintrag
und setzt `rotate:1`:

```bash
sudo sed -i 's/ fbcon=rotate:[0-9]//g; s/$/ fbcon=rotate:1/' /boot/firmware/cmdline.txt
cat /boot/firmware/cmdline.txt
sudo reboot
```

Die Datei muss **eine** Zeile bleiben, am Ende genau einmal `fbcon=rotate:1`.

**Tasten prüfen** (meldet je Druck Taste, GPIO und Aktion, Strg+C beendet; vorher `--portable`
beenden):

```bash
cd ~/CarenDMR
.venv/bin/python main.py --portable-tasten-test
```

Lötplan: `docs/portable/hardware/ZUSAMMENBAU_ENTWURF3.md`. Startbelegung:

| Taste | GPIO (Pin) | Aktion | auf der Betriebsseite | im Menü / in Listen |
|---|---|---|---|---|
| F1–F4 | 5, 6, 12, 13 (29, 31, 32, 33) | `fav1`–`fav4` | Platz 1–4 wählen, lang = speichern | Menü: Favoriten, TG eingeben, Zuletzt gehört, Einstellungen; Listen: Zeile 1–4 wählen |
| + / − | 19, 16 (35, 36) | `louder` / `quieter` | lauter / leiser | ebenso |
| ◀ / ▶ | 26, 21 (37, 40) | `prev` / `next` | durch die Favoriten blättern (blaues Band) | Listen: Auf / Ab; TG eingeben: ◀ löscht |
| OK | 20 (38) | `menu` | nach dem Blättern: verbinden, sonst Menü öffnen | zurück; TG eingeben mit Nummer: verbinden |
| PTT (Mikrofon) | 4 (7) | – | senden, solange gedrückt | ebenso |

**Belegung ändern** in `config/portable.local.json` (nur abweichende Einträge). Mögliche Aktionen:
`fav1`–`fav4`, `louder`, `quieter`, `mute` (kurz stumm, 3 s halten = aus), `ptt`, `prev`, `next`,
`menu`, `none`. Andere Pins nur, wenn sie frei sind (nicht Display, LTE, PTT):

```json
{
  "rotation": 90,
  "key_actions": {"F4": "mute"},
  "key_gpios": {"F1": 5}
}
```

Neu starten, damit es gilt.

## 8. Autostart (0.2.1.418)

Der Dienst `carendmr-portable` startet `--portable` beim Einschalten und nach einem Absturz neu.
Menü „Ausschalten“ (zweimal tippen) fährt den Zero sauber herunter. Box und DigiFunk haben eigene Dienste und bleiben
unberührt. Einmal einrichten und gleich starten:

```bash
cd ~/CarenDMR
git pull
sudo bash packaging/install_portable_service.sh
sudo systemctl start carendmr-portable
```

**Vor jedem Test von Hand** (`--portable-tasten-test`, `--portable-touch-test`, `--portable-drehen`,
`--portable`) den Dienst anhalten, sonst sind Display, Tasten und Soundkarte doppelt belegt:

```bash
sudo systemctl stop carendmr-portable
```

Danach wieder starten:

```bash
sudo systemctl start carendmr-portable
```

Nach einem `git pull` neu starten, damit die neue Version läuft:

```bash
cd ~/CarenDMR
git pull
sudo systemctl restart carendmr-portable
```

Status und laufende Ausgaben (Strg+C beendet nur die Anzeige):

```bash
systemctl status carendmr-portable
journalctl -u carendmr-portable -f
```

Autostart ganz abschalten:

```bash
sudo systemctl disable --now carendmr-portable
```

## 9. Internet: WLAN und LTE (0.2.1.421)

Prinzip: Ist ein gespeichertes WLAN da, läuft alles darüber. Fällt es weg, übernimmt LTE (A7670E an
`/dev/serial0`). Kommt das WLAN zurück, geht es wieder darüber. Oben in der Anzeige steht links neben der
Uhr, welcher Weg gerade gilt: **WLAN** (grün), **LTE** (weiß) oder **offline** (rot). Beim Wechsel
verbindet das Gerät DMR selbst neu (kurze Unterbrechung, kein Ton nötig).

So funktioniert es: Der Dienst `carendmr-lte` hält die LTE-Verbindung (pppd) ständig offen und trägt sie
mit Metrik 900 als Internetweg ein. Das WLAN hat bei NetworkManager Metrik 600 und damit Vorrang. Die
WLAN-Verbindungen selbst werden nicht verändert, SSH über WLAN bleibt also erreichbar. Die Handdateien
`/etc/ppp/peers/lte` und `/etc/chatscripts/lte` vom 20.12. bleiben liegen, werden aber nicht mehr benutzt.

Voraussetzung: SIM ohne PIN, serielle Konsole aus (raspi-config → Interface Options → Serial Port:
Login-Shell **nein**, Schnittstelle **ja**), in `config.txt` `enable_uart=1` und `dtoverlay=disable-bt`.

Einrichten (zu Hause, im WLAN):

```bash
cd ~/CarenDMR
git pull
sudo bash packaging/install_portable_internet.sh
```

Anderer Anbieter als Telekom/congstar: APN mitgeben, z. B. `--apn web.vodafone.de`:

```bash
cd ~/CarenDMR
sudo bash packaging/install_portable_internet.sh --apn web.vodafone.de
```

Prüfen (ändert nichts; zeigt Dienst, Wege, DNS und die letzten LTE-Meldungen):

```bash
cd ~/CarenDMR
sudo bash packaging/install_portable_internet.sh --pruefen
```

Test: WLAN am Router oder Handy-Hotspot abschalten. Nach einigen Sekunden steht oben **LTE** und DMR ist
wieder verbunden. WLAN wieder an: oben steht **WLAN**.

Alles zurück auf den Stand vorher:

```bash
cd ~/CarenDMR
sudo bash packaging/install_portable_internet.sh --entfernen
```

Wählt LTE nicht ein, stehen die Gründe in `journalctl -u carendmr-lte -n 50`. Häufig: Modul nicht
eingeschaltet (Taste PWRKEY auf der LTE-Platine), Antenne, SIM-PIN noch aktiv.

## 10. Einstellungen und Update (0.2.1.422)

Klang und Verbindung stehen seit 0.2.1.432 direkt im Menü; Menü → **Einstellungen** enthält System,
Betrieb und Tasten (F1–F3 wählen, OK geht eine Ebene zurück). „TG eingeben“ und „Zuletzt gehört“ gibt es
nur noch auf der Funkseite (mit Tasten: F1–F4 unter Einstellungen → Tasten darauf legen):

| Kachel | Inhalt |
|---|---|
| Klang | Mikrofon (dB, bis +30), Lautstärke, AGC, Töne, Ansagen (Aus / Wesentlich / Alles), Mikrofontest |
| Verbindung | Internet über (WLAN/LTE/offline), aktives WLAN mit IP, LTE-Zustand |
| System | Version, Stand; Update suchen, Einspielen, App neu starten, Gerät neu starten |
| Betrieb | Sendezeit, Vorwarnung, Serverwechsel, Display aus (seit 0.2.1.426) |
| Tasten | F1–F4 frei belegen (seit 0.2.1.426) |

Update wie beim DigiFunk: **Update suchen** fragt GitHub (Zweig `main`), **Einspielen** holt den neuen
Stand (nur Vorspulen) und startet das Programm danach selbst neu. **Gerät neu starten** braucht ein
zweites Tippen. Damit der Geräte-Neustart ohne Kennwort geht, den Autostart einmal neu einrichten
(ergänzt die sudoers-Regel um `systemctl reboot`):

```bash
cd ~/CarenDMR
sudo bash packaging/install_portable_service.sh
```

## 11. WLAN am Gerät (0.2.1.423)

Einstellungen → Verbindung → **WLAN …** zeigt die gespeicherten Netze in ihrer Rangfolge (oben =
bevorzugt, grün = verbunden). Ein Netz antippen (oder F1–F4): Verbinden, Nach oben, Nach unten,
Löschen (zweimal tippen). **Suchen** zeigt die Netze in Reichweite: ein gespeichertes verbindet sofort,
bei einem neuen kommt die Bildschirmtastatur fürs Kennwort (ABC = groß, #+= = Sonderzeichen, ◀ löscht,
OK = weiter), danach „speichern als“ Zuhause, Handy, OV oder Sonstiges (bestimmt Name und Rang).
Gespeichert wird nur, wenn die Testverbindung klappt. Firmen-WLAN (802.1X) geht nicht.

Achtung: Verbinden mit einem anderen Netz trennt eine laufende SSH-Sitzung über das alte WLAN.
Damit der Dienst nmcli ohne Kennwort aufrufen darf, den Autostart einmal neu einrichten
(Abschnitt 10, `install_portable_service.sh`). Ob es ohne diese Regel geht (polkit), ist ungeprüft.

**WLAN nach „Nur LTE“ (0.2.1.431):** „Nur LTE“ schaltet den WLAN-Funk ab (bleibt auch nach einem Neustart aus).
Die WLAN-Seite zeigt dann „WLAN ist aus (Nur LTE)“ und **WLAN einschalten** – das schaltet den Funk ein (Modus
ist danach wieder „Automatisch“), sucht und wartet bis zu 30 s auf die Verbindung mit einem gespeicherten Netz.
Verbinden und Suchen schalten den Funk ebenfalls selbst ein. Fehler erscheinen auf Deutsch als rotes Band unten
(z. B. „Kennwort falsch.“, „Netz nicht in Reichweite.“); ein Tipp blendet es aus.

## 12. LTE und Internet-Modus am Gerät (0.2.1.424)

Einstellungen → Verbindung → **LTE …** zeigt Zustand, APN und die Datenmenge seit dem Einwählen.
Darunter der Modus (grün = aktiv):

| Modus | Wirkung |
|---|---|
| Automatisch | LTE läuft mit, bekanntes WLAN hat Vorrang (Vorgabe) |
| Nur WLAN | LTE-Dienst aus (spart Mobildaten und Akku) |
| Nur LTE | WLAN-Funk aus; trennt SSH über WLAN, deshalb zweimal tippen |

Der Modus bleibt nach einem Neustart erhalten. Die Rechte dafür richtet
`install_portable_internet.sh` ein (Abschnitt 9, nach dem Update einmal erneut ausführen). Empfangsstärke
und Anbieter gehen nicht, solange LTE verbunden ist (das Modul hat nur die eine serielle Leitung). Den APN
ändert `install_portable_internet.sh --apn …`.

Ansagen (0.2.1.425): **Aus** (Vorgabe) spricht nie, **Wesentlich** nur „TG … bereit“ bzw. „verbinde“ und
Fehler (Internet/WLAN weg, BrandMeister antwortet nicht), **Alles** spricht wie die Box (Lautstärke,
Plätze, wer spricht …). Antippen schaltet reihum.

## 13. Betrieb, Tasten, Mikrofontest (0.2.1.426)

**Betrieb:** Sendezeit (0–300 s in 30-s-Schritten, 0 = unbegrenzt), Vorwarnung (kurzer Doppelton 5/10/20/30 s
vor dem Ende, auch bei „Töne aus“ hörbar), automatischer Serverwechsel (Vorgabe aus; antwortet der
BrandMeister-Master gut 40 s nicht, einmal je Start auf den anderen deutschen Master, beim nächsten Start
zurück – ob das Hotspot-Kennwort auf beiden gilt, ist wie beim DigiFunk ungeprüft) und Display aus nach
1/2/5/10 Minuten. Bei Empfang oder Senden bleibt das Bild an; der erste Tipp oder Tastendruck weckt nur.
Das Bild wird schwarz, die Beleuchtung bleibt an (eine Abschaltung über den Treiber ist ungeprüft).

**Tasten:** F1–F4 reihum belegen: Platz 1–4, Stumm, Favoriten, Zuletzt gehört, TG eingeben,
Einstellungen, nichts. Gilt sofort. In Menüs und Listen wählen F1–F4 weiter die ersten vier Einträge.

**Mikrofontest** (Klang): antippen, 3 Sekunden sprechen, dann steht die Spitze in Prozent da
(gut etwa 40–80 %). Es wird dabei nicht gesendet. Der Mikrofonregler geht jetzt bis +30 dB.

## 14. Ausschalten, Neustart, Update: Meldung auf dem Display (0.2.1.430)

- Menü → **Ausschalten** zweimal tippen: Sofort erscheint groß **„Gerät fährt herunter“** mit „Bitte warten.
  Schalter erst ausschalten, wenn die grüne Lampe am Pi aus ist.“ Die Meldung bleibt stehen, bis der Pi aus ist
  (die grüne Lampe blinkt am Ende noch einige Male und geht dann aus; die rote bleibt an, solange Strom da ist).
- Einstellungen → System: **App neu starten** → „Programm startet neu“, **Gerät neu starten** → „Gerät startet
  neu – nicht ausschalten“, nach **Einspielen** → „Update installiert – Programm startet neu“.
- Solange die Meldung steht, bewirken Tippen und Tasten nichts mehr.
- Schneller herunterfahren: systemd wartet nur noch 15 s auf das Programm und 5 s auf die LTE-Verbindung
  (vorher je bis zu 90 s). Dafür beide Skripte einmal erneut ausführen:

```bash
cd ~/CarenDMR
git pull
sudo bash packaging/install_portable_service.sh
sudo bash packaging/install_portable_internet.sh
sudo systemctl restart carendmr-portable
```

Dauer messen: einmal über das Menü ausschalten, wieder einschalten, dann das Ende des vorigen Laufs ansehen
(„Ausschalten aus dem Menü bestätigt“ → „Programm beendet mit Code 42“ → „Herunterfahren beginnt“ → letzte Zeile):

```bash
journalctl -b -1 -o short-precise --no-pager | grep -E "Ausschalten|Programm beendet|Herunterfahren|Stopping|Stopped|Reached target|Timed out" | tail -40
```

Klappt `-b -1` nicht („Specifying boot ID … has no effect“), speichert das Journal nicht über Neustarts; dann einmal:

```bash
sudo mkdir -p /var/log/journal
sudo systemctl restart systemd-journald
```

## 15. Touch kalibrieren (0.2.1.433)

Menü → Einstellungen → **Touch** (mit Tasten: OK → F4 Einstellungen → F4 Touch). Nacheinander erscheinen
fünf rote Kreuze (vier nahe den Ecken, eins in der Mitte) – jedes genau antippen, am besten mit dem
Fingernagel. Danach gelten die neuen Werte **zur Probe**: das grüne Feld antippen. Wird es binnen 15 s nicht
getroffen, kommen die alten Werte zurück (die Kalibrierung kann das Display also nicht unbedienbar machen).
Taste OK bricht jederzeit ab. Gespeichert wird im Abschnitt `touch` von `config/portable.local.json`.

„Menü“ und „Zurück“ oben rechts reagieren seit 0.2.1.433 auf die ganze rechte Kopfzeile bis knapp darunter.

## 16. Stumm-Feld, OK doppelt, Empfang extra, Version (0.2.1.434)

- Funkseite unten Mitte: **Lautsprecher-Feld**. Tippen = Empfang stumm (Feld rot, Lautsprecher
  durchgestrichen), nochmal = laut. Töne und Ansagen bleiben hörbar (z. B. Verbindungsabriss).
  Wieder laut wird es auch mit Lauter/Leiser und bei jedem TG-Wechsel; nach einem Neustart immer laut.
- **OK zweimal schnell** (binnen 0,5 s): von jeder Seite direkt auf die Funkseite. Ein einzelnes OK wirkt wie
  bisher sofort (bestätigen, verbinden, Menü auf, eine Ebene zurück).
- Klang → **Empfang extra**: Aus / +3 dB / +6 dB (Vorgabe +3). Macht den Empfang lauter, ohne zu übersteuern
  (weicher Begrenzer), und nimmt die Bässe unter 300 Hz weg, die der kleine Lautsprecher ohnehin nicht spielt.
  Töne und Ansagen bleiben so laut wie eingestellt. Klingt es bei +6 dB gequetscht: +3 dB nehmen.
- Oben in der Kopfzeile steht klein die Version (z. B. „v434“); die volle Nummer unter Einstellungen → System.

## 17. LTE über USB und Hotspot (0.2.1.436)

Vorbereitet für den Pi 4, wirkt erst mit USB-Kabel. **Ohne Kabel bleibt alles wie bisher**: LTE läuft
über RX/TX (Pin 8/10) mit pppd, WLAN hat Vorrang.

### USB-Kabel (Pi 4 → USB-C der LTE-Platine)

Nur **D+, D- und Masse**, **kein Plus**. Laut Waveshare-Schaltplan hängt die 5 V der USB-C-Buchse direkt
an der 5 V der Platine; die Platine bekommt ihren Strom schon vom 5-V-Verteiler. Das Modul braucht die
USB-5-V nicht zum Erkennen.

| USB-A (Pi) | Ader | USB-C (Platine) |
|---|---|---|
| 1 VBUS | rot | **nicht anschließen** (abkleben/abschneiden) |
| 2 D- | weiß | D- |
| 3 D+ | grün | D+ |
| 4 GND | schwarz | GND |

RX/TX an Pin 8/10 bleiben dran: Sie sind der Rückweg, wenn USB fehlt.

### Einrichten

Einmal (auch ohne Kabel möglich, legt nur die Profile an):

```bash
cd ~/CarenDMR
git pull
sudo bash packaging/install_portable_internet.sh
sudo systemctl restart carendmr-portable
```

Mit gestecktem Kabel das Modul auf USB-Netz umstellen (RNDIS, das Modul startet dabei neu):

```bash
cd ~/CarenDMR
sudo bash packaging/install_portable_internet.sh --usb
```

Danach steht auf der LTE-Seite „Zustand: über USB 192.168.0.x“. pppd über RX/TX wird angehalten,
solange usb0 verbunden ist, und springt ein, wenn usb0 wegfällt. Zurück auf Wählen (PPP):

```bash
cd ~/CarenDMR
sudo bash packaging/install_portable_internet.sh --usb-aus
```

Kommt mit `--usb` kein usb0, statt RNDIS den ECM-Modus probieren: `--usb --ecm`.

### Hotspot

Einstellungen → Verbindung → LTE → **Hotspot** (zweimal tippen). Das WLAN des Pi wird Zugangspunkt
(Netz „DigiFunk-Portable“, Kennwort steht auf der LTE-Seite), Internet kommt über LTE.

- Solange der Hotspot läuft, ist das Gerät in **keinem** anderen WLAN (der Pi 4 hat nur einen
  WLAN-Funk). SSH geht dann über den Hotspot: Handy/Laptop mit „DigiFunk-Portable“ verbinden,
  `ssh axel@10.42.0.1`.
- Ausschalten: anderen Modus tippen (meist „Automatisch“) – das Heim-WLAN verbindet sich wieder.
- Der Hotspot startet **nie** von selbst; nach einem Neustart ist er aus.
- Er verbraucht Mobildaten (Anzeige „Daten“ auf der LTE-Seite).

Erst mit Kabel prüfbar: ob das Modul am USB erscheint (`lsusb`), ob usb0 eine Adresse bekommt, und ob
PPP über RX/TX nach `--usb` noch geht (Rückweg). Alles zeigt:

```bash
cd ~/CarenDMR
sudo bash packaging/install_portable_internet.sh --pruefen
```

## 18. Klang fein, Funkfreunde, Sperrliste, Rückruf, QRZ.com (0.2.1.439)

Abgleich mit dem großen DigiFunk (Axel 26.12.2026). Box unverändert.

**Klang (Menü → Klang)**

- Lautstärke: 20 Stufen zu je 2 dB (Stufe 20 = bisher Stufe 10, Stufe 1 etwa 38 dB leiser). Die gespeicherte
  Lautstärke wird beim ersten Start einmal umgerechnet (gleich laut). AGC und Lautstärke wirken
  nacheinander: jede Stufe macht mit und ohne AGC gleich viel leiser.
- Ansagen laut: 1–10 (3 dB je Stufe, Vorgabe 5). Ansagen werden nicht mehr automatisch angehoben;
  Quittungstöne behalten ihre eigene Einstellung.
- Tiefen und Höhen: −6 … +6 dB (300 Hz / 2 kHz wie DigiFunk).

**Einstellungen → Mikrofon:** Pegel, Mikrofontest, Rauschfilter beim Senden. Der Rauschfilter braucht
einmal das Paket `livekit`, sonst steht dort „nicht installiert“:

```bash
cd ~/CarenDMR
.venv/bin/pip install livekit
sudo systemctl restart carendmr-portable
```

**Einstellungen → Betrieb:** zusätzlich Ansagen (Aus/Wesentlich/Alles), Nachts dunkler (22–6, 21–7,
23–7; Bild auf 35 %), Kurze Durchgänge (unter 1–3 s nicht in „Zuletzt gehört“).

**Einstellungen → Station**

- Standort: Locator eingeben (z. B. JO62QM), BrandMeister bekommt ihn nach dem App-Neustart.
- QRZ.com und QRZ-Schlüssel: Den Logbuch-Schlüssel findet man bei QRZ.com unter
  *My Logbook → Settings → API Access Key* (Form `XXXX-XXXX-XXXX-XXXX`). Am Gerät:
  Einstellungen → Station → QRZ-Schlüssel antippen, eintippen, OK. Er liegt nur in
  `config/qrz_logbook.local.json` und erscheint weder im Protokoll noch auf dem Display.
  Eine Verbindung loggen: Zuletzt gehört → Station antippen → „Ins Logbuch“.
- Freunde melden: Aus / Nur WLAN (Vorgabe) / Immer. Dafür hört das Gerät den weltweiten
  Last-Heard-Strom von BrandMeister mit. Gemessen 26.12.: etwa **36 MB pro Stunde** – deshalb ab Werk
  nur im WLAN; „Immer“ verbraucht unterwegs Mobildaten.
- Funkfreunde, Sperrliste: Listen mit „Neu“ (Rufzeichen oder DMR-ID).

**Menü → Funkfreunde:** Liste; ein Freund lässt sich anrufen, stumm melden oder löschen (zweimal tippen).
Ist ein Freund aktiv, erscheint auf der Funkseite ein lila Band „Funkfreund … auf TG …“ (30 s) mit Ton;
antippen = auf diese TG wechseln.

**Menü → Rückruf:** Rufzeichen oder DMR-ID eingeben → Privatruf. Gibt es mehrere Treffer, kommt eine Auswahl.

**Zuletzt gehört → Station antippen:** Verbinden (TG), Privatruf, Ins Logbuch, Funkfreund, Sperren.
Gesperrte Stationen bleiben stumm und tauchen in „Zuletzt gehört“ nicht auf.

**Verbindungsampel:** Punkt oben mit Antwortzeit zum Server (grün/gelb/rot).

Logbuch im Browser auslesen und als ADIF herunterladen: seit 0.2.1.440 im DigiFunk Studio (Abschnitt 19).

## 19. DigiFunk Studio im Browser (0.2.1.440)

Dasselbe Studio wie beim großen DigiFunk, nur mit den Bereichen, die das Portable hat: Cockpit,
Meine Gruppen, Logbuch (mit ADIF-Download), Funkfreunde, Sperrliste, Einstellungen (Klang, Mikrofon,
Station/QRZ.com, Betrieb, Tasten F1–F4), Tasten (Bild der Front, seit 0.2.1.441), Sicherung (seit 0.2.1.441), Gerät (Verbindung, LTE-Modus, Update, Neustart), Einrichtung
(WLAN), PC-Abgleich und Verlauf (mit Rückgängig). Senden geht nur am Gerät, nie aus dem Browser.

Ein Studio für beide Geräte: Jedes Gerät liefert es selbst aus, beide auf Port 8090 unter eigener
Adresse. Oben im Kopf schaltet „DigiFunk | Portable“ zwischen den Geräten um; „…“ ändert die Adressen
(z. B. die IP, wenn `.local` am Handy nicht klappt).

Einmal nachinstallieren (QR-Code auf dem Display; ohne segno erscheint nur der Zahlencode):

```bash
cd ~/CarenDMR
.venv/bin/pip install segno
sudo systemctl restart carendmr-portable
```

Einschalten und koppeln:

1. Am Gerät Einstellungen → Studio → „Einschalten“ (bleibt gespeichert, ab Werk aus).
2. „Code zeigen“: QR-Code und sechsstelliger Code, 2 Minuten gültig, nur einmal verwendbar.
3. QR-Code mit dem Handy scannen – oder am PC `http://digifunk-portable.local:8090/studio/` öffnen
   und den Code eintippen. Mit Kennwort (seit 0.2.1.444): am Gerät Einstellungen → Studio → „Kennwort“
   oder im Studio unter Einrichtung festlegen, danach anmelden wie beim DigiFunk. Die Anmeldung gilt
   30 Tage, auch nach einem Neustart.

Sicherheit: Das Studio antwortet nur über WLAN, den Hotspot des Geräts oder Kabel – nie über LTE
(`ppp0`/`usb0`). Im Hotspot des Portable: `http://10.42.0.1:8090/studio/` (Adresse steht auch auf der
Code-Seite). Nicht im Studio: Mikrofontest, Standort und QRZ-Schlüssel eintippen (Tastatur am Gerät),
Runden, Spektrum, Aufnahmen, Ausguck.

**Sicherung (0.2.1.441):** Ordner `Pakete/` im Datenordner, jede Nacht eine Sicherung nach
`Pakete/Automatisch/` (die letzten 7). Gerätesicherung = Gruppen, FAV 1–4, Einstellungen und Tasten,
Mikrofon, Funkfreunde, Sperrliste – ohne Station und QRZ-Schlüssel. Pakete vom DigiFunk laden nur die Gruppen.

## 20. Mikrofonklang, Empfangsklang, Rauschfilter, QSO-Maske (0.2.1.442)

**Einstellungen → Mikrofon → Klangprofil, Tiefen, Präsenz, Höhen.** Derselbe Klangregler fürs Senden
wie im Audiofenster am PC (gespeichert in `config/audio_send.local.json`, `tx_audio_tuner`). Profile
Neutral, Klar, Warm, DX; jedes Band −12 … +12 dB in 2-dB-Schritten, ein geändertes Band heißt
„Eigene“. Gegen eine zu helle Modulation: „Warm“ (Tiefen +2, Präsenz −1, Höhen −2) oder die Höhen
weiter absenken. Gilt ab dem nächsten Drücken der PTT; prüfen mit dem Papagei (TG 9990, Privatruf).

**Klang → Tiefen/Höhen (Empfang):** jetzt mit − und +, −12 … +12 dB (3-dB-Schritte), Tiefen bei
500 Hz, Höhen bei 2,5 kHz. Der Regler sitzt hinter der AGC, sie gleicht ihn nicht mehr aus.

**Rauschfilter (Mikrofon):** Bis 0.2.1.441 sah der Filter das leise Signal vor der Mikrofonverstärkung
und schnitt leise Silben weg (abgehackt). Jetzt rechnet er mit dem verstärkten Signal, ohne seinen
eingebauten Tiefenschnitt. Braucht er mehr als die Hälfte der Zeit, sendet der Rest des Durchgangs
ungefiltert und im Protokoll steht „Rauschfilter zu langsam“:

```bash
journalctl -u carendmr-portable --since "30 min ago" --no-pager | grep -i -E "rausch" | tail -20
```

**QSO-Maske:** Spricht jemand, steht rechts im grünen Band **QSO**. Antippen öffnet eine Seite fest auf
diese Station: Bild und Angaben von QRZ.com, Entfernung/Richtung (eigener Standort unter
Einstellungen → Station), „Gearbeitet“ aus dem Logbuch; Knöpfe Ins Logbuch, Privatruf, Funkfreund,
Sperren, QSO beenden. Spricht jemand anderes dazwischen, bleibt die Seite stehen.

Die Angaben kommen aus der QRZ.com-Datenbank (XML) mit Benutzername und Kennwort in
`config/qrz.local.json` – nicht der Logbuch-Schlüssel. Wie viel QRZ.com liefert (Bild, Standort),
hängt vom QRZ-Abo ab. Am einfachsten die Datei vom großen DigiFunk übernehmen:

```bash
cd ~/CarenDMR
scp axel@digifunk.local:CarenDMR/config/qrz.local.json config/qrz.local.json
sudo systemctl restart carendmr-portable
```

Daten: geladen wird erst beim Antippen von „QSO“, je Rufzeichen einmal je Programmlauf – Abfrage
etwa 2–3 KB, Bild höchstens 500 KB (meist 50–300 KB).

## 21. Ruf-Hinweis: Privatruf an dich (0.2.1.443)

Ruft dich jemand **privat** an deiner DMR-ID, während du eine TG hörst, wechselt das Display auf die
Seite „Anruf“: Station, „privat an dich“, Knöpfe **Ja, antworten** (oder F1) und **Nein** (oder F2).
Dazu der Doppelpiep und, wenn Ansagen auf „wesentlich“ oder „alles“ stehen, die Ansage
„DL1ABC ruft dich privat. Antworten?“. Nach 30 Sekunden ohne Antwort gilt Nein. Ja schaltet auf
Privatruf zur Station; gesendet wird erst mit PTT. Gesperrte Stationen fragen nicht.

Den Ruf bringt BrandMeister über die eigene Verbindung – kein Last-Heard-Feed, also keine
Zusatzdaten über LTE. Ein Ruf auf einer Sprechgruppe („DK7EE von DL1ABC“ auf TG 262) lässt sich nicht
erkennen: Die Daten sagen nicht, wen er meint, und das Gerät hört nur eine TG.

## 22. Tasten kurz, lang, zusammen · Aufnahme · YSF · großes Bild (0.2.1.445)

### Tasten

Jede Taste kennt **kurz** (wirkt beim Loslassen), **lang** (0,8 s halten) und **zusammen** (zwei Tasten
innerhalb von 0,4 s drücken). Fest und nicht umbelegbar: + / − (Lautstärke), ◀ / ▶ kurz (blättern),
OK kurz (Menü/bestätigen), OK zweimal (Funkseite), PTT.

| Geste | Startbelegung |
|---|---|
| F1–F4 kurz | Platz 1–4 |
| F1–F4 lang | aktuelle TG dort speichern |
| OK lang | Aufnahme ein/aus |
| ◀ lang | Zuletzt gehört |
| ▶ lang | Favoriten |
| + und − zusammen | AGC an/aus |
| ◀ und ▶ zusammen | DMR/YSF wechseln |
| F1 und F4 zusammen | QSO-Maske |
| F2 und F3 zusammen | nichts |

Umbelegen: Einstellungen → Tasten, oben „Ansicht“ wechselt zwischen „kurz“, „F lang“, „OK/◀/▶ lang“ und
„zusammen“. Gespeichert in `config/portable.local.json` unter `key_gestures`.

### Aufnahme

Start: QSO-Maske → „Aufnahme“ oder OK lang. Oben steht rot **REC mm:ss**; zweimal antippen beendet.
Aufgenommen werden beide Seiten (Gegenstationen und die eigene Aussendung, gesperrte Stationen nicht),
Pausen über 1 s gekürzt, WAV 8 kHz mono mit Marken-Datei (`.txt`, für Audacity) im Ordner
`Mitschnitte`. Etwa 58 MB pro Stunde Dauerbetrieb, höchstens 4 Stunden je Aufnahme.
Schutz der SD-Karte: Start nur mit mindestens 1 GB frei, Ende bei 500 MB Rest, Ordner höchstens 2 GB.
Gelöscht wird nie automatisch. Neustart und Ausschalten schließen die Datei sauber ab.

### YSF (C4FM)

Wechsel DMR ↔ YSF: Menü → „Zu YSF“/„Zu DMR“, Tipp auf das Netz-Schild oben links oder ◀ und ▶ zusammen.
Im YSF-Menü stehen „Reflektor“ (suchen nach Nummer oder Name, dann Raum wählen) und „Raum“ (Räume des
aktuellen Reflektors). Gewählte Reflektor/Raum-Paare landen in den YSF-Favoriten (eigene Liste,
vorbelegt 26200 Deutschland und Echo). QSO-Maske, Aufnahme und Logbuch gehen auch dort; Privatruf
nicht. Solange YSF läuft, ist das Gerät bei BrandMeister abgemeldet: Ruf-Hinweis und Funkfreunde ruhen.

### Großes Bild

In der QSO-Maske das Bild antippen: es wird groß (262 × 274), noch einmal antippen macht es klein.
Kein zusätzlicher Datenverkehr, das Bild ist schon geladen.

**Seit 0.2.1.446 im Studio:** Tasten mit kurz, lang und „zusammen drücken“ belegen (wie am Gerät), Aufnahmen
aus `Mitschnitte/` anhören, herunterladen und löschen, YSF: Netz umschalten, YSF-Gruppen pflegen und wählen
(Räume am Gerät).

## 23. Texte passen in die Knöpfe · Zeichen zum Ausschalten (0.2.1.447)

**Texte:** Ist ein Text zu lang für seinen Knopf oder läuft er über den Bildrand, wird er kleiner
(bis 60 % bzw. 11 Punkt) und erst dann hinten mit „..“ gekürzt. Kürzere Knöpfe in der QSO-Maske:
„Loggen“ (+ QRZ) statt „Ins Logbuch“, „Stopp REC“ statt „Aufnahme stopp“. Ein Test prüft alle Seiten.

**Ausschalten:** Menü → Ausschalten (zweimal tippen). Ansage: „Das Gerät fährt herunter. Nach dem
Doppelton ausschalten.“ (nicht mehr der Box-Text). Das Display zeigt rot „Gerät fährt herunter“ und
bleibt so stehen – die Konsole wird vom Display gelöst, kein Flackern und kein Text mehr.
Ganz am Ende, wenn das System die Karte nur noch lesend eingehängt hat, wird das Display
**ganz grün „Jetzt ausschalten“** und es kommt ein **Doppelton**. Erst dann den Schalter umlegen.

Technik: Das Programm legt beim Start Bild, Ton und Displaynamen in `config/ausschalten/` ab.
`install_portable_service.sh` kopiert `packaging/portable_ausschalten.sh` nach
`/usr/lib/systemd/system-shutdown/carendmr-portable.shutdown` (läuft ohne Python ganz am Ende) und
erlaubt `… carendmr-portable.shutdown konsole` per sudo. Einmal ausführen:

```bash
cd ~/CarenDMR
git pull
sudo bash packaging/install_portable_service.sh
sudo systemctl restart carendmr-portable
```

Ungeprüft am Gerät: ob das grüne Bild nach dem Abschalten stehen bleibt oder das Display danach doch
weiß wird (Beleuchtung hängt fest an 5 V). Weiß **nach** Grün und Doppelton heißt: Pi ist aus.
Bei Neustart (Einstellungen → System) passiert nichts davon.

## 24. LTE: Auflegen vor dem Wählen · Empfangsbalken · „LTE prüfen“ · Protokoll (0.2.1.448)

Einmal das Internet-Skript erneut ausführen (neues Wählskript, Helfer und sudoers-Regel):

```bash
cd ~/CarenDMR
git pull
sudo bash packaging/install_portable_internet.sh
sudo systemctl restart carendmr-portable
```

- **Auflegen vor dem Wählen:** Das Wählskript schickt zuerst `+++` und `ATH`. Hängt das Modul nach einem
  harten Abbruch noch in der alten Datenverbindung, nimmt es so wieder Befehle an.
- **Balken hinter „LTE“** (oben): Empfang wie beim Handy, 4 Stufen aus `AT+CSQ`
  (unter 10 = 1, 10–14 = 2, 15–19 = 3, ab 20 = 4 Balken; 99 = kein Empfang). **Grau** heißt: Wert der
  letzten Einwahl oder von „LTE prüfen“, nicht live. Über RX/TX belegt die Einwahl die einzige Leitung
  zum Modul. Mit USB-Kabel (`/dev/ttyUSB1`) werden die Balken farbig und alle 30 s aktualisiert.
- **Einstellungen → Verbindung → LTE → „LTE prüfen“:** hält LTE etwa 20 s an, fragt SIM, Empfang (dBm),
  Netz und Band, Anbieter, Anmeldung und APN ab und zeigt „LTE in Ordnung“ oder die wahrscheinliche
  Ursache (zum Beispiel „kein Empfang: Antenne an der LTE-Buchse?“). Danach wählt LTE wieder ein.
- **Protokoll:** Wegwechsel („Internet: WLAN → LTE“) und das Ergebnis der Neuanmeldung bei BrandMeister
  stehen jetzt in `logs/box_keypad.log` und im Journal:

```bash
grep -E "Internet:|Neuanmeldung|LTE prüfen" ~/CarenDMR/logs/box_keypad.log | tail -20
```

Ungeprüft am Gerät: ob der A7670E `+++` und `ATH` wie erwartet beantwortet und ob chat den Empfang in
`/run/carendmr-lte.report` schreibt (sonst bleiben die Balken leer, bis „LTE prüfen“ lief).

