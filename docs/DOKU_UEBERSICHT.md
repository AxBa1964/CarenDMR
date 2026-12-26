# CarenDMR – Was liegt wo (Doku-Übersicht)

Stand 15.12.2026 (0.2.1.375). Eine Seite zum Zurechtfinden. CarenDMR besteht aus drei
Bausteinen auf einem gemeinsamen Kern. **Box und DigiFunk sind verschiedene Geräte**
und werden strikt getrennt behandelt (DigiFunk-Konzept, „Nichts kaputt machen“).

Die Doku liegt je Baustein in einem eigenen Ordner, darin getrennt **Software** und
**Hardware**:

```text
docs/
  DOKU_UEBERSICHT.md      diese Seite
  GERAETE_VERGLEICH.md    alle Geräte nebeneinander
  offene-punkte.md        offener Stand Box, PC, FM
  offene-punkte-digifunk.md
  box/        Handbuch, Konzept, Abnahme   + software/  + hardware/
  digifunk/   Konzept, Ideen               + software/  + hardware/
  pc-client/                                 software/  + hardware/
  portable/   DigiFunkPortable (Handgerät)   software/  + hardware/
  kern/       Architektur, Netze, Codec, Entwicklung (+ technical-design/)
  archiv/     Überholtes (Word, alte Roadmap, Messberichte, Entwürfe)
  bilder/     Bilder für Anleitungen
hardware/     CAD, Zeichnungen, Firmware je Gerät (box, digifunk, portable, keypad, mikrofon, labor)
```

| Baustein | Für wen | Hardware | Zweig für das Gerät |
|---|---|---|---|
| **CarenDMR-Box** | Caren (blind) | Raspberry Pi 4B, Ton über I2S an der Steckleiste (MAX98357A + INMP441), 12 Tasten | `box-stabil` (nur freigegebene Versionen) |
| **DigiFunk** | Sehende | Raspberry Pi 5, Display, Drehgeber, eigene Tasten | `main` |
| **PC-Client** | Windows/macOS | PC, optional Pico-Tastenfeld | Setup von dk7ee.de |
| **DigiFunkPortable** | Sehende, unterwegs | Pi Zero 2 W, 3,5"-Touch hochkant, USB-Soundkarte, Akku, später LTE | `main` |

Vergleich aller Geräte: `docs/GERAETE_VERGLEICH.md`. Entwickelt wird alles in `main`. Die Box
bekommt einen Stand erst nach Pi-Test und `tools/box_freigeben.py`.

## CarenDMR-Box (`docs/box/`)

| Was | Wo |
|---|---|
| Handbuch für Caren und Betreuer | `docs/box/CARENDMR_BOX_HANDBUCH.md`, Kurzfassung `docs/box/CarenDMR-Box_Kurzanleitung.pdf` (erzeugt mit `packaging/make_box_kurzanleitung.py`) |
| Konzept und Entscheidungen | `docs/box/CARENDMR_BOX_KONZEPT.md` (enthält auch überholte Entwicklungsstände, gekennzeichnet) |
| Abnahme vor Übergabe | `docs/box/CARENDMR_BOX_ABNAHME.md` |
| **Software:** Pi einrichten, Stolpersteine | `docs/box/software/CARENDMR_BOX_PI_EINRICHTUNG.md` (Abschnitt 13: bekannte Fehler) |
| **Software:** Spracherkennung | `docs/box/software/CARENDMR_BOX_SPRACHERKENNUNG.md` |
| **Software:** Simulator am PC (Bedienung ohne Hardware testen) | `docs/box/software/BOX_SIMULATOR.md`, `start_box_sim.bat`, Code `carendmr/box/simulator/` |
| **Software:** Simulator als Windows-ZIP für FM-Prüfer (ohne Python) | `docs/box/software/CarenFM-Simulator_Anleitung.pdf` (liegt dem ZIP bei, Skript `packaging/make_carenfm_anleitung.py`, Bilder `docs/bilder/carenfm/`), Textfassung `docs/box/software/CARENFM_SIMULATOR_ANLEITUNG.md`, Bau `packaging/build_box_sim.ps1`, `packaging/BoxSimulator.spec` |
| **Software:** Code | `carendmr/box/`, Dienst `packaging/carendmr-box.service`, `packaging/install_box_service.sh` |
| **Software:** Update-Hinweis, Freigabe | `box_update.json`, `tools/box_freigeben.py` |
| **Hardware:** Hardware-Blatt mit „Weg zur Platine“ | `docs/box/hardware/HARDWARE_BOX.md` |
| **Hardware:** Stückliste | `docs/box/hardware/CARENDMR_BOX_STUECKLISTE.md` |
| **Hardware:** Verdrahtung, Pinbelegung | `hardware/box/VERDRAHTUNG_PI4B.md` und Zeichnungen daneben |
| **Hardware:** Gehäuse (3D-Druck) | `hardware/box/cad/` (gültig: `box2`), Mikrofonhalter `hardware/mikrofon/cad/` |
| Offene Punkte | `docs/offene-punkte.md`, Abschnitte 1 und 2 |

## DigiFunk (`docs/digifunk/`)

| Was | Wo |
|---|---|
| Konzept, Abgrenzung zur Box | `docs/digifunk/DIGIFUNK_KONZEPT.md` |
| Ideen | `docs/digifunk/DIGIFUNK_IDEEN_ANALYSE.md` |
| **Software:** Pi 5 einrichten | `docs/digifunk/software/DIGIFUNK_PI_EINRICHTUNG.md` |
| **Software:** Web-App (Studio) | `docs/digifunk/software/DIGIFUNK_WEBAPP_KONZEPT.md` |
| **Software:** Code | `carendmr/digifunk/`, `packaging/*digifunk*`, `requirements-digifunk.txt` |
| **Hardware:** Hardware-Blatt, Stückliste, „Weg zur Platine“ | `docs/digifunk/hardware/HARDWARE_DIGIFUNK.md` |
| **Hardware:** Verdrahtung | `docs/digifunk/hardware/DIGIFUNK_VERDRAHTUNG.md`, `hardware/digifunk/pinleiste_pi5.png` |
| **Hardware:** Gehäuse, Fotos, Maße | `hardware/digifunk/` (CAD in `cad/`), Bauteil-Maße im privaten Repo `AxBa1964/bauteile` |
| Offene Punkte | `docs/offene-punkte-digifunk.md` |
| Fehlt noch | Handbuch |

## DigiFunkPortable (`docs/portable/`)

Handgerät, eigenes Gerät neben Box und DigiFunk (seit 0.2.1.383). Nutzt den Box-Bedienkern mit
eigener Hardware-Schicht; `carendmr/box/` wird dafür nicht geändert.

| Was | Wo |
|---|---|
| **Software:** Pi Zero einrichten, Display, Touch, Start | `docs/portable/software/PORTABLE_EINRICHTUNG.md` |
| **Software:** Code | `carendmr/portable/`, Start `main.py --portable`, Touch-Test `main.py --portable-touch-test` |
| **Software:** DigiFunk Studio im Browser (gleiches Studio wie DigiFunk, Gerätewahl oben) | `carendmr/portable/studio.py`, `PORTABLE_EINRICHTUNG.md` Abschnitt 19 |
| **Hardware:** Hardware-Blatt, Pins, Teile | `docs/portable/hardware/HARDWARE_PORTABLE.md` |
| **Hardware:** Gehäuse (3D-Druck): Entwurf 1, Entwurf 2 (verworfen 23.12.), Entwurf 3 portable Box quer (Klötzchenmodell), Entwurf 4 Unterteil + flacher Deckel mit Pi 4 liegend (Vorderschale aus Entwurf 3) | `hardware/portable/cad/`, `hardware/portable/cad/entwurf2/`, `hardware/portable/cad/entwurf3/`, `hardware/portable/cad/entwurf4/` |
| **Hardware:** Verdrahtung Tisch-Prototyp (4 Stufen, Zeichnungen) | `docs/portable/hardware/VERDRAHTUNG_PORTABLE.md`, Bilder `hardware/portable/` |
| **Hardware:** Zusammenbau Prototyp Entwurf 3 (Tasten, Mikrofonbuchse, Einbaureihenfolge) | `docs/portable/hardware/ZUSAMMENBAU_ENTWURF3.md` |
| Offene Punkte | `docs/offene-punkte.md`, Abschnitt 6 |

## PC-Client (`docs/pc-client/`)

| Was | Wo |
|---|---|
| Start, Überblick | `README.md` |
| **Software:** Release bauen | `docs/pc-client/software/RELEASE_BUILD.md`, `build_setup.bat`, `packaging/` (`CarenDMR.iss`, `CarenDMR.spec`, `build_release.ps1`) |
| **Software:** Barrierefreiheit, Bedienung | `docs/pc-client/software/ACCESSIBILITY_REQUIREMENTS.md`, `docs/pc-client/software/UX_GUIDE.md`, `docs/pc-client/software/UI_STYLE_GUIDE.md`, `docs/pc-client/software/DesignSystem.md`, `docs/pc-client/software/Bedienmodell_V2.md` |
| **Software:** Code | `carendmr/ui_qt/`, `main.py`, `start_gui.bat`, `start_easy.bat` |
| **Hardware:** Hardware-Blatt (PC und Pico-Tastenfeld) | `docs/pc-client/hardware/HARDWARE_PC_CLIENT.md` |
| **Hardware:** Pico-Tastenfeld (Zubehör für den PC) | `docs/pc-client/hardware/TASTENFELD_KONZEPT.md`, `hardware/keypad/` (die Box nutzt nur dessen Tastenplatte und Kappen) |
| Offene Punkte | `docs/offene-punkte.md`, Abschnitt 4 |
| Fehlt noch | Benutzerhandbuch PC |

## Gemeinsamer Kern (`docs/kern/`)

| Was | Wo |
|---|---|
| Architektur, Entscheidungen | `docs/kern/ARCHITECTURE.md`, `docs/kern/DECISIONS.md`, `docs/kern/technical-design/` (Meilensteine 0.0.4–0.0.14) |
| Caren Assist (Sprachausgabe) | `docs/kern/CAREN_ASSIST_ARCHITECTURE.md`, `docs/kern/CarenAssistSpeechGuide.md` |
| Netze | `docs/kern/BRANDMEISTER_COMPATIBILITY.md`, `docs/kern/YSF.md`, `docs/kern/FM_FUNKNETZ.md`, `docs/kern/FM_TESTREFLEKTOR.md` (eigener Test-SvxReflector auf dem DigiFunk-Pi, mit Dashboard, Leitungs-Monitor, Pegelmessung und Echo TG 9990), `docs/kern/FM_PRUEFPROTOKOLL.md` (Prüfprotokoll CarenFM für das FM-Funknetz) |
| Codec, Herkunft | `docs/kern/UPSTREAM_PROVENANCE.md`, `native/` |
| Entwicklung | `docs/kern/ENTWICKLUNG.md`, `CLAUDE.md`, `docs/kern/NOTIZEN.md` |
| Code | `carendmr/application`, `domain`, `brandmeister`, `vocoder`, `audio`, `network`, `ysf`, `svxreflector`, `contacts` |
| Werkzeuge, Tests | `tools/`, `tests/` |
| Änderungen aller Bausteine | `CHANGELOG.md`, `RELEASE_INFO.md` (ältere Einträge nennen noch die Pfade vor 0.2.1.375) |

## Archiv (`docs/archiv/`)

Überholt, nur zum Nachschlagen: Word-Dateien (Stand 0.2.1.55), alte `ROADMAP.md` (0.2.1.87),
Messberichte `history/`, frühe Gehäuse-Entwürfe `entwurf/`. Übersicht: `docs/archiv/README.md`.

## Sonstiges

- `hardware/labor/`: Versuchsplatte (12 Tasten, Drehgeber, LEDs) für das Steckbrett.
- Die Ordner unter `hardware/` (CAD, Zeichnungen, Tastenfeld-Firmware) bleiben, wo sie sind:
  CAD-Skripte und Tests verweisen gegenseitig darauf.
