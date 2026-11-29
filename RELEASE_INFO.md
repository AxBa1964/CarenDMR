# CarenDMR 0.2.1.145

Box: Piper-Ansagen deutlich schneller. Bisher lud die Box bei JEDER Ansage das
63-MB-Modell neu (Messung Pi 4: 1,53 s laden + 1,33 s synthetisieren = ~3 s). Jetzt
wird das Modell beim Start EINMAL geladen (residente Python-API) und bleibt im
Speicher - pro Ansage bleibt nur die Synthese (~1,3 s). Klappt das Laden nicht,
spricht die Box mit espeak-ng weiter und schreibt den Grund ins Log.

Bei Bedarf noch schneller: kleineres Modell de_DE-thorsten-low oder feste Ansagen
vorrendern.
