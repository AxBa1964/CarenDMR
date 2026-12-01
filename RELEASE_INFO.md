# CarenDMR 0.2.1.165

Mikrofongehäuse: Mutter von oben, Platinensitz als eigener Ring – alle Teile
drucken ohne Stützen und ohne Brücke. Keine Programmänderung.

Aus 0.2.1.164:

Mikrofongehäuse: Prüfschablone und Teile drucken ohne Stützen (keine flachen
Überhänge mehr). Keine Programmänderung.

Aus 0.2.1.163:

Box: Mikrofongehäuse für das I2S-Mikrofon INMP441 am Schwanenhals
(`hardware/mikrofon/cad/`). Keine Programmänderung.

Aus 0.2.1.162:

Box: Raspberry Pi 5 als Option vermerkt (Zielgerät bleibt Pi 4B). Keine Programmänderung.

Aus 0.2.1.161:

Box: Raspberry Pi 4B als Zielgerät festgelegt (Zero 2 W entfällt). Keine Programmänderung.

Aus 0.2.1.160:

Offene Punkte (`docs/offene-punkte.md`) aufgeräumt und neu gegliedert. Keine Programmänderung.

Aus 0.2.1.159:

Hardware übernommen: Box-Gehäuse für den Raspberry Pi 4B (`hardware/box/cad/`) und
Tastenfeld-Blende (`hardware/keypad/cad/out/stl/blende.stl`). Keine Programmänderung.

Aus 0.2.1.158:

Box: Audio-Feinschliff.

- AGC und Empfangslautstärke bleiben jetzt nach einem Neustart erhalten (werden
  beim Start aus den gespeicherten Einstellungen angewendet). Vorher fiel die
  Lautstärke nach dem Booten wieder auf den Standard.
- Bei eingeschaltetem AGC werden auch die Ansagen (Tastendruck, Töne) auf ein
  kräftiges, gleichmäßiges Niveau gehoben – sie sind dann nicht mehr leiser als
  der angeglichene Empfang. Bei AGC aus bleiben sie natürlich.
- Die WLAN-Ansagen (Onboarding/Hotspot) kommen jetzt mit der schönen Piper-Stimme
  statt der roboterhaften Notstimme.
