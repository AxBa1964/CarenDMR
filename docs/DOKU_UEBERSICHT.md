# CarenDMR – Was liegt wo (Doku-Übersicht)

Stand 14.12.2026 (0.2.1.346). Eine Seite zum Zurechtfinden. CarenDMR besteht aus drei
Bausteinen auf einem gemeinsamen Kern. **Box und DigiFunk sind verschiedene Geräte**
und werden strikt getrennt behandelt (DigiFunk-Konzept, „Nichts kaputt machen“).

| Baustein | Für wen | Hardware | Zweig für das Gerät |
|---|---|---|---|
| **CarenDMR-Box** | Caren (blind) | Raspberry Pi 4B, Ton über I2S an der Steckleiste (MAX98357A + INMP441), 12 Tasten | `box-stabil` (nur freigegebene Versionen) |
| **DigiFunk** | Sehende | Raspberry Pi 5, Display, Drehgeber, eigene Tasten | `main` |
| **PC-Client** | Windows/macOS | PC, optional Pico-Tastenfeld | Setup von dk7ee.de |

Entwickelt wird alles in `main`. Die Box bekommt einen Stand erst nach Pi-Test und
`tools/box_freigeben.py`.

## CarenDMR-Box

| Was | Wo |
|---|---|
| Handbuch für Caren und Betreuer | `docs/CARENDMR_BOX_HANDBUCH.md`, Kurzfassung `docs/CarenDMR-Box_Kurzanleitung.pdf` (erzeugt mit `packaging/make_box_kurzanleitung.py`) |
| Pi einrichten, Stolpersteine | `docs/CARENDMR_BOX_PI_EINRICHTUNG.md` (Abschnitt 13: bekannte Fehler) |
| Abnahme vor Übergabe | `docs/CARENDMR_BOX_ABNAHME.md` |
| Stückliste | `docs/CARENDMR_BOX_STUECKLISTE.md` |
| Verdrahtung, Pinbelegung | `hardware/box/VERDRAHTUNG_PI4B.md` und Zeichnungen daneben |
| Gehäuse (3D-Druck) | `hardware/box/cad/` (gültig: `box2`), Mikrofonhalter `hardware/mikrofon/cad/` |
| Konzept und Entscheidungen | `docs/CARENDMR_BOX_KONZEPT.md` (enthält auch überholte Entwicklungsstände, gekennzeichnet) |
| Spracherkennung | `docs/CARENDMR_BOX_SPRACHERKENNUNG.md` |
| Simulator am PC (Bedienung ohne Hardware testen) | `docs/BOX_SIMULATOR.md`, `start_box_sim.bat`, Code `carendmr/box/simulator/` |
| Simulator als Windows-ZIP für FM-Prüfer (ohne Python) | `docs/CarenFM-Simulator_Anleitung.pdf` (liegt dem ZIP bei, Skript `packaging/make_carenfm_anleitung.py`, Bilder `docs/bilder/carenfm/`), Textfassung `docs/CARENFM_SIMULATOR_ANLEITUNG.md`, Bau `packaging/build_box_sim.ps1`, `packaging/BoxSimulator.spec` |
| Code | `carendmr/box/`, Dienst `packaging/carendmr-box.service`, `packaging/install_box_service.sh` |
| Update-Hinweis, Freigabe | `box_update.json`, `tools/box_freigeben.py` |
| Offene Punkte | `docs/offene-punkte.md`, Abschnitte 1 und 2 |

## DigiFunk

| Was | Wo |
|---|---|
| Konzept, Abgrenzung zur Box | `docs/DIGIFUNK_KONZEPT.md` |
| Pi 5 einrichten | `docs/DIGIFUNK_PI_EINRICHTUNG.md` |
| Verdrahtung | `docs/DIGIFUNK_VERDRAHTUNG.md`, `hardware/digifunk/pinleiste_pi5.png` |
| Web-App (Studio) | `docs/DIGIFUNK_WEBAPP_KONZEPT.md` |
| Ideen | `docs/DIGIFUNK_IDEEN_ANALYSE.md` |
| Gehäuse, Fotos, Maße | `hardware/digifunk/` (CAD in `cad/`), Bauteil-Maße im privaten Repo `AxBa1964/bauteile` |
| Code | `carendmr/digifunk/`, `packaging/*digifunk*`, `requirements-digifunk.txt` |
| Offene Punkte | `docs/offene-punkte-digifunk.md` |
| Fehlt noch | Handbuch, Stückliste (Phase 2) |

## PC-Client

| Was | Wo |
|---|---|
| Start, Überblick | `README.md` |
| Release bauen | `docs/RELEASE_BUILD.md`, `build_setup.bat`, `packaging/` (`CarenDMR.iss`, `CarenDMR.spec`, `build_release.ps1`) |
| Barrierefreiheit, Bedienung | `docs/ACCESSIBILITY_REQUIREMENTS.md`, `docs/UX_GUIDE.md`, `docs/UI_STYLE_GUIDE.md`, `docs/DesignSystem.md`, `docs/Bedienmodell_V2.md` |
| Pico-Tastenfeld (Zubehör für den PC) | `docs/TASTENFELD_KONZEPT.md`, `hardware/keypad/` (die Box nutzt nur dessen Tastenplatte und Kappen) |
| Code | `carendmr/ui_qt/`, `main.py`, `start_gui.bat`, `start_easy.bat` |
| Offene Punkte | `docs/offene-punkte.md`, Abschnitt 4 |
| Veraltet | Word-Dateien in `docs/` (Stand 0.2.1.55), `ROADMAP.md` (0.2.1.87) |
| Fehlt noch | Benutzerhandbuch PC (Phase 2) |

## Gemeinsamer Kern

| Was | Wo |
|---|---|
| Architektur, Entscheidungen | `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/TECHNICAL_DESIGN*.md` |
| Netze | `docs/BRANDMEISTER_COMPATIBILITY.md`, `docs/YSF.md`, `docs/FM_FUNKNETZ.md`, `docs/FM_TESTREFLEKTOR.md` (eigener Test-SvxReflector auf dem DigiFunk-Pi, mit Dashboard, Leitungs-Monitor, Pegelmessung und Echo TG 9990), `docs/FM_PRUEFPROTOKOLL.md` (Prüfprotokoll CarenFM für das FM-Funknetz) |
| Codec, Herkunft | `docs/UPSTREAM_PROVENANCE.md`, `native/` |
| Entwicklung | `docs/ENTWICKLUNG.md`, `CLAUDE.md`, `docs/NOTIZEN.md` |
| Code | `carendmr/application`, `domain`, `brandmeister`, `vocoder`, `audio`, `network`, `ysf`, `svxreflector`, `contacts` |
| Werkzeuge, Tests | `tools/`, `tests/` |
| Änderungen aller Bausteine | `CHANGELOG.md`, `RELEASE_INFO.md` |
| Alte Messberichte | `docs/history/` |

## Sonstiges

- `hardware/labor/`: Versuchsplatte (12 Tasten, Drehgeber, LEDs) für das Steckbrett.
- `docs/entwurf/`: frühe Bild-Entwürfe für Box-Gehäuse und Blende.

## Geplant nach der Übergabe (Phase 2)

Ordner nach Bausteinen sortieren (`docs/kern`, `docs/pc-client`, `docs/box`,
`docs/digifunk`, `docs/archiv`; `hardware/tastenfeld` statt `keypad`, Mikrofon unter
`hardware/box`) und alle Pfade in Code, Tests und `CLAUDE.md` mitziehen; veraltete
PC-Doku ins Archiv; Handbücher und Stücklisten für DigiFunk und PC ergänzen.
