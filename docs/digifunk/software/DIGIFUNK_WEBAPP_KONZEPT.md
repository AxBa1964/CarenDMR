# DigiFunk Studio – Konzept Web-App (Entwurf 12.12.2026)

> **Seit 0.2.1.440: ein Studio für DigiFunk und DigiFunkPortable** (Axel 26.12.2026). Jedes Gerät liefert
> das Studio selbst aus (Port 8090, eigene Adresse) und meldet in `/api/v1/session` → `device` Art, Name und
> Bereiche (`features`); die Oberfläche blendet alles andere aus. Gerätewahl oben im Kopf. Portable-Seite:
> `carendmr/portable/studio.py`, Einrichtung `docs/portable/software/PORTABLE_EINRICHTUNG.md` Abschnitt 19.

Wunsch Axel 12.12.2026: moderne Web-App zur Datenpflege, Administration und Zusammenarbeit
mit dem PC. Alles, was am Gerät einstellbar ist, soll auch im Browser gehen; dazu Backup und
Pflege von Favoriten, Talkgroups usw. – „etwas richtig Feines, was es so noch nie gab“.
Status: **Stufe 1 umgesetzt in 0.2.1.337** (Cockpit, alle Einstellungen, Gruppen-Editor, Koppeln per QR-Code),
**Stufe 2 in 0.2.1.338** (Leute, Stationen, WLAN, Tasten, Sicherung mit Vorschau, Verlauf mit Rückgängig),
**Stufe 3 in 0.2.1.339** (Logbuch-Tabelle, Statistik, Karte, Aufnahmen, Abgleich mit dem Desktop, Befehle mit
Strg+K, Tastenbild wie die echte Front; Codeplug-Import wartet auf die Anytone-Beispieldatei).
Name „DigiFunk Studio“ bestätigt 12.12.; Senden aus dem Browser nie; Karte (OpenStreetMap) ok.

## Ausgangslage

- Heute gibt es die **Web-Verwaltung** (`carendmr/digifunk/web.py`, 0.2.1.269). Sie ist schlicht:
  Seiten werden auf dem Pi gebaut, ohne JavaScript. Sie kann Favoriten, Sperr- und Beobachtungsliste,
  5 Schalter und den Logbuch-Download.
  - Sicherheit: Vorgabe aus, Kennwort wird am Gerät festgelegt, Zugriff nur aus dem Heimnetz,
    PBKDF2-Hash, Sitzungs-Cookie, CSRF-Schutz.
  - Diese Sicherheitsregeln bleiben.
- Bausteine sind schon da:
  - Kanalpakete und Gerätesicherung (`packages.py`), kompatibel mit der Box.
  - Mehrere Stationen (0.2.1.329).
  - WLAN-Profile (0.2.1.336).
  - Logbuch mit QRZ.com.
  - Aufnahmen und Mitschnitte.
  - Tastenbelegung.
  - Spektrum und Wasserfall.
- Desktop-CarenDMR und DigiFunk benutzen dasselbe Favoriten-Format (`FavoriteService`). Ein Abgleich
  mit dem PC ist also ohne Umrechnung möglich.

## Leitidee

**Gerät und Browser sind zwei Fenster auf dieselbe Station.** Was man am Gerät ändert, erscheint
sofort im Browser und umgekehrt, ohne Neuladen. Der Browser ist der Ort für alles, was am
7-Zoll-Bildschirm mühsam ist: Tabellen, Sortieren, Ziehen und Ablegen, Import, Export,
Sicherung.

## Was es „so noch nie gab“

1. **Anmelden per QR-Code:** DigiFunk zeigt einen QR-Code, das Handy scannt ihn und ist
   angemeldet. Kein Tippen von Adresse und Kennwort. Das Kennwort bleibt als zweiter Weg.
2. **Live statt Formular:** Der Browser zeigt mit kurzer Verzögerung:
   - wer gerade spricht (mit Name, Ort und Foto, wie im QSO-Modus),
   - die Verbindungsampel,
   - das WLAN,
   - den Wasserfall.
3. **Codeplug-Import:** Talkgroup- und Kanallisten aus der Programmiersoftware von Handfunkgeräten
   per Ziehen und Ablegen übernehmen. Kandidaten sind Anytone CPS (CSV), OpenGD77 (CSV) und das
   Format der Yaesu-Software (vorher prüfen). Aus den Handfunk-Gruppen werden DigiFunk-Favoriten,
   mit Vorschau und Häkchen pro Zeile.
4. **Abgleich mit dem PC:** Der Knopf „Mit CarenDMR Desktop abgleichen“ zeigt die Unterschiede
   nebeneinander, links Gerät, rechts PC. Man übernimmt sie einzeln oder alle. Die Desktop-Datei
   wird hochgeladen oder liegt im Heimnetz-Ordner der Pakete.
5. **Rückgängig für alles:** Jede Änderung hat ein „Rückgängig“ für 30 s und eine
   Änderungsgeschichte (wer, was, wann, Gerät oder Browser). Vor jedem Einspielen wird automatisch
   gesichert, wie heute bei den Paketen.
6. **Befehlspalette (Strg+K):** „TG 2623“, „Freund DL1ABC“, „Sicherung jetzt“ – tippen und fertig.
   So arbeiten Profi-Werkzeuge.
7. **Als App installierbar (PWA):** Am PC und am Handy erscheint die Web-App mit eigenem Symbol wie
   eine App, im Vollbild. **Einschränkung (erkannt bei Stufe 1):** Browser installieren Web-Apps nur über
   HTTPS; im Heimnetz mit HTTP geht nur ein Lesezeichen auf dem Startbildschirm.
8. **Später: im Browser mithören.** Den Empfang der Station am PC oder Handy hören, zum Beispiel aus
   dem Nebenraum. Nur Hören, kein Senden (siehe Sicherheit).

## Bereiche (Navigation links, am Handy unten)

| Bereich | Inhalt |
|---|---|
| **Cockpit** | Live: spricht gerade / zuletzt gehört, Kanal, Netz DMR/YSF, Ampel, WLAN, Wasserfall; TG wählen, Netz wechseln |
| **Gruppen** | Favoriten DMR und YSF als Tabelle: Ziehen zum Sortieren, Zeitschlitz/Privat/Raum direkt in der Zeile, TG-Suche mit Namen aus der BM-Liste, Hotlist-Plätze, Funkrunden |
| **Leute** | Funkfreunde, Ausguck (beobachten), Sperrliste – gemeinsame Suche über das Logbuch |
| **Logbuch** | Tabelle mit Filter, QSO bearbeiten/löschen (auch QRZ.com), ADIF-Export/-Import, **Statistik** (Idee 10: Länder, Sendezeit, „neues Land!“), Karte der Stationen |
| **Aufnahmen** | Aufnahmen und Mitschnitte im Browser abspielen, herunterladen, löschen |
| **Einstellungen** | **alle** Einstellungen des Geräts, gleiche Gruppen wie die Kacheln (Klang, Sprachhilfe, Anzeige, Einrichtung, Funkbetrieb), Suche über alle Einstellungen |
| **Tasten** | Bild des Bedienfelds, Taste anklicken → Funktion wählen (kurz/lang) |
| **Einrichtung** | Stationen (E7), WLAN-Profile, Standort, Server, Kontakte/TG-Liste aktualisieren |
| **Sicherung** | Gerätesicherung und Kanalpakete herunterladen/einspielen (mit Vorschau, was sich ändert), automatische nächtliche Sicherung auf dem Pi (letzte 7), „Umzug auf neuen Pi“ |
| **System** | Systeminfo, Update suchen/installieren, Protokoll ansehen/herunterladen, Neustart |

## Ein Katalog für alle Einstellungen

Damit wirklich **alles** im Browser geht und neue Einstellungen nicht vergessen werden, kommt ein
**Einstellungs-Katalog** (Qt-frei) dazu. Er beschreibt jede Einstellung einmal:

- Schlüssel, Art (Schalter, Auswahl, Zahl mit Bereich, Uhrzeit, Text), Gruppe,
- Text auf Deutsch und Englisch (aus `i18n.py`),
- ob ein Neustart nötig ist.

Die Web-App baut ihre Formulare daraus. Ein Test stellt sicher, dass jedes Feld von `settings.py`
im Katalog steht. Die Seiten am Gerät bleiben wie sie sind und können den Katalog später auch nutzen.

## Technik

- **Server bleibt auf dem Pi in DigiFunk**, Python-Standardbibliothek wie heute (ThreadingHTTPServer),
  kein Zusatzpaket. Änderungen laufen weiter über `WebBridge.call` im Qt-Thread, also nie
  gleichzeitig mit der Bedienung am Gerät.
- **JSON-Schnittstelle** `/api/v1/…`, dazu **Live-Ereignisse** per Server-Sent Events
  (`/api/v1/events`). Das geht mit der Standardbibliothek, WebSocket wäre nicht nötig.
- **Oberfläche:** eine Seite aus HTML, CSS und JavaScript-Modulen, **ohne Build-Kette und ohne CDN**.
  Alles liegt in `carendmr/digifunk/webapp/` und läuft auch ohne Internet. Dunkles Design wie am Gerät
  (gleiche Kachelfarben und Symbole), hell und dunkel umschaltbar, für Handy, Tablet und PC.
- **Barrierefreiheit:** vollständig per Tastatur bedienbar, Screenreader-Beschriftungen,
  WCAG-Kontraste. Das ist Projektgrundsatz, auch wenn DigiFunk für Sehende ist.
- **Tests:** Python-Tests für die Schnittstelle. Für die Oberfläche Playwright-Tests (Chromium) mit
  Bildschirmfotos, damit kein Fehldruck in der Darstellung passiert.
- **Box:** bleibt unverändert (`carendmr/box/` wird nur benutzt). Eine spätere Übernahme für Carens
  Box ist möglich, aber kein Ziel dieses Schritts.

## Sicherheit (bleibt streng)

- Vorgabe **aus**, eingeschaltet wird am Gerät. Zugriff nur aus dem Heimnetz bzw. vom Handy-Hotspot
  (private Adressen).
- Der QR-Code enthält einen **einmaligen Anmeldeschlüssel**, der 2 Minuten gilt. Neue Geräte stehen
  in einer Liste am Gerät und im Browser und lassen sich abmelden.
- **Kennwörter nur schreibbar:** Hotspot-Kennwort, QRZ-Schlüssel und WLAN-Kennwörter werden nie
  angezeigt. Eine Sicherung zum Herunterladen enthält sie nicht.
- **Kein Senden aus dem Browser:** Kein PTT über das Netz, damit nie ungewollt ausgesendet wird.
  Erlaubt sind TG-Wahl und Netzwechsel.
- HTTP ohne Verschlüsselung wie heute (selbst signierte Zertifikate sorgen für Browser-Warnungen).
  Darum nur im eigenen Netz. Fernzugriff von unterwegs höchstens später über ein VPN (z. B. Tailscale).

## Stufen

1. **Fundament:**
   - Schnittstelle, Anmeldung mit QR-Code,
   - Cockpit live,
   - Einstellungs-Katalog und alle Einstellungen,
   - Gruppen-Editor mit Ziehen und Ablegen.
   - Die alte Web-Verwaltung bleibt erreichbar, bis alles da ist.
2. **Pflege:**
   - Leute (Freunde, Ausguck, Sperren),
   - Stationen, WLAN-Profile, Tasten,
   - Sicherung und Pakete mit Vorschau,
   - Rückgängig und Änderungsgeschichte.
3. **PC und Logbuch:**
   - Logbuch-Tabelle, Statistik, Karte,
   - Aufnahmen,
   - Codeplug-Import,
   - Abgleich mit dem Desktop,
   - Befehlspalette, PWA.
4. **Mithören im Browser** (Empfang als Audio-Strom), System-Seite.

## Offene Fragen an Axel

1. Name „DigiFunk Studio“ – passt das?
2. *(Antwort 12.12.: Anytone AT-D878UV – Beispiel-Export folgt)* Welche Handfunk-Software hast du, damit ich deren Export als Erstes einlese (Anytone, OpenGD77,
   Yaesu, andere)? Am besten eine Beispieldatei ins Repo legen (ohne persönliche Daten).
3. TG-Wahl und Netzwechsel aus dem Browser erlauben, PTT nie – einverstanden?
4. Die Karte im Logbuch braucht Kartenkacheln aus dem Internet (OpenStreetMap). Ist das in Ordnung,
   oder lieber ohne Karte?
5. Stufe 1 so zuschneiden, oder ist dir etwas anderes wichtiger (z. B. Sicherung zuerst)?
