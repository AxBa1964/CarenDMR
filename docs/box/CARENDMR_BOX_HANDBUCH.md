# CarenDMR-Box – Handbuch

Stand: Version 0.2.1.311 (09.12.2026), YSF ab 0.2.1.353 (14.12.2026). Gilt für die
gebaute Box mit 12 Tasten auf dem Raspberry Pi 4B. Abschnitte mit „ab 0.2.1.353“ gelten
erst, wenn diese Version für die Box freigegeben ist.

Die CarenDMR-Box ist ein eigenständiger DMR-Client ohne Bildschirm. Sie geht
über WLAN ins Internet, meldet sich bei BrandMeister an und wird nur über
Tasten bedient. Jede Aktion wird angesagt. Eingestellt wird sie über eine
Web-Verwaltung im Heimnetz.

Dieses Handbuch ist für die Benutzerin bzw. den Benutzer der Box geschrieben.
Aufbau, Verdrahtung und Software-Installation stehen in:

- `docs/box/software/CARENDMR_BOX_PI_EINRICHTUNG.md` – SD-Karte, Software, Autostart
- `hardware/box/VERDRAHTUNG_PI4B.md` – Verdrahtung der Box
- `docs/box/CARENDMR_BOX_KONZEPT.md` – Konzept und Entscheidungen

## Inhalt

1. Lieferumfang und Anschlüsse
2. Die Tasten im Überblick
3. Inbetriebnahme
4. Einschalten, Ausschalten, Neustart
5. Bedienung im Funkbetrieb
6. Talkgroups: Hotliste, Favoriten, Nummerneingabe
7. Lautstärke, AGC, Stummschalten
8. Informationen abfragen
9. Die Web-Verwaltung
10. WLAN wechseln und Fernwartung
11. Update und Sicherung
12. Sprachbefehle
13. Was tun, wenn …
14. Kurzübersicht aller Tastengriffe

## 1. Lieferumfang und Anschlüsse

- Die Box: Gehäuse mit Raspberry Pi 4B, Lautsprecher, Mikrofon,
  Vibrationsmodul, 12 Tasten und PTT-Leiste.
- Netzteil 5,1 V / 3 A mit USB-C-Stecker (das offizielle Raspberry-Pi-Netzteil
  wird empfohlen).

Das Netzteil ist das einzige Kabel. Es wird hinten in die Rückwand gesteckt.

Was Sie für die erste Einrichtung zusätzlich brauchen:

- Ein Handy, Tablet oder einen Computer mit Browser im selben WLAN.
- Ihre BrandMeister-Daten: Rufzeichen, DMR-ID und das Hotspot-Kennwort aus
  dem BrandMeister-Selfcare.
- Name und Kennwort Ihres Heim-WLANs.

## 2. Die Tasten im Überblick

Auf dem Tastenfeld liegen 12 Tasten:

- **PTT** – die lange Leiste. Halten zum Senden.
- **1, 2, 3, 4** – die vier Hotlist-Plätze.
- **◀ und ▶** – Pfeile links und rechts, zum Blättern in den Favoriten;
  zusammen gehalten die Sprechtaste für Sprachbefehle.
- **+ und −** – lauter und leiser.
- **• Info** – Auskunft: Wo bin ich, Status, Tastenhilfe.
- **X** – Wer war das, Netz wechseln, Talkgroup-Nummer eingeben.
- **◯ großer Kreis** – Empfang stumm, Herunterfahren, Web-Adresse.

Jede Taste kennt bis zu drei Arten zu drücken:

- **kurz** – antippen und loslassen.
- **lang** – mindestens 0,7 Sekunden halten. Beim großen Kreis 3 Sekunden.
- **doppelt** – zweimal schnell hintereinander, innerhalb von 0,35 Sekunden.

Tasten mit Doppel-Funktion warten nach einem kurzen Druck 0,35 Sekunden, ob
noch ein zweiter Druck kommt. Erst dann reagiert die Box. Wer schnell blättern
will, darf deshalb nicht schneller als diese Zeit drücken, sonst wird gewählt.

Jeder Tastendruck unterbricht eine laufende Ansage. Die PTT wirkt immer
sofort.

## 3. Inbetriebnahme

Die Box braucht bei der ersten Inbetriebnahme drei Dinge: WLAN, die
DMR-Station (BrandMeister-Zugang) und einmal den Sprach-Codec.

### 3.1 Ablauf beim ersten Einschalten

1. Netzteil einstecken. Die Box startet. Das dauert etwa eine Minute.
2. Die Box sucht ein bekanntes WLAN. Findet sie nach etwa 45 Sekunden keins,
   öffnet sie ihr eigenes Einrichtungs-WLAN und sagt an:
   „Kein WLAN gefunden. Ich öffne das Einrichtungs-Netz CarenDMR-Setup. Das
   Passwort ist carendmr. …“
3. Weiter mit Abschnitt 3.2 (WLAN einrichten).
4. Ist das WLAN verbunden, aber die DMR-Station noch nicht eingetragen, sagt
   die Box regelmäßig: „Die DMR-Station ist noch nicht eingerichtet. Bitte in
   der Web-Verwaltung unter Station eintragen.“ und nennt die Adresse.
   Weiter mit Abschnitt 3.3.
5. Sobald die Station gespeichert ist, sagt die Box „Die DMR-Station ist
   eingerichtet. Die Box startet.“ und danach „Box bereit. Tasten sind aktiv.“

### 3.2 WLAN einrichten

Weg A – über das Einrichtungs-WLAN (empfohlen):

1. Mit dem Handy oder Computer das WLAN **CarenDMR-Setup** wählen,
   Passwort **carendmr**.
2. Im Browser die Adresse **http://10.42.0.1:8080** öffnen.
3. Auf der Einrichtungsseite das Heim-WLAN auswählen, Kennwort eingeben,
   absenden.
4. Die Box sagt „Mit WLAN … verbunden. Die Einrichtung ist fertig.“
   Das Einrichtungs-WLAN verschwindet; Handy oder Computer wieder ins
   Heim-WLAN zurückwechseln.

Weg B – über eine Datei auf der Speicherkarte:

1. Box ausschalten, die microSD-Karte in den PC stecken.
2. Auf dem Laufwerk „bootfs“ eine Textdatei **carendmr-wlan.txt** anlegen
   mit zwei Zeilen:

   ```text
   SSID=Name-Ihres-WLANs
   PASSWORT=Ihr-WLAN-Kennwort
   ```

   Es geht auch einfacher: erste Zeile Netzname, zweite Zeile Kennwort.
3. Karte zurück in die Box, Strom stecken. Die Box verbindet sich, sagt das
   Ergebnis an und **löscht die Datei danach**, damit das Kennwort nicht im
   Klartext liegen bleibt.

### 3.3 Web-Verwaltung zum ersten Mal öffnen

1. Im Heim-WLAN im Browser **http://carendmr-box.local:8080** öffnen.
   Klappt der Name nicht (bei manchen Android-Geräten), die IP-Adresse nehmen.
   Die Box sagt sie an: großen Kreis dreimal kurz drücken.
2. Beim ersten Aufruf ein **Verwaltungskennwort** festlegen (mindestens
   6 Zeichen). Es schützt alle Einstellungen.
3. Danach führt die Seite **Einrichtung** Schritt für Schritt durch alles
   Nötige. Sie zeigt, welche Schritte erledigt sind, und lässt sich jederzeit
   abbrechen und später fortsetzen.

### 3.4 Die Einrichtungsschritte

Die Seite **Einrichtung** listet sechs Schritte, jeder mit Link zur passenden
Seite und dem Vermerk, ob er erledigt ist:

1. **Verwaltungskennwort** – ist nach Abschnitt 3.3 schon erledigt.
2. **DMR-Station:** Rufzeichen, DMR-ID, Hotspot-Passwort von BrandMeister,
   Standort (Locator), Server (Vorgabe `master2.bm262.de`, Port 62031). Mit
   „Verbindung testen“ prüfen.
3. **Sprach-Codec:** Die Box lädt die nötigen Dateien selbst aus dem Internet
   und prüft sie. Einmal „Herunterladen“ wählen und warten, bis „bereit“
   angezeigt wird.
4. **Audio:** Lautsprecher und Mikrofon wählen (bei der gebauten Box die
   Karte „sndrpigooglevoi“ für beides), Probeton abspielen.
   „Mikrofon-Lautstärke (dB)“ anheben, wenn die Gegenseite Sie zu leise hört.
5. **FM-Funknetz** – nur, wenn Sie dort einen Zugang haben; sonst
   überspringen.
6. **Talkgroups und Favoriten:** Favoritenliste anlegen und die Plätze 1–4
   belegen. Vorschläge: 91 Weltweit, 9990 Papagei (wird automatisch als
   Privatruf eingestellt), 262 Deutschland, 2623 Niedersachsen/Bremen.

Signaltöne und Ansage-Art stellen Sie bei Bedarf auf der Seite **Bedienung**
ein (Abschnitt 9).

Gespeicherte Kennwörter zeigt die Web-Verwaltung nie wieder an, sie meldet nur
„gesetzt“.

### 3.5 Erster Test mit dem Papagei

1. Talkgroup 9990 (Papagei) wählen.
2. PTT halten, nach dem Signalton einen kurzen Satz mit Rufzeichen sprechen,
   PTT loslassen.
3. Der Papagei spielt die Aufnahme zurück. So hören Sie sich selbst, wie die
   anderen Sie hören.

Danach eignet sich die Box für den normalen Betrieb.

## 4. Einschalten, Ausschalten, Neustart

### Einschalten

Netzteil einstecken. Nach etwa einer Minute meldet sich die Box mit
„Box bereit. Tasten sind aktiv.“ und verbindet die zuletzt gewählte
Talkgroup.

Hinweis: Der große Kreis kann die Box derzeit **nicht** einschalten. Nach dem
Herunterfahren muss das Netzteil einmal gezogen und wieder gesteckt werden.

### Ausschalten

1. **Großen Kreis 3 Sekunden halten.**
2. Die Box sagt: „Die Box wird heruntergefahren. Bitte etwa zwanzig Sekunden
   warten, bis es still ist. Danach können Sie den Strom ziehen.“
3. Am Ende kommt ein **Abschalt-Ton**. Ab diesem Ton sind alle Daten gesichert
   und der Stecker darf gezogen werden.

Bitte den Strom nicht ohne Herunterfahren ziehen. Das kann die Speicherkarte
beschädigen.

### Neustart

**Platz 1 und großen Kreis zusammen drücken und halten.**

- Die Box fragt: „Neustart. Zum Bestätigen beide Tasten 3 Sekunden weiter
  halten.“
- Die 3 Sekunden zählen erst, wenn die Ansage zu Ende ist.
- Weiter halten: „Die Box startet neu. Das dauert etwa eine Minute, danach
  meldet sie sich wieder.“
- Vorher loslassen: Es passiert nichts.

## 5. Bedienung im Funkbetrieb

### Empfangen

Die Box empfängt immer die verbundene Talkgroup. Spricht jemand, kommt der Ton
über den Lautsprecher.

### Senden

1. **PTT drücken und halten.** Die Box vibriert kurz; auf Wunsch kommt vorher
   ein Signalton („jetzt sprechen“).
2. Sprechen. Rufzeichen nennen.
3. **PTT loslassen.** Die Box vibriert wieder; auf Wunsch kommt ein Doppelton
   („zurück auf Empfang“).

Während Sie senden, ist der Lautsprecher stumm. Es gilt ein Sendezeitlimit;
danach beendet die Box die Sendung selbst.

Ist die Box nicht verbunden, sendet sie nicht und sagt „Noch nicht verbunden.“

### Netz wechseln (DMR / YSF)

**X doppelt** wechselt zwischen BrandMeister-DMR und dem zweiten Netz. Die Box
sagt „Wechsle zu …“ an und danach, wo sie ist, z. B. „Netz YSF, Deutschland,
Raum 63.“ Noch einmal X doppelt führt zurück: „Netz DMR, Talkgroup 262.“

Ab 0.2.1.353 ist das zweite Netz **YSF** (C4FM, Yaesu System Fusion). Welches
Netz X doppelt erreicht, steht in der Web-Verwaltung unter **Bedienung →
Funknetze**: YSF (Vorgabe), FM-Funknetz oder keins. Das FM-Funknetz ist vorerst
ausgeblendet; dort wäre nur Empfang möglich.

Im YSF-Netz:

- Ein Favorit ist ein **Reflektor mit einem Raum**. Vorbelegt ist der Reflektor
  YSF 26200 „DE-Deutschland“: **Platz 1 „Deutschland“ (Raum 63)** und
  **Platz 2 „Echo“ (Raum 99)**. Im Echo-Raum hört man sich nach dem Senden
  selbst – gut zum Testen.
- Hotliste, Blättern, Speichern und Löschen gehen wie bei DMR, die Plätze 1–4
  sind je Netz getrennt.
- **PTT** sendet in den Raum des gewählten Favoriten. Bei einem Raumwechsel
  schickt die Box einmal kurz ein Signal ohne Sprache, damit der Reflektor
  umschaltet.
- **Info kurz:** „Netz YSF. Reflektor 26200, Raum 63 Deutschland. Lautstärke 5.“
- **X kurz:** das Rufzeichen der sprechenden oder zuletzt gehörten Station.
- Die Nummerneingabe (X halten) gibt es nur im DMR-Netz.
- Klappt YSF nicht, sagt die Box den Grund und bleibt bei DMR. Reißt die
  Verbindung ab, geht sie selbst zurück zu DMR.
- Stationen, die im Vollraten-Modus (VW) senden, sind noch nicht zu hören.

## 6. Talkgroups: Hotliste, Favoriten, Nummerneingabe

Die Box kennt zwei Listen, je Netz getrennt:

- Die **Favoritenliste** – beliebig lang, feste Reihenfolge, gepflegt in der
  Web-Verwaltung.
- Die **Hotliste** – vier Plätze auf den Tasten 1 bis 4.

### Hotlist-Platz wählen

**Taste 1, 2, 3 oder 4 kurz.** Die Box sagt die Talkgroup an und verbindet.
Ist der Platz leer: „Platz 2 ist frei.“

### In den Favoriten blättern

**◀ oder ▶ kurz.** Die Box sagt den vorigen bzw. nächsten Favoriten an.
Blättern allein wählt noch nichts.

### Angesagten Favoriten wählen

**◀ oder ▶ doppelt.** Die Box verbindet den zuletzt angesagten Favoriten und
sagt „…, verbinde.“ bzw. „…, bereit.“

### Favoriten auf einen Hotlist-Platz legen

1. Mit ◀ / ▶ den gewünschten Favoriten ansagen lassen.
2. **Taste 1–4 lang drücken.** Quittungston und Ansage: „Auf Platz 2
   gespeichert: …“

### Beliebige Talkgroup per Nummer wählen (nur DMR)

1. **X drücken und halten.** Die Box sagt „Talkgroup eingeben.“
2. Solange X gehalten wird, sind die anderen Tasten Ziffern:
   - Platz 1, 2, 3, 4 = Ziffern **1, 2, 3, 4**
   - großer Kreis = **5**
   - ◀ = **6**, ▶ = **7**
   - − = **8**, + = **9**
   - Info = **0**

   Jede Ziffer wird angesagt, höchstens 7 Ziffern.
   **PTT löscht die letzte Ziffer** (es wird dabei nicht gesendet).
3. **X loslassen.**
   - Ist die Talkgroup schon ein Favorit, wird sie gewählt.
   - Ist sie neu, legt die Box sie mit dem Namen aus der BrandMeister-Liste
     hinten in den Favoriten an und verbindet.
   - Ohne Ziffer: „Eingabe abgebrochen.“

Beispiel Talkgroup 262: X halten, dann Platz 2 (Ziffer 2), ◀ (Ziffer 6),
Platz 2 (Ziffer 2) drücken, X loslassen.

### Favoriten löschen

1. Mit ◀ / ▶ den Favoriten ansagen lassen.
2. **X und Info zusammen drücken und halten.**
3. Die Box fragt: „Favorit … löschen? Zum Bestätigen beide Tasten
   3 Sekunden weiter halten.“
4. Weiter halten: „… gelöscht.“ und Vibration. Lag er auf einem
   Hotlist-Platz, wird der Platz frei. Vorher loslassen: Es passiert nichts.

## 7. Lautstärke, AGC, Stummschalten

- **+ kurz / − kurz:** lauter bzw. leiser. Die Box sagt die neue Stufe an
  (Vorgabe: Stufen 1 bis 10). Die Lautstärke bleibt nach einem Neustart
  erhalten.
- **+ und − zusammen:** AGC ein- oder ausschalten. Die AGC gleicht laute und
  leise Stationen an. Ansage „AGC eingeschaltet.“ mit einmal Vibration bzw.
  „AGC ausgeschaltet.“ mit zweimal Vibration. Die Einstellung wird
  gespeichert.
- **Großer Kreis kurz:** Empfang stumm schalten bzw. wieder an
  („Empfang stumm.“ / „Empfang wieder an.“). Ansagen bleiben hörbar.
  **Jede andere Taste hebt die Stummschaltung auf.**

## 8. Informationen abfragen

- **Info kurz – „Wo bin ich“:** Netz, Talkgroup, Lautstärke.
  Beispiel: „Netz DMR. Talkgroup 262, … Lautstärke 5.“
- **Info lang – voller Status:** Rufzeichen der Station (buchstabiert, z. B.
  „Rufzeichen Delta Lima 9, Alfa Foxtrot“), Version, WLAN-Name, IP-Adresse,
  Adresse der Web-Verwaltung.
- **Info doppelt:** letzte Ansage wiederholen.
- **Info dreimal kurz – Tastenhilfe:** Die Box liest alle Tasten und
  Tastengriffe vor: die vier Plätze, Blättern, Lauter/Leiser, Senden, Info, X,
  großer Kreis und die Griffe mit zwei Tasten (WLAN-Einrichtung, Neustart,
  Fernwartung, Favorit löschen, Sprachbefehl). **Jeder Tastendruck beendet die
  Hilfe** – dieser Druck löst sonst nichts aus, auch die PTT sendet dabei nicht.
  Weil Info jetzt auch dreimal kennt, kommt „Info doppelt“ einen kurzen Moment
  später.
- **X kurz – „Wer war das?“:** Wer gerade spricht („Es spricht …“) oder wer
  zuletzt zu hören war, mit Name, Ort und wie lange das her ist
  („Zuletzt gehört: …“). Das Rufzeichen wird auf Wunsch im
  Buchstabieralphabet angesagt (Delta Lima 4 …).
- **Großer Kreis dreimal kurz:** Adresse der Web-Verwaltung und IP-Adresse
  ansagen.

## 9. Die Web-Verwaltung

Adresse im Heimnetz: **http://carendmr-box.local:8080** (oder die IP-Adresse,
siehe Abschnitt 8). Die Seiten sind für Screenreader gebaut: Überschriften,
beschriftete Felder, Fehlermeldungen als Text am Feld, ohne Maus bedienbar.

Das Hauptmenü hat diese Seiten:

- **Übersicht** – Version, DMR-Station (Rufzeichen, DMR-ID, Server).
- **Monitor** – wer gerade spricht und wer zuletzt zu hören war.
- **DMR-Station** – Rufzeichen, DMR-ID, Hotspot-Passwort, Standort
  (Locator), Server; „Verbindung testen“.
- **Talkgroups** – Favoritenliste und Hotliste (Tasten 1–4) je Netz:
  hinzufügen, bearbeiten, sortieren, entfernen; Export als Datei und Import.
  Ab 0.2.1.353 mit „zu YSF wechseln“: Favoriten mit Reflektor und Raum
  (Auswahlliste mit Namen) und der Abschnitt „Räume von YSF 26200 übernehmen“
  zum Ankreuzen.
- **Audio** – Mikrofon und Lautsprecher wählen, Probeton,
  Empfangslautstärke, Mikrofon-Lautstärke (dB).
- **Bedienung** – Signalton vor und Doppelton nach dem Senden;
  Talkgroup-Ansage (Name und Nummer, nur Nummer, nur Name);
  Rufzeichen-Ansage (Buchstabieralphabet oder Kurzform);
  automatische Aktualisierung der Kontaktdaten; Anzahl der Lautstärke-Stufen
  (2–20, Standard 10); Ansagetempo; ab 0.2.1.353 das zweite Netz für
  X doppelt (YSF, FM-Funknetz oder keins).
- **FM-Funknetz** – Zugangsdaten für das FM-Funknetz.
- **Kontakte** – Kontaktdaten (Rufzeichen, Name, Ort) von RadioID laden.
- **Sprach-Codec** – Codec herunterladen und prüfen.
- **Einrichtung** – der Einrichtungs-Assistent (Abschnitt 3.3).
- **System** – Update, Verwaltungskennwort ändern, Sicherung,
  „Betrieb neu starten“, „Box neu starten“, „Box herunterfahren“.
- **Abmelden**.

Wann Änderungen wirken:

- **Sofort nach dem Speichern:** Talkgroups und Favoriten, Seite Bedienung
  (Signaltöne, Ansagen, Lautstärke-Stufen).
- **Erst nach „System → Betrieb neu starten“:** Audio, DMR-Station und
  Ansagetempo. „Betrieb neu starten“ startet nur die Box-Software neu, nicht
  den ganzen Raspberry Pi.

## 10. WLAN wechseln und Fernwartung

Zum Beispiel, wenn die Box an einen anderen Ort kommt:

1. **Info und großen Kreis zusammen drücken.**
2. Die Box sagt: „WLAN-Einrichtung. Ich öffne den Einrichtungs-Hotspot. Die
   Funkverbindung ist so lange unterbrochen. …“
3. Weiter wie in Abschnitt 3.2, Weg A.
4. **Abbrechen:** Info und großen Kreis noch einmal zusammen drücken. Die Box
   geht zurück ins bekannte WLAN.

Findet die Box nach dem Einschalten kein bekanntes WLAN, öffnet sie das
Einrichtungs-WLAN von selbst. Weg B (Datei auf der Speicherkarte) geht immer.

### Fernwartung (Hilfe aus der Ferne, ab 0.2.1.310)

Ein Betreuer kann die Box über das Internet prüfen und einstellen – aber nur,
wenn Sie es an der Box erlauben. Dazu muss die Box einmal für die Fernwartung
eingerichtet sein (Tailscale, `docs/box/software/CARENDMR_BOX_PI_EINRICHTUNG.md`, Abschnitt 12).

1. **Platz 4 und großen Kreis zusammen drücken und halten.** Die Box sagt:
   „Fernwartung. Zum Starten beide Tasten 3 Sekunden weiter halten.“
2. Weiter halten. Die Box sagt: „Fernwartung startet. Die Funkverbindung wird
   unterbrochen.“ und danach „Fernwartung bereit. Warte auf Verbindung.“
3. Verbindet sich der Betreuer, sagt die Box: „Fernwartung verbunden mit …“
   und nennt seinen Namen.
4. **Beenden:** Platz 4 und Kreis noch einmal 3 Sekunden halten. Die Box sagt
   „Fernwartung beendet. Die Box verbindet den Funk wieder.“

Während der Fernwartung ist der Funk aus: Senden, Talkgroup wählen, Netz
wechseln und WLAN-Einrichtung sagen „Fernwartung läuft“. Info, Lautstärke und
Herunterfahren gehen weiter. Verbindet sich nach 15 Minuten niemand, oder ruht
die Verbindung 30 Minuten, endet die Fernwartung von selbst. Auch nach einem
Neustart ist sie immer aus.

Der Betreuer braucht außerdem das Verwaltungskennwort. In der Web-Verwaltung
sieht er unter **Diagnose** Version, Laufzeit, Temperatur, Speicher, WLAN-Signal,
Funkzustand und die letzten Log-Zeilen; dort kann er die Fernwartung auch
beenden.

## 11. Update und Sicherung

### Update

Die Box bekommt nur **freigegebene** Versionen (Zweig `box-stabil`), nie
einen ungetesteten Entwicklungsstand.

**Per Sprache** (◀ und ▶ halten, sprechen, loslassen):

1. **„Prüfe Update“** (oder nur „Update“). Die Box sagt „Kein Update, Version …
   ist aktuell“ oder „Ein Update auf Version … ist verfügbar“, ggf. mit einem
   kurzen Satz, was neu ist.
2. Zum Installieren innerhalb von 5 Minuten noch einmal ◀ und ▶ halten und
   **„Ja“** sagen. „Nein“ oder nichts sagen: es wird nichts installiert.
3. „Das Update wird installiert. Bitte die Box nicht ausschalten.“ – danach
   „Update installiert. Die Box startet neu …“. Nach etwa einer Minute meldet
   sie sich mit „Box bereit“.

**Beim Einschalten** sieht die Box direkt nach „Box bereit“ selbst nach, noch
bevor der Empfang startet. Gibt es ein Update, sagt sie es an und verbindet
erst danach; bestätigt wird wie oben mit „Ja“ (auch noch während des
Empfangs). Ohne Update oder ohne Internet startet sie nach wenigen Sekunden
ganz normal.

**Im Browser:** Web-Verwaltung → **System** → „Nach Updates suchen“, dann
„Update installieren“.

Schlägt ein Update fehl, sagt die Box den Grund und arbeitet mit dem bisherigen
Stand weiter.

### Für den Betreuer: Version freigeben

Nach einem erfolgreichen Test am Pi (PowerShell):

```powershell
cd C:\ABDevelop\CarenDMR
.\.venv\Scripts\python.exe tools\box_freigeben.py 0.2.1.211
```

Das Skript nimmt den letzten Stand dieser Version aus `main`, zeigt den
Hinweissatz und fragt nach. Es geht nur vorwärts. Der Hinweissatz steht in
`box_update.json` (`{"version": "…", "hinweis": "…"}`) und wird nur angesagt,
wenn die Version passt.

**Neue Version vor der Freigabe am Pi testen** (per SSH): holt den neuesten
Stand von `main` und startet die Box-Software neu.

```bash
cd ~/CarenDMR
.venv/bin/python main.py --box-zweig main
```

Nach dem Test zurück auf den freigegebenen Stand (oder erst freigeben, dann
zurückstellen – dann bleibt die getestete Version):

```bash
cd ~/CarenDMR
.venv/bin/python main.py --box-zweig stabil
```

Solange die Box auf `main` steht, meldet „Prüfe Update“ nur, dass sie nicht auf
`box-stabil` steht.

**Einmalig** muss eine Box, die noch auf `main` steht, umgestellt werden (per
SSH, nachdem die Version freigegeben ist):

```bash
cd ~/CarenDMR
git fetch origin box-stabil && git checkout -B box-stabil --track origin/box-stabil
```

### Sicherung

Web-Verwaltung → **System** → „Einstellungen als Datei speichern“. Die Datei
enthält **keine Kennwörter**. Zum Zurückspielen unter „Sicherung“ die Datei
wählen (oder ihren Inhalt einfügen) und „Sicherung einspielen“.
Nach dem Einspielen die Kennwörter (BrandMeister-Hotspot-Kennwort, ggf.
FM-Funknetz) neu eintragen.

## 12. Sprachbefehle

Viele Funktionen gehen auch per Sprache – praktisch vor allem für Talkgroup-
Nummern und die Lautstärke.

1. **◀ und ▶ zusammen halten.** Ein kurzer Ton kommt, der Empfang wird leise.
2. Den Befehl sprechen, etwa eine Handbreit vom Mikrofon.
3. **Loslassen.** Die Box erkennt den Befehl und führt ihn mit der gewohnten
   Ansage aus.

Es wird dabei **nie gesendet**. Während Sie senden, geht keine Spracheingabe.
Die Aufnahme endet spätestens nach 6 Sekunden.

Die Befehle:

- **„Talk Group zwei sechs zwei“** – Talkgroup 262 wählen. Die Ziffern
  **einzeln** sprechen, null bis neun. „T G“ (Te Ge) oder „Gruppe“ statt
  „Talk Group“ geht auch, ebenso nur die Ziffern („zwei sechs zwei“, mindestens
  zwei Ziffern). Neue Talkgroups werden wie bei
  der Nummerneingabe als Favorit angelegt (nur im DMR-Netz).
- **„Papagei“** – Talkgroup 9990.
- **Name eines Favoriten**, z. B. „Deutschland“ – diesen Favoriten wählen.
  Ein Teil des Namens reicht („Wide“ für „World-wide“), wenn er nur zu einem
  Favoriten passt.
- **„Platz eins“ bis „Platz vier“** – Hotlist-Platz wählen.
- **„Lautstärke sieben“** – Lautstärke direkt auf Stufe 7 (eins bis zehn).
- **„Lauter“, „Leiser“** – eine Stufe.
- **„Wo bin ich“**, **„Status“**, **„Wer war das“**, **„Wiederholen“**.
- **„Stumm“**, **„Empfang an“**.
- **„Automatik an“**, **„Automatik aus“** – AGC; „Automatik“ allein schaltet um.
- **„Funknetz wechseln“** oder **„Umschalten“** – zwischen DMR und dem zweiten
  Netz (ab 0.2.1.353 YSF).
- **„Prüfe Update“** – nach einer neuen Version sehen; danach **„Ja“**
  (installieren) oder **„Nein“** (Abschnitt 11).
- **„Hilfe“** – die Box sagt die Befehle an.
- **„Abbrechen“** – nichts tun.

Nicht per Sprache, aus Sicherheitsgründen: Senden, Herunterfahren, Neustart,
Favorit löschen, WLAN-Einrichtung, Fernwartung.

Antworten der Box:

- **„Nicht verstanden.“** – noch einmal deutlich sprechen oder die Taste nehmen.
- **„Nichts gehört.“** – Tasten zu kurz gehalten oder zu leise gesprochen.
- **„Spracherkennung ist nicht eingerichtet …“** – das Sprachmodell fehlt;
  der Betreuer richtet es ein (`docs/box/software/CARENDMR_BOX_PI_EINRICHTUNG.md`,
  Abschnitt 11).

Tipps:

- „zwei“ statt „zwo“ sagen – „zwo“ am Ende einer Nummer wurde im Test
  manchmal nicht erkannt.
- Nach dem letzten Wort die Tasten ruhig noch einen Augenblick halten.

## 13. Was tun, wenn …

- **… die Box „Noch nicht verbunden.“ sagt?**
  Sie sagt den Grund gleich dazu:
  - „Die Box erreicht das Internet nicht“ – WLAN und Router prüfen (Info lang
    sagt WLAN und IP).
  - „Der BrandMeister-Server antwortet nicht“ – meist kurz warten; die Box
    versucht es selbst weiter.
  - „… hat die Anmeldung abgelehnt“ – Rufzeichen, DMR-ID und Hotspot-Kennwort
    in der Web-Verwaltung unter DMR-Station prüfen („Verbindung testen“).
  - „Die Station ist nicht vollständig eingerichtet“ – in der Web-Verwaltung
    unter DMR-Station eintragen.
  - „Die Verbindung wird gerade aufgebaut“ – ein paar Sekunden warten.
- **… die Box „Verbindung verloren“ sagt?**
  Nichts tun: Sie verbindet sich selbst neu (zuerst nach 5 Sekunden, dann in
  wachsenden Abständen bis jede Minute) und sagt „Wieder verbunden“. Fällt das
  Internet aus, merkt sie es nach etwa 30 Sekunden.
- **… nichts zu hören ist?**
  Ist der Empfang stumm? Eine beliebige Taste drücken, z. B. Info kurz.
  Lautstärke mit + erhöhen. Ist die richtige Talkgroup verbunden?
  Bleibt alles still: in der Web-Verwaltung unter Audio den Lautsprecher neu
  wählen, Probeton abspielen, dann „System → Betrieb neu starten“.
- **… die Gegenseite mich zu leise hört?**
  Papagei 9990 testen, dann unter Audio die „Mikrofon-Lautstärke (dB)“ in
  kleinen Schritten anheben. Etwa eine Handbreit Abstand zum Mikrofon.
- **… die Web-Adresse nicht aufgeht?**
  Großen Kreis dreimal kurz drücken und die angesagte IP-Adresse mit
  `:8080` am Ende eingeben, z. B. `http://192.168.178.42:8080`.
  Handy oder Computer muss im selben WLAN sein.
- **… ich das Verwaltungskennwort vergessen habe?**
  Das lässt sich nicht über die Tasten zurücksetzen. Hilfe beim Betreuer der
  Box holen (die Kennwortdatei `config/box_admin.local.json` muss auf der Box
  entfernt werden).
- **… die Box sich nach dem Herunterfahren nicht einschalten lässt?**
  Netzteil ziehen und wieder stecken (der große Kreis schaltet die Box derzeit
  nicht ein).
- **… die Box gar nicht spricht?**
  Etwa zwei Minuten nach dem Einstecken warten. Bleibt sie stumm, Strom ziehen
  und neu stecken. Hilft das nicht, Hilfe beim Betreuer holen; die Ursache
  steht im Protokoll der Box.

## 14. Kurzübersicht aller Tastengriffe

- PTT halten: senden
- 1–4 kurz: Hotlist-Platz wählen
- 1–4 lang: angesagten Favoriten auf diesen Platz speichern
- ◀ / ▶ kurz: in den Favoriten blättern
- ◀ / ▶ doppelt: angesagten Favoriten wählen
- + / − kurz: lauter / leiser
- + und − zusammen: AGC ein / aus
- Info kurz: Wo bin ich
- Info lang: voller Status
- Info doppelt: letzte Ansage wiederholen
- Info dreimal: Tastenhilfe (jeder Tastendruck beendet sie)
- X kurz: Wer war das?
- X doppelt: Netz wechseln DMR / YSF (bis 0.2.1.352: FM)
- X halten: Talkgroup-Nummer eingeben
- Großer Kreis kurz: Empfang stumm / an
- Großer Kreis 3 s: herunterfahren
- Großer Kreis dreimal: Web-Adresse ansagen
- Info und Kreis zusammen: WLAN-Einrichtung öffnen / abbrechen
- Platz 1 und Kreis zusammen 3 s halten: Neustart
- Platz 4 und Kreis zusammen 3 s halten: Fernwartung starten / beenden
- X und Info zusammen 3 s halten: angesagten Favoriten löschen
- ◀ und ▶ zusammen halten: Sprachbefehl sprechen, loslassen = ausführen

Ziffern bei der Nummerneingabe (X gehalten): Platz 1–4 = 1–4, Kreis = 5,
◀ = 6, ▶ = 7, − = 8, + = 9, Info = 0, PTT = letzte Ziffer löschen.
