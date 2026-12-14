# CarenDMR-Box – Stückliste (gebaute Box)

Stand 14.12.2026 (0.2.1.346). Gilt für die an Caren ausgelieferte Box: Raspberry Pi 4B,
Ton über I2S, Gehäuse `box2`. **Keine USB-Soundkarte, kein PAM8302.**

Zusammengetragen aus `hardware/box/VERDRAHTUNG_PI4B.md`, `hardware/box/cad/README.md`,
`hardware/mikrofon/cad/README.md`, `hardware/keypad/cad/README.md` und
`docs/CARENDMR_BOX_KONZEPT.md`. Felder mit **„(nachtragen)“** stehen noch nicht im
Repo und kommen von Axel (Liste am Ende).

## Elektronik

| Anzahl | Teil | Genaue Bezeichnung | Anschluss / Hinweis | Bezugsquelle |
|---|---|---|---|---|
| 1 | Einplatinencomputer | Raspberry Pi 4 Model B, 1 GB, mit Lüfter | Lüfter an Pin 4 / 6 | (nachtragen) |
| 1 | Netzteil | 5,1 V / 3 A, USB-C (offizielles empfohlen) | einziges Kabel nach außen | (nachtragen) |
| 1 | microSD-Karte | 16–32 GB, Markenkarte, A1 | System | (nachtragen: Marke/Größe wie verbaut) |
| 1 | I2S-Verstärker | MAX98357A, Modul HW-792 | Vin, GND, DIN, BCLK, LRC; SD und GAIN frei | (nachtragen) |
| 1 | Lautsprecher | Zuahaly 3 W / 8 Ω | Schraubklemme am Verstärker, im Deckel geklebt | (nachtragen) |
| 1 | I2S-Mikrofon | INMP441, kurzes Modul | VDD 3,3 V (Pin 1), L/R an Masse | (nachtragen) |
| 1 | Vibrationsmodul | DAOKAI 5 V | IN Pin 26 (GPIO7), VCC 5-V-Verteiler | (nachtragen) |
| 12 | Taster | Gateron Brown | 11 Tasten + PTT-Leiste (2 Taster parallel an Pin 7) | (nachtragen) |
| 4 | Verteiler | Stück Stiftleiste, Pins unten gebrückt | 5 V, BCLK, LRC, Masse | – |
| – | Kabel | Dupont-Kabel, feste Kontakte (keine Wago-Klemmen an I2S) | Farben: (nachtragen) | (nachtragen) |

Zusatz für den Pi: Overlay `dtoverlay=googlevoicehat-soundcard` in
`/boot/firmware/config.txt`, Karte `sndrpigooglevoi`.

## Gedruckte Teile (Bambu Lab H2S)

| Anzahl | Teil | Datei | Material |
|---|---|---|---|
| 1 | Unterteil | `hardware/box/cad/out/stl/box2_unterteil.stl` | PETG |
| 1 | Deckel mit Mikrofonhalter | `hardware/box/cad/out/stl/box2_deckel_mikrofonhalter.stl` | PETG |
| 1 | Tastenplatte, Blende | vom Tastenfeld, `hardware/keypad/cad/out/stl/` | PETG |
| 11 + 1 | Kappen, PTT-Kappe | `hardware/keypad/cad/out/stl/kappe*.stl` | PETG |
| 12 | Plättchen (Kennzeichnung) | `hardware/keypad/cad/out/3mf/plaettchen_*.3mf` (Tastenfeld-Satz; welche Plättchen die Box trägt: nachtragen) | zweifarbig |
| 4 | Füße | `hardware/keypad/cad/out/stl/fuss_tpu.stl` | TPU |
| je 1 | Mikrofonhalter (Arme, Kopf) | `hardware/mikrofon/cad/out/stl/mic_*.stl` | PETG |

Druckeinstellungen laut README: Gehäuse 4 Wandlinien, 25 % Füllung, ohne Stützen;
Mikrofonteile 0,12–0,16 mm Schichthöhe. Abweichungen wie tatsächlich gedruckt: (nachtragen).

## Schrauben und Einschmelzmuttern

| Anzahl | Teil | Wofür |
|---|---|---|
| 4 | Einschmelzmutter M2,5 | Pi-Säulen |
| 4 | Schraube M2,5 × 6 | Pi |
| 4 + 6 + 2 | Einschmelzmutter M3 | Tastenplatte, Deckelhalter, Fuß Mikrofonhalter |
| 4 | Schraube M3 × 10 Zylinderkopf | Tastenplatte mit Blende |
| 6 | Schraube M3 × 6 | Deckel |
| 2 | Schraube M3 × 10 | Fuß Mikrofonhalter |
| 4 | Schraube M3 × 10 / M3 × 12, Einschmelzmuttern M3 | Halbschalen Mikrofonarme (oben / unten) |
| 1 | Schraube M4 × 30 + Rändelmutter M4 | Gelenk Mikrofonhalter |

Die Schraubenlängen sind laut CAD-README gerechnet; was tatsächlich verbaut ist: (nachtragen).

## Nicht (mehr) in der Box

USB-Soundkarte UGREEN (C-Media HS-100B), PAM8302, Elektret-Kapsel, 40-cm-Schwanenhals,
Kabelklemme des alten Gehäuses. Nur noch Rückfall für Versuche, siehe Konzept
„Entwicklungsstand bis 30.11.2026“.

## Von Axel nachzuliefern

- Bezugsquellen (Shop, Artikelnummer oder Link) für alle Elektronikteile.
- Kabelfarben wie gebaut (Foto der GPIO-Leiste von oben reicht) → auch in
  `hardware/box/VERDRAHTUNG_PI4B.md`, Abschnitt 7.
- Marke und Größe der microSD-Karte, Netzteil-Modell.
- Abweichungen bei Druck oder Schrauben gegenüber dieser Liste.
