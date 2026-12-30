# Changelog

## 0.2.1.448 – Portable: LTE legt vor dem Wählen auf, Empfangsbalken, „LTE prüfen“, Protokoll

- Axel 30.12. (externe Antenne, über LTE keine Verbindung; Abfrage von Hand: Empfang 18, SIM/Netz/APN in
  Ordnung; „umsetzen“ für Punkt 1–4).
- **Auflegen vor dem Wählen:** Wählskript schickt zuerst `+++` und `ATH`, damit ein Modul, das nach hartem
  Abbruch noch in der Datenverbindung hängt, wieder Befehle annimmt. Dazu `AT+CSQ`/`AT+COPS?` mit
  `REPORT` in `/run/carendmr-lte.report` (pppd-Aufruf `chat -r`).
- **Protokoll:** `carendmr.portable` und `carendmr.box.connection` schreiben wie die Box in
  `logs/box_keypad.log` und ins Journal (`hardware.share_logging`); Wegwechsel und Ergebnis der
  Neuanmeldung bei BrandMeister (`internet.reconnect_dmr`) mit Dauer.
- **„LTE prüfen“:** neuer Helfer `/usr/local/sbin/carendmr-lte-pruefen` (sudoers), hält pppd über RX/TX
  kurz an, fragt SIM, Empfang, Netz, Anmeldung, Anbieter, APN, Datendienst ab, startet pppd wieder.
  Ergebnisseite mit „in Ordnung“ oder wahrscheinlicher Ursache (`carendmr/portable/lte_signal.py`).
- **Empfangsbalken:** vier Balken hinter „LTE“ in der Kopfzeile und Zeile „Empfang“ auf der LTE-Seite;
  grau = Wert der letzten Einwahl bzw. von „LTE prüfen“, farbig und live (alle 30 s) mit USB-Kabel
  (`/dev/ttyUSB1`).
- Test `tests/test_portable_lte_empfang_021448.py`.

## 0.2.1.447 – Portable: Texte passen in die Knöpfe, Zeichen zum Ausschalten

- Axel 26.12. (Foto: „die schrift läuft aus dem Button“; Ausschalten: versprochener Ton kam nie,
  Display weiß mit Flackern und Konsolentext; „jetzt umsetzen“).
- **Texte:** `render.fit_texts` für Funkseite und alle Seiten (`pages.page_layout`): zu lange Texte werden
  kleiner (bis 60 % / 11 pt), dann mit „..“ gekürzt. QSO-Maske „Loggen“, „Stopp REC“. Test prüft alle Seiten.
- **Ausschalten:** eigene Ansage (`BoxHardware.shutdown_message`, Box unverändert: None = Box-Text).
  Neu `carendmr/portable/farewell.py` legt Bild „Jetzt ausschalten“ (ganz grün, fertig im
  Framebuffer-Format), Doppelton und Displaynamen in `config/ausschalten/` ab (gitignored).
  `packaging/portable_ausschalten.sh` als systemd-shutdown-Hook (Karte schon nur lesbar): Bild + Ton,
  ohne Python; Modus `konsole` löst beim Programmende fbcon vom Display (portable_run.sh, sudoers).
- Test `tests/test_portable_texte_ausschalten_021447.py`.

## 0.2.1.446 – Studio am Portable: Tasten kurz/lang/zusammen, Aufnahmen, YSF

- Axel 26.12. („alle Punkte jetzt umsetzen“), Studio-Seiten zu den Gerätefunktionen aus 0.2.1.445:
- **Tasten:** Tastenbild mit „Kurz drücken“ und „Lang drücken“ je Taste (feste Plätze als Text), darunter
  „Zusammen drücken“ (+ und −, ◀ und ▶, F1 und F4, F2 und F3). `KeysApi` nutzt `KeyAssignment.key_binding`,
  `choices`, `set_key`, `reset` und `function_label`; „Platz speichern“ nur bei F lang.
- **Aufnahmen:** Seite Aufnahmen (anhören, herunterladen, löschen) für `Mitschnitte/`; eine laufende Aufnahme
  lässt sich nicht löschen (`DeskBridge.recorder` = `PortableRecording.recorder`).
- **YSF:** Netzwahl DMR/YSF im Cockpit und bei Meine Gruppen, YSF-Gruppen bearbeiten, wählen (wechselt vorher
  das Netz und wartet), Nummer eintippen = YSF-Reflektor ohne Raum (`PortableYsf.connect`). Räume wählt man
  wie beim DigiFunk am Gerät. Verlauf und Sicherung kennen `box_ysf_favorites.local.json`.
- Bereiche `netze` und `aufnahmen` meldet das Portable nur, wenn das Gerät YSF bzw. Aufnahme hat
  (`studio.ysf`/`studio.recording` setzen die Gerätebeschreibung neu).
- Test `tests/test_portable_studio_ysf_021446.py`, Tastentest in `test_portable_studio_sicherung_021441.py`.

## 0.2.1.445 – Portable: Tasten kurz/lang/zusammen, Aufnahme, YSF, großes QSO-Bild

- Axel 26.12. („Dann jetzt alle die Punkte jetzt umsetzen“).
- **Tasten:** neu `carendmr/portable/keymap.py` (`KeyGestures`: kurz beim Loslassen, lang ab 0,8 s,
  zusammen innerhalb 0,4 s). Startbelegung siehe Anleitung Abschnitt 22; fest bleiben Lautstärke,
  Blättern, OK kurz/doppelt, PTT. `KeyAssignment` mit Ansichten und `key_binding`/`set_key` fürs Studio,
  gespeichert unter `key_gestures` in `portable.local.json`. `KeyRouter` wertet die Gesten selbst aus.
- **Aufnahme:** neu `carendmr/portable/recording.py` (`PortableRecording` auf Basis des
  DigiFunk-`RoundRecorder`): beide Seiten, Marken, SD-Schutz (1 GB frei zum Start, Ende bei 500 MB,
  Ordner ≤ 2 GB), REC in der Kopfzeile, Knopf in der QSO-Maske.
- **YSF:** neu `carendmr/portable/ysf_pages.py` (`PortableYsf`): Reflektor suchen, Raum wählen,
  verbinden (wechselt bei Bedarf ins YSF-Netz). Menü „Zu YSF/Zu DMR“, Netz-Schild antippen, YSF-Menü mit
  Reflektor/Raum, Favoriten zeigen Räume, QSO-Maske mit YSF-Rufzeichen.
- **Großes Bild:** QSO-Bild antippen = groß, nochmal = klein (`PortableQso.toggle_big`).
- Box unverändert. Test `tests/test_portable_aufnahme_ysf_tasten_021445.py`.

## 0.2.1.444 – Studio: angemeldet bleiben, Kennwort fürs Portable

- Axel 26.12.: am Portable nach jedem Neustart ein neuer Code. Ursache: Anmeldungen lebten nur im
  Speicher (1 Stunde), am Portable ließ sich kein eigenes Kennwort festlegen.
- **Angemeldet bleiben (DigiFunk und Portable):** neu `carendmr/digifunk/web_sessions.py`
  (`PersistentSessionStore`): 30 Tage gültig, übersteht Neustarts, Datei `config/studio_sessions.local.json`
  nur mit SHA-256-Prüfwerten der Tokens (höchstens 20 Anmeldungen). Cookie mit `Max-Age` (bleibt auch nach
  dem Schließen des Browsers). „Abmelden“ beendet die eigene, ein neues Kennwort alle Anmeldungen
  (am DigiFunk: Einstellungen → Web-Verwaltung; am Portable: Gerät oder Studio).
- **Kennwort fürs Studio am Portable:** eigene Datei `config/portable_studio.local.json` (PBKDF2-Hash);
  ohne eigenes gilt wie bisher das Box-Web-Kennwort. Festlegen am Gerät (Einstellungen → Studio →
  „Kennwort“, Tastatur, mindestens 6 Zeichen) oder im Studio (Einrichtung → „Kennwort fürs Studio“, Route
  `/api/v1/password` nur bei Bereich `kennwort`). Code vom Display geht weiter.
- Test `tests/test_studio_kennwort_021444.py`.

## 0.2.1.443 – Ruf-Hinweis: Privatruf an die eigene ID melden (DigiFunk und Portable)

- Axel 26.12. (Punkt 5, „Punkte 1 bis 7 umsetzen“; Entscheidung „Nur Privatruf“): Ruft jemand die eigene
  DMR-ID privat, während eine TG läuft, melden DigiFunk und DigiFunkPortable das mit Ansage und Ja/Nein;
  Ja = Privatruf zurück (Rückweg „zurück“ wie beim Rückruf), nach 30 s gilt Nein.
- Prüfung: Ein Gruppenruf trägt nicht, wen er meint, und über BrandMeister kommt nur ein Sprachstrom –
  Rufe auf anderen TGs sind nicht erkennbar (auch nicht per Spracherkennung). Kein Last-Heard-Feed nötig.
- Funkkern: `listen_receive_only(incoming_private_callback=…)` meldet Privatrufe an `dmr_id`/`hotspot_id`
  im Gruppenbetrieb einmal je Strom (Ton weiter verworfen, eigenes Echo ausgenommen);
  `ReceiveService.set_incoming_private_observer`. Ohne Beobachter unverändert (Box).
- Neu `carendmr/digifunk/private_call.py` (Sammler, gleiche Station frühestens nach 60 s wieder).
  DigiFunk: `report_private_calls` mit `ConfirmDialog.ask(…, timeout_seconds=30)`, beim Senden nur Meldung
  mit Knopf „Antworten: …“. Portable: Seite „Anruf“ (Ja/Nein, F1/F2), Doppelpiep, Ansage als „wesentlich“.
- Tests `tests/test_ruf_hinweis_021443.py`; Doku Konzept A7, `PORTABLE_EINRICHTUNG.md` Abschnitt 21.

## 0.2.1.442 – DigiFunkPortable: Mikrofonklang, Empfangsklang, Rauschfilter ohne Aussetzer, QSO-Maske

- Axel 26.12.: Modulation zu hell (auch ohne Filter), Tiefen/Höhen beim Empfang kaum hörbar, Rauschfilter
  macht Aussetzer; dazu QSO-Knopf im grünen Band mit Maske wie beim großen DigiFunk.
- Einstellungen → Mikrofon: Klangprofil (Neutral/Klar/Warm/DX/Eigene), Tiefen, Präsenz, Höhen ±12 dB –
  der vorhandene Sende-Klangregler `audio/tuner.py` (wie am PC), gespeichert in `audio_send.local.json`.
- Empfang: Tiefen/Höhen hinter der AGC, ±12 dB (3-dB-Schritte, − und +), 500 Hz / 2,5 kHz.
- Rauschfilter (`digifunk/tx_noise.py`, neue Parameter, DigiFunk unverändert): rechnet mit dem Signal nach der
  Mikrofonverstärkung (vorher wurden leise Silben als Rauschen entfernt), ohne WebRTC-Hochpass, bei
  mehr als 50 % Rechenzeit Rest des Durchgangs ungefiltert mit Protokollzeile.
- QSO-Maske (`portable/qso.py`): Knopf „QSO“ im grünen Band, Seite mit QRZ-Bild (höchstens 500 KB,
  verkleinert zwischengespeichert), Name/QTH/Land/Locator/Entfernung/Gearbeitet über
  `digifunk/station_info.py` (QRZ-XML aus `qrz.local.json`), Knöpfe Ins Logbuch, Privatruf, Funkfreund,
  Sperren, QSO beenden.
- Anleitung Abschnitt 20; Test `tests/test_portable_klang_qso_021442.py`.
## 0.2.1.441 – Studio am Portable: Sicherung, Tastenbild, Cockpit wie beim DigiFunk

- Axel 26.12. (Punkte 6 und 7, „Punkte 1 bis 7 umsetzen“): **Sicherung** im Studio des Portable – Paket
  (Gruppen, FAV 1–4) und Gerätesicherung (dazu `portable.local.json`, Mikrofon, Funkfreunde, Sperrliste),
  herunterladen, hochladen, Vorschau, laden mit Rückgängig; jede Nacht automatisch, die letzten 7.
  Nie dabei: Station (`brandmeister.local.json` – sonst bekäme das Portable die Kennung des DigiFunk) und
  QRZ-Schlüssel. Ein DigiFunk-Paket lädt am Portable nur die Gruppen. `PackageService` hat dafür die
  Klassenwerte `device_files`, `file_labels`, `settings_file`, `include_station` (DigiFunk unverändert).
- **Tastenbild** der Front (Display, 3 × 3 Tasten, Lautsprecher, Mikrofonbuchse): F1–F4 anklicken und
  belegen wie unter Einstellungen → Tasten; + − ◀ OK ▶ fest (grau). `KeyAssignment.set()`; ohne
  Tasten-Router liest `current()` jetzt die gespeicherte Belegung.
- **Cockpit** am Portable wie beim DigiFunk (Axel 26.12.): Rufzeichen oben links kompakt, rechts Kanal und
  darunter „Zuletzt gehört“, Ton und Gerät unter dem Rufzeichen – kein Scrollen mehr.
- Neu `carendmr/portable/studio_care.py`, Test `tests/test_portable_studio_sicherung_021441.py`.

## 0.2.1.440 – DigiFunk Studio fürs DigiFunkPortable (ein Studio, Gerätewahl oben)

- Axel 26.12.: Studio wie beim großen DigiFunk, abgespeckt aufs Portable; Entscheidung „Ein Studio,
  Gerätewahl oben“. Jedes Gerät liefert das Studio selbst aus (Port 8090, eigene Adresse) und meldet in
  `/api/v1/session` → `device` Art, Name, Bereiche und Beschriftungen. Die Oberfläche blendet alles andere
  aus (Navigation, Befehle, Netzumschalter, Spektrum, Stationen). Kopf: „DigiFunk | Portable“, „…“ ändert
  die Adressen (localStorage). DigiFunk selbst unverändert (alle Bereiche).
- Neu `carendmr/portable/studio.py`: Webserver im Portable (ab Werk aus, `studio` in `portable.local.json`),
  Koppeln per Code/QR vom Display oder mit dem Box-Web-Kennwort, nur über wlan/eth/lo – nie über LTE
  (`ppp0`/`usb0`, sonst 403). Cockpit (wer spricht, Kanal, Zuletzt gehört, Lautstärke in Stufen, Stumm,
  Internetweg, Gerätedaten), Meine Gruppen (nur DMR, 9990 privat), Einstellungen aus denselben Zeilen wie
  am Gerät (Klang, Mikrofon, Station/QRZ.com, Betrieb, Tasten F1–F4; Schritt ±1 oder Umschalten), Seite
  Gerät (Verbindung, LTE-Modus mit Rückfrage, Update suchen/einspielen, App-/Gerät-Neustart, Temperatur),
  Einrichtung (WLAN), PC-Abgleich, Verlauf mit Rückgängig.
- Stufe 3 gleich mit (Bausteine aus 0.2.1.439): Logbuch mit ADIF-Download, Funkfreunde, Sperrliste
  (dieselben Dateien wie am Gerät). Senden nie aus dem Browser.
- Display: Einstellungen → Studio (Ein/Aus, Adresse) und „Code zeigen“ mit QR-Code (IP über wlan0, damit
  Handys auch ohne `.local` hinfinden), Code und Restzeit.
- Tests `tests/test_portable_studio_021440.py`; Doku `PORTABLE_EINRICHTUNG.md` Abschnitt 19,
  Hinweis im Studio-Konzept.

## 0.2.1.439 – DigiFunkPortable: Klang fein, Funkfreunde, Sperrliste, Rückruf, QRZ.com

- Axel 26.12.: zu laut, Lautstärke zu grob, Ansagen nicht getrennt regelbar, AGC folgt der Lautstärke kaum;
  dazu Abgleich mit dem DigiFunk, Punkte 1–8 plus Funkfreunde und QRZ-Logbuch.
- Lautstärke 20 Stufen zu je 2 dB (`portable/audio_levels.py`), einmalige Umrechnung gleich laut;
  `keypad.local.json` bekommt `lautstaerke_stufen: 20`. Empfangsweg (`rx_boost.py`) immer eigener:
  Sperrliste → Tiefenfilter (Empfang extra) → Tiefen/Höhen → AGC → Stufe.
- „Ansagen laut“ 1–10 (3 dB), Sprache ohne Box-Anhebung; Ansagen-Stufe jetzt unter Betrieb.
- Einstellungen → Mikrofon (Pegel, Test, Rauschfilter über `digifunk/tx_noise`), → Station
  (Standort, QRZ.com, Schlüssel, Freunde melden Aus/Nur WLAN/Immer, Funkfreunde, Sperrliste).
- Menü: Rückruf und Funkfreunde neu. Zuletzt gehört → Station: Verbinden, Privatruf, Logbuch, Freund, Sperren.
- Funkfreund-Meldung als Band auf der Funkseite (antippen = TG), Feed über `digifunk/callwatch`,
  gemessen ~36 MB/h, Vorgabe nur im WLAN. QRZ über `digifunk/logbook` (Schlüssel nur in `*.local.json`).
- Betrieb: Nachts dunkler, Kurze Durchgänge ausblenden. Verbindungsampel oben (`digifunk/link_quality`).
- Anleitung Abschnitt 18; Test `tests/test_portable_digifunk_abgleich_021439.py`.

## 0.2.1.438 – DigiFunkPortable Entwurf 4: Bügel an der Fußnut verstärkt

- Axel 26.12.: zu wenig Material zwischen Schwalbenschwanz-Nut und Bügel. Gemessen: über der Nut 3 mm,
  an der Rastmulde 2 mm.
- Grundplatte 9 statt 6 mm (nur nach unten), Nuten 3 mm nach außen unter die Arme: über der Nut 6 mm,
  an der Rastmulde 5 mm, innere Nutecke unter der Eckversteifung, außen 6 mm. Füße, Schrauben und
  Schwenkbereich unverändert (neu geprüft).
- Nur `buegel.3mf` neu; `buegel4.groove_walls()` und Test prüfen die Wandstärken.

## 0.2.1.437 – DigiFunkPortable Entwurf 4: Montagebügel mit Füßen

- Axel 26.12.: Bügel an den seitlichen M5-Einschmelzmuttern (Antwort: M5, nicht M6), stehend bis 45° nach
  oben neigbar, umgedreht hängend anschraubbar, Grundplatte mit 4 gesenkten Löchern Ø 4,5. PETG.
- Zwei Füße 140 mm mit Schwalbenschwanz und Rastnase, unter den Armen aufschiebbar und zum Verstauen abziehbar.
- Klemmung per Reibung: gedruckte Knöpfe für M5 × 20 DIN 933 und Reibscheiben 1 mm.
- Neues Skript `hardware/portable/cad/entwurf4/buegel4.py`: prüft Schwenkbereich gegen das ganze Gerät
  (stehend −30…+45°, hängend −45…+30°), Schraubengriff, Kippreserve, Druck (flach, keine schwebenden Regionen).
- Dateien `buegel.3mf`, `buegel_fuesse.3mf`, `buegel_kleinteile.3mf`, Bilder `e4_buegel_*.png`;
  Test `tests/test_portable_buegel4_021437.py`. Gehäuseteile unverändert.

## 0.2.1.436 – DigiFunkPortable: LTE über USB und Hotspot (vorbereitet)

- Axel 26.12. („USB-LTE und Hotspot vorbereiten“): Software liegt bereit, bevor das USB-Kabel gebaut ist.
  Ohne Kabel bleibt alles wie bisher (pppd über RX/TX Pin 8/10, WLAN hat Vorrang).
- `install_portable_internet.sh`: Profil `carendmr-lte-usb` (usb0, DHCP, Metrik 900), Hotspot-Profil
  `carendmr-hotspot` (WLAN als Zugangspunkt, `ipv4.method shared`, autoconnect aus, Kennwort zufällig,
  dnsmasq-base). NM-Hook: usb0 da → pppd anhalten, usb0 weg → pppd wieder starten (wenn LTE an);
  `ExecCondition` startet pppd nicht, solange usb0 eine Adresse hat. Neu `--usb` (AT+DIALMODE=0,
  usbnetmode RNDIS, `--ecm` für ECM), `--usb-aus` (AT+DIALMODE=1); `--pruefen`/`--entfernen` erweitert.
- LTE-Seite: vierter Modus „Hotspot“ (zweimal tippen wie „Nur LTE“), zeigt Netzname und Kennwort;
  Zustand „über USB …“ mit Datenmenge von usb0. „Nur WLAN“ trennt auch usb0. Kopfzeile: usb0 = LTE.
- Anleitung Abschnitt 17 (Kabelbelegung ohne VBUS, Befehle, Hotspot-SSH 10.42.0.1).
- Test `tests/test_portable_lte_usb_hotspot_021436.py`; `test_portable_lte_021424.py` an vier Modi angepasst.

## 0.2.1.435 – DigiFunkPortable Entwurf 4: runder Lautsprecher im Deckel

- Axel 26.12.: alter Funkgeräte-Lautsprecher (Ø 56,7, 14 mm tief, ohne Laschen) sitzt im Deckel rechts über
  der LTE-Platine, Membran nach oben.
- Deckel: Schalllöcher Ø 3 im Sechseckraster innerhalb r 22 (Sicke frei), 4 Auflagen 1 mm (Membran schlägt
  nirgends an), 4 Zentrierbögen innen Ø 57,9 (0,6 Luft je Seite, Rand teils beschädigt), 4 Schraubdome
  Ø 7 für M2,5 selbstschneidend. Weiter flach auf der Außenseite, ohne Stützen, keine schwebenden Regionen.
- Neu `klemmen_lautsprecher.3mf`: 4 dünne (Rand bis 1,5 mm) und 4 dicke Klemmen (Rand 1,5–3,5 mm, Fuß
  unter dem Schraubende), Langloch zum Nachstellen, greifen 2,5 mm nur außen über den Rand.
- LTE-Klebeantenne zieht auf die Innenseite der hinteren Fase (links, X 30–102), gut 20 mm vom Magneten.
- Deckelschrauben, Clips, Lüftung und Unterteil unverändert (Unterteil-Datei identisch zu 0.2.1.429).
- Neues Bild `e4_deckel_lautsprecher.png`; Test `tests/test_portable_gehaeuse4_021435.py`.

## 0.2.1.434 – DigiFunkPortable: Stumm-Feld, OK zweimal = Funkseite, Empfang extra, Version oben

- Axel 26.12. (fürs Auto): schmales Feld mit Lautsprecher zwischen „TG eingeben“ und „Zuletzt gehört“; stumm =
  rot und durchgestrichen. Schaltet nur den Empfang (Töne und Ansagen bleiben), geht direkt an
  `toggle_receive_mute` (nicht als POWER an den Controller, also kein „3 s halten = aus“).
- Wieder laut: Feld erneut, Lauter/Leiser, Favorit/F-Taste (wie die Box) und jetzt auch TG-Wechsel über
  Favoriten, TG eingeben, Zuletzt gehört und Blättern. Nach einem Neustart immer laut.
- OK zweimal binnen 0,5 s führt von jeder Seite direkt auf die Funkseite; der erste Druck wirkt weiter sofort.
  Nicht nach Kennwort/„speichern als“.
- **Empfang extra** (Klang): 0 / +3 / +6 dB, Vorgabe +3 (`rx_extra_db`), dazu Tiefenfilter 300 Hz (der kleine
  Lautsprecher gibt Bässe nicht wieder). Verstärkung nach der AGC und vor dem weichen Begrenzer der Box; nur das
  Mischer-Objekt des Portable bekommt die eigene Empfangsbearbeitung (`portable/rx_boost.py`), Box-Code
  unverändert, Töne/Ansagen unverändert. Klang hat jetzt 7 Zeilen (Zeilenhöhe passt sich an).
- Kopfzeile der Funkseite: kurze Versionsnummer klein und grau (z. B. „v434“).
  Test `tests/test_portable_stumm_ok_021434.py`.

## 0.2.1.433 – DigiFunkPortable: Touch am Display kalibrieren, größere Trefferflächen oben

- Axel 26.12.: Man musste unterhalb der Knöpfe tippen, beim schmalen „Menü“ fast darunter. Die Vorgabe der
  Kalibrierung stammt noch von der Hochkant-Messung am Zero.
- Einstellungen → **Touch**: fünf Kreuze antippen (vier nahe den Ecken, eins in der Mitte), daraus rechnet
  `portable/touch_calibration.py` die Werte neu (Ausgleichsgerade je Achse, Achsentausch und Spiegeln werden
  erkannt). Ungenau (> 25 px) → „bitte nochmal“. Danach Probe: grünes Feld binnen 15 s antippen, sonst kommen
  die alten Werte zurück (sperrt nie aus). Gespeichert in `portable.local.json` (`touch`), gilt sofort.
- „Menü“ (Funkseite) und „Zurück“ (alle Seiten) reagieren auf die ganze rechte Kopfzeile bis knapp darunter.
  Test `tests/test_portable_touch_kalibrieren_021433.py`.

## 0.2.1.432 – DigiFunkPortable: Menü mit Klang und Verbindung

- Axel 26.12.: „TG eingeben“ und „Zuletzt gehört“ standen im Menü und auf der Funkseite doppelt. Menü jetzt:
  Favoriten, Klang, Verbindung, Einstellungen, Ausschalten, Zurück. Einstellungen: System, Betrieb, Tasten.
- Zurück aus Klang/Verbindung führt ins Menü, aus TG eingeben/Zuletzt gehört auf die Funkseite.
  Test `tests/test_portable_menue_021432.py`.

## 0.2.1.431 – DigiFunkPortable: WLAN-Seite bei „Nur LTE“, deutsche Fehlermeldungen

- Axel 26.12.: Nach „Nur LTE“ ließ sich das WLAN nicht mehr verbinden – oben stand gekürzt „Connection
  activation …“, das Netz „nicht in Reichweite“. Ursache: „Nur LTE“ schaltet den WLAN-Funk ab
  (`nmcli radio wifi off`), die WLAN-Seite wusste davon nichts.
- Jetzt zeigt die WLAN-Seite bei ausgeschaltetem Funk „WLAN ist aus (Nur LTE)“ und den Knopf **„WLAN
  einschalten“**: Funk an (Modus damit wieder Automatisch), warten bis wlan0 bereit ist, suchen, auf die
  automatische Verbindung warten → „Verbunden mit Büro“ bzw. „WLAN an - kein bekanntes Netz“.
- Verbinden, Suchen und Neues Netz schalten den Funk vorher selbst ein.
- nmcli-Fehler auf Deutsch (`wifi.german_message`: Kennwort falsch, Netz nicht in Reichweite, Zeitüberschreitung,
  keine IP-Adresse, WLAN ausgeschaltet, keine Berechtigung) und vollständig als rotes Band unten auf der Seite
  (10 s, ein Tipp blendet es aus); die Kopfzeile sagt nur „Fehler“. Test `tests/test_portable_wlan_aus_021431.py`.

## 0.2.1.430 – DigiFunkPortable: Meldung beim Ausschalten, Neustart und Update

- Axel 25.12.: Nach dem zweiten Tippen auf „Ausschalten“ kam keine Rückmeldung, das Gerät ging erst später aus.
  Jetzt erscheint sofort groß „Gerät fährt herunter – Bitte warten. Schalter erst ausschalten, wenn die grüne
  Lampe am Pi aus ist.“ (neue Seite `pages.NOTICE`, `notice_layout`). Das Bild bleibt stehen, bis der Pi aus ist.
- Ebenso bei „App neu starten“ („Programm startet neu“), „Gerät neu starten“ („Gerät startet neu – nicht
  ausschalten“) und nach einem eingespielten Update („Update installiert, Programm startet neu“);
  `PortableSystem.ending` merkt sich den Grund. Während der Meldung wirken Tippen und Tasten nicht mehr.
- Herunterfahren: systemd wartet beim Stoppen höchstens 15 s auf das Programm (`TimeoutStopSec=15`) und 5 s auf
  pppd (statt je 90 s); `portable_run.sh` schreibt Zeitstempel ins Journal („Programm beendet“, „Herunterfahren
  beginnt“) zum Messen. Box-Code unverändert. Test `tests/test_portable_ausschalten_021430.py`.

## 0.2.1.429 – DigiFunkPortable: Entwurf 4 ohne Zukauf, alle Teile flach druckbar, Bügel mit Einschmelzmutter M5

- Axel 25.12.: keine USB-C-Einbaubuchse → IP5328P hochkant rechts, Micro-USB-Kante mit Taster an der rechten Wand,
  Ladefenster in der Wand; Lochbild symmetrisch (USB-Kante oben oder unten). Ein/Aus zwischen Akku und IP.
- Alle Druckteile flach: Deckel ebene Platte (flach auf der Außenseite), statt Knick 45°-Fase hinten im Unterteil.
- Bügel: Verstärkung 24 × 24 × 6 + Innendom, Bohrung Ø 6,5 durchgehend für Einschmelzmutter M5 × 9,5 (ruthex:
  Loch 6,4, außen 7,1; +0,1 für waagerecht gedruckte Löcher), Mutter von innen.
- Antenne innen am Deckel. Rückwand-Passprobe entfällt (alle Maße belegt).
- Neue Prüfung auf schwebende Regionen (Schichtinseln ohne getragene Verbindung zum Bett); sie zeigt die Ursache der
  Bambu-Meldung bei der alten Passprobe: abgeschnittene Seitenwand, Deckeldom hing ab 31 mm frei.
  Test `tests/test_portable_gehaeuse4_021429.py`.

## 0.2.1.428 – DigiFunkPortable: Entwurf 4 nach Axels Skizze (nichts übereinander, schräger Deckel, Bügel)

- Axel 25.12. (Skizze): Pi 4 liegt flach links auf 4 Abstandshaltern (USB-C vorn, GPIO hinten, USB rechts),
  dahinter **hochkant** Akku und IP5328P (Halteplatte mit 4 waagerechten Domen, Lochbild aus Passprobe 5),
  LTE liegend rechts, Sabrent gerade im Pi, Klebeantenne rechte Wand; kein Pi-Träger, keine Stapelung.
- Deckel **schräg**: vorn 72 (Vorderschale), hinten 48; Seitenwände und Deckeldome folgen der Schräge;
  Deckel wird hochkant auf der Vorderkante gedruckt.
- Gerätebügel: je Seite Verstärkung 24 × 24 × 4 (unten 45°), Loch 5,5, innen Mutterfalle M5.
- Rückwand rechts: Ein/Aus KCD11 und neue USB-C-Einbaubuchse zum Laden (IP5328P steht hochkant, ihre Buchse
  zeigt nach oben); Lüftungsschlitze. Passprobe jetzt `passprobe_rueckwand.3mf`.
- Prüfung: keine Überschneidung, Netze geschlossen, stützfrei. Test `tests/test_portable_gehaeuse4_021428.py`.

## 0.2.1.427 – DigiFunkPortable: Gehäuse Entwurf 4 (Unterteil, Deckel, Pi 4)

- Axel 25.12.: Vorderschale aus Entwurf 3 bleibt, dahinter Unterteil (Boden, Seiten, Rückwand aus einem Stück)
  und Deckel von oben; Pi 4 statt Zero per Flachband ans Display (`hardware/portable/cad/entwurf4/gehaeuse4.py`).
- Anschluss wie die alte Rückschale (Zentrierrand, Clip-Nuten unten, Taschen für die oberen Clips im Deckel,
  4 Schrauben seitlich); Deckel mit 4 Domen an den Seitenwänden.
- Halter alle am Boden: IP5328P auf 4 Sockeln (USB-C-Höhe fest, Öffnung links), Akku-Rahmen, LTE-Dome, Taschen
  für Verteiler und PAM, Sattel für die Sabrent (steckt direkt im Pi), Pi-Träger auf 4 Säulen und Wandleiste.
- Ein/Aus in der Rückwand oben links, SD-Schlitz links, Lüftung in Rückwand und Deckel. Außen 192 × 122 × 72.
- Prüfung: keine Überschneidung (Teile, Vorderschale, Unterteil, Deckel, Träger), Netze geschlossen, stützfrei;
  Passprobe USB-C; beschrifteter Plan `e4_plan.png`. Test `tests/test_portable_gehaeuse4_021427.py`.

## 0.2.1.426 – DigiFunkPortable: Betrieb, Tasten F1–F4, Mikrofontest

- Axel 25.12. (Abgleich mit DigiFunk): Einstellungen um **Betrieb** und **Tasten** erweitert
  (`carendmr/portable/operation_settings.py`).
  - Betrieb: Sendezeitlimit 0–300 s (Funkkern, `audio_send.local.json`), Vorwarnung vor Sendezeitende
    (`digifunk/tx_warning.TxWarning`, Doppelton über den Mischer), automatischer Serverwechsel
    (`digifunk/server_switch.ServerSwitch`, nach ≈ 40 s „Server antwortet nicht“, einmal je Start, beim
    Start zurück zum eigenen Server), Display aus nach 1/2/5/10 min (schwarzes Bild, erster Druck weckt nur,
    Empfang/Senden halten es an).
  - Tasten: F1–F4 frei belegbar (Platz 1–4, Stumm, Favoriten, Zuletzt gehört, TG eingeben, Einstellungen,
    nichts), wirkt sofort, `key_actions` in `portable.local.json`. Außerhalb der Betriebsseite wählen F1–F4
    weiter die ersten vier Einträge (`KeyRouter`).
- Klang: Mikrofontest (3 s aufnehmen, Spitze in %, nicht senden); Mikrofonregler bis +30 dB wie der Funkkern.
- Doku `PORTABLE_EINRICHTUNG.md` Abschnitt 13. Tests: `tests/test_portable_betrieb_021426.py`, angepasste
  Portable-Tests. Am Gerät noch nicht getestet.

## 0.2.1.425 – DigiFunkPortable: Ansagen Aus / Wesentlich / Alles

- Axel 25.12.: Einstellungen → Klang → Ansagen schaltet reihum Aus (Vorgabe) → Wesentlich → Alles.
  „Wesentlich“ spricht nur Verbindung zur TG („bereit“, „verbinde“, „wieder verbunden“) und Fehler
  (Internet/WLAN, BrandMeister-Server, „nicht möglich“); Lautstärke, Plätze, Blättern, wer spricht usw.
  schweigen (`sound.is_essential`).
- Gespeichert als `announce_level` in `portable.local.json`; `announcements` (ein/aus) bleibt, ein alter
  Stand mit `true` gilt als „Alles“. Box unverändert.
- Tests: `tests/test_portable_ansagestufen_021425.py`, angepasste Ansagen-Tests. Am Gerät noch nicht getestet.

## 0.2.1.424 – DigiFunkPortable: LTE-Seite mit Internet-Modus

- Axel 25.12.: Einstellungen → Verbindung → „LTE …“ zeigt Zustand (verbunden mit IP, wählt ein, aus),
  APN und Datenmenge seit dem Einwählen; Modus **Automatisch / Nur WLAN / Nur LTE** (grün = aktiv,
  „Nur LTE“ zweimal tippen, weil es das WLAN und damit SSH trennt).
- `carendmr/portable/lte.py`: Modus steckt im System (`systemctl enable/disable --now carendmr-lte`,
  `nmcli radio wifi on/off`) und überlebt einen Neustart. `install_portable_internet.sh` legt dafür
  `/etc/sudoers.d/carendmr-lte` nur für genau diese Befehle an (`--entfernen` löscht sie).
- Empfangsstärke/Anbieter nicht abfragbar, solange pppd die einzige serielle Leitung belegt.
- Doku `PORTABLE_EINRICHTUNG.md` Abschnitt 12. Tests: `tests/test_portable_lte_021424.py`.
  Am Gerät noch nicht getestet.

## 0.2.1.423 – DigiFunkPortable: WLAN suchen, verbinden, speichern

- Axel 25.12. (wie beim DigiFunk): Einstellungen → Verbindung → „WLAN …“ mit gespeicherten Netzen in
  Rangfolge (Verbinden, Nach oben/unten, Löschen mit zweitem Tippen), „Suchen“ (Netze in Reichweite mit
  Signal und Sicherheit), Bildschirmtastatur fürs Kennwort (abc/ABC/Sonderzeichen, Latin-1), danach
  „speichern als“ Zuhause/Handy/OV/Sonstiges (Name und Rang wie beim DigiFunk).
- `carendmr/portable/wifi.py` nutzt `carendmr/digifunk/wifi_profiles.py` (nmcli, unverändert) im
  Hintergrund. `install_portable_service.sh`: sudoers-Regel auch für nmcli.
- Doku `PORTABLE_EINRICHTUNG.md` Abschnitt 11. Tests: `tests/test_portable_wlan_021423.py`.
  Am Gerät noch nicht getestet.

## 0.2.1.422 – DigiFunkPortable: Einstellungen als Untermenü, Update am Display

- Axel 25.12. („Jetzt umsetzen“, Abgleich mit DigiFunk): Menü → Einstellungen ist jetzt ein Untermenü
  mit **Klang** (bisherige Zeilen), **Verbindung** (Internet über WLAN/LTE/offline, aktives WLAN mit IP,
  LTE-Zustand) und **System** (Version, Update suchen, Einspielen, App neu starten, Gerät neu starten).
  F1–F4 wählen Kacheln bzw. Knöpfe, OK geht eine Ebene zurück.
- Update wie beim DigiFunk (`carendmr/portable/system.py`, `BoxUpdater` mit Zweig `main`): nach dem
  Einspielen startet das Programm selbst neu. Neustart über Exit-Codes 43 (Programm) und 44 (Gerät,
  zweimal tippen) an `packaging/portable_run.sh`; `install_portable_service.sh` erlaubt jetzt auch
  `systemctl reboot` ohne Kennwort. Hauptschleife endet über `BoxHardware.stop_event` (Box unverändert).
- Doku `PORTABLE_EINRICHTUNG.md` Abschnitt 10. Tests: `tests/test_portable_einstellungen_021422.py`,
  angepasste Portable-Tests. Am Gerät noch nicht getestet.

## 0.2.1.421 – DigiFunkPortable: Internet-Automatik WLAN ↔ LTE

- Axel 25.12. („Jetzt umsetzen“): Ist ein gespeichertes WLAN da, läuft alles darüber; fällt es weg,
  übernimmt LTE; kommt es zurück, geht es wieder darüber. Bisher gab es für LTE nichts im Programm
  (am 20.12. lief PPP nur von Hand), deshalb übernahm LTE unterwegs nicht.
- Neu `packaging/install_portable_internet.sh` (sudo, mit `--pruefen`, `--entfernen`, `--apn`): Dienst
  `carendmr-lte` (pppd über `/dev/serial0`, `persist`, eigene Dateien `peers/chatscripts/carendmr-lte`),
  Internetweg LTE mit Metrik 900 (WLAN 600 hat Vorrang), DNS passend zum aktiven Weg über
  `/usr/local/sbin/carendmr-dns` (NetworkManager `dns=none`). WLAN-Verbindungen bleiben unverändert,
  NetworkManager wird nicht neu gestartet (SSH bleibt).
- `carendmr/portable/internet.py`: zeigt oben links neben der Uhr WLAN/LTE/offline und verbindet DMR bei
  einem Wegwechsel neu (UDP-Kanal hängt an der alten Absenderadresse), nie während des Sendens.
- Doku `docs/portable/software/PORTABLE_EINRICHTUNG.md` Abschnitt 9. Tests:
  `tests/test_portable_internet_021421.py`. Am Gerät noch nicht getestet.

## 0.2.1.420 – DigiFunkPortable: ohne PTT-Feld, Lautstärkewert, leise Töne wirklich leiser

- Axel 25.12. („Jetzt umsetzen“): PTT-Feld vom Bildschirm entfernt (gesendet wird mit der Sprechtaste am
  Handmikro); unten zwei breite Knöpfe „TG eingeben“ und „Zuletzt gehört“.
- Einstellungen: Lautstärke zeigt wieder die Stufe statt „?“ (`volume_level` ist eine Methode der Box-Aktionen).
- Töne: Bei eingeschalteter AGC hob der Mischer die abgesenkten Töne wieder an (Spitze 0,72 statt 0,09).
  Neu: `BoxMixerOutput.write_announcement/play_announcement(gain=…)` wirkt nach der Angleichung (Vorgabe 1,0,
  Box unverändert); „leise“ = 0,4 → halb so laut wie bisher gehört. Gilt für PTT-, Quittungs-, Abschalt-
  und Verbindungstöne.
- Tests: `tests/test_portable_bedienung_021419.py` erweitert, angepasste Portable-Tests.

## 0.2.1.419 – DigiFunkPortable: neue Bedienung, leisere Töne

- Axel 25.12. („Jetzt umsetzen“ auf den Entwurf): ◀/▶ blättern nur, ein blaues Band zeigt den
  Favoriten, erst OK (oder Tippen aufs Band) verbindet; nach 8 s ohne Taste endet das Blättern und OK
  öffnet wieder das Menü (wie die CarenDMR-Box).
- Hauptansicht ohne − + und Stumm (Tasten neben dem Display); unten „TG eingeben“, „Zuletzt gehört“ und
  PTT (bleibt, bis die PTT am Handmikro geht).
- Menü: Favoriten, TG eingeben, Zuletzt gehört, Einstellungen, Ausschalten (zweimal tippen, sauberes
  Herunterfahren über `actions.shutdown` wie früher Stumm 3 s), Zurück.
- Einstellungen (`carendmr/portable/settings.py`): Mikrofon (dB wie DigiFunk), Lautstärke, AGC,
  Töne leise/laut/aus (`"tones"` in `portable.local.json`, Vorgabe leise ≈ 1/5), Ansagen.
- Box: neutraler Einstellpunkt `BoxHardware.tone_gain` für Quittungs-, PTT- und Abschalttöne; ohne ihn
  (Vorgabe `None`) spielt die Box genau wie bisher.
- Tests: `tests/test_portable_bedienung_021419.py`, angepasste Portable-Tests.

## 0.2.1.418 – DigiFunkPortable: Autostart als Dienst

- Axel 25.12. („Jetzt umsetzen“): Dienst `carendmr-portable` (`packaging/carendmr-portable.service`,
  `portable_run.sh`, Einrichtung `install_portable_service.sh`) startet `--portable` beim Einschalten und nach
  einem Absturz neu. „Stumm“ 3 s: Programm endet mit 42, das Script sichert die Daten und fährt herunter
  (sudoers nur `systemctl poweroff`). Anleitung mit Anhalten/Starten für Tests von Hand.
- Box und DigiFunk unverändert.

## 0.2.1.417 – DigiFunkPortable: Pinleiste auf heutigem Stand, auch von der Stiftseite

- Axel 25.12.: Bild der Pinleiste mit Beschriftung an jedem Pin. Neu `verdrahtung_pinleiste_vorn.png`
  (Stiftseite, Display abgezogen: Kantenreihe rechts, Display-Buchse Pin 1–26 markiert) und
  `verdrahtung_pinleiste.png` (Lötseite, gespiegelt) mit 9 Tasten an 29–40, PTT über RJ45 Stift 6/7,
  LTE an 8/10. 5 V/GND an der Display-Buchse als „nicht gemessen“ gekennzeichnet.

## 0.2.1.416 – DigiFunkPortable: Tastenausschnitte 0,5 mm größer

- Axel 24.12.: Kappen klemmen, Ausschnitt in der Frontplatte je Seite 0,5 mm größer – 16,2 statt 15,2 mm
  (`SW_CUT` in `kloetzchen.py`), Lage der Tasten unverändert. Luft am Kappenkopf jetzt 0,9 mm je Seite, Stege
  zwischen den Tasten 3,3 mm. Die Kappe hält weiter am Gateron; vorn rutscht sie nicht heraus, weil ihr
  Unterteil bis 18 mm breit wird. Nur die Vorderschale ist neu.

## 0.2.1.415 – DigiFunkPortable: Ursache klemmende Tasten vorgemerkt

- Axel 24.12.: Tasten bleiben gedrückt in der Blende. Ursache aus der Konstruktion: Kopf 3,3 mm in der Blende,
  Hub 4,0 mm – der Kopf tritt hinten ganz aus und hakt beim Zurückfedern an der Hinterkante. Für die nächste
  Gehäusefassung in `docs/offene-punkte.md` vorgemerkt (Kopf länger oder Hubbegrenzung, Fase hinten).

## 0.2.1.414 – DigiFunkPortable: Drehung 270° als Vorgabe

- Foto Axel 24.12.: Die ungedrehte Konsole läuft im Gehäuse von unten nach oben. Daraus folgt Drehung
  **270°** (vorher 90°, stand auf dem Kopf) und für die Konsole `fbcon=rotate:1`. Anleitung mit einem Befehl,
  der einen alten Eintrag (`rotate:3`) ersetzt.
- Offene Punkte: Autostart-Dienst (Plan), Verhalten der IP5328P (Sperre bis zum ersten Laden, Abschalten unter
  300 mW nach 32 s, kurzer Ausfall beim Abziehen des Ladekabels laut Datenblatt) am Gerät prüfen.

## 0.2.1.413 – DigiFunkPortable: Querformat und 9 Tasten

- Axel 24.12. („Jetzt umsetzen“): Anzeige, Menü, Listen und TG-Eingabe quer 480 × 320. Das Overlay bleibt
  `rotate=0`; das Programm dreht Bild und Touch um 90° oder 270° (`rotation` in `portable.local.json`,
  umschalten mit `main.py --portable-drehen`). Konsole beim Hochfahren: `fbcon=rotate` (Anleitung).
- 9 Tasten der Front an GPIO 5, 6, 12, 13, 19, 16, 26, 20, 21 (Pin 29–40) mit Startbelegung F1–F4 = Plätze,
  + / − = Lautstärke, ◀ / ▶ = voriger/nächster Favorit, OK = Menü. Im Menü und in Listen wählen F1–F4,
  ◀ / ▶ blättern, OK geht zurück. Belegung änderbar (`key_actions`, `key_gpios`).
- `main.py --portable-tasten-test`: meldet je Druck Taste, GPIO und Aktion.
- Box und DigiFunk unverändert.

## 0.2.1.412 – DigiFunkPortable: Tastendrähte vorn an die Stifte

- Axel 24.12.: Tastendrähte nicht wieder hinten am Zero löten. Anleitung: Stifte 29–40 stehen neben der
  Display-Buchse frei; Zero abziehen, am Fuß der Stifte löten, flach umlegen, Schrumpfschlauch; vorher Platz zum
  Kühlkörper prüfen. Dupont-Buchsen passen nicht in den Spalt.

## 0.2.1.411 – DigiFunkPortable: Zusammenbau-Anleitung Prototyp

- Neu `docs/portable/hardware/ZUSAMMENBAU_ENTWURF3.md`: Schritt für Schritt vom Löten bis zum Schließen, mit
  Bildern, Schraubenliste und Einbaureihenfolge (RJ45 vor dem Lautsprecher, Axel 24.12.).
- 9 Tasten direkt an GPIO (Pin 29, 31, 32, 33, 35, 36, 37, 38, 40, Masse-Ring an Pin 30), keine Widerstände.
- Mikrofonbuchse RJ45 (Yaesu) ohne Relais: PTT Stift 6 an Pin 7 (GPIO4, ersetzt den Mikroschalter), GND Stift 7
  an Pin 9, +5 V Stift 3 an den Verteiler, MIC über 1 µF an die rosa Buchse der Sabrent.
- Probe vor dem Löten: Zero steht laut Foto ≈ 3 mm auf der Tastenseite über; linke Tastenspalte prüfen.
- Software noch hochkant und nur PTT – Querformat und 9 Tasten als offener Punkt.

## 0.2.1.410 – DigiFunkPortable: Kabelöffnung an der Lautsprechertasche

- **Axel 23.12. (Passprobe 3, Foto):** Lautsprecher passt; das Kabel mit Vergussklecks tritt mittig an einer Seite
  ohne Lasche aus, dort musste der Rand ausgebrochen werden. Jetzt 12 mm breite Öffnung bis zur Platte an beiden
  Seiten ohne Lasche – in Passprobe 3 und in der Vorderschale.
- **Axel 23.12. (Passprobe 2):** RJ45-Aufnahme passt, die Schraublöcher waren zu groß (Tropfenform im liegenden
  Druck). Waagerecht gedruckte Gewindelöcher jetzt rund Ø 2,0 für M2,5 direkt ins Plastik (RJ45-Auflagen,
  seitliche Schraubblöcke), Probe 2 und Vorderschale.
- **Axel 23.12. (Passprobe 1, alte Fassung):** Führungsrippen passen in beiden Richtungen, nur die Dome standen je
  ≈ 1 mm im Weg – in 0.2.1.409 schon behoben (Dome unter dem Display).
- **Axel 23.12. (Passprobe 5):** Akku passt. IP5328P lange Seite gemessen 61,5 mm außen, Loch 3,0 → Mitte 58,5
  (geschätzt waren 59,8); kurze Seite passt. Stifte Ø 2,6.
- **Passprobe 4:** etwas weniger Spiel gewünscht – Zentrierrand je Seite 0,2 → 0,1 mm, Nut für die Clips etwas
  größer, damit die Schalen ganz zusammengehen. Einrasten der Clips noch nicht geprüft.
- **Tasten (Probe 2):** passen. Öffnungen mit runden Ecken r 1,4 (Kappe r 1,0, überall 0,4 Luft) und außen 0,4-Fase,
  Kappenkopf oben 0,4 gefast.

## 0.2.1.409 – DigiFunkPortable: Gehäuse Entwurf 3

- **Axel 23.12.:** „Konstruiere jetzt schon mal das Gehäuse auf Basis dessen, wie du die Teile erprobt hast.“
  `hardware/portable/cad/entwurf3/gehaeuse.py`: Vorderschale (Blende mit weißer Schrift), Rückschale, Trennwand,
  IP-Träger, Tastenträger, 2 Niederhalter und 9 Kappen (DigiFunk-Form, Zeichen F1–F4, +, −, ◀, OK, ▶).
  Lagen aus dem Klötzchenmodell, Halter aus den Passproben; Halterliste und Einbaureihenfolge im README.
- Halter für alle Teile: Display (Rippen, Keile, Dome, Niederhalter), Tastenträger (Block + Nut), RJ45-Auflagen,
  Lautsprechertasche, Verteiler/PAM in Taschen an der Trennwand, IP-Träger mit Stiften, Akkufach + Finger,
  Sabrent-Rippen/Sockel/Nase, LTE-Dome 6 mm, Ein/Aus in der Decke; Schalen mit Zentrierrand, 4 Clips, 4 Schrauben.
- Klötzchenmodell nachgezogen: RJ45 auf 5-mm-Auflagen (Lautsprecher 3,5 mm höher), LTE auf 6-mm-Domen,
  Verteiler/PAM an der Trennwand, IP5328P 2 mm weiter hinten (IP-Träger davor), Sabrent an der Trennwand, D2 1 mm links.
- **Passprobe 1 korrigiert:** Die Dome standen in 0.2.1.408 1,9 mm im Display. Jetzt unter dem Display, oben Keile.
- Prüfung: alle Druckteile geschlossen, flach, ohne Stützen (einzige Brücke Ein/Aus 14,8 mm), in Gerätelage keine
  Überschneidung mit Bauteilen.

## 0.2.1.408 – DigiFunkPortable: Passproben für Entwurf 3

- **Axel 23.12.:** „Jetzt umsetzen“ für fünf kleine Passproben (nicht das ganze Gehäuse):
  Display-Rahmen mit Niederhaltern, Tasten mit RJ45 (Mikrofonbuchse) und Tastenträger, Lautsprecheraufnahme,
  Schalenecke vorne/hinten mit Zentrierrand, Clip und Schraubdom, Akkufach mit Stiften für die IP5328P.
- `hardware/portable/cad/entwurf3/passproben.py` (manifold3d + trimesh), Maße aus `kloetzchen.py`/DigiFunk;
  3MF/STL in `out/`, Vorschau `passproben_vorschau.png`, Prüfliste je Teil im README.
- Geprüft: geschlossene Netze, je ein Stück, flach auf der Platte, keine Unterseite flacher als 45° (waagerechte
  Löcher als Tropfen, Senkungen als 45°-Kegel), Schalenecken stecken ohne Überschneidung zusammen.
- Lautsprecherdome stehen außerhalb des Körpers (Fehler aus Entwurf 2). Lochbild IP5328P geschätzt.

## 0.2.1.407 – DigiFunkPortable: Schriftzug und Ladeplatine im Klötzchenmodell

- **Axel 23.12.:** Weißer Schriftzug unter dem Display wie beim DigiFunk: „DigiFunk Portable“ in Pacifico und
  „by DK7EE“ in fetter Blockschrift – so hat die 7 Versalhöhe (Pacifico hat eine kleine Mediävalziffer 7, daher sah
  „DK7EE“ an Entwurf 1/2 schlecht aus). Display und Tasten 5 mm nach oben. Frontbild mit echten Buchstabenformen.
- IP5328P nach den Fotos: hochkant, Buchsenkante zur linken Wand, Laden über USB-C mittig in der linken Wand
  (Zugang für den Steckergriff wird geprüft). Kein USB-A-Stecker mehr: Litzen direkt an der USB-A-Buchse der LED-Seite.
  Lade-LEDs sind von außen nicht sichtbar (Hinweis im README).
- **Axel 23.12.:** „Lieber 1–2 cm tiefer und Platz zum Montieren.“ Tiefe 72 → 87 mm, Trennwand bei 42 mm; keine
  Engstelle unter 2 mm mehr. Einbaureihenfolge in zwei Modulen (Front- und Rückschale) im README.

## 0.2.1.406 – DigiFunkPortable: Klötzchenmodell mit Steckern und Kabelwegen

- Ergänzt in `hardware/portable/cad/entwurf3/`: zwei gerade Micro-USB-Stecker am Zero (USB/OTG und PWR) mit Knick,
  SD-Karte, gerader USB-A-Stecker an der IP5328P statt Winkelstecker, OTG-Buchse in Schätzmaß, PAM8302 hochkant neben
  den Verteilern. Drei Durchbrüche in der Trennwand (D1 OTG 32 × 16, D2 rechts 12 × 16, D3 Strom 12 × 10);
  `check()` prüft, dass sie frei sind und die OTG-Buchse durch D1 passt. Ladebuchse links, SD nur bei offenem Gehäuse.

## 0.2.1.405 – DigiFunkPortable: Entwurf 3 als Klötzchenmodell

- **Axel 23.12. („Jetzt umsetzen, 70 mm tief“):** Neue Form statt Handgerät – portable Box quer nach Axels Skizze.
  `hardware/portable/cad/entwurf3/kloetzchen.py` (nur Pillow) zeigt alle 41 Teile als Quader in Originalgröße:
  Front 192 × 72 mm mit Display quer, 3 × 3 Gateron in DigiFunk-Maßen (F1–F4, +, −, ◀, OK, ▶), Lautsprecher über
  der RJ45-Buchse; dahinter Trennwand und Technikschicht (IP5328P, Akku im eigenen Fach, Sabrent, LTE an der Rückwand).
  Tiefe 72 mm statt 70, damit die LTE-Leiste Luft zur Trennwand hat. Keine Druckdateien.
- Rechnerische Prüfung: alle Teile im Gehäuse, keine Überschneidung, Engstellen < 2 mm werden genannt. Schätzwerte
  sind markiert. Fünf Bilder (Front, oben, rechts, hinten, Explosion).
- Neue Maße im Hardware-Blatt: Lautsprecher-Laschen 39,2 außen / Ø 2,2 (Mitte 37,0) an den 31-mm-Seiten,
  LTE-Löcher Raster 58 × 23. Ursache Entwurf 2 Lautsprecher: Dome Ø 5 neben dem Körper (nur 32,1 mm frei).

## 0.2.1.404 – DigiFunkPortable: Vorderschale mit geschlossenem Netz

- **Axel 21.12.:** Bambu Studio meldete bei `schale_vorne` 627 offene und 2191 nicht-mannigfaltige Kanten sowie
  umgekehrte Flächen. Ursache: ein winziger Hilfskörper (0,01 mm) an der Ecke außerhalb der Schale und ein
  abgetrenntes Stück, weil sich die Buchstaben von „DK7EE“ überlappten. Hilfskörper entfernt, Buchstaben vor dem
  Einlassen verschmolzen. Alle 3MF-Teile sind jetzt geschlossene Netze mit richtig ausgerichteten Flächen (Test).

## 0.2.1.403 – DigiFunkPortable: Gehäusedateien druckfertig gedreht

- **Axel 21.12.:** Bambu Studio meldete bei der Vorderschale mit Schriftzug „schwebende Regionen“. Ursache: Die
  STL/3MF lagen in Gerätelage (Länge = Z), die Schale stand hochkant und die Buchstaben hingen in der Luft.
  STL und 3MF von Entwurf 2 sind jetzt gedreht: Vorderschale auf der Front (Schrift unten), Rückschale auf der
  Rückwand, PTT-Taste auf dem Kragen. STEP bleibt in Gerätelage.
- Schraubdome oben: 45°-Schräge zur Seitenwand statt Kegel (Kegelspitze schwebte). Prüfung mit Schichtschnitten:
  keine schwebenden Inseln mehr. Test erweitert.

## 0.2.1.402 – DigiFunkPortable: Gehäuse ohne Stützen druckbar

- **Axel 20.12.:** Bambu Studio meldete an der Rückschale 6 nicht gestützte Überhänge – die 4 flachen Decken der
  Schraubensenkungen und die 2 frei schwebenden Soundkarten-Ringe. Geändert in `hardware/portable/cad/entwurf2/`:
  Senkungen mit 45°-Kegel, Außenkanten an Front und Rückwand gefast statt gerundet, Schraubdome unten bis zur Front
  und oben mit 45°-Kegel, Soundkarte in einer Rinne auf der Rückwand mit zwei 45°-Keilen vorn statt Ringen.
  Die LTE-Klebeantenne wandert dafür an die linke Seitenwand oben. Nur kurze Brücken bleiben.
- Test prüft die Rückschale auf Überhänge steiler als 45°. 3MF und Bilder neu.

## 0.2.1.401 – DigiFunkPortable: Gehäuseentwurf 2 mit allen Maßen

- **Wunsch Axel 20.12. („jetzt umsetzen“):** Entwurf 2 in `hardware/portable/cad/entwurf2/` (CadQuery) mit den am
  20.12. gemessenen Maßen: Display + Zero bis Lötkontakte 29 mm, LTE mit Dupont 22 mm, Sabrent 60 mm + 2 gerade
  Klinkenstecker je 35 mm, Verteiler je 22 × 14 × 22 mm, PAM8302 24 × 15 × 2 mm, Lautsprecher mit Laschen
  (Lochabstand 39,4 mm außen, 6,4 mm unter Vorderkante), LTE-Klebeantenne 72 × 21 mm. Außenmaß 64 × 165 × 42 mm.
- Feste Halter statt Klebepad: 2 Schraubdome für den Lautsprecher, Rahmen für beide Verteiler, Klemmringe für die
  Soundkarte, Nutschienen für den PAM8302, 4 Stützen für die LTE-Platine, Akku-Anschlag, Display-Anschlag.
  Klebeantenne innen an der Rückwand oben links, Ladebuchse rechts außen, Platz für GPS (später).
- 3MF für den Bambu Lab H2S (Vorderschale zweifarbig mit „DK7EE“, Rückschale, PTT), Bilder, README mit Annahmen.
- Hardware-Blatt um die neuen Maße ergänzt. Verdrahtungsplan und Zeichnung auf den gebauten Stand: Zero-Strom
  über Micro-USB PWR vom Verteiler, Pin 4/6 frei; IP5328P-5 V nur über USB-A (nur Plus/Minus).
  Test `tests/test_portable_gehaeuse2_021401.py`.

## 0.2.1.400 – DigiFunkPortable: Ansagen standardmäßig aus, Töne bei Verbindung

- **Wunsch Axel 20.12. („jetzt umsetzen“):** Das Handgerät ist für Sehende – Sprachansagen sind ab jetzt
  standardmäßig aus, im Menü schaltet „Ansagen: Aus/Ein“ sie um (gespeichert in `config/portable.local.json`,
  `announcements`). Ohne Ansagen lädt der Zero keine Stimme.
- Stattdessen Töne: heller Doppelpiep, wenn die Verbindung zum Server steht; tiefer Ton, wenn sie abreißt.
  Talkgroup-Wechsel piepen nicht. `carendmr/portable/sound.py` (über `BoxHardware.voice`/`on_started`);
  die Box (`carendmr/box/`) bleibt unverändert. Test `tests/test_portable_ansagen_021400.py`.

## 0.2.1.399 – DigiFunkPortable: LTE-Strom über den 5-V-Verteiler

- Axel 19.12.: LTE 5V/GND kommen per Dupont an den 5-V-Verteiler statt an Zero Pin 2/14. Am Zero nur noch
  6 Drähte (Pin 4, 6, 7, 8, 9, 10). Verteiler mit je 5 Punkten (rein, Zero, PAM8302, LTE, Reserve),
  Lautsprecherdrähte weiß (+) / grau (−). Plan, Zeichnungen und Test angepasst.

## 0.2.1.398 – DigiFunkPortable: LTE über die 6-polige Stiftleiste

- Axel 19.12.: LTE-Platine nicht anlöten, sondern Dupont-Stecker an die seitliche Stiftleiste (5V, GND, RX, TX,
  PWR, VBAT). RX/TX gekreuzt an Zero Pin 8/10, PWR und VBAT frei. Plan und Zeichnungen angepasst.

## 0.2.1.397 – DigiFunkPortable: Drahtfarben LTE-UART angeglichen

- Drahtliste: Pin 8 (TX) grün, Pin 10 (RX) blau – wie die Tabelle im Projekt-Chat. `docs/portable/hardware/VERDRAHTUNG_PORTABLE.md`.

## 0.2.1.396 – DigiFunkPortable: Drahtliste „nur einmal löten“

- Axel 19.12.: Am Zero jeden Punkt nur einmal löten. Verdrahtungsplan um Drahtliste ergänzt (8 Drähte,
  12 cm, 0,14 mm² für 5 V/GND, 28 AWG für Signale; PTT lila an Pin 7, gelb an Pin 9), Lötablauf und Durchgangstest (Pins 7, 8, 10 am Display frei).
  `docs/portable/hardware/VERDRAHTUNG_PORTABLE.md`.

## 0.2.1.395 – DigiFunkPortable: Verdrahtungsplan für den Tisch-Prototyp

- **Wunsch Axel 19.12.:** erst die Technik als Prototyp auf dem Tisch, dann das Gehäuse. Plan in vier Stufen
  (PTT, Lautsprecher, LTE mit AT-Test, Akku/Ein/Aus) mit Zeichnungen: Anschlussübersicht und Lötpunkte am Zero
  von unten. `docs/portable/hardware/VERDRAHTUNG_PORTABLE.md`, `hardware/portable/verdrahtung_zeichnen.py`.

## 0.2.1.394 – DigiFunkPortable: größere PTT-Taste und „DK7EE“ vorn

- **Wunsch Axel 19.12.:** PTT-Taste größer (36 × 9 mm mit runden Enden, 5 Noppen, innen ein Kragen), als
  eigenes Teil in eigener Farbe. Vorn zwischen Display und Lautsprecher „DK7EE“ in der Schreibschrift wie beim
  DigiFunk (Pacifico), 0,6 mm eingelassen; zweifarbig als `out/3mf/schale_vorne.3mf`. `hardware/portable/cad/`.

## 0.2.1.393 – DigiFunkPortable: erster Gehäuseentwurf

- **Wunsch Axel 19.12. („jetzt umsetzen“, mit Modellentwurf):** `hardware/portable/cad/portable_gehaeuse.py`
  (CadQuery) mit Front- und Rückschale, PTT-Taste, STL/STEP und fünf Vorschaubildern. Außenmaß
  64 × 158 × 36 mm; Bauteile als Platzhalter nach den Maßen im Hardware-Blatt, Test prüft Kollisionen.
  Annahmen und offene Maße im README.

## 0.2.1.392 – DigiFunkPortable: Lautsprechermaße im Hardware-Blatt

- Axel 19.12.: Lautsprecherkammer 15 mm tief, Laschenlöcher Ø 2,3 mm, 6,5 mm von oben, mittig an der Seite.
  `docs/portable/hardware/HARDWARE_PORTABLE.md`.

## 0.2.1.391 – DigiFunkPortable: nur PTT als Seitentaste

- Entscheidung Axel 19.12.: An der Seite sitzt nur die PTT, keine weiteren kleinen Tasten.
  `docs/portable/hardware/HARDWARE_PORTABLE.md`, `docs/offene-punkte.md`.

## 0.2.1.390 – DigiFunkPortable: Herstellermaße im Hardware-Blatt

- Herstellerangaben von Axel 19.12.: PTT-Mikroschalter (Körper, Hebel, Löcher, Pinfolge C–NO–NC), KCD11-Wippe
  (Einbautiefe), Akku (Gewicht), Display-Platine (55,60 × 85,45 mm) und Lautsprecher (8 Ω, 28 × 31 mm). `docs/portable/hardware/HARDWARE_PORTABLE.md`.

## 0.2.1.389 – DigiFunkPortable: LTE-Platine im Hardware-Blatt

- Fotos von Axel 19.12.: Die LTE-Platine ist ein Waveshare A7670X Cat-1/GNSS HAT, 65 × 30,5 mm, mit Stapel-Steckleiste
  28,5 mm hoch. Laut Waveshare-Schaltplan mit Pegelwandler TXB0104, die UART passt also zu 3,3 V. Anschluss per
  Draht statt Aufstecken; Start über PWRKEY am Gerät prüfen. `docs/portable/hardware/HARDWARE_PORTABLE.md`.

## 0.2.1.388 – DigiFunkPortable: Dicke der IP5328P im Hardware-Blatt

- Axel hat die IP5328P-Platine gemessen: 5,7 mm dick. Eingetragen in
  `docs/portable/hardware/HARDWARE_PORTABLE.md`, offener Punkt „IP5328P-Höhe“ gestrichen.

## 0.2.1.387 – DigiFunkPortable: gemessene Maße und Gehäuse-Ziel im Hardware-Blatt

- **Wunsch Axel 19.12.:** Maße gehören ins Hardware-Blatt des Portable (Gehäuse nur für dieses Gerät, nicht ins
  Repo `bauteile`). Eingetragen: Display 56 × 85,5 mm, Ränder (sichtbar ≈ 51 × 75 mm), 6,4 mm dick, mit Zero 25,5 mm;
  dazu Händlerangaben zu Akku, IP5328P, KCD11, PTT-Schalter und das Gehäuse-Ziel (≈ 62 × 145 × 30–40 mm, Anordnung
  nach AnyTone). `docs/portable/hardware/HARDWARE_PORTABLE.md`.

## 0.2.1.386 – DigiFunkPortable: Menü mit Favoriten, TG-Eingabe und „Zuletzt gehört“

- **Wunsch Axel 18.12. („Jetzt umsetzen“ nach erstem Betrieb):** Keine Talkgroup wählbar außer Platz 1–4, kein
  Papagei, keine Nummerneingabe; „Platz lang halten“ sagte „Erst mit den Pfeiltasten …“, die es nicht gibt;
  „−“ und „◯“ erschienen als Kästchen mit X.
- Neu: Knopf „Menü“ oben rechts → Seiten **Favoriten** (Liste, Auf/Ab, antippen verbindet, 9990 privat),
  **TG eingeben** (Ziffernblock, `<-`, OK – legt wie die Box einen Favoriten an), **Zuletzt gehört** (antippen
  wechselt auf die TG des Rufers), „Zurück“. Jede Seite passt in 320 × 480 (`carendmr/portable/pages.py`,
  Steuerung `carendmr/portable/ui.py`).
- Platz 1–4 lang halten speichert die **aktive** TG (`install_save_current`).
- Schrift: nur Zeichen aus Latin-1 („-“, „Stumm“, „...“), weil die Ersatzschrift ohne DejaVu keine Sonderzeichen hat.
- Box-Code unverändert. Tests: `tests/test_portable_menue_021386.py`.

## 0.2.1.385 – DigiFunkPortable: Touch-Kalibrierung hochkant nach Messung

- **Pi-Test Axel 18.12.:** Hochkant landeten die Tipps oben links unten links (Y gespiegelt). Messung mit
  `--portable-touch-test`: oben links roh (356, 304), oben rechts (338, 3658), unten rechts (3765, 3698) →
  Bildschirm-X = Roh-Y, Bildschirm-Y = Roh-X, **nichts gespiegelt**. Vorgabe `invert_y` jetzt aus.
- `--portable-touch-test` zeichnet jetzt die Bedienoberfläche aufs Display, damit man Felder gezielt antippt
  (zweite Messung mit dem Finger war widersprüchlich: alle vier „Ecken“ mit Roh-X ≈ 3600–3700).
- Tests: `tests/test_portable_021383.py` prüft die gemessenen Ecken.

## 0.2.1.384 – DigiFunkPortable: Display wird über den Namen gefunden, Touch-Test zeigt Rohwerte

- **Fehler (Pi-Test Axel 18.12.):** Nach dem Hochkant-Neustart (`rotate=0`) hieß das Display `/dev/fb0` statt
  `/dev/fb1` – fest eingestelltes `fb1` hätte nichts gezeigt. Jetzt sucht `find_display_framebuffer` den Framebuffer,
  dessen Name „ili9486“ enthält; `framebuffer` in `config/portable.local.json` ist nur noch ein Vorrang-Wert.
- `main.py --portable-touch-test` zeigt je Fingerdruck auch die Rohwerte des Touch-Chips (für die Kalibrierung
  hochkant, ohne `evtest`).
- Tests: `tests/test_portable_021383.py` erweitert.

## 0.2.1.383 – DigiFunkPortable: Handgerät mit 3,5"-Touch (erster Software-Schritt)

- **Neues Gerät (Axel 16.–18.12., „Jetzt umsetzen“):** DigiFunkPortable, tragbar, für Sehende: Pi Zero 2 W,
  3,5"-SPI-Touch (ILI9486/XPT2046), USB-Soundkarte, später Akku und LTE. Eigenes Gerät neben Box und DigiFunk.
- Messung am Zero 2 W (18.12.): Kodieren 99 % 12,84 ms, Dekodieren 4,69 ms; nie gleichzeitig, Papagei-Test sauber
  → der Zero reicht. Display nur mit `dtoverlay=piscreen,speed=16000000` (fbtft, `/dev/fb1`), mit `drm` weiß.
- `carendmr/portable/`: Hardware-Schicht für den unveränderten Box-Bedienkern (`run_box_keypad`, `BoxHardware`):
  Anzeige **hochkant 320 × 480** (Wunsch Axel: wie ein Handy) mit TG, Band „wer spricht“, Hotlist 1–4, − + ◯ und
  großem PTT-Knopf; Touch mit Drücken **und** Halten (PTT, ◯ 3 s = Herunterfahren), Kalibrierung (X/Y getauscht,
  eine Achse gespiegelt, in `config/portable.local.json` änderbar); nur die PTT-Taste am GPIO (GPIO4), keine
  Vibration (GPIO7 ist dort Touch-CE1), keine Fernwartung, kein Box-Update. Ohne gpiozero läuft es mit Bildschirm-PTT.
- Start `main.py --portable`, Touch prüfen `main.py --portable-touch-test`. `carendmr/box/` unverändert.
- Doku: `docs/portable/software/PORTABLE_EINRICHTUNG.md`, `docs/portable/hardware/HARDWARE_PORTABLE.md`,
  Übersicht, Gerätevergleich, offene Punkte Abschnitt 6.
- Tests: `tests/test_portable_021383.py`.

## 0.2.1.382 – DigiFunk: Last-Heard-Feed versucht es selbst wieder

- **Fehler (Axel 16.12., Pi-Log):** Spektrum, Funkfreunde und Ausguck blieben nach dem Neustart stumm. Ursache (seit
  0.2.1.265, nicht 0.2.1.379–381): Beim Start war das Netz noch nicht bereit („Failed to resolve
  api.brandmeister.network“). `LastHeardFeed` meldete „error“ und `FeedHub` versuchte es nie wieder – bis zum
  nächsten Programmstart. Ebenso, wenn die Verbindung von selbst endete.
- Jetzt: `FeedHub.tick` (aus der Anzeige-Schleife) startet einen gescheiterten Feed neu, erst nach 15 s, dann 30 s,
  1, 2 und höchstens 5 min (`RETRY_SECONDS`). Meldet die Verbindungsüberwachung „wieder verbunden“ o. Ä., wird der
  Feed sofort neu versucht (`retry_now`). Zustandsmeldungen eines alten Feeds werden ignoriert.
- Fehlt der Feed länger als 2 Minuten, kommt einmal „Keine Live-Daten von BrandMeister – Spektrum, Funkfreunde und
  Ausguck warten …“, bei Rückkehr „Live-Daten von BrandMeister wieder da.“
- Diagnose-Hinweis: Python-Fehler aus der Oberfläche stehen am Pi in `logs/digifunk-sitzung.log`, nicht in
  `logs/digifunk.log`.
- Tests: `tests/test_digifunk_feed_neuversuch_021382.py`.

## 0.2.1.381 – DigiFunk: Statusleiste ohne „<span …“, Rundenaufnahme endet mit der Runde

- **Fehler (Pi-Foto Axel 16.12.):** Oben links stand „<span style='color:#2e…“ statt „● DMR · verbunden“. Ursache seit
  0.2.1.342: `ElideLabel` maß den Rohtext samt Formatbefehl, hielt ihn für zu breit und zeichnete ihn gekürzt. Jetzt
  wird nur der sichtbare Text gemessen und gekürzt, der farbige Punkt in seiner Farbe davor gezeichnet
  (`ElideLabel.parts`/`visible_text`). Gilt für Statuszeile und Verbindungsampel.
- **Wunsch Axel 16.12.:** Wird die Runde beendet („Runde beenden“ oder 20 Minuten Stille), endet auch eine laufende
  Aufnahme dieser Runde; die Meldung nennt Protokoll und Aufnahme. Eine freie Aufnahme (roter Knopf) läuft weiter.
- Tests: `tests/test_digifunk_statusleiste_aufnahme_021381.py`.

## 0.2.1.380 – DigiFunk: Ruhe in der Runde

- **Wunsch Axel 16.12. („Jetzt umsetzen“):** Läuft ein Rundenprotokoll und steht DigiFunk auf der Runden-TG, kommen
  keine Hinweise mehr: Funkfreunde, Beobachtungsliste (auch kein „Hinwechseln“), Erinnerungen und Starts anderer
  Runden (die schalten dann nicht weg), Nachtbetrieb-Hinweis. Sie werden gesammelt (`RoundLog.add_notice`).
- Weiter angezeigt (`round_notice(…, urgent=True)`): Verbindungsüberwachung, Beginn/Ende der eigenen Runde,
  Aufnahme gespeichert; Sendezeit-Warnung und „nicht bereit“ wie bisher.
- Danach: Beim Verlassen der Runden-TG einmal „Während der Runde: N Meldungen zurückgehalten“, die Liste steht unter
  Runden → Rundenprotokoll; beim Beenden steht sie in der Zusammenfassung (Text und JSON `held_notices`).
- Scanner pausiert auf der Runden-TG.
- Tests: `tests/test_digifunk_ruhe_runde_021380.py`.

## 0.2.1.379 – DigiFunk: Rundenansicht passt auf 1024 × 600, Name/Ort, feste Spalten, Mitscrollen

- **Befund Axel 16.12. (Test auf TG 91), „Jetzt umsetzen“:** Die Rundenansicht war höher als der Bildschirm,
  PTT/Leiser/Lauter rutschten unten heraus. Neu aufgebaut für 1024 × 600: grünes Sprecherfeld fest hoch
  (Rufzeichen groß, Name · Ort hinten gekürzt, rechts feste Spalte mit Sprechzeit und „dran: …“), Leiste für neue
  Stationen nimmt der Liste Platz, nie der Knopfreihe; Knopfreihe fest unten mit PTT, Leiser, Lauter, Stumm, Runde
  beenden, Normale Ansicht. Nach oben/unten, Rundenleiter, Aus der Liste erscheinen nur, wenn eine Station angetippt
  ist (dann statt der Funkknöpfe, „Fertig“ zurück).
- Listenzeilen mit festen Spalten: Nr., ★ Rufzeichen, Name · Ort (hinten gekürzt) | „2×“, „zul. 42 s“ (ab einer
  Minute „zul. 1:05“), „ges. 3:12“. Name und Ort aus den Kontaktdaten, auch in Zusammenfassung, JSON und CSV.
- Liste scrollt von selbst, sodass Sprecher und Nächster sichtbar sind (auch zurück nach oben zum Rundenleiter);
  nach eigenem Schieben 10 s Pause.
- **Festlegung Axel:** Jede DigiFunk-Maske passt in 1024 × 600 (Elecrow 7" Display-C). Konstanten
  `SCREEN_WIDTH`/`SCREEN_HEIGHT` in `carendmr/digifunk/style.py` statt verstreuter Zahlen; Regel in
  `docs/digifunk/hardware/HARDWARE_DIGIFUNK.md`, im DigiFunk-Konzept und in `CLAUDE.md`. Neuer Test
  `tests/test_digifunk_bildschirmgroesse_021379.py` prüft Menü, alle Menüseiten, Einstellungen, QSO-Modus und
  Rundenansicht (auch mit Neu-Leiste und 12 Stationen).

## 0.2.1.378 – DigiFunk: Rundenansicht statt Betriebsmaske, Rundenliste wächst von selbst

- **Wunsch Axel 16.12. („Jetzt umsetzen“):** Teilnehmer einer Runde sind vorher nie bekannt – die Rundenliste
  wächst von selbst. Wer zuerst spricht, ist Rundenleiter (★, umsetzbar). Jede neue Station kommt sofort ans Ende
  und wird in einer Leiste angeboten: „Am Ende lassen“, „Nach <Station davor>“ (mittendrin einreihen), „Nicht
  aufnehmen“; ohne Antippen bleibt sie am Ende. Stationen lassen sich während der Runde nach oben/unten schieben,
  zum Rundenleiter machen oder aus der Liste nehmen (spricht eine entfernte Station wieder, wird sie neu angeboten,
  ihre Zeiten bleiben). „Als Nächstes dran“ folgt der Liste, nach dem Letzten wieder der Rundenleiter.
- Neu `carendmr/digifunk/round_view.py`: **Rundenansicht** erscheint anstelle der Betriebsmaske, sobald ein
  Rundenprotokoll läuft und DigiFunk auf der TG der Runde steht (wie der QSO-Modus). Oben Runde, Dauer und wer
  spricht; in der Liste leuchtet der Sprecher grün, der Nächste gelb. Unten PTT (halten), Leiser, Lauter, Stumm,
  „Runde beenden“ und „Normale Ansicht“. Tasten am Gerät wirken wie gewohnt.
- Andere TG gewählt: Ansicht schließt, Protokoll läuft weiter; zurück auf der TG kommt sie wieder. Nach „Normale
  Ansicht“ holt der Knopf „Runde“ im grünen Empfangsfeld der Betriebsmaske sie zurück.
- Menü → Runden → Rundenprotokoll: ohne Live-Liste; „Rundenansicht öffnen“, „Runde beenden“, „Protokoll jetzt
  starten“ und Rückblick auf gespeicherte Runden. Zusammenfassung und JSON mit Listenreihenfolge und Rundenleiter.
- Tests: `tests/test_digifunk_rundenansicht_021378.py`.

## 0.2.1.377 – DigiFunk: Rundenprotokoll (wer wann wie lange spricht)

- **Wunsch Axel 15.12. („Jetzt umsetzen“):** Während einer Funkrunde zählt DigiFunk automatisch mit, wer spricht –
  aus den erkannten Rufzeichen/DMR-IDs auf der TG der Runde, ohne Mikrofonweitergabe. Neu `carendmr/digifunk/round_log.py`
  (Qt-frei): Durchgänge mit Rufzeichen, Beginn, Dauer; eigene Durchgänge mit dem eigenen Rufzeichen (nur auf der TG der
  Runde); Teilnehmer in der Reihenfolge des ersten Einstiegs mit Durchgängen, letzter und gesamter Sprechzeit; wer als
  Nächstes dran ist; Rundendauer. Durchgänge unter 2 s zählen nicht, Lücken derselben Station bis 1,5 s werden
  zusammengelegt.
- Start automatisch mit dem Rundenbeginn (neuer Schalter „Protokoll führen“ je Runde, Vorgabe ein; Feld `protocol` in
  `digifunk_runden.local.json`, auch im Studio erhalten) oder von Hand: Runden → „Rundenprotokoll“ → „Protokoll jetzt
  starten“ (auf der eingestellten DMR-TG).
- Ende jederzeit mit „Runde beenden“ (mit Rückfrage) oder von selbst nach 20 Minuten ohne Durchgang; die Stille zählt
  nicht zur Rundendauer. Meldung mit Teilnehmern, Durchgängen und Dauer.
- Speicherung in `Runden/` mit dem Namen der Rundenaufnahme (`Funkrunde_<Datum>_<Uhrzeit>_<Name>`): `.json`
  (vollständig), `.csv` (Semikolon, für Excel) und `.txt` (Zusammenfassung). Die Seite „Rundenprotokoll“ zeigt
  gespeicherte Runden und deren Zusammenfassung. Box unverändert.
- Tests: `tests/test_digifunk_rundenprotokoll_021377.py`.

## 0.2.1.376 – Box-Kurzanleitung neu gestaltet (Tasten, Kombinationen, Sondermodi)

- **Wunsch Axel 15.12.:** `docs/box/CarenDMR-Box_Kurzanleitung.pdf` neu gestaltet (3 Seiten A4, Stil der
  CarenFM-Anleitung), Stand main mit YSF (Entscheidung Axel). Seite 1: gezeichnetes Tastenbild (Draufsicht nach dem
  Prototyp, fühlbare Zeichen) und alle Einzeltasten; Seite 2: Kombinationen mit markierten Sicherheitsgriffen,
  Nummerneingabe, Fernwartung, WLAN-Hotspot, Sprachbefehle, Ein-/Ausschalten; Seite 3: Einrichtung und Tipps.
- Neu gegenüber 0.2.1.311: X doppelt = DMR ↔ YSF, Info lang mit Rufzeichen, Fernwartungs-Zeitlimits.
- `packaging/make_box_kurzanleitung.py` liest Zeiten, Ziffern und Hotspot-Daten aus dem Code; Handyfoto wird nach
  EXIF aufgerichtet.
- Tests: `tests/test_box_kurzanleitung_021374.py` (jede Taste/Geste der Belegung ist in der Anleitung erklärt).
- Nummer 0.2.1.374 nicht vergeben: dieser Stand kam nach 0.2.1.375 (Doku-Ordner) nach main, PDF liegt jetzt unter `docs/box/`.

## 0.2.1.375 – Doku nach Teilprojekten geordnet, Hardware-Blätter je Gerät

- **Freigabe Axel 15.12. („jetzt umsetzen“, Phase 2 der Doku-Aufräumung):** `docs/` ist nach Bausteinen geordnet:
  `docs/box/`, `docs/digifunk/`, `docs/pc-client/` je mit `software/` und `hardware/`, dazu `docs/kern/` (Architektur,
  Netze, Codec, Entwicklung, `technical-design/`) und `docs/archiv/` (Word-Dateien 0.2.1.55, `ROADMAP.md` aus dem
  Hauptordner, `history/`, `entwurf/`). Im `docs/`-Hauptordner bleiben nur `DOKU_UEBERSICHT.md`,
  `GERAETE_VERGLEICH.md` und die beiden offene-punkte-Listen. Dateinamen bleiben gleich (Verschieben per `git mv`).
- Neu: Hardware-Blätter `docs/box/hardware/HARDWARE_BOX.md`, `docs/digifunk/hardware/HARDWARE_DIGIFUNK.md` (mit
  Stückliste aus dem Repo) und `docs/pc-client/hardware/HARDWARE_PC_CLIENT.md` (PC und Pico-Tastenfeld), je mit
  Abschnitt „Weg zur Platine“: was im Prototyp provisorisch ist und was vor dem KiCad-Layout nach der Pilotphase
  festgelegt werden muss. Nur im Repo Belegtes, Lücken als „offen“ markiert. Box und DigiFunk strikt getrennt
  (Box: Pi 4B, I2S, keine USB-Soundkarte).
- Neu: `docs/GERAETE_VERGLEICH.md` – Box, DigiFunk, PC-Client und Pico-Tastenfeld nebeneinander.
- `docs/DOKU_UEBERSICHT.md` neu gegliedert (Software/Hardware je Baustein). Pfade in Code-Kommentaren, Skripten
  (`build_box_sim.ps1`, `build_release.ps1`, `build_setup.bat`, `*.spec`, Testreflektor-Skripte), Tests, `README.md`,
  `CLAUDE.md` und offene Punkte nachgezogen. `hardware/` bleibt unverändert (CAD-Skripte verweisen aufeinander).
  Ausnahme: `carendmr/box/favorites.py` (von DigiFunk mitbenutzt) bleibt unangetastet, alter Pfad nur im Kommentar.
  Ältere CHANGELOG-Einträge nennen weiter die alten Pfade.
- Tests: `tests/test_doku_ordner_021375.py`.

## 0.2.1.373 – CarenFM-Anleitung als gestaltetes PDF für Jens

- **Wunsch Axel 14.12.:** Statt `Anleitung.txt` liegt dem Simulator-ZIP jetzt `CarenFM-Anleitung.pdf` bei (3 Seiten
  A4): Worum es geht, was CarenFM im FM-Funknetz einhält, Messwerte vom eigenen Testreflektor, drei bebilderte
  Schritte (Starten, Zugang eintragen, Bedienen), Quellcode und Bitte um Freigabe.
- Erzeugt mit `packaging/make_carenfm_anleitung.py` (reportlab, wie die Box-Kurzanleitung); Bildschirmfotos aus dem
  echten Programm mit `packaging/make_carenfm_screenshots.py` (Web-Seiten), dazu Axels Fotos: echte Box (Prototyp,
  so zugeschnitten, dass nur die Box zu sehen ist), Simulator unter Windows, Dashboard-Durchgänge ohne Verlust.
  Beispielwerte, keine Zugangsdaten.
- Box-Web-Seite „FM-Funknetz“: statt „Für die Box gilt das Rufzeichen DK7EE-TRX“ steht jetzt „Rufzeichen und Key
  vergibt der Betreiber des FM-Funknetzes“ (galt nur für Carens Box und verwirrte Prüfer).
- Tests: `tests/test_carenfm_anleitung_021373.py`.

## 0.2.1.372 – Box-Simulator als Windows-ZIP für FM-Prüfer

- **Entscheidung Axel 14.12.:** Jens (DJ1JAY) bekommt den Simulator als eigenes Windows-ZIP ohne Python.
  Neu `packaging/build_box_sim.ps1` und `packaging/BoxSimulator.spec` (Startpunkt `packaging/box_sim_entry.py`):
  Bridge-Firmwareprüfung wie beim Setup, Opus aus MSYS2, ohne Hauptfenster/DigiFunk/QtWebEngine, Abbruch bei
  `*.local.json` oder Firmware im Paket, Abhängigkeitsprüfung, ZIP mit SHA-256.
- Im ZIP: „CarenFM-Simulator starten.bat“ und `Anleitung.txt` (aus `docs/CARENFM_SIMULATOR_ANLEITUNG.md`).
- Neuer Schalter `--nur-fm` (nur mit `--box-sim`): Die Box startet gleich im FM-Netz, ohne DMR-Station
  (`BoxHardware.start_in_second_network`, auf dem Pi aus). Die Exe legt ihre Daten tragbar in `daten` neben sich.
- FM-Senden bleibt auf Heimnetz-Reflektoren beschränkt; gegen fm-funknetz.de nur Empfang.
- **Wunsch Axel 14.12.:** Messwerte jeder Sendung zusätzlich in `logs\fm_tx_messwerte.csv`, mit denselben Spalten wie
  der Dashboard-Export `/api/durchgaenge.csv` (Pakete = gesendete Rahmen, „verloren“ leer). So liegen Sende- und
  Empfangsseite fürs Prüfprotokoll nebeneinander.
- FM-Client: UDP-Folgenummer unter Sperre. Heartbeat- und Sende-Thread konnten dieselbe Nummer vergeben, der
  Reflektor verwirft dann das zweite Paket (Hinweis aus der Testreflektor-Prüfung).
- Tests: `tests/test_box_sim_zip_021372.py`.

## 0.2.1.371 – CarenFM-Senden: Pegel je Durchgang und Client-Prüfungen

- **Wunsch Axel 14.12. („1 - 4 umsetzen“), Client-Seite:** Nach jeder FM-Sendung im Simulator steht im Protokoll
  eine Zeile 📏 „FM gesendet: Dauer, Rahmen, Spitze … dBFS, Mittel … dBFS (Grund fürs Ende)“. Gemessen werden die
  gesendeten int16-Werte nach Pegel und Begrenzung: Spitze 20·log10(max|x|/32768), Mittel als RMS in dBFS. Wie oft
  begrenzt wurde, zählt ebenfalls mit. Gleiche Definition wie die Messung am Reflektor (Testreflektor-Thread).
- Testdaten: fehlende FM-Test-TGs (20, 21, 9990) werden auch in eine vorhandene Favoriten-Datei ergänzt, auf freie
  Plätze, Belegtes bleibt (Axels Datei vom ersten Start hatte nur TG 20).
- Netzabbruch beim Senden: Senden hört sofort auf („Verbindung unterbrochen“), kein Flush ins tote Netz.
- Client-Prüfungen fürs Prüfprotokoll: `tests/test_carenfm_senden_021367.py` (PTT-Ende, Zeitlimit 120 s,
  Netzabbruch, kein Selbstauftasten, Pegel, Übersteuerung). Box auf dem Pi unverändert (FM dort nur Empfang).

## 0.2.1.370 – FM-Funknetz: höchstens 30 Monitor-TGs, Software-Name fest CarenFM

- **Wunsch Axel 14.12.** (Vorgaben des FM-Funknetzes für Apps): Es werden höchstens **30 Talkgroups
  mitgehört** (TgMonitor). Mehr Einträge in `fm_funknetz.local.json` werden mit Klartext abgelehnt
  („Höchstens 30 mitgehörte Talkgroups …“); doppelte zählen einmal. Auch die Protokollschicht sendet nie mehr als 30.
- **Software-Kennung zentral fest:** eine Konstante `SOFTWARE_NAME` in `carendmr/svxreflector/config.py`, derzeit
  „CarenFM“ (beim FM-Funknetz beantragt; ob der Name allgemeiner wird, entscheidet Axel noch). Das Eingabefeld auf der Box-Web-Seite „FM-Funknetz“ ist weg, dort steht
  die Kennung nur noch als Text. Ein anderer Eintrag `software_name` in der Datei wird ignoriert; Namen anderer
  Programme bleiben gesperrt.
- Box und DigiFunk: kein Bedienunterschied (FM in der Box ausgeblendet, nur Empfang). `box-stabil` unverändert.
- Tests `tests/test_fm_monitor_grenze_021370.py`, angepasst `test_fm_software_name_02196.py`,
  `test_box_fm_page_021100.py`. Ursprünglich als 0.2.1.364 vorbereitet.

## 0.2.1.369 – FM-Testreflektor: kein falscher „1 Paket verloren“ mehr

- **Befund Axel 14.12. (16:16–16:18, Simulator gegen Testreflektor, TG 9990):** Das Dashboard meldete bei jedem
  Durchgang „1 Pakete verloren“, auch beim Echo im LAN. Ursache: Stationen zählen Audio, Heartbeat und Flush mit
  einem gemeinsamen UDP-Zähler (SvxLink `m_next_udp_tx_seq`, CarenFM ebenso); ein UDP-Heartbeat mitten im
  Durchgang sah im Mitschnitt wie eine Lücke aus. Jetzt führt der Mitschnitt die letzte Folgenummer je Station
  über alle UDP-Nachrichten. Zur Kontrolle nennen die Hinweise jetzt die fehlenden Folgenummern
  („1 Pakete verloren (seq 1300)“) und andere UDP-Nachrichten im Durchgang („dazwischen: Heartbeat seq 1200“);
  ein echter Verlust steht zusätzlich im Reflektor-Log („UDP frame(s) lost“). Tests: `tests/test_fm_testreflektor_pegel_021366.py`.

## 0.2.1.366 – FM-Testreflektor: Pegel und Verhalten je Durchgang, Prüfprotokoll für Jens

- **Axel 14.12. („1 - 4 umsetzen“), Reflektor-Seite:** Neue Dashboard-Tabelle „Durchgänge“ – jede beim Reflektor
  ankommende Sendung mit Station, TG, Dauer, Paketen, verlorenen Paketen, Spitze und Mittel in dBFS (Opus dekodiert,
  gleiche Definition wie der Simulator), Ende (sauber mit FlushSamples / ohne) und Hinweisen (länger als 120 s,
  Verluste, Übersteuerung, sehr leise). CSV-Export `/api/durchgaenge.csv` für das Prüfprotokoll.
- Referenzstation mit Original-SvxLink: Benutzer `DK7EE-REF` in der Reflektor-Vorlage, Anleitung in
  `docs/FM_TESTREFLEKTOR.md`. Zielpegel nennt Jens, nichts angenommen.
- Neu `docs/FM_PRUEFPROTOKOLL.md`: Vorlage mit 13 Prüfpunkten (Kennung, Anmeldung, nur PTT, PTT-Ende, 120 s,
  schneller PTT-Wechsel, Netzabbruch, 30 Monitor-TGs, nur TG 20, Pegel, Klang, Reflektor-Log, nur offizielle
  Schnittstellen), Pegeltabelle und Anlagen; Client-Werte kommen aus 0.2.1.367.
- Tests: `tests/test_fm_testreflektor_pegel_021366.py` (u. a. echter Opus-Sinus gegen die Definition).

## 0.2.1.363 – Box-Simulator am PC (Box-Bedienung ohne Hardware testen)

- **Wunsch Axel 14.12.:** `python main.py --box-sim` (bzw. `.\start_box_sim.bat`) startet die Box-Software
  am PC, mit demselben Code wie auf dem Pi. Fenster mit dem Box-Tastenfeld (Plätze 1–4, ◀ ▶, + −, X, Info,
  PTT, großer Kreis), kurz, lang und doppelt aus der echten Drückzeit; Kombinationen über die PC-Tastatur
  oder Einrasten per Rechtsklick. Daneben das HDMI-Statusbild der Box und ein Protokoll aller Ansagen.
- Neue Hardware-Schicht `carendmr/box/hardware.py`: `run_box_keypad(..., hardware=…)` ersetzt
  GPIO-Tasten, Vibration, Stimme, Statusanzeige und Ausschalten und schaltet WLAN-Einrichtung, Neustart,
  Fernwartung und Selbst-Update ab. Ohne Angabe läuft auf dem Pi unverändert der bisherige Code
  (`--box-keypad` unverändert, `box-stabil` nicht berührt, DigiFunk-Code nicht geändert).
- Stimme am PC: Piper mit dem Box-Modell (`voices\de_DE-thorsten-medium.onnx`), wenn vorhanden, sonst
  Windows-Sprachausgabe (eine geladene PowerShell), sonst espeak-ng oder nur Text.
- Testdaten beim ersten Start (Wunsch Axel 14.12.): fehlt `box_favorites.local.json`, übernimmt der Simulator
  die DMR-Favoriten des PC-Clients (Plätze 1–4) und legt FM TG 20, 21 und 9990 auf die Plätze 1–3 (auch nachträglich,
  wenn noch keine FM-Favoriten da sind); vorhandene Favoriten bleiben.
- `--box-sim --fm`: zweites Netz FM, Vorgabe Testreflektor `config\fm_testreflektor.local.json`, eigene Datei
  mit `--fm-config`.
- **FM-Senden im Simulator, nur gegen den Testreflektor** (Axels Entscheidung 14.12.): PTT sendet Opus über
  `svxreflector/transmit.py`, aber nur an Reflektoren im Heimnetz (gegen fm-funknetz.de gesperrt). Es gelten die
  Funknetz-Vorgaben: nur PTT, Zeitlimit 120 s, Pegel −6 dB unter der DMR-Mikrofonverstärkung. Auf der echten Box
  bleibt FM nur Empfang (`BoxHardware.fm_transmit` ist dort aus). FM-Testfavoriten: TG 20, 21, 9990 Papagei.
  `*.local`-Namen (mDNS) gelten als Heimnetz, auch wenn Windows dafür die öffentliche IPv6 des Pi liefert; ist
  Senden trotzdem gesperrt, sagt die Box den Grund mit Rechnernamen an.
- Kleinere Box-Anpassungen ohne Verhaltensänderung auf dem Pi: `start_status_display` nimmt optional einen
  anderen Bildschirm, `make_fm_operation` optional eine andere Zugangsdatei, die IP für die Ansage wird nur
  übernommen, wenn sie eine Adresse ist (Windows liefert bei `hostname -I` eine Fehlermeldung), und die
  Ausgabe wird fest als UTF-8 gelesen (sonst Absturz des Lese-Threads an der OEM-Codepage, Axels Test 14.12.).
- Doku `docs/BOX_SIMULATOR.md` (in DOKU_UEBERSICHT eingetragen). Tests: `tests/test_box_simulator_021363.py`
  (auch ein ganzer Box-Start mit Simulator-Hardware und das Fenster).
## 0.2.1.362 – FM-Funknetz: Nodeinfo nach SvxLink-Vorlage, Quellen nur SvxLink

- **Wunsch Axel 14.12.** (Vorgaben des FM-Funknetzes für Apps): Die Nodeinfo folgt jetzt der Vorlage
  `node_info.json` des Original-SvxLink: `sw` (CarenFM), `swVer`, `nodeClass` (`hotspot`), `sysop`
  (Rufzeichen ohne Zusatz) und – wenn in `fm_funknetz.local.json` als `node_location` eingetragen –
  `nodeLocation`. Die Felder `callsign` und `Website` entfallen. Ein gespeicherter Standort bleibt beim
  Speichern über die Box-Web-Seite erhalten.
- Quellenangaben (`carendmr/svxreflector/__init__.py`, `docs/FM_FUNKNETZ.md`, Box-Konzept) nennen nur
  noch das Original-SvxLink als Grundlage.
- Box und DigiFunk: kein Bedienunterschied (FM in der Box weiterhin ausgeblendet, nur Empfang).
- Test `tests/test_fm_node_info_021362.py`.

## 0.2.1.361 – FM-Testreflektor: Echo TG 9990 und Leitungs-Monitor im Dashboard

- **Wunsch Axel 14.12.:** Echo (Papagei) für den Testreflektor: `DK7EE-ECHO` auf TG 9990 nimmt jede Sendung auf
  (höchstens 60 s) und spielt sie eine Sekunde nach dem Ende unverändert zurück. Dienst `carendmr-fm-echo`,
  sendet nur ins Heimnetz. Im Dashboard steht unter dem Rufzeichen „Echo TG 9990 (Testreflektor)“.
- **Wunsch Axel 14.12.:** Neuer Dashboard-Abschnitt „Leitung“: was zwischen Stationen und Reflektor über
  Port 5300 läuft – TCP-Nachrichten mit Namen und Feldern (ProtoVer, AuthResponse, ServerInfo, NodeInfo,
  SelectTG, TalkerStart/Stop …; Challenge und HMAC nie im Klartext), UDP-Sprache je Durchgang zusammengefasst
  (Pakete, Folgenummern, Größe, Rate), Richtung, Station, Zähler; Heartbeats ausblendbar, Anhalten möglich.
- Passiver Mitschnitt per Linux-Raw-Socket (`tools/fm_testreflektor_mitschnitt.py`, nur Standardbibliothek);
  nur der Dashboard-Dienst bekommt dafür `CAP_NET_RAW`. Einrichtungs- und Entfernen-Skript ergänzt,
  Benutzer `DK7EE-ECHO` in der Reflektor-Vorlage. DigiFunk- und Box-Code unverändert.
- Tests: `tests/test_fm_testreflektor_echo_mitschnitt_021361.py`.

## 0.2.1.359 – FM: Dashboard für den eigenen Testreflektor

- **Wunsch Axel 14.12.:** Wie bei anderen Reflektoren zeigt eine Webseite, was im Testreflektor passiert:
  `http://digifunk.local:8096/`. Oben „Jetzt“: wer spricht (Eingang) auf welcher TG und wer den Ton bekommt
  (Ausgang). Dazu verbundene Stationen (TG, Mithör-TGs, Software, Protokoll, Nodeinfo), „Zuletzt gehört“ mit
  Dauer und Hörern, Ereignisse (verbunden, getrennt, TG-Wechsel, spricht, fertig) und die letzten Log-Zeilen.
- Datenquellen nur lokal: Status-Schnittstelle des svxreflector (8095) und `/var/log/svxreflector`; der Browser
  wird per Server-Sent Events sofort aktualisiert. Nur Python-Standardbibliothek
  (`tools/fm_testreflektor_dashboard.py` mit `.html`).
- Das Einrichtungsskript legt den Dienst `carendmr-fm-dashboard` an (Port 8096, Portprüfung), das
  Entfernen-Skript nimmt ihn wieder weg. DigiFunk- und Box-Code unverändert.
- Tests: `tests/test_fm_testreflektor_dashboard_021359.py`.

## 0.2.1.356 – FM: Empfangstest gegen den eigenen Testreflektor bestanden

- 14.12.2026: PC (Windows 11) hat über den Test-SvxReflector 24.02 auf dem DigiFunk-Pi die Pieptöne des
  Testsenders empfangen (3 × 3 gehört). Ergebnis und Opus-Hinweis für Windows in `docs/FM_TESTREFLEKTOR.md`;
  offener Punkt „Empfangstest“ erledigt, als Nächstes Senden zuerst gegen den Testreflektor erproben.
- Nur Doku, kein Code geändert.

## 0.2.1.355 – FM: eigener Test-SvxReflector auf dem DigiFunk-Pi

- **Wunsch Axel 14.12.:** Ein eigener SvxReflector (Original-SvxLink, Debian-Paket 24.02 auf Trixie) läuft im
  Heimnetz auf dem DigiFunk-Pi, damit der FM-Client getestet werden kann, ohne das FM-Funknetz zu belasten
  (Vorgabe DJ1JAY: nur TG 20, eigener Testreflektor). Port 5300 TCP/UDP, Status auf 8095, Benutzer
  DK7EE-TEST und DK7EE-SENDER, Passwort wird beim Einrichten zufällig erzeugt und bleibt auf dem Pi.
- `packaging/fm_testreflektor_einrichten.sh` prüft ohne Zusatz nur (Paketversion, freie Ports, DigiFunk-Dienste),
  `--installieren` richtet ein, `--aus-quellcode` baut 24.02 für Bookworm (noch nicht erprobt);
  `packaging/fm_testreflektor_entfernen.sh` entfernt alles wieder. Geprüft: Das Bookworm-Paket 19.09.2 spricht
  nur Protokoll 1.0 und lehnt CarenFM ab.
- `--fm-listen --fm-config DATEI`: eigene Zugangsdatei (z. B. `config/fm_testreflektor.local.json`), die echte
  `fm_funknetz.local.json` bleibt unberührt.
- `tools/fm_testsender.py`: sendet Pieptöne als zweite Station auf TG 20 – nur an Adressen im Heimnetz, nie ins
  FM-Funknetz.
- DigiFunk- und Box-Code unverändert. Doku: `docs/FM_TESTREFLEKTOR.md` (in DOKU_UEBERSICHT eingetragen).
- Tests: `tests/test_fm_testreflektor_021355.py`.

## 0.2.1.353 – Box: YSF statt FM – X doppelt wechselt zwischen DMR und YSF

- **Wunsch Axel 14.12.:** Die Box kann jetzt auch YSF (C4FM), hören und senden. „X doppelt“ wechselt
  zwischen DMR und YSF; das FM-Funknetz ist ausgeblendet, bleibt aber eingebaut. Neue Einstellung in der
  Web-Verwaltung unter **Bedienung → Funknetze**: zweites Netz YSF (Vorgabe), FM-Funknetz oder keins –
  wirkt sofort.
- **Vorbelegt:** Reflektor YSF 26200 „DE-Deutschland“ mit den Räumen „Deutschland“ (63, Platz 1) und „Echo“
  (99, Platz 2). Jeder Raum ist ein eigener Favorit; Blättern, Plätze 1–4, Speichern und Löschen wie bei DMR.
- **Ansagen:** „Netz YSF, Deutschland, Raum 63.“ beim Wechsel; Info kurz „Netz YSF. Reflektor 26200, Raum 63
  Deutschland. Lautstärke …“; X kurz sagt das Rufzeichen der sprechenden bzw. zuletzt gehörten Station
  (Buchstabieralphabet je nach Einstellung, Zusatz wie „-APP“ entfällt). Klappt YSF nicht, sagt die Box den
  Grund und bleibt bei DMR; reißt die Verbindung ab, geht sie zurück zu DMR.
- **Senden:** PTT sendet im DN-Modus in den Raum des Favoriten (Mikrofon und Sprach-Codec wie bei DMR,
  gleiches Sendezeitlimit), der Empfang ist dabei stumm. Beim Wechsel in einen anderen Raum schickt die Box
  einmal kurz Kopf und Ende ohne Sprache – wie der kurze PTT-Druck am Yaesu-Gerät.
- **Web-Verwaltung:** Talkgroups → „zu YSF wechseln“: Favoriten mit Reflektor und Raum (Auswahlliste mit
  Namen), neuer Abschnitt „Räume von YSF 26200 übernehmen“ zum Ankreuzen (Raumliste aus dem Dashboard von
  ysf-deutschland.de, einmal geladen und 30 Tage gespeichert). Statusanzeige zeigt „YSF 26200“ und den Raum.
- YSF-Favoriten liegen in `config/box_ysf_favorites.local.json`; die DMR/FM-Datei bleibt unverändert (DigiFunk
  nutzt sie mit). Die Sicherung enthält die YSF-Favoriten. Nur der gemeinsame Kern `carendmr/ysf`, DigiFunk
  war Vorbild und ist nicht geändert. VW-Rahmen (Vollrate) sind weiterhin nicht hörbar.
- Doku: Handbuch (Netz wechseln, Web-Verwaltung, Sprachbefehl, Tastenübersicht – als „ab 0.2.1.353“ markiert),
  Abnahme-Checkliste Abschnitt D2 „YSF“. Die Kurzanleitung (PDF) bleibt bis zur Freigabe auf dem Stand für Caren.
- Tests: `tests/test_box_ysf_021353.py`.

## 0.2.1.352 – Box: Info lang sagt das Rufzeichen der Station an

- **Wunsch Axel 14.12.:** Der volle Status (Info-Taste lang) beginnt jetzt mit dem Rufzeichen der eingetragenen
  Station, immer im NATO-Alphabet buchstabiert, z. B. „Rufzeichen Delta Lima 9, Alfa Foxtrot. Version …, WLAN …,
  IP-Adresse …“. So hört man sofort, für wen die Box angemeldet ist (DK7EE beim Testen, DL9AF bei Caren).
- Das Rufzeichen wird bei jedem Druck frisch aus der Station gelesen; eine Änderung in der Web-Verwaltung gilt
  sofort. Ohne eingetragene Station entfällt der Teil, der Rest der Ansage bleibt wie bisher.
- Tests: `tests/test_box_status_rufzeichen_021352.py`.

## 0.2.1.351 – Box-Doku: Freigabestand 0.2.1.350

Nur Dokumentation. `box-stabil` steht seit 14.12.2026, 09:19 Uhr, auf **0.2.1.350** (Talkgroups aus der
BrandMeister-Liste übernehmen, von Axel an der Box getestet); damit geht die Box am 15.12. an Caren
(Entscheidung Axel 14.12.). Einrichtung (Freigabestand) und Abnahme-Checkliste (Version, Ansage „Prüfe
Update“) nennen jetzt 0.2.1.350; der Testpunkt aus `docs/offene-punkte.md` ist erledigt.

## 0.2.1.350 – Box: Talkgroups aus der BrandMeister-Liste übernehmen

- **Wunsch Axel 14.12.:** Auf der Seite „Talkgroups“ der Web-Verwaltung (nur DMR) gibt es den neuen Abschnitt
  „Aus BrandMeister übernehmen“. Suche nach Nummer oder Name (z. B. „262“ zeigt alle deutschen Talkgroups samt
  Untergruppen, „Sachsen“ sucht im Namen), höchstens 200 Treffer als Tabelle mit Ankreuzfeldern. „Ausgewählte
  als Favoriten übernehmen“ hängt die angekreuzten TGs mit dem BrandMeister-Namen, Zeitschlitz 2 und
  Gruppenruf an (9990 Papagei als Privatruf). Was schon in der Liste steht, ist als „schon Favorit“ markiert
  und wird übersprungen; eigene Namen bleiben.
- Quelle ist dieselbe Liste wie für die Namensansage (`api.brandmeister.network/v2/talkgroup`, gespeichert in
  `config/bm_talkgroups.local.json`, höchstens wöchentlich neu). Neu: „BrandMeister-Liste jetzt neu laden“.
  Ohne Suchbegriff wird nichts heruntergeladen; ohne Internet gilt die gespeicherte Liste.
- Ohne JavaScript bedienbar, Ankreuzfelder mit Nummer und Namen beschriftet, Trefferzahl als Statusmeldung.
- `--box-web` nennt beim Start jetzt `http://localhost:8080` statt fest `carendmr-box.local` (am PC war das
  irreführend – es ist die Adresse der Box). Am Windows-PC bewusst nur localhost: `<PC-Name>.local` löst bei
  installiertem Tailscale auf die Tailscale-Adresse auf, und die Web-Verwaltung zeigt dann „Fernwartung aus“
  (Schutz der Box, gewollt). Unter Linux zusätzlich `http://<Rechnername>.local:8080`.
- Tests: `tests/test_box_bm_talkgroups_021350.py`.

## 0.2.1.349 – Box-Stückliste: Angaben von Axel, Platinen-Layout als nächster Schritt

Nur Dokumentation. Stückliste: Bezugsquelle aller Teile Amazon, Netzteil Standard-USB-C 5 V / 5 A, microSD
Standard 32 GB. Kabelfarben und Innenfotos werden beim Prototyp nicht erfasst (Box ist verschraubt); die
Platzhalter sind entfernt. Neuer offener Punkt: nach bestandener Pilotphase Platinen-Layout (KiCad).

## 0.2.1.347 – Offene Punkte: Hostname der Box geklärt

Nur Dokumentation. Der Hostname der Box ist unverändert `carendmr-box` (Shell auf der Box: `axel@carendmr-box`);
Handbuch und Ansage (`carendmr-box.local`) stimmen. Der Prüfpunkt aus 0.2.1.346 ist aus `docs/offene-punkte.md`
entfernt.

## 0.2.1.346 – Box-Doku: Stand I2S, Stückliste, Abnahme-Checkliste, Doku-Übersicht

Nur Dokumentation, kein Code. Betrifft die Box nicht (`box-stabil` bleibt 0.2.1.345).

- **Box-Einrichtung** (`docs/CARENDMR_BOX_PI_EINRICHTUNG.md`): Abschnitt 6 prüft jetzt Ton und Mikrofon über I2S
  (Karte `sndrpigooglevoi`), USB-Soundkarte nur noch als Rückfall. Abschnitt 8.4: kein dmix nötig seit
  0.2.1.143; eine alte `/etc/asound.conf` muss die Karte per **Name** statt Nummer (`hw:1,0`) ansprechen –
  Ursache der fehlenden Startansage vom 14.12.2026 (voiceHAT war `card 2`). Neuer Abschnitt 13
  „Bekannte Stolpersteine“ (Kartennummer, 7-stellige DMR-ID, Box auf `main` statt `box-stabil`).
- **Box-Konzept** und **Gehäuse-README**: USB-Soundkarte und PAM8302 als überholt gekennzeichnet, Verweise auf
  die gültige Verdrahtung (I2S), Stückliste und `box2`.
- Neu: `docs/CARENDMR_BOX_STUECKLISTE.md` (Platzhalter für Bezugsquellen und Kabelfarben),
  `docs/CARENDMR_BOX_ABNAHME.md` (Checkliste vor der Übergabe), `docs/DOKU_UEBERSICHT.md` (was liegt wo, je
  Baustein). `CLAUDE.md` verweist auf die Übersicht.
- `docs/offene-punkte.md`: Nachlieferungen (Fotos, Kabelfarben, Bezugsquellen), Hostname prüfen, Doku-Aufräumen
  nach der Übergabe.
- Tests: `tests/test_box_doku_021346.py`.

## 0.2.1.345 – FM-Funknetz: Key wird bereinigt eingelesen

- Der Key aus `config/fm_funknetz.local.json` wird jetzt ohne Leerzeichen, Tabs und Zeilenumbrüche am Anfang
  und Ende gelesen (`load_fm_config`, gespeicherter Key in `save_fm_config` und im FM-Formular der Box). Beim
  Kopieren aus der Mail rutscht so etwas leicht mit hinein; der HMAC passte dann nicht und der Server hätte
  „Access denied“ gemeldet. Rufzeichen, Host und Software-Name wurden schon bereinigt.
- Tests: `tests/test_fm_key_strip_021345.py`.

## 0.2.1.344 – DigiFunk: keine Meldung für Funkfreunde und Ausguck auf der eigenen TG

- **Fehler (Axel 13.12.):** Stand man schon auf der TG (z. B. 26538 Nordharz) und ein Funkfreund sprach dort,
  kam trotzdem Text und Ansage – das QSO wurde leiser und die Ansage lag darüber. Jetzt gibt es auf der TG, auf
  der man gerade zuhört, **gar keine Meldung** (auch nicht im Studio), für Funkfreunde und „Rufzeichen
  beobachten“ (Ausguck). Die Sperrzeit wird dabei nicht verbraucht: spricht der Freund später, während man auf
  einer anderen TG ist, meldet es wie gewohnt. Wer vor dem Abholen der Meldung auf die TG wechselt, bekommt sie
  ebenfalls nicht mehr.

## 0.2.1.343 – DigiFunk: klassische Web-Verwaltung ausgebaut, `digifunk.local:8090` öffnet direkt das Studio

- **Nur noch DigiFunk Studio** (Wunsch Axel 13.12.: „das Studio deckt alles ab“): Die alten HTML-Seiten der
  Web-Verwaltung (Übersicht, Favoriten, Listen, Einstellungen, Logbuch, Anmeldeseite) sind entfernt, ebenso
  „Klassisch“ unten in der Navigation des Studios. `http://digifunk.local:8090` öffnet direkt das Studio; jede
  alte Adresse (`/favoriten`, `/listen` …) und alte Lesezeichen leiten dorthin um.
- Geblieben, weil das Studio es nutzt: Kennwort (PBKDF2), Anmeldung mit Kennwort oder QR-Code, Sperre nach
  Fehlversuchen, Sitzungen mit CSRF-Schutz, Server, nur aus dem Heimnetz. Ohne Kennwort meldet das Studio
  „am Gerät festlegen“.
- Tests auf das Studio umgestellt (Anmeldung, Sperre, Umleitung, echter Server).
- Nebenbei: Test zum Weckwort (`test_candidate_with_command_executes`) fiel unter Last zufällig aus – das
  Test-Mikrofon liefert ohne Pause den nächsten Satz, derselbe Befehl kam doppelt an. Der Test prüft jetzt,
  dass jeder erkannte Befehl „80“ ist (kein Fehler am Gerät).

## 0.2.1.342 – DigiFunk: Hauptansicht bleibt im Bildschirm, Spektrum im Studio-Cockpit

- **Fehler: Hauptansicht rutschte rechts aus dem Bild** (Pi 13.12., Foto: Menü-Knopf, PTT, FAV 4 und „QSO“
  abgeschnitten). Ursache: Die Statusleiste durfte zusammen bis ~1130 px breit werden (Zustandstext bis 440 px,
  Ampel bis 230 px, dazu Knöpfe, Uhr, Menü), z. B. bei langem Text beim Neuverbinden; das Fenster wurde breiter und
  blieb so. Jetzt kürzen sich Zustand und Ampel mit „…“ (kurze Texte stehen wie bisher, Ampel direkt dahinter),
  und die Hauptansicht gibt nie eine Mindestgröße über den Bildschirm hinaus vor – das Fenster bleibt 1024 × 600.
  Test mit allen Texten maximal lang.
- **Studio-Cockpit: Spektrum wie am Gerät** (Wunsch Axel 13.12.): Umschalter „Zuletzt gehört | Spektrum“ (wird
  gemerkt). Balken der Spektrum-TGs live, grün = spricht, darüber wer auf welcher TG spricht, die eingestellte TG
  umrandet. Balken anklicken = vorübergehend auf die TG wechseln wie am Gerät (Rückfrage, wenn „erst fragen“ an
  ist; zurück mit „zurück“). Nur DMR; der TG-Feed läuft nur, solange das Spektrum offen ist.

## 0.2.1.341 – DigiFunk Studio: Navigation wie am Gerät, Runden und Aktivität mit Spektrum pflegen, QSO-Ansicht im Cockpit

- **Navigation wie die Kacheln am Gerät** (Wunsch Axel 13.12.): Cockpit · Meine Gruppen · Logbuch · Runden ·
  Funkfreunde · Ausguck · Aufnahmen · Aktivität · Einstellungen, darunter Tasten, Einrichtung, Sicherung,
  PC-Abgleich, Verlauf. „Leute“ ist aufgeteilt in Funkfreunde (mit Sperrliste) und Ausguck; alte Lesezeichen
  `#/leute` führen zu Funkfreunde.
- **Runden pflegen:** Liste mit nächster Runde, neu/ändern/löschen, aus/ein – Name, TG, Zeitschlitz, Wochentage,
  Beginn, Erinnerung, Aufnahme-Minuten, automatisch wechseln. Gleiche Prüfungen wie am Gerät, jede Änderung im
  Verlauf mit „Rückgängig“.
- **Aktivität mit Spektrum:** live, welche Gruppen gerade Funkverkehr haben (wer spricht, seit wann, zuletzt
  gehört, Anzahl), „Hinhören“ wählt die TG am Gerät, Scanner ein/aus. Der TG-Feed läuft nur, solange die Seite
  offen ist (30 s Nachlauf). Spektrum-Liste pflegen: TGs hinzufügen, sortieren, entfernen, Alarm- und Heimat-TG,
  Ansage, „erst fragen“, Startansicht; über die Einstellungen, also auch mit „Rückgängig“.
- **Cockpit – Knopf „QSO“ (nur am PC):** zum aktuellen oder letzten Sprecher (auch in der Liste „Zuletzt
  gehört“) Foto, Name, Ort, Locator, CQ/ITU/LoTW, Entfernung und Richtung mit Windrose wie am Gerät; „Ins Logbuch“
  (ADIF, optional QRZ.com), „Als Funkfreund“, „Beobachten“. Daten und Foto liefert das Gerät, der Browser fragt
  QRZ.com nicht selbst. Keine Karte (Axel).

## 0.2.1.340 – DigiFunk nach dem Pi-Test 13.12.: WLAN-Seite passt wieder, Symbole vor allen Knöpfen, Einrichtung in Gruppen, Update holt DigiFunk-Pakete, „digifunk.local“ kommt nach WLAN-Wechsel zurück

- **WLAN-Seite – „Zurück“ halb abgeschnitten (Ursache von Axel gefunden):** Die Zeile „Verbunden mit
  „netplan-wlan0-Minimaus24“ (Minimaus24)“ brach um und schob die Seite über 600 px. Solche technischen Namen, die
  das Pi-System beim Einrichten mit dem Raspberry Pi Imager vergibt, zeigt DigiFunk jetzt als Netznamen
  („Minimaus24“) – am Gerät, in der Statuszeile und im Studio. Ist der Name gleich dem Netznamen, fällt die Klammer
  weg. Die Zeile bleibt einzeilig, zu lange Namen werden mit „…“ gekürzt. Meldungen oben auf jeder Menüseite
  höchstens zwei Zeilen.
- **WLAN-Seite – Knöpfe paarweise** (Vorschlag Axel): „Bevorzugen | Nach hinten“ und „Ändern … | Entfernen“
  nebeneinander, 4 statt 6 Zeilen; Pfeil-Symbole statt ▲/▼.
- **WLAN-Seite – kein falsches „kein WLAN“ mehr beim Öffnen:** bis zum ersten Ergebnis steht „WLAN wird gelesen –
  einen Moment …“, Knöpfe gesperrt. Die gespeicherten Netze kommen jetzt sofort, die Suche nach Netzen in
  Reichweite läuft danach.
- **Symbole vor allen Knöpfen** (Wunsch Axel): rund 20 Knöpfe hatten keins, u. a. „WLAN: …“, „Station: …“,
  „Handy oder PC koppeln“, „Kontakte/TG-Liste aktualisieren“, „Neues Netz …“, „Jetzt verbinden“, „QSO löschen“.
  Neue Symbole WLAN, QR-Code, Station. Ein Test prüft jetzt alle Knöpfe der Menüseiten.
- **Einstellungen → Einrichtung in Gruppen** wie am Handy: Verbindungen (WLAN, Web-Verwaltung, Koppeln,
  Kennwort) · Station und BrandMeister (Station, Standort, Serverwechsel) · Daten aktualisieren (Kontakte,
  TG-Liste) · Neu beginnen (Ersteinrichtung, zuletzt). Leere Gruppen werden ausgeblendet.
- **Fehler: Update am Gerät installierte neue DigiFunk-Pakete nicht** (darum fehlte `segno` → kein QR-Code). Nach
  jedem Update läuft jetzt auch `pip install -r requirements-digifunk.txt` (schnell, wenn alles da ist).
  `carendmr/box/` bleibt unverändert.
- **Fehler: „digifunk.local“ nach WLAN-Wechsel weg** (Pi 13.12.: avahi meldete „Host name conflict“ und blieb bei
  `digifunk-2.local`). DigiFunk prüft den gemeldeten Namen nach dem Start, nach jedem WLAN-Wechsel und alle
  10 Minuten (Prozesstitel von avahi oder D-Bus, ohne Rechte) und startet avahi bei Abweichung neu (`systemctl`,
  sonst `sudo -n`), höchstens dreimal je Stunde. Hilft das nicht (zweites Gerät gleichen Namens), meldet das Gerät
  den tatsächlichen Namen und zeigt ihn bei den Adressen an.

## 0.2.1.339 – DigiFunk Studio, Stufe 3: Logbuch mit Statistik und Karte, Aufnahmen, Abgleich mit dem Desktop, Befehle mit Strg+K – und das Tastenbild wie die echte Front

- **Logbuch:** alle geloggten QSOs (DMR und YSF) als Tabelle – Suche über Rufzeichen, Name, Ort, Land und TG,
  Filter DMR/YSF, Sortieren per Klick auf die Spalte. QSO löschen (auf Wunsch auch bei QRZ.com, wie am Gerät) und
  nachträglich an QRZ.com senden. ADIF-Datei herunterladen. Löschen steht im Verlauf (ohne Rückgängig, der Browser
  fragt vorher).
- **Statistik:** QSOs, Stationen, Länder, diesen Monat, heute; QSOs je Monat (12 Monate), Uhrzeit, Wochentag,
  Länder, „neue Länder“ (wann zuerst und mit wem), Talkgroups/Reflektoren, häufigste Stationen.
- **Karte:** gearbeitete Stationen auf OpenStreetMap (Freigabe Axel 12.12.), eigener Standort als Haus, Liste mit
  Entfernung daneben. Eigene kleine Karte ohne Bibliothek: Ziehen, Mausrad, Doppelklick, + und −, Pfeiltasten.
  Standorte aus der QRZ.com-Abfrage, die DigiFunk schon für Entfernung und Richtung nutzt – höchstens 5 neue
  Abfragen alle 5 s, gemerkt in `data/digifunk_orte.json`. Die Kacheln lädt nur der Browser (CSP erlaubt allein
  `tile.openstreetmap.org`), DigiFunk selbst fragt dort nichts ab.
- **Aufnahmen:** Aufnahmen (REC), Funkrunden und die Durchgänge für „Nochmal hören“ im Browser abspielen (mit
  Spulen: der Server kann jetzt Dateien stückweise mit „Range“ senden), herunterladen, Textmarken für Audacity,
  löschen. Eine laufende Aufnahme lässt sich nicht löschen.
- **Abgleich mit CarenDMR Desktop:** Favoriten-Datei des Desktops (Favoriten → „Exportieren“, JSON oder CSV) per
  Ziehen und Ablegen → Gerät und PC nebeneinander (gleich / Name anders / nur PC / nur Gerät). „Alle fehlenden
  übernehmen“ oder Auswahl (auch Namen vom PC), mit Rückgängig. Umgekehrt: „Gruppen für den PC herunterladen“ →
  am Desktop „Importieren“.
- **Befehle mit Strg+K** (oder Knopf „Befehle“): z. B. „TG 2623“, „Freund DL1ABC“, „Sperren …“, „Beobachten …“,
  „Logbuch DL1ABC“, „Einstellung Nacht“, „Sicherung jetzt“, Netz wechseln, Stumm, eigene Gruppen hören,
  jeden Bereich öffnen.
- **Tastenbild wie die echte Front** (Foto 12.12.): links Ein/Aus, Stumm, REC; Mitte das Display (zeigt live Kanal
  und Sprecher); rechts LEDs RX/TX (leuchten live), Drehregler, ◀ ▶ / − + / Diskette Herz und darunter das Feld
  5 × 3 (F1 F2 F3 DMR YSF · F4 F5 F6 FN AGC · F7 F8 F9 FUNC PTT). Taste anklicken → kurz/lang wählen; Ein/Aus, PTT
  und Drehregler sind fest (grau). Auf jeder Taste steht klein, was sie tut. Der Tischaufbau bleibt als Liste.
- **Startbildschirm:** Web-App-Manifest, damit „Zum Startbildschirm“ am Handy Name und Symbol hat. Echtes
  Installieren als App bleibt wegen HTTP im Heimnetz nicht möglich (Browser verlangen HTTPS).
- Codeplug-Import folgt, sobald die Beispieldatei der Anytone-CPS da ist.
- Neu: `carendmr/digifunk/studio_desk.py`, `webapp/manifest.webmanifest`; `StationInfo.position()`,
  `web.byte_range()`, `Response.file`.
- Tests: `tests/test_digifunk_studio_021339.py` (auch HTTP-Range über den echten Server und der Rundweg
  Gerät → Desktop-Import).

## 0.2.1.338 – DigiFunk Studio, Stufe 2: Pflege von Leuten, Stationen, WLAN, Tasten, Sicherung – mit Verlauf und Rückgängig

- **Leute:** Funkfreunde (mit „Melden“-Schalter, Name wird aus den Kontaktdaten vorgeschlagen und ist direkt
  änderbar), Ausguck und Sperrliste in einer Ansicht, gemeinsame Suche, „zuletzt gehört“.
- **Tasten:** alle Tasten des Gehäuses als Kacheln mit „kurz“ und „lang“; der Letzte gewinnt wie am Gerät,
  Drehregler umkehren, Werkseinstellung. PTT und Drehregler bleiben fest.
- **Einrichtung:** Stationen anlegen, ändern (Kennwort nur schreibbar, leer = bleibt), löschen, wechseln
  (DigiFunk startet neu; nie beim Senden). WLAN wie am Gerät: Liste mit Rangfolge (▲▼), Netze suchen, neues Netz
  mit Art (Zuhause/OV/Handy/Sonstiges), verbinden, umbenennen, Kennwort, entfernen. Beim Senden kein Wechsel; steht
  die Funkverbindung, fragt der Browser vorher (der Browser kann dabei kurz die Verbindung verlieren).
- **Sicherung:** „Gerät jetzt sichern“, „Als Paket speichern“, **Datei hochladen per Ziehen und Ablegen**,
  Herunterladen (ohne Kennwort), Löschen und **Vorschau vor dem Laden** (Gruppen neu/fallen weg, FAV 1–4,
  Funkrunden, geänderte Einstellungen, Station). Laden sichert vorher wie gewohnt und ist rückgängig zu machen;
  braucht es einen Neustart, bietet das Studio ihn an.
- **Automatische Sicherung:** jede Nacht ab 3 Uhr (oder beim nächsten Start) eine Gerätesicherung in
  `Pakete/Automatisch/`, die letzten 7 bleiben.
- **Verlauf mit Rückgängig für alles:** jede Änderung im Browser **und am Gerät** (Einstellungen, Gruppen DMR/YSF,
  Funkfreunde, Ausguck, Sperrliste, Tasten, Funkrunden) steht im Verlauf mit Zeit und Quelle. „Rückgängig“ geht,
  solange danach am selben Bereich nichts mehr geändert wurde – so geht nie eine spätere Änderung verloren; auch
  Rückgängig lässt sich zurücknehmen. Änderungen am Gerät erscheinen im offenen Browser als Meldung mit
  „Rückgängig“. Inhalte für Rückgängig nur im Arbeitsspeicher; der Verlauf selbst (ohne Inhalte) in
  `data/digifunk_aenderungen.json`. Station und WLAN stehen im Verlauf, ohne Rückgängig.
- Gruppen und Einstellungen aus Stufe 1 laufen jetzt auch über den Verlauf (Rückgängig über den Server statt im
  Browser).
- Neu: `carendmr/digifunk/studio_journal.py`, `studio_care.py`; `PackageService.preview/upload/find/auto_backup`;
  `reload()` für Sperrliste, Ausguck, Funkfreunde und Gruppen.
- Tests: `tests/test_digifunk_studio_021338.py`.

## 0.2.1.337 – DigiFunk Studio, Stufe 1: neue Web-Oberfläche mit Live-Cockpit, allen Einstellungen und Gruppen-Editor

- **DigiFunk Studio** (Wunsch Axel 12.12., Konzept `docs/DIGIFUNK_WEBAPP_KONZEPT.md`): im Browser unter
  `http://<gerät>:8090/studio/` – modern, dunkel/hell, für PC, Tablet und Handy, ohne Internet und ohne Fremdbibliothek.
- **Koppeln per QR-Code:** Einstellungen → Einrichtung → „Handy oder PC koppeln (QR-Code) …“ zeigt einen QR-Code
  und einen sechsstelligen Einmal-Code (2 min gültig). Scannen = angemeldet; am PC den Code eintippen. Das
  Kennwort der Web-Verwaltung geht weiter. Fehlversuche sperren wie falsche Kennwörter (fünf, dann 1 min).
- **Cockpit (live):** wer gerade spricht (groß, mit Name, Ort, TG, Dauer), Sendeanzeige, Kanal, Netz DMR/YSF
  wechseln, TG wählen, eigene Gruppen als Knöpfe, Lautstärke und Stumm, Verbindungsampel, WLAN, „Zuletzt gehört“.
  Live per Server-Sent Events (jede Sekunde, nur bei Änderung).
- **Gruppen-Editor:** DMR und YSF, **Ziehen zum Sortieren** (oder ▲/▼), Namen direkt ändern, Zeitschlitz und
  Rufart umschalten, FAV 1–4 belegen/leeren, „Hören“, Löschen mit **Rückgängig**; neue Gruppe mit **Suche nach
  Nummer oder Name** aus der BrandMeister-Liste am Gerät.
- **Alle Einstellungen** des Geräts in Gruppen (Klang, Sprachhilfe, Anzeige, Funkbetrieb, Ausguck und Spektrum,
  Einrichtung, Tasten), mit Suche; jede Änderung wird sofort gespeichert und lässt sich **rückgängig** machen.
  Grundlage ist der neue **Einstellungs-Katalog** (`carendmr/digifunk/settings_catalog.py`) – ein Test meldet jede
  Einstellung, die dort fehlt. Die Web-Verwaltung selbst schaltet man weiter nur am Gerät.
- **Gerät und Browser zeigen dasselbe:** Am Gerät geänderte Einstellungen und Gruppen erscheinen im Browser von selbst.
- **Sicherheit:** nur Heimnetz, Anmeldung wie bisher, ändernde Aufrufe nur als JSON mit Sitzungs-Schlüssel
  (CSRF), Content-Security-Policy; **kein Senden aus dem Browser** (Entscheidung Axel 12.12.) – es gibt keinen
  PTT-Aufruf, ein Test wacht darüber. Kennwörter kommen nie in den Browser.
- Die bisherige Web-Verwaltung bleibt unter `/` erreichbar (Logbuch-Download, Sperr-/Beobachtungsliste), mit
  Verweis auf das Studio.
- Neu: `carendmr/digifunk/studio.py`, `settings_catalog.py`, `webapp/` (HTML/CSS/JS); `segno` (QR-Code) in
  `requirements-digifunk.txt` – fehlt es, zeigt das Gerät nur den Code. `TalkgroupBook.search`,
  `FavoritesEditor.reorder/rename`.
- Tests: `tests/test_digifunk_studio_021337.py`.

## 0.2.1.336 – DigiFunk: WLAN wechseln, mehrere WLAN-Profile (Zuhause, Handy, OV)

- **Menü → Einstellungen → Einrichtung → „WLAN: Zuhause …“** (Wunsch Axel 12.12.): gespeicherte Netze mit
  Anzeigename und Rangfolge, „Neues Netz …“ (Suche nach Signalstärke, auch verstecktes Netz), „Jetzt verbinden“,
  „▲ Bevorzugen“/„▼ Weiter nach hinten“, „Ändern …“ (Name oder Kennwort), „Entfernen“.
- **Neues Netz:** Art wählen (Zuhause, Ortsverband, Handy-Hotspot, Sonstiges) → Vorschlag für Name und Rang
  (Zuhause vor OV vor Sonstiges vor Handy), Kennwort über die Bildschirmtastatur, dann **Testverbindung** – nur
  wenn sie klappt, bleibt das Netz gespeichert. WPA2/WPA3 und offene Netze; 802.1X nur am Pi-Desktop.
- **NetworkManager macht die Arbeit:** Profilname = Anzeigename, Rangfolge = `autoconnect-priority`; er verbindet
  sich von selbst mit dem besten erreichbaren Netz. Kennwörter liegen nur im System, DigiFunk zeigt sie nie.
  Der Einrichtungs-Hotspot der Box (Modus „ap“) erscheint nicht in der Liste.
- **Funkbetrieb geschützt:** Während des Sendens kein Wechsel; bei Verbindung zu BrandMeister/YSF Rückfrage,
  danach baut der Verbindungswächter neu auf.
- **Statuszeile:** WLAN-Balken vor der Uhr (✕ = kein WLAN), Screenreader liest „WLAN Zuhause, Signal 70 %“;
  antippen öffnet die WLAN-Seite. Abfrage alle 10 s im Hintergrund.
- **Kein bekanntes WLAN** 45 s nach dem Start → „Jetzt ein Netz wählen?“ → gleich „Neues Netz …“.
- **Ersteinrichtung:** Knopf „WLAN einrichten …“ auf der ersten Seite.
- Ändert die Entscheidung vom 04.12. („WLAN über den Pi-Desktop“): seit dem Gerätebetrieb (E11) ist der Desktop
  im Betrieb nicht zu sehen. Ohne sudo-Recht wiederholt DigiFunk einen abgelehnten nmcli-Aufruf mit `sudo -n`
  (ob nötig, am Pi prüfen).
- Neu: `carendmr/digifunk/wifi_profiles.py`; `carendmr/box/wifi.py` unverändert.
- Tests: `tests/test_digifunk_wlan_021336.py`.

## 0.2.1.335 – DigiFunk: eigener Mikrofon-Pegel für das RJ45-Mikrofon, Bereich bis +30 dB

- **Zwei Regler unter Menü → Klang** (Wunsch Axel 12.12.): „Mikrofon eingebaut“ (wie bisher, gespeichert im
  Audio-Dienst) und neu **„Mikrofon RJ45“** (`mic_rj45_gain_db` in `digifunk.local.json`, Vorgabe +24 dB – damit
  klang das M-70 am 12.12. gut). Zieht das Relais an (PTT am Mikrofon), gilt der RJ45-Pegel, sonst der der Kapsel.
- **Nie verwechselt:** Der RJ45-Pegel wirkt als vorübergehende Übersteuerung und wird nie als Pegel der Kapsel
  gespeichert – auch nicht, wenn während des Sendens etwas anderes speichert. Umgestellt wird vor dem Relais.
- **Bereich −20 … +30 dB** (vorher bis +24). **Betrifft auch Desktop und Box:** `AudioSendService` lässt jetzt
  +30 dB zu und kennt `set_tx_input_gain_override_db`; ohne Übersteuerung unverändert, die Box begrenzt ihre
  Einstellung weiter selbst auf +24 dB.
- Tests: `tests/test_digifunk_mic_pegel_021335.py`.

## 0.2.1.334 – DigiFunk: Yaesu-Mikrofon an RJ45, Relais schaltet die Mikrofonquelle

- **Yaesu M-70 und SSM-75E an der RJ45-Buchse** (Axel 12.12.): Belegung aus dem FTDX10-Handbuch (S. 10),
  von Axel gemessen: PTT Pin 6 gegen Pin 7, RJ45-Platine Stift 1–8 = Yaesu-Pin 1–8.
- **PTT wählt das Mikrofon:** PTT am Mikrofon (GPIO25) zieht das Relais HW-482 an GPIO26 an (NO = RJ45-Mikrofon),
  bevor gesendet wird; es fällt erst zurück, wenn losgelassen und das Senden beendet ist. PTT oben, Bildschirm und
  Leertaste senden über die eingebaute Kapsel (NC). Beim Booten und ohne Strom immer eingebaute Kapsel
  (`carendmr/digifunk/panel.py`, `MIC_RELAY_PIN`).
- **Prüfwerkzeug** `--digifunk-gpio-test`: Relais klickt 1 s, danach klickt es mit der Mikrofon-PTT.
- **Verdrahtung:** `docs/DIGIFUNK_VERDRAHTUNG.md`, Abschnitt 6 (Kondensator 4,7 µF ungepolt in MIC, 10 kΩ an S
  und PTT); Pin-Bild `hardware/digifunk/pinleiste_pi5.png` auf Yaesu umgestellt (RT95-UART entfällt).
- Tests: `tests/test_digifunk_mic_relais_021334.py`.

## 0.2.1.333 – DigiFunk: Aufstell-Rampe für das Gehäuse

- **Rampe unter den Füßen** (Axel 12.12.): zwei gleiche Keile (2 × drucken), je einer unter dem linken und rechten
  Fußpaar (Füße Y 50 / 180 aus `gehaeuse.py`). Vorn 65 hoch, hinten fast auf dem Tisch → Gehäuse 22,4° nach hinten
  geneigt, Display schaut schräg nach oben. Füße stehen in Taschen 17 × 17 × 4; Seitenwand als Fachwerk, Druck
  auf der Seite liegend ohne Stützmaterial (`hardware/digifunk/cad/rampe.py`, `out_gehaeuse/stl/rampe.stl`,
  Seitenansicht `vorschau_rampe.png`).
- Tests: `tests/test_digifunk_rampe_021333.py`.

## 0.2.1.332 – DigiFunk: Meldungen verschwinden nach einigen Sekunden

- **Seitenmeldungen blenden sich aus** (Axel 12.12.): Bisher blieb die letzte Meldung oben auf einer Seite stehen –
  z. B. „QSO bei QRZ.com gelöscht“ im Logbuch oder „geloggt … UDP … QRZ.com läuft“ im QSO-Modus –, obwohl alles
  längst erledigt war. Jetzt verschwindet jede Meldung nach 6 s (lange Texte bis 15 s, je 12 Zeichen 1 s);
  eine neue Meldung startet die Zeit neu (`Page.show_message`, `dialogs.message_seconds`).
- **QSO-Modus meldet das QRZ-Ergebnis** selbst („bei QRZ.com gespeichert …“ bzw. Fehler) statt „läuft …“ stehen
  zu lassen.
- Tests: `tests/test_digifunk_meldung_weg_021332.py`.

## 0.2.1.331 – DigiFunk: Logbuch, QRZ.com, Aufnahme, Mitschnitte und Sperrliste auch in YSF (C4FM)

- **Netzübergreifend** (Axel 12.12.: „alles, was nicht netzspezifisch ist“): Was es bisher nur im DMR-Netz gab,
  geht jetzt auch im YSF-Netz.
- **Schritt 1 – Logbuch und QRZ.com:** eigene YSF-Historie nach Rufzeichen (`carendmr/digifunk/ysf_history.py`,
  `data/digifunk_ysf_historie.json`, je Station), Name/Ort/Land aus den Kontaktdaten, „/P“ und „-7“ werden
  abgeschnitten. QSO loggen (Taste, Diskette, Sprache, QSO-Modus, Logbuch-Seite), „gearbeitet“, Entfernung und
  Foto über die QRZ-Abfrage. ADIF-Datei und UDP: `SUBMODE C4FM`, Kommentar „CarenDMR YSF 26200 Raum 63“;
  QRZ.com: `mode C4FM`, gleicher Kommentar, RST 59/59. Der Reiter „Logbuch“ zeigt die QSOs beider Netze; QRZ-LOGIDs
  stehen in beiden Historien, Löschen geht also aus jedem Netz. „Privat anrufen“ und „Auf ihre TG“ entfallen bei
  YSF-Stationen (keine DMR-ID, Reflektor statt TG); die Rückfrage zeigt „YSF 26200“ statt „TG …“.
  `adif_udp.build_adif`/`send_qso` und `qrz.logbook.build_dmr_adif`/`insert_dmr_qso` haben dafür die Parameter
  Betriebsart und Kommentar (Vorgaben wie bisher, Desktop unverändert).
- **Schritt 2 – Aufnahme und Mitschnitte:** dieselben Bausteine wie bei DMR; der YSF-Empfang geht über einen
  Abzweig (`RxTap`) an Mitschnitte und Aufnahme, das eigene Senden kommt wie bisher über den gemeinsamen Sendeweg.
  Dateinamen und Textmarken mit dem YSF-Rufzeichen.
- **Schritt 3 – Sperrliste:** gesperrte Stationen sind im YSF-Netz stumm (Takt bleibt), ohne Mitschnitt und ohne
  Eintrag in der Historie; „Zuletzt gehört“ blendet sie wie bisher aus.
- „Kurze Durchgänge ausblenden“ gilt für die Logbücher beider Netze.
- Tests: `tests/test_digifunk_ysf_uebergreifend_021331.py`.

## 0.2.1.330 – QRZ.com-Upload mit RST 59/59

- **QRZ.com: RST gefüllt** (Axel 12.12., Bildschirmfoto QSO KK4JMW: „RST Sent/Rcvd“ leer). `build_dmr_adif` in
  `carendmr/qrz/logbook.py` schickt jetzt `rst_sent` und `rst_rcvd` fest mit **59** – wie im Contest und wie schon
  ADIF-Datei und UDP (`adif_udp.py`). Gilt für DigiFunk und den Desktop (gleicher Baustein).
- Tests: `tests/test_qrz_rst_021330.py`.

## 0.2.1.329 – DigiFunk: mehrere Stationen am Gerät

- **Mehrere Stationen** (Konzept E7, Axel 12.12., z. B. für ein Funkpaar): Menü → Einstellungen → Einrichtung,
  oberster Knopf **„Station: DK7EE · DMR-ID …“** → Seite „Stationen“: Liste (aktive mit ✓), „Diese Station nehmen“,
  „Neu …“ (Rufzeichen, DMR-ID mit 7 oder mit Gerätezusatz 9 Ziffern, Hotspot-Kennwort), „Ändern …“, „Löschen“
  (nicht die aktive). Neue frei belegbare Funktion **„Station wechseln“** öffnet die Seite direkt.
- **Je Station getrennt:** Rufzeichen, DMR-ID, Gerätezusatz, Kennwort und Standort aus `brandmeister.local.json`,
  YSF-Rufzeichen, QRZ-Abfrage und QRZ-Logbuch-Schlüssel, eigener Locator, **Meine Gruppen** (DMR und YSF),
  **Funkfreunde**, Ausguck, ADIF-Datei und Logbuch. **Gemeinsam:** Server, Audio, Tasten, Anzeige, Runden.
- Wechsel nur ohne Senden, mit Rückfrage; DigiFunk startet neu und tauscht die Dateien **beim Start, vor dem
  Funkkern** (kein laufender Dienst schreibt dazwischen). Ablage: `config/digifunk_stationen.local.json`,
  `config/stationen/<n>/`, `data/stationen/<n>/`. Die bisherige Station wird beim ersten Öffnen als Station 1
  übernommen; Änderungen über „Einrichtung“ bleiben beim Wechsel erhalten.
- Neu: `carendmr/digifunk/stations.py`. Tests: `tests/test_digifunk_stationen_021329.py`.

## 0.2.1.328 – DigiFunk: QSO löschen, QRZ-Abo-Stand

- DigiFunk, Logbuch, Reiter „Logbuch“: neuer Knopf **„QSO löschen“** (Wunsch 12.12., Testeinträge). Rückfrage mit
  Station und Zeit; entfernt das QSO aus der Liste (`data/digifunk_logbuch.jsonl`) und der ADIF-Datei
  (`data/digifunk_qsos.adi`, gleiche Station, Datum, Minute) und setzt „gearbeitet“ zurück, wenn kein weiteres QSO mit
  der Station bleibt. Haken **„auch bei QRZ.com löschen“** nur bei hochgeladenen QSOs: QRZ-Logbuch-API
  `ACTION=DELETE` mit der gespeicherten LOGID, im Hintergrund, Ergebnis als Meldung. Ist UDP eingeschaltet, weist die
  Rückfrage darauf hin, dass das Logprogramm von Hand bereinigt werden muss.
- Logbuch-Einstellungen: der Knopf „QRZ-Abfrage“ zeigt den **Abo-Stand** aus der QRZ-Anmeldung (`SubExp`):
  „XML-Abo bis TT.MM.JJJJ“ oder „ohne XML-Abo – kein Foto, kein Locator“; Abfrage einmal pro Programmlauf im
  Hintergrund, Zugangsdaten werden nicht protokolliert.
- Tests: `tests/test_digifunk_qso_loeschen_021328.py`.

## 0.2.1.327 – DigiFunk: Logbuch – „Zurück“ nach Reiterwechsel wieder sichtbar

- **Logbuch: „Zurück“ wieder sichtbar** (Pi 12.12.): Nach dem Wechsel vom Reiter „Logbuch“ zurück zur
  „Empfangshistorie“ waren kurz beide Knopfgruppen sichtbar. Seit 0.2.1.322 („Privat anrufen“, „Beobachten“ auch im
  Reiter Logbuch) reichte das, um die Seite auf über 700 Pixel wachsen zu lassen – die Fußzeile mit „Zurück“ lag
  unter dem Bildrand. Jetzt wird erst die Knopfgruppe des anderen Reiters ausgeblendet.
- Test `test_tab_switch_keeps_page_on_600_pixel` in `tests/test_digifunk_qso_modus_021322.py`.

## 0.2.1.326 – DigiFunk: QSO-Modus – Foto antippen vergrößert

- **QSO-Modus: Foto groß** (Wunsch 12.12.): Foto antippen → es füllt den Bildschirm (Seitenverhältnis bleibt,
  schwarzer Rand); nochmal antippen → wieder klein. Ohne geladenes Foto passiert nichts. Funk, PTT, lauter/leiser
  laufen weiter.
- Tests in `tests/test_digifunk_qso_modus_021322.py` ergänzt.

## 0.2.1.325 – DigiFunk: Eingabefenster im Vollbild

- **Eingabefenster im Vollbild** (Pi 12.12.): Trotz 0.2.1.324 war „OK“ unten noch leicht angeschnitten – die
  Titelleiste des Fensters kostete Platz. Texteingaben (Schlüssel, Rufzeichen, Adressen) öffnen jetzt im Vollbild,
  wenn die Seite darunter Vollbild ist, wie „Funktion wählen“ seit 0.2.1.318.
- Test in `tests/test_digifunk_eingabe_passt_021324.py` ergänzt.

## 0.2.1.324 – DigiFunk: Eingabefenster passen aufs Display

- **Eingabefenster passen auf 600 Pixel** (Pi 12.12.): Beim QRZ-Schlüssel lagen „OK“ und „Abbrechen“ unter dem
  Bildrand – das Fenster brauchte 636 Pixel, das Display hat 600. Die Tasten der Bildschirmtastatur sind jetzt
  mindestens 46 statt 58 Pixel hoch; sie wachsen weiter mit dem verfügbaren Platz. Alle Eingabefenster mit Hinweis
  brauchen jetzt höchstens 576 Pixel.
- Test: `tests/test_digifunk_eingabe_passt_021324.py` (prüft alle Hinweistexte).

## 0.2.1.323 – DigiFunk: QSO-Modus – Foto auch über http, Grund sichtbar

- **QSO-Modus: Foto fehlte** (Pi 12.12., z. B. ZL1STAR – auf QRZ.com mit Bild):
  - Bilder werden jetzt auch von `http://`-Adressen geladen (bisher nur `https://`).
  - Die Seite sagt, was los ist: „Foto wird geladen …“, „Foto nicht ladbar“ (Download oder Format) oder
    „kein Foto“ (QRZ.com meldet für diese Station kein Bild).
  - Das Protokoll (`logs/digifunk.log`) nennt den Grund: „kein Profilbild … gemeldet“, „nicht ladbar (Adresse): Fehler“
    oder „geladen (… Byte)“.
- Tests in `tests/test_digifunk_qso_modus_021322.py` ergänzt.

## 0.2.1.322 – DigiFunk: QSO-Modus, Neubelegen ohne Doppelte, Logbuch-Reiter erweitert

- **QSO-Modus** (Wunsch 12.12.): Im grünen Sprecher-Feld steht rechts der Knopf **„QSO“**. Er öffnet ein Vollbild,
  das fest auf diese Station bleibt (`digifunk/qso_mode.py`):
  - Profilbild, Name, Ort/Region/Land, Locator, CQ/ITU-Zone, LoTW/eQSL, QSL-Manager aus QRZ.com
    (ohne QRZ-Zugang die Empfangsdaten mit Hinweis);
  - kleiner **Kompass** mit Pfeil vom eigenen zum fremden Standort, darunter Entfernung und Richtung – keine Karte;
  - „● spricht gerade“ nur, wenn **diese** Station spricht; andere Stationen hört man, die Seite bleibt unverändert;
  - Knöpfe QSO loggen, Zu den Funkfreunden, Beobachten, Privat anrufen; Diskette und Herz am Gehäuse wirken hier
    auf diese Station; PTT, lauter, leiser, stumm wie immer;
  - „QSO beenden“ schließt ohne Nachfrage.
  Neue belegbare Funktion **„QSO-Modus“** (für die sprechende Station). Keine zusätzlichen QRZ-Abfragen: Das Profil
  stammt aus der Abfrage, die schon für Entfernung/Richtung läuft (`StationInfo.profile`, `StationInfo.photo`).
- **Tasten belegen – der Letzte gewinnt** (Wunsch 12.12.): Wird eine Funktion neu belegt, verschwindet sie von der
  bisherigen Taste (dort „keine Funktion“); die Meldung nennt die Taste („von F8 · kurz entfernt“). Ohne Rückfrage.
- **Reiter „Logbuch“**: auch „Privat anrufen“ und „Beobachten“ (nicht „Sperren“). QSOs ohne DMR-ID (vor 0.2.1.317)
  werden über die Kontaktdaten gesucht.
- Tests: `tests/test_digifunk_qso_modus_021322.py`.

## 0.2.1.321 – DigiFunk: Listen mit dem Finger schieben, Auswahl mit Überschrift

- **Listen mit dem Finger schieben** (Pi 12.12.: in „Funktion wählen“ und „Tasten belegen“ ging nur der Drehregler):
  Statt Qt-`QScroller` wertet jetzt ein eigener Filter (`_DragScroll` in `digifunk/dialogs.py`) das Ziehen aus –
  auch wenn der Finger auf einem Knopf aufsetzt. Ab 14 Pixel Bewegung wird geschoben und der Knopf löst danach
  nicht aus; kurzes Antippen bleibt ein Klick. Gilt für alle Listen aus `make_scroll`.
- **„Funktion wählen“ sagt, worum es geht:** Seit 0.2.1.318 im Vollbild ist die Seite dahinter nicht mehr zu sehen.
  Kopfzeile jetzt „Taste DMR · kurz: Funktion wählen“, rechts „Jetzt belegt mit: …“.
- **Liste springt auf die aktuelle Belegung**, ungefähr in die Bildmitte – kein Suchen mehr.
- Tests: `tests/test_digifunk_finger_schieben_021321.py`.

## 0.2.1.320 – DigiFunk: Logbuch passt wieder aufs Display

Pi-Test Axel 12.12.2026: Reiter „sehr gut erkennbar“, aber die drei Knöpfe unten (Sperrliste, Logbuch-Einstellungen,
Zurück) waren auf dem Display unten abgeschnitten.

- Logbuch-Seite niedriger: Reiter 46 px, Knöpfe in der Reiter-Fläche 54 px, Fußzeile 52 px (sonst 64 px).
  Mindesthöhe der Seite 504 statt 578 Pixel – Luft für die 600 Pixel des Displays.
- Tests: `tests/test_digifunk_logbuch_reiter_021317.py` ergänzt.

## 0.2.1.319 – DigiFunk: Logbuch mit echten Reitern

Axel 11.12.2026 („jetzt umsetzen“: Logbuch-Seite wirkte „hingeklatscht“):

- **Echte Reiter** wie unter Windows: „Empfangshistorie“ und „Logbuch“ oben mit abgerundetem Rahmen; der gewählte
  Reiter ist hell und geht ohne Linie in die umrahmte Fläche darunter über. „Ziele: …“ steht rechts neben den Reitern.
- **In der Reiter-Fläche** links die Liste, rechts nur die Knöpfe dieses Reiters: Empfangshistorie → QSO loggen,
  Privat anrufen, Auf ihre TG, Beobachten, Sperren, Station eingeben; Logbuch → An QRZ.com senden.
- **Für beide Reiter unten** neben „Zurück“: „Sperrliste …“ und „Logbuch-Einstellungen“.
- Zeilen der Empfangshistorie wie im Ausguck („DL2XX   Anna · TG 262 · …“), gearbeitet nur mit Datum („QSO 11.12.“),
  damit nichts abgeschnitten wird.
- Drehregler-Reihenfolge: Reiter → Knöpfe → Sperrliste, Einstellungen, Zurück.
- Tests: `tests/test_digifunk_logbuch_reiter_021317.py` ergänzt.

## 0.2.1.318 – DigiFunk: Auswahllisten im Vollbild

Pi-Test Axel 11.12.2026: In „Funktion wählen“ (Tasten belegen) lässt sich die Liste nur mit dem Drehregler, nicht mit
dem Finger schieben; in den Seiten (z. B. Logbuch) geht es.

- Auswahllisten (`ChoiceDialog`) öffnen jetzt im Vollbild, wenn die Seite darunter Vollbild ist – wie die Seiten, in
  denen das Schieben mit dem Finger funktioniert. Am Gerät zu prüfen.
- Tests: `tests/test_digifunk_auswahl_vollbild_021318.py`.

## 0.2.1.317 – DigiFunk: Logbuch mit Reitern und großer QSO-Rückfrage

Axel 11.12.2026 („jetzt umsetzen“, Logbuch neu ordnen):

- **Menü → Logbuch mit zwei Reitern oben:** „Empfangshistorie“ (gehörte Stationen, daraus „QSO loggen“, Rückruf,
  Sperren, Beobachten) und „Logbuch“ (alle geloggten QSOs, neueste zuerst: „DK5AC   Karl · TG 262 · 10.12. 18:42 ·
  QRZ ✓“). „An QRZ.com senden“ (nachträglich) gibt es nur noch im Reiter „Logbuch“.
- **Große Rückfrage „QSO loggen?“** (Seite, Taste Diskette/„QSO loggen“): Rufzeichen, Name, Ort, Locator, Land, TG,
  Datum/Uhrzeit; Haken **QRZ.com** (vorbelegt nach Logbuch-Einstellungen, ohne Schlüssel gesperrt) und **ADIF-Datei**
  (vorbelegt; Datei und – falls eingeschaltet – UDP), je QSO abwählbar.
- Neues Journal `data/digifunk_logbuch.jsonl` mit jedem geloggten QSO (auch ohne ADIF-Haken); ältere QSOs werden aus
  `data/digifunk_qsos.adi` ergänzt.
- **Herz:** vor dem Eintragen dieselbe Art Rückfrage „Zu den Funkfreunden?“ mit den Angaben zur Station.
- **„Sperrliste …“** direkt im Logbuch.
- **Rückruf-Text** verständlicher: „Privatruf an DO4ADK vorbereiten? Danach PTT drücken = rufen. Zurück: Taste
  „zurück“. (Klappt nur, wenn die Station gerade bei BrandMeister aktiv ist.)“
- Tests: `tests/test_digifunk_logbuch_reiter_021317.py`; `test_digifunk_logbuch_021240.py`,
  `test_digifunk_qso_taste_021242.py`, `test_digifunk_tasten_funktionen_021314.py` angepasst.

## 0.2.1.316 – DigiFunk: LED-Helligkeit einstellbar

Axel 11.12.2026 („jetzt umsetzen“: LEDs mit 330 Ω zu hell):

- **Einstellungen → Anzeige → „LED-Helligkeit: 100 %“:** jedes Antippen eine Stufe weiter (100 → 60 → 30 → 15 → 5 %),
  gespeichert in `led_brightness`, wirkt sofort.
- Die LEDs laufen jetzt als `gpiozero.PWMLED` (200 Hz); klappt PWM nicht, bleibt es bei ein/aus wie bisher.
- Die Display-Helligkeit ist am Elecrow-Display per Software nicht regelbar (Pi-Test 11.12.), daher nur die LEDs.
- `docs/DIGIFUNK_VERDRAHTUNG.md`: Hinweis auf die Einstellung und den größeren Vorwiderstand.
- Tests: `tests/test_digifunk_led_helligkeit_021316.py`.

## 0.2.1.315 – DigiFunk: Ausguck und Funkfreunde mit Name, Ort, Locator

Axel 11.12.2026 („jetzt umsetzen“, gesammelte Wünsche):

- **Ausguck → Rufzeichen beobachten** und **Funkfreunde:** jede Zeile mit Rufzeichen zuerst, dahinter Name, Ort und –
  wenn bekannt – der Locator: „DO4ADK   Andreas, Braunschweig (JO52JG)“. Fehlendes entfällt. Name: eigener Eintrag,
  sonst Vorname aus den Kontaktdaten (RadioID); Ort: Kontaktdaten; Locator: vorhandene QRZ.com-Abfrage
  (`StationInfo.grid`, nur mit QRZ-Zugang, erscheint nach der Abfrage im Hintergrund). Neu: `digifunk/station_line.py`.
- Funkfreund-Bezeichnung in Meldungen ebenfalls Rufzeichen zuerst („DO4ADK · Andreas“).
- Nach „Kontakte aktualisieren“ werden die Namen neu gelesen.
- Tests: `tests/test_digifunk_stationszeile_021315.py`; `test_digifunk_funkfreunde_021276.py` angepasst.
- `docs/offene-punkte-digifunk.md` gekürzt (unter 250 Zeilen).

## 0.2.1.314 – DigiFunk: Tasten AGC, Herz, DMR/YSF, Seiten per Taste

Axel 11.12.2026 („jetzt umsetzen“, gesammelte Tasten-Wünsche):

- **Neue Funktionen im Katalog:** „AGC ein/aus“ (Meldung als Text/Sprache nach Quittung, „AGC“ oben im Status),
  „Station zu Funkfreunden“ (Herz: die gerade sprechende, sonst die zuletzt gehörte Station; Name aus dem Feed bzw.
  der Kontaktliste; „melden, wenn online“ aus), „auf DMR“/„auf YSF“ (direkt ins Netz, kein Umschalten; schon dort →
  „Schon im …-Netz“; nicht eingerichtet → Hinweis).
- **Seiten per Taste:** jede Menü-Kachel und jede Einstellungs-Unterseite als Funktion („Seite: Aktivität“ …), wirkt
  wie Antippen im Menü; „Zurück“ führt in die Hauptansicht.
- **Vorbelegung Gehäuse:** Diskette = QSO loggen, Herz = Station zu Funkfreunden, DMR/YSF = direkt, AGC = ein/aus.
  FN/FUNC bleiben frei.
- **Tasten belegen:** Mit Gehäuse (Expander gefunden) nur dessen 22 Tasten, Tischaufbau (L/R/MU/MD) ausgeblendet.
  In „Funktion wählen“ steht hinter schon belegten Funktionen die Taste in Klammern, z. B. „stumm   (Stumm · kurz)“.
- Tests: `tests/test_digifunk_tasten_funktionen_021314.py`; `test_digifunk_expander_021312.py` angepasst.

## 0.2.1.313 – DigiFunk: Listen nur senkrecht schiebbar, Rufzeichen bleibt sichtbar

Axel 11.12.2026 (Pi-Test): In Logbuch und „Meine Gruppen“ ließ sich die Liste seitlich schieben; beim Drehen
rutschte sie nach rechts und das Rufzeichen links fehlte. „Funktion wählen“ ließ sich mit dem Finger kaum schieben.

- **Listen nur noch senkrecht:** `make_scroll` hält den Inhalt genau so breit wie den sichtbaren Bereich (auch nach
  Größenänderung, z. B. wenn die Bildlaufleiste erscheint); seitliches Überschwingen beim Schieben ist aus.
  Zu lange Zeilen werden rechts abgeschnitten, Listenknöpfe sind linksbündig – der Anfang (Rufzeichen) bleibt sichtbar.
- **Auswahlliste „Funktion wählen“** (`ChoiceDialog`) fast im Vollbild (1000 × 580 statt 700 × 520): mehr Fläche zum
  Schieben. Im Test lässt sich die Liste auch über die Knöpfe ziehen; am Gerät noch zu prüfen.
- Tests: `tests/test_digifunk_listen_breite_021313.py`.

## 0.2.1.312 – DigiFunk: Gehäuse-Tasten an den Portexpandern MCP23017

Axel 11.12.2026 („jetzt umsetzen“): Gehäuse ist verdrahtet, `i2cdetect` zeigt 0x20 und 0x21, alle 22 Tasten
schalten (Handtest mit `i2cget`). Jetzt liest DigiFunk sie auch.

- **Neu `carendmr/digifunk/expander.py`:** zwei MCP23017 (E1 0x20, E2 0x21) direkt über `/dev/i2c-1`, ohne
  zusätzliche Bibliothek. Eingänge und Pull-ups (Bit 0–6) werden beim Start gesetzt, beide Ports alle 10 ms
  gelesen, entprellt (2 gleiche Lesungen), Drücken/Loslassen wie die GPIO-Tasten gemeldet. Belegung nach
  `docs/DIGIFUNK_VERDRAHTUNG.md` Abschnitt 4. Lesefehler (Wackler an Clips) werden einmal protokolliert,
  danach wird jede Sekunde neu versucht. Ohne I2C/Expander läuft alles wie bisher (Tischaufbau).
- **Bedienfeld:** Antworten die Expander, werden GPIO17/27 (INTA) nicht mehr als Tasten R1/R2 gelesen.
  Tastengriff „zum Desktop“ am Gehäuse: **F1 + F9** 5 s (R1 + R6 bleibt für den Tischaufbau).
- **Tasten belegen:** 22 neue Tasten, zuerst genannt (F1–F9, Stumm, REC, TG zurück/vor, leiser/lauter,
  Speichern, Buddy, DMR, YSF, FN, FUNC, AGC). Vorbelegung: F1–F4 FAV 1–4, F5 Info, F6 Wer war das?,
  F7 Talkgroup eingeben, F8 QSO loggen, F9 Nochmal hören, die beschrifteten Tasten wie aufgedruckt;
  Speichern, Buddy, DMR, YSF, FN, FUNC, AGC vorerst ohne Funktion (noch keine passende im Katalog).
- **Prüfwerkzeug `--digifunk-gpio-test`:** meldet, welche Expander antworten, und zeigt jede Expander-Taste
  („gedrückt     Stumm · E1 GPB2“).
- Doku: Verdrahtungsplan (Stand, Prüfen, Vorbelegung), Pi-Einrichtung (Tastengriff), offene Punkte.
- Tests: `tests/test_digifunk_expander_021312.py`; angepasst `test_digifunk_panel_021225.py`,
  `test_digifunk_tasten_fav_021228.py` (Gehäuse-Tasten stehen vorn).

## 0.2.1.311 – Box: Tastenhilfe (Info dreimal kurz)

Axel 09.12.2026: Die Box liest auf Wunsch alle Tasten und Griffe vor – die vier Plätze, Blättern, Lauter/Leiser,
Senden, Info, X, großer Kreis (Ausschalten …) und die Griffe mit zwei Tasten (WLAN, Neustart, Fernwartung, Favorit
löschen, Sprachbefehl). **Info dreimal kurz** startet sie; die Hilfe wird in Teilen gesprochen. **Jeder
Tastendruck beendet die Hilfe** und löst sonst nichts aus (auch die PTT sendet dabei nicht).

- `Announcer.announce_sequence(…, tag=)` / `tag_active()`; `BoxKeypadActions.key_help/help_running/stop_help`;
  `KeypadController` verschluckt den beendenden Tastendruck samt Loslassen.
- Info kennt jetzt dreimal: „Info doppelt“ (wiederholen) kommt erst nach dem Doppelklick-Fenster (0,35 s);
  Test `tests/test_keypad_gestures_021117.py` angepasst.
- Handbuch (Abschnitt 8 und Kurzübersicht), Kurzanleitung (PDF); Erzeuger jetzt im Repo:
  `packaging/make_box_kurzanleitung.py`.
- Tests: `tests/test_box_tastenhilfe_021311.py`.

## 0.2.1.310 – Box: Fernwartung über Tailscale und Diagnose-Seite

Axel 09.12.2026 („Platz 4 + Kreis passt, jetzt umsetzen“), Schritt 1 von 2 (Sprechverbindung folgt):

1. **Wartungsmodus per Tastengriff:** Platz 4 + großer Kreis zusammen, nach der Ansage 3 s weiter halten. Die Box
   trennt den Funk, startet Tailscale (`sudo tailscale up`) und sagt „Fernwartung bereit. Warte auf Verbindung.“
   Der Start durch Caren ist ihre Zustimmung. Derselbe Griff beendet (Tailscale aus, Funk verbindet neu).
2. **Ansage der Gegenstelle:** erste Anfrage aus dem Tailnet → „Fernwartung verbunden mit <Name>“ (`tailscale whois`).
3. **Sperren:** Während der Wartung sagen PTT, Talkgroup wählen, Netzwechsel und WLAN-Einrichtung „Fernwartung
   läuft …“. Die Web-Verwaltung weist Anfragen aus dem Tailscale-Netz (100.64.0.0/10, fd7a:115c:a1e0::/48) ab,
   solange die Wartung nicht läuft; das Verwaltungskennwort gilt immer zusätzlich.
4. **Zeitlimits:** 15 Min. ohne Verbindung bzw. 30 Min. ohne Aktivität → Ende mit Ansage. Beim Start der Box wird
   Tailscale immer ausgeschaltet (Wartung überlebt keinen Neustart).
5. **Seite „Diagnose“** in der Web-Verwaltung: Version, Laufzeit, CPU-Temperatur, Arbeitsspeicher, Speicherkarte,
   WLAN mit Signal, IP-Adressen, Funkzustand, Fernwartung/Tailscale, letzte 80 Log-Zeilen, Log herunterladen,
   Knopf „Fernwartung beenden“. Die offene Seite hält die Wartung aktiv.

- Neu: `carendmr/box/remote_maintenance.py`, `carendmr/box/diagnostics.py`; sudo-Regel im Installskript nur für
  `tailscale up` und `tailscale down`. Einrichtung: `docs/CARENDMR_BOX_PI_EINRICHTUNG.md`, Abschnitt 12;
  Handbuch Abschnitt 10; Kurzanleitung (PDF) ergänzt.
- Tests: `tests/test_box_fernwartung_021310.py`.

## 0.2.1.309 – DigiFunk: Schlüssel und Passwörter einblenden

Axel 09.12.2026 („jetzt umsetzen“): Bei QRZ.com-API-Schlüssel, QRZ-Passwort und Web-Passwort sah man nur Punkte und
konnte Tippfehler nicht prüfen. Das Eingabefenster (`TextDialog`) hat bei geheimen Eingaben jetzt rechts den Knopf
„Zeigen“ (Klartext ein/aus) wie die Ersteinrichtung; beim Öffnen ist der Text immer verborgen.
Tests: `tests/test_digifunk_passwort_anzeigen_021309.py`.

## 0.2.1.308 – DigiFunk: Sendezeit-Uhr, Spektrum-TGs verschieben, Knopf „QSO loggen“, Verlauf

Axel 08./09.12.2026 („1–4, jetzt umsetzen“), Wünsche vom ersten QSO auf TG 91:

1. **Sendezeit-Uhr:** beim Senden läuft neben „▲ sendet“ die Zeit mit (`0:00` …), ohne Limit (TG-Grenzen sind
   unterschiedlich). Die Vorwarnung vor dem eigenen Sendezeitlimit bleibt wie gehabt dahinter.
2. **Spektrum-TGs verschieben:** Menü → Aktivität → „Spektrum-TGs …“: TG antippen, „Nach oben“/„Nach unten“. Die
   Reihenfolge ist die der Balken. Aus „wie Meine Gruppen“ wird dabei eine eigene Liste.
3. **Knopf „QSO loggen“** (Diskette) in der Statusleiste neben der Aufnahme: ruft das vorhandene „QSO loggen“ auf
   (Rückfrage, ADIF-Datei, UDP an Ham Radio Deluxe, QRZ.com).
4. **Verlauf „Zuletzt gehört“:** der Block zeigt weiter etwa 3 Zeilen, lässt sich aber mit dem Finger schieben (bis
   30 Stationen). **Doppeltippen auf die Uhr** öffnet den Verlauf im Vollbild (Uhrzeit, Rufzeichen, Name, Ort,
   „vor … Min.“, läuft live weiter), „Zurück“ führt auf den Reiter Zuletzt gehört. Einfaches Tippen wechselt die
   Reiter wie bisher, ohne Verzögerung.

- Tests: `tests/test_digifunk_wuensche_021308.py`; angepasst: Sendezeit-Anzeige (0.2.1.243), Zeilenzahl (0.2.1.256).

## 0.2.1.307 – DigiFunk: Drehknopf-Bohrung nach Passungsprobe

Axel 08.12.2026 („jetzt umsetzen“): Bei `pruef_knopf` gehen 1 und 2 nicht auf die Achse, 3 (Ø 6,2 / Fläche 4,7) nur
sehr stramm. Der Drehknopf bekommt je 0,1 mehr Luft: **Ø 6,3, Fläche bis gegenüber 4,8** (`D_KNOB`, ersetzt
`D_CHOICE`). Nur `drehknopf` neu erzeugt. Tests: `tests/test_digifunk_drehknopf_021307.py`.

## 0.2.1.306 – DigiFunk: Gehäuse nach der Prüfung des Pi-Sockels

Axel 08.12.2026 („jetzt umsetzen“) nach dem Druck von `pruef_pi_sockel`:

- Pi-Lochbild quer **49,1** statt 48,0 (Außenkante zu Außenkante 51,7, Loch Ø 2,6; Datenblatt 49). Längs 57,9 passt.
- Kabeldurchführung in der Rückwand **14 × 8** (Radius 2) statt 16 × 10 – Stecker passt, 1 mm Luft je Seite.
- Prüfteile schlank (Wunsch: nur das Wesentliche drucken): `pruef_pi_sockel` nur Sockel auf Stegen 4 × 1,5,
  neues Plättchen `pruef_kabel` (24 × 18 × 3) mit der Öffnung. Chassis neu erzeugt.
- Tests: `tests/test_digifunk_pruefung_pi_021306.py`.

## 0.2.1.305 – DigiFunk: Druckmodelle für das Gehäuse

Axel 08.12.2026 („jetzt umsetzen, Punkt 1 bis 4“): nach den geprüften Schablonen das ganze Gehäuse als Druckmodell,
dazu weiße Beschriftung auf der Blende.

- Neues CAD-Modell `hardware/digifunk/cad/gehaeuse.py`, Ausgabe in `out_gehaeuse/` (STEP, STL, 3MF in Drucklage,
  nur gedreht, nie gespiegelt; alles passt auf das Bett der H2S).
- Prüfteile: 24 Kappen mit Zeichen (Kopf 2 mm vorstehend, Oberkante gerundet), `pruef_knopf` (3 D-Bohrungen zur
  Passungsprobe), `pruef_pi_sockel` (Lochbild 57,9 × 48,0 wie gemessen, Kabeldurchführung 16 × 10).
- Drehknopf Ø 35 × 17,5, 36 Rillen, D-Bohrung 9,5 tief, Senkung Ø 13 × 2,5 für Mutter und Scheibe, weißer Strich.
- Frontblende 318 × 140 × 3 als Montageplatte: Display (Säulen gegenüber HDMI 1,5 mm weiter außen), 24 Tasten in
  L-Anordnung mit angefasten Öffnungen und 3 Tastenträgern, Drehgeber, LEDs, Klinke Ø 8, RJ45 unter dem Glas,
  eingebautes Mikrofon (Tasche Ø 11, 7 Löcher), Lautsprecher-Halter oben. Weiße Schrift 0,6 tief: RX, TX, PHONES,
  MIC (2 ×), „DigiFunk“ in Schreibschrift (Pacifico, SIL OFL) und „by DK7EE“.
- Chassis (Boden + Rückwand, Pi-Sockel mit Lüftung, Mulden für Soundkarte und Expander, Zugentlastung fürs
  USB-C-Netzkabel), Haube mit Lüftung und Lautsprechergitter, 4 Füße; Verbindungen mit M3-Einschmelzmuttern.
- Tests: `tests/test_digifunk_gehaeuse_021305.py`.

## 0.2.1.304 – DigiFunk: Prüfschablonen für die Frontblende

Axel 07.12.2026 („jetzt umsetzen“): Vor der großen Frontblende alle Sitze an dünnen Schablonen prüfen. Grundlage
sind die am 07.12. gemessenen Maße (Konzept „Gehäuse-Entwurf 2“); Skizzen und Fotos liegen jetzt als Dateien in
`hardware/digifunk/`.

- Neues CAD-Modell `hardware/digifunk/cad/frontblende_pruefschablone.py` (CadQuery), README mit Prüfliste.
- `schablone_display`: Rahmen für das Elecrow 7" – Ausschnitt 156 × 89 nicht mittig (schwarzer Rand links 4,
  rechts 7, oben 4, unten 9), Glas-Anschläge, 4 Säulen 6,2 hoch für die Laschen (Raster 156,6 × 115, M2,5).
- `schablone_teile`: Lautsprecher (Tasche für die 2,5-mm-Platte, M3 von hinten, Lochgitter im Oval 39 × 27),
  RJ45 (Ausschnitt 16,6 × 13,6, Auflagen unter der Platine), 2 Gateron-Öffnungen mit Domen, Drehgeber Ø 7,5,
  LED Ø 5,2, Klinke Ø 7 und Ein/Aus Ø 12 je in 3 und 2 mm Wand.
- `tastentraeger` für 2 Gateron und zwei bündige Kappen (Kopf 14,4, Zeichen weiß 0,8 tief) als 3MF.
- Alles in Drucklage durch Drehung um X (keine Spiegelung), Sichtseite aufs Druckbett, ohne Stützen.
- Tests: `tests/test_digifunk_frontblende_schablone_021304.py`.

## 0.2.1.303 – DigiFunk: YSF wie am Funkgerät – ein Raum, Raumwechsel im Wasserfall

Axel 07.12.2026 nach dem Pi-Test von 0.2.1.302: Mithör-Räume bringen nichts – der Reflektor schickt nur einen Sprecher
gleichzeitig (der Rest geht verloren), und PTT ginge in einen anderen Raum als den gehörten. Recherche (DL-Nordwest
zu pYSFReflector3, openSPOT4, DroidStar, Yaesu): überall ein Raum zum Hören und Senden. Entscheidung: Variante a –
Wechsel im Wasserfall vorübergehend, mit „zurück“.

- Zurückgebaut: Mithör-Räume (Ankreuz-Dialog `CheckListDialog`, Feld `listen` in Kanal und Favorit, Zeile „hört auch …“);
  gespeicherte Mithör-Räume werden beim Laden ignoriert. Der Hinweis „erstes Drücken schaltet eventuell nur um“ entfällt.
- Favorit = Reflektor + höchstens ein Raum, Knopf „Raum …“. Beim Anlegen ist bei 26200 der Standardraum des
  Reflektors vorausgewählt (Dashboard `pdgid_def`, 63 Deutschland), bei anderen Reflektoren „Ohne Raum“. Die
  gespeicherte Raumliste aus 0.2.1.302 wird dafür einmal nachgeladen.
- Wasserfall im YSF-Netz: dein Raum mit blauem Rahmen („dein Raum“ auch für den Screenreader). Anderen Raum antippen →
  „In Raum 76 DL-Hessen/RLP wechseln?“ (abschaltbar wie bei DMR) → wechselt vorübergehend, der Favorit bleibt;
  „zurück“ führt in den vorigen Raum. Ein Reflektor-Balken (ohne Raumdaten) sagt weiter nur den Stand an.
- Raum umschalten: Meldet sich DigiFunk in einem anderen Raum an als zuletzt, sendet es einmal Kopf und Ende ohne
  Sprache mit der neuen DG-ID – wie der kurze PTT-Druck am Yaesu-Gerät, der laut DL-Nordwest nur umschaltet und nicht
  ins Netz geht. Danach soll das erste PTT gleich durchgehen. Fehler beim Umschalten stören die Verbindung nicht.
- Sprecherzeile: Bei einem Reflektor mit Raum steht „Raum ?“, wenn der Raum nicht in den Funkdaten steht.
- „zurück: …“ nennt bei YSF den Raum („26200 DE-Deutschland (Raum 63)“).
- Tests: `tests/test_digifunk_ysf_ein_raum_021303.py`; `tests/test_digifunk_ysf_raeume_021302.py` angepasst.

## 0.2.1.302 – DigiFunk: YSF-Favoriten mit Räumen, Suche in der Weltliste

Schritt 3 (Axel 07.12.2026): Fehler „YSF-Favoriten zeigen DMR-Felder“, Wünsche „Räume je Favorit und Raum wählen“
und „Suche in der Weltliste“ (Konzept „Mehrere Netze“).

- Favoritenseite im YSF-Netz: kein Zeitschlitz, keine Gruppe/Privat, dafür „Räume …“. Zeile
  „26200 DE-Deutschland – Raum 76 Hessen/RLP (hört auch 63, 79)“, FAV-Zeile „26200 R76“.
- „Neu …“: „In der Weltliste suchen …“ (Land wie „GB“, Name, Beschreibung oder Nummer; alle Wörter müssen passen,
  Landeskennung zuerst, höchstens 60 Treffer) oder „Nummer eingeben …“ (Ziffernfeld „Reflektornummer“). Danach
  Senderaum wählen – Liste mit Namen aus dem Dashboard (26200), „Raumnummer eintippen …“ oder „Ohne Raum“ –
  und Mithör-Räume ankreuzen (neuer `CheckListDialog`).
- Ein YSF-Favorit trägt Senderaum (DG-ID, dorthin geht PTT), Raumnamen und Mithör-Räume
  (`digifunk_ysf_favorites.local.json`, alte Einträge ohne Raum bleiben gültig). Derselbe Reflektor darf mit anderem
  Senderaum mehrmals vorkommen – FAV 1/2/3 = 26200 Raum 63/76/79, Raumwechsel per Taste wie TG-Wechsel.
- Verbinden: Senderaum und Mithör-Räume gehen als Optionen an den Reflektor („76;63;79“) und ersetzen `options` aus
  `ysf.local.json`; PTT sendet mit der DG-ID des Senderaums; das Spektrum zeigt diese Räume. Ohne Raum wie bisher.
- Kopfzeile „YSF 26200 · Raum 76 Hessen/RLP“, darunter Reflektorname · C4FM · DN. Letzter Kanal merkt den Raum.
- Beim ersten Senden mit Raum je Programmlauf der Hinweis, dass das erste Drücken eventuell nur den Raum umschaltet
  (nur Anzeige – eine Ansage ginge ins Mikrofon). Ob das bei 26200 so ist, klärt der Pi-Test.
- Raumliste (`carendmr/ysf/rooms.py`): einmal aus dem Dashboard abgerufen (höchstens 6 s), gespeichert in
  `config/ysf_rooms.local.json`, erneuert nach 30 Tagen; hat das Spektrum das Dashboard schon geladen, wird diese
  Antwort übernommen.
- DMR-Favoriten und Box unverändert (`carendmr/box/` nicht geändert).
- Tests: `tests/test_digifunk_ysf_raeume_021302.py`.

## 0.2.1.301 – DigiFunk: weiße Desktop-Tastatur bleibt jetzt wirklich weg

Pi 07.12.2026 (nach 0.2.1.297): Menü → Funkfreunde, „Hinzufügen“ und „Ändern“ – die weiße Tastatur des Desktops kam
weiter über der dunklen DigiFunk-Tastatur.

- Ursache: Das Abschalten von `WA_InputMethodEnabled` reicht nicht. Qt fragt das Feld unter Wayland „Texteingabe?“
  (`ImEnabled`), und `QWidget` antwortet trotzdem „ja“ – darauf blendet der Desktop seine Tastatur ein.
- `TouchLineEdit.inputMethodQuery` antwortet bei `ImEnabled` jetzt immer „nein“. Gilt für alle Texteingaben
  (`TextDialog`, `TextEntryDialog`). USB-Tastatur tippt weiter.
- Tests: `tests/test_digifunk_tastatur_021301.py`.

## 0.2.1.300 – DigiFunk: YSF-Raum beim Sprecher

Wunsch 07.12.2026: 26200 schickt den Raum in den Funkdaten („76/DC6PZ“, Pi-Test Prüfschritt 2: 9 von 9) – DigiFunk
soll ihn beim Sprecher zeigen und das Spektrum sofort grün machen.

- Hauptansicht im YSF-Netz: „▶ DC6PZ  Raum 76 Hessen/RLP · Name …“ (Raumname aus dem Dashboard, wenn schon
  abgerufen, sonst „Raum 76“); „Zuletzt gehört“: „DC6PZ (Raum 76) …“. Die Texte liest auch der Screenreader.
- `Heard.room` (neu, sonst None); `YsfBackend.current()`/`recent()` liefern den Raum aus den Funkdaten,
  `YsfReceiver.last_radio_room` merkt ihn für den beendeten Durchgang.
- YSF-Spektrum: Der Raum des gehörten Sprechers aus den Funkdaten wird sofort grün und geht dem letzten Raum laut
  Dashboard vor. Ohne Dashboard (z. B. 26201) mit `options`: Balken je eigenem Raum statt eines Reflektor-Balkens,
  sobald ein Raum aus den Funkdaten bekannt ist.
- Tests: `tests/test_ysf_raum_sprecher_021300.py`.

## 0.2.1.299 – DigiFunk: Automatik wechselt nie selbst das Netz

Pi 07.12.2026: Im YSF-Netz sprang der TG-Wächter (Hauskanal Nordharz) bei Betrieb dort ins DMR-Netz, obwohl Axel
gerade YSF hörte. Regel jetzt: Automatik wechselt nie selbst das Netz.

- TG-Wächter, Hauskanal: Ist man in einem anderen Netz, gibt es statt des Sprungs die Meldung „Hauskanal TG …:
  DL1ABC spricht – im DMR-Netz, du bist im Netz YSF. Hinwechseln?“ (gesprochen, wenn die Ansage an ist) mit dem
  Knopf „Hinwechseln“. Der Wechsel führt dann ins DMR-Netz, „zurück“ wieder ins YSF-Netz.
- Der Wächter vergleicht im YSF-Netz nicht mehr die Reflektornummer mit DMR-TGs.
- Funkrunde mit „umschalten“: im anderen Netz nur Meldung „… beginnt jetzt auf TG … im DMR-Netz – du bist im Netz
  YSF. Hinwechseln?“ mit Knopf; keine Aufnahme (die würde sonst das YSF-Netz aufnehmen).
- Scanner und Ausweichserver laufen schon seit 0.2.1.290 nur im DMR-Netz. Im DMR-Netz bleibt alles wie bisher.
- Tests: `tests/test_digifunk_automatik_netz_021299.py`.

## 0.2.1.298 – DigiFunk: Netz am Bildschirm wechseln

Wunsch 07.12.2026: Bisher ging der Netzwechsel nur mit Taste N (Tastatur) oder einer selbst belegten Taste.

- Statuszeile „● DMR · verbunden“ antippen → Rückfrage „Ins Netz YSF wechseln?“ → wechselt wie die Taste „Netz“
  (erster Hotlist-Kanal im neuen Netz). Die Rückfrage schützt vor versehentlichem Antippen, das sonst die
  Verbindung trennt; Tasten wechseln weiter ohne Frage. Hinweis „Antippen: Netz wechseln“ als Tooltip und
  Beschreibung für den Screenreader.
- Werksbelegung: Mikrofon UP lang = „Netz wechseln“ (bestehende `digifunk_tasten.local.json` bleibt, wie sie ist –
  dort unter Menü → Einstellungen → Tasten zuweisen).
- Ist nur DMR eingerichtet: Meldung „Nur DMR eingerichtet – YSF braucht ein Rufzeichen (Menü → System →
  Ersteinrichtung oder ysf.local.json).“
- Tests: `tests/test_digifunk_netz_bildschirm_021298.py`.

## 0.2.1.297 – DigiFunk: nur noch die eigene Bildschirmtastatur

Pi 07.12.2026: Bei Eingabefeldern (z. B. Funkfreunde → Rufzeichen oder DMR-ID) blendete der Pi-Desktop seine helle
Bildschirmtastatur über die dunkle DigiFunk-Tastatur ein.

- Ursache: Ein Qt-Eingabefeld meldet dem Desktop Texteingabe (Eingabemethode); der Desktop zeigt dann seine
  Tastatur.
- Neu `TouchLineEdit` (`digifunk/keyboard.py`): Feld ohne `WA_InputMethodEnabled`; auch nach `setEchoMode`
  (Kennwort zeigen/verbergen) und bei jedem Fokus wieder aus, weil Qt es dort neu setzt. Genutzt im
  Tastatur-Dialog (`keyboard.py`) und im Texteingabe-Dialog (`dialogs.py`) – das sind alle Eingabefelder von
  DigiFunk.
- USB-Tastatur tippt weiter; die Desktop-Tastatur bleibt außerhalb von DigiFunk (z. B. WLAN) erhalten.
- Tests: `tests/test_digifunk_tastatur_021297.py`.

## 0.2.1.296 – YSF: V/D-Modus 1 abspielen

Auftrag 07.12.2026 („Jetzt umsetzen, V/D-Modus 1“): Pi-Test Prüfschritt 2 – DL8BAG (Raum 79, über DB0DBN)
sendet im V/D-Modus 1 und war nicht zu hören („kann CarenDMR noch nicht abspielen“).

- Analyse MMDVMHost (G4KLX, GPLv2): `CYSFPayload::processVDMode1Audio` korrigiert je Teilrahmen 9 Byte ab
  Byte 9 mit `regenerateYSFDN`, das die DMR-Tabellen A/B/C nutzt – die Sprache liegt also schon im
  72-Bit-DMR-AMBE-Format vor. `processVDMode1Data`: 9 Byte Datenkanal je Teilrahmen, codiert wie CSD1 im Kopf.
- `ysf/protocol.py`: `extract_vd1_voice` (5 × 9 Byte, ohne Umrechnung), `read_vd1_data` (20 Byte, CRC),
  `build_vd1_frame` (Tests); `read_header_data` nutzt gemeinsames `_read_csd`.
- `YsfReceiver`: spielt V/D 1 wie V/D 2 ab (Konsole und DigiFunk), FICH-Fehler werden auch dort verschleiert;
  Raum aus den Funkdaten auch aus V/D-1-Rahmen FN 0 (Absender). Meldung „nicht abspielen“ nur noch für Daten
  und VW. Zusammenfassung: „davon V/D-Modus 1“.
- Senden bleibt im V/D-Modus 2.
- Doku: `docs/YSF.md`, offene Punkte (Pi-Test). Tests: `tests/test_ysf_vd1_021296.py`.

## 0.2.1.295 – YSF: Prüfschritt 2 – Raum aus den Funkdaten (Konsole)

Auftrag 07.12.2026 („Jetzt umsetzen, Prüfschritt 2“): Der FICH trägt bei 26200 immer DG-ID 0. pYSFReflector3
schreibt mit `prefix=1` den Raum vor das Rufzeichen in die Funkdaten („79/DC6LP“: Kopf CSD1, Sprachrahmen FN 1,
Quelltext IU5JAE). Prüfen, ob 26200 das tut.

- `YsfReceiver` liest je Durchgang einmal den Absender aus den Funkdaten – aus dem Kopf (CSD1, Zeichen 11–20),
  sonst aus dem DN-Sprachrahmen FN 1 – und sagt „DC6LP: Funkdaten „79/DC6LP“ – Raum 79.“ bzw. „– ohne Raum.“
- `room_prefix()` („79/DC6LP“ → 79, „DC6LP“), Eigenschaft `radio_room` des laufenden Durchgangs (für DigiFunk
  später).
- Zusammenfassung von `--ysf-listen`: „Raum aus Funkdaten“ (Durchgänge je Raum), „Funkdaten ohne Raum“,
  „Funkdaten unlesbar“.
- Doku: `docs/YSF.md`, offene Punkte (Pi-Test).
- Tests: `tests/test_ysf_pruefschritt2_021295.py`.

## 0.2.1.294 – DigiFunk: YSF-Spektrum je Raum (Dashboard von YSF 26200)

Auftrag 07.12.2026 („jetzt umsetzen“): Prüfschritt DG-ID ergab DG-ID 0 in allen weitergeleiteten Rahmen und nur
ein Gespräch gleichzeitig – ein Raum-Spektrum geht nicht aus dem eigenen Empfang. Das Dashboard von 26200 hat eine
öffentlich beschriebene JSON-Schnittstelle; Nutzer-Entscheidung: nutzen, schonend abfragen, Betreiber informieren.

- Neu `carendmr/ysf/dashboard.py` (Qt-frei): `parse_dashboard` liest `api/data.php?view=dashboard` – Räume mit
  Namen, erlaubte DG-IDs (`pdgid_list`), Standard- und lokaler Raum, Aktivität je Raum (spricht gerade = Status
  „TX“, sonst Zeit seit Ende aus `pdate_time` + Dauer in `ptime`, nur letzte 15 Minuten), letzter Raum je
  Rufzeichen. `DashboardWatcher`: Abruf im Hintergrund höchstens alle 30 s, bei Fehlern doppelter Abstand bis
  5 Min.; Kennung „CarenDMR/<Version>“. Bekannte Dashboards: nur 26200.
- Neu `carendmr/digifunk/ysf_spectrum.py`: Balken je Raum – eigene Räume aus `options` plus Räume mit Betrieb;
  grün = spricht gerade (Dashboard oder selbst gehörter Sprecher, dessen Raum das Dashboard kennt), gelb klingt
  in 15 Min. ab, grau = ruhig. „Spricht gerade“ aus dem Dashboard nur bei Abruf jünger als 40 s; Abruf älter
  als 3 Min. gilt als nicht verfügbar. Ohne Dashboard ein Balken für den ganzen Reflektor.
- `SpectrumBar` mit `kind`/`name`/`age_seconds`; Ansage „Raum 79 DL-Nordwest: zuletzt DC6LP vor 3 Min.“
  (Screenreader-Beschreibung und Antippen). DMR-Balken unverändert.
- Fenster: im YSF-Netz zeigt Reiter 2 das YSF-Spektrum; Dashboard nur bei sichtbarem Spektrum und bestehender
  Verbindung mit 26200 abgefragt. Antippen eines Raums sagt den Stand an (Raum wechseln kommt später).
- `YsfBackend.connected_reflector` (Nummer und Optionen der Verbindung).
- Doku: `docs/YSF.md` (Spektrum, Ergebnis Prüfschritt DG-ID), offene Punkte (Pi-Test, Wünsche Prüfschritt 2,
  Räume je Favorit, Info-Mail an den Betreiber).
- Tests: `tests/test_ysf_spektrum_021294.py`.

## 0.2.1.293 – mbelib-Empfangsdecoder: eigener Rauschgenerator pro Decoder

Auftrag 07.12.2026: `test_three_upstream_silence_vectors_have_deterministic_pcm` schlug in der vollen Testsuite
(Linux) gelegentlich fehl, einzeln lief er immer.

- **Ursache:** mbelib erzeugt das Rauschen der stimmlosen Bänder mit dem prozessweiten libc-`rand()`. Der
  Referenzhash entsprach genau dem Startzustand (Seed 1); jede frühere Dekodierung oder jeder andere
  `rand()`-Aufruf im selben Prozess verschob die Folge. Nachgewiesen: gleicher Decoder-Aufruf zweimal
  hintereinander im Prozess → zwei verschiedene Hashes; nach `srand(1)` wieder der Referenzhash.
- **Korrektur (auch für den Betrieb):** Jeder `carendmr_mbe_decoder` hat einen eigenen xorshift32-Zustand mit
  festem Startwert; `carendmr_mbe_decode` setzt ihn während der Dekodierung threadlokal
  (`mbe_setRandState`, nicht exportiert). Decoder-Instanzen und andere `rand()`-Nutzer beeinflussen sich nicht
  mehr; gleiche Eingaben ergeben gleiche PCM-Daten. Ohne gesetzten Zustand bleibt das Upstream-Verhalten.
- `mbelib/ecc.c`: Hilfsvariablen in `mbe_checkGolayBlock` lokal statt `static` (parallele Decoder).
- MD380-Emulation (Standard-Codec) ist nicht betroffen.
- Tests: `tests/test_vocoder_native.py` – neuer Linux-Hash; neu: zwei frische Decoder liefern gleiche PCM, ein
  zweiter Decoder dazwischen ändert nichts, verstelltes libc-`rand()` ändert nichts. Der macOS-Hash muss neu
  erfasst werden (bis dahin prüft macOS die Determinismus-Tests, aber keinen festen Hash).

## 0.2.1.292 – YSF: Prüfschritt DG-ID (Konsole)

Auftrag 07.12.2026 („Jetzt umsetzen, Prüfschritt DG-ID“): Vor dem Spektrum je Raum klären, ob ein Multi-Stream-
Reflektor (YSF 26200) im empfangenen Rahmen mitschickt, aus welchem Raum er kommt, und was bei gleichzeitigen
Gesprächen in mehreren Räumen ankommt.

- `--ysf-listen` sagt je Durchgang die DG-ID aus dem Rahmenkopf (FICH) und das Gateway, mit Uhrzeit zum Vergleich
  mit dem Last Heard im Dashboard: „11:57:36  DC6LP spricht (DG-ID 79, über DB0OFL).“ Wechselt die DG-ID mitten im
  Durchgang: „DC6LP: DG-ID wechselt auf 76.“
- Startzeile nennt die angemeldeten DG-IDs; Zusammenfassung am Ende: Durchgänge je DG-ID, Anzahl Wechsel.
- In DigiFunk stehen dieselben Zeilen im Protokoll (`YSF: …`).
- Tests: `tests/test_ysf_dgid_pruefung_021292.py`; Ansagetexte in `tests/test_ysf_021270.py` angepasst.

## 0.2.1.291 – DigiFunk: YSF senden (DN-Modus)

Auftrag 07.12.2026 („Senden bei YSF umsetzen“), Konzept „Mehrere Netze“ Schritt d.

- **PTT im YSF-Netz sendet** an den verbundenen Reflektor. Mikrofon wie bei DMR (gewähltes Gerät, Verstärkung,
  Klangregler, Rauschunterdrückung, Empfang stumm beim Senden), Sprache aus demselben MD380-Encoder; die
  AMBE+2-Blöcke werden verlustfrei ins YSF-Format umgepackt. Sendezeitlimit und Vorwarnung wie bei DMR.
- **Rahmen wie MMDVM_CM DMR2YSF** (Quelltext gelesen): Kopfrahmen mit CSD1 „**********“ + Rufzeichen, Sprachrahmen
  zu 5 Blöcken (100 ms) mit FN 0–6/FT 6 und Datenkanal reihum (Ziel, Absender, „ALL“ …), Enderahmen mit Ende-Bit.
  Paketkopf: Gateway = Absender = eigenes Rufzeichen, Ziel „ALL“. Neu `carendmr/ysf/transmit.py`;
  `protocol.py`: Datenkanäle (`write_header_data`, `write_vd2_data` und Lesegegenstücke), FICH mit DG-ID.
- **DG-ID:** Im Rahmenkopf steht die Heimat-DG-ID aus `options` (z. B. 63 bei YSF 26200), sonst 0.
- Anzeige beim Senden wie bei DMR („sendet“). Die Meldung „YSF: nur Empfang“ entfällt.
- Nicht getestet gegen einen echten Reflektor (nur nachgebauter Reflektor in den Tests) – Pi-Test nötig.
- Tests: `tests/test_ysf_senden_021291.py`.

## 0.2.1.290 – DigiFunk: YSF als zweites Netz (Taste „Netz“), nur Empfang

Auftrag 07.12.2026 („YSF … in DigiFunk einbauen“), Konzept „Mehrere Netze“ Schritte b–c.

- **Netz-Baustein** `carendmr/digifunk/ysf_backend.py`: Ein YSF-Kanal ist ein Reflektor (5-stellige Nummer).
  Empfang im DN-Modus über dieselbe DigiFunk-Ausgabe wie DMR (gewähltes Gerät, Lautstärke, Stumm, Ansagen –
  gemeinsam für beide Netze). Anzeige „spricht“ und „zuletzt gehört“ aus dem Reflektor. Senden: Meldung
  „YSF: nur Empfang – Senden kommt später.“
- **Reflektorliste** `carendmr/ysf/hosts.py`: Pi-Star `YSF_Hosts.txt`, beim Start im Hintergrund geladen, wenn sie
  fehlt oder älter als 7 Tage ist (`config/ysf_hosts.local.txt`, gitignored: neu `*.local.txt`). Ohne Liste kennt
  DigiFunk YSF 26200 „DE-Deutschland“ (Adresse laut Liste vom 07.12.2026) und den Reflektor aus `ysf.local.json`.
- **Rufzeichen** aus `config/ysf.local.json`, sonst das der Station. Ohne Rufzeichen bleibt es bei DMR allein.
  DG-IDs (`options`) gelten für den dort eingetragenen Reflektor.
- **Taste „Netz“** wechselt DMR ↔ YSF, wählt gleich den ersten FAV des Netzes, Meldung „Netz: YSF“. Das zuletzt
  benutzte Netz gilt beim nächsten Start wieder.
- **Favoriten je Netz:** YSF in eigener Datei `config/digifunk_ysf_favorites.local.json`
  (`carendmr/digifunk/net_favorites.py`, Box-Favoriten unverändert). Vorbelegung YSF: 26200 DE-Deutschland.
- **Anzeige:** „YSF 26200 DE-Deutschland“, darunter „C4FM · DN“.
- **DMR-Quellen bleiben DMR:** Hinwechseln (Spektrum, Aktivität, TG-Wächter), Rückruf und Funkrunden wechseln bei
  YSF zuerst ins DMR-Netz; „zurück“ führt wieder zum YSF-Reflektor. Scanner und Ausweichserver ruhen bei YSF.
- Noch nur DMR: Logbuch, Aufnahme, Mitschnitte, Sperrliste, Spektrum. Tests: `tests/test_digifunk_ysf_netz_021290.py`.

## 0.2.1.289 – YSF: Ton am Pi; DG-IDs für Multi-Stream-Reflektoren (betrifft auch die FM-Konsole)

Fehler Pi 07.12.2026: `--ysf-listen` brach ab „Standard-Wiedergabegerät konnte nicht geöffnet werden“.

- Ursache: Die YSF-Konsole öffnete das Standardgerät mit 8 kHz; ALSA (USB-Karte) kann das nicht. DMR spielt auf dem
  gewählten Gerät (`config/audio.local.json`) in dessen eigener Rate. Neu `carendmr/audio/selected_output.py`
  (`create_selected_pcm_output`) – dieselbe Auswahl ohne Funkkern; YSF- und FM-Konsole (`svxreflector/listen.py`)
  nutzen sie. Ohne gewähltes Gerät: Standardgerät in dessen Rate.
- DG-IDs: `ysf.local.json` kennt `options` (z. B. `"63"` oder `"63;37"`). Der Client sendet dann nach jeder Abfrage
  `YSFO` + Rufzeichen + Optionen (50 Byte, wie `CYSFNetwork::setOptions` in YSFGateway, im Quelltext geprüft).
  Nötig für Multi-Stream-Reflektoren wie YSF 26200 „DE-Deutschland“ (pYSFReflector, ysf-deutschland.de):
  erste DG-ID = Heimat, weitere = Mithören.
- Tests: `tests/test_ysf_ton_021289.py`.

## 0.2.1.288 – DigiFunk: Spektrum-TGs – Hauskanal auf einen Blick

Wunsch Pi 07.12.2026: In der Liste „TGs fürs Spektrum“ war der Hauskanal nur am Schalter rechts bzw. hinten am Text
zu erkennen (bei langen Namen abgeschnitten).

- Hauskanal-Zeile: Haus-Symbol vorn und grüner Rand; TGs mit „melden“: Glocke vorn. Der Text „· Hauskanal“ /
  „· melden“ bleibt (Screenreader).
- Knopf „Hauskanal“ mit Haus-Symbol; „Melden“ heißt jetzt „TG melden: ein/aus“ (gleicher Text wie beim Ausguck
  gab dort das falsche Symbol).
- Neu `carendmr/digifunk/icons/ui/home.svg`. Tests: `tests/test_digifunk_hauskanal_liste_021288.py`.

## 0.2.1.287 – DigiFunk: Spektrum-Wechsel ohne Rückfrage einstellbar; TG-Wechsel hebt Stumm auf

Wünsche 07.12.2026 („jetzt umsetzen“).

- **Spektrum:** Auf der Seite „Spektrum-TGs …“ neuer Schalter „Wechsel: nach Rückfrage / sofort“. Vorgabe bleibt
  die Rückfrage (Schutz vor Versehen); „sofort“ wechselt beim Antippen eines Balkens ohne Frage.
- **Stumm:** Ein bewusster TG-Wechsel (FAV, Ziffernfeld, Spektrum, Hinwechseln, „zurück“, Seiten, Sprachbefehl, Web)
  hebt Stumm auf – Meldung „Stumm aufgehoben – neue TG.“
- Automatische Wechsel (Hauskanal des TG-Wächters, Scanner, Funkrunde) lassen Stumm, wie es ist, geben aber einen
  kurzen Piep (entschieden 07.12.).
- Einstellung `spectrum_confirm`. Tests: `tests/test_digifunk_wechsel_stumm_021287.py`.

## 0.2.1.286 – DigiFunk: TG-Wächter – wichtige TGs melden, Hauskanal

Wunsch 07.12.2026: bei wichtigen TGs (z. B. Nordharz, Funkfreunde aus der Region) Bescheid bekommen, ohne aufs Display
zu schauen; ein Hauskanal, auf den DigiFunk von selbst wechselt.

- Menü → Aktivität → „Spektrum-TGs …“: je TG „Melden: ein/aus“ und „Hauskanal: ja/nein“ (nur einer), dazu
  „Meldung sprechen: ein/aus“ (Vorgabe ein). Markierte TGs stehen in der Liste mit „· melden“ / „· Hauskanal“.
- **Melden:** spricht dort jemand länger als 3 s (Antasten zählt nicht), kommt „Auf TG 26538 Nordharz spricht
  DL1ABC.“ – angezeigt, auf Wunsch gesprochen, mit „Hinwechseln“; je TG höchstens alle 10 Min., je Durchgang einmal.
- **Hauskanal:** dort ≥ 3 s Betrieb → DigiFunk wechselt hin („Hauskanal TG …: DL1ABC spricht – gewechselt.“), aber nur,
  wenn auf dem eigenen Kanal Ruhe ist und nicht gesendet wird (sonst nur Meldung). Es **bleibt** dort; „zurück“ führt
  von Hand zurück (entschieden 07.12.).
- Der Feed läuft, solange etwas markiert ist. Entfernte TGs verlieren ihre Markierung.
- Neu `carendmr/digifunk/tg_guard.py` (Qt-frei); Einstellungen `spectrum_alerts`, `spectrum_home`,
  `spectrum_alert_speech`. Seite „TGs fürs Spektrum“: rechte Spalte schiebbar.
- Tests: `tests/test_digifunk_tg_waechter_021286.py`.

## 0.2.1.285 – DigiFunk: nach dem Update gleich neu starten

Wunsch Pi 07.12.2026: Nach „Installieren“ hieß es nur „Bitte DigiFunk neu starten“; der Knopf dafür steht seit
0.2.1.277 unter Einstellungen → System.

- Nach erfolgreicher Installation fragt die Seite Updates: „Update installiert. DigiFunk jetzt neu starten?“
  Ja → DigiFunk startet sofort neu.
- Nein → der Knopf „DigiFunk neu starten“ erscheint unten auf der Seite Updates (mit Rückfrage wie bisher).
- Tests: `tests/test_digifunk_update_neustart_021285.py`; Test 0.2.1.221 angepasst.

## 0.2.1.284 – DigiFunk: Knopf „Spektrum-TGs …“ mit Symbol

Wunsch Pi 07.12.2026: Der Knopf ging unten neben „Zurück“ unter.

- „Spektrum-TGs …“ (Menü → Aktivität) trägt jetzt das Balken-Symbol des Spektrums; die Knöpfe der Seite
  „TGs fürs Spektrum“ (hinzufügen, entfernen, wie Meine Gruppen) haben ebenfalls Symbole.
- Neu `carendmr/digifunk/icons/ui/spectrum.svg`.
- Tests: `tests/test_digifunk_spektrum_knopf_021284.py`.

## 0.2.1.283 – DigiFunk: Textmarken für Audacity neben jeder Aufnahme

Wunsch 07.12.2026: in großen Aufnahmen zu jedem Durchgang springen können (Nacharbeit am PC mit Audacity).

- Neben jeder Aufnahme (roter Knopf und Funkrunden) liegt eine Textdatei mit gleichem Namen, z. B.
  `Mitschnitte/Aufnahme_2026-12-07_19-30-12.txt`.
- Inhalt im Format der Audacity-Textmarken: je Durchgang „Start<TAB>Ende<TAB>Text“ (Sekunden ab Dateianfang),
  Text „19:31:05 DL1ABC TG 262“ bzw. „19:31:08 eigene Aussendung“; Rufzeichen aus den Kontaktdaten, sonst DMR-ID.
- Ein neuer Durchgang beginnt nach mindestens 0,5 s Pause oder wenn eine andere Station spricht.
- In Audacity: WAV öffnen, dann Datei → Importieren → Textmarken … und die `.txt` wählen.
- Aufnahmen → Löschen entfernt die Textmarken mit. Marken in der WAV selbst: nicht umgesetzt (welche Player sie
  zeigen, ist ungeprüft).
- Tests: `tests/test_digifunk_textmarken_021283.py`.

## 0.2.1.282 – DigiFunk: Lämpchen direkt hinter „verbunden“

Wunsch Pi 07.12.2026: Die Verbindungsampel (● 18 ms) stand weit rechts, abgesetzt vom Zustand.

- Statusleiste: „● DMR · verbunden“ und direkt dahinter „● 18 ms“; der freie Platz liegt jetzt rechts davon,
  vor Aufnahme-Knopf und Uhr.
- Beide Texte haben eine Höchstbreite (440 bzw. 230 px) – lange Meldungen werden abgeschnitten und können die
  Hauptansicht nie verbreitern (wie seit 0.2.1.272).
- Tests: `tests/test_digifunk_ampel_position_021282.py`.

## 0.2.1.281 – DigiFunk: Seite Aktivität – Zeilen passen in die Liste

Pi-Foto 07.12.2026: „TG 91 World – ruhig · zuletzt … · 83 in …“ war breiter als die Liste; der gelbe Auswahlrahmen lief
rechts unter die Knöpfe und war abgeschnitten.

- Jede Zeile zweizeilig: oben „TG 91 World“, darunter der Zustand („ruhig · zuletzt … · 83 in 60 Min.“).
- Die Knöpfe werden nie breiter als die Liste (vorher so breit wie ihr Text).
- Tests: `tests/test_digifunk_aktivitaet_zeilen_021281.py`.

## 0.2.1.280 – DigiFunk: Aufnahme ohne Hakeln

Pi-Rückmeldung 07.12.2026: Aufnahmen vom roten Knopf klangen hakelig.

- Ursache: Die Aufnahme maß Lücken nach der Uhrzeit und fügte schon ab 20 ms Stille ein. Netzpakete (je 60 ms Ton)
  kommen aber mal später, mal im Pulk – die eingefügte Stille holte der nächste Pulk nie auf, also kleine Lücken
  mitten im Satz. Der Lautsprecher hat einen Puffer und war nicht betroffen.
- Jetzt: Stille erst ab 0,5 s Lücke (zwischen Durchgängen, weiter höchstens 1 s); innerhalb eines Durchgangs wird
  lückenlos angehängt. Gilt für freie Aufnahmen und Funkrunden.
- Tests: `tests/test_digifunk_aufnahme_jitter_021280.py`.

## 0.2.1.279 – DigiFunk: TG-Namen auch bei eingetippter TG, Hinwechseln und Spektrum

Pi-Rückmeldung 07.12.2026: Favoriten zeigten „TG 91 World“, eine eingetippte TG nur „TG 91“.

- Ursache: DigiFunk las die BrandMeister-TG-Liste (`config/bm_talkgroups.local.json`) nur, geladen hat sie bisher
  allein Carens Box – auf dem Pi fehlte sie.
- Neu `carendmr/digifunk/tg_names.py` (`TalkgroupBook`, Qt-frei): lädt die Liste beim Start im Hintergrund, wenn sie
  fehlt oder älter als 7 Tage ist (Quelle `api.brandmeister.network/v2/talkgroup`, Format wie die Box; Box-Code
  unverändert). Ohne Internet gilt die mitgelieferte `config/talkgroups.json`.
- Name bei Nummerneingabe, „Hinwechseln“ (auch Antippen im Spektrum) und in der Liste „Spektrum-TGs …“; kommt die
  Liste erst nach dem Wechsel an, wird der Name der aktuellen TG nachgetragen.
- Einstellungen → Einrichtung: „TG-Liste aktualisieren (Anzahl · Datum)“ wie bei den Kontakten.
- Tests: `tests/test_digifunk_tg_namen_021279.py`.

## 0.2.1.278 – DigiFunk: Spektrum in der Hauptansicht

Wunsch 07.12.2026 („jetzt umsetzen“); Konzept `docs/DIGIFUNK_KONZEPT.md`, „Spektrum in der Hauptansicht“.

- **Reiter links am unteren Block:** 1 „Zuletzt gehört“ (wie bisher), 2 „Spektrum“. Umschalten per Tippen oder
  per belegbarer Taste „Zuletzt gehört / Spektrum“ (Einstellungen → Tasten); die Wahl bleibt gespeichert.
- **Spektrum:** je TG ein Balken, Nummer hochkant. Nur Ist-Zustand aus dem BrandMeister-Last-Heard-Feed:
  ruhig = niedriger grauer Balken; Durchgang länger als 3 s = voller grüner Balken (pulsiert), danach klingt er
  in 4 s ab (gold). Durchgänge unter 3 s zählen nicht. Der Feed läuft nur, solange das Spektrum sichtbar ist.
- **Antippen** eines Balkens → Rückfrage „Auf TG … wechseln?“ → wechselt wie „Hinwechseln“ (Rückweg „zurück“).
  Schon auf der TG → Hinweis statt Rückfrage.
- **TG-Liste:** Menü → Aktivität → „Spektrum-TGs …“: TG hinzufügen (Ziffernfeld), entfernen, „Wie Meine Gruppen“.
  Leer = Gruppen-TGs aus Meine Gruppen; höchstens 24 TGs.
- Seite Aktivität: rechte Spalte schiebbar (passte vorher knapp nicht in 600 px Höhe).
- Neu: `carendmr/digifunk/spectrum.py` (Qt-frei), `carendmr/digifunk/spectrum_view.py`;
  Einstellungen `main_tab`, `spectrum_talkgroups`.
- Tests: `tests/test_digifunk_spektrum_021278.py`.

## 0.2.1.277 – DigiFunk: Menü in zwei Ebenen wie beim Handy

Wünsche 07.12.2026 („jetzt umsetzen“); Namen vom Nutzer bestätigt.

- **Hauptmenü (4×2):** Meine Gruppen (Favoriten) · Logbuch · Runden · Funkfreunde · **Ausguck**
  (Rufzeichen beobachten, bisher unter Einstellungen) · **Aufnahmen** (neu) · **Aktivität** (Aktivität/Scanner,
  bisher unter Favoriten) · **Einstellungen**.
- **Einstellungen** öffnet eine zweite Kachelseite (4×2): Klang · Sprachhilfe · Anzeige · Updates · Einrichtung ·
  Funkbetrieb · Tasten · System. Darunter die Listen wie bisher, je Kachel nur ihr Thema:
  - Klang: Lautstärke, Tiefen/Höhen, AGC, Mikrofon, Rauschfilter, Geräte, Bluetooth-Headset.
  - Sprachhilfe: Sprachassistent, Weckwort, Echo, Quittung. Anzeige: Sprache, Nachtbetrieb.
  - Updates: Systeminfo, nach Updates suchen, installieren.
  - Einrichtung: Ersteinrichtung, Kontakte aktualisieren, Standort, Serverwechsel, Web-Verwaltung.
  - Funkbetrieb: Sendezeit-Vorwarnung, kurze Durchgänge, Sperrliste.
  - System: Pakete und Sicherung (bisher unter Favoriten), Autostart, Gerätebetrieb, Beenden-Leiste.
- Menü ohne „Programm beenden“ (steht unter Einstellungen → System, R1 + R6 lang bleibt); „Schließen“ heißt
  „Zurück“ wie auf allen Seiten. Zurück aus einer Seite führt eine Ebene hoch, mit dem Fokus auf der Kachel.
- **Aufnahmen:** Aufnahmen vom roten Knopf und von Funkrunden (`Mitschnitte/`) abspielen, stoppen, löschen;
  „Einzelne Durchgänge …“ öffnet die bisherigen Mitschnitte („Nochmal hören“).
- Neue Kachelsymbole (Fernglas, Aufnahme, Balken, Funkmast …); jede Seite trägt Farbe und Symbol ihrer Kachel.
  Hinweistexte nennen die neuen Wege (z. B. „Menü → Einstellungen → Einrichtung“).
- Tests: `tests/test_digifunk_menue_ebenen_021277.py`; Menü-, Kachel-, Zurück-, System-, Pakete- und
  Scanner-Tests auf die neue Aufteilung umgestellt.

## 0.2.1.276 – DigiFunk: Funkfreunde statt Kachel „Kontakte“

Wunsch 07.12.2026 („jetzt umsetzen“).

- Menü: Die Kachel „Kontakte“ (lud nur die Kontaktliste neu und sprang zurück – doppelt) heißt jetzt
  **„Funkfreunde“**. „Kontakte aktualisieren“ steht unter System → Updates (mit Anzahl und Datum).
- Neue Seite Funkfreunde: eigene Liste des engeren Kreises, z. B. „Andreas · DO4ADK“. Hinzufügen fragt
  Rufzeichen (oder DMR-ID) und Namen; der Name wird aus der Kontaktliste (RadioID, Vorname)
  vorgeschlagen. Je Freund „Melden, wenn online: ein/aus“ (🔔/🔕), Ändern, Entfernen; Info zeigt,
  wann der Freund zuletzt gesehen bzw. im Logbuch gehört wurde.
- Spricht ein Freund mit 🔔 irgendwo bei BrandMeister, meldet DigiFunk „Funkfreund Andreas · DO4ADK ist
  online: spricht auf TG …“ (bei Quittung Sprache auch gesprochen) mit Knopf „Hinwechseln“ – je
  Freund höchstens alle 30 Minuten. „Online“ heißt „spricht gerade“; BrandMeister meldet nicht, wer
  nur angemeldet ist.
- Getrennt von „Rufzeichen beobachten“ (Diplome, Sonderstationen), aber dieselbe Technik:
  `callwatch.CallWatch` (neu: `need`, `repeat_seconds`, `per_talkgroup`), Liste `friends.py`,
  Datei `config/digifunk_funkfreunde.local.json`. Der Feed läuft nur, wenn ein Freund 🔔 hat.
- Tests: `tests/test_digifunk_funkfreunde_021276.py`; Kachel- und Kontakte-Tests angepasst.

## 0.2.1.275 – DigiFunk: Aufnahme-Knopf in der Statusleiste

Wunsch 07.12.2026 („jetzt umsetzen“).

- Neuer runder Knopf zwischen Verbindungsampel und Uhr, nur Symbol: **roter Punkt** (ruhig) startet
  eine Aufnahme, währenddessen **blinkt ein Stopp-Symbol**; Stopp speichert sofort und meldet kurz
  „Aufnahme gespeichert (Aufnahme_2026-12-07_19-05-30.wav)“, danach wieder der rote Punkt.
- Datei `Mitschnitte/Aufnahme_<Datum>_<Uhrzeit>.wav` (ohne Rufzeichen). Aufgenommen wird alles, was
  zu hören ist, und die eigenen Durchgänge – nur der Sende-Ton, nie das offene Mikrofon im Raum.
  Ohne Ton keine Datei; Sicherheitsgrenze 4 Stunden.
- Dieselbe gekapselte Technik wie die Aufzeichnung der Funkrunden (`round_recorder.py`,
  `start_free`), nichts doppelt. Der Knopf beendet auch eine laufende Runden-Aufzeichnung.
- Die frei belegbare Taste „Aufnahme“ macht dasselbe wie der Knopf (bisher: „kommt später“).
- Tests: `tests/test_digifunk_aufnahme_021275.py`; `test_digifunk_rundenaufnahme_021248.py` angepasst.

## 0.2.1.274 – DigiFunk: TG-Wechsel ansagen

Wunsch 07.12.2026 („jetzt umsetzen“).

- Steht die Quittung auf „Sprache“ oder „beides“ (Einstellungen), sagt DigiFunk jeden Kanalwechsel an:
  „TG 26486 …“ bzw. „Privat 9990 Papagei“ – egal ob über Tasten, Ziffernfeld, „Hinwechseln“,
  Rückruf, Scanner oder Funkrunde. Kein neuer Schalter; bei „Anzeige“ (Vorgabe) bleibt es still.
- Nicht angesagt: der Kanal beim Programmstart und ein Wechsel per Sprachbefehl (dessen Quittung
  nennt die TG schon).
- Tests: `tests/test_digifunk_tg_ansage_021274.py`.

## 0.2.1.273 – DigiFunk: Beobachten mit „Hinwechseln“ und „Ändern“

Fehler und Wünsche 07.12.2026 („jetzt umsetzen“).

- Hauptansicht: Spricht eine beobachtete Station, steht neben der Meldung der Knopf
  „Hinwechseln: TG …“. Er wechselt mit Rückweg wie beim Rückruf (Taste „zurück“ führt zum vorigen
  Kanal) und verschwindet mit der Meldung; ist man schon auf der TG, kommt er nicht. Der Knopf ist
  flach (40 px), damit die Ansicht bei 1024×600 bleibt.
- Seite Beobachten: neuer Knopf „Ändern …“ – der markierte Eintrag steht schon im Feld, Tippfehler
  korrigieren, gleiche Stelle in der Liste (`Blocklist.replace_text`, prüft Eingabe und Doppelte).
- **Fehler behoben:** Der Hinweistext rechts war oben/unten abgeschnitten und überlappte „Feed: …“.
  Er steht jetzt links unter der Liste und ist kürzer.
- Tests: `tests/test_digifunk_beobachten_021273.py`.

## 0.2.1.272 – DigiFunk: Hauptansicht bleibt im Bildschirm, FAV ohne Nummer, Knopf „TG …“

Fehler und Wünsche 07.12.2026 („jetzt umsetzen“).

- **Fehler behoben:** Eine lange Meldung unten (z. B. „… spricht gerade auf TG …“ vom Beobachten)
  machte das Fenster breiter als den Bildschirm (nachgestellt: 1024 → 1187 px); danach schrumpfte es
  nicht zurück – Menüknopf, FAV 4, „gerade“ und PTT waren rechts abgeschnitten. Meldung, Statuszeile,
  Kanal-/Moduszeile und FAV-Knöpfe werden jetzt gekürzt statt das Fenster zu verbreitern.
- FAV-Knöpfe ohne „1:“ – „91 World“ statt „1: 91 World“; der Screenreader-Name sagt weiter „FAV 1: …“.
  Die Seite Favoriten behält die Nummern.
- Neuer Knopf „TG …“ unten neben STUMM: öffnet das Ziffernfeld, TG-Nummer eingeben, wechseln
  (bisher nur mit einer Ziffer an der Tastatur). Lautstärkeregler dafür etwas schmaler (240 px).
- Tests: `tests/test_digifunk_hauptansicht_021272.py`; `test_digifunk_window.py` erwartet „9990 Papagei“.

## 0.2.1.271 – DigiFunk: Rufzeichen nur groß, Uhrzeit mit Maske

Wünsche 07.12.2026 („jetzt umsetzen“).

- Gerät: Rufzeichen-Eingaben schreiben sofort groß, auch mit USB-Tastatur; die Bildschirmtastatur
  zeigt nur Großbuchstaben, die Umschalttaste ist aus. Gilt für Sperren, Beobachten, Suchen,
  Rückruf („Station eingeben“) und den QRZ.com-Benutzernamen (Ersteinrichtung war schon groß).
- Gerät: Uhrzeit (Funkrunden, Nachtbetrieb) mit Maske „__:__“ und reinem Ziffernfeld; „1900“
  ergibt „19:00“, Buchstaben gehen nicht. Die alte Uhrzeit ist markiert und wird beim Tippen ersetzt.
- `TextDialog` hat dafür `callsign=True` und `clock=True`; `ScreenKeyboard` hat `caps`.
- Web-Verwaltung (ohne JavaScript): Rufzeichenfelder werden beim Tippen groß angezeigt, das Handy
  schlägt Großbuchstaben vor, gespeichert wird groß; Prüfmuster lässt nur Buchstaben, Ziffern, „/“
  und „-“ zu. TG-Felder zeigen am Handy das Ziffernfeld und lassen nur Ziffern absenden.
- Tests: `tests/test_digifunk_eingaben_021271.py`.

## 0.2.1.270 – YSF/C4FM: anmelden und empfangen (DN-Modus)

Wunsch 06.12.2026 („YSF jetzt umsetzen“), Reihenfolge „zuerst YSF, danach M17“.

- Neu `carendmr/ysf/` (Qt-frei): YSF-Reflektor per UDP (Port 42000) – Anmeldung `YSFP`
  (dreimal, dann alle 5 s), Abmeldung `YSFU`, Verlust nach 120 s Stille; nur Rufzeichen, kein Key.
- Rahmenkopf (FICH): Viterbi (K=5), Golay(24,12), CRC-CCITT – unterscheidet Kopf, Sprache,
  Ende sowie DN und VW.
- DN-Sprache (V/D-Modus 2): 5 × 49 Bit AMBE+2 je Rahmen werden in DMR-AMBE (72 Bit) umgesetzt
  und mit der vorhandenen MD380-Bridge dekodiert – kein neuer Codec. Mehrheitsentscheid über
  die dreifach gesendeten Bits. Fehlende/kaputte Blöcke werden mit Stille überbrückt.
- VW (IMBE) und V/D-Modus 1 werden erkannt und einmal angesagt, aber noch nicht abgespielt.
- Start: `python main.py --ysf-listen` (optional `--duration`), Einstellungen in
  `config/ysf.local.json` (Vorlage `config/ysf.example.json`). Sendet nichts.
- Quellen: G4KLX YSFClients und MMDVM_CM YSF2DMR (GPLv2+), in Python neu umgesetzt;
  geprüft gegen die Stille-Rahmen und Tabellen von Upstream. Doku `docs/YSF.md`.
- Tests: `tests/test_ysf_021270.py` (u. a. Ablauf gegen nachgebauten Reflektor auf 127.0.0.1).

## 0.2.1.269 – DigiFunk: Web-Verwaltung im Heimnetz (Idee 17)

Wunsch 06.12.2026 („11, 12, 13, 17, 18, 19 jetzt umsetzen“).

- Neu `digifunk/web.py`: kleine Verwaltung im Browser (Handy, PC) – Übersicht mit TG wählen,
  Favoriten anlegen/löschen, Sperr- und Beobachtungsliste, einige Schalter (Beobachten melden,
  Mitschnitte, Sende-Rauschfilter, Aktivität mitschreiben, Nachtbetrieb), Logbuch (ADIF) laden.
  Python-Standardbibliothek, Port 8090; Seiten schlicht und ohne JavaScript (wie die Box).
- Einstellungen → „Web-Verwaltung: ein/aus“ (Vorgabe **aus**); beim ersten Einschalten wird das
  Kennwort **am Gerät** festgelegt (zweimal), nie über das Netz. Die Seite zeigt die Adressen
  (`http://<Name>.local:8090`, IP).
- Sicherheit: nur Anfragen aus dem Heimnetz (private/lokale Adressen, sonst 403); Kennwort als
  PBKDF2-Hash in `config/digifunk_web.local.json`; Sitzungs-Cookie HttpOnly/SameSite=Strict; CSRF-Token
  in jedem Formular; nach 5 Fehlversuchen 60 s Sperre. **Keine Zugangsdaten im Browser** (Station,
  Hotspot-Kennwort, QRZ-Schlüssel nur am Gerät). Unverschlüsselt (HTTP) – darum nur im Heimnetz.
- Änderungen aus dem Browser laufen im Qt-Thread von DigiFunk (`WebBridge`), nie gleichzeitig mit der
  Bedienung am Gerät. Kennwortprüfung und Sitzungen aus `box/web/auth.py` (nur benutzt).
- Tests: `tests/test_digifunk_web_021269.py`.

## 0.2.1.268 – DigiFunk: Bluetooth-Headset mit PTT-Taste (Idee 18)

Wunsch 06.12.2026 („11, 12, 13, 17, 18, 19 jetzt umsetzen“).

- Neu `digifunk/bluetooth.py` und Einstellungen → „Bluetooth-Headset …“: suchen (10 s), koppeln,
  vertrauen und verbinden in einem Schritt, trennen, entfernen – über `bluetoothctl` (BlueZ), ohne
  neues Paket. Danach Mikrofon und Lautsprecher wie gewohnt unter Audio wählen.
- Headset-Taste als PTT („Headset-Taste: Senden ein/aus“, Vorgabe aus): Die Taste kommt als
  Medientaste (Play/Pause) und nur kurz – darum **umschalten**: einmal senden, nochmal aufhören.
  Das Sendezeitlimit des Funkkerns gilt wie immer. Nur in der Hauptansicht (wie die Leertaste).
- **Nicht belegt** (Pi-Test): Koppeln ohne Rückfrage am Headset, Headset als Mikrofon/Lautsprecher in
  der Geräteliste, Tonqualität im Headset-Profil, ob die Taste bei DigiFunk ankommt.
- Tests: `tests/test_digifunk_bluetooth_021268.py`.

## 0.2.1.267 – DigiFunk: Rauschunterdrückung beim Senden (Idee 11)

Wunsch 06.12.2026 („11, 12, 13, 17, 18, 19 jetzt umsetzen“).

- Neu `digifunk/tx_noise.py`: WebRTC-Rauschunterdrückung aus `livekit` (schon für die
  Echo-Unterdrückung im Projekt). Probe hier: Rauschen etwa −12 dB, Stimme etwa −1,5 dB.
- Der gemeinsame Sendeweg (`application/audio_send_service.py`) bleibt unverändert: DigiFunk hängt
  sich nur an die Mikrofon-Funktion seines eigenen Audio-Backends und reicht die Blöcke gefiltert
  weiter (vor Pegel, 16→8 kHz und Codec). Box und Desktop sind nicht betroffen.
- Menü → Audio → „Sende-Rauschfilter: ein/aus“, Vorgabe **aus**; wirkt ab der nächsten PTT.
  Die ersten 0,1 s gehen ungefiltert durch (der Sendeweg prüft dort, ob das Mikrofon etwas liefert).
  Fehlt `livekit` (kommt mit `install_digifunk.sh --sprache`) oder scheitert der Filter, wird
  ungefiltert gesendet.
- Tests: `tests/test_digifunk_rauschfilter_021267.py`.

## 0.2.1.266 – DigiFunk: Wasserfall über die Favoriten (Idee 12)

Wunsch 06.12.2026 („11, 12, 13, 17, 18, 19 jetzt umsetzen“).

- Favoriten → „Aktivität / Scanner …“ → „Ansicht: Wasserfall“: je Favoriten-TG eine Zeitleiste
  (rechts jetzt, links vor 10/30/60 Min.); gold = Durchgang, grün = spricht gerade. DMR hat kein
  HF-Spektrum – gezeigt wird die Belegung aus dem Last-Heard-Feed.
- Für Screenreader steht je TG „262 Deutschland: 5 Durchgänge, 12 % belegt“ in der Beschreibung.
- „Immer mitschreiben“ (Vorgabe **aus**): Feed läuft dauerhaft, damit der Wasserfall beim Öffnen
  schon die letzte Stunde zeigt; sonst sammelt DigiFunk nur, solange Seite oder Scanner laufen.
- `scanner.py`: `waterfall_rows` (Qt-frei); Einstellungen `activity_always`, `waterfall_minutes`.
- Tests: `tests/test_digifunk_wasserfall_021266.py`.

## 0.2.1.265 – DigiFunk: Aktivität auf den Favoriten und Scanner (Idee 13)

Wunsch 06.12.2026 („11, 12, 13, 17, 18, 19 jetzt umsetzen“), Analyse A13.

- Je Verbindung kommt nur ein Sprachstrom an – mehrere TGs gleichzeitig hören geht nicht. Deshalb
  nutzt DigiFunk den Last-Heard-Feed: Favoriten → „Aktivität / Scanner …“ zeigt je Gruppen-TG, wer
  gerade spricht (oder wer zuletzt, wie viele Durchgänge in 60 Min.); „Hinspringen“ wechselt dorthin.
- Neu `digifunk/scanner.py`: `ActivityBoard` (Durchgänge auf den Favoriten-TGs, letzte Stunde) und
  `Scanner`: Ist der eigene Kanal ruhig (6 s nach eigenem Betrieb), springt DigiFunk auf einen
  belegten Favoriten – wie ein Rückruf, nicht als letzter Kanal gemerkt – und nach 8 s Stille zurück.
  Nie beim Senden, nie während auf dem eigenen Kanal jemand spricht, nicht während eines Rückrufs.
  Selbst gewählter Kanal wird der neue eigene. Den Anfang eines Durchgangs hört man nicht.
- Scanner ein/aus auf der Seite und als belegbare Taste „Scanner ein/aus“; Statuszeile „SCAN“.
- Neu `digifunk/lastheard.py` (`FeedHub`): **eine** Feed-Verbindung für Beobachten, Scanner und
  Aktivitätsseite; sie läuft nur, solange einer sie braucht. `callwatch.py` nutzt sie mit.
- Tests: `tests/test_digifunk_scanner_021265.py`.

## 0.2.1.264 – DigiFunk: Standort an BrandMeister (Idee 19)

Wunsch 06.12.2026 („11, 12, 13, 17, 18, 19 jetzt umsetzen“), Analyse A19.

- Neu `digifunk/position.py` und Einstellungen → „Standort an BrandMeister“: eigenen Maidenhead-Locator
  eintragen (4 oder 6 Zeichen). Gespeichert wird wie in der Desktop-Ersteinrichtung: Ortsfeld =
  Locator, Breite/Länge = Mitte des Locator-Felds (kein genauer Standort). Leer = nicht senden (0,0).
- Die Werte gehen bei der Anmeldung (RPTC) mit; geändert werden nur `location`, `latitude`,
  `longitude` in `config/brandmeister.local.json`. Gilt sicher nach dem nächsten Start von DigiFunk.
- Ohne Logbuch-Locator nutzt „Mehr zur Station“ diese Koordinaten für Entfernung/Richtung (wie bisher).
- **Nicht belegt**: ob BrandMeister daraus eine APRS-Meldung macht – Pi-Test auf aprs.fi.
- Tests: `tests/test_digifunk_standort_021264.py`.

## 0.2.1.263 – DigiFunk: Rufzeichen beobachten, suchen und melden (Idee 3)

Wunsch 06.12.2026 („3 - 9 jetzt umsetzen“), Analyse A3.

- Neu `digifunk/callwatch.py`: Beobachtungsliste (`config/digifunk_beobachten.local.json`, Aufbau
  wie die Sperrliste). Spricht eine dieser Stationen irgendwo bei BrandMeister, meldet DigiFunk
  „DL1ABC Anna spricht gerade auf TG 262 Deutschland.“ – angezeigt und, bei Quittung „Sprache“,
  gesprochen. Dieselbe Station auf derselben TG frühestens nach 10 Minuten wieder.
- Quelle ist der öffentliche Last-Heard-Feed (Socket.IO, „join everything“, wie im TG-Monitor;
  dessen Auswertung wird mitbenutzt, `tg_monitor/` unverändert). Der Feed läuft nur, solange die
  Liste Einträge hat und „Melden“ eingeschaltet ist.
- Einstellungen → „Rufzeichen beobachten“: Liste, Beobachten …, Nicht mehr beobachten, Suchen …,
  Melden ein/aus, Zustand des Feeds. Im Logbuch neu „Beobachten“ für die markierte Station.
- „Suchen“ zeigt nur, was DigiFunk selbst gesehen hat: im Feed seit Programmstart und im eigenen
  Logbuch – BrandMeister bietet keinen Abruf früherer Aussendungen. „Angemeldet, ohne zu
  sprechen“ (nur Hotspots/Relais, Bedeutung von `status` nicht dokumentiert) ist nicht umgesetzt.
- `requirements-digifunk.txt`: neu `python-socketio[client]` (Box-Pakete unverändert). Fehlt das
  Paket, zeigt die Seite „Feed: Paket python-socketio fehlt“.
- `Blocklist` hat nun `FILE`/`LABEL` als Klassenwerte, damit die Beobachtungsliste sie mitbenutzt.
- Tests: `tests/test_digifunk_rufzeichen_021263.py`.

## 0.2.1.262 – DigiFunk: automatischer Serverwechsel (Idee 5)

Wunsch 06.12.2026 („3 - 9 jetzt umsetzen“), Analyse A5.

- Neu `digifunk/server_switch.py`: Bleibt der BrandMeister-Master nach einem Abriss auch nach drei
  Neuversuchen (≈ 35 s) stumm, weicht DigiFunk auf den anderen deutschen Master aus
  (master2 ↔ master1, `brandmeister/masters.py`). Meldungen: „Server antwortet nicht – versuche …“,
  „Auf Ausweichserver … gewechselt.“; Statuszeile „Ausweichserver master1“.
- Kein Wechsel bei „Internet nicht erreichbar“, abgelehnter Anmeldung oder fehlender Station und
  nicht bei eigenem Server (z. B. UDPProvider auf 127.0.0.1).
- **Nicht belegt**, ob das Hotspot-Kennwort auf beiden Mastern gilt: Lehnt der Ausweichserver ab,
  geht es sofort zurück und in dieser Sitzung wird nicht mehr gewechselt. Beim nächsten Start gilt
  wieder der eigene Server. Darum Vorgabe **aus** – Einstellungen → „Automatischer Serverwechsel“.
- Geändert werden nur Host/Port in `config/brandmeister.local.json` über die vorhandene
  `BrandMeisterConfigStore`; alle anderen Angaben bleiben. `ConnectionWatch` bekommt den Wechsel als
  Zusatz (`switcher`), Box-Code unverändert.
- Tests: `tests/test_digifunk_serverwechsel_021262.py`.

## 0.2.1.261 – DigiFunk: Mitschnitte und „Nochmal hören“ (Idee 6)

Wunsch 06.12.2026 („3 - 9 jetzt umsetzen“).

- Neu `digifunk/clips.py`: Jeder empfangene Durchgang ab 1 s wird als WAV gespeichert
  (`Mitschnitte/Durchgaenge/20261206_213045_DL1ABC_TG262.wav`, 8 kHz mono). Ringspeicher:
  älter als die Löschfrist (1, 7 oder 30 Tage, Vorgabe 7) und alles über 300 Dateien wird gelöscht –
  nach jedem Speichern und beim Start. Geschrieben wird erst am Ende, in einem eigenen Thread.
- Nicht mitgeschnitten: eigene Durchgänge, gesperrte Stationen (über `RxHub`), Antasten unter 1 s.
- Neue Tastenfunktion **„Nochmal hören“**: spielt den letzten Durchgang ab (in den offenen
  Empfang gemischt wie die Quittung, ohne Verbindung direkt am Lautsprecher); nochmal drücken stoppt.
- Menü → Audio → **„Mitschnitte: n“**: Liste, Abspielen, Stopp, Löschen, „Mitschneiden: ein/aus“,
  „Aufheben: 7 Tage“. Einstellungen `clips_enabled`, `clips_days` in `config/digifunk.local.json`.
- `Mitschnitte/` steht jetzt in `.gitignore` (Stimmen Dritter, nie einchecken).
- Tests: `tests/test_digifunk_mitschnitte_021261.py`.

## 0.2.1.260 – DigiFunk: Verbindungsanzeige als Ampel (Idee 9)

Wunsch 06.12.2026 („3 - 9 jetzt umsetzen“).

- Statusleiste der Hauptansicht: **„● 42 ms“** – grün = gut, gelb = merklich (Laufzeit über
  150 ms, Verlust oder Tonaussetzer ab 5 %), rot = keine Verbindung, 15 s keine Antwort oder
  Verlust ab 20 %, grau = misst noch. Bei Problemen steht der Grund dabei („Verlust 8 %“).
- Neu `digifunk/link_quality.py` (Qt-frei): misst an den ohnehin alle 5 s laufenden
  RPTPING/MSTPONG-Paketen. Dafür hängt sich DigiFunk an Senden/Empfangen der gerade offenen
  Verbindung (nur diese Instanz); `brandmeister/listen.py` und `client.py` bleiben unverändert.
  Tonaussetzer aus der Empfangsstatistik des Kerns (verdeckte je empfangene Sprachrahmen, letzte Minute).
- Doku: Pi-Test-Einträge 0.2.1.257–259 gekürzt – die DigiFunk-Liste war über 150 Zeilen
  (`tests/test_arbeitsweise_021167.py` schlug seit 0.2.1.259 an).
- Tests: `tests/test_digifunk_ampel_021260.py`.

## 0.2.1.259 – DigiFunk: Nachtbetrieb (Idee 8)

Wunsch 06.12.2026 („3 - 9 jetzt umsetzen“).

- Menü → Einstellungen → **„Nachtbetrieb“**: ein/aus, Beginn und Ende (Vorgabe 22:00–07:00,
  auch über Mitternacht), Lautstärke nachts höchstens 10/20/30/50 %, Display dimmen ein/aus.
- Neu `digifunk/night.py` (Qt-frei): Zu Beginn wird der Empfang auf die Nacht-Lautstärke
  begrenzt (nie lauter gemacht, STUMM bleibt), die Tag-Lautstärke gemerkt (auch über einen
  Neustart). Morgens kommt sie zurück – außer man hat nachts selbst verstellt. Meldung in der
  Hauptansicht. Geprüft wird alle 20 s.
- Display dimmen über `/sys/class/backlight/*/brightness` auf 20 % – **am Pi-Display nicht
  geprüft**. Fehlt die Helligkeitsregelung oder ist sie nicht beschreibbar, meldet DigiFunk den
  Grund und dimmt nicht. Beim Beenden wird das Display wieder hell.
- Tests: `tests/test_digifunk_nacht_021259.py`.

## 0.2.1.258 – DigiFunk: Klangregler für den Empfang (Idee 7)

Wunsch 06.12.2026 („3 - 9 jetzt umsetzen“).

- Menü → Audio: **„Tiefen“** und **„Höhen“**, je 0, +3, +6, −6, −3 dB (weiterschalten mit Drücken).
  Höhen anheben hilft der Verständlichkeit an kleinen Lautsprechern, Tiefen absenken nimmt Dröhnen.
- Zwei Kuhschwanzfilter (Biquad nach RBJ, Tiefen unter 300 Hz, Höhen über 2 kHz) bei 8 kHz,
  vor AGC und Lautstärke, mit Filtergedächtnis über die Blockgrenzen (`rx_output.ToneFilter`).
  Bei 0/0 bleibt der Ton unverändert. Nur die DigiFunk-Ausgabe; Desktop und Box unverändert.
- Gespeichert in `config/digifunk.local.json` (`rx_bass_db`, `rx_treble_db`), wirkt sofort.
- Tests: `tests/test_digifunk_klang_021258.py`.

## 0.2.1.257 – DigiFunk: Sperrliste (Idee 4)

Wunsch 06.12.2026 („3 - 9 jetzt umsetzen“).

- Neu `digifunk/blocklist.py`: gesperrte Rufzeichen und DMR-IDs in
  `config/digifunk_sperrliste.local.json`. Eingabe „DL1ABC“ oder „2621234“.
- Sendet eine gesperrte Station, ist ihr Ton **stumm**. Sie fehlt in „Zuletzt gehört“, im Logbuch
  (auch bei „QSO loggen“ und Rückruf) und in Aufnahmen. Die Hauptansicht zeigt nur „Gesperrte
  Station sendet – stumm“. Das gilt nur am Gerät; die TG bleibt belegt, man hört Stille.
- Neu `digifunk/rx_hub.py`: verteilt Durchgangsbeginn und Empfangston des Funkkerns an mehrere
  Beobachter (Aufzeichnung der Funkrunden, später Mitschnitte). Die Quell-ID kommt vor jedem
  Sprachrahmen; die Tonausgabe (`rx_output`) schreibt bei gesperrter Station nichts – auch nicht
  den Rest im Jitterpuffer nach dem Ende. Rufzeichen werden je ID nur einmal nachgeschlagen.
- Bedienung: Menü → Einstellungen → „Sperrliste: n Stationen“ (sperren, freigeben);
  Logbuch → markierte Station → „Sperren“.
- Tests: `tests/test_digifunk_sperrliste_021257.py`.

## 0.2.1.256 – DigiFunk: Knopf-Blöcke linksbündig, System nach Gruppen, Verlauf als Block

Rückmeldung zum Redesign 06.12.2026 (Pi-Foto: Hauptansicht unten abgeschnitten).

- **Linksbündig in Knopf-Blöcken:** Der Inhalt jeder Seite liegt in einem eigenen Bereich
  (`Page.body_widget`); Knöpfe darin stehen linksbündig – Symbol, dann Text, Symbole untereinander.
  Mittig bleiben Fußzeile, Menü unten, Hauptansicht, Ziffernfeld, Tastatur sowie kurze Knöpfe
  (−, +, Wochentage, TS2), FAV 1–4 und STUMM (`look.center_short_buttons`).
- **Ein/Aus mit Symbol:** Vor jedem Eintrag steht das Symbol seiner Funktion, der Schalter sitzt
  rechts im Knopf (vorher ersetzte er das Symbol).
- **System nach Gruppen:** „Gerät und Einstellungen“, „Updates“, „Start“ je in einer Zeile; darunter
  fest die Leiste DigiFunk neu starten · Programm beenden · Neustart · Herunterfahren (rot), immer
  sichtbar (`Page.add_bottom_bar`). Passt ohne Scrollen.
- **Hauptansicht:** „Zuletzt gehört“ als eigener, blaugrau abgesetzter Block mit Uhr-Symbol, nur
  noch **3 Stationen**, Alter rechtsbündig. Fehler behoben: Mit 5 Stationen und langer
  Empfangszeile brauchte die Ansicht 646 statt 600 px – PTT/STUMM waren abgeschnitten. Lange
  Empfangs- und Stationszeilen verbreitern das Fenster nicht mehr.
- Tests: `tests/test_digifunk_ordnung_021256.py` (u. a. passt in 600 px, auch mit DejaVu Sans).

## 0.2.1.255 – DigiFunk: Oberfläche aus einem Guss

Wunsch 06.12.2026 („freie Hand zur Umgestaltung aller Seiten“, Konzept „Oberfläche aus einem Guss“).

- Das Kachelmenü ist die Vorlage: Jede Seite trägt **Farbe und Symbol ihrer Kachel** in der
  Kopfzeile (Favoriten, Audio, Logbuch, Tasten, System, Einstellungen, Funkrunden, Pakete);
  Dialoge (Ziffernfeld, Auswahl, Texteingabe, Tastatur) eine neutrale Kopfzeile mit Symbol.
- Neu `digifunk/look.py`: gibt jedem Knopf beim Zeigen ein **kleines Symbol** (62 neue SVGs in
  `digifunk/icons/ui/`, im Stil der Kachel-Symbole) und eine Rolle – erkannt am Text über die
  i18n-Schlüssel, also deutsch und englisch. **Rot** = Gefahr (Herunterfahren, Neustart, Beenden,
  Löschen), **Blau** = Hauptaktion (Wählen, OK, Ja, QSO loggen, Speichern).
- **Ein/Aus als Schalter** (grün = ein) statt blauer Knopf; ein gewählter Listeneintrag ist jetzt
  gold hinterlegt (vorher hieß Blau mal „markiert“, mal „ein“). Goldener Fokusrahmen überall,
  auch auf den Menü-Kacheln.
- Hauptansicht: Statusleiste, FAV-Knöpfe mit Stern in Favoritenfarbe, Menüknopf in Kachelfarbe,
  PTT mit Mikrofon, Lautstärke −/+ als Symbole (Ansagename bleibt), „Zuletzt gehört“ als Karte.
- Hinweistexte größer (18 px), Rückfrage mit großem Text und Fragezeichen.
- Fehler behoben: Lautstärke-Regler der Hauptansicht zeigte „tärke 100 %“ – zu langer Text
  verliert jetzt vorne Wörter, der Wert bleibt sichtbar (`fit_text`); leere Paketliste bricht um.
- Neu `tools/digifunk_bildschirmfotos.py`: Bildschirmfotos aller Seiten (1024×600) ohne Pi.
- Tests: `tests/test_digifunk_look_021255.py`.

## 0.2.1.254 – DigiFunk: Gerätebetrieb ohne sichtbaren Desktop (Konzept E11, Teil 2) und Desktop-Symbol

Wunsch 06.12.2026 („A1, jetzt umsetzen und icon auf desktop legen“).

- Befund Pi: Die Pi-Sitzung startet `labwc -m`; Dateien im Benutzerordner ergänzen nur, Leiste und
  Desktop starten immer. Deshalb eine **eigene Sitzung „DigiFunk“** (Weg A1).
- Neu `digifunk/device_mode.py`: Sitzungsskript `/usr/local/bin/digifunk-session` (wie
  `/usr/bin/labwc-pi`, aber labwc bekommt einen eigenen Systemordner mit allen Dateien aus
  `/etc/xdg/labwc` außer `autostart`; gestartet werden nur `kanshi` und DigiFunk). Ist der
  Gerätebetrieb aus oder fehlt etwas, startet die Sitzung den normalen Pi-Desktop.
- Neu `packaging/digifunk_kiosk.sh`: startet DigiFunk; endet es (Tastengriff R1 + R6, Beenden,
  Absturz), startet der Pi-Desktop aus der Systemdatei – der Bildschirm bleibt nie leer.
  Protokoll `logs/digifunk-sitzung.log`.
- Neu `packaging/digifunk_geraetebetrieb.sh einrichten|entfernen|status`: einmalig mit sudo
  Sitzungsdatei, Sitzungsskript und Zeile `autologin-session` in `/etc/lightdm/lightdm.conf`
  (Sicherung `lightdm.conf.digifunk-vorher`); „entfernen“ stellt die vorige Sitzung wieder her.
- Menü → System: Schalter **„Gerätebetrieb (ohne Desktop)“** – nur eine Datei im Benutzerordner,
  ohne sudo, gilt ab dem nächsten Einschalten. Gerätebetrieb und Autostart schließen sich aus.
- **Desktop-Symbol** „DigiFunk“ auf dem Desktop und im Pi-Menü (Einrichtungsskript und
  `install_digifunk.sh`); Symbol `digifunk/icons/digifunk.svg`.
- Pi-Anleitung Abschnitt 17. Tests: `tests/test_digifunk_geraetebetrieb_021254.py` (mit
  nachgebildeter Sitzung).

## 0.2.1.253 – DigiFunk: Neustart und Herunterfahren prüfen das Ergebnis

Fehler Pi-Test 06.12.2026: Menü → System → „Neustart (Gerät)“ und „Herunterfahren“ meldeten
„wird ausgeführt“, es passierte aber nichts.

- Ursache: Die mitbenutzte Box-Fassung startet `sudo systemctl …` im Hintergrund und meldet sofort
  Erfolg. Verlangt `sudo` ein Kennwort, scheitert der Befehl unbemerkt.
- Neu `digifunk/power.py`: zuerst `systemctl reboot`/`poweroff` ohne sudo (DigiFunk läuft in der
  angemeldeten Desktop-Sitzung), danach `sudo -n` (fragt nie nach einem Kennwort). Jeder Versuch
  wird abgewartet und protokolliert; scheitern beide, zeigt DigiFunk den Grund. `carendmr/box/`
  unverändert.
- Pi-Anleitung Abschnitt 16 (Freigabe ohne Kennwort, falls nötig).
  Tests: `tests/test_digifunk_power_021253.py`.

## 0.2.1.252 – DigiFunk: Tastengriff „zum Desktop“ (Konzept E11, Teil 1)

Wunsch 06.12.2026 („Konzept E11 jetzt umsetzen“; Entscheidung Weg A, Tastengriff R1 + R6).

- **R1 + R6 zusammen 5 s halten** → Rückfrage „Zum Desktop wechseln? DigiFunk wird dazu beendet.“
  (Nein hat den Fokus, bestätigen mit dem Drehregler). Ja beendet ein laufendes Senden und schließt
  DigiFunk; dahinter liegt der Pi-Desktop. Der Griff wirkt überall, auch in Menü und Seiten (offene
  Fenster werden vorher geschlossen). An der Tastatur dasselbe mit **Strg+Alt+D**.
- `PanelLogic` (`digifunk/panel.py`): Solange beide Tasten gedrückt sind, lösen R1/R6 weder „kurz“
  noch „lang“ aus; PTT gilt weiter. Andere Tastenpaare bleiben unverändert.
- Teil 2 (Gerätebetrieb ohne sichtbaren Desktop) folgt nach einer Prüfung am Pi, siehe
  `docs/offene-punkte-digifunk.md`. Tests: `tests/test_digifunk_desktop_griff_021252.py`.

## 0.2.1.251 – DigiFunk: Kanalpakete und Gerätesicherung (USB, Heimnetz, Carens Box)

Wunsch 06.12.2026 (Ideenliste Nr. 1; „Funkrunden ja, Carens Box ja, beides – jetzt umsetzen“).

- Neu `digifunk/packages.py` (`PackageService`, Qt-frei): **Kanalpaket** = DMR-Favoriten, Hotlist
  (FAV 1–4) und Funkrunden unter einem Namen, ohne persönliche Daten; **Gerätesicherung** zusätzlich
  Station (ohne Passwort), `digifunk*.local.json` (Einstellungen, Tasten, Locator). Archiv im
  Datenordner unter `Pakete/`; vor jedem Laden automatisch „Vorher …“; beim Laden einer Sicherung
  bleibt das vorhandene Passwort, danach Neustart.
- Weitergeben/Holen über **USB-Stick** (eingehängt unter `/media`, Ordner `CarenDMR-Pakete`, beim
  Holen auch der Stick-Hauptordner) und einen **Heimnetz-Ordner** (vom System eingebunden, Pfad in
  `config/digifunk_pakete.local.json`). Ungültige oder zu große Dateien werden übergangen.
- **Carens Box:** Pakete tragen das Sicherungsformat der Box (`carendmr_box_backup: 1`) mit nur dem
  DMR-Teil – „Sicherung einspielen“ übernimmt Favoriten und Hotlist, FM/Station/Audio/Passwort
  bleiben. Gerätesicherungen lehnt die Box ab. `carendmr/box/` unverändert.
- Oberfläche: Favoriten → „Pakete …“ (neue Seite „Pakete und Sicherung“). FAV 1–4 auf der
  Favoriten-Seite in einer Reihe – die Seite passt jetzt auf 600 px (vorher 622 px).
- Pi-Anleitung Abschnitt 14. Tests: `tests/test_digifunk_pakete_021251.py`.

## 0.2.1.250 – DigiFunk: Verbindungsüberwachung

Wunsch 06.12.2026 („Verbindungsüberwachung jetzt umsetzen“; Befund aus der Analyse zu Ideenliste Nr. 5).

- **Bisher merkte DigiFunk einen Abriss der BrandMeister-Verbindung nicht** – ohne Zeitüberwachung
  blieb der Empfang still. Jetzt schaltet `DmrBackend` die Zeitüberwachung des Kerns ein (30 s ohne
  Antwort → „Fehler“, wie Carens Box).
- Neu `digifunk/connection.py` (`ConnectionWatch`, Qt-frei): meldet den Abriss einmal mit Grund
  (Internet, Server stumm/beendet, Anmeldung abgelehnt, Station unvollständig – Erkennung aus
  `box/connection_watch.py`, eigene Texte de/en) und verbindet im Hintergrund mit dem gewählten Kanal
  neu (5, 10, 20, 30, 60 s, dann jede Minute); „Wieder verbunden: …“.
- Hauptansicht: Meldung 20 s (bei Quittung „Sprache“ gesprochen), Statuszeile „Fehler · neuer
  Versuch in N s“ / „verbindet neu …“. `DigiFunkRadio.reconnect()`.
- Offene-Punkte-Datei wieder unter 150 Zeilen: Analyse der Ideen 3, 5, 13, 16, 19 ausführlich in
  `docs/DIGIFUNK_IDEEN_ANALYSE.md`, in der Liste je drei Zeilen.
- Tests: `tests/test_digifunk_verbindung_021250.py`.

## 0.2.1.249 – DigiFunk: mehr zur gehörten Station

Wunsch 06.12.2026 (Ideenliste Nr. 2: „anzeigen, und wenn QRZ-Daten hinterlegt werden müssen, nur das
anzeigen, was Sinn macht, ggf. Hinweis einblenden“).

- Hauptansicht: zweite Zeile unter dem Empfang – **„✓ gearbeitet <Datum>“** / „noch nicht gearbeitet“
  (Logbuch, per DMR-ID oder Rufzeichen) und **Entfernung/Richtung** („480 km S (196°)“).
- Entfernung/Richtung nur mit **QRZ.com-Abfrage** (Benutzer/Passwort, `config/qrz.local.json` wie der
  Desktop) und **eigenem Standort** (Locator in `config/digifunk_station.local.json`, sonst Koordinaten
  der Station). Fehlt das, steht dort ein kurzer Hinweis; liefert QRZ.com keinen Standort, entfällt
  die Angabe ohne Hinweis.
- Logbuch → Logbuch-Einstellungen: „QRZ-Abfrage einrichten“ (Passwort verdeckt, nie angezeigt) und
  „Eigener Locator“; Seite zweispaltig.
- QRZ-Abfragen im Hintergrund, je Rufzeichen gemerkt; ohne Netz erst nach 5 Minuten erneut. Nur-IDs
  werden nicht abgefragt. Beim Senden keine Zeile.
- Neu `digifunk/station_info.py` (Qt-frei); `Heard` trägt die DMR-ID.
- Tests: `tests/test_digifunk_stationsinfo_021249.py`.

## 0.2.1.248 – DigiFunk: Funkrunden als Kachel und aufzeichnen, Sprache unter Einstellungen

Wunsch 06.12.2026 („Funkrunde als Kachel und Sprache unter Einstellungen“, „entfernen, noch
Funkrunden optional aufzeichnen, jetzt umsetzen“).

- **Menü:** Kachel **„Funkrunden“** statt „Sprache“ (Symbol `icons/rounds.svg`, eigenes PNG möglich).
  Der Fußknopf „Funkrunden …“ auf der Seite Favoriten ist entfernt.
- **Einstellungen:** oberster Knopf **„Sprache: Deutsch → Language: English“**; die Seite wechselt
  die Texte sofort.
- **Funkrunden optional aufzeichnen:** „Aufzeichnen: aus / 30 / 60 / 90 / 120 Min.“ je Runde.
  Ab Beginn wird aufgenommen – Empfang nur von der TG der Runde, eigene Durchgänge nur, solange
  DigiFunk auf dieser TG steht. WAV 8 kHz mono, fortlaufend geschrieben (nicht im Speicher), lange
  Pausen auf 1 s gekürzt, ohne Ton keine Datei. Ablage `Mitschnitte/Funkrunde_<Datum>_<Uhrzeit>_<Name>.wav`.
- Hauptansicht zeigt „● Aufnahme, noch N Min.“; die Taste **„Aufnahme“** beendet eine laufende
  Aufnahme vorzeitig (sonst wie bisher „kommt später“); Programmende schließt die Datei ab.
- Abgriff über die freien Beobachter des Funkkerns (`set_decoded_pcm_callback`,
  `set_tx_pcm_observer`) in `digifunk/radio.py` (`make_recorder`); neu `digifunk/round_recorder.py`.
  Desktop und Box unverändert.
- Funkrunde bearbeiten: „Speichern“ steht jetzt unten neben „Zurück“.
- Tests: `tests/test_digifunk_rundenaufnahme_021248.py`, angepasst `test_digifunk_kacheln_021241.py`,
  `test_digifunk_funkrunden_021247.py`.

## 0.2.1.247 – DigiFunk: Timer für Funkrunden

Wunsch 06.12.2026 („Sprachbefehl Rückruf und timer jetzt umsetzen“).

- **Favoriten → „Funkrunden …“**: Runden anlegen, ändern, löschen – Name, Talkgroup, Zeitschlitz,
  Wochentage, Uhrzeit, Erinnerung (aus/5/10/15/30 Min. vorher), „auf TG umschalten“ ein/aus, aktiv.
  Die Seite zeigt die nächste Runde.
- **Erinnerung** und **Umschalten zur Uhrzeit** in der Hauptansicht (Meldung 20 s, bei Rückmeldung
  „Sprache“ auch gesprochen). **Nie automatisch senden.** Während einer Sendung wird nicht
  umgeschaltet; bis 10 Minuten nach Beginn wird nachgeholt. Jedes Ereignis nur einmal.
- Umschalten wie beim Rückruf mit Rückweg: „zurück“ führt zum vorigen Kanal, die Runde wird nicht
  als „letzter Kanal“ gespeichert.
- Qt-frei in `digifunk/rounds.py` (`RoundsStore`, `RoundScheduler`), gespeichert in
  `config/digifunk_runden.local.json` (kaputte Einträge werden übersprungen).
- Tests: `tests/test_digifunk_funkrunden_021247.py`.

## 0.2.1.246 – DigiFunk: Rückruf per Sprache

Wunsch 06.12.2026 („Sprachbefehl Rückruf … jetzt umsetzen“).

- **„Hey Digi, ruf Delta Oscar vier Alpha Delta Kilo“** – Rufzeichen nach ICAO-Alphabet, Ziffern
  einzeln; die Auswertung versteht auch die deutsche Tafel („Dora Otto …“) und einzelne Buchstaben.
  **„… ruf zwei sechs zwei eins zwei drei vier“** ruft eine DMR-ID (ab 6 Ziffern). Rufzeichen über die
  Kontaktdaten; bei mehreren IDs die zuletzt gehörte, sonst die erste (`digifunk/spelling.py`).
- **„Hey Digi, Rückruf“** / „ruf zurück“: zuletzt gehörte Station privat; **„Hey Digi, zurück“**:
  zum Kanal vor dem Rückruf. Ohne Rückfrage, gesendet wird erst mit PTT; Quittung mit Rückweg.
- Ein „ruf …“ ohne gültige Station wird nie als Talkgroup gedeutet.
- **Sprachausgabe buchstabiert Rufzeichen** („Delta Oscar 4 Alpha Delta Kilo“), auch bei „Wer war das?“.
- Wortschatz der Erkennung: nur ICAO dazu (deutsche Tafel bewusst nicht – Verwechslungsgefahr).
- Tests: `tests/test_digifunk_sprachrueckruf_021246.py`.

## 0.2.1.245 – DigiFunk: Rückruf – Privatruf oder ihre TG, Station wählen oder eingeben

Wunsch 06.12.2026 (Punkt 4, „wobei die Station ausgewählt oder konkret eingegeben werden kann“).

- **Logbuch-Seite:** markierte Station **„Privat anrufen“** (Privatruf an ihre DMR-ID, mit Rückfrage
  und Hinweis, dass erst mit PTT gesendet wird) oder **„Auf ihre TG …“** (TG, auf der sie zuletzt
  gehört wurde). **„Station eingeben …“**: Rufzeichen oder DMR-ID über die Bildschirmtastatur;
  ein Rufzeichen wird über die RadioID-Kontaktdaten aufgelöst, bei mehreren DMR-IDs folgt eine
  Auswahl; eine unbekannte DMR-ID ist trotzdem rufbar (`digifunk/callback.py`, liest nur).
- **Rückweg:** Ein Rückruf merkt sich den Kanal davor (`DigiFunkRadio.return_channel`); die Taste
  „zurück“ (L1 lang, Esc) führt in der Hauptansicht dorthin. Ein Rückruf wird nicht als „letzter
  Kanal“ für den Neustart gespeichert. Hauptansicht: „☎ DO4ADK“, „ID … · TS2 · privat · zurück: 262 …“.
- Neue frei belegbare Funktion **„Rückruf (privat)“**: zuletzt gehörte Station nach Rückfrage privat rufen.
- Logbuch-Knöpfe zweispaltig (passt auf 1024×600), Drehregler wandert von oben nach unten.
- Tests: `tests/test_digifunk_rueckruf_021245.py`.

## 0.2.1.244 – DigiFunk: kurze Durchgänge ausblenden

Wunsch 06.12.2026 (Punkt 3 aus „1–3“).

- Durchgänge unter 1 s (nur angetastet, „Kerchunks“) erscheinen nicht mehr unter „Zuletzt gehört“
  und nicht bei „Wer war das?“. Damit die Liste voll bleibt, werden mehr Einträge geholt
  (`DigiFunkRadio.recent`, `Heard.duration`).
- **Logbuch:** Stationen, von denen nur kurze Durchgänge kamen, fehlen in der Liste und bei
  „QSO loggen“ per Taste/Sprache; schon gearbeitete Stationen bleiben sichtbar.
- **Einstellungen → „Kurze Durchgänge ausblenden“:** unter 1 s (Vorgabe), 2 s, 3 s, aus
  (`min_call_seconds`). Gespeichert wird weiterhin alles; der Desktop zeigt unverändert jeden Empfang.
- Tests: `tests/test_digifunk_kurz_021244.py`.

## 0.2.1.243 – DigiFunk: Vorwarnung vor dem Sendezeitende

Wunsch 06.12.2026 (Punkt 2 aus „1–3“).

- Kurz vor dem Sendezeitlimit des Funkkerns (Audio-Einstellung, 0–300 s, Vorgabe 300 s) spielt
  DigiFunk einmal je Durchgang einen leisen Doppelton (1 kHz) und zeigt im Sendefeld die Restzeit
  („▲ sendet · noch 8 s“). Neu: `digifunk/tx_warning.py` (Qt-frei).
- **Einstellungen → „Vorwarnung vor Sendezeitende“:** 10 s (Vorgabe), 20, 30, aus, 5 s; darunter das
  aktuelle Limit bzw. „unbegrenzt – keine Vorwarnung“. Gespeichert als `tx_warning_seconds`.
- Der Ton läuft wie die Quittung über den offenen Ausgang oder direkt auf den Lautsprecher; ein Fehler
  beim Ton stört das Senden nie. Das Mikrofon kann den kurzen Ton mit aufnehmen.
- Tests: `tests/test_digifunk_sendezeit_021243.py`.

## 0.2.1.242 – DigiFunk: „QSO loggen“ per Taste und Sprachbefehl

Wunsch 06.12.2026 (Punkt 1 aus „1–3“).

- Neue frei belegbare Funktion **„QSO loggen“** (`Action.LOG_QSO`, Menü → Tasten): loggt die zuletzt
  gehörte Station nach Rückfrage („Zuletzt gehört: DO4ADK. QSO jetzt loggen?“) – ADIF-Datei, UDP,
  QRZ.com wie auf der Logbuch-Seite (`DigiLogbook.log_last`).
- **Sprachbefehl „Hey Digi, QSO loggen“** (auch „… loggen“, „… Logbuch“), ohne Rückfrage, mit Quittung.
  Schutz gegen Fehlauslöser: dieselbe Station wird innerhalb von 5 Minuten nicht zweimal geloggt.
- Das Ergebnis der QRZ-Übertragung erscheint auch in der Hauptansicht.
- **Bildschirmtastatur** im Eingabedialog des Logbuchs (UDP-Empfänger, QRZ-Schlüssel) – keine USB-Tastatur nötig.
- Tests: `tests/test_digifunk_qso_taste_021242.py`.

## 0.2.1.241 – DigiFunk: Hauptmenü als Kacheln mit Symbolen

Wunsch 06.12.2026 (Vorbild-Foto eines Marinefunkgeräts; „Weg 2, Belegung passt“).

- **Menü** (`window.MenuDialog`): Kopfzeile „MENÜ“ mit Status rechts (● verbunden · TG 262 · VOL 80,
  Farbe nach Zustand), darunter **4×2 Kacheln** mit Symbol und Text: Favoriten, Audio, Logbuch,
  Tasten, System, Einstellungen, Kontakte, Sprache. Jede Kachel hat einen eigenen Farbverlauf,
  die markierte leuchtet (hellblauer Rahmen). Unten die ausführliche Beschreibung der markierten
  Kachel (z. B. „Kontakte aktualisieren (270.123 · 04.12.2026)“), „Programm beenden“, „Schließen“.
  Im Vollbild öffnet das Menü ebenfalls im Vollbild.
- **Bedienung:** Drehregler/Pfeil links-rechts wandern Kachel für Kachel, Pfeil hoch/runter
  springt eine Reihe, Drücken/Enter/Touch öffnet. Name für Ansage = ausführliche Beschreibung.
- **Neu im Menü:** Kachel „Einstellungen“ öffnet die Einstellungen direkt (weiter auch über
  System). „Sprache“ bleibt im Menü und zeigt es sofort in der neuen Sprache.
- **Symbole:** einfache eigene SVGs in `carendmr/digifunk/icons/`. Eine Datei `<name>.png` daneben
  ersetzt das Symbol (für schönere Bilder später). Fehlt ein Symbol, bleibt die Kachel mit Text.
- Tests: `tests/test_digifunk_kacheln_021241.py`; Menütests auf Kacheln angepasst.

## 0.2.1.240 – DigiFunk: Logbuch – QSO loggen als ADIF-Datei, per UDP und an QRZ.com

Wunsch 06.12.2026 (Ideensammlung, „ADIF und QRZ für DigiFunk – jetzt umsetzen“).

- **Menü → Logbuch** (neue Seite, `digifunk/logbook.py` Qt-frei, `pages.LogbookPage`): zuletzt
  gehörte Stationen (je Station eine Zeile mit TG, Alter, „QSO 06.12. 14:03“, „QRZ ✓“).
  **„QSO loggen“** (mit Rückfrage) markiert die Station als gearbeitet (gleiche Historie wie der
  Desktop) und gibt das QSO an jedes eingeschaltete Ziel:
  - **ADIF-Datei** `data/digifunk_qsos.adi` – immer, zum Einlesen in jedes Logbuchprogramm;
  - **ADIF per UDP** (WSJT-X-Format, wie im Desktop, `adif_udp.py`) – sofort;
  - **QRZ.com Logbook** (`qrz/logbook.py`) – im Hintergrund, LOGID wird gespeichert, kein Doppel-Upload.
  **„An QRZ.com senden“** holt einen fehlgeschlagenen oder späteren Upload nach.
- Geloggt wird nur mit Rufzeichen (Stationen, die nur als DMR-ID bekannt sind, nicht) und mit
  eigenem Rufzeichen aus der Station.
- **Logbuch → Logbuch-Einstellungen:** ADIF-UDP ein/aus, UDP-Empfänger (Adresse:Port), QRZ.com
  ein/aus, QRZ-Schlüssel eingeben (verdeckt, neuer Dialog `dialogs.TextDialog`, braucht Tastatur).
  Gespeichert in denselben Dateien wie beim Desktop (`config/adif_udp.local.json`,
  `config/qrz_logbook.local.json`); der Schlüssel erscheint nie in Anzeige oder Protokoll.
- Desktop-Code unverändert (nur benutzt), Box unverändert.
- Tests: `tests/test_digifunk_logbuch_021240.py`.

## 0.2.1.239 – DigiFunk: „Hey Digi“ auch beim Empfang (Echo-Unterdrückung, Absenken), Ton bei „Ich höre“

Wunsch 06.12.2026 („wie im Auto“, Punkt 3 geprüft, „Weg so bauen, kurzer Ton bei Ich höre“).

- **Echo-Unterdrückung** (`digifunk/echo.py`, neu): Was DigiFunk abspielt (Empfang, Quittung,
  Ton), geht als Bezug an die WebRTC-Audioverarbeitung (AEC3 aus dem Paket `livekit`,
  Apache-2.0) und wird aus dem Mikrofon herausgerechnet. `livekit` ist optional
  (`install_digifunk.sh --sprache` installiert es); ohne pausiert das Weckwort beim Empfang wie bisher.
- **Absenken** (`rx_output.duck`): Bleibt nach der Echo-Unterdrückung eigene Sprache übrig,
  wird der Empfang sofort auf 15 % abgesenkt (weich), solange man spricht, der Befehl
  aufgenommen oder die Quittung gesprochen wird. Die Quittung selbst bleibt laut.
- **Weckwort und Befehle auch beim Empfang:** Erkannt wird der bereinigte und – falls der
  nichts ergibt – der rohe Satz. Beim Empfang muss die Befehlserkennung „hey digi“
  hören (`voice.has_wake_phrase`); sonst bleibt DigiFunk still. Ging der Befehl im Funk
  unter, reicht „hey digi“ für „Ich höre …“, der Befehl kommt dann bei leisem Empfang.
- **Kurzer Ton bei „Ich höre …“** (0,12 s, 880 Hz), auch vor der Sprechtaste.
- Quittung per Sprache jetzt auch während eines Empfangs.
- Einstellungen: **„Beim Empfang zuhören: ein/aus“** (Vorgabe ein, `voice_echo`); der Zustand
  zeigt „Echo-Unterdrückung bereit/fehlt“. Sprachtest meldet die Echo-Unterdrückung.
- Probe (Testsätze, nachgebildeter Raumhall, laufender Funk, nicht am Pi): 6 von 6 Befehlen
  erkannt; von 6 Gegenproben schaltete keine etwas um (zwei gaben nur den Ton).
- Tests: `tests/test_digifunk_echo_empfang_021239.py`.
- **Pi-Test 06.12.2026:** auf TG 91 im Vielbetrieb gelingen etwa 95 % der Versuche – Nutzer sehr zufrieden.

## 0.2.1.238 – DigiFunk – Quittung hörbar, Weckwort großzügiger

- DigiFunk: **Quittung per Sprache hörbar** (Pi-Test 06.12.2026: „Quittung nicht gesprochen:
  Device unavailable“). Der Empfang hält die USB-Soundkarte während der ganzen Verbindung offen;
  ein zweiter Wiedergabestrom bekam sie nicht. Neu: `DigiFunkPcmOutput.announce` mischt die
  Ansage in den offenen Empfangs-Ausgang – in Geräterate, an AGC und Stumm vorbei, mit der
  eingestellten Lautstärke (mindestens 30 %). Ohne Verbindung spielt die Quittung wie bisher direkt.
- **Weckwort großzügiger** (Sprachtest 0.2.1.237: verpasst „hey idee …“, „hey g“, „herr d“, „a d“):
  „hey/hei/hi/he/herr“ + d-, g- oder i-Anlaut oder kurzes Wort; kurze Silben („a d“, „d“) nur als
  „Hey Digi“ allein. „Ich höre …“ nur noch, wenn die Befehlserkennung wirklich „digi“ hört
  (sonst würde jedes Geräusch es auslösen). Weiterhin: ausgeführt wird nur ein erkannter Befehl.
- Probe: alle Schreibweisen von „Hey Digi“ aus beiden Pi-Sprachtests sind Kandidaten; keiner der
  gehörten Pi-Sätze ohne Weckwort und keine Gegenprobe.
- Tests: `tests/test_digifunk_quittung_weckwort_021238.py`.

## 0.2.1.237 – DigiFunk – Weckwort am Pi

- DigiFunk: **Weckwort „Hey Digi“ am Pi erkannt** (Fehler aus dem Sprachtest 06.12.2026).
  Mit dem Elektret-Mikrofon schrieb Vosk „Hey Digi“ nie als „heidi“, sondern als „hey d“,
  „hey d g“, „hey die g“, „hey digital“, „hey digi“ (unsicher) oder „handy“ – 0 von ~10 erkannt.
- Neu: Jeder Satz mit „hey/hei/hi“ + d-Laut oder „handy“/„heidi“ ist ein **Weckwort-Kandidat**
  (nicht: „hey du …“, „hey, die Diagnose …“). Bestätigt wird erst durch die Befehlserkennung
  mit festem Wortschatz: nur ein gültiger Befehl wird ausgeführt; nur „Hey Digi“ → „Ich höre …“;
  alles andere wird still verworfen. Nach „Ich höre …“ ohne verstandenen Befehl erscheint keine
  Meldung mehr (die Sprechtaste meldet weiter „Nicht verstanden.“).
- Sicherheit: „A G C“/„Automatik“ schaltet nur noch mit „ein“ oder „aus“ (kein Umschalten
  durch einen Fehlauslöser).
- Probe: alle Pi-Schreibweisen aus dem Sprachtest werden Kandidaten, keiner der gehörten
  Pi-Sätze ohne Weckwort und keine der 10 Gegenproben; Testsätze weiter 9/9 richtig.
- Sprachtest zeigt „Weckwort: Kandidat – Bestätigung folgt“ und meldet stilles Verwerfen.
- Tests: `tests/test_digifunk_weckwort_021237.py`.

## 0.2.1.236 – DigiFunk – Sprachtest

- DigiFunk: neuer **Sprachtest** `python main.py --digifunk-sprachtest` (Wunsch 06.12.2026,
  Pi-Test: in DigiFunk tat sich beim Sprachassistenten nichts). Prüft genau den Weg von
  DigiFunk ohne zu funken: Mikrofon der Audio-Seite mit Mikrofon-Pegel, Vosk, Weckwort.
  Zeigt laufend den Mikrofon-Pegel, jeden gehörten Satz mit Sicherheit je Wort und
  „Weckwort: JA/nein“, nach dem Weckwort den erkannten Befehl und die Quittung, die DigiFunk
  zeigen würde (ausgeführt wird nichts). Startet nicht, solange DigiFunk läuft.
- Hinweis im Test: „Hey Digi“ erscheint als „heidi“ (so schreibt Vosk es ohne festen
  Wortschatz). `--box-voice-test` kennt „Hey Digi“ nicht und macht daraus „t g“.
- Protokoll `logs/digifunk.log`: „Sprachassistent bereit“, „Weckwort: hört zu“ bzw.
  „pausiert (Empfang, Senden, Quittung oder Mikrofon-Test)“. Gehörte Sätze ohne Weckwort
  nur auf DEBUG, nicht im Protokoll.
- Neu: `carendmr/digifunk/voice_test.py`; `VoiceAssistant.on_sentence` und `level_peak`.
- Tests: `tests/test_digifunk_sprachtest_021236.py`.

## 0.2.1.235 – DigiFunk – Sprachassistent „Hey Digi“

- DigiFunk: **Sprachassistent „Hey Digi“** (Wunsch 06.12.2026, Konzept B9). Neu unter
  Menü → System → **Einstellungen**: Sprachassistent ein/aus (Vorgabe aus), Weckwort
  „Hey Digi“ ein/aus, Quittung Anzeige / Sprache / beides (`config/digifunk.local.json`).
- Weckwort: Vosk hört ohne festen Wortschatz mit und sucht „heidi“ (so schreibt Vosk
  „Hey Digi“); erst der Befehl wird mit festem Wortschatz erkannt. Probe mit gesprochenen
  Testsätzen: 9/9 Weckwort-Sätze erkannt, 0/10 Gegenproben ausgelöst (mit festem Wortschatz
  hatte fast jeder Satz ausgelöst). Nur „Hey Digi“ → „Ich höre …“ und Befehl nachsprechen.
- Neue belegbare Funktion **„Sprachbefehl“** (Sprechtaste, Tastatur V): aufnehmen bis zur
  Sprechpause (höchstens 5 s).
- Befehle: Talkgroup/T G + Ziffern, Papagei, Favoritenname, Favorit eins–vier (FAV 1–4),
  Lautstärke in Prozent (bis zehn zählt zehnfach), lauter/leiser, stumm/Ton an,
  A G C bzw. Automatik ein/aus, wer war das, wo bin ich, Hilfe, abbrechen.
  Auswertung der Box (`carendmr/box/voice/`) wird nur benutzt.
- Nie zuhören während Empfang, Senden (PTT schließt das Mikrofon sofort), gesprochener
  Quittung oder Mikrofon-Test; keine gesprochene Quittung in einen laufenden Empfang.
- Neu: `carendmr/digifunk/voice.py` (Befehle, Quittung), `voice_listener.py` (Zuhören,
  Piper-Quittung), `AudioControls.stream_microphone`/`speaker_index`, `SettingsPage`.
- `packaging/install_digifunk.sh --sprache`: Vosk, piper-tts, Sprachmodell und Piper-Stimme
  nach `voices/`; apt zusätzlich curl, unzip, espeak-ng. Anleitung: `docs/DIGIFUNK_PI_EINRICHTUNG.md`,
  Abschnitt 10.
- Tests: `tests/test_digifunk_sprachassistent_021235.py`.

## 0.2.1.234 – DigiFunk – AGC passend zur Lautstärke

- **AGC passt jetzt zur Lautstärke (Wunsch 06.12.):** Mit AGC an war DigiFunk viel lauter als ohne. Grund: DigiFunk nutzte die Tonausgabe des Desktop-Programms, deren AGC jede Station auf ~6500 RMS (−14 dBFS) hebt; die Lautstärke kam noch obendrauf. Neu ist eine eigene Empfangsausgabe nur für DigiFunk (`carendmr/digifunk/rx_output.py`): Die AGC gleicht leise und laute Stationen auf einen normalen Sprecherpegel an (Stellschraube `AGC_REFERENCE_RMS`, Startwert 2250 RMS ≈ −23 dBFS, wie die Box bei Faktor 1,0), danach wirkt die Lautstärke wie bei AGC aus.
- **Weicher Begrenzer** statt hartem Abschneiden, wie bei der Box (0.2.1.200).
- Desktop-Programm und Box unverändert. Tests `tests/test_digifunk_agc_pegel_021234.py`.

## 0.2.1.233 – DigiFunk – Drehregler lang = Hauptansicht, Doppelklick = eine Ebene

- **Drehregler lang drücken = ganz zurück in die Hauptansicht (Wunsch 06.12.):** Aus jeder Tiefe (Menü, Seite, Auswahlliste, Rückfrage) schließt lang drücken alles; das Menü öffnet sich danach nicht wieder. Das gilt auch im Ändern-Modus eines Schiebereglers (grüner Rand); der eingestellte Wert bleibt gespeichert.
- **Doppelklick** geht weiter genau eine Ebene zurück (im Schieberegler: erst den Ändern-Modus verlassen). Eine Taste mit der Funktion „zurück“ geht ebenfalls eine Ebene zurück. In der Hauptansicht öffnet lang drücken weiterhin das Menü.
- Konzept (`docs/DIGIFUNK_KONZEPT.md`) angepasst. Box unverändert. Tests `tests/test_digifunk_lang_heim_021233.py`, darunter ein echt geschachtelter Ablauf Menü → Tasten belegen → Auswahlliste → lang.

## 0.2.1.232 – DigiFunk – AGC und Lautstärke überstehen den Neustart

- **Fehler behoben: DigiFunk vergaß die automatische Lautstärke (AGC) nach „DigiFunk neu starten“** (Pi-Test 06.12.). Der Wert wurde zwar in `config/audio_send.local.json` gespeichert, beim Start aber nicht angewendet; der Funkkern startet mit AGC aus. DigiFunk setzt jetzt beim Start AGC und Empfangslautstärke aus der gespeicherten Datei, wie die Box es in `box/keypad/runner.py` tut (neu: `apply_saved_audio` in `carendmr/digifunk/radio.py`). Ohne gespeicherte Datei bleibt alles bei der Vorgabe.
- Box unverändert. Tests `tests/test_digifunk_agc_neustart_021232.py`.

## 0.2.1.231 – Offene Punkte: CarenDMR und DigiFunk getrennt, aufgeräumt

- **Offene Punkte getrennt und aufgeräumt (Nutzer 06.12.):** `docs/offene-punkte.md` enthält nur noch CarenDMR (Box für Caren, Desktop, FM), die neue `docs/offene-punkte-digifunk.md` nur DigiFunk. In beiden steht nur Offenes.
- **Pi-Tests der Box bis 0.2.1.213 geschlossen** (u. a. 143, 148–150, 158, 187–203, 210, 212, 213, Testreihe 03.12.): Die Box ist gerade nicht aufgebaut; Fehler werden beim nächsten Einsatz neu eingetragen.
- Gestrichen, weil erledigt oder überholt: abgehakte und „Pi-Test ok“-Punkte, Mikrofongehäuse INMP441, Wunsch „Display + Drehgeber für Sehende“, Ideen „Option Raspberry Pi 5“ und „Vision Box für Blinde und Sehende“ (alles jetzt DigiFunk).
- Entscheidungen nach `docs/DECISIONS.md`: ADR-0021 (DigiFunk im selben Repository auf `main`, kein eigener Zweig), ADR-0022 (Box ohne Monitor), ADR-0023 (FM-Name CarenFM für alle Varianten). `CLAUDE.md` nennt beide Listen.
- Keine Programmänderung. Tests `tests/test_offene_punkte_021160.py`, `tests/test_arbeitsweise_021167.py`, `tests/test_box_zielgeraet_021161.py`, `tests/test_mikrofon_gehaeuse_021163.py` angepasst.

## 0.2.1.230 – DigiFunk – Systeminfo als eigene Seite

- **Systeminfo als eigene Seite (Konzept E12, Wunsch 06.12.):** Menü → System zeigt oben keine Zahlen mehr, sondern als ersten Knopf „Systeminfo“. Die Seite zeigt Version, Gerätename, IP-Adresse, WLAN mit Signalstärke, freien Arbeitsspeicher, freien Platz auf der Speicherkarte, CPU-Temperatur, Laufzeit von Gerät und DigiFunk, Pi-Modell, Betriebssystem, Python- und Qt-Version, Datenordner und Protokoll. Sie frischt sich alle 2 s auf (WLAN alle 10 s). „Zurück“ führt auf die Seite System.
- Nicht lesbare Angaben (z. B. am PC) stehen als „unbekannt“ da. WLAN kommt von NetworkManager (`nmcli`), sonst `iwgetid`.
- Neu: `carendmr/digifunk/system_info.py` (Qt-frei). Box unverändert. Tests `tests/test_digifunk_systeminfo_021230.py`.

## 0.2.1.229 – DigiFunk – Schieberegler für Lautstärke und Mikrofon

- **Schieberegler für Pegel (Wunsch 06.12.):** Lautstärke und Mikrofon-Verstärkung sind auf der Audio-Seite zusätzlich zu − und + ein Schieberegler auf dem blauen Balken, mit weißem Griff an der Wertstelle. Touch: antippen oder ziehen. Tastatur: Pfeil links/rechts.
- **Drehregler:** Balken markieren (gelber Rand) → Drücken = Wert ändern (grüner Rand, Drehen stellt in Schritten wie −/+) → Drücken = fertig. Doppelklick oder lang verlässt erst den Ändern-Modus, beim nächsten Mal geht es wie gewohnt zurück.
- **Hauptansicht:** Der Lautstärke-Balken lässt sich ebenfalls per Touch ziehen. Dasselbe Bedienelement (`LevelSlider`) gilt künftig überall, wo ein Pegel eingestellt wird.
- Mikrofon-Verstärkung −20 bis +24 dB in 2-dB-Schritten (Grenzen des Sendedienstes). Box unverändert. Tests `tests/test_digifunk_schieberegler_021229.py`.

## 0.2.1.228 – DigiFunk – „Tasten belegen“ neu, „FAV“ statt „Hotlist“

- **„Tasten belegen“ neu aufgebaut (Wunsch 06.12.):** Die Liste geht über die volle Breite, je Taste eine Zeile: „R1“ | „kurz: FAV 1“ | „lang: –“. Nichts wird mehr abgeschnitten. „Drehrichtung: normal/umgekehrt“ und „Werkseinstellung“ sind klein unten neben „Zurück“.
- **Tastennamen L1–L2 und R1–R6** (Nutzer 06.12.) auch im Lernmodus, in Meldungen und im Prüfwerkzeug `--digifunk-gpio-test` („Platz 4 · R4 · GPIO10“). Mikrofon UP/DOWN bleiben ausgeschrieben.
- **„Hotlist“ heißt jetzt „FAV“** (Wunsch 06.12.): Knöpfe „FAV 1–4“ auf der Seite Favoriten, Funktionen „FAV 1–4“ in „Tasten belegen“, Meldung „… liegt auf FAV 1.“ Die gespeicherten Belegungen bleiben gültig.
- Box unverändert. Tests `tests/test_digifunk_tasten_fav_021228.py`.

## 0.2.1.227 – DigiFunk – Menü in der Drehliste, Zurück immer eine Ebene

- **Menü in der Drehliste (Wunsch 06.12.):** In der Hauptansicht läuft der Drehregler im Kreis durch „Menü“ und alle Favoriten (Menü → 91 → 9990 → 262 → 2623 → Menü …). Ist „Menü“ markiert, steht „▶ Menü – Drehregler drücken öffnet“ unten und der Menü-Knopf ist gelb umrandet; Drücken öffnet das Menü. Auf einem Favoriten verbindet Drücken wie bisher. Lang oder doppelt drücken öffnet das Menü weiterhin immer.
- **Fehler behoben: „Zurück“ springt aus Menüseiten in die Hauptansicht.** Zurück geht jetzt immer genau eine Ebene zurück: aus einer Seite (Knopf „Zurück“, Esc, Drehregler doppelt/lang, Taste „zurück“) ins Menü, der Fokus steht auf dem Eintrag der Seite. Schließt eine Seite selbst ab (z. B. „Wählen“ bei den Favoriten), geht es in die Hauptansicht.
- Box unverändert. Tests `tests/test_digifunk_menu_drehen_021227.py`, `tests/test_digifunk_zurueck_021227.py`.

## 0.2.1.226 – DigiFunk – Drehregler im Menü, Blättern mit Bestätigen, nur einmal starten

- **Fehler behoben:** War das Menü mit dem Drehregler geöffnet, reagierte der Drehregler darin nicht mehr, nur noch der Touchscreen ging (Pi-Test 06.12.). Der Grund: Das Bedienfeld wurde von einem Zeitgeber abgeholt, der während eines offenen Menüs stillstand. Die Ereignisse laufen jetzt über die Ereignisschleife. Ein Test öffnet dafür ein echtes Menü.
- **Hauptansicht:** Drehen **markiert** einen Favoriten („▶ 262 Deutschland – Drehregler drücken verbindet“), erst **Drücken verbindet**. Ohne Drücken verfällt die Markierung nach 5 s. Ohne Markierung öffnet Drücken das Menü, lang drücken öffnet es immer (Wunsch des Nutzers).
- **Zurück mit dem Drehregler:** **Doppelklick** oder lang drücken geht eine Ebene zurück. Ein einfacher Klick wird dafür 0,3 s später ausgeführt, weil auf einen zweiten gewartet wird.
- **DigiFunk startet nur einmal** (Sperrdatei `logs/digifunk.lock`). Ein zweiter Start meldet „DigiFunk läuft schon (Prozess …)“ und beendet sich. Vorher liefen per SSH und Autostart zwei Instanzen gleichzeitig, mit belegter Soundkarte und doppelter Anmeldung. Auch `--digifunk-gpio-test` verweigert, solange DigiFunk läuft. Neustart aus dem Menü und nach Updates funktioniert weiter.
- Box unverändert. Tests in `tests/test_digifunk_panel_021225.py` ergänzt.

## 0.2.1.225 – DigiFunk – Bedienfeld am GPIO (Tischaufbau)

- **Neu: `carendmr/digifunk/panel.py`**: 8 Tasten, Drück-Drehregler, PTT oben, Mikrofon-PTT, Mikrofon UP/DOWN und die LEDs grün/rot am GPIO des Pi 5. Die Pins entsprechen dem Konzept F2. Die Tasten laufen über die `GpioButtonSource` der Box, die nur benutzt und nicht geändert wird. Ohne Pi oder ohne gpiozero läuft DigiFunk wie bisher ohne Bedienfeld.
- **Tasten** kurz/lang (ab 0,7 s, wie an der Box, lang schon beim Halten) lösen die Funktionen aus „Tasten belegen“ aus. **Mikrofon UP/DOWN** sind jetzt auch frei belegbar (Vorgabe: nächster/voriger Favorit).
- **Drehregler:** In der Hauptansicht blättert Drehen durch die Favoriten, Drücken (kurz oder lang) öffnet das Menü. In Menü und Seiten wandert Drehen wie Pfeil hoch/runter, kurz drücken betätigt die markierte Schaltfläche, lang drücken geht zurück. Die Drehrichtung lässt sich unter „Tasten belegen“ umkehren.
- **PTT oben und Mikrofon-PTT:** Gesendet wird, solange eine von beiden gedrückt ist. Das gilt auch, wenn gerade ein Menü offen ist.
- **LEDs:** rot = Senden, grün = Empfang, grün langsam blinkend = Verbindung wird aufgebaut, grün/rot abwechselnd = keine Verbindung, rot schnell blinkend (3 s) = Senden abgelehnt.
- **Lernmodus** in „Tasten belegen“: Eine gedrückte Taste markiert ihren Platz (kurz oder lang), dann mit dem Drehregler bestätigen.
- **Prüfwerkzeug `python main.py --digifunk-gpio-test`:** lässt die LEDs nacheinander leuchten und zeigt dann jede Taste mit Platz, Funktion, GPIO und Aufdruck des Steckbrett-Adapters sowie jeden Drehschritt an. Es warnt, wenn SPI eingeschaltet ist (dann gehen GPIO7–11 nicht).
- Das RT95-Ziffernfeld (serielle Leitung) fehlt bewusst und kommt zum Schluss. Box unverändert. Tests `tests/test_digifunk_panel_021225.py`.

## 0.2.1.224 – DigiFunk – Einrichtung mit einem Befehl (Installationsskript)

- **Neu: `packaging/install_digifunk.sh`** für einen frischen Pi 5 mit Pi OS 64 Bit (Desktop), als normaler Benutzer: prüft das System, installiert die System-Pakete (`sudo apt`), holt den Quellcode nach `~/CarenDMR` (`git clone` bzw. `git pull --ff-only` auf `main`, nie Überschreiben), richtet `.venv` mit `requirements-digifunk.txt` (Box-Pakete + PySide6) und GPIO-Paketen ein, baut die Codec-Bridge (nur wenn sie fehlt oder mit `--bridge-neu`) und schaltet den Autostart ein. Firmware, Station und Audio übernimmt danach die Ersteinrichtung.
- Optionen `--ohne-autostart`, `--bridge-neu`, `--probelauf` (zeigt nur an). Mehrfach aufrufen schadet nicht. Bricht ab mit Schritt und Protokoll (`~/digifunk-install.log`), wenn etwas fehlschlägt; verweigert fremde oder veränderte Ordner und den Start mit `sudo`.
- **Neu: `requirements-digifunk.txt`**; `requirements-box.txt` und alle Box-Skripte unverändert, kein Box-Dienst, kein Hotspot.
- Anleitung oben in `docs/DIGIFUNK_PI_EINRICHTUNG.md`. Tests `tests/test_digifunk_install_021224.py`.

## 0.2.1.223 – DigiFunk – Ersteinrichtung am Touchscreen, Bildschirmtastatur, Autostart

- **Ersteinrichtung** in fünf Schritten: Sprache → Station (Rufzeichen, DMR-ID mit Gerätezusatz, Hotspot-Kennwort, Server, Verbindungstest ohne Senden) → Sprach-Codec (Download mit Fortschritt) → Audio (USB-Soundkarte vorgewählt, HDMI nie; Testton, Mikrofon-Test mit Pegel) → fertig mit Autostart-Schalter. „Später“ überspringt; „Zurück“ geht einen Schritt zurück.
- Sie erscheint beim Start **vor** dem Funkkern, wenn keine Station gespeichert ist oder der Codec fehlt, und auf Wunsch über **Menü → System → Ersteinrichtung** (DigiFunk startet dazu neu). So stört der Verbindungstest keine laufende Verbindung mit derselben Kennung. Vorhandene Werte werden angezeigt, der Standort (Locator, Koordinaten) bleibt erhalten.
- **Eigene Bildschirmtastatur** (`carendmr/digifunk/keyboard.py`): QWERTZ (de) bzw. QWERTY (en) mit Umschalten, Sonderzeichen, Ziffernfeld für die DMR-ID; Kennwort verdeckt mit „Zeigen“. Eine USB-Tastatur geht gleichzeitig.
- **Autostart nach der Desktop-Anmeldung:** Datei `~/.config/autostart/digifunk.desktop` (Freedesktop-Autostart), Schalter in der Ersteinrichtung und unter Menü → System. Ausschalten löscht nur die eigene Datei. Ob der Pi-Desktop sie ausführt, ist am Pi noch zu prüfen.
- WLAN wird weiter über den Pi-Desktop eingerichtet; eine Station. Genutzt werden die Einrichtungsdienste des Desktops (`build_first_run_services`), Box und Desktop unverändert. Tests `tests/test_digifunk_setup_021223.py`.

## 0.2.1.222 – Plättchen 1–12 für die Labor-Tastenplatte (nur Hardware)

- **Neu:** zweifarbige Plättchen 14,3 × 14,3 × 1,4 für die Kappen, schwarz mit weißer Ziffer 1–12. Die Ziffer ist **eingelassen und bündig** (0,8 tief), also nur zum Ansehen. 6 und 9 haben einen Strich darunter.
- `out/3mf/plaettchen_1_12.3mf` (ein Objekt, Teile „basis“ und „ziffer“), dazu beide STL. Erzeugt von `hardware/labor/cad/laborplatte.py`, Anleitung im README.
- Tests in `tests/test_laborplatte_021219.py` ergänzt (`test_number_label…`).

## 0.2.1.221 – DigiFunk – Menüseiten Favoriten, Audio mit Pegel, Tasten belegen, System

- **Menü neu gegliedert:** Favoriten, Audio, Tasten belegen, System; dazu wie bisher Sprache, Kontakte, Programm beenden (jetzt mit Rückfrage). Alle Seiten im Format 1024×600, Schaltflächen mindestens 64 px. Pfeil hoch/runter wandert durch die Schaltflächen (später der Drehregler), Esc geht zurück. Listen lassen sich mit dem Finger schieben.
- **Favoriten:** wählen, neu (Ziffernfeld, Name wird nachgeschlagen), löschen mit Rückfrage, hoch/runter, Zeitschlitz und Gruppe/Privat umschalten, auf Hotlist 1–4 legen. 9990 bleibt immer Privatruf. Beim ersten Öffnen wird die Vorbelegung (91, 9990, 262, 2623) gespeichert. Gleiche Datei wie die Box (`config/box_favorites.local.json` über `BoxFavoritesService`, nur benutzt).
- **Audio:** Lautstärke und Stumm, Empfangspegel live, automatische Lautstärke (AGC) ein/aus, Mikrofon und Lautsprecher wählen (HDMI wird als „nicht geeignet“ markiert), Mikrofon-Verstärkung in 2-dB-Schritten, **Mikrofon-Test mit Pegelanzeige** (es wird nicht gesendet; am Ende die Spitze, gut sind etwa 40–80 %). Der Lautsprecher gilt ab dem nächsten Empfang.
- **Tasten belegen:** alle 8 Tasten kurz und lang mit einer Funktion aus dem Katalog belegen, Werkseinstellung mit Rückfrage. PTT und Drehregler bleiben fest. Gespeichert in `config/digifunk_tasten.local.json`. Der Lernmodus („Taste drücken“) kommt mit dem Bedienfeld im Tischaufbau.
- **System:** Version, Gerätename, IP-Adresse, Protokollpfad; nach Updates suchen und Update installieren (Zweig `main`, wie `git pull`, nur Vorspulen), DigiFunk neu starten, Neustart und Herunterfahren des Pi (mit Rückfrage).
- Neue Dateien `carendmr/digifunk/menu_services.py` (Qt-frei, auch für die spätere Web-Verwaltung), `pages.py`, `dialogs.py`, `style.py`. Box-Code unverändert (Updater, Systemsteuerung und Favoriten nur importiert). Tests `tests/test_digifunk_menu_021221.py`.

## 0.2.1.220 – DigiFunk zeigt Rufzeichen, Name und Ort statt der DMR-ID

- **Ursache:** Die Auflösung DMR-ID → Rufzeichen, Name, Ort, Land war im gemeinsamen Kern schon eingebaut. Am Pi fehlte aber die RadioID-Datenbank (`data/contacts.db`), deshalb zeigte DigiFunk nur Nummern.
- **Neu:** `carendmr/digifunk/contacts.py` lädt die Kontaktdaten von RadioID.net im Hintergrund. Das passiert beim Start, wenn sie fehlen oder älter als 7 Tage sind, danach stündlich geprüft. Die Oberfläche blockiert dabei nicht.
- **Menü:** neuer Eintrag „Kontakte aktualisieren (Anzahl · Datum)“. Ergebnis oder Fehlergrund erscheinen als Meldung in der Hauptansicht. Schlägt der Download fehl, bleibt die alte Datenbank nutzbar.
- Box und Desktop unverändert. Tests `tests/test_digifunk_contacts_021220.py`.

## 0.2.1.219 – Labor-Tastenplatte für Versuche am Steckbrett (nur Hardware, Programm unverändert)

- **Neu: `hardware/labor/cad/laborplatte.py`** (CadQuery): Platte 154 × 110 × 23 auf vier Füßen (20 hoch, unten offen zum Anlöten) mit 12 Gateron-Ausschnitten (14,0, Raster 24, 4 × 3, Nummern 1–12), Kabelschlitzen, 4 LED-Löchern Ø5,2 (L1–L4, 5-mm-LED von unten) und einem Drehgeber-Loch Ø7,5 (D, Gewindehals M7).
- Platte 3 stark, unter Schaltern und Drehgeber Taschen auf 1,5 (Klipse, Gewindelänge). STL in Drucklage (Oberseite aufs Bett, keine Stützen), dazu eine Prüfschablone.
- Anleitung `hardware/labor/cad/README.md`, Tests `tests/test_laborplatte_021219.py`.

## 0.2.1.218 – Empfang auf beiden Kanälen (betrifft DigiFunk und Desktop, nicht die Tasten-Box)

- **Fehler (Pi-5-Test 04.12.):** Der Empfang war in DigiFunk etwa um den Faktor 100 leiser als der Prüfton (`speaker-test`) und schlecht verständlich. `BufferedPcmOutput` öffnete das Gerät mit **einem** Kanal. Unter ALSA direkt (`hw:2,0`) kommt Mono dann nur **links** an. Der Verstärker am anderen Kanal bekam nur Übersprechen. Unter Windows verteilt das System Mono selbst, deshalb fiel es dort nicht auf.
- Jetzt wird ein Stereo-Gerät mit 2 Kanälen geöffnet, und jedes Sample geht links **und** rechts hinaus. Ein Mono-Gerät bleibt einkanalig.
- Gilt für alle Ausgaben über `BufferedPcmOutput`: DigiFunk, Desktop, `--box` an der Konsole und `--fm-listen`. Die Tasten-Box (`BoxMixerOutput`) ist unverändert.
- Tests `tests/test_pcm_output_stereo_021218.py`.

## 0.2.1.217 – DigiFunk – per SSH gestartet auf dem Pi-Display

- **Ursache „am Display nichts zu sehen“ (Pi-Test 04.12.):** Der Start lief per SSH. Die Sitzung kannte den Pi-Desktop nicht (`WAYLAND_DISPLAY` leer), deshalb zeichnete Qt unsichtbar („offscreen“).
- Ohne `WAYLAND_DISPLAY`/`DISPLAY` sucht DigiFunk jetzt die Wayland-Verbindung des eigenen Pi-Desktops (`/run/user/<uid>/wayland-*`) und öffnet das Fenster dort. Im Terminal steht dann ein Hinweis. Eine bewusst gewählte Qt-Plattform (z. B. `eglfs`) bleibt unberührt.
- Läuft DigiFunk trotzdem ohne Bildschirm, steht eine deutliche Warnung im Terminal und im Protokoll.
- Tests in `tests/test_digifunk_window.py`.

## 0.2.1.216 – DigiFunk – Beenden mit Strg+C/Strg+Q, Bildschirm-Angaben im Protokoll

- **Strg+C im Terminal beendet DigiFunk jetzt sauber** (auch SIGTERM, z. B. `pkill`). Bisher fing Qt das Signal ab, und das Programm lief weiter (Pi-Test 04.12.). Zusätzlich beendet **Strg+Q** im Fenster.
- Beim Start steht im Terminal, wo das Protokoll liegt. `logs/digifunk.log` enthält jetzt Version, Qt-Plattform, `WAYLAND_DISPLAY`/`DISPLAY`, die Bildschirme und die Fensterlage. Das hilft, wenn am Display nichts zu sehen ist.
- Der Talkgroup-Name wird einmal beim Wählen nachgeschlagen, nicht mehr fünfmal pro Sekunde aus der BrandMeister-Liste gelesen.
- Tests in `tests/test_digifunk_core.py` und `tests/test_digifunk_window.py` ergänzt.

## 0.2.1.215 – DigiFunk – Grundgerüst und Hauptansicht (Touch + Tastatur)

- **Neu: `python main.py --digifunk`** (Vollbild, Raspberry Pi 5), `--digifunk --fenster` zum Testen am PC. Paket `carendmr/digifunk/`; Box-Code wird nur importiert, nicht geändert.
- **Hauptansicht 1024×600** für das Elecrow-7"-Display: Netz und Zustand, Uhr, Menü; Talkgroup mit Name, Zeitschlitz, Gruppe/Privat; Hotlist 1–4; Band für den aktuellen Sprecher (grün Empfang, rot Senden) mit Name, Ort, Land, Dauer; „Zuletzt gehört“; Lautstärke −/+, Stumm; große PTT-Fläche zum Halten. Schaltflächen mindestens 64 px hoch.
- **Tastatur:** Leertaste halten = PTT, F1–F4 Hotlist, Pfeil hoch/runter Favoriten, +/− Lautstärke, Ziffern = Talkgroup-Eingabe, M Menü, N Netz.
- **Ziffernfeld** für die Talkgroup-Eingabe (Touch und Tastatur). Menü vorerst: Sprache Deutsch/Englisch, Beenden.
- **Funktionskatalog** (`actions.py`) und **frei belegbare Tasten** kurz/lang für 8 Tasten (`bindings.py`, `config/digifunk_tasten.local.json`, unbekannte Einträge werden ignoriert, PTT nicht belegbar) – Grundlage für Bedienfeld und Menü „Tasten belegen“.
- **Netze als austauschbare Bausteine** (`radio.py`, `NetworkBackend`): zuerst DMR über `BoxOperation`/`OperatingController`; FM und YSF kommen ohne Umbau der Oberfläche dazu.
- Einstellungen `config/digifunk.local.json` (Sprache, Vollbild, letzter Kanal – wird beim Start wieder gewählt). Ohne Favoriten: 91, 9990 (privat), 262, 2623.
- Protokoll `logs/digifunk.log` (rotierend).
- Tests `tests/test_digifunk_core.py`, `tests/test_digifunk_window.py`.

## 0.2.1.214 – Hotspot-Kennung mit Gerätezusatz (betrifft Desktop, Box und DigiFunk)

- **Mehrere Geräte mit derselben DMR-ID gleichzeitig:** Als DMR-ID kann jetzt auch die 9-stellige BrandMeister-Hotspot-Kennung eingetragen werden (DMR-ID + Gerätezusatz 01–99, z. B. 263219802). Angemeldet wird mit dieser Kennung (RPTL/RPTK/RPTC, Ping, Abmeldung, Repeater-ID der DMRD-Pakete), gesendet weiter mit der 7-stelligen DMR-ID als Absender. Das Hotspot-Kennwort gilt laut BrandMeister für alle Zusätze einer DMR-ID.
- Anlass: Am 04.12. blockierte der UDPProvider am PC (gleiche DMR-ID) das Senden des DigiFunk-Pi.
- `BrandMeisterConfig`: neues Feld `hotspot_suffix` (0 = keiner, Vorgabe) und Eigenschaft `hotspot_id`; eine 9-stellige Eingabe wird in DMR-ID und Zusatz geteilt (`split_hotspot_id`), Zusatz 00 wird abgelehnt. Alte Dateien ohne Feld laden unverändert – **ohne Zusatz ändert sich nichts.**
- Stationseinrichtung (Desktop-Ersteinrichtung, Box-Web-Verwaltung): zeigt die volle Kennung; 7 Stellen eintragen = Zusatz entfernen.
- Tests `tests/test_hotspot_kennung_021214.py`.

## 0.2.1.213 – Box: Update-Prüfung beim Start vor dem Empfang

- **Reihenfolge beim Start:** „Box bereit“ → Update-Prüfung → ggf. Update-Ansage (abgewartet) → erst dann Verbindung zur Start-Talkgroup. Bisher kam die Ansage 20 s später mitten in den laufenden Empfang (Pi-Test 04.12.).
- Die Prüfung beim Start wartet höchstens 10 s auf GitHub (`START_FETCH_TIMEOUT`); ohne Internet startet die Box normal. Auf „Ja“ wird nicht gewartet – das Angebot gilt weiter 5 Minuten.
- Pi-Test 0.2.1.211/212: Start-Ansage mit Hinweissatz und „Ja“ (Update 211 → 212 mit Neustart) ok.
- Tests `tests/test_box_update_start_021213.py`; Handbuch Abschnitt 11.

## 0.2.1.212 – Box: Verbindungsgrund ansagen, selbst neu verbinden, Testzweig

- **Grund und Ort statt „Noch nicht verbunden.“** (Sendetaste): „Die Box erreicht das Internet nicht. Bitte WLAN und Router prüfen.“, „Der BrandMeister-Server antwortet nicht.“, „… hat die Anmeldung abgelehnt. Bitte Rufzeichen, DMR-ID und Hotspot-Kennwort … prüfen.“, „Die Station ist nicht vollständig eingerichtet …“, „Die Verbindung wird gerade aufgebaut.“ (`carendmr/box/connection_watch.py`).
- **Verbindungswächter im Empfang** (nur Box, Desktop unverändert): Kommt 30 s gar nichts vom Server (auch kein PONG auf die Heartbeats) oder meldet er MSTNAK/MSTCL, gilt die Verbindung als verloren. Bisher blieb der Empfang dann still „taub“ (`listen_receive_only(link_timeout_seconds=…)`, `ReceiveService.set_link_timeout`).
- **Selbst neu verbinden:** „Verbindung verloren. <Grund> Ich versuche es weiter.“ (beim Start ohne Verbindung: „Keine Verbindung. …“), Versuche nach 5, 10, 20, 30, dann alle 60 s; „Wieder verbunden: <Talkgroup>.“ Nicht im FM-Netz und nicht bei gewolltem Trennen.
- Fehlermeldungen des Funkkerns werden im Tastenbetrieb nicht mehr vorgelesen, nur protokolliert.
- **Testzweig:** `python main.py --box-zweig main` holt den neuesten Stand von `main` zum Testen vor der Freigabe, `--box-zweig stabil` stellt zurück; startet den Dienst neu.
- Tests `tests/test_box_verbindung_021212.py`; Handbuch Abschnitte 11 und 13.

## 0.2.1.211 – Box: Update per Sprache und beim Start, nur freigegebene Versionen

- **Quelle `box-stabil`:** Die Box holt Updates (Sprache, Start, Web) nur noch vom Zweig `box-stabil`, nicht mehr von `main` – kein ungetesteter Stand mehr bei Caren. Eine Box auf `main` bekommt einen Hinweis mit dem einmaligen Umstell-Befehl.
- **Freigabe:** `tools/box_freigeben.py <Version>` setzt `box-stabil` auf den letzten Stand dieser Version in `origin/main` (nur vorwärts, mit Rückfrage).
- **Sprachbefehl „Prüfe Update“** (oder „Update“): „Kein Update, Version … ist aktuell“ oder „Ein Update auf Version … ist verfügbar“ plus optionalem Satz aus `box_update.json` (nur bei passender Version). „Ja“ binnen 5 Minuten installiert und startet den Dienst neu, „Nein“ verwirft.
- „Ja“/„Nein“ stehen nur im Wortschatz, solange ein Angebot wartet, und gelten nur allein gesprochen (Verwechslung „nein“/„neun“). Alle neuen Wörter am Modell `vosk-model-small-de-0.15` als bekannt geprüft.
- **Beim Start** prüft die Box nach 20 s still; nur bei neuem Update gibt es eine Ansage. Ohne Internet bleibt sie still.
- Web-Verwaltung zeigt den Hinweissatz beim gefundenen Update.
- Neu `carendmr/box/update_offer.py`; Tests `tests/test_box_update_sprache_021211.py`; Handbuch Abschnitte 11 und 12.

## 0.2.1.210 – Sprachbefehle: leere Erkennung am Pi behoben

- **Fehler aus 0.2.1.209:** Am Pi kam nur noch leerer Text. Nachgestellt: Ein Knackser beim Öffnen des Mikrofons war das lauteste Stück; das Kürzen des leisen Endes richtete sich danach und schnitt die leise Sprache weg (von 4 s blieben 0,29 s).
- Knackser in den ersten 0,1 s werden stumm geschaltet – nur wenn sie deutlich lauter sind als der Rest (sonst wird Sprache am Anfang abgeschnitten, „leiser“ → „eins“).
- Kürzen und Anheben richten sich nach der typischen Lautstärke statt nach der höchsten Spitze; die ersten 0,3 s zählen beim Kürzen nicht mit.
- `--box-voice-test` zeigt je Aufnahme Länge, Spitze, Sprachpegel, Knackser ja/nein und ausgewertete Länge und speichert die letzte Aufnahme in `logs/voice_test_last.wav`.
- Modellpfad bei relativem Projektordner nicht mehr doppelt (`resolve_model_path`).
- Test `tests/test_box_sprache_knackser_021210.py`.

## 0.2.1.209 – Box-Sprachbefehle nach dem ersten Pi-Test nachgeschärft

- **Befund am Pi** (Modell lädt 1,9 s, Erkennung ca. 0,4 s): „Talk Group neun neun neun null“ wurde zweimal zu „… null eins“ (99901), zweimal zu „to uk neun neun neun null“ (nicht verstanden), „TG 9990“ zu „war wide eins“.
- **Ende der Aufnahme:** leises Ende (Rauschen, Atmen) abschneiden und 0,3 s Stille davor, 0,6 s danach anfügen – ohne Stille ging am Modell das letzte Wort verloren.
- **Sicherheit je Wort:** Vosk liefert sie jetzt mit; unsichere Wörter **am Ende** werden verworfen (`"min_sicherheit"`, Vorgabe 0,45). `--box-voice-test` zeigt jedes Wort mit Sicherheit.
- **„TG“ gesprochen** („T G“) als Befehlswort neben „Talk Group“ und „Gruppe“.
- **Ziffernfolge ohne Befehlswort** (mindestens zwei Ziffern) gilt als Talkgroup; eine einzelne Ziffer nicht.
- **Favoritennamen:** Wörter unter 3 Buchstaben und Befehlswörter nicht im Wortschatz; Teiltreffer („wide“ → World-wide), wenn eindeutig; mehrdeutige Namen wählen nichts.
- **Zweiter Durchgang ohne Favoritennamen** bei Zahlenbefehlen: „wide“ war am Modell statt „zwei“ erkannt worden.
- Probelauf am echten Modell: 29 von 30 Testsätzen richtig (mit und ohne Geräusch), offen „zwo“ am Ende.
- Tests `tests/test_box_sprache_feinschliff_021209.py`; Doku: Handbuch Abschnitt 12, Pi-Einrichtung Abschnitt 11, `docs/CARENDMR_BOX_SPRACHERKENNUNG.md` Abschnitt 8.

## 0.2.1.208 – Box: Sprachbefehle (◀ + ▶ halten)

- **Neu:** ◀ und ▶ zusammen halten = Sprechtaste für Befehle. Drücken: Ton, Empfang gedämpft, Mikrofon auf (es wird **nie** gesendet, nie während des Sendens). Loslassen: Erkennung offline mit Vosk, dann dieselbe Aktion wie per Taste mit der gewohnten Ansage.
- Befehle: „Talk Group zwei sechs zwei“ (auch „Gruppe …“ oder nur die Ziffern; neue TG wird wie bei der Nummerneingabe Favorit), „Papagei“, Favoritenname, „Platz eins–vier“, „Lautstärke sieben“ (Stufe direkt), „lauter/leiser“, „Wo bin ich“, „Status“, „Wer war das“, „Wiederholen“, „Stumm“, „Empfang an“, „Automatik an/aus“ (AGC), „Funknetz wechseln“/„umschalten“, „Hilfe“, „Abbrechen“. Herunterfahren, Neustart, Löschen, WLAN und Senden bewusst nicht per Sprache.
- Fester Wortschatz als Phrasen; am echten Modell `vosk-model-small-de-0.15` mit 29 gesprochenen Testbefehlen 28 richtig (ohne festen Wortschatz fast nichts). Kein „netz“ im Wortschatz (wurde statt „sechs“ erkannt).
- Ansagen: „Nicht verstanden.“, „Nichts gehört.“, „Spracherkennung ist nicht eingerichtet …“ (Vosk oder Modell fehlt), „Spracherkennung ist ausgeschaltet.“.
- Neues Paket `carendmr/box/voice/` (`numbers`, `commands`, `recognizer`, `service`, `cli`); Gestenerkennung: Kombination mit Loslassen (`Gesture.COMBO_END`); `BoxOperation.record_microphone`; `BoxKeypadActions.voice_start/voice_stop/run_voice_command/set_volume_level/set_agc`.
- `keypad.local.json` Abschnitt `"sprache"` (aktiv, modell, fester_wortschatz, max_sekunden). Testbefehl `python main.py --box-voice-test` (mit `--wav` aus Datei).
- Einrichtung am Pi: `docs/CARENDMR_BOX_PI_EINRICHTUNG.md` Abschnitt 11; Handbuch Abschnitt 12; Messung in `docs/CARENDMR_BOX_SPRACHERKENNUNG.md`. `voices/` (Sprachmodelle) in `.gitignore`.
- Tests `tests/test_box_sprache_021208.py`; Handbuch-Test angepasst (◀ + ▶ ist jetzt belegt).

## 0.2.1.207 – Test „WLAN-Datei löschen“ unter Windows

- `remove_boot_wifi_file` vergleicht den Pfad jetzt mit `as_posix()` statt `str()`. Unter Windows lieferte `str(Path("/boot/firmware/…"))` Backslashes, der feste Pfad wurde nicht erkannt und `tests/test_box_wlan_datei_loeschen_021190.py::test_sudo_nur_fuer_feste_pfade` schlug fehl. Am Pi ändert sich nichts; sudo bleibt auf genau die festen Pfade beschränkt.

## 0.2.1.206 – Handbuch für die CarenDMR-Box, Bewertung Spracherkennung

- **Neu `docs/CARENDMR_BOX_HANDBUCH.md`:** Inbetriebnahme (WLAN über Einrichtungs-WLAN oder `carendmr-wlan.txt`, Web-Verwaltung, Einrichtungs-Assistent, Papagei-Test), Ein-/Ausschalten und Neustart, Senden, Hotliste/Favoriten/Nummerneingabe, Lautstärke/AGC/Stumm, Info-Abfragen, alle Seiten der Web-Verwaltung, WLAN wechseln, Update und Sicherung, Fehlersuche, Kurzübersicht aller Tastengriffe. Screenreader-freundlich (Listen statt breiter Tabellen).
- **Neu `docs/CARENDMR_BOX_SPRACHERKENNUNG.md`:** Bewertung, wie eine Spracherkennung in die Box passt – Vorschlag Vosk (kleines deutsches Modell, offline, fester Wortschatz), ausgelöst per Tastengriff ◀ + ▶, Anbindung an die vorhandenen Tastenaktionen; Risiken (1 GB RAM) und Schrittplan. Noch nicht umgesetzt.
- Test `tests/test_box_handbuch_021206.py`: Handbuch nennt dieselben Werte wie der Code (Hotspot-Name/-Kennwort/-Adresse, Port, Zeiten, Ansagetexte, Ziffernbelegung).

## 0.2.1.205 – Box-Anzeige: Ort, Hotlist-Plätze und Touch

- **Ort** (aus den RadioID-Kontaktdaten) beim aktuellen Sprecher („Augsburg · Germany · TG 262 · 37 s“) und bei „Zuletzt gehört“ („Axel · Frankfurt“).
- **Hotlist-Plätze 1–4** als Reihe unter der Talkgroup: Platz, TG-Nummer, Name; der verbundene Platz ist blau, leere Plätze „frei“. Die Liste wird alle 10 s aus der Datei gelesen (Änderungen in der Web-Verwaltung).
- **Touch:** Antippen eines Platzes wirkt wie ein kurzer Druck auf Taste Platz 1–4 (gleiche Ansage, gleiche Verbindung). Der Touch wird direkt als USB-Eingabegerät gelesen (evdev, kein Zusatzpaket); jeder Tipp steht mit Koordinaten im Log. `CARENDMR_BOX_TOUCH=0` schaltet nur den Touch ab.
- Aufteilung angepasst: Band „wer spricht“ etwas flacher, „Zuletzt gehört“ 3 Zeilen (TG nur, wenn sie von der aktuellen abweicht; „vor 3 Min.“), AGC als grünes/graues Feld neben „STUMM“.
- Die Anzeige liest die Favoriten nicht mehr bei jedem Durchgang aus der Datei.
- Neu `carendmr/box/display/touch.py`; `BoxKeypadActions.hotlist_slots()`. Test `tests/test_box_anzeige_touch_021205.py`.

## 0.2.1.204 – Box: Statusanzeige auf dem HDMI-Display (für Sehende)

- **Neu:** Ist am Pi ein HDMI-Bildschirm angeschlossen (getestet wird das Elecrow 7" Display-C, 1024×600), zeigt die Box dort ihren Zustand – ohne Desktop und ohne Browser, direkt im Framebuffer `/dev/fb0`: Netz DMR/FM und Verbindung, Talkgroup groß mit Name (Favorit, sonst BrandMeister-Liste), Rufart/Zeitschlitz, **wer spricht** (Rufzeichen, Name, Land, Dauer; grünes Band), **SENDEN** (rotes Band), die letzten 4 Rufer, Lautstärkestufe als Balken, AGC, STUMM, IP-Adresse und Uhrzeit.
- Neu gezeichnet wird nur bei Änderungen (spätestens alle 10 s). Ohne Bildschirm, ohne Pillow oder mit `CARENDMR_BOX_DISPLAY=0` bleibt die Anzeige aus; Funk und Tasten sind davon nie betroffen. Beim Beenden: „CarenDMR-Box beendet“.
- Neues Paket `carendmr/box/display/` (`status.py` Daten sammeln, `render.py` Bildaufbau, `framebuffer.py` RGB565/XRGB8888, `service.py` Hintergrund-Thread). Lesezugriffe `BoxKeypadActions.network/operation/volume_level()/favorite_name()`, `BoxOperation.recent_heard()`, `BoxFmOperation.current_talker()/last_talker`, `TalkgroupNames.cached()`.
- `requirements-box.txt`: `pillow`. Anleitung `docs/CARENDMR_BOX_PI_EINRICHTUNG.md` Abschnitt 10.
- Touch-Bedienung folgt in einem zweiten Schritt.
- Test `tests/test_box_statusanzeige_021204.py`.

## 0.2.1.203 – Box: Neustart/Löschen – 3 s zählen erst nach der Rückfrage

- **Fehler (Pi 03.12.2026):** Bei Platz 1 + Kreis (Neustart) und X + Info (Löschen) lief die Haltezeit schon während der Rückfrage. War die Ansage zu Ende, waren die 3 s schon vorbei – Abbrechen nach dem Zuhören war nicht möglich.
- **Behebung:** Solange die Box spricht (oder eine Ansage wartet), steht die Haltezeit; die 3 s beginnen erst mit dem Ende der Rückfrage. Loslassen in dieser Zeit bricht weiterhin ab.
- `Announcer.busy` (spricht oder wartet), `GestureRecognizer(hold_paused=…)`, `BoxKeypadActions.announcing()`.
- Test `tests/test_box_haltezeit_nach_ansage_021203.py`.

## 0.2.1.202 – Box: Favorit mit X + Info löschen

- **X und Info zusammen drücken:** „Favorit Testgruppe, 9931 löschen? Zum Bestätigen beide Tasten 3 Sekunden weiter halten.“ Nach 3 s Halten: „Testgruppe gelöscht.“ + Vibration. Vorher loslassen = nichts (gleiches Muster wie der Neustart-Griff).
- Gelöscht wird der zuletzt mit ◀/▶ angesagte Favorit (nach einer Nummerneingabe die neu angelegte TG), sonst der verbundene, falls er ein Favorit ist; sonst „Erst mit den Pfeiltasten einen Favoriten wählen.“
- Liegt der Favorit auf Hotlist-Platz 1–4, wird der Platz mit freigegeben („Platz 2 ist jetzt frei.“). Eine bestehende Verbindung bleibt bis zum nächsten Wechsel.
- Info während der Nummerneingabe (X schon gehalten) bleibt die Ziffer 0 – nur gleichzeitiges Drücken ist Löschen.
- Neustart-Hinweis sagt jetzt ebenfalls „… beide Tasten 3 Sekunden weiter halten.“
- Test `tests/test_box_favorit_loeschen_021202.py`.

## 0.2.1.201 – Box: Talkgroup-Nummer über die Tasten eingeben

- **X halten** → „Talkgroup eingeben.“ Solange X gehalten wird, sind die übrigen Tasten Ziffern: Platz 1–4 = 1–4, Kreis = 5, ◀ = 6, ▶ = 7, − = 8, + = 9, Info = 0. Jede Ziffer wird angesagt (höchstens 7), **PTT löscht die letzte Ziffer** (sendet dabei nicht).
- **X loslassen:** Ist die Nummer schon ein Favorit, wird sie gewählt und verbunden. Sonst wird sie hinten in die Favoriten aufgenommen (Zeitschlitz 2, Gruppenruf; 9990 automatisch privat) und verbunden – mit **Namen aus der BrandMeister-Talkgroup-Liste**, wenn vorhanden („Talkgroup 9931.“ → „Name, neu in den Favoriten, verbinde.“ → „Bereit.“). Danach kann sie direkt mit Platz lang auf einen Hotlist-Platz. Ohne Ziffer: „Eingabe abgebrochen.“ Im FM-Netz: „Nummerneingabe nur im DMR-Netz.“
- Namensliste: neu `box/talkgroup_names.py`, lädt `https://api.brandmeister.network/v2/talkgroup` höchstens wöchentlich nach `config/bm_talkgroups.local.json`; ohne Internet gilt die alte Liste, sonst ohne Namen.
- **Netz wechseln (DMR ↔ FM) liegt jetzt auf X doppelt** (bisher X lang). X kurz („Wer war das?“) kommt dadurch etwa 0,4 s später.
- Belegung in `docs/CARENDMR_BOX_KONZEPT.md` ergänzt. Test `tests/test_box_tg_eingabe_021201.py`; `test_keypad_gestures_021117.py` auf X doppelt angepasst.

## 0.2.1.200 – Box: Lautstärke wirkt auch bei eingeschaltetem AGC

- **Fehler (Pi 03.12.2026):** Bei AGC an zählte +/− zwar „Lautstärke 5, 6, 7“, hörbar blieb es gleich. Die AGC hob jede Station auf ~6500 RMS (−14 dBFS), danach kam noch der Lautstärkefaktor (Stufe 5 = ×2) obendrauf → ab etwa Stufe 3 wurde hart abgeschnitten (gleich laut, nur verzerrter).
- **Behebung** in `box/audio_output.py`: Bei AGC an bestimmt die Lautstärkestufe den **Zielpegel** der AGC (Stufe 1 ≈ 900 RMS leise … Stufe 10 ≈ 9000 RMS knapp unter Übersteuerung). Alle Stationen kommen weiterhin gleich laut, jede Stufe ist hörbar anders.
- **Weicher Begrenzer** (AGC an und aus) statt hartem Abschneiden: unter 60 % Aussteuerung unverändert, darüber gerundet bis 98 %.
- Ansagen und AGC aus bleiben unverändert. Hinweis: Wer bisher mit AGC auf niedriger Stufe (z. B. 3) gehört hat, hört jetzt leiser – Stufe einfach anheben.
- Test `tests/test_box_agc_lautstaerke_021200.py`; `test_box_agc_021150.py` an den neuen Zielpegel angepasst.

## 0.2.1.199 – Box: Neustart mit Platz 1 + Kreis

- **Platz 1 und großer Kreis zusammen drücken und halten:** Beim Drücken sagt die Box „Neustart. Zum Bestätigen beide Tasten weiter halten.“; nach 3 s „Die Box startet neu …“ und Neustart des Pi (wie `sudo reboot`, über `system_control.reboot`, sudo-Regel vorhanden). Vorher loslassen = nichts passiert. Platz 1 allein (wählen/speichern) und Kreis allein (stumm, lang Herunterfahren) bleiben unverändert.
- Gestenerkennung kennt jetzt **gehaltene Kombinationen** (`combo_holds`: erst `COMBO` als Hinweis, nach der Haltezeit `LONG`).
- Belegung in `docs/CARENDMR_BOX_KONZEPT.md` ergänzt.
- Test `tests/test_box_neustart_griff_021199.py`.

## 0.2.1.198 – Sendetaste antippen hängt die Box nicht mehr auf

- **Fehler (am Pi per `py-spy` belegt):** Wurde die Sendetaste nur kurz angetippt, lieferte das Mikrofon keinen Block. Der Feeder zerlegte die 240 ms Vorlaufstille aber erst beim ersten Mikrofonblock – es entstand nur 1 Frame + Ende-Signal. Das Vorsammeln der 12 AMBE-Wörter verschluckte dieses Ende-Signal, die Hauptschleife wartete ewig (`encoded_queue.get()`) und hielt die Funksperre des ConnectionManagers. Danach hing jeder Talkgroup-Wechsel in `disconnect`, die Box meldete nur noch „Noch nicht verbunden“, jeder weitere Tastendruck startete einen weiteren wartenden Thread.
- **Behebung** in `brandmeister/live_voice_transmit.py`: Vorlaufstille wird sofort vollständig zerlegt (auch ohne Mikrofondaten); ein beim Vorsammeln erkanntes Ende überspringt die Hauptschleife; das Warten auf den Encoder hat eine Zeitgrenze und erkennt einen beendeten Encoder-Thread selbst.
- Gilt auch für den Desktop-Client (gleicher Sendepfad).
- Test `tests/test_ptt_antippen_021198.py` (stellt den Hänger nach).

## 0.2.1.197 – Speicherleck im Sprach-Codec behoben (Box-Absturz nach längerem Betrieb)

- **Ursache:** Upstream `md380_init()` (md380_vocoder_dynarmic) legt bei jedem Aufruf mit `new` einen neuen Emulator (dynarmic-JIT) an und gibt den alten nie frei. CarenDMR hat bisher für **jeden empfangenen Durchgang** (frischer Decoder je Stream) und **jede Sendung** (frischer Encoder) neu initialisiert. Am Pi gemessen: +384 MB Adressraum je fremdem Durchgang, +2,5 GB je Sendung; nach ca. 200 Durchgängen (1–2 Stunden auf TG 91) beendete der OOM-Killer den Box-Prozess (Pi 4B mit 1 GB RAM, `total-vm` 79 GB, `pgtables` 151 MB).
- **Behebung:** `initialize_md380` initialisiert die Bridge nur noch **einmal je Prozess** (gemerkt am Bibliotheks-Handle; nur ein erfolgreicher Start wird gemerkt). Encoder und Decoder teilen sich diesen einen Emulator wie bei DroidStar/DVSwitch; Kodieren und Dekodieren laufen unter einer gemeinsamen Sperre (`MD380_CODEC_LOCK`). Wirkt sofort mit der vorhandenen Bridge – kein Neubau nötig.
- Zusätzlich startet die Bridge selbst (`native/md380_dynarmic_bridge.cpp`) den Emulator nur noch einmal (`start_emulator_once`); wirksam beim nächsten Bridge-Neubau.
- Gilt auch für den Desktop-Client (gleicher Codec-Pfad).
- Test `tests/test_md380_einmal_init_021197.py`.

## 0.2.1.196 – Box: Netzwechsel DMR ↔ FM (X lang), FM nur Empfang

- **Netzwechsel DMR ↔ FM-Funknetz mit X lang** (bisher „noch nicht eingerichtet“): Ansage „Wechsle zu …“, DMR wird getrennt (Talkgroup bleibt gemerkt), die Box meldet sich im FM-Funknetz auf der gespeicherten Talkgroup an; X lang erneut → zurück zu DMR. Der FM-Ton läuft durch dieselbe Empfangs-Lane des Box-Mischers (16 kHz, auf die Geräterate umgerechnet) – Lautstärke, Stummschaltung und AGC gelten für beide Netze.
- Im FM-Netz: Favoriten und Hotliste des FM-Netzes, „Wo bin ich“ nennt „Netz FM-Funknetz … nur Empfang“, „Wer war das?“ das Rufzeichen vom Reflektor. **Senden ist gesperrt** (Ansage), bis CarenFM vom Betreiber freigegeben ist.
- Klappt die FM-Anmeldung nicht (z. B. „Software/Version nicht zugelassen“), FM nicht eingerichtet oder libopus fehlt: Klartext-Ansage, die Box bleibt bzw. geht zurück zu DMR. Reißt die FM-Verbindung ab, ebenfalls zurück zu DMR. Nach dem WLAN-Hotspot wird das aktive Netz neu verbunden.
- Neu `carendmr/box/fm_operation.py` (`BoxFmOperation`, `BoxNetworkSwitcher`, `make_fm_operation`), `BoxOperation.disconnect`, `BoxMixerOutput.write_rx(…, src_rate=…)`, `BoxKeypadActions.set_network`.
- Test `tests/test_box_netzwechsel_021196.py`.

## 0.2.1.195 – Box-Web: Update-Funktion

- **Web → System → Update:** „Nach Updates suchen“ holt den Stand von GitHub (`git fetch origin main`) und zeigt installierte und verfügbare Version samt Anzahl der Änderungen; „Update installieren“ spult nur vor (`git merge --ff-only origin/main`, nie Überschreiben), installiert bei geänderter `requirements-box.txt` die Box-Pakete nach (`.venv/bin/python -m pip install -r requirements-box.txt`) und startet den Betrieb nach 3 s neu (die Seite wird vorher noch ausgeliefert). Einstellungen (`*.local.json`) bleiben unberührt.
- Sicherheitsnetz: kein Update bei lokalen Änderungen an eingecheckten Dateien, auf einem anderen Zweig als `main`, bei eigenen Commits oder ohne Git-Ordner – jeweils mit Klartext-Hinweis.
- Neues Modul `carendmr/box/updater.py` (`BoxUpdater`).
- Test `tests/test_box_update_021195.py` (mit echten Git-Repositories im Testordner).

## 0.2.1.194 – Box-Web: Seite Sprach-Codec

- **Neue Web-Seite „Sprach-Codec“** (`/codec`, im Menü und als Schritt im Einrichtungs-Assistenten): zeigt, ob der Codec bereit ist und wann/woher er eingerichtet wurde. „Herunterladen und einrichten“ lädt Firmware 2.32 (md380.org) und RAM-Abbild (md380tools), prüft per SHA-256 und legt sie nur auf der Box ab (`CodecSetupService`, wie am PC); „Codec-Dateien entfernen“. Fehlt die MD380-Bridge, gibt es nur einen Hinweis. Der PC-Hinweis aufs Hauptfenster wird auf der Box nicht gezeigt.
- Einrichtungs-Assistent jetzt mit 6 Schritten (Test angepasst).
- Test `tests/test_box_codec_seite_021194.py`.

## 0.2.1.193 – Box-Web: Sicherung einspielen

- **Web → System → „Sicherung einspielen“:** Sicherungsdatei wählen (wird per JavaScript ins Textfeld gelesen) oder den Inhalt einfügen. Ersetzt Favoriten und Hotliste beider Netze, Audio, DMR-Station und FM-Zugang. BrandMeister-Passwort und FM-Key stehen nie in der Sicherung – vorhandene bleiben erhalten; fehlen sie, weist die Seite darauf hin. Wirksam nach „Betrieb neu starten“.
- `carendmr/box/backup.py`: `parse_backup` (prüft Kennung `carendmr_box_backup`), `restore_backup`; die Sicherung enthält jetzt auch Mikrofon-Lautstärke (dB) und AGC.
- Web-Server nimmt bis 512 KB pro Formular an (vorher 64 KB), damit größere Sicherungen passen.
- Test `tests/test_box_sicherung_einspielen_021193.py`.

## 0.2.1.192 – Box-Web: Favoriten – Scrollposition und Fokus bleiben

- **Web-Favoriten: Scrollposition bleibt nach dem Umsortieren.** Bisher sprang die Seite nach ▲/▼, Entfernen, Hotlist-Setzen oder Ziehen nach oben. Jetzt merkt sich die Seite vor dem Absenden die Position (`sessionStorage`, auch beim Ziehen mit der Maus) und stellt sie nach dem Laden wieder her.
- Nach ▲/▼ liegt der Tastaturfokus auf demselben Knopf des verschobenen Favoriten an seiner neuen Stelle – mit Screenreader kann man einfach weiter drücken.
- Test `tests/test_box_favoriten_scroll_021192.py`.

## 0.2.1.191 – Box: Audio-Gerät trotz wechselnder Kartennummer

- **Audio-Gerät stabil binden:** Die I2S-Karte wechselt am Pi zwischen Neustarts ihre ALSA-Nummer; PortAudio hängt sie an den Gerätenamen („… (hw:1,0)“). Der gespeicherte Schlüssel passte dann nicht mehr → Rückfall auf ein anderes Gerät, Ton weg. Neu `match_device` / `portable_key` (`carendmr/audio/devices.py`): erst exakter Vergleich, sonst ohne „(hw:N,M)“ – aber nur, wenn genau ein Gerät passt (zwei gleiche USB-Karten werden nicht verwechselt).
- Genutzt in `AudioManager.find_selection` (damit in `resolve`, also Empfang, Senden und Mixer), in der Web-Verwaltung (gespeichertes Gerät bleibt in der Liste ausgewählt, Speichern) und im Selbsttest. Unter Windows/macOS ohne Wirkung (dort kein „(hw:…)“).
- Test `tests/test_audio_kartennummer_021191.py`.

## 0.2.1.190 – Box: WLAN-Datei sicher löschen

- **WLAN-Datei wird sicher gelöscht:** `carendmr-wlan.txt` auf der Boot-Partition (FAT, gehört root) ließ sich vom Dienst (normaler Benutzer) oft nicht löschen – der Fehler wurde verschluckt, das WLAN-Passwort blieb im Klartext auf der Karte. Neu `remove_boot_wifi_file`: erst direkt löschen, sonst `sudo -n /usr/bin/rm -f -- <Pfad>`, aber nur für die zwei festen Pfade (`/boot/firmware/carendmr-wlan.txt`, `/boot/carendmr-wlan.txt`).
- `packaging/install_box_service.sh`: sudo-Regel um genau diese zwei Befehle erweitert (kein allgemeines `rm`), weiterhin mit `visudo` geprüft. **Einmal neu ausführen.**
- Klappt das Löschen trotzdem nicht, sagt die Box es an („… bitte die Datei carendmr-wlan.txt am PC von der Speicherkarte löschen“) und schreibt es ins Journal.
- Test `tests/test_box_wlan_datei_loeschen_021190.py`.

## 0.2.1.189 – Box: Info + Kreis zusammen öffnet den WLAN-Hotspot

- **Tastengriff Info + großer Kreis zusammen:** öffnet den WLAN-Einrichtungs-Hotspot „CarenDMR-Setup“ mit der Setup-Seite (`http://10.42.0.1:8080`), auch wenn schon ein WLAN verbunden ist – z. B. um die Box an einem neuen Ort einzurichten. Ansage vorab (Funk unterbrochen, Abbruch mit demselben Griff). Nochmal zusammen drücken bricht ab: Hotspot wird geschlossen, die Box geht zurück ins bekannte WLAN.
- Die Setup-Seite braucht Port 8080 → die Web-Verwaltung wird so lange beendet und danach (wenn das WLAN wieder da ist, höchstens 30 s Warten) neu gestartet; die Talkgroup wird neu verbunden.
- Umsetzung: zweite Kombination `INFO_POWER` im `KeypadController` (wie + und −, beide Drücke verbraucht – kein „Wo bin ich“, keine Stummschaltung, kein Herunterfahren nebenbei), neues Modul `carendmr/box/keypad/hotspot.py` (`KeypadHotspot`), `run_box_onboarding(done=…)` lässt sich von außen beenden. Belegung im Box-Konzept ergänzt.
- Test `tests/test_box_hotspot_griff_021189.py`.

## 0.2.1.188 – Box: Web-Verwaltung ohne DMR-Station

- **Frische Karte ohne DMR-Station:** Der Tastenbetrieb (`--box-keypad`) brach bisher mit Code 2 ab (systemd startete ihn alle 5 s neu), die Web-Verwaltung war nicht erreichbar. Jetzt startet die Web-Verwaltung sofort, die Box sagt „Die DMR-Station ist noch nicht eingerichtet …“ mit Adresse und IP an (alle 10 Minuten wiederholt) und prüft alle 5 s, ob die Station gespeichert ist. Danach „Die DMR-Station ist eingerichtet. Die Box startet.“ und normaler Betrieb.
- Die Web-Verwaltung läuft dabei durch: der Empfangsdienst wird nachgereicht (`BoxWebApp.attach_receive_service`), die Anmeldung im Browser bleibt bestehen. Bei Startfehlern danach wird auch die Web-Verwaltung sauber beendet.
- Test `tests/test_box_ohne_station_021188.py`.

## 0.2.1.187 – Box: + und − zusammen = AGC an/aus; Selbsttest repariert; AGC-Speicherfehler behoben

- **Tastenkombination:** + und − zusammen drücken schaltet die AGC um – Ansage „AGC eingeschaltet.“ / „AGC ausgeschaltet.“, Vibration 1× (an) bzw. 2× (aus), sofort gespeichert. Gestenerkennung kennt jetzt Kombinationen (`Gesture.COMBO`): wird eine Taste gedrückt, während die Partnertaste gehalten wird; beide Drücke sind dann verbraucht (kein lauter/leiser nebenbei). Belegung im Box-Konzept ergänzt.
- **AGC-Speicherfehler behoben:** `BoxOperation.set_agc_enabled` setzte die AGC nur im Empfangsdienst; der Audio-Dienst (beim Start von `bootstrap` auf „aus“ gesetzt) schrieb beim nächsten Speichern der Lautstärke seinen veralteten Wert in `audio_send.local.json` → AGC nach Neustart aus. Jetzt werden beide Dienste gesetzt, und vor dem Speichern der Lautstärke wird abgeglichen.
- **Selbsttest** (`--box-selftest`): Tasten und Vibration aus `keypad.local.json` (statt alter fester Liste, die GPIO19 = I2S-Wort-Takt belegte), Lautsprecher und Mikrofon wie in der Web-Verwaltung gewählt (sonst I2S-Karte, dann USB-Soundkarte), Abtastrate des Geräts, lauterer Kanal beim Mikrofon, Spitzenpegel wird angesagt.
- Vorgabe `vibration_gpio` 16 → **7** (Pin 26) in Programm und `config/keypad.example.json`; fehlt der Vibrations-GPIO, steht jetzt eine Warnung im Journal.
- Tests `tests/test_box_agc_kombi_021187.py`, Selbsttest-Test angepasst; Verdrahtungsplan, Notizen, offene Punkte.

## 0.2.1.186 – Offene Punkte gekürzt, Hintergrund nach `docs/NOTIZEN.md`

- `docs/offene-punkte.md` von 219 auf rund 100 Zeilen: je Punkt höchstens drei Zeilen und ein Verweis; Tests am Pi alle stehen gelassen. Erledigt/überholt: Gehäuse `box2` (montiert), Steckplan-Details (stehen im Verdrahtungsplan).
- Neu `docs/NOTIZEN.md`: Hintergrund zu WLAN, Kartennummer, Selbsttest, AGC-Tastenkombination, Mikrofon am Schwanenhals, Display/Portexpander, Digitalnetze, Pi 5, alte Zweige, Test-Hinweise. Keine Programmänderung.

## 0.2.1.185 – Box: Ansagetext für die AGC-Tastenkombination

- Offene Punkte: Ansage „AGC eingeschaltet“ / „AGC ausgeschaltet“ (Nutzer). Keine Programmänderung.

## 0.2.1.184 – Box: Wunsch Tastenkombination AGC

- Offene Punkte: + und − zusammen schalten die AGC um, mit Ansage (Vorschlag und offene Fragen). Mikrofon-Einträge verdichtet (Verlauf im CHANGELOG), damit die Datei unter 250 Zeilen bleibt. Keine Programmänderung.

## 0.2.1.183 – Box: Deckel mit Mikrofonhalter

- `hardware/box/cad/box2_gehaeuse.py`: `lid(L, "mikrofonhalter")` → `out/stl/box2_deckel_mikrofonhalter.stl` (+ STEP). Wie der bisherige Deckel; statt Schwanenhals-Ring, Bohrung und Mutter-Tasche eine Verstärkung (5 hoch, vorne 2 mm hinter der Auflageleiste) mit Durchführung 13 × 11 für die Dupont-Stecker und 2 Einschmelzmuttern M3 (Loch Ø4 × 6) für den Fuß. Fuß-Mitte 3 mm hinter der alten Schwanenhals-Mitte (Wand um die Muttern 4 mm). Rippen unverändert.
- Mikrofonhalter: Einschmelzmuttern auf 6 mm Tiefe wie im übrigen Gehäuse; STL neu.
- Test `tests/test_box2_deckel_mikrofon_021183.py`: außerhalb der Halter-Stelle geometrisch identisch zum Deckel, keine Kollision mit Unterteil/Pi/Lautsprecher/Tastenplatte, Maße passend zum Halterfuß, Lochgitter frei, Wand um die Muttern. Ansicht `ansichten/7_deckel_mikrofonhalter.png`, READMEs. Keine Programmänderung.

## 0.2.1.182 – Mikrofonhalter: Kopf, Arme und Kappe

- `hardware/mikrofon/cad/mikrofonhalter.py` Schritt 2: unterer Arm (50 mm, 30° nach hinten, Fuß mit 2 × M3), Reibgelenk (Gabel mit Achse M4, Gummischeiben), oberer Arm mit Kopf (Steckerschacht und Platinensitz wie die Prüfschablone) und Kappe mit Lochgitter. Arme als Halbschalen (Trennung y = 0), Kabel wird samt Steckern eingelegt; Kabelschlaufe unter dem Gelenk.
- Druckdateien in Drucklage (`out/stl`), Baugruppe (`out/step/mic_halter_baugruppe.step`), Vorschau `vorschau_halter.png`, README.
- Test `tests/test_mikrofonhalter_arme_021182.py`: Freigang −15…+60°, Kabelweg frei, Modul passt ohne Überschneidung, Platine liegt auf, Fußschrauben frei, Drucklage flach. Keine Programmänderung.

## 0.2.1.181 – Mikrofonhalter: Prüfschablone für den Kopf

- Neues Modell `hardware/mikrofon/cad/mikrofonhalter.py` (Schritt 1): Prüfschablone `mic_kopf_pruefschablone` (STL/STEP in `out/`) – Platinensitz Ø14,4 für das INMP441-Modul, darunter Schacht 11,34 × 8,42 × 19 für die 6 gesteckten Dupont-Stecker (Reihen 8 mm), unten offen; Druck aufrecht ohne Stützen.
- Test `tests/test_mikrofonhalter_kopf_021181.py`: Modul mit Steckern als Körper eingesetzt – keine Überschneidung, Platine liegt auf. README-Abschnitt, offene Punkte. Keine Programmänderung.

## 0.2.1.180 – Box: Vorgaben für den neuen Deckel mit Mikrofonhalter

- Offene Punkte: Deckel identisch zum jetzigen (6 Schraublöcher, Lautsprecher-Gitter, Lüftung), nur Schwanenhals-Aufnahme durch festen Mikrofonhalter ersetzt; Durchführung für die 6 Dupont-Stecker samt Kabel. Keine Programmänderung.

## 0.2.1.179 – Box: Mikrofonhalter – Richtung und Gelenk entschieden

- Offene Punkte: Arm zeigt zur Vorderseite (Tasten); Gelenk mit Reibung (M4, Rändelmutter mit Klemmteil, Gummischeibe), Rückfall feine Verzahnung. Alle Angaben für den Entwurf vorhanden. Keine Programmänderung.

## 0.2.1.178 – Box: Maße Mikrofonmodul für den Halter

- Offene Punkte: Platine Ø14 mm, Stiftreihen 8 mm Mitte–Mitte (gemessen). Keine Programmänderung.

## 0.2.1.177 – Box: Entwurf Mikrofonhalter nach Skizze des Nutzers

- Offene Punkte: Halter mit der Deckelplatte neu gedruckt, unterer Arm ca. 5 cm, Knickgelenk, oberer Arm ca. 6 cm mit Kopf; Kopf nimmt das Modul mit 6 Einzel-Dupont-Steckern ohne Löten auf. Vorschlag Halbschalen und Rastgelenk; offene Maße. Keine Programmänderung.

## 0.2.1.176 – Box: Anforderungen an den Mikrofonhalter gesammelt

- Offene Punkte: Kopf nimmt das kurze INMP441-Modul mit aufgesteckten Dupont-Steckern auf (17–18 mm unter der Platine), Kabel 95 mm ab Deckel bis Unterkante Stecker, Hals mit Neigegelenk; offene Fragen an den Nutzer. Gehäuse `box2` montiert. Keine Programmänderung.

## 0.2.1.175 – Box: Mikrofon am Schwanenhals – Befund und neuer Wunsch

- Gegenprobe am Pi (02.12.2026): Das funktionierende INMP441-Modul am langen Schwanenhals-Kabel macht den Verstärker stumm, ein loses 60-cm-Einzelkabel am BCLK-Verteiler nicht → Ursache ist das Kabelbündel, nicht die Platine. Ohne Mikrofon „schrappt“ der Ton am Verteiler; Vorschlag Widerstand 33–47 Ω direkt an Pin 12.
- Wunsch in den offenen Punkten: Schwanenhals entfällt, stattdessen kurzer Stiel mit in der Neigung verstellbarem Mikrofonkopf auf dem Gehäuse `box2` (Fragen an den Nutzer offen). Keine Programmänderung.

## 0.2.1.174 – Box: Vibration an Pin 26 funktioniert

- Am Pi bestätigt (02.12.2026): Das Vibrationsmodul an Pin 26 (GPIO7) vibriert bei PTT. Der Befund aus 0.2.1.173 war ein Bedienfehler – die Box vibriert nur bei PTT (Drücken/Loslassen), nicht bei anderen Tasten. Hinweis im Verdrahtungsplan.
- Offene Punkte: Meldung ins Journal, wenn der Vibrations-GPIO nicht belegt werden kann (bisher still). Keine Programmänderung.

## 0.2.1.173 – Box: Befund Vibration, Gegenprobe Mikrofon-Leitung

- Vibrationsmodul an Pin 26 (GPIO7) vibriert nicht, obwohl IN 3,3 V (`pinctrl set 7 op dh`) und VCC 5,1 V gemessen; keine Fehlermeldung, SPI aus. Verdacht Modul; Nutzer testet ein anderes.
- Offene Punkte: Gegenprobe für das lange Mikrofon (loses 40-cm-Litzenstück am BCLK-Verteiler) vor dem Puffer. Keine Programmänderung.

## 0.2.1.172 – Box: Ton und Mikrofon über I2S laufen

- Am Pi umgesetzt und geprüft (01.12.2026): Overlay **`dtoverlay=googlevoicehat-soundcard`** – eine Karte (`sndrpigooglevoi`) für Wiedergabe (MAX98357A) und Aufnahme (INMP441). `arecord` liefert die Stimme links (L/R auf Masse), Rohpegel aus der Nähe ca. 6 %; mit „Mikrofon-Lautstärke (dB)“ angehoben ist der Papagei-Test laut genug und sauber.
- Das Overlay hat keine Parameter und belegt **GPIO16** für SD_MODE (per `dtc` geprüft: `sdmode-gpios = <… 0x10 …>`). Das Vibrationsmodul ist deshalb von Pin 36 auf **Pin 26 (GPIO7)** umgezogen, `"vibration_gpio": 7` in der eigenen `keypad.local.json`. Die Vorgabe im Programm und in `keypad.example.json` ist noch 16 (offener Punkt, Programmänderung).
- Mikrofon: ein Modul mit kurzen Leitungen läuft am Takt-Verteiler; das Modul am 40-cm-Schwanenhals stört den Bit-Takt weiterhin (Puffer offen).
- `hardware/box/VERDRAHTUNG_PI4B.md` (Abhakliste mit Verteilern, Overlay, Pin-Tabelle), Zeichnungen, `docs/offene-punkte.md`; Tests angepasst/ergänzt. Keine Programmänderung.

## 0.2.1.171 – Box: Overlay `max98357a,no-sdmode` (PTT war blockiert)

- Befund am Pi (01.12.2026): Die Box meldete „Taste ptt (GPIO4) konnte nicht belegt werden: 'GPIO busy'“. Laut `/boot/firmware/overlays/README` steuert das Overlay `max98357a` ohne Parameter den SD_MODE-Anschluss über **GPIO4** – das ist die PTT-Taste (Pin 7). Abhilfe: `dtoverlay=max98357a,no-sdmode` (SD am Verstärker bleibt frei, Verstärker immer an).
- Gegenprobe Mikrofon: Ein zweites INMP441-Modul mit kurzen Leitungen am SCK-Verteiler stört den Verstärker nicht → Ursache 40-cm-Leitung oder erstes Modul.
- `hardware/box/VERDRAHTUNG_PI4B.md`, `docs/offene-punkte.md` angepasst; Test `tests/test_box_overlay_021171.py`. Keine Programmänderung.

## 0.2.1.170 – Box: Befund Mikrofon-Takt (SCK stört Verstärker)

- Am Pi gemessen (01.12.2026): Hängt die SCK-Litze des INMP441 am Bit-Takt (Pin 12), ist der MAX98357A sofort stumm; ohne sie läuft der Ton. WS an Pin 35 stört nicht. Kein Schluss (1,655 V mit und ohne), schon die Messspitze genügt; 47 Ω in SCK und eine zweite Masse (Pin 20 + 34) helfen nicht.
- `hardware/box/VERDRAHTUNG_PI4B.md` und `docs/offene-punkte.md`: Befund, Litzenfarben, Masse-Verteiler an Pin 20/34, Vorschlag Puffer 74HC125/74LVC125 an 3,3 V (Steckbrett-Test). Keine Programmänderung.

## 0.2.1.169 – Box: Ton über I2S läuft, Mikrofon vorerst abgeklemmt

- Am Pi bestätigt (01.12.2026): Overlay `dtoverlay=max98357a`, `aplay -l` zeigt `MAX98357A`, GPIO18–21 auf PCM (a0), `"quieter": 12` in der eigenen `keypad.local.json` korrigiert (stand noch auf 19). Empfang und Ansagen kommen aus dem Lautsprecher.
- Befund: Mit Mikrofon-Abzweig über Wago-Klemmen an BCLK/LRC (und angeschlossenem INMP441) kam nur ein kurzes „Pip“, ohne Mikrofon lief der Ton sofort. Ursache offen (Klemmenkontakt oder Mikrofon-Anschluss).
- `hardware/box/VERDRAHTUNG_PI4B.md`: 5 V für Verstärker und Vibrationsmodul über einen 5-V-Verteiler an Pin 2 (Stiftleiste, Pins gebrückt) statt Lötpunkt am Verstärker; Mikrofon als Stufe 2 mit eigener Abhakliste, erst Steckbrett-Test, dann Takt über Stiftleisten-Verteiler an Pin 12/35, keine Wago-Klemmen. Zeichnungen neu.
- Tests `test_box_steckplan_021168.py` und `test_box_i2s_verdrahtung_021164.py` angepasst. Keine Programmänderung.

## 0.2.1.168 – Box: Steckplan wie gebaut (Mikrofon, Verstärker, Vibration)

- `hardware/box/VERDRAHTUNG_PI4B.md`: neuer Abschnitt 5 „Steckplan zum Abhaken“. Jeder Pi-Pin hat genau ein Kabel; die gemeinsamen I2S-Taktleitungen und die 5 V fürs Vibrationsmodul zweigen **am Verstärker** ab (Lötpunkte BCLK ← Mikrofon SCK, LRC ← Mikrofon WS, Vin ← Vibration VCC) statt über Y-Kabel.
- Neue Belegung: Mikrofon INMP441 VDD Pin 1, GND **Pin 14**, SD Pin 38, L/R **Pin 39**; Masse der Tasten **Pin 9** (wie gebaut); Vibration GND **Pin 30**, VCC (5 V) am Verstärker-Vin. Tastatur und Lüfter unverändert, „− leiser“ auf Pin 32 bestätigt.
- Warnung im Plan: `--box-selftest` vorerst nicht benutzen (alte Tastenliste belegt GPIO19 = I2S-Wort-Takt, Lautsprecher-Test fest über USB-Soundkarte); Reparatur als Punkt in `docs/offene-punkte.md`.
- Zeichnungen neu erzeugt. Test `tests/test_box_steckplan_021168.py`, Test 0.2.1.164 an den Abzweig angepasst. Keine Programmänderung.

## 0.2.1.167 – Arbeitsweise: `main` als einziger Stand, offene Punkte gekürzt

- `CLAUDE.md`, Abschnitt „Git": Jede Sitzung holt beim Start `origin/main`, vergibt die Versionsnummer erst direkt vor dem Commit aus `origin/main` und bringt jeden fertigen Schritt selbst nach `main` (vorher `main` zusammenführen, nie force-push). Thema fertig → Sitzung beenden; `docs/offene-punkte.md` kurz halten. Die alte Regel „nicht auf `main`" entfällt.
- `docs/offene-punkte.md` von 345 auf ca. 200 Zeilen: Verlauf des Box-Gehäuses und die lange I2S-Notiz auf die gültigen Fakten verdichtet (Verweise auf Verdrahtungsplan und CAD-README); vollständige Fassung in Git.
- Test `tests/test_arbeitsweise_021167.py`. Keine Programmänderung.

## 0.2.1.166 – Mikrofongehäuse INMP441 übernommen

- Zweig `ccr-4ba6abf0-m14s9e` zusammengeführt: CAD für das Mikrofongehäuse am Schwanenhals (`hardware/mikrofon/cad/`, Sockel, Ring, Kappe, Prüfschablone, Vorschau), Tests `test_mikrofon_gehaeuse_021163.py` und `test_mikrofon_ueberhang_021164.py`. Die Einträge 0.2.1.163–0.2.1.165 dieses Zweigs stehen unten als „Mikrofon-Zweig“ (Nummern doppelt vergeben).
- Offene Punkte: Mikrofon-Anschluss am Pi folgt dem Verdrahtungsplan 0.2.1.164 (Wiedergabe über MAX98357A, nicht mehr USB-Soundkarte). Keine Programmänderung.

## 0.2.1.164 – Box: Ton über I2S (MAX98357A), Taste „leiser" auf GPIO12; Zweige zusammengeführt

- Parallel-Zweige übernommen: Verdrahtungsplan (`claude/focused-wright-cyhxwh`, 0.2.1.163), Gehäuse-Neuentwurf `box2` (`claude/zen-thompson-f7hq48`, 0.2.1.106–0.2.1.111, im CHANGELOG als „Gehäuse-Zweig“ markiert) und das Konzept Mikrofongehäuse INMP441 (`ccr-4ba6abf0-m14s9e`).
- Verdrahtungsplan `hardware/box/VERDRAHTUNG_PI4B.md` und Bilder auf den neuen Stand: I2S-Verstärker MAX98357A (Vin Pin 2, GND Pin 20, LRC Pin 35, BCLK Pin 12, DIN Pin 40; SD/GAIN frei) statt PAM8302; Mikrofon Stufe 1 weiter an der USB-Soundkarte (nur rote Buchse), Stufe 2 INMP441 (VDD Pin 1, GND Pin 9, SCK Pin 12, WS Pin 35, SD Pin 38). Umbau-Reihenfolge und Overlay `dtoverlay=max98357a`.
- Taste „− leiser" von GPIO19 (Pin 35, jetzt I2S-Wort-Takt) auf **GPIO12 (Pin 32)**: Vorgabe im Programm (`DEFAULT_GPIO`) und `config/keypad.example.json`. Eigene `keypad.local.json` mit `"quieter": 19` auf 12 ändern.
- 13-Tasten-Entwurf im Box-Konzept als überholt markiert. Test `tests/test_box_i2s_verdrahtung_021164.py` (u. a. keine Taste auf GPIO18–21).

## 0.2.1.165 (Mikrofon-Zweig) – Mikrofongehäuse: Mutter von oben, Platinensitz im Ring

- Bambu Studio meldete beim Sockel weiter „Fliegender Träger“: die Brücke über dem seitlichen Mutter-Einschub.
- Neuer Aufbau ohne Brücke: Die Mutter wird von oben eingelegt (Kabelraum Ø16,9 > Mutter über Eck). Der Platinensitz Ø14,4 mit 0,7 mm Auflage ist jetzt ein eigener Ring (`mic_ring`, Ø18 × 2), der auf einer Stufe oben im Sockel liegt. Alle Querschnitte im Sockel werden nach oben nur größer.
- Sockel Ø21,6, Kappe Ø24,7 × 17,3 (vorher 23,1). Die Prüfschablone Platine entfällt, der Ring übernimmt ihre Aufgabe.
- Tests angepasst: kein Teil hat noch eine Fläche steiler als 45°, auch der Sockel nicht. Keine Programmänderung.

## 0.2.1.164 (Mikrofon-Zweig) – Mikrofongehäuse: druckt ohne Stützen

- Bambu Studio meldete bei `mic_pruef_mutter` „Fliegender Träger“ (1 mm Decke über der Muttertasche, an den Ecken 1,8 mm waagerechter Überhang).
- Prüfschablone Mutter jetzt oben offen (7,3 hoch). Im Sockel geht die Muttertasche unter 45° in den Kabelraum über.
- Rastwulst, Rastrille und Tastrille mit 45°-Flanken statt rechteckig. Übrig bleibt nur die Brücke über dem seitlichen Mutter-Einschub im Sockel (14,3 mm, beidseitig aufgelegt).
- Test `tests/test_mikrofon_ueberhang_021164.py` prüft alle Teile in Druckorientierung auf Flächen steiler als 45°. Keine Programmänderung.

## 0.2.1.163 (Mikrofon-Zweig) – Box: Mikrofongehäuse für das INMP441 am Schwanenhals

- Neues CAD-Modell `hardware/mikrofon/cad/mikrofon_gehaeuse.py` (STL/STEP in `out/`, README mit Druck und Montage, Vorschau `vorschau_schnitt.png` und SVG-Ansichten über `vorschau.py`). Außen Ø23,1 × 17,3 mm.
- Sockel: 2 mm Boden mit Loch für M10×1, Muttertasche SW14 mit seitlichem Einschub (Boden klemmt zwischen Mutter und Endhülse), Kabelraum Ø13, runder Platinensitz Ø14,4 mit 0,7 mm Auflage (Lötaugen bleiben frei).
- Kappe: Hülse über den Sockel, 19 Löcher Ø1,5, Platz für Schaumstoff (Windschutz, drückt die Platine an), Rippe gegen Verdrehen, Rastwulst, Tastrille an der Sprechseite.
- Zwei Prüfschablonen (Mutter/Gewinde, Platinensitz). Maße gemessen: Platine Ø14 × 1,0 (mit Mikrofon 2,0), Gewinde 8 lang, Mutter SW14 × 5, Kabelbohrung Ø6,5.
- Entscheidung: Das INMP441 wird per I2S am Pi angeschlossen; Umbelegung der Pins und Software folgen als eigener Schritt (`docs/offene-punkte.md`). Test `tests/test_mikrofon_gehaeuse_021163.py`. Keine Programmänderung.

## 0.2.1.163 – Box: Verdrahtungsplan für den Raspberry Pi 4B

- Neu `hardware/box/VERDRAHTUNG_PI4B.md`: alle Anschlüsse der gebauten Box an einem Ort – Strom (USB-C, Kabelklemme), Lüfter (Pin 4/6), USB-Soundkarte (grün/rot), Mikrofon, Verstärker PAM8302 und Lautsprecher, Vibrationsmodul, 12 Tasten mit physischem Pin, BCM-GPIO und Spalte für die Kabelfarbe, gesamte 40-polige Leiste, Konfiguration, Zusammenbau-Reihenfolge, offene Punkte.
- Zeichnungen `verdrahtung_uebersicht.svg/.png` und `verdrahtung_pinleiste.svg/.png`, erzeugt mit `hardware/box/verdrahtung_zeichnen.py`.
- Verweise aus `docs/CARENDMR_BOX_KONZEPT.md` und `hardware/box/cad/README.md`. Test `tests/test_box_verdrahtung_021163.py`. Keine Programmänderung.

## 0.2.1.111 (Gehäuse-Zweig) – Box-Deckel: Schwanenhals-Mutter eingelassen

- Der gelieferte Schwanenhals hat nur 20 mm Gewinde M10×1 mit Anschlag oben; mit der bisherigen 8,5 mm dicken Verstärkung und einer Mutter darunter reichte das nicht.
- Die Mutter (SW 14, 5 hoch) sitzt jetzt in einer Sechskant-Tasche von unten in der Verstärkung (SW 14,3, 5,5 tief), darüber bleiben 3 mm Deckel. Das Gewinde belegt nur noch 8 mm. Die Tasche verhindert das Mitdrehen der Mutter.
- Außenmaße, Lage und Rippen unverändert; Deckel weiterhin ohne Stützen (Oberseite aufs Druckbett), geprüft ohne schwebende Inseln. Unterteil unverändert (0.2.1.110).

## 0.2.1.110 (Gehäuse-Zweig) – Box-Unterteil ohne schwebende Regionen

- Bambu Studio meldete für `box2_unterteil.stl` schwebende Regionen: Die Spitzen der angeschrägten Deckelhalter an der Podest-Vorderwand reichten unter die Oberkante der Einschiebeöffnung, und der hintere linke Eckhalter verlor durch die Wandtasche am Pi den Kontakt zur Wand.
- Halter an der Vorderwand kürzer (enden über der Öffnung), Eckhalter 6 statt 7 hoch, Wandtaschen am Pi nur so hoch wie nötig und oben 45° angeschrägt.
- Neuer Test prüft das Unterteil schichtweise auf schwebende Inseln (findet die alten Fehlerstellen, am neuen Stand keine). Deckel unverändert.

## 0.2.1.109 (Gehäuse-Zweig) – Box-Neuentwurf: Unterteil und Deckel (zur Ansicht)

- `hardware/box/cad/box2_gehaeuse.py`: Unterteil und Deckel für den Pi 4B hinten links, Lage und Öffnungen wie die geprüfte Schablone (`box2.py`, Säulen und Öffnungen jetzt gemeinsam in `pi_mount`). Außen 145 × 210 × 45 (bisher 221 × 52).
- Wände 3 mm (Tastenteil 2,5, an den Pi-Anschlüssen 2), Auflage für Tastenplatte und Deckel als schmale, unten 45° angeschrägte Leiste.
- Podest-Vorderwand unten offen (bis 30 mm Höhe, 119 mm breit, Ecken gerundet): Pi mit gesteckten Kabeln von vorne einschieben. Keine Säulen im Schiebeweg, Deckelschrauben in 6 hängenden Haltern.
- Rechts Platz für Lautsprecher (unter dem Lochgitter), MAX98357A und Vibrationsmodul; Lüftergitter über dem Pi, Schlitze in rechter Wand und Rückwand. Schwanenhals vorne Mitte im Deckel, Verstärkung frei von der Auflage, M10-Mutter vor der GPIO-Leiste.
- Ansichten (PNG) in `hardware/box/cad/ansichten/`. Noch nicht gedruckt – erst nach Freigabe.

## 0.2.1.108 (Gehäuse-Zweig) – Box-Neuentwurf: Prüfschablone

- Neuer Entwurf `hardware/box/cad/box2.py`: Pi 4B in der hinteren linken Ecke, alle Anschlüsse von außen erreichbar (Rückwand USB-C, 2 × Micro-HDMI, A/V; linke Wand 4 × USB, Ethernet). Der Pi ist diesmal echt um 180° gedreht (nicht gespiegelt), ein Test prüft die Lage jeder Kante.
- Erster Schritt: **Prüfschablone** `box2_pruefschablone.stl` (94 × 64,5 × 30) – Bodenstück mit vier Säulen für M2,5-Einschmelzmuttern und je einem Stück linker Wand und Rückwand mit den Anschlussöffnungen. Zum Anprobieren vor dem großen Druck.

## 0.2.1.107 (Gehäuse-Zweig) – Box-Deckel schließt

- Die Verstärkung für den Schwanenhals unter dem Box-Deckel reichte 2 mm über die Auflagekante der Podest-Vorderwand; der Deckel ließ sich nicht schließen. Sie sitzt jetzt 4 mm weiter hinten (2 mm Abstand zur Kante). Neuer Test: Deckel und Unterteil dürfen sich nirgends überschneiden. Neues `box_deckel.stl`.

## 0.2.1.106 (Gehäuse-Zweig) – Box-Gehäuse: Lüftungsschlitze offen

- Die Lüftungsschlitze in der linken Seitenwand und der Rückwand des Box-Unterteils gingen nur 3,5 mm tief; die Wand ist dort aber 5,5 mm dick (Auflagekante), innen blieb eine geschlossene Haut. Sie gehen jetzt ganz durch. Neues `box_unterteil.stl`.

## 0.2.1.162 – Box: Raspberry Pi 5 als Option vermerkt

- `docs/offene-punkte.md` (Ideen / später) und `docs/CARENDMR_BOX_KONZEPT.md`: Pi 5 als Ausweichoption, falls der Pi 4B nicht reicht (Leistung, Ein/Aus-Taster J2; Netzteil, Kühlung, Gehäuse-Anpassung). Zielgerät bleibt der Pi 4B.
- Test in `tests/test_box_zielgeraet_021161.py` ergänzt. Keine Programmänderung.

## 0.2.1.161 – Box: Raspberry Pi 4B als Zielgerät festgelegt

- Entscheidung in `docs/CARENDMR_BOX_KONZEPT.md` und `docs/offene-punkte.md`: Zielgerät der CarenDMR-Box ist der Raspberry Pi 4B. Der Zero 2 W ist kein Ziel mehr (zu wenig Rechenleistung und RAM für Piper, Codec-Emulation und Web-Verwaltung); höchstens später als Experiment für eine abgespeckte Mini-Box.
- Test `tests/test_box_zielgeraet_021161.py`. Keine Programmänderung.

## 0.2.1.160 – Offene Punkte aufgeräumt

- `docs/offene-punkte.md` neu gegliedert: Stand in Kürze, Tests am Pi, Box-Software (mit Reihenfolge), Hardware, FM-Funknetz, Desktop/Release, Entscheidungen, Ideen. Erledigte Versionsgeschichte entfernt (steht im CHANGELOG), überholte Einträge bereinigt.
- Notizen von zwei Parallel-Zweigen übernommen: Display/Drehgeber/Portexpander für die Box (`claude/relaxed-cray-mnol1i`) und Analyse weiterer Digitalnetze (`claude/blissful-faraday-qigm4s`).
- Test `tests/test_offene_punkte_021160.py` prüft Version und Gliederung der Datei. Keine Programmänderung.

## 0.2.1.159 – Box-Gehäuse (Pi 4B) und Tastenfeld-Blende nach main übernommen

- Der Zweig `claude/zen-thompson-f7hq48` (CAD für Tastenfeld-Blende und Box-Gehäuse für den Raspberry Pi 4B) ist mit dem aktuellen Stand zusammengeführt. Keine Programmänderung.
- Hinweis: Die Nummern 0.2.1.104 und 0.2.1.105 unten (Gehäuse-Zweig) sind auch im Software-Zweig vergeben; die Einträge stehen hier zur Nachverfolgung.

## 0.2.1.105 (Gehäuse-Zweig) – CarenDMR-Box: Gehäuse für den Raspberry Pi 4B

- Neues CAD-Modell `hardware/box/cad/box_gehaeuse.py` (STL/STEP in `out/`). Vorne unverändert wie das Tastenfeld-Gehäuse (145 breit, vorne 20 hoch, 7° Schräge, gleiche Tastenplatte und Blende), das Podest hinten 105 statt 45 tief (gesamt 221 × 145 × 52).
- Pi 4B auf 4 Säulen mit M2,5-Einschmelzmuttern (Lochbild laut offizieller Maßzeichnung), USB-C nach hinten, GPIO nach vorne, Platz für die SD-Karte; Lochgitter über dem Lüfter und Lüftungsschlitze.
- USB-C-Stromkabel: Öffnung, durch die der Stecker (12 × 6) passt, und aufgeschraubte Kabelklemme mit Schlitz als Zugentlastung.
- Tastenplatte und Blende des Tastenfelds werden mit eingebauten Schaltern weiterverwendet (nicht neu drucken).
- USB-Soundkarte in einer Klemmhalterung mit Rastnasen unter der Tastenplatte; Lautsprecher-Lochgitter wie beim Tastenfeld; Halterung für den Schwanenhals (M10×1, 40 cm) vorne Mitte im verstärkten Deckel, 6 Deckelschrauben.

## 0.2.1.104 (Gehäuse-Zweig) – Tastenfeld: Blende über den Tasten

- Neues Teil `blende` im CAD-Modell des Tastenfelds (`hardware/keypad/cad/tastenfeld.py`, STL/STEP in `out/`): liegt auf der Tastenplatte und verdeckt die Schalter unter den Kappen, wie der Rahmen einer normalen Tastatur.
- Öffnungen je Tastengruppe (Kappe 18 + 2 × 0,8 Spiel), 6 mm hoch nach Messung (Kappen-Unterkante 5 mm über der Platte), Kanten angefast, Orientierungsnoppe vorne Mitte. Befestigung mit 4 × M3 × 10 Zylinderkopf, versenkt, in die vorhandenen Einschmelzmuttern.
- Das CAD-Modell, die Firmware-Dateien und das Tastenfeld-Konzept sind vom Zweig `claude/lucid-dirac-3b4o0u` übernommen (nur `hardware/keypad/` und `docs/TASTENFELD_KONZEPT.md`; der `KeypadService` in CarenDMR noch nicht).

## 0.2.1.158 – Box: Audio-Einstellungen überleben Neustart + Ansagen bei AGC lauter + WLAN-Ansage mit Piper

- **AGC und Empfangslautstärke werden beim Start angewendet** (vorher nur AGC geladen, Lautstärke fiel nach dem Neustart auf 100 % zurück). `run_box_keypad` liest beim Start `BoxAudioSettings` und setzt AGC **und** Lautstärke. (Die Bedienungs-Einstellungen – Signaltöne, Talkgroup-/Rufzeichen-Ansage, Lautstärke-Stufen, Update-Rhythmus, Ansagetempo – wurden schon immer bei jedem Start aus `keypad.local.json` gelesen.)
- **Ansagen bei AGC an lauter/gleichmäßig**: Ist AGC eingeschaltet, werden auch Tasten-Ansagen und Töne auf ein kräftiges, einheitliches Niveau gehoben (Spitzenwert-Normalisierung je Ansage), damit sie nicht leiser sind als der angeglichene Empfang. Bei AGC aus bleiben sie natürlich. Parameter `ANN_TARGET_PEAK`/`ANN_MAX_GAIN` in `box/audio_output.py`.
- **WLAN-Ansagen mit der schönen Stimme**: Onboarding- und WLAN-Datei-Ansagen nutzen jetzt Piper (bei Bedarf nachgeladen) statt des roboterhaften espeak; espeak bleibt nur Rückfall. Kein Ladeaufwand auf normalen Boots (nur wenn eine WLAN-Meldung ansteht).
- Tests: `tests/test_box_agc_021150.py` (Ansage-Leveling), bestehende Audio-/Onboarding-Tests grün.

## 0.2.1.157 – Box: sudoers-Regel für nmcli/systemctl (WLAN-Onboarding in Produktion)

- `install_box_service.sh` legt jetzt `/etc/sudoers.d/carendmr-box` an: der Box-Benutzer darf `nmcli` und `systemctl` **ohne Passwort** ausführen (validiert mit `visudo`). Nötig, weil der Dienst als normaler Benutzer läuft und sonst `sudo nmcli` (Hotspot/Verbinden) und `sudo systemctl` (Neustart/Herunterfahren) ein Passwort verlangen würden → WLAN-Onboarding und Shutdown scheiterten im Hintergrund. Nach `git pull` einmal `sudo bash packaging/install_box_service.sh` erneut ausführen.

## 0.2.1.156 – Box: Onboarding-Test-Schalter `--force`

- `python main.py --box-onboarding --force` startet den Einrichtungs-Hotspot + die Setup-Seite **auch bei bestehendem WLAN** – zum gefahrlosen Testen des ganzen Ablaufs (ohne frische Karte). Entscheidungslogik als testbare Funktion `should_start_hotspot` herausgezogen.

## 0.2.1.155 – Box: WLAN-Onboarding Stufe 2a (automatischer Hotspot + Setup-Seite)

Der gewünschte Hauptweg: anstecken, einschalten – ist kein WLAN da, richtet man von außen über den Hotspot ein (kein Aufschrauben/SD-Karte nötig).

- Neues Modul `carendmr/box/onboarding.py`. Beim Start wartet die Box bis zu ~45 s auf ein bekanntes WLAN; ist dann keins verbunden, öffnet sie automatisch den Hotspot „CarenDMR-Setup" (WPA, Passwort `carendmr`), sagt die Anleitung an (espeak) und serviert eine **passwortfreie** Setup-Seite unter `http://10.42.0.1:8080` (Schutz = WPA-Passwort des Hotspots).
- Setup-Seite: Heim-WLAN auswählen (mit Liste der gefundenen Netze) + Passwort → die Box verbindet sich, meldet per Ansage „Mit WLAN … verbunden" und beendet den Hotspot. Bei Fehler Ansage + Hotspot bleibt offen zum erneuten Versuch.
- Eingehängt am Start von `run_box_keypad` (nach dem Datei-Rückweg); bei vorhandenem WLAN kehrt es sofort zurück. Auch als Kommando `python main.py --box-onboarding`.
- Testbare Kernfunktionen (`wait_for_connection`, `parse_setup_form`, `setup_page_html`, `handle_setup_submission`); der HTTP-Server ist nur die Hülle. Tests: `tests/test_box_onboarding_021155.py`.
- Der SD-Karten-Datei-Weg (0.2.1.152) bleibt als Notnagel. Noch zu prüfen am Pi: echter Hotspot-/Reboot-Test (Persistenz; netplan-Befund).

## 0.2.1.154 – Box: WLAN-Datei – schon verbundenes Netz nicht neu verbinden

- `apply_boot_wifi_file` prüft jetzt `WifiManager.current_ssid()`: Ist die Box bereits mit genau dem Netz aus der Datei verbunden, wird **nicht** neu verbunden (kein kurzer Verbindungs-Reset, kein Doppelprofil), nur die Datei entfernt und „Schon mit WLAN … verbunden" gemeldet. Behebt den SSH-Abbruch beim Test, während man schon im selben WLAN hängt. Auf frischer Karte / ohne Netz unverändert (normales Verbinden). Tests ergänzt.

## 0.2.1.153 – Box: WLAN-Verbinden robust (behebt „key-mgmt: property is missing")

- `WifiManager.connect` verbindet jetzt über ein eigenes NM-Profil `carendmr-<SSID>` mit **explizit** gesetzter Verschlüsselung (`wifi-sec.key-mgmt wpa-psk` + `wifi-sec.psk`), statt `nmcli device wifi connect …`. Das behob den Fehler „802-11-wireless-security.key-mgmt: property is missing" (trat am Pi auf, u. a. wenn für die SSID schon ein Profil existiert). Ein bestehendes Profil der SSID wird nie angefasst; nur ein eigenes Altprofil wird vorher entfernt. Offenes Netz (leeres Passwort) ohne Verschlüsselung; bei Fehler wird das halbe Profil wieder gelöscht. Tests angepasst.

## 0.2.1.152 – Box: WLAN-Sicherheitsnetz – PC-editierbare WLAN-Datei auf der Boot-Partition

Damit man sich beim WLAN-Einrichten nie aussperrt (kein LAN/Monitor nötig): eine WLAN-Datei auf der **bootfs**-Partition (FAT, am Windows/Mac-PC editierbar).

- Datei `carendmr-wlan.txt` auf der Boot-Partition (`/boot/firmware/…`, ältere Images `/boot/…`) mit SSID + Passwort – entweder `SSID=…`/`PASSWORT=…` (auch mit `:`) oder einfach zwei Zeilen (Netzname, Passwort). Passwort darf leer sein (offenes Netz).
- Die Box liest die Datei **früh beim Start**, verbindet per `nmcli` und **löscht sie bei Erfolg** (Passwort nicht im Klartext lassen). Bei Fehler bleibt die Datei liegen (zum Korrigieren) + Ansage. Kein Eingriff, wenn keine Datei da ist.
- Neu: `WifiManager.connect`, `parse_wifi_file`, `apply_boot_wifi_file`; Aufruf am Start von `run_box_keypad` (best effort) und als Kommando `python main.py --box-wifi-apply-file`. Tests: `tests/test_box_wifi_file_021152.py`.

## 0.2.1.151 – Box: WLAN-Onboarding Stufe 1 (Erkennung, Hotspot, Ansage)

Erste, bewusst **gefahrlose** Stufe des WLAN-Onboardings – die Bausteine, noch nicht automatisch beim Boot. Neues Modul `carendmr/box/wifi.py` mit `nmcli` hinter einem injizierbaren Runner (ohne echtes WLAN testbar).

- Drei von Hand startbare Kommandos:
  - `python main.py --box-wifi-status` – zeigt verbunden/Konnektivität/sichtbare Netze, **ändert nichts** (zum Prüfen der Erkennung am Pi).
  - `python main.py --box-wifi-hotspot` – öffnet den Einrichtungs-Hotspot „CarenDMR-Setup" (WPA, Passwort `carendmr`) **nur, wenn kein WLAN aktiv ist** (bestehende Verbindung wird nicht getrennt), sagt die Anleitung an (espeak, best effort) und nennt Adresse `http://10.42.0.1:8080`.
  - `python main.py --box-wifi-hotspot-stop` – schließt den Hotspot wieder.
- Ansagetext `hotspot_announcement()` (SSID, Passwort, Adresse hörbar), Erkennung `WifiManager.is_connected/scan_ssids/hotspot_active`.
- Noch **nicht** in den Boot-Ablauf verdrahtet (kommt in Stufe 2/3), damit nichts automatisch die Verbindung umschaltet. Tests: `tests/test_box_wifi_021151.py`.

## 0.2.1.150 – Box: AGC (automatische Lautstärke-Angleichung) im Web schaltbar + kräftiger

- **Web-Schalter**: Unter „Audio" lässt sich die automatische Lautstärke-Angleichung (AGC) des Empfangs **an-/abschalten** (Standard an). Wirkt **sofort** (bei laufendem Funk) und bleibt gespeichert (`config/audio_send.local.json`, `agc_enabled`). Der Funkkern übernimmt die Einstellung auch beim Start.
- **Kräftiger eingestellt** (nur Box, der PC-`BufferedPcmOutput` bleibt unverändert): Der Verstärkungsbereich der RX-AGC ist weiter (0,3–6,0 statt 0,35–4,0), damit sehr leise Stationen hörbar angehoben und sehr laute abgesenkt werden – ein Lautstärke-Wert passt dann für beide. Laute werden schneller abgesenkt (kein kurzer „Knall" beim Stationswechsel). Parameter zentral in `box/audio_output.py` (`AGC_*`).
- Neu: `BoxOperation.set_agc_enabled`/`agc_enabled`, `BoxAudioSettings.agc_enabled`. Tests: `tests/test_box_agc_021150.py`.

## 0.2.1.149 – Box: Kontakte automatisch aktualisieren + Rufzeichen im Buchstabieralphabet

- **Automatisches Kontakt-Update**: Die Box prüft im Hintergrund das Alter der RadioID-Kontaktdaten und lädt sie bei Fälligkeit neu – **ohne den Funk zu blockieren**. Vorher Ansage „Ich lade die Kontaktdaten, das kann einen Moment dauern", danach „Kontaktdaten sind geladen" bzw. bei Fehler „… Kontakt-Server ist nicht erreichbar. Ich arbeite mit dem bisherigen Stand weiter." Rhythmus in der Web-App unter „Bedienung" einstellbar (Standard **wöchentlich**; 14/30 Tage oder „nie"). Prüft kurz nach dem Start (15 s Vorlauf) und danach täglich.
- **Rufzeichen im Buchstabieralphabet**: In den Sprach-Ansagen („Wer war das?", „zuletzt gehört") wird das Rufzeichen per NATO/ICAO buchstabiert, z. B. „DL4FCT" → „Delta Lima 4, Foxtrot Charlie Tango" (Ziffern als Zahl, kleine Pause nach der Regionsziffer). Web-Einstellung „Rufzeichen-Ansage: Buchstabieralphabet (Standard) / Kurzform". Gilt nur für die Ansagen; der Web-Monitor zeigt das Rufzeichen normal.
- Neue Bausteine: `phonetic_callsign()` und erweitertes `spoken_station(..., phonetic=)` (`box/keypad/actions.py`), `contact_update_due()` (`box/keypad/contact_update.py`), `BehaviorConfig.callsign_phonetic`/`contact_update_days`, Hintergrund-Thread im Runner. Tests: `tests/test_box_autoupdate_phonetic_021149.py`.

## 0.2.1.148 – Box: Kontaktauflösung, „Wer war das?" und Web-Monitor (A→B→C)

Einmal gebaut, mehrfach genutzt: Rufzeichen/Name/Land aus der RadioID-Kontaktdatenbank dienen jetzt sowohl der Tasten-Ansage als auch dem Web-Monitor.

- **A) Web „Kontakte"**: Neue Seite aktualisiert die Kontaktdatenbank (Quelle RadioID.net, `ContactService.update()`), zeigt Anzahl und Stand. Fehler (z. B. kein Internet) werden im Klartext gemeldet. Braucht Host `radioid.net`.
- **B) Taste „Wer war das?" (X kurz)**: Sagt an, wer gerade spricht („Es spricht EA1JAX, Jose, Spanien.") bzw. zuletzt gehört wurde („Zuletzt gehört: …, vor 20 Sekunden.") – aus `CurrentCall`/QSO-Historie. Vorher nur Platzhalter.
- **C) Web „Monitor"**: Aktuelle Station (barrierefrei in einer `aria-live`-Region) und „zuletzt gehört" aus der Historie. Aktualisiert sich per JSON-Polling (`/monitor?data=1`) ohne störendes Neuladen. Der laufende Funkkern wird in die Web-App gereicht (`make_server(receive_service=…)`), damit der aktuelle Sprecher live erscheint; ohne laufenden Funk (reines `--box-web`) zeigt der Monitor die gespeicherte Historie.
- Neue Navigationspunkte „Monitor" und „Kontakte". Tests: `tests/test_box_contacts_monitor_021148.py`.

## 0.2.1.147 – Box: Großer Kreis kurz = Empfang stummschalten (jede Taste hebt auf)

- **Großer Kreis kurz drücken** schaltet jetzt den **Empfang stumm** (nur RX; Ansagen bleiben hörbar), nochmal kurz drücken hebt wieder auf. Ansage „Empfang stumm." / „Empfang wieder an.".
- **Jede andere Taste hebt die Stummschaltung automatisch auf** (ohne Extra-Ansage) und führt dann ihre normale Funktion aus. So wundert man sich nach z. B. einem Talkgroup-Wechsel nicht, warum nichts zu hören ist.
- Technisch: eigene Nutzer-Stummschaltung (`set_user_muted`) getrennt vom kurzen Ducking während einer Ansage; läuft über den einen Audio-Ausgang (0.2.1.143). Lang (3 s Herunterfahren) und Dreifachklick (Web-Verwaltung) der Kreis-Taste bleiben.
- Gestenerkennung: Eine Dreifachklick-Taste holt einen Einzeltipp jetzt als „kurz" nach (vorher verworfen), damit der Kreis eine Kurzfunktion bekommt; Doppeltipp weiterhin nur bei Tasten mit Doppel-Funktion.
- Tests erweitert (`test_keypad_gestures_021117.py`, `test_keypad_actions_021118.py`): Umschalten, stilles Aufheben durch andere Tasten, Reihenfolge (erst aufheben, dann Aktion).

## 0.2.1.146 – Box: Info-Ansage nennt die Lautstärke-Stufe (nicht krumme Prozente)

- Die Info-Taste sagte die Lautstärke bisher als rohen Prozentwert („Lautstärke 280 Prozent"), die Lauter/Leiser-Tasten dagegen als Stufe („Lautstärke 7"). Jetzt sagt auch die Info-Ansage die **Stufe 1–10** – einheitlich und verständlich.

## 0.2.1.145 – Box: Piper resident (Modell einmal laden → Ansagen ~halb so langsam)

- **Ursache der ~3 s Verzögerung pro Ansage:** Die Box startete bei jeder Ansage einen neuen `piper`-Prozess, der das 63-MB-Modell **jedes Mal neu lud**. Messung am Pi 4: Modell laden **1,53 s**, Synthese „warm" **1,33 s** – das Laden war also fast die Hälfte und völlig unnötig wiederholt.
- **Fix:** Neue `ResidentPiperVoice` nutzt die **Python-API** von `piper` (`PiperVoice.load` → `synthesize`) und hält das Modell **einmalig** im Speicher. Damit entfällt das wiederholte Laden; es bleibt nur die eigentliche Synthese (~1,3 s auf dem Pi). Löst zugleich das PATH-Problem (kein `piper`-Kommando mehr nötig, das der Dienst ohne aktiviertes venv nicht fand).
- Modell wird beim Start **einmal** geladen (das ist zugleich der Selbsttest); klappt es nicht → espeak-ng als Rückfall, Grund im Log. Eine fehlgeschlagene Einzel-Synthese wird geloggt statt stumm verschluckt.
- Audio geht über denselben einen Ausgang (0.2.1.143): `synthesize` liefert `AudioChunk` (float + `sample_rate`), die direkt in die Ansage-Lane des Mischers gehen.
- Ersetzt den CLI-Aufruf samt venv-Suche/CLI-Selbsttest aus 0.2.1.144. Neue Tests `tests/test_box_piper_resident_021145.py` (Loader einspritzbar, ohne echtes piper).
- Noch schneller möglich (bei Bedarf): kleineres Modell `de_DE-thorsten-low` oder feste Ansagen vorrendern.

## 0.2.1.144 – Box: Piper robust auswählen (venv-Kommando + Selbsttest, nie stumm)

- `build_voice` sucht das `piper`-Kommando jetzt zuerst **im venv der laufenden Python** (`.venv/bin/piper`). Grund: Der Box-Dienst startet mit `.venv/bin/python` ohne aktiviertes venv, daher ist `piper` nicht im PATH – ein bloßer Aufruf wäre fehlgeschlagen und die Ansage wäre stumm geblieben.
- Vor der Nutzung macht die Box einen **einmaligen Piper-Selbsttest** (erzeugt kurz ein WAV mit „Test"). Klappt er → Piper. Klappt er nicht → **espeak-ng als Rückfall**, und die genaue Fehlermeldung (z. B. eine abweichende CLI) landet im Log. So wird die Box nie stumm.
- Log-Meldung „Piper-Stimmmodell nicht gefunden" nennt jetzt den **geprüften Pfad**, damit ein falscher Pfad (z. B. Platzhalter `<benutzer>` statt echtem Benutzernamen) sofort auffällt.
- Neue Tests `tests/test_box_piper_selection_021144.py` (Binary-Suche, Selbsttest ok/fehlgeschlagen/fehlend, Rückfall-Logik).
- Hinweis: Der Piper-Modellpfad steht in `config/keypad.local.json` (am Pi, nicht im Repo); er muss auf echte Dateien zeigen (siehe `docs/CARENDMR_BOX_PI_EINRICHTUNG.md` 8.3).

## 0.2.1.143 – Box: EIN Audio-Ausgang (verzerrter Empfang / stotternde Ansagen behoben)

- **Ursache (durch Vergleich mit der stabilen PC-Version gefunden):** Die PC-Version hat genau EINEN Ausgabestrom; mehrere Töne mischt der Betriebssystem-Mixer. Der Raspberry Pi hat keinen OS-Mixer. Die Box öffnete bisher ZWEI konkurrierende Ströme auf der einen USB-Karte – den Dauerstrom für den Empfang und für jede Ansage/jeden Ton einen zweiten `sd.play()`-Strom. Beide hingen über ALSA-`dmix` an derselben Karte; unter Last (trennen/verbinden/Codec-Anlauf) schaffte `dmix` es nicht, beide rechtzeitig zu füllen → mal verzerrter/„zeitlupiger" Empfang, mal stotternde Ansage. Ein Neustart räumte den Zustand kurz auf. (Mit `top` bestätigt: kein CPU-/RAM-Limit.)
- **Fix im Stil der PC-Version (ein Ausgabe-Besitzer):** Neuer `carendmr/box/audio_output.py` `BoxMixerOutput` – EIN dauerhaft offener Ausgabestrom mit zwei Lanes (Empfang + Ansage/Ton), die wir selbst mischen. ALSA sieht nur noch einen Client; `dmix` wird überflüssig, kein Gezerre mehr. Beim Senden ist die RX-Lane stumm und die Ansage-Lane leer → der Strom gibt Stille aus (kein Öffnen/Schließen der Karte).
- Gerät und Abtastrate übernimmt der Mischer vom selben Ausgang, den der Funkkern wählt (`create_pcm_output`). Ansagen/Töne laufen jetzt über einen injizierten Player in diesen Ausgang statt über `sd.play`. Ducking bleibt (Empfang während der Ansage stumm), ist aber nur noch ein Pegel-Thema auf einem Strom.
- Der produktive `BufferedPcmOutput` des Hauptprogramms bleibt unverändert; die Änderung ist box-eigen. Neue Tests: `tests/test_box_mixer_output_021143.py` (Mischen, Ducking, Begrenzung, Resampling, Shim, einmaliger Strom).

## 0.2.1.142 – Verbindungs-Timeout verlängert (12 → 20 s) + Zustand loggen

- Auf stark belegten/langsamen Talkgroups (z. B. TG91 weltweit) oder direkt nach schnellem Umschalten brauchte der Verbindungsaufbau manchmal länger als 12 s, worauf die Box „noch nicht verbunden" meldete, obwohl sie gleich darauf verbunden war. Das Zeitlimit ist jetzt 20 s.
- Bei Timeout wird der tatsächliche Zustand mitgeloggt (`Zustand=CONNECTING/ERROR/…`), damit wir die Ursache sicher sehen.
- Hintergrund: BrandMeister erlaubt pro DMR-ID nur eine Verbindung; nach schnellem Umschalten braucht die alte Session serverseitig kurz, bis die neue „durch" ist.

## 0.2.1.141 – Ansage stottert beim Umschalten nicht mehr (größerer Ausgabepuffer)

- Die Sprach-Ansagen/Töne werden jetzt mit größerem Ausgabepuffer abgespielt (`latency="high"`). Beim Umschalten der Talkgroup ist der Pi kurz unter Last (trennen/verbinden/Codec) – der größere Puffer verhindert, dass die Ansage dabei stottert. Empfang bleibt unverändert.
- Erkenntnis vom Pi-Test: Ein zu großer dmix-Puffer (`buffer_size 8192`) ließ den Empfang „roboterhaft/in Zeitlupe" klingen – daher bei dmix/dsnoop keine großen Puffer setzen (die einfache asound.conf aus Abschnitt 8.4 verwenden).

## 0.2.1.140 – Dienst-Logging live im journal

- `carendmr-box.service` setzt `PYTHONUNBUFFERED=1`, damit alle Ausgaben sofort im journal erscheinen (`journalctl -u carendmr-box -f`). Bestehende Installation: `sudo bash packaging/install_box_service.sh` erneut ausführen.

## 0.2.1.139 – Logging und Verbindungs-Stabilität

- Neu: Logdatei `logs/box_keypad.log` (rotierend) und zusätzlich Ausgabe ins journal (`journalctl -u carendmr-box`). Verbindungsversuche, Bereitschaft/Timeout, Fehler und Tasten-Probleme werden protokolliert.
- Behoben (wahrscheinlich): Boot-Wettlauf – Start-Verbindung und ein Tasten-Verbinden liefen gleichzeitig und brachten die Zustandsmaschine durcheinander („Platz 4, verbinde" ohne „Bereit", dann „noch nicht verbunden"). Verbindungen werden jetzt **serialisiert** (eine nach der anderen, per Lock).
- Robustes Dispatch: Ein Fehler in einer Tasten-Aktion wird geloggt, beendet aber nie mehr die Tastenerkennung (keine „tote" Taste bis zum Neustart).

## 0.2.1.138 – Web immer erreichbar, Bedienung wirkt sofort

- Die **Web-Verwaltung läuft jetzt ständig** (ab dem Start der Box), erreichbar unter `carendmr-box.local:8080` – kein Affengriff mehr nötig, um sie zu öffnen. Der Dreifachklick auf den großen Kreis **sagt nur noch die Adresse/IP an** (praktisch für die blinde Bedienung).
- Die **Bedienungs-Einstellungen wirken sofort** (ohne Neustart): Signalton vor/nach dem Senden, Talkgroup-Ansage-Modus und Lautstärke-Stufen werden vor jeder Nutzung frisch aus `keypad.local.json` gelesen – genau wie die Favoriten. Nur das Ansagetempo der espeak-Stimme braucht weiter „Betrieb neu starten".

## 0.2.1.137 – Web-Seite „Bedienung"

- Neue Seite **Bedienung** in der Web-Verwaltung: Signalton vor dem Senden an/aus, Doppelton nach dem Senden an/aus, Talkgroup-Ansage (Name und Nummer / nur Nummer / nur Name), Lautstärke-Stufen (2–20) und Ansagetempo (Wörter pro Minute, für die espeak-Stimme). Schreibt `config/keypad.local.json` und lässt GPIO/Stimme unangetastet.
- Nach dem Speichern über „System → Betrieb neu starten" aktiv (ohne SSH).

## 0.2.1.136 – Herunterfahren noch sicherer für die SD-Karte

- Das Startscript ruft vor dem Abschalt-Ton jetzt zweimal `sync` auf (klassische Absicherung); zusammen mit dem ~0,6 s langen Ton bekommt die SD-Karte genug Zeit, auch ihren internen Puffer zu leeren. Nach dem Ton sind die Daten sicher geschrieben – der Strom darf gezogen werden, das Nachblinken der grünen Lampe ist kein SD-Schreibzugriff mehr.

## 0.2.1.135 – Abschalt-Ton bedeutet jetzt „Strom darf raus"

- Das Startscript sichert die Daten (`sync`) jetzt **vor** dem Abschalt-Ton. Damit ist nach dem Ton alles auf der SD-Karte und der Strom darf gezogen werden – auch wenn die grüne Lampe noch kurz weiterblinkt (der Pi fährt dann nur noch aus).
- Passende Ansage im Dienst-Betrieb: „Die Box wird heruntergefahren. Nach dem Ton können Sie den Strom ziehen." (Von Hand gestartet weiterhin die Wartezeit-Ansage, da dort `poweroff` selbst sichert.)

## 0.2.1.134 – Abschalt-Ton kommt NACH dem Beenden der Box (Startscript)

- Umgesetzt wie gewünscht: Im Dienst-Betrieb beendet sich die Box über die Aus-Taste nur sauber (statt selbst herunterzufahren); das Startscript `packaging/box_run.sh` spielt **dann** – also nachdem die Box-Software beendet ist – den Abschalt-Ton und fährt erst danach den Pi herunter. So ist der Ton ein zuverlässiger „jetzt ist die Box aus"-Marker.
- Technik: `--box-keypad` erkennt den verwalteten Modus (`CARENDMR_BOX_MANAGED=1`) und gibt bei Aus-Taste den Exit-Code 42 zurück; der Wrapper ruft dann `--box-shutdown-signal` (Abschalt-Ton), `sync` und `poweroff`. Von Hand gestartet (ohne Dienst) fährt die Box wie bisher selbst herunter.
- Der systemd-Dienst nutzt jetzt `box_run.sh` als Startscript. Bestehende Installation: `sudo bash packaging/install_box_service.sh` erneut ausführen.

## 0.2.1.133 – Herunterfahren: Wartezeit ansagen und Abschalt-Ton

- Die Abschalt-Ansage nennt jetzt eine konkrete Wartezeit: „Die Box wird heruntergefahren. Bitte etwa zwanzig Sekunden warten, bis es still ist. Danach können Sie den Strom ziehen." – so weiß man (ohne Sehen) ungefähr, wann der Stecker raus darf.
- Dazu ein deutlicher, absteigender **Abschalt-Ton** als letztes hörbares Signal, dass das Herunterfahren startet (danach ist die Software weg und kann nichts mehr spielen).

## 0.2.1.132 – IP-Adresse hörbar ansagen

- Die IP-Adresse wird jetzt verständlich angesagt: „192 Punkt 168 Punkt 178 Punkt 2" statt als eine große Zahl. Gilt für den Affengriff (Web-Verwaltung starten) und den vollen Status (Info lang).

## 0.2.1.131 – Abschalt-Ansage wird vor dem Herunterfahren zu Ende gesprochen

- Behoben: Beim Herunterfahren (großer Kreis lang) war die Ansage „Die Box wird heruntergefahren" nicht zu hören – `poweroff` beendete die Prozesse, bevor die (asynchrone) Ansage spielen konnte. Die Ansage wird jetzt **fertig gesprochen, bevor** der Pi herunterfährt (`Announcer.say_blocking`).

## 0.2.1.130 – Autostart beim Booten (systemd)

- Neu: Die Box kann als systemd-Dienst beim Einschalten automatisch starten. Einmalig `sudo bash packaging/install_box_service.sh` auf dem Pi ausführen – danach fährt der Pi beim Stromstecken hoch, startet die Box und meldet sich mit „Box bereit. Tasten sind aktiv.". Kein SSH/Anmelden mehr nötig.
- Web-Verwaltung → System: neuer Knopf **„Betrieb neu starten"** startet nur die Box-Software neu (zurück in den normalen Tastenbetrieb), ohne den ganzen Pi zu booten. `system_control.restart_service()` ruft `systemctl restart carendmr-box`.
- Dienst-Vorlage `packaging/carendmr-box.service` und Installer `packaging/install_box_service.sh`; Anleitung in `docs/CARENDMR_BOX_PI_EINRICHTUNG.md` Abschnitt 9.

## 0.2.1.129 – Mikrofon aufwärmen: erster PTT verliert den Anfang nicht mehr

- Behoben: Beim allerersten Senden nach dem Start verschluckte der Papagei den Anfang der Aussendung (der zweite Durchgang war komplett). Ursache: Der Mikrofon-Eingang (ALSA/dmix) braucht beim ersten Öffnen länger, dabei gehen die ersten Wortanfänge verloren. Die Box wärmt den Eingang jetzt beim Start einmal kurz auf (`warm_up_input`), sodass der erste PTT sofort sauber aufnimmt.

## 0.2.1.128 – Favoriten im Web nachträglich bearbeiten

- Neu: Jeder Favorit hat jetzt einen **✎-Knopf (bearbeiten)**. Damit lassen sich Name, Talkgroup, Zeitschlitz und Rufart eines bestehenden Favoriten ändern – ohne ihn zu löschen und neu anzulegen. Praktisch z. B. um „World-Wide" in „weltweit" umzubenennen, weil die Sprachausgabe englische Namen schlecht ausspricht.
- `BoxFavoritesService.update_favorite` prüft dabei, dass die Talkgroup nicht schon bei einem anderen Favoriten liegt.

## 0.2.1.127 – Audio-Feinschliff: Schieberegler, stummes RX-Signal, klarer Doppelton

- Web-Verwaltung: Empfangslautstärke jetzt als **Schieberegler in Stufen 1–10** (wie die Tasten + und − an der Box; Stufe = Prozent ÷ 40), Mikrofon-Lautstärke als **dB-Schieber**. Die Anzeige zeigt die aktuelle Stufe/den dB-Wert live. Box und Web zeigen damit dieselbe Stufe. (Range-Regler sind auch mit Screenreader/Pfeiltasten bedienbar.)
- Behoben: Beim Zurückschalten auf Empfang (nach dem Senden) kam ein kurzer 440-Hz-Ton – ein reiner Diagnose-Ton („Pfad-Beweis"). Er ist jetzt stumm, sodass nur noch die gewollten Signaltöne zu hören sind.
- Der Doppelton „zurück auf Empfang" ist klarer (zwei deutlich getrennte, tiefere Töne) und der Empfang wird währenddessen kurz stummgeschaltet, damit der Ton nicht untergeht.

## 0.2.1.126 – Web-Verwaltung per Affengriff starten (ohne Konsole)

- Neu: **Großer Kreis dreimal kurz** (klack-klack-klack) startet die Web-Verwaltung direkt aus dem laufenden Tastenbetrieb. Die Box sagt die Adresse an (`carendmr-box.local:8080` und die IP). Funk und Verwaltung laufen gleichzeitig (dank dmix) – man muss die Box nicht mehr beenden, um zu administrieren.
- Neue Geste „Dreifachklick" in der Gestenerkennung; der große Kreis: lang (3 s) = Herunterfahren, dreimal kurz = Verwaltung.
- Favoriten werden im Tastenbetrieb vor jedem Zugriff frisch geladen, sodass Änderungen aus der Web-Verwaltung sofort wirken (ohne Neustart). Andere Bedien-Einstellungen greifen nach einem Neustart.
- Hinweis: Zum Zurücksetzen auf den normalen Betrieb in der Web-Verwaltung unter „System" neu starten; ein sauberer Dienst-Neustart kommt mit dem Autostart (Schritt 4).

## 0.2.1.125 – Tastenbetrieb anpassbar: Doppelton, Lautstärke-Stufen, Talkgroup-Ansage

- Neu: Doppelton „zurück auf Empfang" nach dem Loslassen von PTT (spielt erst, wenn das Mikrofon wieder zu ist). Zusammen mit dem Einzel-Piep vorm Senden weiß man ohne Sehen, wann gesendet wird und wann wieder Empfang ist.
- Lautstärke jetzt in **Stufen 1–10** statt krummer Prozente – die Box sagt „Lautstärke 5." statt „Lautstärke 200 Prozent.". Die Stufenzahl ist einstellbar.
- Talkgroup-Ansage wählbar: **Name und Nummer** („Papagei, 9990"), nur Nummer oder nur Name. Standard ist Name und Nummer (Namen sind nicht immer gut verständlich).
- Alles über `config/keypad.local.json` (Abschnitt „bedienung") einstellbar: `signalton_vor_senden`, `doppelton_nach_senden`, `talkgroup_ansage`, `lautstaerke_stufen`. Eine Bedien-Seite in der Web-Verwaltung folgt.

## 0.2.1.124 – PTT: „jetzt sprechen"-Piep vor dem Senden

- Neu: Beim PTT ertönt ein kurzer Piep als „jetzt sprechen"-Signal – und zwar **bevor** das Mikrofon geöffnet wird, damit der Piep nicht mitgesendet wird. So weiß man (auch ohne Sehen und ergänzend zur Vibration) genau, ab wann man sprechen kann. Ist die Box nicht sendebereit, kommt kein Piep, sondern die Ansage „Noch nicht verbunden.".

## 0.2.1.123 – Tastenbetrieb: Verbinden rückmelden, PTT-Vibration nur beim Senden

- Beim Wählen eines Favoriten/Hotlist-Platzes sagt die Box jetzt „… verbinde." und nach ein, zwei Sekunden „Bereit." (vorher kam nach „Platz 4, Papagei" scheinbar nichts, bis die Verbindung stand). Erst bei „Bereit." kann gesendet werden.
- Ist die Box schon auf der gewählten Talkgroup verbunden, kommt sofort „… bereit." – ohne unnötiges Neu-Verbinden (das hatte eine kurze Lücke verursacht, in der PTT „Noch nicht verbunden" meldete).
- Die PTT-Vibration kommt nur noch, wenn wirklich gesendet wird. Ist die Verbindung noch nicht aktiv, brummt nichts, sondern es kommt die Ansage „Noch nicht verbunden.".

## 0.2.1.122 – Tastenbetrieb: Ansagen aufgeräumt (Konsolen-Altlasten raus)

- Behoben: Beim Verbinden kam die lange Funkkern-Ansage „Verbunden: Talkgroup 9990, Zeitschlitz 2, Privatruf. Empfang läuft, bereit zum Senden.", die sich mit Begrüßung und Auswahl überlagerte und zerhackte. Im Tastenbetrieb sagt die Box jetzt kurz selbst Bescheid: beim Wählen „Platz 1, Papagei." und nach dem Verbinden „Bereit." (hinten angestellt, unterbricht die Auswahl nicht).
- Behoben: Beim PTT-Versuch ohne aktive Verbindung kam die Konsolen-Altlast „… mit „s" den Status prüfen und erneut Enter." Jetzt sagt die Box im Tastenbetrieb nur „Noch nicht verbunden."
- Favoriten werden nur noch mit Namen angesagt (z. B. „Papagei" statt „Papagei (9990)"), damit die Sprachausgabe die Nummern nicht hölzern vorliest. `BoxOperation` kennt dafür `announce_connect` (Verbindungs-Ansagen abschaltbar).

## 0.2.1.121 – Tastenbetrieb: Ansagen sauber synchronisiert

- Behoben: Beim Senden (PTT) wurde die Ansage „Sendung läuft – jetzt sprechen" über den Lautsprecher gesprochen und vom Mikrofon mit aufgenommen (im Papagei-Echo hörbar). Im Tastenbetrieb gibt es jetzt **keine Sende-Ansage** mehr; die Rückmeldung bei PTT-Start und -Ende übernimmt die **Vibration** (geht nicht ins Mikrofon). Vor dem Senden wird eine laufende Ansage sofort gestoppt.
- Behoben: Während eine Ansage (z. B. Talkgroup-Name) gesprochen wurde, übertönte der gleichzeitige Empfang sie. Der Empfang wird jetzt **während jeder Ansage kurz stummgeschaltet** (Ducking) und danach wieder aufgemacht – die Ansage ist klar. Beim Senden greift das Ducking nicht (das regelt der Halbduplex-Betrieb).
- `BoxOperation` kennt dafür `announce_tx` (Sende-Ansagen abschaltbar); der `Announcer` ruft einen `on_speaking`-Rückruf um jede Ansage und hat `silence()` zum sofortigen Verstummen.

## 0.2.1.120 – Ansage und Empfang teilen sich die Soundkarte (ALSA dmix)

- Der Empfang hält die USB-Soundkarte offen, solange die Box verbunden ist; ALSA lässt pro Karte nur ein Programm gleichzeitig. Deshalb kam beim Tastenbetrieb weiter „AlsaOpen failed", sobald die Box verbunden war.
- `--box-keypad` spricht Ansagen und Quittungston jetzt über das ALSA-Standardgerät (`device=None`). Zusammen mit einer dmix-Konfiguration teilen sich Ansage, Empfang und Senden die eine Karte.
- Begrüßung „Box bereit" wird jetzt vor dem Verbinden gesprochen (Soundkarte noch frei), danach wird verbunden.
- Neue Anleitung `docs/CARENDMR_BOX_PI_EINRICHTUNG.md` Abschnitt 8.4: `/etc/asound.conf` mit dmix/dsnoop einrichten und in der Web-Verwaltung „default" als Lautsprecher/Mikrofon wählen.

## 0.2.1.119 – Ansage-Audio an die Soundkarte anpassen

- Behoben: Beim Tastenbetrieb (`--box-keypad`) ließ sich die Ansage nicht abspielen, es kamen ALSA-Fehler („AlsaOpen failed"). Grund: espeak-ng/Piper liefern z. B. 22050 Hz, die USB-Soundkarte der Box will aber 48000 Hz. Ansagen und Quittungston werden jetzt vor der Ausgabe auf die Abtastrate des Geräts umgerechnet (`play_audio`), sodass sich der Ausgang sauber öffnet.
- Hinweis: Fällt eine Ansage während aktivem Empfang auf dieselbe Soundkarte, kann sie kurz blockiert sein (ALSA ohne Mixing). Falls das stört, lässt sich auf dem Pi ALSA-`dmix` einrichten – kommt bei Bedarf als Pi-Schritt.

## 0.2.1.118 – GPIO-Tastensteuerung Schritt 2: Ansagen, echte Aktionen, Pi-Betrieb

- Sprachausgabe (`Announcer`): spricht Ansagen nacheinander, lässt sich unterbrechen (jeder Tastendruck stoppt die laufende Ansage), plus Quittungston und Vibration. Stimme austauschbar: **Piper** (neuronale TTS, gewählt) mit **espeak-ng als automatischem Rückfall** – die Box fällt nie stumm aus. Fake-Stimme für Tests.
- Echte Tastatur-Aktionen (`BoxKeypadActions`): Hotlist-Platz wählen/speichern, durch Favoriten blättern und wählen, Lautstärke lauter/leiser (sofort wirksam, gespeichert), „Wo bin ich", voller Status (Version/IP/WLAN/Web-Adresse), letzte Ansage wiederholen, PTT, Herunterfahren. „Wer war das?" und Netz-Wechsel sagen noch „kommt im nächsten Schritt".
- GPIO-Tastenquelle (`gpiozero`) und kopfloser Betrieb **`python main.py --box-keypad`**: echte Taster + Ansagen auf dem Pi. Von Hand gestartet; Autostart beim Booten folgt in 0.2.1.120.
- Tasten-Konfiguration `config/keypad.local.json` (Vorlage `keypad.example.json`): GPIO-Zuordnung, Vibration, Lautstärke-Schritt, TTS-Einstellungen. Lautstärke am Empfang live über `receive_service`.
- Anleitung zum Testen auf dem Pi (Sprachausgabe installieren, Piper optional) in `docs/CARENDMR_BOX_PI_EINRICHTUNG.md`.

## 0.2.1.117 – GPIO-Tastensteuerung Schritt 1: Gestenerkennung und Dispatch

- Neues Paket `carendmr/box/keypad/` (Qt-frei, ohne Hardware und ohne Ton testbar).
- Gestenerkennung: macht aus Drücken/Loslassen die Gesten kurz, lang, doppelt und Halten (PTT). Schwellen einstellbar (lang ab 0,7 s, Herunterfahren 3 s, Doppelklick 0,35 s); die Uhr ist injizierbar, damit Tests ohne echte Wartezeit laufen.
- `KeypadController` mit Dispatch-Tabelle je `(Taste, Geste)` nach dem entschiedenen 12-Tasten-Layout. Die Aktionen liegen hinter einer Schnittstelle (`KeypadActions`) – die konkrete Umsetzung (BoxOperation, Favoriten, Ansager, Herunterfahren) folgt in 0.2.1.118+.
- Fake-Tastenquelle und Abspieler für Tests. Noch keine GPIO-Anbindung und keine Sprachausgabe (kommt in den nächsten Schritten).

## 0.2.1.116 – Box-Web Talkgroups aufgeräumt

- Breiteres Layout (von 44 auf 68 rem): Das Hauptmenü steht wieder in einer Zeile. Eingabefelder bleiben schmal und lesbar.
- Favoritenliste als kompakte Tabelle: pro Favorit nur noch eine Zeile mit kleinen Schaltflächen ▲ nach oben, ▼ nach unten, ✕ entfernen (mit Sprachausgabe-Beschriftung). Skaliert auch bei vielen Talkgroups.
- Neu: Favoriten lassen sich mit der Maus per Ziehen (Drag-and-Drop) umsortieren. Ohne JavaScript und für den Screenreader funktionieren weiter die ▲/▼-Tasten. Die neue Reihenfolge wird serverseitig über die Aktion „reorder" gespeichert.
- Hotliste 1–4 klarer: kompakte Tabelle; das Auswahlfeld je Taste zeigt die aktuelle Belegung vorausgewählt (oder „— frei, bitte wählen —") statt immer des ersten Favoriten.
- „Favorit hinzufügen" und „Sichern und laden" sind jetzt ausklappbare Abschnitte, damit Liste und Hotliste im Vordergrund stehen.
- Funktion, Reihenfolge und Barrierefreiheit (ADR-0014) bleiben unverändert.

## 0.2.1.115 – Ein Mikrofon-Regler statt zwei

- Vereinfacht: Die Box-Audio-Seite hatte zwei leicht verwechselbare Mikrofon-Regler – einen Prozent-Pegel, der „nur leiser machen“ konnte, und eine dB-Verstärkung. Jetzt gibt es nur noch einen Regler **„Mikrofon-Lautstärke (dB)"** von −20 bis +24 (0 = unverändert, minus = leiser, plus = lauter).
- `tx_input_gain_db` deckt jetzt den vollen Bereich ab (−20 bis +24 dB). Der reine Prozent-Pegel bleibt in der Box intern auf 100 %.
- Für den Desktop ändert sich die Bedienung nicht (Standard 0 dB); der Prozent-Regler des Hauptfensters bleibt bestehen.

## 0.2.1.114 – Audio-Einstellungen konsistent und begrenzt

- Behoben: Die Box-Web-App ließ beim Mikrofonpegel bis 400 % zu, der Funkkern erlaubt aber nur 0–100 % (Pegel kann nur abschwächen). Dadurch startete `--box` mit „Die Mikrofonverstärkung muss zwischen 0 und 100 Prozent liegen“ nicht mehr.
- Mikrofonpegel jetzt 0–100, Empfangslautstärke 0–400, Mikrofon-Verstärkung 0–24 dB – jeweils auch im Eingabefeld per `min`/`max` begrenzt, sodass sich kein Wert über dem Maximum mehr abschicken lässt.
- Der Funkkern begrenzt einen zu hohen gespeicherten Pegel jetzt tolerant (statt abzustürzen).

## 0.2.1.113 – Box-Web Audio: gespeicherte Geräteauswahl anzeigen, Probeton-Fehler abfangen

- Behoben: Die Audio-Seite zeigte beim Nachladen wieder das erste Gerät (Pi-Kopfhörerausgang) statt der gespeicherten USB-Soundkarte. Jetzt wird die tatsächlich gespeicherte Auswahl vorausgewählt (`AudioSetupService.saved_keys`), ohne Rückfall auf das Standardgerät.
- Der Probeton stürzt nicht mehr ab, wenn die Soundkarte belegt ist (z. B. weil gleichzeitig `main.py --box` läuft), sondern zeigt einen klaren Hinweis. Wichtig: `--box` und `--box-web` nicht gleichzeitig mit derselben Soundkarte betreiben – die Karte kann nur ein Programm öffnen.

## 0.2.1.112 – Box-Betrieb: Talkgroup-Wechsel im laufenden Betrieb

- Behoben: Ein Talkgroup-Wechsel bei bestehender Verbindung brach mit „Ungültiger Betriebszustandswechsel: connected -> connecting“ ab. Die Box trennt jetzt erst und verbindet dann neu (wie das Hauptfenster). Eine laufende Sendung wird dabei zuerst beendet.

## 0.2.1.111 – Mikrofon-Verstärkung für den Sendeweg

- Neu: `tx_input_gain_db` hebt ein leises Mikrofon vor dem Kodieren an (0–24 dB, Standard 0 = unverändert), mit Übersteuerungsschutz. Der bisherige Mikrofonpegel in Prozent konnte nur leiser machen; diese Verstärkung macht wirklich lauter. Für den Desktop ändert sich nichts (Standard 0 dB).
- In der Box-Web-App auf der Audio-Seite als „Mikrofon-Verstärkung (dB)“ einstellbar (`config/audio_send.local.json`, dieselbe Datei, die der Funkkern liest).

## 0.2.1.110 – CarenDMR-Box: Hardware-Selbsttest

- Neu: `python main.py --box-selftest` prüft die Hardware ohne Funk. Menü: 1 Lautsprecher (Tonfolge), 2 Mikrofon (aufnehmen und direkt abspielen), 3 Tasten (jede drücken, wird einzeln gemeldet), 4 Vibration.
- So lassen sich Verkabelung, Verstärker, Mikrofon und die GPIO-Tasten sicher prüfen, bevor man BrandMeister testet. Tasten-GPIOs nach `docs/CARENDMR_BOX_KONZEPT.md`.
- Für Tasten/Vibration auf dem Pi zusätzlich: `.venv/bin/pip install gpiozero lgpio`.

## 0.2.1.109 – Box-Betrieb: klarere Konsolenführung

- Die Eingabezeile zeigt jetzt immer die aktuelle Talkgroup, z. B. `[TG 91]`, und beim Senden `[TG 9990 SENDET]`.
- Eindeutige Befehle: `t` (oder Enter) senden ein/aus, Zahl = Talkgroup wählen, `s` Status, `h` Hilfe, `q` Ende. Eine mehrzeilige Hilfe erklärt die Bedienung.

## 0.2.1.108 – Box-Betrieb: Empfangs-Zähler im Status

- `s` (Status) zeigt jetzt die Empfangs-Zähler: empfangene Datagramme, Sprach-Bursts und dekodierte Codewörter. Damit lässt sich erkennen, ob Daten ankommen, ob Sprache dabei ist und ob der Codec dekodiert – zur Fehlersuche, wenn nichts zu hören ist.

## 0.2.1.107 – Box-Betrieb zeigt Zeitschlitz und Rufart

- `--box` nennt jetzt klar **Zeitschlitz (TS1/TS2)** und **Rufart (Gruppe/Privat)**, beim Verbinden und im Status (z. B. „Talkgroup 262, Zeitschlitz 2, Gruppenruf“).
- Talkgroup-Wechsel in der Konsole mit Zeitschlitz und Rufart: `262 1 privat` oder `91 gruppe` (ohne Angabe: TS2, Gruppe; 9990 bleibt automatisch Privatruf).

## 0.2.1.106 – Box-Betrieb zeigt Fehlermeldungen

- `--box` gibt jetzt Fehler- und Warnmeldungen des Funkkerns in der Konsole aus (z. B. „[ERROR] Empfang abgebrochen: …“). Bisher war bei ERROR nur der Zustand sichtbar, nicht der Grund.

## 0.2.1.105 – Box-Betrieb robuster (warten auf Sendebereitschaft)

- `--box` wartet nach dem Verbinden, bis die Funkverbindung wirklich aktiv ist, und meldet „bereit zum Senden“. Vorher führte ein zu frühes PTT zur Fehlermeldung und beendete das Programm.
- Ein PTT ohne aktive Verbindung gibt jetzt nur einen Hinweis; die Konsole stürzt bei keinem Bedienfehler mehr ab.
- Ist die Verbindung nach dem Warten nicht aktiv, weist die Box auf Station, Server und Netz hin (Verbindungstest in der Web-Verwaltung).

## 0.2.1.104 – CarenDMR-Box: DMR-Betrieb über die Konsole

- Neu: `python main.py --box` – die Box funkt DMR ohne Qt. Sie meldet sich bei BrandMeister an (Station aus der Web-Verwaltung), empfängt und gibt den Ton über die USB-Soundkarte aus; Senden per Tastatur (Enter schaltet die Sendung ein/aus), Talkgroup per Zahl wechseln, `s` Status, `q` Ende. Fürs Erste über die Tastatur, später über die GPIO-Tasten.
- Papagei-Test: `python main.py --box --tg 9990` (wird automatisch Privatruf). So hört man sich zum ersten Mal echt über den Funk, mit der Bandbegrenzung des Codecs.
- Baut auf dem vorhandenen Funkkern (`bootstrap.build_radio_core`) und dem `OperatingController` auf – derselbe RX→TX→RX-Pfad wie im Hauptfenster.
- `requirements-box.txt`: zusätzlich `sounddevice` und `scipy`; als System-Paket `libportaudio2` (apt).

## 0.2.1.103 – Box-Web: freundlicheres Aussehen (gleiche Funktion)

- Die Web-Verwaltung bekommt ein wertigeres, aber weiterhin schlichtes Aussehen: Kopfzeile mit Markenzeichen, Karten-Layout, abgerundete Eingabefelder, farbige Schaltflächen, hell/dunkel je nach System.
- Funktion, Reihenfolge und Beschriftungen sind unverändert. Barrierefreiheit bleibt: semantisches HTML, klare Fokusrahmen für die Tastatur, gute Kontraste, kein JavaScript, keine externen Schriften oder Server (läuft offline auf der Box).

## 0.2.1.102 – Box-Web: Favoriten-Import versteht den Desktop-Export

- Der Import auf der Talkgroups-Seite akzeptiert jetzt auch den Favoriten-Export des normalen CarenDMR (Felder `target` und `custom_name`/`default_name`), nicht nur das Box-eigene Format. So lassen sich vorhandene DMR-Favoriten direkt in die Box übernehmen.

## 0.2.1.101 – Box-Web: System und Einrichtungsassistent

- Neue Web-Seite „System“: Verwaltungskennwort ändern, Box neu starten oder herunterfahren (nur auf dem Raspberry Pi), Sicherung der Einstellungen als Datei herunterladen.
- Die Sicherung enthält Favoriten beider Netze, DMR-Station, FM-Zugang und Audio-Lautstärken, **ohne Kennwörter und Key**.
- Neuer **Einrichtungsassistent** (`/einrichtung`): barrierefreie, abbrechbare Schritt-Liste (Kennwort, DMR-Station, Audio, FM-Funknetz, Favoriten) mit Fortschritt „x von 5 erledigt“ und Link zu jedem Schritt; der Stand wird jedes Mal neu ermittelt, man kann also jederzeit weitermachen.
- Neustart/Herunterfahren über `carendmr/box/system_control.py` (wirkt nur unter Linux), Sicherung über `carendmr/box/backup.py`.

## 0.2.1.100 – Box-Web: FM-Funknetz-Seite

- Neue Web-Seite „FM-Funknetz“: Rufzeichen, Key, Software-Kennung (Vorgabe CarenFM), Server, Port und Start-Talkgroup; Speichern und Verbindungstest.
- Der Key ist nur schreibbar (wird nie angezeigt, beim Leerlassen bleibt der alte erhalten) und steht nur in `config/fm_funknetz.local.json`.
- Kennungen fremder Programme (SvxLink, Latry …) werden auch hier abgelehnt.

## 0.2.1.99 – Box-Web: Audio

- Neue Web-Seite „Audio“: Mikrofon und Lautsprecher auswählen, Probeton, Empfangslautstärke und Mikrofonpegel (0–400 %).
- Lautstärke und Pegel werden direkt in `config/audio_send.local.json` gespeichert (dieselbe Datei wie der Funkkern), ohne laufenden Funk.
- Geräteauswahl über den vorhandenen `AudioSetupService`; ohne angeschlossene Soundkarte zeigt die Seite einen Hinweis, die Lautstärke bleibt trotzdem einstellbar.

## 0.2.1.98 – Box-Web: Talkgroups und Favoriten (je Netz, Hotliste 1–4)

- Neue Web-Seite „Talkgroups“: Favoritenliste je Netz (DMR und FM getrennt), hinzufügen, entfernen, umsortieren.
- Hotliste mit 4 Plätzen (Tasten 1–4) je Netz: Favorit auf einen Platz legen oder Platz leeren – entspricht „Taste lang drücken“ an der Box.
- Sichern und Laden: Favoriten je Netz als JSON exportieren und wieder einfügen (zusammenführen oder ersetzen).
- Eigenes Box-Modell in `config/box_favorites.local.json` (gitignored), unabhängig von den Desktop-Favoriten.

## 0.2.1.97 – CarenDMR-Box: Web-Verwaltung (Übersicht und DMR-Station)

- Neu: barrierefreie Web-Verwaltung der Box, nur Python-Standardbibliothek, in `carendmr/box/web/` (Qt-frei). Start: `python main.py --box-web` (Vorgabe Port 8080, Option `--port`).
- Verwaltungskennwort beim Erststart; nur als PBKDF2-Hash in `config/box_admin.local.json` gespeichert (gitignored), Sitzung per Cookie, CSRF-Schutz.
- Seite **Übersicht**: Version und Status der DMR-Station. Seite **DMR-Station**: Rufzeichen, DMR-ID, Hotspot-Passwort (nur schreibbar, nie angezeigt), Standort, Server, Port – mit Speichern und Verbindungstest über die bestehenden Application-Dienste.
- Seiten sind schlichtes, semantisches HTML (Überschriften, beschriftete Felder, Fehler als Text), ohne Maus bedienbar, funktionieren ohne JavaScript.
- Noch offen: WLAN, Sprach-Codec, Audio, Talkgroups/Favoriten, FM-Funknetz, System; Einrichtungsassistent.

## 0.2.1.96 – FM-Funknetz: Software-Kennung „CarenFM“

- Der Reflektor des FM-Funknetzes prüft die Software-Kennung und lehnte „CarenDMR 0.2.1.95“ ab („Software/Version nicht zugelassen“). Beantragt war die Freischaltung als „CarenFM“.
- Neu: `software_name` in `config/fm_funknetz.local.json`, Vorgabe „CarenFM“ (gilt auch für vorhandene Dateien ohne diesen Eintrag). Die Version bleibt die CarenDMR-Version.
- Namen anderer Programme (SvxLink, Latry, HamLink, QSO Link …) werden abgelehnt – CarenDMR meldet sich nur unter eigenem Namen an.

## 0.2.1.95 – FM-Funknetz: anmelden und empfangen

- Neu: Client für das FM-Funknetz (SvxLink-Reflektor, Protokoll 2.0) in `carendmr/svxreflector/` (Qt-frei): Anmeldung per HMAC-SHA1-Challenge (Key geht nie über das Netz), Talkgroup-Wahl, Mithören weiterer Talkgroups, Heartbeats (TCP 10 s, UDP 15 s), Sprechermeldungen, Opus-Empfang mit Verschleierung verlorener Pakete.
- Neu: `python main.py --fm-listen` mit `--tg` (Vorgabe 20 „Testarea“) und `--duration` – nur Empfang, sendet nichts.
- Zugang in `config/fm_funknetz.local.json` (gitignored), Vorlage `config/fm_funknetz.example.json` (Server `fm-funknetz.de`, Port 5308).
- Opus über die Systembibliothek libopus per ctypes (Windows: MSYS2 `mingw-w64-ucrt-x86_64-opus`, Pi: `libopus0`); kein neues Python-Paket.
- Anleitung `docs/FM_FUNKNETZ.md`. Tests gegen einen lokalen Test-Reflektor (Anmeldung, falscher Key, Talkgroup, Audio, verlorenes Paket, Flush).

## 0.2.1.94 – QSO-Verlauf: stabile Reihenfolge bei gleicher Endzeit

- Behoben: Enden zwei Durchgänge mit genau derselben Zeit (unter Windows wegen der gröberen Uhr möglich), war zufällig, welcher als „zuletzt gehört“ galt; Stationsübersicht zeigte dann ggf. die falsche letzte Talkgroup. Bei gleicher Endzeit entscheidet jetzt die Speicherreihenfolge (`ORDER BY ended_at DESC, id DESC`, Export `ORDER BY ended_at, id`).
- Der Test `test_station_summary_groups_speech_turns` schlug deshalb unter Windows gelegentlich fehl; neuer Test `tests/test_qso_history_same_time_02194.py` prüft gleiche Zeitstempel ausdrücklich.

## 0.2.1.93 – CarenDMR.box: Codec-Bridge für Linux und Codec-Messung

- Neu: `native/build_md380_dynarmic_linux.sh` baut die MD380-Bridge für Linux (Raspberry Pi OS 64 Bit/aarch64 und x86_64) als `native/libcarendmr_md380_bridge.so` – wie unter Windows und macOS ohne Firmware, gleicher Upstream-Commit 55c9a2c.
- Neu: `python main.py --codec-benchmark` misst Kodieren und Dekodieren pro 20-ms-Rahmen (Mittel, Median, 95 %, 99 %, Maximum, CPU-Temperatur) und bewertet die Reserve (gut bis 25 %, knapp bis 50 % des Rahmens). Optionen `--frames`, `--wav` (8 kHz, mono, 16 Bit) und `--setup-codec` (lädt die Firmware wie „Sprach-Codec einrichten“).
- Neues Paket `carendmr/box/` (Qt-frei) als Grundlage der Box; `requirements-box.txt` mit schlanken Abhängigkeiten (derzeit nur numpy).
- Anleitung `docs/CARENDMR_BOX_PI_EINRICHTUNG.md`: SD-Karte, Pakete, Bridge bauen, Codec messen, Soundkarte prüfen.
- Probelauf unter Linux x86_64: Bridge gebaut, Firmware geladen, Kodieren + Dekodieren 2,2 ms (99 %) = 11 % eines Rahmens; Ein- und Ausgangspegel stimmen überein.

## 0.2.1.92 – Update-Prüfung auf Anfrage

- Neu: „Nach Updates suchen …“ im Menü Programm des Hauptfensters, in Easy Strg+Umschalt+U. Es gibt keine automatische Prüfung.
- Quelle ist wie bei den übrigen DK7EE-Tools `https://dk7ee.de/download/versionen.json`, Schlüssel `carendmr`; die Version wird Stelle für Stelle numerisch verglichen.
- Ergebnis als Meldung mit Ansage; bei einer neuen Version öffnen „Download öffnen“ und „Projektseite öffnen“ den Browser. Es wird nichts automatisch heruntergeladen oder installiert. Ohne Verbindung erscheint ein Hinweis, CarenDMR läuft normal weiter.

## 0.2.1.91 – Setup per Doppelklick, kleinere Exe, Aufräumen

- Neu: `build_setup.bat` führt die Tests aus, baut Exe und Installer und öffnet den Ordner mit dem Setup.
- Exe verkleinert: QML, Qt Quick 3D, Charts, Multimedia und weitere ungenutzte Qt-Teile werden nicht mehr mitgeliefert. `packaging/check_dependencies.py` prüft nach jedem Bau mit objdump, dass keine benötigte DLL fehlt.
- Installer startet nach der Installation das **Hauptfenster**; Desktop-Verknüpfung „CarenDMR“ (vorausgewählt) und optional „CarenDMR Easy (barrierefrei)“.
- Talkgroup 9990 (Papagei) schaltet beim Verbinden automatisch auf Privatruf und sagt das an (Easy und Hauptfenster).
- Audio-Einrichtung: „Windows-Standardgerät (empfohlen)“ (Microsoft Soundmapper) steht oben und ist beim ersten Einrichten vorausgewählt.
- Stationsdialog erklärt, warum Adresse und Port bei bekannten Servern gesperrt sind (sichtbar und für den Screenreader).
- Gespeicherte `package_id` `MMDVM_HS_Hat` wird beim Laden einmalig auf `MMDVM_MMDVM_HS_Hat` korrigiert.
- `tg_monitor.log` wird ab 5 MB umbenannt (höchstens drei ältere Dateien).
- Aufgeräumt: `INSTALL_*.md`, `DEPLOY.md` und alte Werkzeuge entfernt; neue Anleitung `docs/ENTWICKLUNG.md`; Verweise angepasst.

## 0.2.1.90 – Ersteinrichtung vollständig und ohne Sackgasse

- „Station einrichten“ mit **Verbindungstest**: meldet sich einmal bei BrandMeister an und wieder ab (ohne Senden) und sagt das Ergebnis im Klartext an. Speichern ohne erfolgreichen Test nur nach Rückfrage.
- Stationsdaten neu aufgeteilt: abgefragt werden Rufzeichen, DMR-ID, Hotspot-Passwort, Locator sowie Breiten- und Längengrad (aus dem Locator vorbelegt); Server `master2.bm262.de:62031` ist voreingestellt; Beschreibung, Frequenz 438,8 MHz, Software-ID und Package-ID sind fest vorgegeben.
- Package-ID-Vorgabe jetzt `MMDVM_MMDVM_HS_Hat` (mit `MMDVM_HS_Hat` lehnte BrandMeister die direkte Anmeldung ab); auch in `brandmeister.example.json`.
- Neue Einrichtungsschritte beim ersten Start: **Audio** (Mikrofon, Lautsprecher, Probeton) und **RadioID-Kontaktdaten**.
- Easy-Oberfläche: Strg+Umschalt+S Station, Strg+Umschalt+C Sprach-Codec, Strg+Umschalt+A Audio. Nach einem Verbindungsfehler bieten Easy und Hauptfenster an, die Stationsdaten zu prüfen.
- Vorbelegte Favoriten (World-wide 91, Papagei 9990, Deutschland 262, Niedersachsen/Bremen 2623) aus `config/favorites.default.json`, wenn noch keine eigenen vorhanden sind.
- Selbst gewählte `D002.032.bin` wird jetzt über ihre SHA-256-Prüfsumme geprüft (ermittelt aus dem verifizierten Download).
- Codec-Dialog ohne den überflüssigen Hinweis auf den nächsten Programmstart.
- `packaging/build_release.ps1` übernimmt die Laufzeit-DLLs (libstdc++, libgcc_s, libwinpthread) passend zur Bridge aus MSYS2.

## 0.2.1.89 – MD380-Firmware zur Laufzeit statt eingebaut

- Die MD380-Bridge wird ohne Firmware gebaut: `native/md380_dynarmic_bridge.cpp` stellt die Speicherbereiche selbst bereit und lädt `D002.032.bin` und `d02032-core.img` über den neuen Export `carendmr_md380_init_files`. `native/md380_dynarmic_build/CMakeLists.txt` übersetzt nur noch `md380_vocoder.cpp` (Upstream-Commit unverändert 55c9a2c); unzip, xxd und python3 werden zum Bauen nicht mehr gebraucht.
- „Sprach-Codec einrichten“ kann jetzt herunterladen: Original-Firmware 2.32 von md380.org und RAM-Abbild aus md380tools, beide mit festen SHA-256-Prüfsummen aus `md380_vocoder_dynarmic/firmware/download.sh` bzw. md380tools. Download läuft im Hintergrund, Fortschritt wird angesagt.
- Neu: `carendmr/vocoder/md380_firmware.py` packt die Tytera-Update-Datei aus (Verfahren aus md380tools `md380_fw.py`, Ergebnis bytegleich geprüft). Bei eigener Dateiauswahl werden Original-ZIP, Update-Datei oder `D002.032.bin` angenommen.
- Fehlermeldungen der Bridge (`carendmr_md380_last_error`) erscheinen im Klartext.
- Build-Skripte für Windows und macOS prüfen, dass die gebaute Bridge keine Firmware mehr braucht.

## 0.2.1.88 – Vorbereitung Windows-Exe und Installer

- Neu: `carendmr/app_paths.py` trennt Programmordner und Datenordner. Beim Start aus dem Quellcode bleibt alles im Projektverzeichnis; in der Exe liegen Einstellungen, Logs, Daten und Codec-Dateien unter `%LOCALAPPDATA%\CarenDMR`. Fehlende Startdateien (`config.json`, `talkgroups.json`, Beispielkonfigurationen) werden beim ersten Start dorthin kopiert. `CARENDMR_DATA_DIR` lenkt den Datenordner um.
- Native Bibliotheken werden über `native_dir()` gefunden (in der Exe im Programmordner); der Bridge-Ordner wird zusätzlich als DLL-Suchpfad registriert, damit die mitgelieferten Laufzeit-DLLs ohne MSYS2 reichen.
- Neu: `--tg-monitor` startet nur den TG-Monitor; das Hauptfenster nutzt das in der Exe. Ohne Angabe öffnet die Exe das Hauptfenster.
- Neu: Ersteinrichtung „Station einrichten“ (Rufzeichen, DMR-ID, Hotspot-Passwort, Server) und „Sprach-Codec einrichten“ (MD380-Firmware-Dateien auswählen). Beide erscheinen beim Start, wenn etwas fehlt, und stehen im Hauptfenster im Menü Programm.
- Neu: `CodecSetupService`. Die Bridge-Ansteuerung erkennt eine künftige Bridge mit Export `carendmr_md380_init_files` und übergibt ihr die Firmware-Dateien; die bisherige Bridge mit eingebauter Firmware läuft unverändert.
- Neu: `packaging/` mit PyInstaller-Bauplan, Inno-Setup-Skript und `build_release.ps1`; Anleitung in `docs/RELEASE_BUILD.md`. Öffentliche Builds mit eingebauter Firmware werden verweigert.
- `docs/UPSTREAM_PROVENANCE.md` um die MD380-Emulation ergänzt.
- Funk-, Audio- und TX-Verhalten unverändert.

## 0.2.1.87 – Architektur-Umbau abgeschlossen (Refactoring Schritte 4–6)

- Desktop-Zusatzdienste (QRZ-Abfrage, QRZ-Logbook, ADIF-UDP, Hotkeys, Favoriten, Talkgroup-Verzeichnis, QSO-Mitschnitt, Audio-Labor, Benchmark) entstehen in `bootstrap.py` (`build_desktop_services`) statt im Hauptfenster.
- Neu: `StationSettingsService` (BrandMeister-Stationseinstellungen) und `diagnostics_service` (Timing-Log, Diagnoseschalter). Hauptfenster und Einstellungsdialog greifen nicht mehr direkt auf BrandMeister-Konfiguration und Diagnosemodul zu.
- `main_window.py` von rund 2.450 auf rund 1.000 Zeilen verkleinert: Funkbetrieb, Kanalwahl/Favoriten, Audio, Logbuch/QRZ und Fensterverwaltung liegen unverändert in eigenen Modulen (`main_window_*.py`).
- Tkinter-Oberfläche (`carendmr/ui`, `--gui-tk`) und zugehörige Tests entfernt; Tests mit gemischtem Inhalt behalten ihre nicht-Tk-Teile.
- Quelltext-Tests lesen das Hauptfenster über `tests/_ui_sources.py`; neue Strukturtests sichern die Aufteilung ab.
- Dokumentation aktualisiert: `docs/ARCHITECTURE.md`, `ROADMAP.md`, `RELEASE_INFO.md`, ADR-0018 bis ADR-0020; Changelog-Überschriften vereinheitlicht.
- Funk-, Audio- und TX-Verhalten unverändert.

## 0.2.1.86 – Hauptfenster über OperatingController (Refactoring Schritt 3)

- Das Hauptfenster verbindet, trennt und sendet jetzt über den `OperatingController` (`connect_async`, `disconnect_async`, `start_ptt`, `stop_ptt`) – genau wie die Easy-Oberfläche.
- Eigene Zustandsmaschine und eigene Hintergrund-Threads des Hauptfensters für Verbinden, Trennen und TX entfallen; der Bedienzustand kommt ausschließlich aus dem Controller.
- Unverändert im Fenster: Screenreader-Vorlauf, Start-/End-/Warntöne, TX-Sekundenanzeige, Schnellwahl und TG-Monitor-Übernahme.
- Controller: Endet eine Sendung, während bereits getrennt wird, bleibt der Zustand „Verbindung wird getrennt“ stehen statt kurz wieder „Verbunden“ zu melden.
- Beim Schließen des Fensters beendet der Controller eine laufende Sendung und den Empfang.

## 0.2.1.85 – OperatingController asynchron (Refactoring Schritt 2)

- `OperatingController` bietet jetzt `connect_async`, `disconnect_async`, `start_ptt` und `stop_ptt`. Oberflächen brauchen für Verbinden, Trennen und Senden keine eigenen Hintergrund-Threads mehr; Ergebnisse kommen über `on_done`/`on_error`.
- Ungültige Ziele und PTT ohne Verbindung werden sofort beim Aufruf abgewiesen; eine zweite gleichzeitige Sendung wird verhindert.
- Trennen beendet eine laufende Sendung zuerst.
- Beim Zielwechsel wird das kurze STOPPING/DISCONNECTED der alten Sitzung nicht mehr als Bedienzustand gemeldet.
- Wiederholtes Verbinden auf dasselbe, bereits laufende Ziel bleibt nicht mehr im Zustand „Verbindung wird hergestellt“ stehen.
- Hauptfenster unverändert; die Easy-Oberfläche nutzt die bestehenden synchronen Methoden wie bisher.

## 0.2.1.84 – Gemeinsamer Funkkern (Refactoring Schritt 1)

- Neu: `carendmr/bootstrap.py` mit `build_radio_core()`. Der Funkkern (Ereignisse, Empfang, Encoder, Audio, Parrot, `ConnectionManager`, `OperatingController`) wird an genau einer Stelle zusammengesetzt.
- Hauptfenster und Easy-Oberfläche übernehmen diesen Kern, statt ihn jeweils selbst zu verdrahten. Funk-, Audio- und TX-Verhalten unverändert; RX-AGC startet weiterhin diagnosehalber ausgeschaltet.
- Testsuite: `pytest` ist Standard (ein Teil der Tests wird von `unittest discover` nicht gefunden), veraltete Tests auf den aktuellen Stand gebracht, Versions-Pin-Tests durch einen Formattest ersetzt.
- Audio-Benchmark schließt seine SQLite-Verbindungen jetzt zuverlässig (unter Windows blieb die Datenbankdatei sonst gesperrt).

## 0.2.1.68

- macOS/Windows MD380-Dynarmic-Build wieder reproduzierbar: der benötigte `native/md380_dynarmic_build/CMakeLists.txt`-Wrapper gehört jetzt zum Projekt.
- `.gitignore` ignoriert nur noch die erzeugten `out*`-Verzeichnisse statt des gesamten CMake-Wrapperordners.
- Das macOS-Buildskript prüft den Wrapper vor dem Build und meldet ein unvollständiges Projektpaket ausdrücklich.

## 0.2.1.64 – RX-Grundpegel +12 dB

- Fester RX-Grundgain Faktor 4 (+12 dB) nach AGC bzw. vor der PCM16-Ausgabe.
- RX 100 % ergibt damit Faktor 4 gegenüber dem rohen AMBE/mbelib-PCM.
- Der vorhandene Benutzerbereich bis RX 400 % bleibt erhalten; PCM16-Clipping-Schutz bleibt aktiv.
- TX-, BrandMeister-, AMBE-Decoder- und Session-Logik unverändert.
- RX-Pegeldiagnose aus 0.2.1.63 bleibt erhalten.

## 0.2.1.63 – RX-Pegeldiagnose

- Misst den PCM16-Rohpegel direkt nach der AMBE-Decodierung, noch vor AGC, RX-Lautstärkeregler und Windows-Ausgabe.
- Schreibt pro empfangenem Ruf `RX_PCM_LEVEL_ABSCHLUSS` mit Peak, RMS, Peak_dBFS und RMS_dBFS in das TX/RX-Timing-Log.
- Keine Änderung des tatsächlichen RX-Audiopegels.

## 0.2.1.62 – Privatruf-Aktivierung korrigiert

- Privatrufe werden beim Verbinden oder Zielwechsel nicht mehr mit einem stummen DMR-Aktivierungsruf ausgelöst.
- Dadurch startet TG 9990 (BrandMeister Parrot) nicht mehr bereits vor dem ersten echten PTT-Ruf.
- Dynamische Talkgroup-Aktivierung bleibt unverändert für Gruppenrufe erhalten.
- Zusätzliche Schutzprüfung verhindert, dass die Aktivierungsroutine künftig versehentlich mit `call_type="private"` verwendet wird.
- TX/RX-Session-Wiederverwendung, AMBE-/Audio-Pfad und Gruppenrufbetrieb bleiben unverändert.

## 0.2.1.57 – Easy Accessibility Feinschliff

- Easy: Talkgroups werden im Eingabefeld mit getrennten Ziffern dargestellt.
- Easy: PTT-Hilfetext entfernt; PTT bleibt für den Screenreader kurz benannt.
- Easy: transienter Status „Verbindung getrennt“ während des Aufbaus wird nicht mehr angekündigt.
- Easy: Verbinden/PTT reagieren zusätzlich zuverlässig auf Enter.
- Funkkern unverändert.

## 0.2.1.56 – Easy-Oberfläche Stufe 1

- Neue zusätzliche Qt-Easy-Oberfläche für den täglichen barrierefreien Funkbetrieb; Start mit `python main.py --easy`.
- Normaler Tastaturweg bewusst auf **Talkgroup → Verbinden → PTT** reduziert.
- Timeslot und Rufart bleiben außerhalb der Tab-Reihenfolge; `Strg+T` wechselt TS1/TS2, `Strg+R` Gruppe/Privat, jeweils nur im getrennten Zustand.
- `F4` gibt den aktuellen Funkkontext über native Qt-Accessibility aus.
- Keine automatische Ansage des aktuell empfangenen Rufzeichens; das empfangene Funk-Audio bleibt ungestört.
- Easy verwendet `OperatingController` für Verbinden, Trennen und PTT. Es wurde keine zweite BrandMeister-, RX-, TX-, AMBE- oder Audio-Funklogik implementiert.
- `OperatingController` reicht bestehende optionale TX-Callbacks an den stabilen `ConnectionManager` weiter und kann beim Trennen optional auf das tatsächliche RX-Ende warten.
- Die bestehende Desktop-Oberfläche (`--gui`) bleibt unverändert verfügbar.

## 0.2.1.55

- MapTiler-Satellitenlayer auf die von MapTiler für Leaflet dokumentierte HiDPI-URL `@2x.jpg` bei `tileSize: 512` und `zoomOffset: -1` umgestellt.
- Umschaltung **Karte/Satellit** expliziter gemacht: jeweils andere Basiskarte wird entfernt, gewünschte Basiskarte hinzugefügt und hinter Overlays gelegt.
- Verbindungslinie und HAM Grid werden nach Basiskartenwechsel erneut nach vorne bzw. aktualisiert.
- Kleine Kartenquellenanzeige zeigt sichtbar **Karte** oder **Satellit**, damit ein erfolgreicher Layerwechsel unmittelbar erkennbar ist.
- MapTiler-Tilefehler werden mit der betroffenen Tile-URL in der Shell protokolliert.
- Keine Änderung an QRZ-Daten, DMR-, AMBE-, RX/TX-, Audio- oder TG-Monitor-Kern.

## 0.2.1.54

- QRZ-Karte unterstützt jetzt eine echte Satelliten-Basiskarte über MapTiler Satellite v4.
- Optionaler `maptiler_api_key` wird ausschließlich aus `config/qrz.local.json` gelesen und an das QRZ-Fenster übergeben.
- Der Button **Satellit** schaltet zwischen OpenStreetMap und Satellitenansicht um; bei aktiver Satellitenansicht wird er zu **Karte**. Ohne MapTiler-Key bleibt der Button deaktiviert und erklärt im Tooltip die fehlende Konfiguration.
- Leaflet-Layer-Control enthält bei vorhandenem Key ebenfalls **Karte** und **Satellit**.
- HAM Grid deutlich sichtbarer gemacht: bereits in der Weltansicht werden Maidenhead-Felder mit kräftigeren gelben Linien und Feldbezeichnungen angezeigt.
- Bei höherem Zoom werden 4-stellige Maidenhead-Squares gezeichnet und ab Zoom 7 beschriftet.
- HAM Grid bleibt als unabhängiges Overlay sowohl über Karte als auch Satellit nutzbar.
- Flaggen-Pins, Verbindungslinie, Welt/Details, Entfernung/Richtung und QRZ-Datenanzeige bleiben unverändert.
- Keine Änderung am DMR-, AMBE-, RX/TX-, Audio- oder TG-Monitor-Kern.

## 0.2.1.53

- QRZ-Karte zeigt den eigenen Standort und die Gegenstation jetzt als deutlich erkennbare Flaggen-Pins statt einfacher Punktmarker.
- Eigener Standort und Gegenstation verwenden unterschiedliche Pin-/Flaggenfarben und bleiben mit permanentem Rufzeichen beschriftet.
- Klick auf einen Flaggen-Pin zeigt Rolle, Rufzeichen, Name, Locator, Land und Koordinaten.
- Weltansicht berücksichtigt weiterhin beide Standorte; Detailansicht zoomt weiterhin auf die Gegenstation und öffnet deren Stations-Popup.
- Verbindungslinie, Entfernung/Richtung, HAM Grid und der Leaflet-Bounds-Fix aus 0.2.1.52 bleiben erhalten.
- Keine Änderung am Funk-, Audio-, QRZ-Daten- oder TG-Monitor-Kern.

## 0.2.1.52

- Leaflet-Karte erhält unmittelbar beim Erzeugen eine gültige Startansicht (`setView([20, 0], 2)`), bevor Tile-, Marker-, Linien- oder HAM-Grid-Layer hinzugefügt werden.
- HAM-Grid liest Karten-Bounds nur noch, wenn Leaflet den Kartenstatus bereits vollständig geladen hat.
- Größen-Synchronisation verwendet `invalidateSize({pan:false, debounceMoveend:true})` statt animiertem `invalidateSize(true)`, um unnötige Move-/Bounds-Zwischenzustände während Qt-Resize-Ereignissen zu vermeiden.
- Ziel ist die Beseitigung von `Uncaught TypeError: Cannot read properties of undefined (reading 'min')` beim Öffnen des QRZ-Fensters.
- Keine Änderung an QRZ-Daten, Profilansicht, DMR-, AMBE-, RX/TX-, Audio- oder TG-Monitor-Kern.

## 0.2.1.51

- Leaflet-1.9.4-CSS-SRI auf den offiziellen SHA-256-Wert korrigiert. Der zuvor eingetragene falsche Digest führte dazu, dass Qt WebEngine das Leaflet-CSS blockierte.
- QRZ-Karte hält jetzt explizit einen `_map_ready`-Status. Qt führt Karten-JavaScript erst nach erfolgreichem `loadFinished` aus.
- Alle Qt→JavaScript-Aufrufe für `syncMapSize`, `worldView`, `detailView` und `toggleGrid` prüfen zusätzlich per `typeof`, ob die jeweilige Funktion bereits definiert ist.
- Frühe Resize-Events können dadurch kein `ReferenceError: syncMapSize is not defined` mehr auslösen.
- Größenfix aus 0.2.1.50 bleibt erhalten.
- Keine Änderung an QRZ-Daten, DMR-, AMBE-, RX/TX-, Audio- oder TG-Monitor-Kern.

## 0.2.1.50

- QRZ-Leaflet-Karte nach Qt-WebEngine-Größenänderungen synchronisiert.
- `map.invalidateSize(true)` wird jetzt nach dem Kartenladen, beim Wechsel auf **Welt**, beim Wechsel auf **Details** und nach Größenänderungen des QRZ-Fensters ausgeführt.
- Weltansicht wird nach vollständigem Laden des WebViews erneut berechnet.
- HTML-/Body-Overflow deaktiviert; die eingebettete Karte erzeugt keine eigenen horizontalen oder vertikalen Browser-Scrollbalken mehr.
- Kartencontainer füllt den WebView absolut über `inset: 0`.
- Keine Änderung an QRZ-Daten, Markern, Entfernung, HAM Grid, DMR-, AMBE-, RX/TX- oder Audiokern.

## 0.2.1.49

- QRZ.com-Button ohne separaten Platzhalter umgesetzt: Qt `retainSizeWhenHidden` hält den benötigten Platz unsichtbar frei, ohne schwarzen Restbereich und ohne Layout-Sprung.
- QRZ.com-Button im Bereich **Aktuelle Station** weiter nach links gerückt.
- QRZ-Stationsfenster vollständig kompakter gestaltet: Profilbild auf 300×300 px vergrößert, Beschriftungen und Werte enger zusammengeführt, Stationskopf und Infokarte neu gegliedert.
- LoTW/eQSL-Werte `0/1` werden als **Nein/Ja** dargestellt.
- Entfernung und Peilrichtung zwischen eigener QRZ-Station und Gegenstation werden berechnet und angezeigt, sofern beide Koordinaten vorliegen.
- Die bisher statisch gezeichnete Karte wurde durch eine interaktive Leaflet-/OpenStreetMap-Karte in Qt WebEngine ersetzt.
- Karte unterstützt Mausrad-Zoom, Verschieben, Weltansicht, Detailzoom auf die Gegenstation, Marker für eigene Station/Gegenstation und eine Verbindungslinie.
- **HAM Grid** als zuschaltbare Maidenhead-Ebene ergänzt: bei kleinerem Zoom Locator-Felder, bei höherem Zoom feinere 4-stellige Rasterquadrate.
- OSM-Attribution bleibt sichtbar; keine Karten-Vorlade-/Offlinefunktion.
- Satellitenschalter ist architektonisch vorgesehen, aber bewusst deaktiviert, solange kein lizenzierter Kartenanbieter/API-Key konfiguriert ist. Keine Nutzung veralteter oder nicht belastbarer Gratis-Satellitenendpunkte.
- Keine Änderung am DMR-, AMBE-, RX/TX-, Audio-, QRZ-XML- oder TG-Monitor-Kern.

## 0.2.1.48

- DMR-Kanalbereich der Betriebsmaske visuell neu gegliedert: aktueller Kanal links als kompakte Instrumentanzeige, Schnellwahl oben und manuelle Kanalwahl darunter.
- Aktueller Kanal zeigt zusätzlich kompakt `TSx · Gruppe/Privat`.
- Die drei Favoriten-Schnellwahlbuttons bleiben erhalten; daneben gibt es jetzt eine Combobox **Alle Favoriten …** mit sämtlichen gespeicherten Favoriten.
- Auswahl über die Favoriten-Combobox übernimmt wie die Schnellwahl immer vollständig TG, Timeslot und Rufart und verwendet denselben sicheren Ablauf für getrennten bzw. verbundenen Betrieb.
- Timeslot-/Rufart-Hinweise wurden optisch zurückgenommen; Hotkey-Hinweise bleiben dynamisch erhalten.
- QRZ.com-Button im Bereich **Aktuelle Station** ist kompakter. Sein Platz wird dauerhaft reserviert, sodass das Ein-/Ausblenden des Buttons die Maske nicht mehr verschiebt.
- Keine Änderung am DMR-, AMBE-, RX/TX-, Audio-, QRZ-Daten- oder TG-Monitor-Kern.

## 0.2.1.47

- Zentrales Fenstermanagement für CarenDMR-Zusatzfenster ergänzt.
- Position und Größe werden pro Fenstertyp in `config/windows.local.json` gespeichert und beim nächsten Öffnen wiederhergestellt.
- Gespeicherte Fenster, die nach Monitor-/Auflösungswechsel vollständig außerhalb aller sichtbaren Bildschirme liegen, werden automatisch auf einen vorhandenen Bildschirm zurückgeholt.
- QRZ.com-Stationsfenster verwendet einen gemeinsamen Positionsschlüssel unabhängig vom Rufzeichen und öffnet deshalb künftig am zuletzt verwendeten Ort.
- Einstellungen, Audio-Benchmark, Audio Coach und Audio-Tuner nutzen ebenfalls die zentrale Geometriespeicherung.
- Eigenständiger TG-Monitor merkt sich Position/Größe und kann über lokale IPC nach vorne geholt oder geschlossen werden.
- Neues Menü **Fenster** listet Hauptfenster, sichtbare Zusatzfenster und den laufenden TG-Monitor auf.
- Menübefehle **Alle Fenster nach vorne**, **Alle Zusatzfenster schließen** und **Fensterpositionen zurücksetzen** ergänzt.
- Mehrmonitorbetrieb bleibt erhalten: Fenster werden beim Nach-vorne-Holen nicht auf einen anderen Monitor verschoben.
- Keine Änderung am DMR-, AMBE-, QRZ-Daten-, RX-, TX- oder Audiokern.

## 0.2.1.46

- QRZ.com XML Callbook Data Service als vom Funkkern getrenntes Modul ergänzt.
- Lokale Zugangsdaten über `config/qrz.local.json`; Beispiel unter `config/qrz.example.json`. Lokale Zugangsdaten bleiben durch `*.local.json` von Git und Release-ZIP ausgeschlossen.
- Für die aktuelle Station wird asynchron geprüft, ob ein QRZ.com-Datensatz vorhanden ist. Nur bei Treffer erscheint der Button **QRZ.com** im Bereich **Aktuelle Station**.
- Neues nicht-modales Fenster **QRZ.com – <Rufzeichen>** mit Profilbild, Name, Ort, Region, Land, Locator, Koordinaten, CQ-/ITU-Zone und QSL-Informationen.
- Lokale Qt-Karte ohne externen Kartenanbieter: Weltübersicht mit eigener Station und Gegenstation als Flaggenmarker; **Details** zoomt auf die Umgebung der Gegenstation, **Weltkarte** kehrt zurück.
- Button **QRZ.com öffnen** öffnet die öffentliche Profilseite im Browser.
- QRZ-Session-Key wird wiederverwendet und bei erkannten Session-/Timeoutfehlern automatisch erneuert.
- Keine Änderung am DMR-, AMBE-, RX-, TX- oder Audiokern.

## 0.2.1.45

- RX-AGC für einen eindeutigen Praxistest beim Programmstart bewusst ausgeschaltet. Die AGC kann während der laufenden Sitzung weiterhin manuell über die bestehende Checkbox aktiviert werden.
- Timing-Diagnose erweitert: Jede interne RX-Stop-Anforderung schreibt `RX_STOP_ANGEFORDERT` mit Grund, Running-/TX-Pause-Status und Switch-Information in `logs/tx_rx_timing.log`.
- `ConnectionManager` protokolliert zusätzlich `RX_STOP_QUELLE` für Disconnect, Kanalwechsel und den alten TX-Pfad. Damit lässt sich ein unerwarteter RX-Abbruch beim nächsten Auftreten eindeutig einer internen Ursache zuordnen.
- Qt-Fontwarnung beim Beenden adressiert: die visuelle Statusanzeige verwendet keine Pixel-Schriftgröße mehr, deren `pointSize()` intern `-1` ergibt, sondern eine gültige Punktgröße.
- Keine Änderung an DMR-Protokoll, AMBE-Decoder, BrandMeister-Heartbeat oder RX-Zeitbegrenzung.

## 0.2.1.44

- Falsche TG-Monitor-IPC-Fehlermeldung behoben: `waitForBytesWritten()` ist nicht mehr das Erfolgskriterium; maßgeblich ist die tatsächliche Antwort von CarenDMR.
- Menü `Programm` um **TG-Monitor starten** ergänzt. Der Monitor wird als eigener Prozess mit derselben Python-/venv-Umgebung gestartet.
- TG-Monitor als Einzelinstanz abgesichert. Ein zweiter Start wird erkannt und mit dem Hinweis `Der TG-Monitor läuft bereits.` abgewiesen.
- Bestehende Kanalübergabe, BrandMeister-Last-Heard-Monitoring, 3-Sekunden-Mindestdauerfilter und 5-Minuten-TX-Sicherheitslimit bleiben unverändert.
- Keine Änderung am DMR-, AMBE-, RX- oder Audiokern.

## 0.2.1.43

- Historische TX-Sicherheitsabschaltung von 60 Sekunden auf 300 Sekunden (5 Minuten) erhöht.
- Bestehende Installationen mit dem alten gespeicherten Standardwert 60 Sekunden werden beim Start automatisch auf 300 Sekunden migriert; bewusst abweichende Werte bleiben erhalten.
- Zulässige Obergrenze des TX-Sicherheitslimits auf 300 Sekunden erweitert.
- TG-Monitor erhält einen einstellbaren Mindestsprechdauer-Filter, Standard 3 Sekunden. Kurze Verbindungs-/Kerchunk-Tests werden ausgeblendet; 0 Sekunden deaktiviert den Filter.
- Mindestsprechdauer wird in `config/tg_monitor.local.json` gespeichert.
- Keine weiteren Änderungen am DMR-, AMBE-, TX/RX- oder Audiokern.

## 0.2.1.42

- BrandMeister-Last-Heard-Subscription ergänzt: Nach erfolgreichem Socket.IO-Connect sendet der TG-Monitor `join = everything`.
- Live-Test bestätigt: Ohne Subscription kamen 0 `mqtt`-Events; mit Subscription wurden sofort BrandMeister-Events geliefert.
- Diagnose-Logging aus 0.2.1.41 bleibt erhalten und protokolliert nun zusätzlich `SUBSCRIBE join=everything`.
- Keine Änderung am DMR-, AMBE-, TX/RX- oder Audiokern.

## 0.2.1.41

- TG-Monitor um gezieltes Diagnose-Logging in `logs/tg_monitor.log` erweitert.
- Protokolliert Socket.IO-Verbindungsaufbau/-abbau, Fehler, jedes empfangene `mqtt`-Rohereignis, geparste Felder und die Filterentscheidung für überwachte Talkgroups.
- Diagnosefehler bleiben vom Monitorbetrieb entkoppelt; Schreibfehler im Log dürfen den TG-Monitor nicht stoppen.
- Keine Änderung am DMR-, AMBE-, TX/RX- oder Audiokern.

## 0.2.1.40

- Eigenständiges Startprogramm `tg_monitor.py` ergänzt. Der TG-Monitor beobachtet mehrere frei wählbare BrandMeister-Talkgroups über den offiziellen Last-Heard-Socket.IO-Datenweg.
- TG-Monitor läuft unabhängig vom DMR-/AMBE-/Audiokern und kann daher parallel zu CarenDMR betrieben werden.
- Aktivitätsanzeige pro TG mit Status, Station, Name, Dauer und letzter Aktivität.
- Überwachte TGs und gewünschter Übergabe-Timeslot werden lokal in `config/tg_monitor.local.json` gespeichert.
- Lokale Qt-IPC (`QLocalServer`/`QLocalSocket`) zur Übergabe eines markierten Kanals an eine laufende CarenDMR-Instanz.
- CarenDMR weist externe Kanalwechsel während TX oder während Verbindungsaufbau/-abbau ab. Bei bestehender RX-Verbindung erfolgt der vorhandene Ablauf Trennen → Kanal setzen → Verbinden.
- Neue Laufzeitabhängigkeit `python-socketio[client]` für den BrandMeister-Last-Heard-Feed.

## 0.2.1.39

- RX-Lautstärke 100 % gibt gültige PCM16-Samples jetzt unverändert (0 dB) aus; der bisherige `tanh`-Soft-Limiter senkt normale Empfangspegel nicht mehr ab.
- Pegel außerhalb des PCM16-Bereichs werden weiterhin sicher auf -32768 bis +32767 begrenzt, insbesondere nach AGC/Verstärkung.
- Veraltetes separates TX-Zeit/Zähler-Label unter dem TX-Button entfernt; die TX-Laufzeit bleibt ausschließlich im großen TX-Button sichtbar.
- Release-ZIP bereinigt: reproduzierbare `native/vendor`-Quellen und `native/md380_dynarmic_build/out`-Buildartefakte werden nicht mehr mitarchiviert; die benötigten Buildskripte und nativen Quellen bleiben enthalten.

## 0.2.1.38 – Favoriten-Drop sauber neu aufbauen + beste TG-Suche zuerst

- Behebt den rein visuellen Drag&Drop-Fehler, bei dem die verdrängte Favoritenzeile bis zum nächsten Refresh verschwand.
- Die Favoritenreihenfolge wird weiterhin ausschließlich im `FavoriteService` gespeichert.
- Der interne QTableWidget-Zeilenmove wird beim Drop nicht mehr zusätzlich ausgeführt.
- Die Tabelle wird unmittelbar im nächsten Qt-Event-Loop-Schritt aus der gespeicherten Reihenfolge komplett neu aufgebaut.
- Ohne Suchtext bleiben Favoriten geschlossen oben und folgen ihrer Drag&Drop-Reihenfolge.
- Bei aktiver Suche hat Trefferqualität Vorrang vor Favoritenstatus.
- Eine exakt eingegebene TG/DMR-ID steht immer ganz oben, z. B. `262` vor `2621`, `2622`, `2623` usw.
- Danach folgen numerische Präfix-Treffer, dann exakte/beginnende Namen und erst anschließend allgemeine Teiltreffer.
- Funk- und Audiopfad bleiben unverändert.

## 0.2.1.38 – Favoriten per Maus sortieren + TX sichtbar größer

- Favoriten bleiben im Talkgroups-Reiter immer als geschlossener Block ganz oben.
- Nur Favoritenzeilen sind per Maus verschiebbar.
- Die Reihenfolge wird direkt in `favorites.local.json` gespeichert.
- Die neue Reihenfolge bestimmt zugleich die drei Schnellwahl-Buttons im Betrieb.
- Bei aktiven Filtern ist Drag&Drop bewusst gesperrt, damit keine uneindeutige Teilreihenfolge gespeichert wird.
- TX wurde ausdrücklich nach unten vergrößert: feste Höhe 150 px.
- Die bisher separat reservierte TX-Sekundenzeile entfällt; während des Sendens steht die Laufzeit direkt im großen TX-Button.
- Funk- und Audiopfad bleiben unverändert.

## 0.2.1.38 – Schnellwahl, sofortige RX-Liste, breiter TX

- Die ersten drei Einträge der vorhandenen Favoritenliste erscheinen im Betrieb als Schnellwahl-Hotbuttons.
- Ein Hotbutton übernimmt immer den kompletten DMR-Kanal: Ziel/TG, Timeslot und Rufart.
- Im getrennten Zustand verbindet die Schnellwahl nach der Übernahme automatisch.
- Bei bestehender Verbindung läuft der Wechsel strikt `Trennen → Favorit übernehmen → neu verbinden`.
- Schnellwahl ist während TX gesperrt.
- `Zuletzt gehört` wird nun erst nach dem tatsächlichen Speichern des abgeschlossenen Empfangs aktualisiert und zeigt die neue Station sofort.
- TX nutzt nahezu die gesamte Breite der rechten Bedienkarte.
- Funk- und Audiopfad bleiben unverändert.

## 0.2.1.38 – Ziel-Dopplungen entfernt, TX priorisiert

- Entfernt das redundante Feld `Ziel` aus `Aktuelle Station`.
- Entfernt die redundante Spalte `Ziel` aus `Zuletzt gehört`.
- QSO-Status nutzt die frei gewordene Breite in der Stationskarte.
- TX ist deutlich höher und über nahezu die gesamte Breite der rechten Bedienkarte gezogen.
- TX bleibt damit der optisch wichtigste und am schnellsten erfassbare Bedienknopf.
- Funk- und Audiokern unverändert.

## 0.2.1.38 – Betriebsmaske strukturiert und optisch beruhigt

- `Aktuelle Station` wurde neu strukturiert: Beschriftungen sind zurückhaltend, Werte stehen in klar erkennbaren Wertefeldern.
- `Zuletzt gehört` ist jetzt eine echte kompakte Tabelle mit den Spalten Zeit, Rufzeichen, Name, Land und Ziel.
- Angezeigt werden die letzten drei unterschiedlichen Stationen, damit wiederholte Durchgänge derselben Station die Liste nicht verdrängen.
- Die Tabelle bleibt zunächst rein informativ; es wird kein Privatruf ausgelöst.
- Die rechte Funk-/Audiokarte endet direkt nach TX; der bisherige große künstliche Leerraum unter TX entfällt.
- Betriebsinformationen schließen direkt unter den Bedienkarten an.
- Das alte übergroße Fenstermaß aus 0.2.1.33 wird bei der ersten 0.2.1.38-Ausführung einmalig auf 980 × 720 normalisiert; danach werden Position und Größe wieder wie gewohnt gespeichert.
- DMR-Kanal und Audio-Bedienung verwenden die gleiche klare Beschriftungs-/Wertehierarchie.
- Das separate Audio-Tuner-Fenster wurde vollständig neu aufgeteilt: natürlicher Dialogaufbau, Profilzeile, gleichmäßige Reglerzeilen, klar abgegrenzte Werte und erklärender Hinweis.
- Das Audio-Tuner-Fenster verwendet seine natürliche Inhaltshöhe statt freie Fläche zwischen den Zeilen zu verteilen.
- Funk-, BrandMeister- und Audio-Signalpfad bleiben unverändert.

## 0.2.1.38 – Ruhige Betriebsmaske, eigener Audio-Tuner, zuletzt gehört

- Der DMR Audio-Tuner ist aus der Betriebsmaske entfernt und öffnet als eigenes nicht-modales Fenster.
- Öffnen/Schließen des Tuners verschiebt TX, Pegelanzeigen oder andere Bedienelemente nicht mehr.
- In der Betriebsmaske bleibt nur der kompakte Button `Audio-Tuner…`.
- Der redundante große CarenDMR-Kopfblock entfällt; Titel und Version stehen bereits in der Fenstertitelleiste.
- Außenabstände und vertikale Abstände der Betriebsmaske wurden reduziert.
- TX wurde kompakter, ohne seine zentrale Position in der Bedienung zu verlieren.
- Unter `Aktuelle Station` werden die drei zuletzt gehörten Stationen angezeigt.
- Anzeige je Station: Uhrzeit, Rufzeichen bzw. DMR-ID, Name, Land sowie TG/TS.
- Die Liste ist zunächst reine Information; es wird bewusst noch kein Privatruf ausgelöst.
- Betriebsinformationen bleiben durch die gewonnene Höhe besser sichtbar.
- Funk-, BrandMeister- und Audioverarbeitung bleiben unverändert.

## 0.2.1.38 – Audio Coach wartet auf vollständiges Parrot-Echo

- Behebt die vorzeitige Coach-Auswertung nach einem kurzen/stalen Parrot-Terminator.
- Der Coach kennt jetzt die tatsächliche Länge der unmittelbar zuvor gesendeten TX-Aufnahme.
- Ein eingehender Parrot-Terminator beendet den Test nur, wenn mindestens 85 % dieser realen TX-Länge als RX-PCM empfangen wurden.
- Kurze Zwischen-/Alt-Terminatoren werden protokolliert und ignoriert; die PCM-Sammlung läuft weiter.
- Kein künstlicher fester Warte-Timer: Vollständigkeit wird aus der realen TX-Länge plus DMR-Terminator bestimmt.
- Erst danach wird die Parrot-WAV gespeichert und die Analyse gestartet.
- Tuner-/Coach-UI aus 0.2.1.31 bleibt unverändert.

## 0.2.1.38 – Tuner kompakter + Coach-Empfehlungen eindeutig

- Entfernt die sichtbaren Buttons `Parrot vorbereiten` und `Audio-Assistent` aus dem DMR Audio-Tuner.
- Entfernt die zusätzliche Audio-Assistent-Statuszeile unter dem Tuner.
- `Zurücksetzen` bleibt erhalten und sitzt platzsparend neben der Profilauswahl.
- Der Audio Coach bleibt der einzige sichtbare Einstieg für einen Modulationstest.
- Coach-Empfehlungen werden nicht mehr als missverständliche reine Delta-Werte angezeigt.
- Statt `Tiefen -2` bei bereits aktiven `-2 dB` zeigt der Coach nun z. B. `Tiefen → -4 dB (aktuell -2 dB, weitere Änderung -2)`.
- Gleiches gilt für Sprachmitten, Präsenz, Höhen, Dynamik und Mic-Gain.
- Messalgorithmus und Funk-/Audio-Pfad bleiben unverändert.

## 0.2.1.38 – Audio Coach erkennt echten Parrot + RX-AGC-Startzustand

- Audio Coach beendet seine Sitzung nicht mehr direkt nach TX, sondern wartet auf die echte Parrot-Antwort.
- Die reale dekodierte Parrot-Antwort `9990 -> eigene DMR-ID` wird im Audio-Testordner gespeichert und erst am Terminator als vollständig markiert.
- Der TX-Bericht mit vorläufig `echo_received=false` wird beim Coach nicht mehr vor der realen RX-Antwort erzeugt.
- Gespeicherte RX-Audioeinstellungen (Lautstärke, Stumm, AGC) werden beim Programmstart nun tatsächlich in den ReceiveService übernommen.
- Behebt damit den Zustand „AGC im UI aus, intern im RX trotzdem an“, der den hörbaren leisen Satzanfang mit anschließendem Hochregeln verursachte.
- Audio Coach bleibt passiv; kein separater Mikrofon-Vorlauf.
- Fensterposition/-größe aus 0.2.1.29 bleibt erhalten.

## 0.2.1.38 – Audio Coach passiv + Fensterposition merken

- Audio Coach öffnet das Mikrofon nicht mehr vor dem eigentlichen PTT.
- Der Coach benutzt beim Test exakt denselben Live-TX-Pfad wie ein normaler PTT und beobachtet ihn nur.
- Der frühere separate 2-s-Mikrofon-Vorlauf wurde entfernt, weil er WASAPI-/Headset-Zustände verändern konnte.
- Der One-Shot-Test verzögert die TX-Audiokette nicht mehr gegenüber einem normalen PTT.
- Position, Größe und Qt-Fensterzustand des Hauptfensters werden beim Beenden gespeichert und beim nächsten Start wiederhergestellt.
- Liegt eine gespeicherte Position nach einem Monitorwechsel außerhalb aller Bildschirme, wird das Fenster sicher auf einen vorhandenen Bildschirm zurückgeholt.
- Persistente BrandMeister-Session, Private-RX-Filter, MD380, +2 dB und 240-ms-Puffer bleiben unverändert.

## 0.2.1.38 – Privatruf-RX korrekt an eigene DMR-ID

- Behebt den nach Wireshark eindeutig nachgewiesenen RX-Filterfehler bei Privatrufen.
- Gruppenruf bleibt unverändert: empfangen wird die eingestellte Talkgroup.
- Privatruf wird korrekt als eingehender Ruf an die eigene DMR-ID gefiltert.
- Damit wird z. B. die Parrot-Antwort `9990 -> 2632198` nicht mehr verworfen.
- Persistente BrandMeister-Session aus 0.2.1.27, MD380, +2 dB und 240-ms-Puffer bleiben unverändert.

## 0.2.1.38 – Persistente BrandMeister-Session für TX/RX

- RX und TX verwenden jetzt dieselbe angemeldete BrandMeister-UDP-Verbindung.
- Beim Drücken von PTT wird nur der RX-Thread pausiert; Socket, Login und Funkziel bleiben erhalten.
- Nach dem DMR-Terminator wird derselbe Socket unmittelbar wieder vom RX-Thread übernommen.
- Kein Logout/Login und keine erneute Zielaktivierung zwischen TX und RX.
- Bei echtem TG-/TS-/Rufart-Wechsel wird die bestehende Session bewusst geschlossen und für das neue Funkziel neu aufgebaut.
- Neue Timing-Marken dokumentieren Session-Wiederverwendung und den RX↔TX-Handover.
- MD380, +2 dB Eingangspegel und 240-ms-Encoderpuffer bleiben unverändert.

## 0.2.1.38 – Sofortiger RX nach TX

- Kritischer Funkablauf korrigiert: Live-TX wartet nach dem DMR-Terminator nicht mehr auf ein Parrot-Echo.
- Nach PTT AUS werden Voice-Frames und Terminator beendet; anschließend kehrt die Anwendung sofort in den normalen RX-Pfad zurück.
- Parrot-Antworten werden damit wie jede andere eingehende Funkstation über den normalen Empfang verarbeitet.
- MD380/DroidStar, +2 dB Eingangspegel und der 240-ms-TX-Puffer bleiben unverändert.
- Die spezielle Offline-/Legacy-Parrot-Testfunktion bleibt getrennt und wird von diesem Live-Fix nicht verändert.

## 0.2.1.25 – MD380-Live-TX mit +2 dB Arbeitspunkt

- Übernimmt den Gewinner des kontrollierten Offline-Hörtests: +2 dB unmittelbar vor dem MD380/DroidStar-Vocoder.
- Pegelanhebung erfolgt ausschließlich im `Md380DynarmicEncoder` mit sicherer PCM16-Begrenzung.
- Keine Änderung an 240-ms-TX-Puffer, DMR-Sendetakt, TX/RX-Umschaltung, Audio-Tuner oder RX.
- Ziel des Live-Parrot-Tests: bestätigen, dass die offline bewerteten 8–9/10 auch über BrandMeister erhalten bleiben.

## 0.2.1.25 – Zirkelimport im MD380-Pegeltest behoben

- `carendmr.vocoder` lädt den DMR-Extractor nicht mehr beim Paketimport, sondern erst beim tatsächlichen Aufruf.
- Dadurch kann `NativeMbeReceiveVocoder` im Offline-MD380-Pegeltest ohne `brandmeister <-> vocoder`-Zirkel importiert werden.
- Der Pegeltest aus 0.2.1.23 bleibt unverändert: -2, -1, 0, +1, +2 und +3 dB.
- Keine Änderung am Live-TX, MD380-Puffer, RX oder Klangpfad.

## 0.2.1.25 – MD380-Pegel-Feinhörtest

- Neuer Offline-Test `tools/ambe_md380_level_sweep.py`.
- Vergleicht denselben 8-kHz-PCM-Eingang ausschließlich über MD380/DroidStar bei -2, -1, 0, +1, +2 und +3 dB.
- Keine Änderung am Live-TX, 240-ms-Puffer, RX, Audio-Tuner oder Mikrofonpfad.
- Ziel: besten MD380-Arbeitspunkt für Lautstärke und saubere Wortenden bestimmen.

## 0.2.1.25 – MD380-Live-TX entkoppelt

- Entkoppelt Mikrofon/PCM-Erfassung, MD380-Encoding und den festen 60-ms-DMR-Sendetakt über zwei begrenzte Queues.
- Nutzt den bestehenden 240-ms-TX-Vorlauf zugleich als vier Bursts großen Encoder-Reservepuffer.
- Ziel: gemessene sporadische MD380-Latenzspitzen dürfen den DMR-Sendetakt nicht mehr unterbrechen.
- Neue Diagnosepunkte `TX_ENCODER_PUFFER_BEREIT` und `TX_ENCODER_PUFFER_STATISTIK`.
- Keine Änderung an Audio-Tuner, Mikrofonpegel, RX-Umschaltung oder Parrot-Zustandslogik.

## 0.2.1.25 – Windows-DLL-Ladepfad für MD380

- Registriert unter Windows `C:\msys64\ucrt64\bin` automatisch über `os.add_dll_directory()`, bevor `carendmr_md380_bridge.dll` geladen wird.
- Behebt damit den bestätigten Startfehler durch fehlende Laufzeitauflösung von `libgcc_s_seh-1.dll`, `libwinpthread-1.dll` und `libstdc++-6.dll`.
- Keine manuelle PATH-Erweiterung mehr nötig.
- Live-TX bleibt auf dem MD380/DroidStar-Encoder; keine weitere Klangänderung in diesem Schritt.

## 0.2.1.25 – MD380/DroidStar als Live-TX-Encoder

- Der im kontrollierten Offline-A/B-Test deutlich bessere MD380/DroidStar-Vocoder wird zum bevorzugten Live-TX-Encoder.
- Der bisherige Windows-Vocoder bleibt vorerst als Fallback erhalten, falls die MD380-Bridge auf einer Installation fehlt.
- Parrot und normale Gruppen-/Privat-TX-Wege verwenden dieselbe Encoder-Factory.
- Keine zusätzliche Pegel-, Gate- oder EQ-Änderung: Der Codecwechsel wird zunächst isoliert im echten Parrot-Betrieb bewertet.

## 0.2.1.25 – MD380-Dynarmic Windows-Linkfix

- Behebt den reproduzierbaren Linkfehler `cannot find -lSTATIC` im MD380-Dynarmic-Windows-Build.
- Der festgelegte Upstream-Commit enthält `target_link_libraries(md380_vocoder STATIC dynarmic)`; `STATIC` wird dort fälschlich als Bibliotheksname behandelt.
- Das Build-Script korrigiert ausschließlich diese Zeile reproduzierbar auf `PRIVATE dynarmic`.
- `core_perl` wird für `shasum` automatisch in den PATH aufgenommen.
- `CMAKE_POLICY_VERSION_MINIMUM=3.5` wird im Build-Script selbst gesetzt.
- Keine Änderung am Live-Audio- oder Funkpfad.

## 0.2.1.25 – DroidStar-MD380-A/B

- Der Upstream-Codevergleich belegt: Der festgelegte DroidStar-Stand verwendet für DMR bei aktiviertem `USE_MD380_VOCODER` den Pfad `md380_encode_fec()` statt `MBEVocoder::encode_2450x1150()`.
- Neuer Windows-x86_64-Diagnosepfad über `md380_vocoder_dynarmic`, um diesen Android/DroidStar-Vocoderpfad auf dem N100 vergleichbar zu machen.
- `native/build_md380_dynarmic_windows.ps1` baut eine lokale `carendmr_md380_bridge.dll` aus einem fest fixierten Upstream-Commit.
- `tools/ambe_md380_ab.py` vergleicht dieselbe 10/10-WAV bei +1 dB: bisheriges Vocoder-Plugin A gegen MD380/Dynarmic B; beide werden mit demselben CarenDMR/mbelib-Decoder wiedergegeben.
- Kein Eingriff in Live-TX, DSP, BrandMeister oder GUI.

## 0.2.1.17 – Vocoder-Build A/B

- Neuer Offline-Test `tools/ambe_plugin_ab.py`.
- Vergleicht zwei DroidStar-kompatible Windows-Vocoder-Binaries mit exakt demselben 8-kHz-PCM16-Eingang.
- Fester Encoder-Eingangspegel: +1 dB, der beste Punkt aus dem Feinsweep 0.2.1.16.
- Beide Encoder-Ausgaben werden mit demselben CarenDMR/mbelib-Decoder zurück in PCM gewandelt.
- `report.json` dokumentiert Dateigröße, SHA-256 des Plugins, SHA-256 der erzeugten AMBE-Codewörter sowie ob Binärdateien bzw. AMBE-Ausgaben identisch sind.
- Upstream-Abgleich korrigiert eine frühere Annahme: DroidStar auf Android/iOS lädt ebenfalls externe Vocoder-Plugins; deshalb ist der kontrollierte Vergleich ein Plugin-Build-A/B und kein Plattform-Audiotest.
- Kein Netzwerk, kein BrandMeister, kein TX und keine Änderung am Live-Funkpfad.

## 0.2.1.16 – AMBE-Pegel-Feinsweep korrigiert

- Fehlendes Werkzeug `tools/ambe_level_fine_sweep.py` ergänzt.
- Feste Offline-Teststufen +1, +2, +3, +4 und +5 dB.
- Direkter Skriptstart aus der Projektwurzel funktioniert über abgesicherten Importpfad.
- Clipping-Risiko wird vor dem Encode erkannt; gefährliche Varianten werden übersprungen.
- Ergebnisordner `ambe_level_fine_sweep` enthält Referenz, Loopback-WAVs und `report.json`.
- `DEPLOY.md` nennt exakt das tatsächlich vorhandene Feinsweep-Werkzeug.
- Kein Eingriff in Live-TX, DSP, AMBE-Framing oder BrandMeister.

## 0.2.1.15 – AMBE-Pegel-Feinsweep

- Feinsweep um den bisher besten Encoder-Eingangspegel: +1, +2, +3, +4 und +5 dB.
- Verwendet unverändert dieselbe 10/10-Referenz-WAV und denselben DroidStar-Encoder/CarenDMR-mbelib-Decoder.
- Keine Änderung am Live-Audiopfad; weiterhin vollständig offline.
- Ziel: optimalen Encoder-Eingangspegel zwischen dem guten +3-dB-Ergebnis und dem bereits angekratzten +6-dB-Ergebnis bestimmen.

## 0.2.1.14 – AMBE-Pegelsweep

- Neues Offline-Werkzeug `tools/ambe_level_sweep.py`.
- Verwendet die bereits als 10/10 bewertete `03_vor_ambe_8k.wav` als unveränderte Referenz.
- Testet 0, +3, +6, +9 und +12 dB vor dem AMBE-Encoder.
- Jede Variante läuft durch den realen DroidStar-AMBE-Encoder und den aktuellen CarenDMR/mbelib-Decoder.
- Vor jeder Codierung wird Clipping-Risiko geprüft; gefährliche Varianten werden übersprungen statt hart begrenzt.
- Ausgabe enthält Referenz-WAV, Loopback-WAVs und `report.json` mit RMS/Peak und Codec-Statistik.
- Kein Netzwerk, kein BrandMeister, kein Parrot und keine Änderung am Live-Audiopfad.

## 0.2.1.13 – AMBE Codec Lab korrigiert

- Direkter Start von `tools/ambe_codec_lab.py` aus der Projektwurzel repariert.
- Windows-Build erzeugt jetzt Decoder und DroidStar-Vocoder-Bridge gemeinsam und prüft deren Exporte.
- Zwei verbliebene pytest-Abhängigkeiten in Tests entfernt; vollständiger Lauf wieder mit `unittest` allein möglich.
- DEPLOY auf den aktuellen Entwicklungs- und Offline-Hörtest reduziert.
- Keine Änderung am Funk- oder Audiopfad.

## 0.2.1.12 – AMBE Codec Lab

- Neuer Offline-Test `tools/ambe_codec_lab.py`: kein BrandMeister, kein TX und kein Parrot erforderlich.
- Eine vorhandene `03_vor_ambe_8k.wav` wird unverändert als feste Hörreferenz verwendet.
- Dasselbe AMBE-Codewort wird über zwei Decoderpfade verglichen: aktueller CarenDMR-mbelib-Decoder und das konfigurierte DroidStar-Vocoder-Plugin.
- Die native Vocoder-Bridge stellt dafür zusätzlich `decode_2450x1150` bereit.
- Ausgabe: Eingang, CarenDMR/mbelib-Loopback, DroidStar-Plugin-Loopback, AMBE-Frames und `report.json`.
- Keine Änderung an Live-TX, DMR-Paketierung, DSP, Mic-Gain oder BrandMeister-Verhalten.

## 0.2.1.11 – Pegelpfad vor AMBE messbar

- Geführte Audio-Tests erzeugen zusätzlich `level_path.json`.
- Der Bericht weist RMS, Peak und Crest-Faktor für Mikrofon roh, nach Mic-Gain, nach Sprachaufbereitung und unmittelbar vor AMBE aus.
- Für jede Stufe wird die Pegeländerung gegenüber der vorherigen Stufe in dB ausgewiesen.
- `test_metadata.json` enthält nun zusätzlich den linearen Mic-Gain-Faktor und dessen dB-Wert.
- `tx_rx_timing.log` erhält `TX_PEGELPFAD` mit Mic-Gain-Prozent, Faktor und dB-Wert.
- Wichtig: Die Messung bestätigt die bestehende Semantik: 100 % Mic-Gain = 0 dB; 25 % = Faktor 0,25 = ungefähr -12,04 dB. An der Audiobearbeitung selbst wurde bewusst noch nichts verändert.
- Keine Änderungen an DMR-Protokoll, AMBE, Parrot-Steuerung oder RX-Audio.

## 0.2.1.10 – TX-Ende und Parrot-Signalisierung getrennt

- Der Doppel-Piep wird jetzt unmittelbar nach dem tatsächlich gesendeten DMR-Terminator ausgelöst.
- Die akustische TX-Ende-Quittung wartet nicht mehr auf das vollständige Parrot-Echo.
- Nach Loslassen der PTT bleibt die Oberfläche im Zustand „TX wird beendet“, bis der Terminator gesendet wurde.
- Während des Parrot-Echos zeigt die Oberfläche „Warte auf Antwort“; PTT bleibt bis zur vollständigen RX-Rückkehr gesperrt.
- Erst nach Parrot-Abschluss und Neustart des normalen Empfangs wird der Zustand wieder auf RX gesetzt.
- Keine Änderungen an DMR-Paketierung, AMBE, DSP oder Audioqualität.

## 0.2.1.9 – WASAPI-Ausgabe und Gerätebindung

- Parrot- und normaler RX-Audioausgang verwenden jetzt ausdrücklich das in den Einstellungen gewählte Wiedergabegerät.
- Die Ausgabe öffnet das Gerät mit dessen nativer Abtastrate und resampelt 8-kHz-DMR-Audio programmintern.
- Lokale Start-/Endtöne werden ebenfalls auf eine vom gewählten Gerät unterstützte Rate umgesetzt.
- MME, WASAPI und andere PortAudio-Host-APIs nutzen damit denselben gespeicherten Ausgabepfad.
- DSP, AMBE, BrandMeister-Protokoll und TX-Paketierung blieben unverändert.

## 0.2.1.8 – Mikrofoneingang-Diagnose

- WASAPI/MME-Eingänge protokollieren Geräteindex, Host-API, native Rate, Kanalzahl, Blockgröße, Callback-Anzahl und empfangene Samples.
- RMS und Peak werden je Eingangskanal erfasst; der signalführende Kanal wird im Diagnosebericht ausgewiesen.
- Jeder geführte Audiotest speichert `input_diagnostics.json`.
- Bei stummem Eingang nennt die Fehlermeldung Callback-, Sample- und Kanalwerte.
- Ein Benutzerabbruch schreibt `state = aborted` und `AUDIO_TEST_ABORTED`.
- Keine Änderungen an AMBE, DSP, BrandMeister oder Funkprotokoll.

## 0.2.1.7 – Audio Coach Stabilisierung

- Laufender Modulationstest kann über denselben Button jederzeit abgebrochen werden.
- Der Button wechselt während des Tests sichtbar auf **Abbrechen**.
- Erfolg, Fehler und Benutzerabbruch laufen über eine zentrale Abschlussroutine.
- Bei Fehlern werden Audio-Testzustand, Vorlauf, PTT und laufender TX sauber beendet.
- Status und Button kehren zuverlässig in den Grundzustand zurück.
- Paketweise Konsolendiagnose bleibt ausschließlich an den vorhandenen Diagnosemodus gebunden.

## 0.2.1.6 – Audio Engine V2

- Gemeinsamer Eingabepfad für Live-TX, Audio Coach und lokale Audiotests.
- Audiogeräte werden bevorzugt mit 16 kHz geöffnet; bei Treiberablehnung wird automatisch die native Geräte-Abtastrate verwendet.
- Hochwertiges Polyphasen-Resampling auf den einheitlichen 16-kHz-Verarbeitungspfad und anschließend auf 8 kHz für AMBE.
- WASAPI-Geräte mit abweichender nativer Rate verursachen keinen Fehler `PaErrorCode -9997` mehr.
- `test_metadata.json` dokumentiert native Rate, Zielrate, Resampling und Audio-Engine-Version.
- Neue Zeitmarke `TX_AUDIO_ENGINE_V2` protokolliert Gerät, Host-API und Raten.
- Funkprotokoll, BrandMeister-Logik und Benutzeroberfläche unverändert.

## 0.2.1.4 – Audioqualität messbar machen

- Audio-Test speichert die tatsächlich aktiven Mic-Gain-, DSP-, Profil-, Geräte- und Versionsdaten in `test_metadata.json`.
- Der Audio Coach kennzeichnet klar, mit welchem Profil und Mic-Gain der Vergleich gemessen wurde.
- Empfehlungen werden ausdrücklich als vorgeschlagene Änderungen und nicht als aktive Einstellungen angezeigt.
- TG-Referenzen enthalten zusätzlich Mittelwert, Standardabweichung, Min/Max sowie 10-/90-Perzentile je Kennzahl.
- Funkkern, BrandMeister-Protokoll, QSO-Historie und GUI außerhalb der Audio-Werkzeuge bleiben unverändert.

## 0.2.1.3 – Parrot-Echozeit an Sprachdauer angepasst

- Fehler behoben, durch den das feste 15-Sekunden-Echo-Fenster längere Parrot-Antworten abschnitt.
- Das Echo-Fenster berücksichtigt jetzt die tatsächliche TX-Dauer plus 10 Sekunden für BrandMeister-Anlauf und Nachlauf.
- Die gewählte Fensterdauer und TX-Dauer werden in `logs/tx_rx_timing.log` protokolliert.
- Keine Änderungen an GUI, Audio Coach oder allgemeiner Funkarchitektur.

## 0.2.1.12 – AMBE Codec Lab

- Neuer Offline-Test `tools/ambe_codec_lab.py`: kein BrandMeister, kein TX und kein Parrot erforderlich.
- Eine vorhandene `03_vor_ambe_8k.wav` wird unverändert als feste Hörreferenz verwendet.
- Dasselbe AMBE-Codewort wird über zwei Decoderpfade verglichen: aktueller CarenDMR-mbelib-Decoder und das konfigurierte DroidStar-Vocoder-Plugin.
- Die native Vocoder-Bridge stellt dafür zusätzlich `decode_2450x1150` bereit.
- Ausgabe: Eingang, CarenDMR/mbelib-Loopback, DroidStar-Plugin-Loopback, AMBE-Frames und `report.json`.
- Keine Änderung an Live-TX, DMR-Paketierung, DSP, Mic-Gain oder BrandMeister-Verhalten.

## 0.2.1.11 – Pegelpfad vor AMBE messbar

- Geführte Audio-Tests erzeugen zusätzlich `level_path.json`.
- Der Bericht weist RMS, Peak und Crest-Faktor für Mikrofon roh, nach Mic-Gain, nach Sprachaufbereitung und unmittelbar vor AMBE aus.
- Für jede Stufe wird die Pegeländerung gegenüber der vorherigen Stufe in dB ausgewiesen.
- `test_metadata.json` enthält nun zusätzlich den linearen Mic-Gain-Faktor und dessen dB-Wert.
- `tx_rx_timing.log` erhält `TX_PEGELPFAD` mit Mic-Gain-Prozent, Faktor und dB-Wert.
- Wichtig: Die Messung bestätigt die bestehende Semantik: 100 % Mic-Gain = 0 dB; 25 % = Faktor 0,25 = ungefähr -12,04 dB. An der Audiobearbeitung selbst wurde bewusst noch nichts verändert.
- Keine Änderungen an DMR-Protokoll, AMBE, Parrot-Steuerung oder RX-Audio.

## 0.2.1 – Audio-Werkzeuge aus der Hauptoberfläche ausgelagert

- Der Hauptreiter **Audio-Benchmark** wurde aus der CarenDMR-Hauptoberfläche entfernt.
- Die Hauptoberfläche enthält wieder nur **Betrieb**, **QSO-Historie** und **Talkgroups**.
- **Audio-Benchmark** und **Audio Coach** öffnen als eigenständige Fenster über das Menü **Programm**.
- Benchmark-Sammlung und Modulationsvergleich verwenden weiterhin denselben langlebigen `AudioBenchmarkService`; es wird keine zweite Funk- oder Benchmark-Instanz erzeugt.
- Die Benchmark-Oberfläche enthält nur Sammlung, Status und Referenzdetails.
- Der Modulationstest und die Vergleichstabelle befinden sich ausschließlich im separaten Audio-Coach-Fenster.
- Funkkern, Benchmark-Service und Qt-Oberflächen bleiben voneinander getrennt.

## 0.2.0 – Eigene Modulation vergleichen

- Neuer Button **Eigene Modulation testen** im Reiter Audio-Benchmark.
- Geführter Parrot-Test mit festem, reproduzierbarem Referenztext.
- Methodisch fairer Vergleich: eigener AMBE-Codec-Loopback gegen empfangene AMBE-Referenzstationen.
- Vergleichstabelle für Pegel, Dynamik, Tiefen, Sprachmitten, Präsenz und Höhen.
- Konkrete, zunächst nur angezeigte Vorschläge für Mic-Gain und Audio-Tuner.
- Automatische Erkennung des abgeschlossenen Audio-Tests.
- Persistenz unter `comparisons/` und `latest_comparison.json`.
- Keine automatische Änderung produktiver Audioeinstellungen.

## 0.1.9.4 – Benannte Audio-Referenzen

- bestehende TG91-Benchmarkdaten werden beim ersten Start einmalig nach `data/audio_benchmarks/references/TG91_Global/` migriert
- `benchmark.db`, `current.json`, `reference.json` und `metadata.json` liegen künftig gemeinsam in der benannten Referenz
- `index.json` merkt sich die aktive Referenz und bereitet weitere TG-Referenzen vor
- die Benchmark-Oberfläche zeigt den aktiven Referenznamen an
- Metadaten werden nach jeder Analyse mit Stationen, gültigen QSOs und Sprachzeit aktualisiert
- keine Messdaten werden verworfen oder neu berechnet

## 0.1.9.3

- Referenz-Engine mit SQLite-Persistenz eingeführt.
- Bestehende 0.1.9.2-Benchmarkfälle werden automatisch aus `current.json` migriert.
- Mehrere QSOs eines Rufzeichens werden zu einer robusten Stationsreferenz aggregiert.
- Neue direkt einstellungsrelevante Kennzahlen: aktive Sprachlautheit, Bass, Sprachmitten, Präsenz, Höhen, Sprechpausen und Pegelstabilität.
- Referenzreife, gültige Sprachzeit, QSO-Anzahl und Qualitätsindex werden live angezeigt.
- Rohfälle liegen in `data/audio_benchmarks/benchmark.db`; `reference.json` enthält die aktuelle TG-Referenz.

## 0.2.1.12 – AMBE Codec Lab

- Neuer Offline-Test `tools/ambe_codec_lab.py`: kein BrandMeister, kein TX und kein Parrot erforderlich.
- Eine vorhandene `03_vor_ambe_8k.wav` wird unverändert als feste Hörreferenz verwendet.
- Dasselbe AMBE-Codewort wird über zwei Decoderpfade verglichen: aktueller CarenDMR-mbelib-Decoder und das konfigurierte DroidStar-Vocoder-Plugin.
- Die native Vocoder-Bridge stellt dafür zusätzlich `decode_2450x1150` bereit.
- Ausgabe: Eingang, CarenDMR/mbelib-Loopback, DroidStar-Plugin-Loopback, AMBE-Frames und `report.json`.
- Keine Änderung an Live-TX, DMR-Paketierung, DSP, Mic-Gain oder BrandMeister-Verhalten.

## 0.2.1.11 – Pegelpfad vor AMBE messbar

- Geführte Audio-Tests erzeugen zusätzlich `level_path.json`.
- Der Bericht weist RMS, Peak und Crest-Faktor für Mikrofon roh, nach Mic-Gain, nach Sprachaufbereitung und unmittelbar vor AMBE aus.
- Für jede Stufe wird die Pegeländerung gegenüber der vorherigen Stufe in dB ausgewiesen.
- `test_metadata.json` enthält nun zusätzlich den linearen Mic-Gain-Faktor und dessen dB-Wert.
- `tx_rx_timing.log` erhält `TX_PEGELPFAD` mit Mic-Gain-Prozent, Faktor und dB-Wert.
- Wichtig: Die Messung bestätigt die bestehende Semantik: 100 % Mic-Gain = 0 dB; 25 % = Faktor 0,25 = ungefähr -12,04 dB. An der Audiobearbeitung selbst wurde bewusst noch nichts verändert.
- Keine Änderungen an DMR-Protokoll, AMBE, Parrot-Steuerung oder RX-Audio.

## 0.1.9.3

- Audio-Benchmark bleibt jetzt über die gesamte Laufzeit des Hauptfensters dieselbe Service-Instanz.
- Das Aktualisieren von Favoriten ersetzt den Benchmark-Service nicht mehr.
- RX-Ereignisse, PCM-Daten und Benchmark-Anzeige verwenden dadurch wieder denselben Datenstrom.
- Regressionstest gegen eine erneute Trennung von Widget und RX-Service ergänzt.

## 0.1.9.3

- Audio-Benchmark erkennt wiederholte Voice-Aktivitätsmeldungen desselben Streams korrekt und zerlegt einen Sprechdurchgang nicht mehr in Einzelpakete.
- Aktuelle Station, laufende Sprechdauer und Analysewarteschlange werden live angezeigt.
- Fremde oder verspätete Stream-Ende-Ereignisse können den aktiven Testfall nicht mehr beenden.

## 0.1.9.1.2 – RX-Initialisierung für den ersten Parrot-Test

- RX-Ausgabe, Decoder, Jitterpuffer und Audio-Queue werden vor dem ersten TX vollständig initialisiert.
- Vor jeder Parrot-Rückantwort wird der RX-Streamzustand deterministisch zurückgesetzt.
- Der erste gültige Voice-Burst kann einen Stream auch ohne vorher verwertbaren LC-Header eröffnen.
- Neue Timeline-Marken dokumentieren RX-Initialisierung, RX-Bereitschaft und Streamstart.
- Regressionstests sichern den ersten Parrot-Empfang nach Programmstart ab.

## 0.1.9.1.1 – Parrot-Vorbereitung auf TS2 korrigiert

- „Parrot vorbereiten“ setzt nun TG 9990, TS2 und Privatruf.
- Der Audio-Assistent verwendet dieselbe zentrale Parrot-Vorbereitung.
- Regressionstest verhindert eine erneute Umstellung auf TS1.

## 0.1.9.1.1 – DMR Audio-Tuner V1

- Ausklappbarer Live-Audio-Tuner direkt auf der Betriebsseite.
- Profile Neutral, Klar, DX, Warm und Eigene.
- Regler für Tiefen, Sprachmitten, Präsenz, Höhen, Dynamik, Limiter und PTT-Vorlauf.
- Leichte zustandsbehaftete Vierband-Verarbeitung ohne FFT oder Dateizugriffe im Echtzeitpfad.
- Einstellungen werden dauerhaft gespeichert und wirken ab dem nächsten TX.
- „Parrot vorbereiten“ übernimmt TG 9990, TS1 und Privatruf.
- „Audio-Assistent“ startet den passiven geführten Audio-Test und bereitet Parrot vor.
- Neutral bleibt die unveränderte Referenz für A/B-Vergleiche.

## 0.1.9.1.1 – Audioqualität

- Dezente, zustandsbehaftete DMR-Sprachaufbereitung im Live-TX-Pfad.
- 100-Hz-Hochpass gegen Gleichanteile und tieffrequentes Rumpeln.
- Transparenter Soft-Limiter nur für einzelne Spitzen; keine automatische Lautheitsnormalisierung.
- Neue abschaltbare Einstellung „DMR-Sprachaufbereitung (empfohlen)“.
- Geführte Audiotests speichern wieder die Messpunkte vor und nach der Sprachaufbereitung.
- Diagnoseerfassung wurde im normalen Funkbetrieb weiter reduziert.

## 0.1.8.8 – Passiver Audio-Analyzer

- Der geführte Audio-Test aktiviert die allgemeine Audio-Dauerdiagnose nicht mehr.
- Analyzer und Aufzeichnung greifen nicht mehr in RX-/TX-Zustände, Socket-Lebenszyklus oder Audioausgabe ein.
- Der normale Parrot- und Funkablauf bleibt alleiniger Eigentümer der TX→RX-Umschaltung.
- Der Sitzungszustand wird erst nach Abschluss des normalen Übertragungsaufrufs bereinigt.
- Persönliche Audio-Diagnoseeinstellungen bleiben durch den geführten Test unverändert.

## 0.1.8.7 – Geführte Audio-Test-Sitzung V3

- Geführter Audio-Test verwendet exakt einen gemeinsamen `AudioTest_...`-Ordner.
- TX-, Codec-Loopback-, Parrot-RX-, Timeline- und Analyse-Dateien werden derselben Sitzung zugeordnet.
- Der flüchtige Audio-Testzustand wird erst nach Abschluss des Netzwerk-/Parrot-Pfads beendet.
- Doppelte `TX_...`-Ordner während eines geführten Tests werden verhindert.

## 0.1.8.5 – Codec-Loopback korrigiert

- Codec-Loopback verwendet jetzt das tatsächliche `PcmFrame.corrected_errors`-Feld.
- Die Exception pro AMBE-Frame (`PcmFrame` besitzt kein Attribut `errors`) ist beseitigt.
- Timeline wird nicht mehr mit hunderten falschen Loopback-Fehlern geflutet.
- Loopback-WAV und Fehlerstatistik sind wieder belastbar.
- Der normale TX-/BrandMeister-Pfad bleibt unverändert.
- Nächster Praxistest entscheidet, ob der auffällige TX-Jitter durch die Exception-Last verursacht wurde.

## 0.1.8.5 – Stabiler WAV-Datei-Lebenszyklus

- WAV-Zieldateien werden zuerst als rohe Binärdateien geöffnet und erst danach an `wave` übergeben.
- Schlägt das Öffnen durch OneDrive, Zugriffsrechte oder einen ungültigen Pfad fehl, entsteht kein halb initialisiertes `Wave_write`-Objekt mehr.
- Alle produktiven TX-, RX-, Parrot- und Codec-Loopback-WAV-Schreibpfade verwenden dieselbe zentrale Hilfsfunktion.
- Ressourcen werden auch bei Fehlern deterministisch geschlossen.
- Regressionstest für den bisherigen `Wave_write.__del__`-Fehler ergänzt.

## 0.1.8.4 – Codec-Diagnose und TX-Timing

- leere `timeline.json` behoben; Ereignisse werden unabhängig vom optionalen globalen Timing-Log in die Audio-Test-Sitzung geschrieben
- präzise Marker für erstes PCM-Frame, erstes AMBE-Codewort und erstes gesendetes DMRD-Paket
- Codec-Loopback unterscheidet jetzt korrigierte Decoder-Bits von echten Decode-Ausnahmen
- bisher irreführender `codec_loopback_errors`-Wert entfernt
- Diagnose protokolliert Loopback-Frames, korrigierte Bits, Ausnahmen und Samplezahl getrennt
- Funk- und Audio-Sendepfad unverändert

## 0.1.8.4 – Codec-Loopback Hotfix

- Absturz beim Start des Sendens im Audio-Pipeline-Analyzer behoben.
- Ursache: `loopback_errors` wurde in der lokalen Funktion `drain()` verändert, aber nicht als `nonlocal` deklariert.
- Codec-Loopback, normaler TX und Parrot-Test können wieder starten.

## 0.1.8.4 – Audio Pipeline Analyzer

- Codec-Loopback ergänzt: jedes gesendete AMBE-Codewort wird lokal sofort wieder dekodiert.
- Neue Datei `04_codec_loopback_8k.wav` im geführten Audio-Test.
- Zeitachse `timeline.json` mit PTT-, PCM-, Encoder-, Netzwerk- und RX-Ereignissen.
- Abschlussanalyse wird nach TX/Parrot-RX erneut erzeugt und enthält Loopback- und Decoderfehler.
- Bestehender Funkpfad und gesendete AMBE-Daten bleiben unverändert.
## 0.1.8.2 – Geführte Audio-Test-Sitzung V2

- Ein geführter Test erzeugt erst beim tatsächlichen TX einen gemeinsamen Ordner `AudioTest_<Zeitstempel>`.
- TX- und anschließende RX-Messpunkte werden derselben Sitzung zugeordnet.
- Der RX-Pfad legt beim bloßen Verbinden keine leeren Ordner mehr an.
- WAV-Dateien werden nur bei tatsächlich vorhandenen Samples erzeugt.
- Der Testmodus wird nicht dauerhaft in `audio_send.local.json` gespeichert und kann nach einem Neustart keine unbeabsichtigte RX-Aufzeichnung aktivieren.
- Der Mikrofon-Ringpuffer bleibt bis PTT ausschließlich im RAM.
- Ressourcen werden bei Abbruch und Programmende kontrolliert beendet; halb initialisierte WAV-Schreiber werden vermieden.

## 0.1.8.0 – Audio-Labor und Qualitätsdiagnose

- TX-Messpunkte: Mikrofon roh, nach Mic-Gain, vor AMBE und AMBE-Rohframes.
- RX-Messpunkte: nach AMBE-Decoder und nach RX-Gain/AGC direkt vor Lautsprecher.
- Kennzahlen: Peak/RMS dBFS, Crest-Faktor, Clipping, DC-Offset, Nulldurchgänge, dominante Frequenz, Spektralzentrum und Bandenergie.
- Analyse als JSON und HTML; Wellenform, Spektrum und Spektrogramm bei installiertem Matplotlib.
- Getrennte Sitzungsordner unter logs/audio_lab.

## CarenDMR 0.1.8.0 – Talkgroup-Metadaten und Favoritenbedienung

- Im Dialog **DMR-Kanal bearbeiten** kann der Favoritenstatus direkt gesetzt oder entfernt werden.
- Schaltflächen sind deutsch beschriftet und kompakter dimensioniert.
- Im Reiter **Talkgroups** gibt es getrennte Aktionen **Favorit setzen** und **Favorit entfernen**.
- Land und wahrscheinliche Betriebssprache werden aus Talkgroup-Nummer und Name abgeleitet.
- Neue Spalten **Land** und **Sprache** sowie Filter nach Land und Sprache.
- Textsuche berücksichtigt zusätzlich Land und Sprache.
- Die Sprachangabe ist ausdrücklich eine abgeleitete, wahrscheinliche Betriebssprache; persönliche Favoritendaten bleiben unverändert.

## CarenDMR 0.1.7.4.2 – Weltweites Talkgroup-Verzeichnis

- Reiter **Favoriten** heißt jetzt **Talkgroups** und zeigt die vollständige gemeinsame Kanalliste.
- Favoriten sind Sterne innerhalb dieser Gesamtliste, keine separate Datenquelle.
- Weltweite BrandMeister-Talkgroups sind im lokalen Offline-Cache enthalten.
- **BrandMeister aktualisieren** lädt `https://api.brandmeister.network/v2/talkgroup`.
- Persönliche Namen, Notizen, TS, Rufart und Reihenfolge bleiben lokal erhalten.
- Die Betriebssuche und der Reiter Talkgroups verwenden exakt dieselbe Datenbasis.

## CarenDMR 0.1.7.4.2 – Einheitliche DMR-Kanalquelle

- Talkgroup-Suche und Favoriten verwenden nun dieselbe zusammengeführte Kanalliste.
- Favoriten sind Metadaten eines DMR-Kanals statt einer getrennten Auswahlwelt.
- Persönlicher Name, Notiz und Reihenfolge bleiben in `favorites.local.json` erhalten.
- Favoriten werden in der Talkgroup-Suche mit Stern gekennzeichnet und zuerst gezeigt.
- Private Favoriten ohne Eintrag im Basisverzeichnis sind ebenfalls suchbar.
- Die separate Favoriten-Combobox auf der Betriebsseite wurde entfernt.
- Der kleine Stern steht direkt links vor dem Talkgroup-Suchfeld.
- Favoriten-Reiter, Drag-and-drop, Tastatursortierung sowie Import/Export bleiben erhalten.

## CarenDMR 0.1.7.4.2 – DMR-Kanal-Favoriten

- Favoriten-Combobox und Stern direkt im Bereich „DMR-Kanal“.
- Der aktuelle Kanal kann mit vorbelegtem Standardnamen als Favorit gespeichert und persönlich umbenannt werden.
- Mehrzeilige Notiz für Runden, Rundsprüche und andere Hinweise.
- Neuer Hauptreiter „Favoriten“ mit kompakter Tabelle: eigener Name, Standardname, TG/DMR-ID, TS, R und Notizvorschau.
- Reihenfolge per Drag-and-drop sowie Alt+Pfeil hoch/runter; oberste Favoriten stehen in der Combobox zuerst.
- Enter oder Doppelklick übernimmt einen Favoriten auf die Betriebsseite und setzt den Fokus auf „Verbinden“; keine automatische Verbindung.
- Import und Export in CarenDMR-JSON und CSV; Dubletten werden über Ziel, Timeslot und Rufart verhindert.
- Persönliche Namen und Notizen bleiben getrennt vom offiziellen Talkgroup-Verzeichnis.
- Persistenz in `config/favorites.local.json`.

## CarenDMR 0.1.7.3.8 – Gespeicherten Talkgroup-Namen wiederherstellen

- Beim Programmstart wird der Name der zuletzt gespeicherten bekannten Talkgroup erneut aus dem lokalen Verzeichnis aufgelöst.
- TG, Timeslot, Rufart und Name werden über den zentralen DMR-Kanalpfad gemeinsam wiederhergestellt.
- Unbekannte TGs und private DMR-IDs bleiben ohne erfundenen Namen.
- Regressionstest sichert den Neustart mit bekanntem Talkgroup-Namen ab.

## CarenDMR 0.1.7.3.8 – Zentrale DMR-Kanalübernahme

- Talkgroup-Name bleibt nach Enter-Übernahme aus der Suchliste sichtbar.
- Suchtextänderungen verändern den Namen der bereits übernommenen aktuellen TG nicht mehr.
- TG, Name, Timeslot und Rufart werden zentral über einen gemeinsamen Kanalpfad aktualisiert.
- Manuelle TG-Eingabe und Auswahl aus der Trefferliste verwenden denselben Aktualisierungsweg.
- Laufende Statusaktualisierungen lösen den bekannten Talkgroup-Namen erneut auf.
- Regressionstests sichern den Fehler dauerhaft ab.

## CarenDMR 0.1.7.3.6 – Talkgroup-Name bei aktueller TG

- Der bekannte Name des aktuell gewählten DMR-Kanals steht jetzt direkt unter „Aktuelle TG“.
- Die bisherige Namenszeile unter dem Suchfeld wurde entfernt.
- Aktualisierung funktioniert bei manueller TG-Eingabe und bei Auswahl aus der Trefferliste.
- Bei unbekannter TG bleibt die Namenszeile leer.
- Funklogik, Suche, Enter-Verhalten und Pflicht-Hotkeys bleiben unverändert.

## CarenDMR 0.1.7.3.4 – Enter-Shortcut-Konflikt behoben

- Globale Return-/Enter-Shortcuts im Hauptfenster entfernt.
- Enter erreicht dadurch wieder die lokale Talkgroup-Suche und übernimmt den markierten Treffer.
- Die bestehende lokale Behandlung für Pfeiltasten, Escape und Enter bleibt unverändert.
- Buttons verwenden ihr natives Qt-Tastaturverhalten; Pflicht-Hotkeys F5, F6, F7 und Space bleiben unverändert.
- Regressionstest verhindert eine erneute globale Bindung von Return/Enter.

## CarenDMR 0.1.7.3.4 – Talkgroup-Suche Enter-Übernahme zuverlässig

- Enter wird bereits auf der allgemeinen Qt-Event-Ebene abgefangen und übernimmt den markierten Treffer zuverlässig.
- Die markierte Trefferzeile wird unabhängig vom Fokuszustand des Popups intern nachgeführt.
- Enter übernimmt den markierten Treffer jetzt zuverlässig über die interne Trefferliste.
- Pfeil nach unten öffnet eine mit Escape geschlossene Trefferliste erneut, sofern Suchtext vorhanden ist.
- Escape behält Suchtext und Eingabefokus unverändert.
- Trefferliste zeigt nur noch zwei ruhige Spalten: Name und TG/DMR-ID.
- Timeslot und Rufart bleiben Bestandteil des Kanals, werden in der Suchübersicht aber nicht mehr angezeigt.
- Das Suchfeld behält beim Öffnen der Trefferliste den Tastaturfokus.
- Weitere Ziffern und Buchstaben grenzen die Treffer fortlaufend ein.
- Pfeil hoch/runter markiert Treffer, Enter übernimmt den Kanal zuverlässig.
- Escape schließt die Liste, erhält den Suchtext und lässt den Fokus im Talkgroup-Feld.
- Keine automatische Verbindung; F5 bleibt der bewusste Verbindungsbefehl.

## CarenDMR 0.1.7.2 – DMR-Kanal V1

- Bereich „Funkziel“ auf der Betriebsseite in „DMR-Kanal“ umbenannt.
- Eingabefeld fachlich einheitlich als „Talkgroup“ bezeichnet.
- Neues zentrales Domain-Modell `DmrChannel` für Ziel, Timeslot und Rufart.
- Modell ist bereits für Namen, Land und Beschreibung des späteren TG-Verzeichnisses vorbereitet.
- Keine Änderung an Funklogik, Hotkeys, Fokusfolge oder Verbindungsvorgang.

## CarenDMR 0.1.7.1 – Betriebsanzeigen V1

- Nicht klickbare LED-/Displayanzeige für Getrennt, Verbindet, Empfang, Senden und Fehler.
- Sichtbares MIC-/TX-Pegelmeter mit Peak-Hold.
- Sichtbares RX-Pegelmeter mit Peak-Hold.
- Beide Pegelanzeigen sind nicht fokussierbar und erzeugen keine eigenen Screenreader-Ausgaben.
- Der AMBE-Bereitschaftstext wurde von der Betriebsseite entfernt; Codec-Prüfung bleibt unter Einstellungen → Codec / Decoder.
- Hotkeys, Tab-Reihenfolge, PTT-Vorlauf, AudioCue und Funklogik bleiben unverändert.

## CarenDMR 0.1.6.8 – TS/RA Keyboard Workflow Final

- Timeslot und Rufart bleiben sichtbar und per Maus bedienbar.
- Beide Statusgruppen sind aus der Tab-Reihenfolge entfernt.
- Tastaturbedienung erfolgt ausschließlich über die konfigurierten Hotkeys.
- Hotkey-Hinweise werden dynamisch aus dem Eingabemanager angezeigt.
- F6/F7 beziehungsweise die individuell belegten Tasten erzeugen genau eine kurze Fachansage.
- Verbinden, PTT, Timeslot und Rufart sind Pflicht-Hotkeys und können nicht gelöscht werden.

## CarenDMR 0.1.6.7 – AudioCue Initialisierungsfix

- Startabsturz behoben: `AudioCuePlayer` verwendet den bereits initialisierten `AudioSendService`.
- Keine Installationsänderung erforderlich.
- Radio Controls, Accessibility und Funklogik unverändert.

---

## CarenDMR 0.1.6.6 – Field-Test Audio & Accessibility Final

- Programmstart setzt den Fokus direkt auf „Neue Talkgroup“.
- Timeslot und Rufart haben kurze Accessibility-Namen ohne zusätzliche Hilfetexte.
- F6/F7 erzeugen keine zweite parallele Manager-Ansage mehr.
- PTT-Vorlauf wird explizit aus der Einstellung verwendet und hängt nicht mehr von der unzuverlässigen Qt-Erkennung des Screenreaders ab.
- Ein eigener lokaler heller Start-Beep erklingt vollständig vor dem tatsächlichen TX.
- Nach sicher beendetem TX erklingen zwei kurze lokale End-Beeps.
- Quittungstöne werden über das gewählte Wiedergabegerät abgespielt und gelangen nicht in den Mikrofon-/Sendepfad.

## CarenDMR 0.1.6.6 – Accessibility Field-Test Polish

## Accessibility Field-Test Polish

- Timeslot und Rufart geben beim Tabben den aktuellen Wert in der zugänglichen Beschreibung aus.
- Verbinden/Trennen besitzt in jedem Zustand einen eindeutigen zugänglichen Namen.
- Eigener heller Doppelton (1200/1600 Hz) direkt vor dem tatsächlichen TX-Start.
- Übergeordnete Betriebsseite liefert keine unnötige Gruppenansage mehr.
- Funklogik, Layout und Hotkeys unverändert.

## Korrektur

- Der getrennte Initialzustand mit der historischen Default-TG 91 überschreibt nicht mehr die aus `config/operating.local.json` geladene letzte Talkgroup.
- TG, Timeslot und Rufart erscheinen nach einem Neustart wieder exakt wie vor dem Beenden.

- Letzte Talkgroup, Timeslot und Rufart werden dauerhaft gespeichert und beim Start geladen.
- F6/F7 sowie Mausklicks speichern TS und Rufart unmittelbar.
- TS1/TS2 und Gruppe/Privat besitzen feste Breiten; das Layout verschiebt sich beim Umschalten nicht.
- Der Sendebutton heißt durchgehend TX: grün sendebereit, rot während tatsächlichem TX.
- Der Sekundenzähler läuft nur während tatsächlichem TX, stoppt sofort und wird danach geleert.

- TS und Rufart als kleine, optisch zurückhaltende TG-Flags
- Maus wählt direkt; Tastatur schaltet weiterhin ausschließlich mit F6/F7
- Tab erreicht jeweils den aktiven TS- und Rufart-Status
- TX-Zähler stoppt und verschwindet sofort beim Wechsel zurück zu RX
- TX/RX-Schaltfläche bleibt positionsstabil
- eigener lokaler 880-Hz-Funkton statt Windows-Systemton
- tatsächlicher TX startet erst nach vollständig abgespieltem Startton

## CarenDMR 0.1.6.1 – Radio Controls Polish

- TS1/TS2 und Gruppe/Privat sind jetzt normale, nicht checkbare Segment-Schaltflächen. Dadurch meldet der Screenreader keine Checkbox-/Kontrollkästchen-Rolle mehr.
- CarenDMR verwaltet die Auswahl intern und kennzeichnet den aktiven Segment-Schalter nur optisch sowie mit einem kurzen fachlichen AccessibleName.
- Tab-Reihenfolge korrigiert: Neue TG → aktiver Timeslot → aktive Rufart → Verbinden.
- Segment-Schaltflächen kleiner und dezenter gestaltet, damit sie die Betriebsseite nicht dominieren.
- Der TX-Sekundenzähler reserviert dauerhaft seinen Platz. Der TX/RX-Button bewegt sich beim Ein- und Ausblenden der Zahl nicht mehr.
- Der Zähler enthält nur während tatsächlichem TX eine Zahl, beginnt bei jeder Aussendung wieder bei 0 und bleibt für Screenreader stumm.
- Bei aktivem nativen Accessibility-System ertönt nach dem eingestellten PTT-Vorlauf ein kurzer lokaler Signalton. Erst 150 ms danach werden Mikrofon und DMR-TX gestartet; der Ton gelangt nicht in den Sendepfad.
- Funkkern, F5/F6/F7, Space, Audio, QSO-Historie und bestehende Konfiguration bleiben unverändert.

## CarenDMR 0.1.5.0 – Radio Workflow

- PTT-Bedienung auf kurze Funkbegriffe umgestellt: `TX` im Empfang und `RX` während einer laufenden Sendung.
- Bei aktivem nativen Accessibility-System wartet CarenDMR 1,2 Sekunden, bevor Mikrofon und DMR-TX tatsächlich starten. Dadurch kann Narrator/VoiceOver die kurze `RX`-Ansage beenden, bevor die Aussendung beginnt.
- Sichtbarer TX-Sekundenzähler zählt 0, 1, 2, 3 … hoch.
- Der Sekundenzähler ist nicht fokussierbar und besitzt keinen zugänglichen Namen; er wird nicht vorgelesen.
- Timeslot und Rufart verwenden auch sichtbar die vollständigen Bezeichnungen `Timeslot 1/2`, `Gruppenruf` und `Privatruf`, damit Screenreader den fachlichen Namen sicher erhalten.
- Zweiter Druck während des Screenreader-Vorlaufs bricht den noch nicht gestarteten TX sauber ab.
- Funkkern, Verbindung, Hotkeys, Tab-Reihenfolge, Einstellungen und QSO-Historie bleiben unverändert.

## CarenDMR 0.1.3.5 – Funkorientierte Accessibility

- Eigene Ansagen während der TG-Eingabe vollständig entfernt.
- Keine zusätzlichen Accessibility-Ereignisse mehr für einzelne Ziffern oder Backspace.
- Narrator/NVDA/JAWS/VoiceOver übernehmen das native Zeichen-Echo allein.
- Beim Verbinden wird der tatsächlich im Feld stehende Wert genau einmal ziffernweise als neue Talkgroup bestätigt.
- Funklogik, Layout, Hotkeys und Tab-Reihenfolge unverändert.

## CarenDMR 0.1.3.2 – Accessibility-Ereigniskette bereinigt

- Verbindungsbutton bleibt während Aufbau/Trennung fokussierbar; kein Zwischenfokus auf Mic-Gain.
- Keine gesprochenen Übergangsmeldungen für CONNECTING/DISCONNECTING.
- Nach F5: Fokus auf PTT, danach genau eine kurze Meldung „Verbunden“.
- Startkontext-Timer wird beim Verbindungsaufbau gestoppt, damit keine verspätete Vollansage dazwischenfunkt.
- Wiederholte State-Updates erzeugen keine zusätzlichen Ansagen.

## CarenDMR 0.1.3.1.1 – Accessibility Workflow Fix

- Native Qt-Ankündigungen über QAccessibleAnnouncementEvent.
- Nach erfolgreichem F5-Verbinden springt der Fokus auf PTT.
- Nach Trennen bleibt der Fokusablauf Neue Talkgroup erhalten.
- Kurze Accessibility-Namen für Mic-Gain und RX-Lautstärke ohne doppelte Beschreibung.

- Mic-Gain und RX-Lautstärke besitzen eindeutige native Accessibility-Namen und Prozentwerte.
- Beim Programmstart und beim Wechsel auf Betrieb wird der aktuelle Funkkontext kompakt bereitgestellt.
- Verbinden, Trennen, Senden und Rückkehr zum Empfang melden kurze native Zustandsänderungen.
- QSO-Historienzellen liefern zusätzlich zum Zellinhalt die jeweilige Spaltenüberschrift.
- Keine eigene Desktop-TTS; Narrator, NVDA, JAWS und VoiceOver bleiben für die Sprachausgabe zuständig.
- Keine Änderung an Funklogik, Hotkeys, Tab-Reihenfolge oder sichtbarem Layout.

## CarenDMR 0.1.2.1 – Design-System-Fix

- Initialisierungsfehler im Hotkey-Reiter beim Öffnen der Einstellungen behoben.
- Native Fokusrechtecke direkt um Reitertexte entfernt; gelber Fokus bleibt um das vollständige Bedienelement.
- Statusanzeige und Verbindungsbutton semantisch getrennt: Status flacher, Aktion höher, beide bündig und gleich breit.
- Keine Änderung an Funklogik, Hotkeys, Tab-Reihenfolge oder QSO-Historie.

## CarenDMR 0.1.1 – Theme Engine & Accessibility

- Alle Qt-Farben und Grundstile zentral in `carendmr/ui_qt/theme.py`.
- Dark Theme anwendungsweit auf Hauptfenster, Historie, Einstellungen und Dialoge angewendet.
- Schwarz-auf-Schwarz-Darstellung beseitigt.
- Kontrast für Text, Tabellen, Formulare, Gruppenfelder und deaktivierte Zustände erhöht.
- Gelber, deutlich sichtbarer Fokusrahmen für Tastaturbedienung.
- Bestehendes Layout, Tab-Reihenfolge, Hotkeys und Fachlogik unverändert.

## CarenDMR 0.0.28.3 – Qt-Einstellungen Bedienkorrekturen

- Betriebsseite wieder für normale Fenstergröße verdichtet.
- Mic-Gain und RX-Lautstärke stehen kompakt nebeneinander; Stumm und AGC bleiben direkt erreichbar.
- RX-Lautstärke auf der Betriebsseite auf 0 bis 100 Prozent begrenzt. Erweiterte Verstärkung bis 400 Prozent bleibt im Audio-Reiter als Zusatzverstärkung verfügbar.
- RadioID-Aktualisierungsstatus wird unmittelbar in der RadioID-Kachel angezeigt.
- Vocoder-Plugins ohne klassische Dateiendung werden angezeigt und im Pluginordner automatisch erkannt.
- Keine Änderungen an Funkbetrieb, QSO-Historie oder Bedienlogik.

## CarenDMR 0.0.28.1

- Rekursion in der Tab-Behandlung der QSO-Historie behoben.
- Tab verlässt die Tabelle jetzt über feste Fokusziele; Shift+Tab kehrt stabil zurück.
- QSO-Status der aktuellen Station auf der Betriebsseite ergänzt.
- Änderungen an „Gesprochen“ werden sofort zwischen Historie und Betrieb synchronisiert.

## CarenDMR 0.0.28.0

- QSO-Historie als zweiter Qt-Hauptreiter portiert.
- Vorhandene SQLite-Daten werden unverändert genutzt.
- Suche, Stationsübersicht, Detailansicht und QSO-Bestätigung ergänzt.
- Tabellenbedienung mit Pfeiltasten sowie sauberem Tab-Ausstieg.
- F8 Betrieb, F9 Historie und F11 QSO bestätigen angebunden.
- Funkbetrieb und Einstellungen unverändert.

## 0.2.1.12 – AMBE Codec Lab

- Neuer Offline-Test `tools/ambe_codec_lab.py`: kein BrandMeister, kein TX und kein Parrot erforderlich.
- Eine vorhandene `03_vor_ambe_8k.wav` wird unverändert als feste Hörreferenz verwendet.
- Dasselbe AMBE-Codewort wird über zwei Decoderpfade verglichen: aktueller CarenDMR-mbelib-Decoder und das konfigurierte DroidStar-Vocoder-Plugin.
- Die native Vocoder-Bridge stellt dafür zusätzlich `decode_2450x1150` bereit.
- Ausgabe: Eingang, CarenDMR/mbelib-Loopback, DroidStar-Plugin-Loopback, AMBE-Frames und `report.json`.
- Keine Änderung an Live-TX, DMR-Paketierung, DSP, Mic-Gain oder BrandMeister-Verhalten.

## 0.2.1.11 – Pegelpfad vor AMBE messbar

- Geführte Audio-Tests erzeugen zusätzlich `level_path.json`.
- Der Bericht weist RMS, Peak und Crest-Faktor für Mikrofon roh, nach Mic-Gain, nach Sprachaufbereitung und unmittelbar vor AMBE aus.
- Für jede Stufe wird die Pegeländerung gegenüber der vorherigen Stufe in dB ausgewiesen.
- `test_metadata.json` enthält nun zusätzlich den linearen Mic-Gain-Faktor und dessen dB-Wert.
- `tx_rx_timing.log` erhält `TX_PEGELPFAD` mit Mic-Gain-Prozent, Faktor und dB-Wert.
- Wichtig: Die Messung bestätigt die bestehende Semantik: 100 % Mic-Gain = 0 dB; 25 % = Faktor 0,25 = ungefähr -12,04 dB. An der Audiobearbeitung selbst wurde bewusst noch nichts verändert.
- Keine Änderungen an DMR-Protokoll, AMBE, Parrot-Steuerung oder RX-Audio.

## 0.0.27.3 – Einstellungen abgeschlossen

- Sicherheitsabfrage vor dem Vormerken der Hotkey-Werkseinstellungen.
- Werkseinstellungen werden weiterhin erst mit Übernehmen oder OK dauerhaft gespeichert.
- Abbrechen verwirft vorgemerkte Änderungen.
- Hotkey-Tabelle verhält sich als Auswahlliste: Zeilenwechsel mit Pfeiltasten.
- Tab verlässt die Tabelle und setzt die normale Dialognavigation fort.
- Keine Änderungen am Funkbetrieb oder an der bestehenden Bedienlogik.

## 0.0.27.2 – Eingabemanager V1

- Freie Hotkey-Textfelder entfernt.
- Tastenkombinationen werden über echte Qt-Tastaturereignisse erfasst.
- Übersicht mit Funktion und aktueller Zuordnung ergänzt.
- Freie, belegte und gesperrte Kombinationen werden unmittelbar angezeigt.
- Bereits belegte Kombinationen können nach Rückfrage neu zugeordnet werden.
- Die bisherige Funktion bleibt danach ohne Zuordnung.
- Einzelne Zuordnungen können entfernt werden.
- Nicht zugeordnete Funktionen werden dauerhaft gespeichert.
- Werkseinstellungen können vorgemerkt und mit Übernehmen oder OK gespeichert werden.
- Änderungen werden ohne Programmneustart aktiv.
- Funkbetrieb und Betriebsinformationen aus 0.0.27.1 bleiben unverändert.

## 0.0.27.2 – Qt-Einstellungen, Stufe 1

- Separates Qt-Einstellungsfenster über Programm > Einstellungen oder Strg+,
- Mikrofon und Wiedergabegerät auswählen und neu einlesen.
- Mic-Gain und Empfangslautstärke einstellen.
- Empfang stummschalten und AGC schalten.
- Diagnosemodus und Audio-Diagnose-WAV schalten.
- Änderungen mit Übernehmen oder OK speichern; Abbrechen verwirft sie.
- Stabiler Qt-Betrieb aus 0.0.26.5 bleibt unverändert.

- Radiobutton-Gruppen werden bereits beim Programmstart korrekt in den Tabpfad eingebunden.
- Tab landet bei Timeslot und Rufart sofort auf dem aktuell ausgewählten Radiobutton.
- Nach jeder Umschaltung folgt der Tabfokus weiterhin dem ausgewählten Wert.
- Keine weiteren Funktions- oder Layoutänderungen.

## CarenDMR 0.0.26.4 – Qt-Betrieb Stable Baseline

- Enter aktiviert den aktuell fokussierten Button.
- Leertaste aktiviert einen fokussierten Button statt global PTT auszulösen.
- Außerhalb eines fokussierten Buttons bleibt Leertaste der PTT-Toggle.
- Enter-Sonderbehandlung im TG-Eingabefeld entfernt.
- Keine weiteren Funktions- oder Layoutänderungen.

## CarenDMR 0.0.26.3 – F5-Verbindung und Talkgroup-Übernahme

- F5 toggelt Verbinden und Trennen.
- Beim Verbinden wird eine eingetragene neue Talkgroup zuerst übernommen.
- Nach dem Trennen springt der Fokus in „Neue Talkgroup“.
- Enter übernimmt die neue Talkgroup und fokussiert „Verbinden“.
- Timeslot 1 und 2 sind echte Radiobuttons; F6 schaltet sichtbar um.

## CarenDMR 0.0.26.3 – Qt-Betrieb: Hotkeys und Zustände

- F5 setzt den Fokus in das Feld **Neue Talkgroup**.
- Zwei-Felder-Bedienung: aktuelle TG als Anzeige, neue TG als leeres Eingabefeld.
- Enter übernimmt die neue TG und setzt den Fokus auf **Verbinden**.
- F6 schaltet Timeslot 1/2 sichtbar um.
- F7 schaltet Gruppenruf/Privatruf sichtbar um.
- Nach TX setzt ein aktiver RX-Zustand Statusleiste und TX-Anzeige auf **Empfang aktiv** zurück.

---

## CarenDMR 0.0.26.0 – Qt-Migration, Stufe 1: funktionaler Betrieb

- Neuaufbau auf Basis der stabilen 0.0.25.2.
- Funktionaler Qt-Betrieb statt Accessibility-Mock.
- Echte BrandMeister-, RX-, Audio-, AMBE- und PTT-Anbindung.
- Desktop-PTT als Toggle per Schaltfläche oder Leertaste.
- Tkinter bleibt mit `--gui-tk` als Rückfallebene erhalten.
- Keine eigene TTS und keine Screenreader-Sonderlogik in dieser Stufe.
- 279 Tests und 20 Untertests bestanden.

## 0.0.25.2

- TTS- und Fokus-Engine V2 mit dauerhaftem Windows-SAPI-Prozess.
- Fokusmeldungen werden als vollständige atomare Sätze ausgegeben.
- Schnelle Fokuswechsel werden auf die zuletzt erreichte Position reduziert.
- Geschlossener Tab-Kreis im Betrieb: Neue TG → Timeslot → Rufart → Connect → Neue TG.
- Keine Änderungen an DMR-, Audio-, Verbindungs- oder State-Machine-Kern.

## 0.0.25.1.2

- Talkgroup-Bedienung stabilisiert: aktuelle TG als Anzeige, separates leeres Feld „Neue TG“.
- Neue TG wird nur bei Eingabe übernommen; leer verwendet weiterhin die aktuelle TG.
- Fokusansagen für Timeslot und Rufart werden als vollständige, atomare Meldungen ausgegeben.
- Tab-Reihenfolge, Enter-Connect und verzögerte RX-Freigabe bleiben unverändert.

- Talkgroup wird beim Fokus vollständig markiert.
- Fokusansagen für Timeslot und Rufart werden als vollständige Meldungen ausgegeben.
- CONNECT ist per Enter und Ziffernblock-Enter auslösbar.
- Keine weiteren Workflow- oder DMR-Änderungen.

## 0.0.25.1

- Workflow V1 für Trennen, Einstellen und Verbinden.
- Talkgroup nach Disconnect vollständig markiert.
- Tab springt nur auf aktiven Timeslot und aktive Rufart.
- CONNECT folgt direkt nach Rufart.
- RX-Wiedergabe erst nach vollständiger Connect-Ansage.
- Disconnect-TTS wird vollständig beendet, bevor der Fokus auf Talkgroup gesetzt wird.
- TTS-Warteschlange wird bei Zustandswechseln bereinigt.

## 0.0.25.0

- Zentrales `carendmr/ui/design_system.py` eingeführt.
- Vier visuelle Elementklassen: Information, Eingabe, Auswahl und Aktion.
- Einheitliche semantische Farbpalette, Schriften, Abstände und Fokusrahmen.
- Talkgroup ist als helles Eingabefeld eindeutig erkennbar und im verbundenen Zustand sichtbar gesperrt.
- Timeslot und Rufart besitzen klar unterscheidbare aktive, inaktive und gesperrte Zustände.
- CONNECT/DISCONNECT und PTT nutzen einheitliche Aktionszustände mit Hover, Fokus und Deaktivierung.
- Statusflächen reagieren nicht wie Schaltflächen.
- TX-Kachel zeigt getrennt zusätzlich „Keine Verbindung“.
- Serveradresse wird nur bei tatsächlicher Verbindung angezeigt.
- Design-System-Regeln in `docs/DesignSystem.md` dokumentiert.

## 0.0.24.6.5

- Zentrale `RadioStateMachine` mit den Zuständen `DISCONNECTED`, `CONNECTING`, `CONNECTED`, `TRANSMITTING`, `DISCONNECTING` und `ERROR`.
- PTT-Freigabe, CONNECT/DISCONNECT und Editierbarkeit von TG, TS und Rufart werden nur noch aus diesem Zustand abgeleitet.
- Nach erfolgreichem Connect wird die TX-Taste zuverlässig freigegeben.
- TX-Start und TX-Ende synchronisieren denselben zentralen Betriebszustand.
- Technische RX-Zustände können die State Machine nach Thread-Ende oder Fehler wieder an die Realität angleichen.
- Regressionstests für erlaubte und verbotene Zustandswechsel ergänzt.

## 0.0.24.6.4

- TG-Wechsel-Schaltfläche aus dem Betriebsbereich entfernt.
- Talkgroup, Timeslot und Rufart sind nur im getrennten Zustand editierbar.
- Nach erfolgreichem Connect springt der Fokus auf PTT.
- Nach Disconnect ist PTT gesperrt und der Fokus springt auf Talkgroup.
- Interne BrandMeister-RX-Wiederanmeldungen nach TX bleiben sprachlich stumm.
- Talkgroups werden durch Caren Assist überall ziffernweise gesprochen.

## 0.0.24.6.3

- Fokusumrandung deutlich verstärkt.
- PTT global und unabhängig von Reiter/Fokus sicher beendet.
- TX-Taste nach Sendestart wieder bedienbar.
- Reiterwechsel und Programmende lösen sicheren TX-Abbruch aus.
- ConnectionManager bereinigt stale RX-Zustände vor Connect.
- Verbindungsfehler werden in GUI und Ereignislog abgefangen.
- Regressionstests für Fokus, PTT und stale RX ergänzt.

## 0.2.1.12 – AMBE Codec Lab

- Neuer Offline-Test `tools/ambe_codec_lab.py`: kein BrandMeister, kein TX und kein Parrot erforderlich.
- Eine vorhandene `03_vor_ambe_8k.wav` wird unverändert als feste Hörreferenz verwendet.
- Dasselbe AMBE-Codewort wird über zwei Decoderpfade verglichen: aktueller CarenDMR-mbelib-Decoder und das konfigurierte DroidStar-Vocoder-Plugin.
- Die native Vocoder-Bridge stellt dafür zusätzlich `decode_2450x1150` bereit.
- Ausgabe: Eingang, CarenDMR/mbelib-Loopback, DroidStar-Plugin-Loopback, AMBE-Frames und `report.json`.
- Keine Änderung an Live-TX, DMR-Paketierung, DSP, Mic-Gain oder BrandMeister-Verhalten.

## 0.2.1.11 – Pegelpfad vor AMBE messbar

- Geführte Audio-Tests erzeugen zusätzlich `level_path.json`.
- Der Bericht weist RMS, Peak und Crest-Faktor für Mikrofon roh, nach Mic-Gain, nach Sprachaufbereitung und unmittelbar vor AMBE aus.
- Für jede Stufe wird die Pegeländerung gegenüber der vorherigen Stufe in dB ausgewiesen.
- `test_metadata.json` enthält nun zusätzlich den linearen Mic-Gain-Faktor und dessen dB-Wert.
- `tx_rx_timing.log` erhält `TX_PEGELPFAD` mit Mic-Gain-Prozent, Faktor und dB-Wert.
- Wichtig: Die Messung bestätigt die bestehende Semantik: 100 % Mic-Gain = 0 dB; 25 % = Faktor 0,25 = ungefähr -12,04 dB. An der Audiobearbeitung selbst wurde bewusst noch nichts verändert.
- Keine Änderungen an DMR-Protokoll, AMBE, Parrot-Steuerung oder RX-Audio.

## 0.0.27.3 – Einstellungen abgeschlossen

- Sicherheitsabfrage vor dem Vormerken der Hotkey-Werkseinstellungen.
- Werkseinstellungen werden weiterhin erst mit Übernehmen oder OK dauerhaft gespeichert.
- Abbrechen verwirft vorgemerkte Änderungen.
- Hotkey-Tabelle verhält sich als Auswahlliste: Zeilenwechsel mit Pfeiltasten.
- Tab verlässt die Tabelle und setzt die normale Dialognavigation fort.
- Keine Änderungen am Funkbetrieb oder an der bestehenden Bedienlogik.

## 0.0.24.6.1

- Lokaler 10-Sekunden-Mikrofontest ohne Funkübertragung.
- Live-Anzeige von TX-Pegel, Peak und Bewertung während der Mic-Gain-Kalibrierung.
- Talkgroup-Eingabe auf Ziffern begrenzt.
- Reiterwechsel beendet eine laufende PTT sicher.

## 0.0.24.5
Qualitätssprint für kurze Sprachmeldungen, vereinfachten F2-Ablauf und zuverlässige Connect-/Disconnect-Audiofolge.

- F2 öffnet Betrieb und fokussiert direkt die Talkgroup; der zusätzliche Assistentendialog entfällt.
- Fokusmeldungen wurden auf Feldname und Wert verkürzt.
- F3 verwirft ausstehende Fokusmeldungen und spricht ausschließlich den Betriebszustand.
- F5 hält RX bis zum Ende der vollständigen Verbindungsansage gesperrt.
- TG-/TS-/Rufart-Wechsel setzt die RX-Sperre vor Beginn des technischen Wechsels.
- Nach Disconnect wird erst nach beendetem RX-Abbau „Verbindung getrennt“ gesprochen.

Bedienungs- und Hotkey-Framework V1 mit geführtem Talkgroup-Wechsel, konfigurierbaren Bedienfunktionen, Fokusansagen und Kontext-Hilfe.

## 0.0.24.3.2 – Audio Manager V1

- Funk-Audio und Caren Assist werden erstmals koordiniert.
- Vor TX spricht Caren Assist kurz „Senden“; die Mikrofonaufnahme startet erst nach Ende der Ansage plus 150 ms Reserve.
- Nach TX spricht Caren Assist unmittelbar „Empfang“.
- Parrot-RX-Audio wird bis zum Ende der kurzen Empfangsansage gepuffert und anschließend vollständig wiedergegeben.
- Technische Zwischenmeldungen beim TG-Wechsel werden zu einer kompakten Betriebsansage zusammengefasst.
- Veraltete TTS-Warteschlangeneinträge werden vor TX/RX-Ansagen verworfen.
- DMR-, AMBE- und TX-Timingkern bleiben unverändert.

## 0.0.24.3.1 – Caren Assist V1 und letzter Betriebszustand

- Erste abschaltbare, lokale Sprachausgabe für wichtige Betriebszustände.
- TTS läuft über eine eigene Queue und blockiert weder GUI noch DMR-Kern.
- Letzte Talkgroup, Timeslot und Rufart werden sofort lokal gespeichert und beim Start wiederhergestellt.
- Sprachaktivierung wird ebenfalls lokal gespeichert.
- Strukturierte Meldungen für Verbindung, Empfang, TX und Fehler ergänzt.
- Keine Änderung am DMR-, AMBE- oder Audiokern.

## 0.0.24.3.1 – Caren Assist Framework V1

- Informationsereignisse um Bedienkontext und strukturierte Metadaten erweitert.
- Getrennte Kanäle für GUI, spätere Sprachführung und Diagnose-/Logausgabe.
- Ringpuffer-Historie mit letzter Meldung und letzten Ereignissen für spätere Wiederholfunktionen.
- Leichtgewichtige Laufzeitdiagnose für Gesamtverteilung, GUI, Sprache und Logging.
- Queue-Tiefe, Maximalwert und Warnschwellen bei 5, 20 und 50 Millisekunden.
- Betrieb, QSO-Historie und Einstellungen setzen ihren Bedienkontext automatisch.
- DMR-, Audio- und TX/RX-Kern unverändert.

## 0.2.1.12 – AMBE Codec Lab

- Neuer Offline-Test `tools/ambe_codec_lab.py`: kein BrandMeister, kein TX und kein Parrot erforderlich.
- Eine vorhandene `03_vor_ambe_8k.wav` wird unverändert als feste Hörreferenz verwendet.
- Dasselbe AMBE-Codewort wird über zwei Decoderpfade verglichen: aktueller CarenDMR-mbelib-Decoder und das konfigurierte DroidStar-Vocoder-Plugin.
- Die native Vocoder-Bridge stellt dafür zusätzlich `decode_2450x1150` bereit.
- Ausgabe: Eingang, CarenDMR/mbelib-Loopback, DroidStar-Plugin-Loopback, AMBE-Frames und `report.json`.
- Keine Änderung an Live-TX, DMR-Paketierung, DSP, Mic-Gain oder BrandMeister-Verhalten.

## 0.2.1.11 – Pegelpfad vor AMBE messbar

- Geführte Audio-Tests erzeugen zusätzlich `level_path.json`.
- Der Bericht weist RMS, Peak und Crest-Faktor für Mikrofon roh, nach Mic-Gain, nach Sprachaufbereitung und unmittelbar vor AMBE aus.
- Für jede Stufe wird die Pegeländerung gegenüber der vorherigen Stufe in dB ausgewiesen.
- `test_metadata.json` enthält nun zusätzlich den linearen Mic-Gain-Faktor und dessen dB-Wert.
- `tx_rx_timing.log` erhält `TX_PEGELPFAD` mit Mic-Gain-Prozent, Faktor und dB-Wert.
- Wichtig: Die Messung bestätigt die bestehende Semantik: 100 % Mic-Gain = 0 dB; 25 % = Faktor 0,25 = ungefähr -12,04 dB. An der Audiobearbeitung selbst wurde bewusst noch nichts verändert.
- Keine Änderungen an DMR-Protokoll, AMBE, Parrot-Steuerung oder RX-Audio.

## 0.0.27.3 – Einstellungen abgeschlossen

- Sicherheitsabfrage vor dem Vormerken der Hotkey-Werkseinstellungen.
- Werkseinstellungen werden weiterhin erst mit Übernehmen oder OK dauerhaft gespeichert.
- Abbrechen verwirft vorgemerkte Änderungen.
- Hotkey-Tabelle verhält sich als Auswahlliste: Zeilenwechsel mit Pfeiltasten.
- Tab verlässt die Tabelle und setzt die normale Dialognavigation fort.
- Keine Änderungen am Funkbetrieb oder an der bestehenden Bedienlogik.

## 0.0.24.1 – Bedienungsframework V1

- Timeslot 1/2 als direkt erreichbare, vertikal angeordnete Auswahlschalter umgesetzt.
- Rufart Gruppe/Privat als direkt erreichbare, vertikal angeordnete Auswahlschalter umgesetzt.
- Aktive Auswahl wird nicht nur farblich, sondern zusätzlich mit Text und gedrücktem Zustand angezeigt.
- Pfeiltasten hoch/runter wechseln innerhalb der beiden Auswahlgruppen.
- Plattformneutrales Fokusmodell mit Steuerelement-ID, GUI-Name, Assist-Name und Rolle eingeführt.
- Änderungen an Timeslot und Rufart erzeugen strukturierte Betriebsereignisse für GUI und spätere Sprachausgabe.
- DMR-, Audio-, TX/RX- und Verbindungslogik unverändert.

## 0.0.24.0

- Zentralen Informationsmanager mit getrennten visuellen und sprachlichen Ausgabekanälen eingeführt.
- Strukturierte Meldungen besitzen Code, Kurztext, Langtext, Kategorie, Priorität und Handlungshinweis.
- Bestehendes Ereignisprotokoll bleibt kompatibel und nutzt intern den Informationsmanager.
- Bereichswechsel und Startbereitschaft liefern erstmals strukturierte Betriebsinformationen.
- Grundlage für Caren Assist und die spätere Raspberry-Pi-Sprachführung geschaffen.

## 0.0.23.9

- WAV-Audiodiagnose im Bereich Einstellungen > Diagnose schaltbar.
- Standardmäßig deaktiviert, um unnötige WAV-Dateien im Normalbetrieb zu vermeiden.
- Einstellung wird sofort lokal gespeichert.
- TX- und Parrot-RX-Diagnosedateien werden nur bei aktivierter Option erzeugt.

## 0.0.23.8 – Gefilterter TX-Sprachresampler

- Ersetzt die einfache Paarmittelung bei 16→8 kHz durch einen kontinuierlichen 63-Tap-FIR-Sprachtiefpass.
- Verhindert Aliasanteile oberhalb des AMBE-Sprachbands.
- PCM-Framebildung, AMBE-Encoder, DMR-Paketierung und TX/RX-Timing bleiben unverändert.
- TX- und Parrot-RX-Diagnose-WAVs bleiben aktiv.

## 0.2.1.12 – AMBE Codec Lab

- Neuer Offline-Test `tools/ambe_codec_lab.py`: kein BrandMeister, kein TX und kein Parrot erforderlich.
- Eine vorhandene `03_vor_ambe_8k.wav` wird unverändert als feste Hörreferenz verwendet.
- Dasselbe AMBE-Codewort wird über zwei Decoderpfade verglichen: aktueller CarenDMR-mbelib-Decoder und das konfigurierte DroidStar-Vocoder-Plugin.
- Die native Vocoder-Bridge stellt dafür zusätzlich `decode_2450x1150` bereit.
- Ausgabe: Eingang, CarenDMR/mbelib-Loopback, DroidStar-Plugin-Loopback, AMBE-Frames und `report.json`.
- Keine Änderung an Live-TX, DMR-Paketierung, DSP, Mic-Gain oder BrandMeister-Verhalten.

## 0.2.1.11 – Pegelpfad vor AMBE messbar

- Geführte Audio-Tests erzeugen zusätzlich `level_path.json`.
- Der Bericht weist RMS, Peak und Crest-Faktor für Mikrofon roh, nach Mic-Gain, nach Sprachaufbereitung und unmittelbar vor AMBE aus.
- Für jede Stufe wird die Pegeländerung gegenüber der vorherigen Stufe in dB ausgewiesen.
- `test_metadata.json` enthält nun zusätzlich den linearen Mic-Gain-Faktor und dessen dB-Wert.
- `tx_rx_timing.log` erhält `TX_PEGELPFAD` mit Mic-Gain-Prozent, Faktor und dB-Wert.
- Wichtig: Die Messung bestätigt die bestehende Semantik: 100 % Mic-Gain = 0 dB; 25 % = Faktor 0,25 = ungefähr -12,04 dB. An der Audiobearbeitung selbst wurde bewusst noch nichts verändert.
- Keine Änderungen an DMR-Protokoll, AMBE, Parrot-Steuerung oder RX-Audio.

## 0.0.27.3 – Einstellungen abgeschlossen

- Sicherheitsabfrage vor dem Vormerken der Hotkey-Werkseinstellungen.
- Werkseinstellungen werden weiterhin erst mit Übernehmen oder OK dauerhaft gespeichert.
- Abbrechen verwirft vorgemerkte Änderungen.
- Hotkey-Tabelle verhält sich als Auswahlliste: Zeilenwechsel mit Pfeiltasten.
- Tab verlässt die Tabelle und setzt die normale Dialognavigation fort.
- Keine Änderungen am Funkbetrieb oder an der bestehenden Bedienlogik.

## 0.0.23.8 – Parrot-RX-Audiodiagnose

- Speichert das vom BrandMeister-Parrot empfangene und nach AMBE decodierte PCM als 8-kHz-WAV.
- Die Datei entsteht nur bei einem echten Parrot-Test auf 9990 / TS2 / Privat.
- Ablage unter `logs/audio_debug/` als `rx_..._03_parrot_nach_ambe_8k.wav`.
- Protokolliert den Dateipfad und die Sampleanzahl als `RX_AUDIO_DEBUG_WAV`.
- Keine Änderung an TX-Takt, Encoder, Audiopegel oder TX/RX-Umschaltung.

## 0.0.23.5 – Geglätteter TX-Sendetakt

- Windows-Timerauflösung während TX auf 1 ms angehoben.
- Hybrider Burst-Scheduler: grobes Warten per Sleep, präzise Endphase für den 60-ms-Takt.
- Ziel: gemessenen TX-Jitter von rund 9 ms deutlich reduzieren, ohne die schnelle TX/RX-Umschaltung zu verlieren.
- TX-Jitter-, Encoder- und Queue-Diagnose bleiben zur Erfolgskontrolle aktiv.

## 0.0.23.3 – Live-TX-Takt und schneller RX-Rückweg

- DMR-Sprachbursts werden nun anhand eines absoluten 60-ms-Zeitplans gesendet.
- Encoder-, Python- und Socket-Laufzeiten addieren sich nicht mehr auf jeden Burst.
- Ein wachsender Audio-Rückstand bei längeren Durchgängen wird dadurch vermieden.
- Die zusätzliche feste 250-ms-Audiowartezeit beim RX-Aufbau entfällt.
- Diagnoseprotokoll meldet Taktkorrekturen weiterhin in `logs/tx_rx_timing.log`.

## 0.0.23.1 – Echtes Live-TX-Streaming

- Mikrofon-Audio wird während gedrückter PTT fortlaufend in 8-kHz-PCM umgewandelt, AMBE-codiert und als DMR-Sprachbursts gesendet.
- Die während des schnellen RX-Abbaus aufgenommenen ersten Audioblöcke werden gepuffert und anschließend ohne Silbenverlust übertragen.
- Nach dem Loslassen folgen nur noch ein angefangener Sprachburst und der DMR-Terminator; die Wartezeit wächst nicht mehr mit der Sprechdauer.
- Parrot 9990/TS2 privat verwendet weiterhin dieselbe Verbindung zum Empfang und zur Wiedergabe des Echos.
- Normale Gruppen- und Privatrufe wechseln nach dem Streamabschluss sofort zurück auf RX.
- Millisekundenmessung bleibt zur Kontrolle des realen Live-TX-Verhaltens aktiv.

## 0.0.22.9 – TX/RX-Zeitmessung

- Persistente Millisekundenmessung für den vollständigen PTT-, TX- und RX-Rückkehrpfad ergänzt.
- Gemessen werden RX-Stopp, Mikrofonaufnahme, TX-Login, erster und letzter DMR-Frame, RX-Neustart, Audioöffnung, BrandMeister-Login und Zielaktivierung.
- Messergebnisse werden automatisch unter `logs/tx_rx_timing.log` gespeichert.
- Noch keine Änderung an Netzwerkwartezeiten oder am stabilen DMR-Kern.

## 0.0.22.8.1 – TX-Ziel korrekt übernommen

- TX verwendet jetzt die aktuell eingestellte Ziel-ID/Talkgroup, den Timeslot und die Rufart.
- Nur 9990 / TS2 / Privat wird als Parrot-Test behandelt und auf Echo überwacht.
- Normale Privat- und Gruppenrufe warten nicht mehr auf ein Parrot-Echo.
- RX-Rückkehr stellt Ziel, Timeslot und Rufart vollständig wieder her.

## 0.0.22.8 – TX-Start beschleunigt

- Mikrofonaufnahme startet unmittelbar beim Drücken der PTT.
- RX-Abbau und TX-Aufnahme laufen parallel; erste Wörter gehen während des Empfangsstopps nicht mehr verloren.
- Vor die Nutzsprache werden 240 ms DMR-Vorlauf gesetzt, damit Header und erster Sprachburst sicher aufgebaut sind.
- Nach TX wird die zuvor aktive Talkgroup-/Timeslot-Kombination weiterhin automatisch wiederhergestellt.
- QSO-Historie aus 0.0.22.7.1 bleibt unverändert.

## 0.0.22.6 – UI-Konsolidierung

- Moderne Betriebsseite aus 0.0.22.2 beibehalten.
- Moderne stationsweise QSO-Historie aus 0.0.22.3 wiederhergestellt.
- Kompakte kategorisierte Einstellungen aus 0.0.22.4 beibehalten.
- Dauerhaft gespeicherter Status „QSO bestätigt“ wieder aktiv.
- UI-Regressionstests für alle drei Hauptbereiche ergänzt.
- DMR-Kern und Funkbetrieb unverändert.

## 0.0.22.4 – Neue kompakte Einstellungen

- Einstellungsbereich vollständig in das dunkle CarenDMR-Kartenlayout überführt.
- Linke Kategorienavigation für **Audio**, **Netzwerk**, **Daten**, **Bedienung**, **Diagnose** und **Erweiterungen** ergänzt.
- Suchfeld springt per Suchbegriff direkt zur passenden Einstellungsgruppe.
- Mikrofon, Wiedergabe und AMBE-Codec in deutlich kleinere, getrennte Karten aufgeteilt.
- BrandMeister-Profil wird ohne Passwort als kompakte Statuskarte angezeigt.
- RadioID-Kontaktdaten und QSO-Datenbank logisch im Bereich **Daten** gebündelt.
- Diagnosemodus bleibt standardmäßig ausgeschaltet und ist gezielt aktivierbar.
- Platz für UDP-Logbuch, APRS, Stream Deck/Fußtaster und Plugins vorbereitet.
- Betriebsseite, BrandMeister-Protokoll, Empfang, TG-Wechsel und TX/RX-Logik unverändert.

## 0.0.22.1 – GUI-Startkorrektur

- Ungültige `padx`/`pady`-Optionen aus `tk.Listbox` entfernt.
- GUI-Start unter Tkinter geprüft.
- DMR-Kern unverändert.

## 0.0.22.0 – UI/UX-Redesign, Phase 1

- Betriebsseite als modernes dunkles Funk-Dashboard mit Kartenstruktur neu aufgebaut.
- Verbindungsleiste mit TG, Timeslot, Rufart, **TG wechseln** sowie CONNECT/DISCONNECT zusammengeführt.
- Gegenstation, Funksteuerung, Pegel und Ereignisse visuell klar priorisiert.
- Große rastende TX-Taste, Stumm-Funktion und sämtliche bestehende Funklogik unverändert weiterverwendet.
- Ausführliche `[DIAG]`-PowerShell-Ausgaben sind im Normalbetrieb standardmäßig ausgeschaltet.
- Diagnosemodus kann unter **Einstellungen → Diagnose** ein- und ausgeschaltet werden und wird lokal gespeichert.
- Zentrales Farbsystem und wiederverwendbare UI-Stile als Grundlage der weiteren Neugestaltung ergänzt.
- Keine Änderung an BrandMeister-Login, dynamischer TG-Aktivierung, Decoder, Audio, Parrot oder TX→RX-Rückkehr.

## 0.0.21.1 – Funkgeräte-Betriebsmaske

- CONNECT/DISCONNECT als zentraler Verbindungs-Toggle im Kanalbereich.
- Rufart Gruppe/Privat neben Talkgroup und Timeslot; dynamische Aktivierung und Empfangsfilter berücksichtigen die Rufart.
- Stumm-Schalter auf der Betriebsseite; Netzwerkempfang und Historie laufen stumm weiter.
- Große TX-Taste bleibt als TX AUS/TX EIN-Toggle. Beim Beenden erscheint kein irritierender Zwischenzustand mehr.
- Parrot-Ergebnis und 60-Sekunden-Sicherheitsabschaltung stehen nur noch im Ereignisprotokoll.
- Beenden bleibt als separate Schaltfläche unterhalb des Betriebsbereichs.

## 0.0.21.0 – Funkgeräte-Oberfläche

- Empfang und PTT im gemeinsamen Reiter **Betrieb** zusammengeführt.
- Hauptnavigation auf **Betrieb**, **QSO-Historie** und **Einstellungen** reduziert.
- Große rastende TX-Taste ergänzt: einmal drücken startet TX (rot), erneut drücken beendet TX und kehrt automatisch zum Empfang zurück.
- TX-Sicherheitsabschaltung verbindlich auf 60 Sekunden gesetzt.
- Technische Mikrofon-, Audio-, Kontakt- und Encoderfunktionen in die Einstellungen verschoben.
- Gespeicherten AMBE-Encoder beim Programmstart automatisch laden und prüfen; Meldung nur bei Fehler, Empfang bleibt verfügbar.
- QSO-Historie um vorbereiteten Kontaktstatus „Nur gehört“ ergänzt.
- Bestehende dynamische TG-/TS-Umschaltung sowie automatische TX→RX-Rückkehr unverändert weiterverwendet.
- Parrot-Ziel 9990 / TS2 bleibt vorerst fest verriegelt; freies Senden ist nicht Bestandteil dieser Version.

## 0.0.20.2 – Automatische Rückkehr von Parrot zu Empfang

- Zentrale `ConnectionManager`-Steuerung für Verbinden, Trennen, TG-/TS-Wechsel und TX-Rückkehr ergänzt.
- Ein vor dem Parrot-Test aktiver Empfang wird kontrolliert beendet und nach Erfolg oder Fehler automatisch mit derselben TG-/TS-Kombination wieder gestartet.
- Manuelles Drücken auf „Verbinden und empfangen“ nach dem Parrot-Test ist nicht mehr vorgesehen.
- Empfang bleibt aus, wenn der Parrot-Test bei zuvor getrennter Verbindung gestartet wurde.
- Gleichzeitige Verbindungsoperationen werden zentral gesperrt.
- Diagnosecode aus 0.0.20.1 bleibt für spätere Fehleranalysen enthalten.
- BrandMeister-API und API-Key bleiben vollständig ungenutzt.

## 0.0.20.1-DIAG – Vollständige Empfangsdiagnose

- Protokolliert BrandMeister-Anmeldung, Ziel-TG und Timeslot sowie den Aktivierungsruf.
- Zeigt jedes eingehende DMRD-Paket mit Quelle, Ziel, Timeslot, Rufart, Frame-Typ und Stream-ID.
- Protokolliert für jedes verworfene Paket den genauen Filtergrund.
- Zeigt Decoder-Aufrufe, erzeugte PCM-Samples und Übergaben an die Audioausgabe.
- Gibt alle fünf Sekunden sowie beim Beenden eine kompakte Empfangsstatistik aus.
- Keine Änderung am BrandMeister-Protokoll, Aktivierungsruf oder Decoderverfahren.

## 0.2.1.12 – AMBE Codec Lab

- Neuer Offline-Test `tools/ambe_codec_lab.py`: kein BrandMeister, kein TX und kein Parrot erforderlich.
- Eine vorhandene `03_vor_ambe_8k.wav` wird unverändert als feste Hörreferenz verwendet.
- Dasselbe AMBE-Codewort wird über zwei Decoderpfade verglichen: aktueller CarenDMR-mbelib-Decoder und das konfigurierte DroidStar-Vocoder-Plugin.
- Die native Vocoder-Bridge stellt dafür zusätzlich `decode_2450x1150` bereit.
- Ausgabe: Eingang, CarenDMR/mbelib-Loopback, DroidStar-Plugin-Loopback, AMBE-Frames und `report.json`.
- Keine Änderung an Live-TX, DMR-Paketierung, DSP, Mic-Gain oder BrandMeister-Verhalten.

## 0.2.1.11 – Pegelpfad vor AMBE messbar

- Geführte Audio-Tests erzeugen zusätzlich `level_path.json`.
- Der Bericht weist RMS, Peak und Crest-Faktor für Mikrofon roh, nach Mic-Gain, nach Sprachaufbereitung und unmittelbar vor AMBE aus.
- Für jede Stufe wird die Pegeländerung gegenüber der vorherigen Stufe in dB ausgewiesen.
- `test_metadata.json` enthält nun zusätzlich den linearen Mic-Gain-Faktor und dessen dB-Wert.
- `tx_rx_timing.log` erhält `TX_PEGELPFAD` mit Mic-Gain-Prozent, Faktor und dB-Wert.
- Wichtig: Die Messung bestätigt die bestehende Semantik: 100 % Mic-Gain = 0 dB; 25 % = Faktor 0,25 = ungefähr -12,04 dB. An der Audiobearbeitung selbst wurde bewusst noch nichts verändert.
- Keine Änderungen an DMR-Protokoll, AMBE, Parrot-Steuerung oder RX-Audio.

## 0.0.27.3 – Einstellungen abgeschlossen

- Sicherheitsabfrage vor dem Vormerken der Hotkey-Werkseinstellungen.
- Werkseinstellungen werden weiterhin erst mit Übernehmen oder OK dauerhaft gespeichert.
- Abbrechen verwirft vorgemerkte Änderungen.
- Hotkey-Tabelle verhält sich als Auswahlliste: Zeilenwechsel mit Pfeiltasten.
- Tab verlässt die Tabelle und setzt die normale Dialognavigation fort.
- Keine Änderungen am Funkbetrieb oder an der bestehenden Bedienlogik.

## 0.0.20.0 – Empfang mit automatisch schaltbarer TG-/Timeslot-Kombination

- Talkgroup und Timeslot 1 oder 2 bleiben während des Empfangs bearbeitbar.
- Neue Schaltfläche „TG / Timeslot umschalten“ ergänzt.
- CarenDMR beendet beim Umschalten den bisherigen Empfang kontrolliert, übernimmt die neue Kombination und verbindet automatisch erneut.
- Keine manuelle Trennung und kein erneuter Klick auf „Verbinden und empfangen“ mehr erforderlich.
- Doppelte gleichzeitige Umschaltvorgänge werden verhindert.
- Strg+U als barrierefreies Tastenkürzel für den TG-/TS-Wechsel ergänzt.
- Empfang weiterhin ohne BrandMeister-API und ohne API-Key.
- Sendepfad und Parrot-Test bewusst nicht verändert.
- Automatische Testreihe um den TG-/TS-Wechsel erweitert.

## 0.0.19.7 – Gültiger stummer Gruppenruf zur dynamischen TG-Aktivierung

- Den wirkungslosen 2-Paket-Nullimpuls aus 0.0.19.6 entfernt.
- Vollständigen DMR-Gruppenruf mit gültiger Voice-LC, sechs stummen Sprachbursts und Terminator erzeugt.
- Pakete im DMR-Takt über die bestehende angemeldete UDP-Verbindung gesendet.
- Weiterhin keine BrandMeister-API und kein API-Key.
- PowerShell-Dateien werden gemäß DEPLOY.md direkt nach dem Entpacken mit `Unblock-File` freigeschaltet.

## 0.0.19.6 – Dynamischer TG-Empfang ohne BrandMeister-API

- Talkgroup und Timeslot können im Empfangsreiter vor dem Verbinden frei gewählt werden.
- Nach erfolgreichem Homebrew-Login aktiviert CarenDMR die gewählte Talkgroup über einen kurzen DMRD-Gruppenruf-Impuls auf derselben UDP-Verbindung.
- Kein BrandMeister-API-Key und kein HTTP-API-Aufruf erforderlich.
- Der Impuls enthält keinen Sprachinhalt und endet unmittelbar mit einem Terminator.
- Eingehende DMRD-Pakete werden dynamisch nach der gewählten Talkgroup und dem gewählten Timeslot gefiltert.
- Zielwahl ist während einer laufenden Verbindung gesperrt; für einen Wechsel wird getrennt und neu verbunden.
- Das eigenständige Test2-Referenzprogramm ist nicht Bestandteil der Version 0.0.19.6.
- Automatische Testreihe auf 190 Tests erweitert.

## 0.0.19.4 – PTT-Status korrigiert und TX-Sicherheitslimit flexibel

- PTT-Loslassen beendet die Aufnahme sofort über das gemeinsame Stop-Ereignis.
- Der Aufnahme-Timer stoppt beim Loslassen und überschreibt die Statusanzeige während Kodierung, Versand und Echo-Wartezeit nicht mehr.
- Das TX-Sicherheitslimit ist in der GUI zwischen 5 und 180 Sekunden einstellbar.
- Standardwert bleibt 15 Sekunden; der Wert wird lokal in `config/audio_send.local.json` gespeichert.
- Das Limit bleibt ausschließlich eine Notbremse, falls ein Loslassen-Ereignis ausbleibt.
- Weiterhin ausschließlich fest verriegelter Privatruf an 9990 auf Timeslot 2; keine freie Zielwahl.

## 0.0.19.1

- Fest verriegelter Parrot-Sprachtest: DMR-ID 9990, Privatruf, Timeslot 2.
- Fünf Sekunden Mikrofonaufnahme, PCM→AMBE, einmalige DMRD-Übertragung und Echoempfang.
- Harte Sendegrenze zehn Sekunden; keine freie Zielwahl und keine Gruppenrufe.

## 0.0.19.1 – DroidStar-Plugin-ABI unter Windows korrigiert

- Tatsächlichen DroidStar-Export `destroy` unterstützt; der historische Tippfehler `destry` bleibt als Fallback kompatibel.
- Präzise Diagnose ergänzt, welcher Plugin-Export fehlt beziehungsweise ob das Vocoder-Objekt nicht erzeugt werden konnte.
- Windows-Bridge statisch gelinkt und auf unerwünschte MSYS2-Laufzeitabhängigkeiten geprüft.
- Weiterhin ausschließlich lokaler PCM→AMBE-Test; keine PTT und kein DMRD-Versand.

## 0.0.19.0 – Optionale Vocoder-Plugin-Integration

- Neutrale `AmbeEncoder`-Schnittstelle ergänzt.
- Separat bereitgestellte DroidStar-kompatible Vocoder-Plugins über eine native C++-Bridge angebunden.
- Plugin-Auswahl, lokaler Pfadspeicher und erneute Prüfung in der GUI ergänzt.
- Rein lokalen PCM-zu-AMBE-Test mit 160 PCM-Samples und 9 Byte AMBE-Ausgabe ergänzt.
- USB-AMBE-Backend als ausdrücklich noch nicht implementierte Erweiterungsgrenze vorbereitet.
- Keine PTT, keine DMRD-Aussendung und keine freie Zielwahl ergänzt.

## 0.0.18.2 – Audiopegel, Stumm und samplegenaue Aufnahme

- Mikrofonverstärkung wird während des Ziehens sofort angewendet, aber erst 600 ms nach der letzten Änderung gespeichert.
- Testaufnahmen sammeln bei 16 kHz exakt 80.000 Samples und zeigen 5,00 Sekunden an.
- Ausgabelautstärke von 0 bis 100 Prozent für den DMR-Empfang ergänzt.
- Benutzer-Stummschaltung mit Strg+M ergänzt; Empfang, Decoder und QSO-Historie laufen weiter.
- Benutzer-Stumm und temporäres Aufnahme-Stumm bleiben intern getrennt.
- Audioeinstellungen werden beim Beenden zusätzlich gesichert.
- Keine PTT, kein AMBE-Encoder und keine DMRD-Sendefunktion ergänzt.

## 0.0.18 – Lokaler Audio-Sendepfad

- Eigenen, von Empfang und GUI getrennten `AudioSendService` ergänzt.
- Mikrofone in der GUI einlesen und auswählen.
- Fünfsekündige PCM-Testaufnahme mit 16 kHz, Mono und Pegelanzeige ergänzt.
- Lokale Wiedergabe der Testaufnahme und viersekündigen Loopback-Test ergänzt.
- Diagnose für Gerät, Samplerate, Kanalzahl, Sampleanzahl und Spitzenpegel ergänzt.
- Keine PTT, kein AMBE-Encoder und keine DMRD-Sendefunktion ergänzt.
- Vollständige Testreihe auf 157 Tests erweitert.

## 0.0.17 – Dauerempfang und QSO-Historie

- Periodischen BrandMeister-Heartbeat während des Live-Empfangs ergänzt; MSTPONG-Antworten werden im gemeinsamen Empfangskanal sicher verarbeitet.
- GUI-Empfang läuft ohne feste Zeitgrenze bis Trennen oder Programmende.
- Eigenen barrierefrei per Tastatur erreichbaren Reiter „QSO-Historie“ ergänzt.
- Abgeschlossene Sprechdurchgänge lokal in `data/qso_history.db` gespeichert.
- Historie zeigt Zeit, Rufzeichen, Name, Land, DMR-ID, Talkgroup/Timeslot und Dauer.
- SQLite-Verbindungen werden explizit geschlossen; lokale Historie bleibt aus Git und Release ausgeschlossen.
- Keine Sendefunktion ergänzt.

## 0.0.15 – Aktuelle Station und Live-QSO-Informationen

- Aktuellen DMR-Sprecher als UI-unabhängiges Domain-Modell ergänzt.
- Sprechbeginn, Sprecherwechsel und Sprechende aus dem vorhandenen DMRD-Empfang abgeleitet.
- DMR-ID, Talkgroup, Timeslot und laufende Sprechdauer im Hauptfenster angezeigt.
- Sprecherwechsel und beendete Sprechdurchgänge im zugänglichen Ereignisprotokoll ergänzt.
- Identische Sprecherinformationen im Konsolenempfang ausgegeben.
- Application-Service zwischen Bedienoberfläche und Empfangstechnik ergänzt; keine GUI-Abhängigkeit in Netzwerk, Decoder oder Audio.
- Keine externe Kontaktdatenbank, keine neue Sendefunktion und keine Änderung der Projektstruktur.

## 0.0.14.1 – Konsistente Betriebszustände

- BrandMeister-Verbindung, Empfang und Audio in der GUI getrennt dargestellt.
- Erfolgreiche Anmeldung und Start des TG91/TS2-Empfangs werden einmalig im Ereignisprotokoll bestätigt.
- Veralteten Eindruck „Verbindung wird hergestellt“ bei bereits laufendem Empfang beseitigt.
- Keine DMR-, Netzwerk-, Decoder- oder Sendefunktion geändert.

## 0.0.13.5 – Längerer TG91-Empfang und Windows-Buildbereinigung

- Rein empfangenden TG91-/Timeslot-2-Lauf ohne feste 60-Sekunden-Grenze ergänzt; Ende mit Strg+C.
- Option `--duration` für begrenzte Läufe zwischen 1 und 3600 Sekunden ergänzt.
- Laufende Diagnoseausgabe im 30-Sekunden-Intervall ergänzt.
- Sauberes Schließen von Netzwerk, Decoder und Audio nach Strg+C automatisiert geprüft.
- Windows-Buildskript für MSYS2-UCRT64 korrigiert: Compilererkennung, Laufzeitpfad und mathematische Konstanten.
- Keine Sendeoberfläche und keine DMRD-Aussendung ergänzt.

## 0.0.13.4 – Windows-Empfangsdecoder

- Windows-DLL-Pfad für den nativen mbelib-Empfangsdecoder ergänzt.
- Reproduzierbares PowerShell-Buildskript für MSYS2/MinGW-w64 ergänzt.
- DLL-Exporte auf exakt drei reine Empfangsfunktionen begrenzt und geprüft.
- Native DLLs aus Release-ZIPs ausgeschlossen.
- Windows-Installation, Deployment und Live-Empfang dokumentiert.
- Keine neue DMR-, Netzwerk-, Audio- oder Sendefunktion ergänzt.

## 0.0.13.3 – Reproduzierbarer TG91-Live-Empfang

- Vorhandenen rein empfangenden TG91-/Timeslot-2-Pfad über `python main.py --listen` eindeutig erreichbar gemacht.
- Laufzeit weiterhin fest auf maximal 60 Sekunden begrenzt.
- Start- und Abschlussausgabe für Authentifizierung, Audio, Sprachbursts, AMBE-Dekodierung und Ressourcenabschluss vereinheitlicht.
- Fehlerpfad bestätigt weiterhin ausdrücklich, dass kein DMRD-Paket gesendet wurde.
- Automatisierte Einstiegspunkt- und Fail-Closed-Tests ergänzt.
- Keine neue DMR-, Netzwerk-, Audio- oder Sendefunktion ergänzt.

## 0.0.13.2 – Verifizierbare Projektbasis

- Python-Paketstruktur korrigiert: sämtliche Laufzeitmodule liegen wieder unter `carendmr/`.
- Native mbelib-Buildprüfung für macOS und Linux portabel gemacht.
- Veralteten Hinweis entfernt, dass noch keine BrandMeister-Verbindung existiere.
- Startstatus an den vorhandenen BrandMeister-Login und DMR-Empfang angepasst.
- Vollständige automatisierte Testreihe und Release-ZIP-Erstellung verifiziert.
- Keine DMR-, Netzwerk-, Audio- oder Sendefunktion geändert.

## 0.0.13.1 – Project Foundation

- README als zentralen Einstieg für Ziel, Stand, Sicherheit, Installation,
  Dokumentation und Lizenz überarbeitet.
- Roadmap und Beitragsrichtlinien ergänzt.
- getrennte Installationsanleitungen für macOS, Windows und Linux ergänzt.
- Architektur auf den tatsächlichen Stand mit BrandMeister, DMRD-Empfang,
  Software-Vocoder, Jitterpuffer und verriegeltem Parrot-Test aktualisiert.
- Release-, Test-, Commit- und Pull-Request-Ablauf vereinheitlicht.
- Keine DMR-, Netzwerk-, Audio- oder Sendefunktion geändert.

## 0.0.13 – Verriegeltes privates Parrot-Testprofil

- Dauerhafte Sicherheitsregel ergänzt: automatisierte Sendetests dürfen
  niemals eine öffentliche Gruppen-Talkgroup verwenden.
- Offline-Profil hart auf BrandMeister Parrot, Ziel 9990, Privatruf und
  Timeslot 2 verriegelt.
- Maximale zukünftige Sendezeit auf 10 Sekunden und Echo-Beobachtung auf
  exakt 15 Sekunden festgesetzt, ohne Laufzeitparameter.
- Privatrufbit und Voice-LC-FLCO bytegenau mit Referenzpayloads geprüft.
- Früheres automatisiertes TG91-Gruppenrufwerkzeug dauerhaft fail-closed
  deaktiviert und seinen Sendeloop entfernt.
- Genau einen autorisierten privaten Live-Test ausgeführt: acht Pakete in
  0,440 Sekunden, sechs Echo-Sprachbursts, keine Wiederholung und vollständige
  Bereinigung.
- Lokale gesprochene Phasenansagen und Echoausgabe über den bestehenden
  Software-Empfangspfad bestätigt; die gesendete Fixture blieb stumm.

## 0.0.12 – Begrenzte Live-Empfangswiedergabe

- Callback-gesteuerte, auf zwei Sekunden begrenzte PCM-Ausgabe für das
  Standard-Wiedergabegerät ergänzt.
- DMRD-Sequenzpuffer mit drei Bursts Vorlauf, kleiner Umsortierung und
  Stille-Verdeckung fehlender Bursts ergänzt.
- Empfangsdecoder ausschließlich für TG91/Timeslot 2 an die lokale
  Audioausgabe angebunden.
- 180-ms-Syntheseprüfung sowie begrenzten 60-s-Live-Empfang erfolgreich
  ausgeführt.
- Im Live-Test 407 Sprachbursts und 1.221 AMBE-Codewörter ohne Dekodierfehler
  verarbeitet; kein DMRD-Paket gesendet.
- Keine Aufnahme-, Persistenz-, Upload-, Dashboard- oder TX-Funktion ergänzt.

## 0.0.11 – Empfangsseitiger Software-Vocoder

- Austauschbare, zustandsbehaftete Empfangs-Vocoder-Grenze ergänzt.
- Drei AMBE+2-Codewörter evidenzgetreu aus jedem DMR-Sprachburst extrahiert.
- Minimalen nativen DroidStar/mbelib-Decoder für AMBE 2450/1150 auf macOS
  isoliert; Encoder, MD380-Firmware und Codec2 bleiben ausgeschlossen.
- Nicht-personalen Stummvektor deterministisch in 480 PCM-Samples dekodiert
  und Ergebnis, Fehleranzahl sowie ungültige Eingaben automatisiert geprüft.
- ISC-Hinweise, geprüften Upstream-Commit und getrennte Patentprüfung
  dokumentiert.
- Keine Wiedergabe, Live-Sprachbewertung, Netzwerk- oder Sendefunktion ergänzt.

## 0.0.10 – Empfangsereignisse und Accessibility-Anforderungen

- Live beobachtete DMRD-Ablehnungen strukturell und ohne Nutzdaten untersucht:
  gültige 55-Byte-Pakete mit Stream-ID null statt Transportmüll.
- Empfangsparser akzeptiert Stream-ID null als fehlende Metainformation;
  lokale Paketkonstruktion verlangt weiterhin eine von null verschiedene ID.
- Payloadfreie, unveränderliche `DmrdReceiveEvent`-Grenze für Rufbeginn,
  Sprache, Rufende und Signalisierung ergänzt.
- Vollständige VoiceOver-Bedienbarkeit und die Trennung sensibler
  Verbindungseinrichtung von der Betriebsansicht als verbindliche
  Produktanforderungen dokumentiert.
- Empfangsverifikation nach der Änderung ohne Parserablehnung abgeschlossen.
- Keine GUI, Audio-/AMBE-Dekodierung oder neue Sendefunktion ergänzt.

## 0.0.9 – Deterministische DMR-Stummruf-Fixture

- Projektlizenz bewusst als GPLv3-or-later festgelegt.
- Herkunft und Lizenzgrenze der minimal adaptierten DroidStar-DMR-Hilfen
  dokumentiert.
- Offline-Kodierung für Voice-LC-Header, einen aus sechs Bursts bestehenden
  AMBE-Stummrahmen und Terminator-with-LC ergänzt.
- Ziel unverändert fest auf Gruppenruf TG91, Timeslot 2 und Color Code 1
  begrenzt.
- Alle 33-Byte-Payloads bytegenau gegen einen unabhängigen DroidStar-C++-
  Referenzgenerator geprüft.
- Separates, fest auf eine einzige Acht-Paket-Sequenz begrenztes
  Live-Diagnosewerkzeug mit Anmeldung, 60-ms-Taktung, Empfangsmonitor und
  garantiertem Schließen ergänzt.
- Erfolgreicher kontrollierter Einmaltest ohne Wiederholung bestätigt.
- Keine allgemeine Laufzeit-Sendeschnittstelle, kein Audio und keine
  BrandMeister-Konfigurationsänderung ergänzt.

## 0.0.8.1 – BrandMeister-Gerätekennung

- Produktive Package-ID von der projektspezifischen Kennung auf
  `MMDVM_HS_Hat` umgestellt.
- Software-ID `20260728_CarenDMR` unverändert beibehalten.
- Beispielkonfiguration, lokale Laufzeitkonfiguration, Tests und
  Kompatibilitätsdokumentation angeglichen.
- Login-only-Prüfung mit `MMDVM_HS_Hat` erfolgreich gegen BrandMeister
  bestätigt.
- DMRD-Paketdomäne aus 0.0.8 bleibt unverändert und weiterhin ohne
  Netzwerksendeschnittstelle.

## 0.0.8 – DMRD-Paketdomäne

- Unveränderliches Modell für vollständige 55-Byte-DMRD-Pakete ergänzt.
- Strikte Empfangsprüfung für Kennung, Länge, IDs, Timeslot, Ruftyp,
  Rahmenklasse, Stream-ID und 33-Byte-DMR-Nutzdaten implementiert.
- Sprach-LC-Header, Sprach-Synchronrahmen, Sprachrahmen 0 bis 5 und
  Terminator-with-LC als getrennte Konstruktionsprimitive ergänzt.
- Zielbetrieb auf Gruppenruf TG91, Timeslot 2, als explizite und getestete
  Konstante festgelegt.
- Netzwerkversand, Talkgroup-Aktivierung, LC-Kodierung, AMBE und Audio bleiben
  bewusst außerhalb dieses Meilensteins.

## 0.0.7.6 – Eigene BrandMeister-Kennung

- Produktive Software-ID auf `20260728_CarenDMR` gesetzt.
- Produktive Package-ID auf `MMDVM_CarenDMR_PC` gesetzt.
- Beschreibung auf `CarenDMR Digital Voice Client` gesetzt.
- Konfigurationsprüfung für die experimentell bestätigten BrandMeister-Formate ergänzt.
- Vollständige Testmatrix in `docs/BRANDMEISTER_COMPATIBILITY.md` dokumentiert.
- Diagnoseparameter aus 0.0.7.5 bleiben erhalten.

## 0.0.7.5 – Freie RPTC-Kennungen testen

- `brandmeister_check.py` um `--software-value` und `--package-value` erweitert.
- Beliebige Software- und Package-IDs können einzeln gegen das akzeptierte Referenzprofil getestet werden.
- Gegenseitig widersprüchliche Parameter werden mit einer verständlichen Fehlermeldung abgewiesen.
- Zusätzliche Regressionstests für frei gewählte Kennungen ergänzt.

## 0.0.7.4 – BrandMeister-RPTC-Diagnose

- `tools/brandmeister_check.py` um ein reproduzierbares DroidStar-Referenzprofil erweitert.
- Einzeltests für Software-ID, Package-ID, Beschreibung und URL ergänzt.
- Aktives RPTC-Profil wird vor dem Login vollständig angezeigt.
- Lokales Standardprofil bleibt ohne Parameter unverändert.
- 62 automatisierte Tests erfolgreich.

## 0.0.7.1

- RPTC-Koordinatenformat bytegenau an DroidStar angepasst.
- Regressionstest für das nicht-personale Koordinatenformat ergänzt.
- Lokale Konfigurationsdateien werden nicht im Update-Paket ausgeliefert.

## 0.0.7 – BrandMeister-Login

- DroidStar-kompatiblen DMR-Master-Handshake implementiert
- `RPTL`, `RPTK`, `RPTC`, `RPTPING` und `RPTCL` implementiert
- SHA-256-Authentifizierung aus vier Byte Challenge plus Hotspot-Passwort
  implementiert
- `RPTACK`, `MSTNAK` und `MSTPONG` ausgewertet
- explizite Login-Zustände ergänzt
- lokales, von Git auszuschließendes BrandMeister-Konfigurationsformat ergänzt
- einmaliges Diagnosewerkzeug `tools/brandmeister_check.py` ergänzt
- Protokoll- und Clienttests ergänzt
- noch keine DMRD- oder Sprachdatenübertragung

## 0.0.6 – Netzwerkgrundlage

- UDP-Transport, DNS-Auflösung, Netzwerkdiagnose und Heartbeat-Grundlage

## 0.0.5.1 – Audio-Startfehler

- direkter Skriptstart korrigiert

## 0.0.5 – Audio

- Gerätescan, Speicherung und Selbsttest

## 0.0.4 – Core

- EventBus, StatusManager und Accessibility-Grundlage

## 0.0.3 – DroidStar-Analyse

- Architektur- und Protokollanalyse

## 0.0.2 – Release-Werkzeug

- Release-Erzeugung

## 0.0.1 – Projektgrundgerüst

- Projektstart

## 0.0.7.3 – BrandMeister-Referenztest

- Neuer Referenztest mit den exakt aus dem funktionierenden DroidStar-Mitschnitt ermittelten RPTC-Metadaten.
- Der Test verändert `config/brandmeister.local.json` nicht und übernimmt daraus nur Zugangsdaten und Rufzeichen.
- Referenzprofil mit nicht-personalen Testwerten für Beschreibung, URL,
  Software-/Package-ID und Koordinaten ergänzt.

## 0.0.19.5
- Test2 als Referenzimplementierung integriert (tools/brandmeister_dynamic_receiver.py).
- Dynamische TG-Umschaltung per API + UDP-Trigger übernommen.
- Keine statische BrandMeister-Subscription erforderlich.

## Änderungen

- Timeslot 1 und Timeslot 2 liefern wieder einen eindeutigen Auswahlzustand.
- Gruppenruf und Privatruf liefern wieder einen eindeutigen Auswahlzustand.
- F6 kündigt nur den neu gewählten Timeslot kurz an.
- F7 kündigt nur die neu gewählte Rufart kurz an.
- TG-Eingabe, Funklogik, Layout und Tab-Reihenfolge bleiben unverändert.

## 0.1.8.1 – Geführter Audio-Test

- Einmaliger Audio-Test statt dauerhafter Hintergrundaufnahme.
- Zwei Sekunden Mikrofon-Vorlauf werden ausschließlich im RAM gepuffert.
- Die nächste TX-Sendung erzeugt automatisch Roh-, Gain-, AMBE- und Analyse-Dateien.
- Nach Abschluss wird die Diagnoseaufnahme automatisch deaktiviert.
- Der Vorlauf wird separat als `00_vor_ptt_mikrofon_16k.wav` gespeichert, aber niemals gesendet.
- Diagnose-Reiter mit Start-/Abbrechen-Schaltfläche und eindeutigem Status.
- Matplotlib, SciPy, SoundFile und librosa als Analyseabhängigkeiten aufgenommen.

## 0.1.9.2 – DMR-Audio-Benchmark V1

- Neuer Reiter **Audio-Benchmark** für passive Referenzmessungen auf der aktuell verbundenen Talkgroup.
- Messreihen können gestartet, pausiert, über Programmneustarts fortgesetzt und gezielt beendet werden.
- Ein Sprechdurchgang wird ab fünf Sekunden als eigener Testfall erfasst; Analyse und Speicherung laufen in einem getrennten Hintergrundthread.
- Der RX-Echtzeitpfad schreibt nur kurze PCM-Blöcke in eine begrenzte Queue und wartet niemals auf FFT, Statistik oder Datenträgerzugriffe.
- Live-Anzeige für Laufzeit, Rufzeichen, gültige und verworfene Testfälle, Wiederverbindungsstatus und wachsende Referenzwerte.
- Robuste Referenz aus dem besten technisch gültigen Durchgang je Rufzeichen mit Median und Quartilbereich.
- Bei BrandMeister-Verlust bis zu fünf automatische Wiederverbindungsversuche; danach kontrollierter Abbruch ohne Datenverlust.
- Zwischenstand wird nach jedem abgeschlossenen Sprecher atomar unter `data/audio_benchmarks/current.json` gesichert.

## 0.2.1.1 – Modulationstest stabilisiert

- Fachlicher, Qt-unabhängiger `ModulationTestTracker` ergänzt.
- Geführter Test erhält im AudioTest-Ordner ein atomar geschriebenes `manifest.json`.
- Statusschritte zeigen TX-Erkennung, Parrot-Empfang, Abschluss und Fehler eindeutig an.
- Vergleich startet erst nach vollständiger, größenstabiler Parrot-WAV und `echo_received: true`.
- Audio Coach steuert weder Funkkern noch RX/TX-Zustände; er beobachtet nur abgeschlossene Artefakte.

## 0.2.1.6 – WASAPI-Aufnahmepfad
- WASAPI-USB-Eingänge werden bei mehrkanaligen Endpunkten nativ geöffnet; CarenDMR wählt anschließend den tatsächlich signalführenden Kanal für den gemeinsamen Mono-Pfad.
- Der geführte Modulationstest erkennt einen geöffneten, aber stummen Eingang innerhalb der ersten 1,5 Sekunden und sendet dann keine Sprachframes.
- Manifest-Dateien werden bei kurzfristigen Windows-/OneDrive-Sperren mehrfach atomar geschrieben; Messdaten bleiben bei einer Sperre erhalten.

## 0.2.1.82
- QSO-Synchronisation über gemeinsamen Ordner ohne geteilte aktive SQLite-Datei.
- Pro Rechner eigene atomare JSON-Snapshots für konfliktärmeren OneDrive/Dropbox/iCloud-Abgleich.
- Synchronisiert Historie, Gesprochen/Nur-gehört-Status inklusive Rücknahme und QRZ-LOGID.
- Manueller Synchronisieren-Button in der QSO-Historie und Konfiguration unter Datenbanken.
