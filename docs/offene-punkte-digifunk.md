# DigiFunk – offene Punkte

Quelle für den Projektstand von DigiFunk (Gerät für Sehende, Pi 5). Stand: 06.12.2026,
Version 0.2.1.233. Box für Caren, Desktop und FM: `docs/offene-punkte.md`.

Nur Offenes: je Punkt höchstens drei Zeilen und ein Verweis. Erledigtes steht im
`CHANGELOG.md`, Anforderungen in `docs/DIGIFUNK_KONZEPT.md`, Einrichtung in
`docs/DIGIFUNK_PI_EINRICHTUNG.md`, Entscheidungen in `docs/DECISIONS.md` (ADR-0021).

## Stand in Kürze

- Pi 5 (8 GB) mit Pi OS 64 Bit und Desktop, Ton über USB (Unitek), Codec läuft, Papagei ok.
- Code nur in `carendmr/digifunk/`; `carendmr/box/` wird nur benutzt, nicht geändert.
- Vorgehen: Software → Tischaufbau (Labor-Tastenplatte, läuft) → Gehäuse.

## 1. Pi-Tests (Nutzer)

Rückmeldung je Punkt: „ok" oder „Problem: …". Vorher `git pull`, Start `.venv/bin/python main.py --digifunk`.

- [ ] **0.2.1.215–218 Hauptansicht, Rest:** Leertaste als PTT, Ziffernfeld, Sprache umschalten,
      letzte TG nach Neustart.
- [ ] **0.2.1.221 Menüseiten:** Mikrofon-Test-Spitze, Lautsprecherwahl, Neustart/Herunterfahren
      (braucht `sudo` ohne Kennwort). Update suchen und installieren: Pi 06.12. ok.
- [ ] **0.2.1.223 Ersteinrichtung + Autostart:** Menü → System → Ersteinrichtung einmal durchgehen;
      Autostart ein, Pi neu starten – startet DigiFunk? (`~/.config/autostart/digifunk.desktop`)
- [ ] **0.2.1.224 Installationsskript:** am Pi einmal `bash packaging/install_digifunk.sh` – Ausgabe melden.
- [ ] **0.2.1.225 Bedienfeld, Rest:** Lernmodus, Tasten 5–7.
- [ ] **0.2.1.226 Drehregler/Startsperre:** im Menü Drehen wandert, kurz wählt, Doppelklick
      zurück; zweiter Start → „DigiFunk läuft schon“.
- [ ] **0.2.1.228 „Tasten belegen“, FAV:** je Taste eine Zeile „R1 | kurz: FAV 1 | lang: –“,
      Drehrichtung/Werkseinstellung klein unten; Lernmodus meldet „R2 · lang“; überall „FAV“.
- [ ] **0.2.1.229 Schieberegler:** Lautstärke/Mikrofon antippen/ziehen; Drehregler: markieren,
      Drücken (grüner Rand), Drehen stellt, Drücken = fertig.
- [ ] **0.2.1.230 Systeminfo:** WLAN mit Signal, Speicher, Karte, CPU-Temperatur, Laufzeit,
      Pi-Modell, Pi OS stimmen? Zurück → Seite System.

## 2. Fehler (nach „jetzt umsetzen")

Zurzeit keine.

## 3. Wünsche (nach „jetzt umsetzen")

- [ ] **Wunsch 06.12.: AGC an ist viel zu laut – Lautstärke soll auch bei AGC gelten.** Ursache:
      DigiFunk nutzt die PC-Ausgabe (`audio/pcm_output.py`): AGC hebt jede Station auf ~6500 RMS
      (−14 dBFS), danach kommt die Lautstärke obendrauf. Box hat das in 0.2.1.200 schon gelöst.
      Vorschlag: eigene RX-Ausgabe nur für DigiFunk, AGC-Ziel ≈ normale Sprecherlautstärke, Lautstärke
      skaliert das Ziel, weicher Begrenzer; Desktop und Box unverändert. Wartet auf „jetzt umsetzen“.
- [ ] **Konzept E11 (06.12.):** Gerätebetrieb ohne Pi-Desktop + Tastengriff zum Desktop.
      Claude klärt erst den Weg und stellt ihn vor.
- [ ] **Sprachsteuerung „Hey Digi“ + Ansagen (B9, B6, Weg vorgestellt 06.12.):** Stufe 1 Sprechtaste
      (Box-Erkennung Vosk, `box/voice/` nur benutzen) + Befehle (z. B. „Lautstärke achtzig“, „AGC ein/aus“,
      „Talkgroup 91“) + Antwort per Anzeige/Piper; Stufe 2 Weckwort (erst Vosk-Probe, sonst openWakeWord,
      nie bei Empfang/Senden). Nutzer 06.12.: Mikrofon = Elektret-Mikro an der USB-Soundkarte (wie jetzt),
      Weckwort „Hey Digi“; openWakeWord nur offiziell Englisch, Lizenz/Py 3.13/ARM64 vorher prüfen.
      Einstellungen (Menü → System, Nutzer 06.12.): Sprachassistent ein/aus; Quittung Anzeige,
      Sprache oder beides (Vorgabe aus). Neue Sitzung, wartet auf „jetzt umsetzen“.
- [ ] Mehrere Stationen am Gerät umschaltbar (Konzept E7).

## 4. Tischaufbau und Hardware

- [ ] **Labor-Tastenplatte** (0.2.1.219, `hardware/labor/cad/README.md`): erst Prüfschablone
      drucken (Schalter, Drehgeber Ø7,5, LED Ø5,2), melden, dann Platte; Plättchen 1–12 (0.2.1.222).
- [ ] **Handmikrofon QHM-05 zurückgestellt** (06.12., zu fummelig): PTT über Taste 9/10. Nächster
      Schritt (Pull-up 4,7–10 kΩ nach 3V3): Konzept, „Handmikrofon RT95“. RT95-Ziffernfeld zum Schluss.
- [ ] Gehäuse mit Display (nach dem Tischaufbau).

## Ideen / später

- Alle Digitalmodi (Konzept), FM über CarenFM (siehe `docs/offene-punkte.md`, Abschnitt 3).
