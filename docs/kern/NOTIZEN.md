# CarenDMR – Hintergrundnotizen

Ausführliche Notizen, auf die `docs/offene-punkte.md` verweist. Hier steht
Hintergrund zu offenen Punkten und Ideen, kein Projektstand.

## WLAN am Pi (Befund)

Das Heim-WLAN ist über **netplan** eingerichtet (NM-Profil
`netplan-wlan0-<SSID>`). Eigene Profile `carendmr-<SSID>` können daneben
bestehen; Umschalten trennt kurz – aktive Profile nicht über SSH löschen.

WLAN-Hotspot + Setup-Seite (`http://10.42.0.1:8080`, 0.2.1.155): nicht `--force`
am laufenden Gerät (Aussperr-Gefahr) und Onboarding nicht parallel zum laufenden
Dienst starten (vorher `sudo systemctl stop carendmr-box`).

## Hinweise zu den Tests am Pi

- Knackser: bei „underrun/xrun“ im journal die RX-Ausgabe-Blockgröße im Code erhöhen.
- Piper-Verzögerung: kleineres Modell `de_DE-thorsten-low` oder feste Ansagen vorab
  erzeugen.
- Ein-Strom-Mixer (0.2.1.143) testen mit: Papagei → TG 91 umschalten, während
  einer Ansage umschalten.

## Audio-Gerät: wechselnde Kartennummer

Die I2S-Karte wechselt ihre ALSA-Nummer zwischen Neustarts, auch ohne
USB-Soundkarte (01.12.2026: einmal `hw:1`, einmal nicht). Der gespeicherte
Schlüssel (`stable_key` = Host-API + PortAudio-Name, `carendmr/audio/devices.py`)
enthält bei ALSA vermutlich „(hw:N,0)“ – am Pi prüfen; sonst ist der Ton nach
einem Neustart weg, bis das Gerät in der Web-Verwaltung neu gewählt wird.
Seit 0.2.1.191 vergleicht `match_device` (`carendmr/audio/devices.py`) zuerst
exakt und sonst ohne „(hw:N,M)“ – nur wenn genau ein Gerät passt.

## Mikrofon am Schwanenhals (Befund 01.–02.12.2026)

Am ca. 50-cm-Kabelbündel des Schwanenhalses macht das INMP441 den Verstärker
stumm (Bit-Takt gestört; schon eine Messspitze an Pin 12 genügt). Dasselbe Modul
mit 10–20 cm Kabel läuft; ein loses 60-cm-Einzelkabel stört nicht. Ohne Mikrofon
„schrappt“ der Ton am BCLK-Verteiler. Ideen: Widerstand 33–47 Ω direkt an Pin 12;
Puffer 74HC125/74LVC125 an 3,3 V für SCK (nicht 74AHCT125 – 5 V zerstören das
INMP441). Details: `hardware/box/VERDRAHTUNG_PI4B.md` Abschnitt 4.

## Display und Drehdrückschalter für Sehende (Wunsch)

Umschaltbar, zusätzlich zu Tasten/Ansagen; widerspricht bisher „kein Bildschirm,
kein Drehknopf“ im Box-Konzept – erst entscheiden. Teile vorhanden: Seengreat
„2inch LCD Display CTP“ Rev1.1 (SPI-LCD + kapazitiver Touch über I2C) und
Drehgeber-Modul (GND, +, SW, DT, CLK; + an 3,3 V). GPIO-Bilanz reicht nicht
(ca. 30 > 26 nutzbar, I2S belegt zusätzlich GPIO18–21). Lösung: 12 Tasten über
I2C-Portexpander **CJMCU-2317 (MCP23017)** (VCC 3,3 V, A0–A2 an GND, RESET an
3,3 V, GPA7/GPB7 nicht als Eingang, + 1 Interrupt-Pin); Touch an einem
Zusatz-I2C-Bus per Overlay (z. B. i2c3). Display-Controller und Touch-Chip vorher
im Datenblatt prüfen.

### Variante HDMI-Display (Elecrow 7" Display-C, Wunsch 03.12.2026)

Gekauft: Elecrow „7inch LCD Display-C" Rev3.3, 1024×600, HDMI + kapazitiver
Touch über USB. Handbuch: elecrow.com/download/Elecrow_7_Inch_HDMI_Display-C_User_Manual.pdf.
- Anschluss: HDMI (Pi 4: Micro-HDMI-Adapter/-Kabel nötig) + USB-Kabel zur
  Touch-Buchse (versorgt auch). Zweite Buchse „Power" = nur Strom. **Belegt kein
  GPIO** → kein Konflikt mit I2S/Tasten, Portexpander für das Display unnötig.
- Touch = USB-HID, laut Handbuch „free drive" → CD/Treiber nicht nötig.
- Handbuch-Zeilen für `config.txt` (hdmi_cvt 1024 600 60 6 0 0 0 usw.) gelten nur
  für den alten Firmware-Grafikweg; heutiges Pi OS (KMS) ignoriert sie. Erst ohne
  Zusatz testen (EDID); falls falsch: `video=HDMI-A-1:1024x600@60` in `cmdline.txt`
  – am Pi prüfen, nicht geraten.
- Strom: Handbuch verlangt volle 2 A (für Pi 3); am Pi 4 Netzteil 5,1 V/3 A, Display
  ggf. über eigene Power-Buchse versorgen. Stromaufnahme am Gerät messen.
- Software: gleicher Kern (`build_radio_core`, `OperatingController`), neue
  Touch-Oberfläche als dritte Oberfläche neben Hauptfenster und Easy; Qt-Vollbild
  ohne Desktop (Pi 4 hat 1 GB RAM). Ein Repo, eigene Variante – kein neues Projekt.

## Weitere Digitalnetze (Analyse 29.11.2026)

Entscheidung Nutzer 06.12.2026: **zuerst YSF/C4FM, danach M17.** Gilt für Box und
DigiFunk (`docs/offene-punkte.md`, `docs/offene-punkte-digifunk.md` Punkt 20).
Stand 0.2.1.270: YSF-Empfang (DN) als Konsole, `docs/kern/YSF.md`.

- YSF/C4FM-Reflektoren (UDP 42000, nur Rufzeichen): DN-Modus nutzt AMBE+2 wie DMR
  → vorhandene MD380-Bridge reicht; Bridge-Räume oft mit WIRES-X/BM verbunden.
  Kleinster Aufwand, Kandidat Nr. 1.
- M17 (UDP 17000, nur Rufzeichen): Codec 2, quelloffen, ohne Firmware.
- NXDN (AMBE+2) und P25 (IMBE) technisch möglich, in DE wenig Verkehr.
- D-STAR (DExtra 30001, DPlus 20001, DCS 30051): älterer AMBE-Codec, den die
  MD380-Bridge nicht kann → nur mit DVSI-Stick; REF/DPlus braucht
  Gateway-Registrierung.
- WIRES-X direkt nicht möglich (Yaesu-Hardware), nur über YSF-Brücken.
- Peanut: geschlossenes Netz von PA7LIM, kein Fremdclient vorgesehen.

## Option Raspberry Pi 5 (Stand 29.11.2026)

Nur falls der Pi 4B nicht reicht: 4 × Cortex-A76 2,4 GHz (grob 2–3-mal
schneller), eigener Ein/Aus-Taster mit Anschluss J2 für einen externen Taster →
großer Kreis könnte die Box auch einschalten. Nachteile: Netzteil 5 V/5 A
empfohlen, Aktivkühler nötig, teurer, Anschlüsse anders angeordnet
(USB/Ethernet getauscht) → Gehäuse-Rückwand und Kabelöffnung anpassen. Lochbild
vor dem Umbau nachmessen. Software sollte laufen (gleiche ARM64-Architektur);
Codec-Bridge einmal per `--codec-benchmark` prüfen. Anlass zum Wechsel:
Ansage-Verzögerung oder Knackser auf dem Pi 4B nicht lösbar, oder Einschalten
per Taste gewünscht.

Nachtrag 03.12.2026 (Ausbau „Funkgerät für Sehende" mit Display, mehrere Netze,
Aufnahme/Wiedergabe): Empfehlung **Pi 5 mit 4 GB**. 2 GB reichen für den Funk,
4 GB lassen Luft für eine grafische Oberfläche (Qt) und Aufnahmen; 8 GB unnötig.
Gleiche Software und gleiche 40-polige Stiftleiste (Tasten über gpiozero/lgpio,
Belegung in der Tasten-Konfiguration). Am Pi 5 prüfen: I2S-Overlay
`googlevoicehat-soundcard`, Codec-Bridge (Pi 5 nutzt einen Kernel mit 16-KB-Seiten),
Framebuffer der Statusanzeige.

## Alte Zweige

Vollständig in `main` übernommen, könnten gelöscht werden:
`claude/zen-thompson-f7hq48`, `claude/focused-wright-cyhxwh`,
`ccr-4ba6abf0-m14s9e`, `ccr-d52f5009-z7n7e5`, `claude/relaxed-cray-mnol1i`,
`claude/blissful-faraday-qigm4s` (Notizen stehen in dieser Datei).
`claude/lucid-dirac-3b4o0u` erst nach Übernahme des `KeypadService` (Tastenfeld
am PC, Code-Teil von 0.2.1.93, Nummern dort doppelt vergeben).
