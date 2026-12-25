# DigiFunkPortable – Verdrahtung Tisch-Prototyp (Pi Zero 2 W)

Stand 0.2.1.401 (20.12.2026, wie gebaut). Wunsch Axel: erst die ganze Technik auf dem Tisch als Prototyp
zusammenbauen und einrichten, dann das Gehäuse. Vier Stufen, jede einzeln testen, bevor die
nächste kommt. Teile und Maße: `HARDWARE_PORTABLE.md`. Zeichnungen erzeugt
`hardware/portable/verdrahtung_zeichnen.py`.

**Übersicht – was wohin gelötet wird:**

![Übersicht](../../../hardware/portable/verdrahtung_uebersicht.png)

**Pinleiste am Zero, Stand 0.2.1.417 (mit Tasten und RJ45-PTT)** – von der Stiftseite (Display abgezogen,
Tastendrähte vorn auf 29–40) und von unten (Lötseite, gespiegelt):

![Stiftseite](../../../hardware/portable/verdrahtung_pinleiste_vorn.png)

![Lötseite](../../../hardware/portable/verdrahtung_pinleiste.png)

## Grundsätze

- Das Display steckt oben auf der Leiste. Alle Drähte werden **unten am Zero** an die Lötpunkte
  der Leiste gelötet. Von unten ist die Leiste gespiegelt: Pin 1 hat das **eckige Lötauge**.
- Vor jedem ersten Einschalten 5 V gegen GND mit dem Messgerät auf Kurzschluss prüfen.
- Stufe 1–3: Strom wie bisher über das Netzteil an der äußeren Micro-USB-Buchse (PWR).
  Ab Stufe 4: **kein Netzteil mehr** am Zero, sonst arbeiten Netzteil und IP5328P gegeneinander.
- Farben in den Zeichnungen zeigen die Art des Anschlusses, nicht die Kabelfarbe.

## Drähte am Zero – nur einmal löten

Jeder Lötpunkt am Zero wird **nur einmal** gelötet: alle 4 Drähte in einer Sitzung, gleich in
Endlänge **12 cm** (nach Gehäuseentwurf je Weg höchstens etwa 9 cm, Rest wird gefaltet). Gekürzt und
verbunden wird später nur am anderen Ende (Schalter, LTE-Platine, Verteiler). Silikonlitze:

| Zero-Pin | wohin | Farbe (Vorschlag) | Litze |
|---|---|---|---|
| 7 | PTT (NO, Schalter-Mitte) | lila (gelötet 19.12.) | 28 AWG |
| 9 | PTT (C, GND) | gelb (gelötet 19.12.) | 28 AWG |
| 8 | LTE RX (Stiftleiste) | grün | 28 AWG |
| 10 | LTE TX (Stiftleiste) | blau | 28 AWG |

Strom bekommen LTE-Platine und Verstärker **nicht vom Zero**, sondern vom **5-V-Verteiler** (Axel 19.12.).
**Wie gebaut (20.12.):** Auch der Zero bekommt seinen Strom vom Verteiler, aber über ein **Micro-USB-Kabel an
der äußeren Buchse (PWR)** – Pin 4 und 6 sind **nicht** gelötet. Am Zero hängen nur 4 Drähte (Pin 7, 8, 9, 10);
Pin 2, 4, 6 und 14 bleiben frei.

### 5-V-Verteiler

Zwei Lötstützpunkte (oder ein Stück Lochrasterplatine mit zwei Bahnen), je **5 Anschlüsse**:

| Punkt | Bahn + (rot) | Bahn − (schwarz) |
|---|---|---|
| 1 rein | vom Ein/Aus-Schalter (Stufe 4) | vom USB-A-Ausgang der IP5328P, Minus (Stufe 4) |
| 2 | Zero (Micro-USB-Kabel an PWR, +) | Zero (Micro-USB-Kabel an PWR, −) |
| 3 | PAM8302 VIN | PAM8302 GND |
| 4 | LTE 5V (Dupont) | LTE GND (Dupont) |
| 5 | Reserve | Reserve |

Alle Stromdrähte 0,14 mm². Der Elko 1000 µF sitzt am LTE-Ende zwischen 5V und GND (Minus an GND),
kurz vor den Dupont-Steckern. Bis Stufe 3 versorgt das Netzteil den Zero direkt an der PWR-Buchse; ab Stufe 4
kommt der Strom vom Akku über Schalter und Verteiler per Micro-USB-Kabel an die PWR-Buchse.

0,14 mm² bei 12 cm: rund 15 mΩ je Draht, bei 3 A Spitze (Zero + LTE über den Verteiler) etwa 0,1 V Abfall hin und
zurück – ausreichend, Leitungen nicht länger machen.

Ablauf: Display abziehen, Zero ohne Strom → Drähte abisolieren (2 mm) und vorverzinnen →
je Punkt 2–3 s bei etwa 330 °C → ohne Strom auf Brücken prüfen (Nachbarpunkte, 5 V gegen GND) →
Display aufstecken, Probelauf → freie Drahtenden einzeln isolieren bis zu ihrer Stufe.
PTT-Taster: lila und gelb am Schalter, gleich in Endlänge direkt an Pin 7 und 9 (ein Schalter hat keine
Polung; vertauscht ginge es auch). Durchgangstest 19.12.: Display-Buchsen 7, 8, 10 haben keine Verbindung (frei zum Anlöten).

## Pinbelegung

| Pin | Signal | Anschluss |
|---|---|---|
| 2 | 5 V | frei (LTE-Strom kommt vom Verteiler) |
| 4 | 5 V | frei (Zero-Strom über Micro-USB PWR) |
| 6 | GND | frei |
| 7 | GPIO4 | PTT-Taster NO |
| 8 | GPIO14 (TX) | LTE-Stiftleiste RX |
| 9 | GND | PTT-Taster C |
| 10 | GPIO15 (RX) | LTE-Stiftleiste TX |
| 14 | GND | frei |

Vom Display belegt (nicht anlöten): 1, 11, 15, 17, 18, 19, 21, 22, 23, 24, 26.

## Stufe 1 – PTT-Taster

Mikroschalter laut Herstellerzeichnung: **C – NO – NC** (NO in der Mitte).
C an **Pin 9** (GND), NO an **Pin 7** (GPIO4), NC bleibt frei.

```bash
cd ~/CarenDMR
git pull
.venv/bin/python main.py --portable
```

Prüfen: Taster gedrückt halten → sendet wie PTT auf dem Display; loslassen → Empfang.

## Stufe 2 – Lautsprecher

- 5-V-Verteiler bauen (siehe oben). Der Zero bleibt bis Stufe 4 am Netzteil (PWR-Buchse).
- PAM8302: VIN und GND an den Verteiler; A+ an die Spitze, A− an die Masse des grünen
  Kopfhörer-Ausgangs der Sabrent (Klinkenstecker mit Litze); Lautsprecher an + und − des PAM8302
  (Lautsprecher nie an Masse). Lautsprecherdrähte: **weiß (+)**, **grau (−)**.
- Sabrent bleibt über OTG an der **inneren** Micro-USB-Buchse, Mikrofon an der rosa Buchse.

Prüfen: Papagei TG 9990 mit `--portable` (Menü → Favoriten → 9990), Antwort aus dem Lautsprecher.
Zu leise/zu laut: Poti am PAM8302 bzw. `alsamixer`.

## Stufe 3 – LTE (Waveshare A7670X)

Angeschlossen wird an die **6-polige Stiftleiste** an der Seite der LTE-Platine (Beschriftung
5V, GND, RX, TX, PWR, VBAT) mit **Dupont-Steckern** (gecrimpt) – an der LTE-Platine wird nicht
gelötet (Axel 19.12.). Die lange 40-polige Buchsenleiste wird nicht benutzt. Am Zero gelten die
Drähte aus der Drahtliste:

| LTE-Stiftleiste | Zero | Zweck |
|---|---|---|
| 5V | Verteiler + | 5 V, rot 0,14 mm² |
| GND | Verteiler − | GND, schwarz 0,14 mm² |
| RX | Pin 8 (TX, grün) | Zero sendet → Modul empfängt |
| TX | Pin 10 (RX, blau) | Modul sendet → Zero empfängt |
| PWR | frei | Einschalttaste (PWRKEY), später ggf. an einen GPIO |
| VBAT | **frei lassen** | nicht einspeisen |

RX und TX sind **gekreuzt**, wenn die Beschriftung aus Sicht des Moduls gilt (üblich). Antwortet
das Modul beim AT-Test nicht, die beiden Stecker an der LTE-Platine tauschen – das schadet nichts.

Elko 1000 µF direkt am LTE-Ende zwischen 5V- und GND-Draht (Minus an GND). SIM einlegen,
LTE-Antenne anschrauben. Pegel: Pegelwandler TXB0104 auf der Platine (Waveshare-Schaltplan).

```bash
sudo raspi-config nonint do_serial_cons 1
sudo raspi-config nonint do_serial_hw 0
echo "dtoverlay=disable-bt" | sudo tee -a /boot/firmware/config.txt
sudo apt install -y minicom
sudo reboot
```

Nach dem Neustart die Taste **PWRKEY** auf der LTE-Platine kurz drücken, ca. 10 s warten:

```bash
minicom -D /dev/serial0 -b 115200
```

Nacheinander `AT`, `AT+CPIN?`, `AT+CSQ`, `AT+CREG?` (je Enter). Erwartet: `OK`, `READY`,
Signalwert über 10, Registrierung `0,1` oder `0,5`. Beenden: Strg+A, dann X.
Die Baudrate 115200 ist die übliche Vorgabe der A7670-Module – antwortet nichts, die Antworten
und den Aufbau melden. Internet über LTE (PPP) folgt als eigener Schritt.

## Stufe 4 – Akku, Laden, Ein/Aus

- **Netzteil vom Zero abziehen.**
- Akku an **B+ / B−** der IP5328P (Polung prüfen).
- 5 V gibt die IP5328P nur an der **USB-A-Buchse** aus (Micro-USB/USB-C sind Eingänge). USB-A-Kabel mit
  **nur Plus und Minus** (Datenleitungen offen, sonst schaltet die Platine auf Schnellladen mit 9 V).
  Plus über den **KCD11** an Verteiler +, Minus an Verteiler −.
- Zero: Micro-USB-Kabel vom Verteiler an die äußere Buchse **PWR**.

Prüfen:

1. Schalter ein → Zero startet, Display kommt.
2. Schalter aus → alles aus.
3. Im Betrieb Ladekabel an USB-C einstecken → **bleibt der Zero an?** Ergebnis melden.
4. Unter Last (PTT 30 s, LTE an) Spannung am Verteiler messen: sollte über 4,9 V bleiben.

```bash
vcgencmd get_throttled
```

`throttled=0x0` = keine Unterspannung.

## Abhakliste

- [ ] Stufe 1 PTT
- [ ] Stufe 2 Lautsprecher
- [ ] Stufe 3 LTE (AT-Antworten)
- [ ] Stufe 4 Akku, Schalter, Laden im Betrieb, `get_throttled`
