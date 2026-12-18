# Geräte im Vergleich – Box, DigiFunk, PC-Client

Stand 15.12.2026 (0.2.1.375). Alle Geräte nebeneinander, damit nichts durcheinanderkommt.
**Box und DigiFunk sind verschiedene Geräte** und werden strikt getrennt behandelt. Einzelheiten
und Quellen stehen in den Hardware-Blättern:

- Box: `docs/box/hardware/HARDWARE_BOX.md`
- DigiFunk: `docs/digifunk/hardware/HARDWARE_DIGIFUNK.md`
- PC-Client und Pico-Tastenfeld: `docs/pc-client/hardware/HARDWARE_PC_CLIENT.md`

| | CarenDMR-Box | DigiFunk | PC-Client | Pico-Tastenfeld (Zubehör PC) |
|---|---|---|---|---|
| Für wen | Caren (blind) | Sehende | Windows/macOS-Nutzer | Caren am PC |
| Rechner | Raspberry Pi 4B, 1 GB, Lüfter | Raspberry Pi 5, 8 GB, Aktivkühler | vorhandener PC/Mac | Raspberry Pi Pico H (RP2040) |
| System | Pi OS Lite 64 Bit, ohne Desktop | Pi OS 64 Bit mit Desktop | Windows 11, macOS Intel | CircuitPython |
| Anzeige | keine | Elecrow 7" Display-C, Touch | Bildschirm des PCs | Status-LED |
| Ton aus | I2S: MAX98357A + Lautsprecher 3 W / 8 Ω | USB-Soundkarte → PAM8302 → Lautsprecher | Soundkarte des PCs | PWM → PAM8302 → Lautsprecher 3 W / 8 Ω |
| Ton ein | I2S: INMP441 im Mikrofonhalter | Kapsel an der USB-Soundkarte, Yaesu-Mikrofon an RJ45 über Relais | Mikrofon des PCs | – |
| USB-Soundkarte | **nein** | ja | – | – |
| Tasten | 12 Taster (11 + PTT-Leiste) direkt am Pi | 23 Tasten über 2 × MCP23017, PTT, Drehgeber, Ein/Aus an J2 | Tastatur, Screenreader | 13 Taster (12 Funktionen) |
| Rückmeldung | Sprachansagen, Vibration | Bildschirm, 2 LEDs, Ansagen abschaltbar | Screenreader | Ton, Vibration |
| Strom | USB-C 5 V / 5 A | USB-C 5 V / 5 A (27 W) | – | über USB vom PC |
| Gehäuse | 3D-Druck `box2` (`hardware/box/cad/`) | 3D-Druck, L-Tastenfeld (`hardware/digifunk/cad/`), Größe offen | – | 3D-Druck Keilform (`hardware/keypad/cad/`) |
| Software-Zweig | `box-stabil` (nur freigegeben) | `main` | Setup von dk7ee.de | Firmware `hardware/keypad/` |
| Code | `carendmr/box/` | `carendmr/digifunk/` | `carendmr/ui_qt/` | `hardware/keypad/*.py` |
| Platine (KiCad) | nach bestandener Pilotphase geplant | gewünscht (12.12.), Entwurf WM8960 offen | – | nicht geplant |

## DigiFunkPortable (Handgerät, seit 0.2.1.383)

Eigenes Gerät, weder Box noch DigiFunk. Pi Zero 2 W, Pi OS Lite 64 Bit, 3,5"-Touch hochkant
(320 × 480, `/dev/fb1`), USB-Soundkarte (Sabrent AU-MMSA) → PAM8302 → 4-Ω-Lautsprecher,
Elektret-Kapsel, PTT-Mikroschalter an GPIO4, LiPo 4000 mAh mit IP5328P, später LTE A7670E
über UART. Code `carendmr/portable/` (Box-Bedienkern, eigene Hardware-Schicht), Zweig `main`.
Einzelheiten: `docs/portable/hardware/HARDWARE_PORTABLE.md`.
