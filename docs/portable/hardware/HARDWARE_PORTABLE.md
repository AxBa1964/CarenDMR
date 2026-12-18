# DigiFunkPortable – Hardware-Blatt

Stand 18.12.2026 (0.2.1.383). Eigenes Gerät, getrennt von Box und DigiFunk.

| Baustein | Teil | Stand |
|---|---|---|
| Rechner | Raspberry Pi Zero 2 W (WH) | geprüft, reicht (Codec-Messung, Papagei) |
| Display | APKLVSR 3,5" SPI-Touch 480 × 320, ILI9486 + XPT2046, Steck-HAT | läuft mit `dtoverlay=piscreen,speed=16000000,rotate=0` (hochkant) |
| Ton | USB-Soundkarte Sabrent AU-MMSA an der inneren Micro-USB-Buchse (OTG) | geprüft; 90°-Stecker knickt zur Platine, anderer Winkel nötig |
| Lautsprecher | PAM8302 + 4-Ω-Lautsprecher am Kopfhörerausgang | vorhanden |
| Mikrofon | Elektret-Kapsel am Mikrofoneingang | geprüft (Pegel per `alsamixer`) |
| PTT | Hebel-Mikroschalter 12,8 × 5,8 mm (C+NO) unter gedruckter Seitentaste, GPIO4/Pin 7 gegen GND | offen |
| Akku | LiPo 3,7 V 4000 mAh 124065 (40 × 65 × 12 mm) mit Schutzplatine | offen |
| Laden/5 V | IP5328P-Powerbank-Platine 65 × 32,5 mm | offen: startet der Zero neu, wenn das Ladekabel eingesteckt wird? |
| Ein/Aus | KCD11-Mini-Wippe (Ausschnitt 14,8 × 10,3 mm) im 5-V-Ausgang der IP5328P; Akku bleibt fest an der IP5328P | entschieden 16.12. |
| LTE | A7670E Cat-1 (Coolwell, Zero-Format, GNSS) an UART (GPIO14/15, Pin 8/10) und 5 V | offen; UART des Moduls 1,8 V → Pegelwandler auf der Platine prüfen, 1000-µF-Elko an 5 V |

## Belegte Pins

Display: SPI0 (GPIO7–11), GPIO17 (Touch-Interrupt), GPIO22, GPIO24 (DC), GPIO25 (Reset).
Frei genutzt: GPIO4 (PTT), GPIO14/15 (LTE-UART). Die Box-Belegung (Tasten, Vibration an GPIO7)
gilt hier **nicht**; das Programm belegt nur die PTT. Weil das Display die ganze Leiste
abdeckt, werden PTT, UART und 5 V/GND unten am Zero angelötet.

## Weg zur Platine

Noch offen: erst Gehäuse-Prototyp (3D-Druck) mit Akku, IP5328P und LTE, dann entscheiden.
