# PC-Client – Hardware-Blatt

Stand 15.12.2026 (0.2.1.375). Der PC-Client läuft auf einem vorhandenen Rechner; eigene
Hardware gibt es nur als Zubehör: das **Pico-Tastenfeld** für Caren am PC.

Zusammengefasst aus `README.md`, `CLAUDE.md`, `docs/pc-client/hardware/TASTENFELD_KONZEPT.md`
und `hardware/keypad/README.md`. Lücken sind als **offen** markiert.

## Rechner

| Bereich | Stand | Quelle |
|---|---|---|
| Plattformen | Windows 11 (Python 3.12), macOS Intel (Python 3.13) | `CLAUDE.md` |
| Ton | Standard-Audiogerät des Rechners (Ersteinrichtung wählt das Windows-Standardgerät vor) | `CLAUDE.md` |
| Netz | BrandMeister direkt (`master2.bm262.de`, Port 62031) oder über den lokalen UDPProvider (127.0.0.1:62030) | `CLAUDE.md` |
| Codec | MD380-Emulation, Firmware wird zur Laufzeit geladen | `docs/kern/UPSTREAM_PROVENANCE.md` |

## Zubehör: Pico-Tastenfeld

Eigenes Gerät mit **anderer Belegung als die Box** (die Box übernimmt nur Tastenplatte und Kappen).

| Bereich | Stand | Quelle |
|---|---|---|
| Mikrocontroller | Raspberry Pi Pico H (RP2040), Firmware CircuitPython | Konzept „Entschieden“ |
| Anbindung | USB-CDC seriell (nicht HID), fest eingebautes USB-Kabel mit Zugentlastung | Konzept |
| Taster | 13 × Gateron Brown (12 Funktionen, PTT mit 2 Tastern parallel) | Konzept „Tastenbelegung“ |
| Ton | PAM8302 + Lautsprecher Zuahaly 3 W / 8 Ω, PWM vom Pico | Konzept |
| Vibration | DAOKAI-Modul 5 V | Konzept |
| Strom | über USB (VBUS) | Konzept, Pinbelegung |
| Gehäuse | Keilform mit Lautsprecher-Podest, PETG, TPU-Füße, `hardware/keypad/cad/` | Konzept „Gehäuse“ |

### Pinbelegung (Pico H)

| Funktion | Pin |
|---|---|
| PTT (2 Taster parallel) | GP0 |
| Lauter / Leiser | GP1 / GP2 |
| TG vor / TG zurück | GP3 / GP4 |
| Favorit 1–4 | GP5–GP8 |
| Verbinden / Trennen / Beenden (lang) | GP9 / GP10 / GP11 |
| Audio PWM → PAM8302 A+ / PAM8302 SD | GP16 / GP17 |
| Vibrationsmodul IN | GP18 |
| Status-LED | GP25 (auf dem Board) |
| 5 V für PAM8302 und Vibration | VBUS (Stift 40) |

Stiftnummern und Steckbrett-Zeichnung: `hardware/keypad/README.md`, `hardware/keypad/steckbrett.png`.

### Stückliste

Im Repo nur die Teileliste im Konzept (oben). Bezugsquellen, Artikelnummern, Schrauben und
Druckteile als eigene Liste: **offen**. Druckteile: `hardware/keypad/cad/README.md`.

### Stand und offene Punkte

- PC-Seite (`KeypadService`) liegt laut `docs/offene-punkte.md`, Abschnitt 4, auf dem Zweig
  `claude/lucid-dirac-3b4o0u`.
- Belegung mit Caren ausprobieren, Neigungswinkel (5–10°) testen, Modulmaße nachmessen
  (Konzept, „Offen“).

## Weg zur Platine

Für das Tastenfeld ist im Repo **keine** Platine geplant (Taster mit Litze, „keine Platine“ laut
Konzept). Ob es nach der Pilotphase eine bekommt, ist offen.
