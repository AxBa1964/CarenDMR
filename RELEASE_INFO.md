# CarenDMR 0.2.1.115

Ein Mikrofon-Regler statt zwei:

- Die Box-Audio-Seite hat statt zweier verwechselbarer Mikrofon-Regler nur noch
  einen: **„Mikrofon-Lautstärke (dB)"** von −20 bis +24 (0 = unverändert,
  minus = leiser, plus = lauter). Für die leise Elektret-Kapsel genügt ein
  einziger Wert.
- Intern läuft die gesamte Pegelanpassung über `tx_input_gain_db` (−20 bis +24 dB);
  der reine Prozent-Pegel bleibt in der Box auf 100 %.
- Der Desktop-Client ist unverändert (Standard 0 dB).
