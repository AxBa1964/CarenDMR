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
