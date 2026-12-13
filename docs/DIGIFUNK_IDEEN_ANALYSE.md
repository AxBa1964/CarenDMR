# DigiFunk – Analyse von Ideen (06.12.2026)

Recherche zu Punkten der Ideenliste in `docs/offene-punkte-digifunk.md` (Nummern dort).
Code-Aussagen am Repo geprüft; das BrandMeister-Wiki sperrt automatische Abrufe – was nur
dort stünde, ist als „nicht belegt“ markiert. API-Spezifikation: `https://api.brandmeister.network/api-docs?api-docs.json` (v2.1.0).

## A3 Rufzeichen suchen und melden

Der Last-Heard-Feed (`tg_monitor/activity_service.py`, Socket.IO `api.brandmeister.network/lh`, „join everything“) liefert jede Aussendung mit Quell-ID → lokal nach Rufzeichen/ID filtern und melden geht. **Kein Abruf der Vergangenheit** (API v2 ohne Last-Heard); einen Verlauf gibt es nur, wenn DigiFunk selbst mitschreibt. „Angemeldet ohne Sprechen“ nur für den Hotspot/das Relais: API `GET /device/byCall` (ohne Schlüssel) mit `last_seen`, `status`, `lastKnownMaster`; Bedeutung von `status` nicht dokumentiert. Vorbild: n8acl/bm_monitor (GPL-3.0). Pi-Test: Feed „everything“ dauerhaft (Last, Datenmenge); `status`-Werte mitschreiben.

## A5 Automatischer Serverwechsel

**DigiFunk merkte einen Verbindungsverlust bis 0.2.1.249 nicht selbst** (behoben mit 0.2.1.250) – kein Link-Timeout, kein Verbindungswächter (beides gibt es nur in Carens Box: `box/connection_watch.py`, `box/keypad/runner.py:507`; die Box verbindet nur zum selben Master neu). Bekannte Master im Code: master1 und master2.bm262.de (`brandmeister/masters.py`). Hotspot-Passwort hängt an der DMR-ID (SelfCare); ob es auf allen Mastern gilt, ist nicht belegt. Statische TGs werden laut BM-News (07.07.2022) auf alle Master repliziert – genannt sind Relais, Hotspots nicht belegt. Vorschlag: zuerst den Wächter in DigiFunk (neu verbinden, Anzeige), dann Ausweichen nur auf master1. Pi-Test: mit demselben Passwort an master1 anmelden; kommen statische/dynamische TGs an?

## A13 Scanner über Favoriten

Eine Verbindung trägt je Zeitschlitz nur einen Sprachstrom. Mehrere statische TGs gehen offiziell nur per BM-API mit API-Schlüssel (`POST /device/{id}/talkgroup`); das Options-Paket RPTO (DMRGateway) sendet CarenDMR nicht, ob BM es auswertet, ist nicht belegt. Empfehlung: **Scanner über den Last-Heard-Feed** – Aktivität auf Favoriten-TGs anzeigen und auf Wunsch hinspringen (im TG-Monitor schon angelegt).

## A16 DMR-SMS

**Entfallen (Nutzer 06.12.2026)** – nicht weiterverfolgen; Analyse nur zum Nachlesen.

Das Homebrew-Format kennt Datenrahmen, MMDVMHost reicht sie durch; BM stellt SMS an den zuletzt genutzten Hotspot zu (mit „TextCapture“ bis 7 Tage, dann Quittung nötig). CarenDMR kennt bisher nur Sprach-Kopf/-Ende (`brandmeister/dmrd.py`). Welches Textformat BM nutzt (Motorola TMS, ETSI/UDT, Hytera), ist nicht belegt. Bibliothek ok-dmrlib (AGPL-3.0, Lizenzfolgen prüfen) kann Datenkopf, Rate 1/2, BPTC, CRC, TMS. Erster Schritt: nur empfangen und Rohdaten mitschreiben. Pi-Test: SMS vom Handfunkgerät an die eigene ID senden, DMRD-Rohdaten aufzeichnen.

## A19 Position/APRS

Die Anmeldung (RPTC) überträgt Breite/Länge schon (`brandmeister/protocol.py`), Vorgabe 0,0; BM speichert die Geräteposition. Ob BM daraus selbst eine APRS-Bake macht, ist nicht belegt (BM-Wiki sperrt automatische Abrufe). Belegt nur der Weg vom Funkgerät (LRRP an nnn999 → APRS-IS). Alternative: eigene Bake an APRS-IS (Passcode nötig). Pi-Test: echten Standort in der Station eintragen und auf aprs.fi nachsehen.
## 22 Echte HF statt nur WLAN (Recherche 13.12.2026, ohne Prio)

Wunsch: DigiFunk ohne WLAN über echte HF auf 2 m/70 cm – DMR über ein 70-cm-Relais und normale FM-Runden,
kompakt im Gehäuse, DigiFunk als einzige Oberfläche (kein komplettes DMR-Gerät „drüberstülpen“).
Ausgangspunkt war ein Konzept-PDF des Nutzers (FM-Transceiver mit CAT + 9600-Baud-Buchse + MMDVM-Modem).

**Verworfen:**
- *FM-Transceiver + MMDVM-Modem* (Kenwood TM-V71E/TM-D710E u. a.): FM gut machbar, **DMR über ein Relais nicht** –
  DMR-Teilnehmer senden nur in ihrem 30-ms-Zeitschlitz im Takt des Relais; ein FM-Gerät kann so nicht tasten,
  und MMDVM arbeitet immer als Basisstation/Hotspot (kein Teilnehmer-Modus gefunden). Die PDF-Geräteliste
  enthielt zudem unbelegte Angaben (z. B. „TM-V71E läuft ohne Bedienteil“). Das Modem müsste ein Relais-Board mit
  Analogweg sein, kein MMDVM_HS-Hotspot.
- *Empfang per RTL-SDR + DSD-FME/DSD-neo mitlesen, Senden über ein DMR-Gerät*: liefert Quell-ID und TG, ist aber
  dem Nutzer zu fummelig (zweite Antenne bzw. Entkopplung).
- *Anytone AT-D878UV (Axels Handfunkgerät) mit Originalfirmware*: keine Ausgabe der Anrufer-ID über Kabel
  dokumentiert, nur Ton und Sendetaste. AT-D578UV: Handmikrofon-Protokoll nachgebaut (K0HAX, GPL-3.0: PTT,
  Tasten, RX/TX-Status), Anrufer-ID dort nicht dokumentiert.

**Favorit: NiceRF-DMR-Modul (DMR858S/M, kleiner DMR818S)** – Funkgerät ohne Bedienteil, ca. 59 × 24 mm:
- DMR Tier II und Analog-FM (CTCSS/DCS), Relais oder Direkt (Befehl 0x0E), Color Code (0x31), Zeitschlitz (0x33).
- AMBE++ im Modul – der MD380-Codec wird auf diesem Weg nicht gebraucht.
- DMR858: 5 W / 1 W, 8 V, Senden ca. 0,9–1,7 A, Kühlkörper; DMR818S: 2 W / 0,5 W. **Ein Band je Modul**
  (UHF 400–470, VHF 134–174 oder 320–400 MHz) → für 2 m und 70 cm zwei Module.
- UART 57600 8N1, Rahmen 0x68 … 0x10: Frequenz TX/RX getrennt (0x0D), Leistung (0x17), Squelch (0x12),
  CTCSS/DCS (0x13/0x14), Anruf starten/beenden statt PTT (0x06, Typ + 3-Byte-ID), SMS (0x07).
- Meldet von selbst Anrufbeginn/-ende (0x06, R/W 0x02: 0x60 „being called start“ mit Anrufart + 3-Byte-ID,
  0x6F Ende) und auf Abfrage „wer ruft“ (0x10). **Offen:** Ob die ID die Sprecher-DMR-ID oder die Sprechgruppe
  ist – das Protokollbeispiel (Gruppenruf, „contact ID 0x000001“) deutet auf die Sprechgruppe. Nur dann wäre
  „wer spricht“ samt Auflösung über unsere Kontakte im Funkbetrieb möglich.
- Ton analog (Mikrofon/Lautsprecher) → USB-Soundkarte wie bisher; Aufnahme, AGC usw. bleiben nutzbar.
- Nicht belegt: Praxisberichte DMR-Relais im Amateurfunk, Oberwellen/Zulassung DMR858 (DMR818S: FCC/CE laut
  NiceRF; ggf. Tiefpass), Preis und Bezug.

**Ausweg: TYT MD-9600 / Retevis RT90 mit RadioFoundry** (MIT, sehr aktiv): Zweiband-DMR-Mobilgerät, per USB als
Netzwerkgerät – Web-Steuerung (Zone/Kanal, PTT, Status), `rigctld` (Frequenz, PTT), Ton per USRP (8 kHz), Anrufer
`call.src`/`call.dst` per Abfrage; TG nur über Kanäle. Viele Punkte „needs re-run“/„unverified“; nur Platinen
V1–V3 erprobt (V4 nie, V4A/V5 Bericht #750 DMR-Senden bricht ab). Laut Datenblatt mindestens 25 W, groß.
AT-D878UV-Port in Arbeit (Netz-Steuerung dort nicht als fertig genannt) – Axels einziges Handfunkgerät nicht umflashen.

**Tischtest vor jedem Bau** (ein UHF-DMR858 am Pi: USB-Seriell, USB-Soundkarte, Netzteil, Antenne):
1. Relais erreichen (Ablage, Color Code, Zeitschlitz).
2. Welche ID meldet 0x06/0x10 – Sprecher oder Sprechgruppe?
3. FM-Runde mit CTCSS.
4. Tonqualität über die Soundkarte in beide Richtungen.
5. Wärme bei 5 W Dauerbetrieb.

Quellen: NiceRF DMR858M https://www.nicerf.com/walkie-talkie-module/dmr858m.html ·
DMR818-Protokoll http://dvswitch.org/files/LMR/NiceRF/DMR828/DMR%20protocol.pdf ·
NiceRF Relais/Zeitschlitz https://www.nicerf.com/news/dmr-digital-walkie-talkie-module-connect-repeater-time-slot-color-code-frequency-settings.html ·
RadioFoundry https://github.com/radiofoundry/radiofoundry (Doku `docs/spec/tcp-services.md`, `radios.md`, `feature-matrix.md`) ·
K0HAX https://github.com/K0HAX/py-at-d578-microphone · DSD-neo https://github.com/arancormonk/dsd-neo ·
MD-9600-Daten https://www.miklor.com/MD9600/9600-Specs.php

## Quellen

- n8acl/bm_monitor (GPL-3.0): https://github.com/n8acl/bm_monitor
- Hotspot-Sicherheit: https://help.brandmeister.network/dashboard/hotspot-security/
- Statische TGs auf allen Mastern: https://news.brandmeister.network/repeaters-static-talkgroups-are-now-replicated-throughout-brandmeister-master-servers/
- Dynamisch/statisch: https://help.brandmeister.network/talk-groups/dynamic-vs-static/
- DMRGateway RPTO: https://github.com/g4klx/DMRGateway/blob/master/DMRNetwork.cpp
- Homebrew-Format: https://github.com/OK-DMR/DMR-HAM-Protocols/blob/master/homebrew-2015.md
- BM-SMS/TextCapture: https://news.brandmeister.network/?p=865
- ok-dmrlib (AGPL-3.0): https://github.com/OK-DMR/ok-dmrlib · dmr_utils3 (GPL-3.0): https://github.com/n0mjs710/dmr_utils3
- APRS vom Funkgerät: https://m5mat.github.io/gps-and-sms-messaging-via-aprs-on-motorola-mototrbo-radios.html ·
  https://github.com/BrandMeister/bm-pos2aprs (MIT, archiviert)
