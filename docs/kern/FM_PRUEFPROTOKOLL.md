# CarenFM – Prüfprotokoll für das FM-Funknetz (Vorlage)

Stand 0.2.1.366. Zweck: CarenFM vor der Freigabe im FM-Funknetz (Jens, DJ1JAY) am eigenen
Testreflektor prüfen und die Ergebnisse nachvollziehbar übergeben. Nichts davon läuft im
echten Netz; dort erst nach Freigabe und nur in TG 20 bzw. über die Papageien 9990/9998.

Aufbau: `docs/kern/FM_TESTREFLEKTOR.md` (SvxReflector 24.02 auf dem DigiFunk-Pi, Dashboard
`http://digifunk.local:8096/`, Echo TG 9990). Client-Seite: Box-Simulator am PC
(`docs/box/software/BOX_SIMULATOR.md`, Senden nur gegen den Testreflektor).

Client von Hand bedienen (PowerShell am PC):

```powershell
cd C:\ABDevelop\CarenDMR
.\start_box_sim.bat --fm
```

Dann „X doppelt“ (Wechsel zu FM), FM-Platz 1 = TG 20, Platz 3 = TG 9990 (Echo), PTT halten.
Das Simulator-Fenster zeigt rechts unter „Ansagen und Meldungen“ je Sendung eine Zeile
„📏 FM gesendet: 4,2 s, 210 Rahmen, Spitze -9,8 dBFS, Mittel -27,3 dBFS (PTT losgelassen).“
Mögliche Enden: „PTT losgelassen“, „Zeitlimit 120 Sekunden“, „Verbindung unterbrochen: …“.
Der Client misst die gesendeten Werte vor dem Opus-Kodieren, das Dashboard nach dem
Dekodieren – kleine Unterschiede (vor allem bei der Spitze) kommen vom Codec.

Felder in eckigen Klammern beim Prüfen ausfüllen. Messwerte aus dem Dashboard
(„Durchgänge“, CSV-Export `…/api/durchgaenge.csv`) und aus der Pegelanzeige des Simulators.

## 1. Prüfgegenstand

| Was | Wert |
|---|---|
| Software / Kennung | CarenFM, Version [0.2.1.…] |
| Plattform | [Windows 11 PC / CarenDMR-Box Pi] |
| Rufzeichen beim Test | [DK7EE-TEST] |
| Reflektor | SvxReflector 24.02 (Debian-Paket, Protokoll 2.0), Port 5300 |
| Datum, Prüfer | [TT.MM.JJJJ, DK7EE] |

## 2. Prüfpunkte

| Nr | Vorgabe | Wie geprüft | Ergebnis |
|---|---|---|---|
| P1 | Eigene, korrekte Softwarekennung, keine fremde vorgetäuscht | Dashboard „Verbundene Stationen“ und Leitung → `NodeInfo`: `sw=CarenFM`, `swVer`, `nodeClass`, `sysop` | [ ] |
| P2 | Anmeldung Protokoll 2.0 mit Passwort/HMAC, Schlüssel nie im Klartext | Leitung: `ProtoVer 2.0`, `AuthChallenge`, `AuthResponse`, `AuthOk` | [ ] |
| P3 | Senden nur per PTT, kein VOX, kein Selbstauftasten | Client eine Minute ohne PTT verbunden lassen: Tabelle „Durchgänge“ bleibt leer | [ ] |
| P4 | Sauberes Ende beim Loslassen von PTT | Durchgang zeigt Ende „sauber“ (`FlushSamples`), Reflektor-Log „Talker stop“ | [ ] |
| P5 | Sendezeitlimit 120 s | PTT länger als 120 s halten: Durchgang endet bei ≤ 120 s, Ende „sauber“, kein Hinweis „länger als 120 s“ | [ ] |
| P6 | Schneller PTT-Wechsel | PTT fünfmal kurz hintereinander: je ein Durchgang, alle „sauber“, keine verlorenen Pakete | [ ] |
| P7 | Netzabbruch | Während des Sendens Netz trennen: Reflektor beendet den Durchgang („ohne Flush“ ist hier erwartet), Client meldet den Abbruch, verbindet neu, sendet nicht von selbst weiter | [ ] |
| P8 | Höchstens 30 mitgehörte TGs | Leitung → `TgMonitor`: Anzahl TGs | [ ] |
| P9 | Tests nur in TG 20 (und Papagei) | Durchgänge: Spalte TG nur 20 / 9990 | [ ] |
| P10 | Audiopegel einstellbar, Vorgabe „unteres Mittel“ | Pegel im Client auf Vorgabe: Mittel dBFS (Tabelle) mit Referenzstation vergleichen; Zielwert von Jens | [ ] |
| P11 | Klang | Echo TG 9990: eigene Sendung zurückhören, verständlich, ohne Aussetzer | [ ] |
| P12 | Reflektor-Log ohne Fehler | Dashboard „Reflektor-Log“: keine `*** ERROR`/`WARNING` zu CarenFM | [ ] |
| P13 | Nur offizielle Schnittstellen | Leitung: nur SvxReflector-Protokoll auf Port 5300/5308, keine Fremd-APIs | [ ] |

## 3. Pegel

Definition (gleich auf Client und Reflektor): Opus dekodieren, int16; Spitze
`20·log10(max abs(x) / 32768)`, Mittel = RMS in dBFS.

| Durchgang | Station | Dauer s | Spitze dBFS | Mittel dBFS | Bemerkung |
|---|---|---|---|---|---|
| Referenz (Original-SvxLink) | DK7EE-REF | [ ] | [ ] | [ ] | gleiche Ansage |
| CarenFM, Pegel Vorgabe | DK7EE-TEST | [ ] | [ ] | [ ] | |
| CarenFM, Pegel max. | DK7EE-TEST | [ ] | [ ] | [ ] | keine Übersteuerung |

Zielpegel laut Jens: [offen – bei Jens erfragen].

## 4. Anlagen

- CSV der Durchgänge (`http://digifunk.local:8096/api/durchgaenge.csv`)
- CSV der Sendeseite aus dem Simulator (`logs\fm_tx_messwerte.csv`, gleiche Spalten, ab 0.2.1.372)
- Auszug Reflektor-Log (`sudo tail -n 200 /var/log/svxreflector`)
- Pegel der Client-Seite: Simulator-Protokoll, Zeilen „📏 FM gesendet: …“ (ab 0.2.1.371, `docs/box/software/BOX_SIMULATOR.md`)
- Automatische Client-Prüfungen (ab 0.2.1.371):

  ```powershell
  cd C:\ABDevelop\CarenDMR
  .\.venv\Scripts\python.exe -m pytest tests/test_carenfm_senden_021367.py tests/test_box_simulator_021363.py
  ```

  Darin u. a. `test_ptt_ende_beendet_senden_sofort_mit_flush` (P4),
  `test_zeitlimit_120_sekunden_ist_vorgabe_und_bricht_ab` (P5),
  `test_netzabbruch_beim_senden_hoert_sofort_auf` (P7), `test_kein_selbstauftasten_ohne_start` (P3),
  `test_pegel_je_durchgang_in_dbfs` und `test_uebersteuerung_wird_gezaehlt_und_stille_benannt` (P10),
  `test_senden_nur_ins_heimnetz` (Sperre für das echte Netz).

## 5. Ergebnis

[Alle Prüfpunkte bestanden / offene Punkte: …] – danach Freigabe-Anfrage an Jens.
