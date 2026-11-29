# CarenDMR – offene Punkte

Einzige Quelle für den Projektstand. Stand: 29.11.2026, Version 0.2.1.159.
- 0.2.1.159: Gehäuse-Zweig (Tastenfeld-Blende, Box-Gehäuse Pi 4B, `hardware/`) mit
  dem Software-Stand zusammengeführt und nach `main` übernommen. Sicherungspunkte:
  Zweige `stand/0.2.1.103` und `stand/0.2.1.158`.
- 0.2.1.158: Audio-Einstellungen (AGC + Lautstärke) werden beim Start angewendet
  (überleben Neustart); Ansagen bei AGC an lauter/gleichmäßig; WLAN-Ansagen mit Piper
  statt espeak. Nutzer-Test am Pi offen.
- Offen (vertagt): WLAN-Datei auf bootfs wird vom Dienst-Benutzer evtl. nicht
  gelöscht (FAT/root-Rechte) → „Schon verbunden"-Ansage wiederholt sich + Passwort
  bleibt im Klartext. Fix später: Löschen über eng begrenztes sudo rm o. Ä.
- 0.2.1.156: Onboarding-Test-Schalter `--force` (Hotspot auch bei WLAN, zum Testen).
- 0.2.1.157: sudoers-Regel (`/etc/sudoers.d/carendmr-box`) für nmcli+systemctl ohne
  Passwort – Befund am Pi: `sudo -n nmcli` verlangte Passwort, also hätte das
  WLAN-Onboarding (und ggf. Shutdown) als Dienst-Benutzer nicht funktioniert. Nach
  `git pull` einmal `sudo bash packaging/install_box_service.sh` ausführen.
  **Am Pi verifiziert (29.11.2026):** Regel liegt, `sudo -n nmcli --version` → 1.52.1
  ohne Passwort. SD-Karten-Rückweg real getestet (Datei → Neustart → online). Erkennung
  und Verbinden ebenfalls real ok. **Offen nur noch: Live-Hotspot + Setup-Seite** – am
  besten beim nächsten frischen SD-Karten-Setup testen (echtes Szenario, kein Risiko
  fürs laufende Gerät); `--force` am laufenden System vermeiden (Lockout-Gefahr, Recovery
  per Datei aber bewiesen). Reboot-Persistenz des neu eingetragenen WLANs dann prüfen.
  Hinweis fürs Testen: Onboarding NICHT parallel zum laufenden `carendmr-box`-Dienst
  starten (zwei Audio-Nutzer → Gezappel); Dienst vorher `stop`en. In Produktion
  unkritisch (Onboarding läuft im selben Prozess vor der Audio-Engine).
- 0.2.1.155: WLAN-Onboarding **Stufe 2a** – automatischer Hotspot bei fehlendem WLAN +
  passwortfreie Setup-Seite (`http://10.42.0.1:8080`) + Verbinden + Ansage; eingehängt
  am Start von `run_box_keypad`, Kommando `--box-onboarding`. **Nutzer-Test am Pi offen**
  (echter Hotspot/Reboot-Persistenz; netplan). Datei-Weg bleibt Notnagel.
  Offen danach: frische Karte ohne DMR-Station – Admin-Web auch ohne Station anbieten,
  damit „alles einrichten" komplett von außen geht; Tastengriff für erneuten Hotspot.
- 0.2.1.154: WLAN-Datei verbindet nicht neu, wenn schon im selben Netz (kein SSH-Abbruch
  beim Test); nur Datei entfernen + „Schon verbunden". Nutzer-Test offen.
- 0.2.1.153: WLAN-Verbinden robust (eigenes NM-Profil mit explizitem key-mgmt wpa-psk),
  behebt „key-mgmt: property is missing" vom Pi-Test. Nutzer-Test erneut offen.
- 0.2.1.152: WLAN-Sicherheitsnetz – PC-editierbare Datei `carendmr-wlan.txt` auf der
  Boot-Partition; Box verbindet beim Start darüber und löscht sie (Kommando
  `--box-wifi-apply-file`; auch am Start von `run_box_keypad`). Nutzer-Test am Pi offen.
- 0.2.1.151: WLAN-Onboarding **Stufe 1** – Modul `box/wifi.py` (nmcli, testbar) +
  Kommandos `--box-wifi-status` (nur anzeigen), `--box-wifi-hotspot` (öffnet
  „CarenDMR-Setup" nur bei fehlendem WLAN), `--box-wifi-hotspot-stop`. Noch nicht
  automatisch beim Boot. **Nutzer-Test am Pi offen** (siehe unten). Danach Stufe 2.
- 0.2.1.150: AGC (RX-Lautstärke-Angleichung) im Web „Audio" an/abschaltbar (Standard
  an), sofort wirksam + gespeichert; Pegel kräftiger (0,3–6,0, schnelleres Absenken).
  Nutzer-Test am Pi mit echten Stationen offen.
- 0.2.1.149: Kontakte automatisch aktualisieren (Hintergrund, Standard wöchentlich,
  in der Web-Bedienung einstellbar) + Rufzeichen im Buchstabieralphabet in den
  Ansagen (umschaltbar, Standard Buchstabieralphabet). Nutzer-Test am Pi offen.
- 0.2.1.148: A→B→C umgesetzt – Web „Kontakte" (RadioID-Update), Taste „Wer war
  das?" (aktueller/letzter Sprecher mit Name), Web „Monitor" (aktuell + zuletzt
  gehört, barrierefrei, Auto-Refresh). Nutzer-Test am Pi offen.
- 0.2.1.146: Info-Ansage nennt die Lautstärke als Stufe 1–10 (nicht mehr als
  krummen Prozentwert) – einheitlich mit den Lauter/Leiser-Tasten.
- 0.2.1.147: Großer Kreis kurz = Empfang stumm/laut (nur RX, Ansagen bleiben);
  jede andere Taste hebt die Stummschaltung auf und führt ihre Funktion aus.

## Stand

- 0.2.1.84–0.2.1.87: Architektur-Umbau abgeschlossen und nach `main` übernommen.
- 0.2.1.88: Vorbereitung Windows-Exe, Programm-/Datenordner, Packaging.
- 0.2.1.89: MD380-Firmware zur Laufzeit, Codec-Download, neue Bridge ohne Firmware.
  Codec-Download und Papagei-Test (9990) erfolgreich.
- 0.2.1.90: Ersteinrichtung mit Verbindungstest, Audio, Kontakte, vorbelegte Favoriten;
  9990 automatisch Privatruf; package_id-Migration.
- 0.2.1.91: Projektordner aufgeräumt, `build_setup.bat`, Setup verschlankt
  (164,5 MB statt 183), Erststart öffnet das Hauptfenster, Log-Rotation TG-Monitor.
- 0.2.1.92: Update-Prüfung auf Anfrage über `versionen.json` (Variante A).
- 0.2.1.93: CarenDMR.box Schritt 1 – Codec-Bridge für Linux/aarch64
  (`native/build_md380_dynarmic_linux.sh`) und `python main.py --codec-benchmark`;
  Probelauf unter Linux x86_64 erfolgreich (11 % eines 20-ms-Rahmens).
- 0.2.1.94: QSO-Verlauf sortiert bei gleicher Endzeit stabil (Testfehler unter
  Windows auf dem Laptop).
- 0.2.1.95: FM-Funknetz Schritt 1 – anmelden und empfangen (`--fm-listen`),
  `docs/FM_FUNKNETZ.md`; lokal gegen Test-Reflektor geprüft, echter Server noch offen.
- Setup 0.2.1.92 gebaut und als `CarenDMR-Setup-0.2.1.92.zip` unter
  dk7ee.de/download abgelegt; Projektseite dk7ee.de/carendmr.html bietet den
  Download direkt an, GitHub nur noch unten als Quellcode-Verweis.

## Nutzer-Handgriffe (offen)

- [x] 0.2.1.91 und 0.2.1.92 sind auf `main` (Commit 4a246f4); 0.2.1.93 am 27.11.2026
      nach `main` übernommen. Lokal: `git pull` auf `main`.
- [ ] `tests/test_release_zip.py` löschen.
- [ ] Alte `logs\tg_monitor.log` (ca. 245 MB) löschen.
- [ ] Alte `CarenDMR-Setup.exe`/`.zip` in `release\installer` löschen.
- [ ] `versionen.json`, Schlüssel `carendmr`: version 0.2.1.92, datum, neu,
      download `https://dk7ee.de/download/CarenDMR-Setup-0.2.1.92.zip`; hochladen.
- [ ] Neue `carendmr.html` per FTP hochladen und Download-Knopf prüfen.
- [ ] BrandMeister-Testpasswort ändern (wurde im Chat gezeigt).

## FM-Funknetz (Nutzer-Test)

- [x] Erster echter Test 27.11.2026 (Laptop): Anmeldung als `DK7EE-APP`
      erfolgreich (Protokoll 2.0, HMAC passt). Danach trennt der Server:
      „Software/Version nicht zugelassen: CarenDMR 0.2.1.95“ – der Reflektor
      prüft die Software-Angabe (NodeInfo `sw`/`swVer`) gegen eine Freigabeliste.
- [ ] **CarenFM wartet auf Antwort von Jens (DJ1JAY)**: welcher Name und welches
      Versionsformat für die Freischaltung. Code (0.2.1.96) fertig, Kennung „CarenFM“.
      Sobald die Antwort da ist: Name/Version in `fm_funknetz.local.json` eintragen
      (ggf. `software_version` noch einstellbar machen) und mit `--fm-listen` prüfen.
      Keine fremde Software-Kennung vortäuschen.
      (Der Monitor-Screenshot mit DK7EE-APP stammte von JayTRX, nicht von CarenFM.)
- [x] DMR-Betrieb auf der Box über die Konsole (`--box`), Papagei-Test (0.2.1.104).
- [ ] Senden im FM-Funknetz (nach CarenFM-Freigabe); PTT über GPIO statt Tastatur;
      Sprachansagen; `libopus-0.dll` ins Windows-Setup.

## CarenDMR-Box: Web-Verwaltung (begonnen 0.2.1.97)

- [x] Gerüst, Verwaltungskennwort, Übersicht, DMR-Station mit Verbindungstest
      (`python main.py --box-web`).
- [x] Talkgroups/Favoriten je Netz mit Hotliste 1–4 und Import/Export (0.2.1.98).
- [x] Audio: Geräte, Probeton, Lautstärke/Mikrofonpegel (0.2.1.99).
- [x] FM-Funknetz: Zugang speichern und testen (0.2.1.100).
- [x] System: Kennwort ändern, Neustart/Herunterfahren, Sicherung (0.2.1.101).
- [x] Einrichtungsassistent als abbrechbare Schritt-Liste (0.2.1.101).
- [ ] Noch offen: WLAN-Einrichtung (im Einrichtungsmodus), Sprach-Codec-Seite,
      Update-Funktion, Sicherung wieder einspielen (Restore).
- [ ] Audio-Seite: beim Öffnen die gespeicherte Geräteauswahl anzeigen (nicht das
      erste Gerät); USB-Soundkarte fest über den Namen binden (hw-Nummer kann wechseln).
- [ ] Senden/Papagei: Mikrofon-Lautstärke (dB) passend einstellen; PTT über GPIO statt Tastatur.
      (0.2.1.115: ein Regler „Mikrofon-Lautstärke (dB)" −20 bis +24 statt zweier
      Mikrofon-Regler. Caren am Papagei die beste dB-Zahl ausprobieren lassen.)
- [ ] Einrichtungsassistent (abbrechbar, Schritt für Schritt).
- [ ] Erst auf dem Pi testen; mDNS-Name carendmr-box.local einrichten.

### Optik und Bedienung überarbeiten (umgesetzt 0.2.1.116)

Die Web-App war funktional, aber noch „EDV zu Fuß". 90 % der Einrichtung macht ein
Sehender – auch für den soll es bequem sein, ohne die Barrierefreiheit (ADR-0014)
für Caren aufzugeben. Reihenfolge und Beschriftungen unverändert, nur Optik/Bedienung.

- [x] **Breiteres Layout**: Hauptbereich/Menü von 44 auf 68 rem; Menü in einer Zeile,
      Eingabefelder per `max-width` weiter schmal (0.2.1.116).
- [x] **Favoritenliste kompakter**: Tabelle, pro Favorit eine Zeile mit kleinen
      Schaltflächen ▲/▼/✕ (mit `aria-label`) (0.2.1.116).
- [x] **Maus-Komfort**: Favoriten per Drag-and-Drop umsortieren (Aktion „reorder",
      serverseitig getestet); ▲/▼ bleiben als barrierefreier Weg (0.2.1.116).
- [x] **Hotliste 1–4 klarer**: kompakte Tabelle, Auswahlfeld zeigt die aktuelle
      Belegung vorausgewählt (oder „— frei, bitte wählen —") (0.2.1.116).
- [x] **Seite ruhiger**: „Favorit hinzufügen" und „Sichern und laden" als
      ausklappbare `<details>`-Abschnitte (0.2.1.116).
- [x] Am Pi im Browser geprüft (29.11.2026): Darstellung passt, Drag-and-Drop mit der
      Maus funktioniert.
- [ ] **Scrollposition nach dem Umsortieren halten** (Wunsch 29.11.2026): Nach dem
      Ziehen lädt die Seite neu und springt ganz nach oben; man muss wieder zur
      Zeile scrollen. Beim nächsten Mal umsetzen – z. B. im Drag-Skript vor dem
      Absenden `window.scrollY` in `sessionStorage` sichern und nach dem Neuladen
      wiederherstellen (gilt sinnvollerweise auch für ▲/▼ und Setzen/Leeren).
- [ ] Später prüfen: dieselbe kompakte Optik auf den anderen Seiten (Station, FM, Audio)?

### GPIO-Tastensteuerung (Konzept vorgelegt 29.11.2026)

Software-Konzept steht in `docs/CARENDMR_BOX_KONZEPT.md` (Abschnitt „GPIO-
Tastensteuerung – Software-Konzept"): Paket `carendmr/box/keypad/` mit
Gestenerkennung (kurz/lang/lang-3s/doppelt), `KeypadController`, Ansager
(espeak-ng), kopfloser Betrieb `--box-keypad` + systemd-Autostart. Schrittplan
0.2.1.117–0.2.1.120.

- [x] Entscheidungen (29.11.2026): (a) Sprachausgabe **Piper**, mit espeak-ng als
      Rückfall; (b) kopfloser **Autostart (systemd) wird mitgebaut**; (c) Netz-Wechsel:
      **FM-Empfang ja, FM-Senden erst nach CarenFM-Freigabe**.
- [x] **0.2.1.117 (Schritt 1)**: Gestenerkennung (kurz/lang/doppelt/halten) und
      `KeypadController` mit Dispatch je Taste; Paket `carendmr/box/keypad/`, voll
      getestet ohne Hardware/Ton.
- Teststrategie (29.11.2026): **schrittweise am echten Gerät testen**. Dafür die
  GPIO-Anbindung in Schritt 2 vorgezogen (Taster sind verlötet und im Selbsttest ok);
  der Autostart bleibt Schritt 4.
- [x] **0.2.1.118 (Schritt 2)**: Ansager (Piper, espeak-ng-Rückfall) + Quittungston/
      Vibration; echte Aktionen (Hotlist wählen/speichern, Blättern/wählen, Lautstärke,
      Wo-bin-ich, voller Status, Wiederholen, PTT, Herunterfahren); GPIO-Tastenquelle +
      Starter `python main.py --box-keypad`. „Wer war das?"/Netz-Wechsel sagen noch
      „kommt im nächsten Schritt". **Nutzer-Test am Pi offen** (siehe
      `docs/CARENDMR_BOX_PI_EINRICHTUNG.md` Abschnitt 8).
- [x] **0.2.1.119 (Fix)**: Ansage-/Ton-Audio auf die Abtastrate der Soundkarte
      umrechnen (behebt „AlsaOpen failed" beim Start von `--box-keypad`).
- [x] **0.2.1.121**: Ansagen synchronisiert – PTT ohne Sprach-Leak (Vibration statt
      Ansage, Lautsprecher vorher still), Empfang während jeder Ansage kurz
      stummgeschaltet (Ducking). Nutzer-Test am Pi: Schritt 2 läuft (Senden,
      Umschalten, Blättern ok; Stimme espeak maschinell, Piper optional).
- [x] **0.2.1.122–124**: Verbindungs-Rückmeldung („verbinde"/„Bereit"), schon-verbunden-
      Kurzschluss, PTT-Vibration nur beim Senden, „jetzt sprechen"-Piep vor dem Senden,
      Konsolen-Altlasten raus.
- [x] **0.2.1.125**: Doppelton nach dem Senden; Lautstärke als Stufe 1–10; Talkgroup-
      Ansage Name+Nummer/Nummer/Name; alles über `keypad.local.json` (Abschnitt
      „bedienung") einstellbar.
- [x] **0.2.1.126**: Affengriff – großer Kreis dreimal kurz startet die Web-Verwaltung
      aus dem Tastenbetrieb (läuft dank dmix parallel zum Funk); Dreifachklick-Geste;
      Favoriten werden live nachgeladen.
- [x] **0.2.1.127**: Audio-Web als Schieberegler (Empfang Stufe 1–10, Mikrofon dB);
      störender 440-Hz-Diagnoseton beim RX-Start entfernt; Doppelton klarer + Ducking.
- [x] **0.2.1.128**: Favoriten im Web nachträglich bearbeiten (✎), Name/TG/TS/Rufart.
- [x] **0.2.1.129**: Mikrofon beim Start aufwärmen – erster PTT verliert den Anfang nicht.
- [x] **0.2.1.130**: Autostart beim Booten (systemd, `packaging/install_box_service.sh`);
      „Betrieb neu starten" in der Web-Verwaltung (System).
- [x] **0.2.1.131–133**: Abschalt-Ansage wird vor dem Herunterfahren fertig gesprochen;
      IP-Adresse hörbar („192 Punkt 168 …"); Wartezeit-Ansage + Abschalt-Ton.
- [x] **0.2.1.134–136**: Dienst-Startscript `box_run.sh` – Box beendet sich sauber,
      dann `sync` (doppelt) und Abschalt-Ton „Strom darf raus", dann `poweroff`.
- [x] **Web-Seite „Bedienung"** (0.2.1.137): Signaltoene, Talkgroup-Ansage, Lautstaerke-Stufen, Ansagetempo per Browser; schreibt keypad.local.json.
      Lautstärke-Stufen, Ansagegeschwindigkeit per Browser – schreibt `keypad.local.json`.
      (Aktuell nur in der Datei einstellbar; „Betrieb neu starten" ist schon da.)
- [ ] **Schritt 3 (offen)**: „Wer war das?" (letzte Station ansagen) aus RX-Ereignissen;
      Netz-Wechsel DMR↔FM (Empfang). X-Taste sagt dafür noch „kommt im nächsten Schritt".

- [x] **Verbindungs-Flapper behoben (0.2.1.139, bestätigt 29.11.2026)**: war der
      Wettlauf zwischen Start-Connect und Tasten-Connect. Mit Serialisierung (Lock)
      laut Log stabil – jeder connect wird in ~0,3–0,7 s „bereit", auch beim schnellen
      Umschalten. Logdatei `logs/box_keypad.log` / journal zeigt es.
- [ ] **Audio-Aussetzer / „Haken" (29.11.2026, noch offen)**: kurze Knackser beim
      Senden/Empfangen, keine fehlenden Silben – Verdacht Puffer-Unterlauf (xrun) unter
      Pi-Last. Diagnose: journal auf „underrun/xrun" prüfen. Test-Fix: dmix/dsnoop in
      `/etc/asound.conf` `period_size`/`buffer_size` erhöhen (1024/8192); sonst
      RX-Ausgabe-Blocksize im Code größer. Piper erhöht die Last zusätzlich (aktuell
      espeak aktiv).
- [x] **0.2.1.143 – Verzerrter/„zeitlupiger" Empfang + stotternde Ansagen (umgesetzt)**:
      Ein Ausgabe-Besitzer gebaut (`carendmr/box/audio_output.py` `BoxMixerOutput`):
      Empfang und Ansagen/Töne laufen jetzt durch EINEN selbst gemischten Strom
      (zwei Lanes), statt über zwei konkurrierende ALSA-Ströme. `dmix` ist damit
      nicht mehr nötig. PC-Pfad unverändert. Tests `test_box_mixer_output_021143.py`,
      volle Suite grün. **Nutzer-Test am Pi offen** (hin-/herschalten, Papagei→TG91,
      während der Ansage umschalten; auf Verzerren/Stottern achten). Befund davor:
      Tritt „mal bei der Ansage, mal beim Empfang" auf, verschwindet nach
      `systemctl restart carendmr-box`. Mit `top` bestätigt: **nicht CPU-/RAM-gebunden**
      (Python ~18–45 % eines Kerns, >80 % idle, >400 MB frei). Befund aus dem
      Code-Vergleich mit der stabilen PC-Version:
      **Die PC-Version hat genau EINEN Ausgabestrom** (`BufferedPcmOutput` →
      ein dauerhaft offener `sd.RawOutputStream`, callback-gesteuert, `audio/pcm_output.py`).
      Ansagen/TTS laufen am PC über den **Betriebssystem-Mixer** (Windows/mac), also
      einen anderen logischen Weg – keine Konkurrenz um die Karte.
      **Die Box öffnet dagegen ZWEI konkurrierende Ströme auf der EINEN USB-Karte:**
      (1) den dauerhaft offenen RX-Strom und (2) für jede Ansage/jeden Ton einen
      frischen `sd.play()`-Strom (`box/keypad/announce.py`, Zeile 78/82‑88). Der Pi hat
      keinen OS-Mixer; beide hängen über `device=None` an ALSA-`dmix` (siehe Kommentar
      `box/keypad/runner.py:250‑254`). Unter Last (trennen/verbinden/Codec-Anlauf)
      schafft `dmix` es nicht, beide Ströme rechtzeitig zu füllen → xrun auf dem Strom,
      der gerade „verliert" → genau „mal Ansage, mal Empfang". Restart räumt den
      dmix/PortAudio-Zustand auf → wieder sauber. Erklärt auch frühere „AlsaOpen failed"
      (Kartenkonkurrenz) und warum `buffer_size 8192` den Empfang verlangsamte.
      **Fix im Stil der PC-Version (nicht neu erfinden): EIN Ausgabe-Besitzer.**
      Ansagen/Töne durch denselben einen `BufferedPcmOutput`-Strom schieben, den RX
      nutzt (Software-Mischen in unserem eigenen Puffer, den wir voll kontrollieren),
      statt einen zweiten ALSA-Strom zu öffnen. Dann sieht ALSA nur noch EINEN Strom,
      `dmix` wird überflüssig, Ducking wird zum einfachen Pegelabsenken. Umsetzung
      wartet auf „jetzt umsetzen" (betrifft die Box-Audio-Engine, mit Tests).

### Ausbau-Ideen (Brainstorm 29.11.2026) – Live-Monitor, Vision, WLAN-Onboarding

Architektur-Hebel: Der Webserver läuft im selben Prozess wie der Box-Betrieb und
hat Zugriff auf den laufenden Funkkern. Was die Box hört, kann das Web anzeigen.

- [x] **A→B→C umgesetzt (0.2.1.148)**: (a) Web „Kontakte" ruft `ContactService.update()`;
      (b) Taste „Wer war das?" (X kurz) aus `CurrentCall`/Historie mit `spoken_identity`
      und „vor X"; (c) Web „Monitor" (aktuell + zuletzt gehört, aria-live, Auto-Refresh
      per `/monitor?data=1`), `receive_service` in die `BoxWebApp` injiziert. Nutzer-Test offen.
- [ ] (Referenz, erledigt) Web-Monitor-Seite (KDMR-Screenshots 29.11.2026).
      **Bausteine sind schon da** (vom Desktop): `ContactService` lädt
      `radioid.net/static/user.csv` und löst DMR-ID → `RadioContact` (Rufzeichen, Name,
      Land; `spoken_identity` = „EA1JAX, Jose, Spanien"); `CurrentCallService` =
      aktuelle Station (Rufzeichen/Name/Dauer); `QsoHistoryService` = Liste beendeter
      Rufe („zuletzt gehört"). Alles im `receive_service` verdrahtet.
      Zu bauen: (a) **Web-Seite „Kontaktdaten aktualisieren"** (ruft
      `ContactService.update()`, zeigt Anzahl/Datum, braucht Host `radioid.net`);
      (b) **Web-Seite „Monitor"**: Aktuelle Station + „Zuletzt gehört" (aus der History),
      Auto-Refresh, barrierefrei (ARIA-Live); den laufenden `receive_service` in die
      Admin-`BoxWebApp` injizieren (Runner hat `operation._core.receive_service`);
      (c) **Tasten-Ansage „Wer war das?"** aus demselben `current_calls`/`history`
      (`spoken_identity` + „vor X Sekunden") → Schritt 3, einmal bauen, zweimal nutzen.
- [x] **0.2.1.149 – Kontakte automatisch aktualisieren (umgesetzt)**. Entscheidungen:
      Rhythmus in der Web-App einstellbar, **Standard wöchentlich** (7/14/30 Tage, „nie").
      **Automatisch** (gewählt): beim Start prüft die Box das Alter der Kontaktdaten;
      ist es über dem Rhythmus, lädt sie **im Hintergrund** (Funk läuft weiter, nie
      blockieren). Vorher Ansage „Ich lade die Kontaktdaten, das kann einen Moment
      dauern", danach **immer** Rückmeldung „Kontakte sind geladen" oder klarer Fehler
      (Server/Netz nicht erreichbar). Bei Fehler bleibt der alte Stand aktiv. Danach
      zeigt der Monitor die neuen Namen. Technik: `ContactService.update()` in einem
      Daemon-Thread; Alter aus `ContactService.info().updated_at`; Intervall in
      `keypad.local.json`/Bedienung. (Variante „erst nachfragen" wurde NICHT gewählt.)
- [x] **0.2.1.149 – Rufzeichen im Buchstabieralphabet (umgesetzt)**. In den
      Sprach-Ansagen (z. B. „Wer war das?", „zuletzt gehört") das Rufzeichen per
      NATO-/ICAO-Alphabet buchstabieren, z. B. „DL4FCT" → „Delta Lima 4, Foxtrot
      Charlie Tango", „W3WGS" → „Whisky 3, Whisky Golf Sierra" (Ziffern als Zahl).
      Web-Einstellung „Rufzeichen-Ansage: Kurzform / Buchstabieralphabet", **Standard
      Buchstabieralphabet** (Nutzer: „besser"). Gilt nur für die hörbaren Ansagen;
      der Web-Monitor zeigt das Rufzeichen normal. Technik: Hilfsfunktion
      `phonetic_callsign()` in `box/keypad/actions.py`, Schalter in `BehaviorConfig`.
- [ ] **WLAN Stufe 2 = der eigentlich gewünschte Hauptweg (29.11.2026)**: Nutzer will NICHT
      aufschrauben müssen – der Datei-Weg (bootfs) ist nur der Notnagel. Primär: anstecken,
      einschalten, „kein Netz" → Hotspot geht AUTOMATISCH auf, Einrichtung per Handy/Laptop
      über eine Setup-Seite (WLAN wählen, Passwort eintragen), ohne Werkzeug/SD-Karte.
      Baustufe 2a (nächster Schritt): Auto-Erkennung beim Boot + Hotspot + **unauthentifizierte**
      WLAN-Setup-Seite im Hotspot (Schutz = WPA-Passwort des Hotspots) + Verbinden (nutzt
      vorhandenes `WifiManager.scan_ssids/connect`) + Ansage. Reboot-Persistenz prüfen
      (netplan-Befund beachten); Datei-Rückweg bleibt als Sicherheitsnetz.
- [ ] **WLAN-Onboarding ohne vorhandenes Netz (Konzept 29.11.2026, Entscheidungen getroffen)**:
      Frische SD-Karte ohne WLAN → Box öffnet eigenen Hotspot + Einrichtungsseite.
      Entscheidungen: Hotspot **WPA mit festem Passwort** (Box nennt SSID+Passwort per
      Ansage; Vorschlag Passwort „carendmr", später änderbar); Start **automatisch
      bei fehlendem WLAN UND per Tastengriff** (anderes WLAN nachtragen).
      Ablauf: (1) beim Boot ~45 s auf bekanntes WLAN warten (NetworkManager); (2) kein
      Netz → `nmcli` Hotspot „CarenDMR-Setup", Web unter fester Adresse (z. B.
      `http://10.42.0.1:8080`), Ansage leitet an; (3) Setup-Seite listet WLANs
      (`nmcli dev wifi list`), SSID+Passwort → Verbindung anlegen, verbinden, bei
      Erfolg Hotspot aus + Ansage, bei Fehler zurück + Ansage; (4) läuft früh beim
      Boot, unabhängig vom DMR-Tastenbetrieb; braucht `sudo` für `nmcli`.
      **Sicherheitsnetz / alternativer Onboarding-Weg (0.2.1.152 UMGESETZT)**:
      WLAN-Datei auf der **bootfs**-Partition (FAT, am Windows/Mac-PC editierbar), z. B.
      `carendmr-wlan.txt` mit SSID+Passwort. Die Box liest sie **früh beim Boot**
      (`/boot/firmware/…`), verbindet per `nmcli dev wifi connect` und **löscht die Datei
      danach** (Passwort nicht im Klartext lassen), mit Ansage Erfolg/Fehler. Grund:
      NM-Profile liegen auf rootfs (ext4) – unter Windows/Mac nicht editierbar; die
      bootfs-Datei ist der einfache Rückweg ohne LAN/Monitor. Testbar mit injizierbarem
      Runner + Dateipfad. Sollte VOR dem automatischen Hotspot und vor Hotspot-Livetests
      stehen, damit man sich nicht aussperrt.
      **Befund 29.11.2026 (Pi):** Das WLAN des Nutzers ist über **netplan** eingerichtet
      (NM-Profil heißt `netplan-wlan0-<SSID>`). Für Stufe 2/3 beachten: netplan kann sein
      Profil neu erzeugen; eigene NM-Profile (`carendmr-<SSID>`) können koexistieren, aber
      das Umschalten trennt kurz (Reset) – aktive Profile nicht über SSH löschen. Prüfen,
      ob der Auto-Hotspot sauber neben netplan läuft oder ob wir netplan einbeziehen.
      Tastengriff noch festzulegen (Vorschlag „Info dreimal kurz"; Nebenwirkung: Info-kurz
      bekäme ~0,35 s Verzögerung – Alternative „◀/▶ dreimal", ohne Zusatz­verzögerung).
      Technik testbar: `nmcli`-Aufrufe hinter dünner Schicht mit injizierbarem Runner →
      Unit-Tests ohne echtes WLAN; echter Test am Pi. Interim weiterhin: WLAN/Hostname/
      SSH beim Flashen im Raspberry Pi Imager vorab setzen.
- Vision festgehalten: Box als eigenständiger DMR-Client für beide Welten –
  Barrierefreiheit (Caren) und Komfort/History (Sehende); funkt überall mit WLAN
  oder Handy-Hotspot.
- [ ] Feinschliff am Pi: Piep/Doppelton-Lautstärke, Ducking-Stärke, Abschalt-Wartezeit.
- [x] **0.2.1.150 – AGC im Web an/abschaltbar + kräftiger (umgesetzt)**. Pegel-Feinschliff
      am Pi mit echten Stationen noch zu prüfen. Ursprungs-Wunsch:
      Nutzer hört stark unterschiedlich laute Stationen; eine laute wird zu laut, eine
      leise zu leise. Wie bei KDMR (PC) soll ein gleichmäßiger Pegel erreichbar sein.
      **Wichtig:** Die AGC existiert bereits (`BufferedPcmOutput._apply_agc` bzw.
      `BoxMixerOutput._process_rx`, gesteuert über `ReceiveService.agc_enabled`,
      Standard an) und läuft auf der Box. Zu tun: (a) Schalter „Automatische
      Lautstärke (AGC)" in der Web-Audio-Seite (schreibt eine Box-Einstellung, die der
      Mixer liest); (b) Pegel prüfen/kräftiger einstellen (Zielpegel, Attack/Release),
      damit laute und leise Stationen näher zusammenrücken, ohne zu „pumpen".
      Nutzer-Test am Pi mit echten Stationen nötig.
- [x] Natürliche Stimme Piper statt espeak (am Pi 29.11. aktiv). Pfad war der Haken:
      `keypad.local.json` `tts.piper_model` stand als Platzhalter `/home/<benutzer>/…`
      statt `/home/axel/…`; Modell + `.onnx.json` liegen in `voices/`, `piper-tts` 1.8.0.
      Nach Pfad-Korrektur: „Sprachausgabe: Piper".
- [x] **0.2.1.145 – Piper schnell gemacht (resident)**: Ansage dauerte ~3 s, weil pro
      Ansage ein neuer piper-Prozess das Modell neu lud (Pi-Messung: laden 1,53 s +
      Synthese 1,33 s). Jetzt `ResidentPiperVoice` (Python-API `PiperVoice.load` →
      `synthesize`), Modell einmal geladen → nur noch ~1,3 s Synthese pro Ansage.
      **Nutzer-Test am Pi offen** (gefühlte Verzögerung). Falls noch zu langsam:
      kleineres Modell `de_DE-thorsten-low` oder feste Ansagen vorrendern.
- [x] **0.2.1.120**: Ursache gefunden – der Empfang hält die Soundkarte offen
      (`listen.py` `output.start()`), ALSA lässt pro Karte nur ein Programm. Ansage
      läuft jetzt über das Standardgerät; mit ALSA-`dmix` (Anleitung 8.4) teilen sich
      Ansage, Empfang und Senden die Karte. **Nutzer-Test am Pi offen** (asound.conf
      einrichten, „default" in der Audio-Seite wählen).
- [ ] Hardware offen: großer Kreis liegt auf GPIO24, kann die Box nicht aus dem Halt
      einschalten (bräuchte GPIO3/Pin 5). Herunterfahren geht; Einschalten vorerst
      per Stromstecken.

## CarenDMR.box (nach Lieferung des Pi 4)

- [ ] Pi einrichten und Codec messen nach `docs/CARENDMR_BOX_PI_EINRICHTUNG.md`;
      Ausgabe von `--codec-benchmark` zurückmelden.
- [ ] Soundkarte und Mikrofonkapsel mit `arecord`/`aplay` prüfen.
- [ ] Danach Messung auf dem Zero 2 W (entscheidet über das Zielgerät).

## Tastenfeld: Blende über den Tasten (Vorschlag 29.11.2026)

Skizze: `docs/entwurf/blende_vorschlag.png`. Entschieden:
- Öffnungen je Tastengruppe (F1+F2, F3+F4, Beenden, ◀+▶, −+＋, Verbinden,
  Trennen, PTT); Kappe 18 + 2 × 0,8 Spiel, Kanten oben angefast.
- Größe wie die Tastenplatte (140 × 112), Neigung 7°.
- Orientierungsnoppe vorne Mitte auf die Blende.
- Befestigung 4 × M3 durch Blende und Tastenplatte in die vorhandenen
  Einschmelzmuttern; Schraubenlänge nennen, sobald die Höhe feststeht.
- CAD-Modell vom Zweig `claude/lucid-dirac-3b4o0u` auf den Arbeitszweig holen,
  neues Teil `blende` (STEP/STL) in `tastenfeld.py`. Druck Oberseite nach unten.
- Kappe 7 hoch, Plättchen 2 hoch.
- [x] Gemessen 14 mm → Blende 6 hoch; umgesetzt in 0.2.1.104
      (`hardware/keypad/cad/out/stl/blende.stl`), Schrauben 4 × M3 × 10 Zylinderkopf.
- [ ] Blende drucken, aufsetzen, Spiel der Kappen prüfen (sonst `bezel_clear` ändern).
- [ ] Zweige zusammenführen: `KeypadService` und Tests (0.2.1.93 auf
      `claude/lucid-dirac-3b4o0u`) fehlen noch auf diesem Zweig; die Versionsnummern
      0.2.1.93–0.2.1.96 sind auf beiden Zweigen doppelt vergeben.

## Box-Gehäuse für Raspberry Pi 4B (umgesetzt, Druck offen)

Grund: Der Pico reicht nicht, die Box läuft auf dem Pi 4B; das Tastenfeld-Gehäuse
ist dafür zu klein. Wünsche des Nutzers:
- Tastenplatte, Blende und Grundgehäuse vorne unverändert übernehmen
  (Breite 145, vorne 20 hoch, Schräge 7°, Platte 140 × 112).
- Hinten mehr Platz: Pi 4B im Gehäuse verschraubt (Aufnahmen/Abstandshalter).
- USB-Soundkarte liegt innen; USB-, HDMI-Buchsen usw. werden nicht nach außen geführt.
- Nach außen nur das USB-C-Stromkabel (mit Zugentlastung).
- Antworten 29.11.2026: Pi mit Lüfter 23 hoch (Unterseite Platine bis Lüfter);
  Soundkarte mit Klinkensteckern 80 × 26,6 × 12,5, USB-Kabel 140 flexibel,
  gerader USB-A-Stecker; PAM8302 24 × 15,5 × 3; SD-Karte über abgeschraubten
  Deckel; Ethernet bleibt innen (nur WLAN); Mikrofon an Schwanenhals mit
  M10×1-Feingewinde (Bohrung Ø6,5 für das Kabel), Halter vorne Mitte im
  Podestdeckel, verstärkt.
- Vorschlag (Skizze `docs/entwurf/box_gehaeuse_vorschlag.png`): Podest 95 statt
  45 tief (gesamt ca. 211), Höhe 52 bleibt; Pi links flach, USB-C/HDMI nach
  hinten, GPIO nach vorne; USB-A-Stecker rechts, darüber Lautsprecher unter dem
  Deckel; Soundkarte unter dem hinteren Teil der Tastenplatte; Lochgitter über
  dem Lüfter und Lüftungsschlitze.
- Geklärt 29.11.2026: Schwanenhals 40 cm, Muttern dabei (Deckel kräftig
  verstärken). USB-C-Stromkabel mit geradem Stecker (ca. 30 Platz hinter dem Pi,
  Podest dadurch ca. 105 tief). Lautsprecher, Vibrationsmodul und Soundkarte
  werden geklebt (keine Halterungen). Lochgitter für den Lautsprecher wie beim
  ersten Gehäuse.
- Kabeldurchführung: Öffnung für den USB-C-Stecker (12 × 6) und Kabelklemme (Kabel Ø4).
- Soundkarte wird geklemmt (nicht geklebt): Halterung mit Rastnasen.
- [x] Umgesetzt in 0.2.1.105: `hardware/box/cad/` (README mit Druck, Schrauben, Montage).
- [ ] Drucken und prüfen: Pi auf den Säulen, Stecker durch die Rückwand, Klemme,
      Soundkarte in der Halterung (Kartenkörper auch 12,5 hoch?), Schwanenhals fest.

## Tests in der installierten Exe 0.2.1.92

- [ ] QRZ-Karte (QtWebEngine) funktioniert nach dem Verschlanken noch.
- [ ] „Nach Updates suchen“ (Menü Programm bzw. Strg+Umschalt+U in Easy).
- [ ] Papagei 9990 wird automatisch auf Privatruf gestellt.

## Offene Entscheidungen

- Sollen die Sendewerte des Nutzers (Mikrofon 74 %, Sprachbearbeitung aus,
  Profil „Eigene“) die Vorgabe für neue Installationen werden?
- Git-Historie bereinigen (alte `carendmr_md380_bridge.dll` mit eingebauter Firmware
  ist noch in der Historie)?
- Exe weiter verkleinern (nur auf Wunsch): QRZ-Karte im externen Browser statt
  QtWebEngine (~200 MB), scipy/matplotlib prüfen.

## Ideen / später

- Bedien-Tastenfeld für Caren (USB-CDC): Konzept in `docs/TASTENFELD_KONZEPT.md`;
  CarenDMR-Seite: Qt-freier `KeypadService`, Belegung `config/keypad.local.json`.
- Easy-Oberfläche für das Tastenfeld umbauen.
- CarenDMR.box: eigenständiger Client auf dem Raspberry Pi (Pi 4 bestellt, Ziel ggf.
  Zero 2 W), Web-Verwaltung im Heimnetz, nur Betrieb (kein QRZ/Logbuch/Monitoring).
  Konzept in `docs/CARENDMR_BOX_KONZEPT.md`. Bestellt (27.11.2026): Pi 4 mit Lüfter,
  UGREEN-Soundkarte, Elektret-Kapseln. Erster Schritt: Codec-Messung auf ARM64.
- FM-Funknetz (SvxReflector, Opus) zusätzlich zu DMR in Box und Client: getrennte
  Einstellungen und Favoriten je Netz, QRZ/ADIF im PC-Client für beide Netze,
  Box ohne QRZ/ADIF, Favoriten-Import/-Export im Web. Details im Box-Konzept. Zugang erhalten (27.11.2026), Rufzeichen `DK7EE-APP`/`DK7EE-TRX`; Test nur in
  TG 20, Papageien TG 9990/9998;
  erlaubte Protokollversion (2 oder 3 mit Zertifikat) beim Netzbetreiber klären.
- Quelltext-Tests schrittweise durch Verhaltenstests ersetzen; Tests kennzeichnen,
  die echte Audio-/Netzwerkgeräte brauchen.
- Android-Prototyp (Branch `feature/android-arm64-prototype`, muss an die
  Laufzeit-Firmware ab 0.2.1.89 angepasst werden).
- Optional DVSI-Stick (`UsbAmbeEncoder`) als Codec-Alternative.
- Modulationsvergleich: eigener AMBE-Loopback gegen TG-Referenz.
- `ROADMAP.md` ist auf Stand 0.2.1.87 und sollte aktualisiert oder auf diese Datei
  verweisen.
