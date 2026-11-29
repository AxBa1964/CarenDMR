# CarenDMR 0.2.1.117

GPIO-Tastensteuerung der Box, Schritt 1 (noch ohne Hardware/Ton):

- Neues Paket `carendmr/box/keypad/` – Qt-frei und hardwarefrei testbar.
- Gestenerkennung: kurz, lang, doppelt und Halten (PTT), mit einstellbaren
  Schwellen und injizierbarer Uhr.
- `KeypadController` mit Dispatch je `(Taste, Geste)` nach dem entschiedenen
  12-Tasten-Layout; Aktionen hinter einer Schnittstelle.
- Sprachausgabe (Piper, espeak-ng als Rückfall), GPIO-Quelle und kopfloser
  Betrieb folgen in 0.2.1.118–0.2.1.120.
