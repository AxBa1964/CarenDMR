# YSF/C4FM in CarenDMR

Stand 0.2.1.270: an einem **YSF-Reflektor anmelden und empfangen**, Sprache im
**DN-Modus** (V/D-Modus 2, AMBE+2) wird abgespielt. Es wird **nichts gesendet**.
Entscheidung „zuerst YSF, danach M17“: Nutzer 06.12.2026 (`docs/kern/NOTIZEN.md`).

## Technik

- Code: `carendmr/ysf/` (Qt-frei) – `fec.py` (Golay, CRC, Faltungscode/Viterbi),
  `protocol.py` (Pakete, FICH, DN-Sprache), `client.py` (UDP), `config.py`,
  `listen.py` (Konsolen-Empfang).
- Netz: UDP, Vorgabe-Port 42000. Anmeldung mit `YSFP` + Rufzeichen (dreimal), danach
  alle 5 s; der Reflektor antwortet mit `YSFP`. Nach 120 s Stille gilt die Verbindung
  als verloren. Abmelden mit dreimal `YSFU`. Kein Key, nur das Rufzeichen.
- Sprache: Je Rahmen 5 × 49 Bit AMBE+2. CarenDMR setzt sie in das 72-Bit-Format von
  DMR um (Golay + Verwürfelung) und dekodiert mit **derselben MD380-Bridge** wie bei
  BrandMeister – kein neuer Codec. Die drei Wiederholungen je Bit werden per
  Mehrheitsentscheid ausgewertet.
- **V/D-Modus 1** (ab 0.2.1.296): je Teilrahmen 9 Byte Datenkanal, dann 9 Byte Sprache
  schon im 72-Bit-DMR-Format (MMDVMHost `processVDMode1Audio` → `regenerateYSFDN` mit den
  DMR-Tabellen) – geht ohne Umrechnung in denselben Decoder. Datenkanal FN 0 = Ziel + Absender
  (wie CSD1 im Kopf). **Pi-Test 07.12.2026 (13:46–13:52): bestanden** – DL8BAG über DB0DBN, Ton sauber;
  154 Sprachrahmen, davon 101 V/D 1, keine FICH-, Dekodier- oder verschleierten Fehler.
- **VW** (Vollrate, IMBE) wird erkannt und einmal angesagt, aber noch nicht abgespielt. Viele Reflektoren mit Brücke zu DMR/WIRES-X senden DN.
- Quellen (GPLv2+, in Python neu umgesetzt): G4KLX YSFClients (`YSFNetwork.cpp`,
  `YSFFICH.cpp`, `YSFConvolution.cpp`, `Golay24128.cpp`, `CRC.cpp`) und MMDVM_CM
  `YSF2DMR/ModeConv.cpp`. Details: `docs/kern/UPSTREAM_PROVENANCE.md`.
- Geprüft gegen Upstream-Werte (Stille-Rahmen YSF ↔ DMR, Golay- und PRNG-Tabellen).
  **Noch nicht gegen einen echten Reflektor getestet.**

## Einrichten

```powershell
cd C:\ABDevelop\CarenDMR
Copy-Item config\ysf.example.json config\ysf.local.json
notepad config\ysf.local.json
```

- `callsign`: eigenes Rufzeichen ohne Zusatz (z. B. `DK7EE`, höchstens 10 Zeichen).
- `host` und `port`: Adresse des YSF-Reflektors (aus der Reflektorliste, z. B.
  im Dashboard des Reflektors). CarenDMR gibt keinen Reflektor vor.
- `reflector_name`: nur für die Ansage (frei, darf leer bleiben).
- `options` (ab 0.2.1.289): DG-IDs für **Multi-Stream-Reflektoren** (pYSFReflector), z. B. `"63"`
  oder `"63;37"` – erste = Heimat-DG-ID, weitere = mithören. Leer lassen bei klassischen Reflektoren.
  CarenDMR sendet sie nach jeder Abfrage als `YSFO` (wie YSFGateway).
- Ton: wie bei DMR auf dem gewählten Gerät (`config/audio.local.json`), sonst Standardgerät (0.2.1.289).
- **Pi-Test 07.12.2026 (0.2.1.289): Empfang mit Ton geht** – YSF 26200 mit `"options": "63;76;79"`, DG5NFY
  auf DG-ID 76 gehört. Erfahrungen dabei:
  - Ohne `options` setzt ein Multi-Stream-/YCS-Server einen in seine Vorgabe-Gruppe (YCS262 = 26201: DG-ID 62,
    im Dashboard „Repeater Online“ gesehen). Man hört **nur die eingetragenen DG-IDs** – Aktivität in anderen
    Gruppen (dort z. B. 79 DL-Nordwest) kommt nicht an.
  - Die Konsole und DigiFunk können nicht gleichzeitig laufen: DigiFunk belegt die Soundkarte, die Konsole
    meldet dann „Wiedergabegerät konnte nicht geöffnet werden“.
  - Dashboards: 26200 https://ysf-deutschland.de (Last Heard, Repeater/Hotspots), 26201
    https://ycs262.xreflector.net (REPEATER, ACTIVITY, DG-ID-LIST).

Beispiel **YSF 26200 „DE-Deutschland“** (ysf-deutschland.de, Multi-Stream). Adresse laut Pi-Star
`YSF_Hosts.txt` vom 07.12.2026: `85.215.138.68`, Port `42000`. DG-IDs laut `ysf-deutschland.de/dgid.php`
(Stand 07.12.2026), z. B. 63 Deutschland (Vorgabe), 37 Nordsee, 76 Hessen-RLP, 99 Echo:

```json
{
  "callsign": "DK7EE",
  "host": "85.215.138.68",
  "port": 42000,
  "reflector_name": "DE-Deutschland",
  "options": "63"
}
```
- Die Datei ist gitignored.

## Empfangen

```powershell
cd C:\ABDevelop\CarenDMR
.\.venv\Scripts\python.exe main.py --ysf-listen
```

- Begrenzte Dauer: `--duration 300` (1–3600 s). Ende sonst mit Strg+C.
- Ab 0.2.1.292 mit Uhrzeit und Raum: „11:57:36  DC6LP spricht (DG-ID 79, über DB0OFL).“ – die DG-ID kommt aus
  dem Rahmenkopf (FICH). Am Ende: Durchgänge je DG-ID.
- Ausgabe: „Verbunden mit …“, „DL1XYZ spricht.“, „DL1XYZ fertig nach 4,2 Sekunden.“,
  am Ende eine Zusammenfassung (DN-Rahmen, FICH-Fehler, VW-Rahmen).
- Voraussetzung: Sprach-Codec eingerichtet (wie für DMR).

## DigiFunk (ab 0.2.1.290)

- YSF ist das zweite Netz: Taste **„Netz“** wechselt DMR ↔ YSF. Kanal = Reflektornummer
  (Ziffernfeld „TG …“ nimmt sie auch), Favoriten für YSF getrennt von DMR.
- Reflektorliste: Pi-Star `YSF_Hosts.txt`, automatisch alle 7 Tage (`config/ysf_hosts.local.txt`).
- Rufzeichen aus `ysf.local.json`, sonst das der Station – `ysf.local.json` ist also nur für DG-IDs
  oder einen Reflektor außerhalb der Liste nötig.
- Senden (ab 0.2.1.291): PTT sendet im DN-Modus an den verbundenen Reflektor – Mikrofon und
  MD380-Encoder wie bei DMR, Rahmen wie MMDVM_CM DMR2YSF (`carendmr/ysf/transmit.py`). DG-ID im
  Rahmenkopf = erste DG-ID aus `options`, sonst 0. Die Konsole `--ysf-listen` sendet weiterhin nichts.
- Spektrum (ab 0.2.1.294): im YSF-Netz ein Balken je Raum (DG-ID) – eigene Räume aus `options` und Räume mit
  Betrieb in den letzten 15 Minuten; grün = spricht gerade, gelb = kürzlich, grau = ruhig. Daten aus dem
  Dashboard von 26200 (`api/data.php?view=dashboard`, öffentlich beschrieben in `docs/API.md` auf dem Server,
  pYSFReflector3 + Dashboard von DC9VQ, GPLv3), Abruf nur bei sichtbarem Spektrum und Verbindung mit 26200,
  alle 30 s, Kennung „CarenDMR/<Version>“, bei Fehlern seltener (bis 5 Min.). Andere Reflektoren: ein Balken
  für den Reflektor. Raum antippen wechselt vorübergehend dorthin (0.2.1.303, „zurück“ führt zurück);
  ein Reflektor-Balken sagt nur den Stand an.
- Logbuch, Aufnahme und Mitschnitte noch nur für DMR.

## Prüfschritt DG-ID – Ergebnis (Pi, 07.12.2026)

- Weitergeleitete Rahmen tragen im FICH immer **DG-ID 0** (16 Durchgänge, 0×16) – der Raum ist so nicht zu
  erkennen.
- Es kommt **ein Gespräch gleichzeitig** an: DM2VL auf 76 (12:32:09) kam nicht, während auf 79 Betrieb war.
- pYSFReflector3 (Quelltext IU5JAE): mit `prefix=1` schreibt der Reflektor den Raum vor das Rufzeichen in die
  Funkdaten („79/DC6LP“, Kopf CSD1 und Sprachrahmen FN 1); ob 26200 das nutzt, ist offen.
- **Prüfschritt 2 (ab 0.2.1.295):** `--ysf-listen` liest den Absender aus den Funkdaten (Kopf, sonst
  Sprachrahmen FN 1) und sagt einmal je Durchgang „DC6LP: Funkdaten „79/DC6LP“ – Raum 79.“ bzw. „– ohne Raum.“;
  Zusammenfassung: „Raum aus Funkdaten“, „Funkdaten ohne Raum“, „Funkdaten unlesbar“.
  **Pi-Test 07.12.2026 (13:38–13:45): bestanden** – 9 von 9 Durchgängen mit Raum („76/DJ9FBA“, „79/ON4LFE“),
  auch über BM2622 und XLX421; Räume 76 und 79 kamen beide an (nacheinander). FICH-DG-ID: 0×6, 79×3 (nur
  DL8BAG über DB0DBN schickt sie mit) – unzuverlässig, die Funkdaten sind der Weg. 26200 hat also `prefix=1`.
- Das YSF-Protokoll kennt keine Raumliste (Statusabfrage `YSFS`: Nummer, Name, Beschreibung, Zahl aller
  Verbundenen). Raumlisten nur über die Dashboards: 26200 `api/data.php` (`reflector.pdgid_list`, `rooms`),
  YCS262 Seite `roomlist.html` (Nummer, Name, Sprache).

## Nächste Schritte

Box: seit 0.2.1.353 eingebaut (X doppelt DMR ↔ YSF, `carendmr/box/ysf_operation.py`, Favoriten `box/ysf_favorites.py`). VW-Empfang (IMBE) zurückgestellt (Axel 12.12.: erst, wenn VW im Betrieb auftaucht). YSF Direct zu BrandMeister gestrichen (Axel 12.12.: wird nicht vermisst, macht es nur komplizierter; bei Bedarf neu aufnehmen). Offene Punkte: `docs/offene-punkte.md`, Abschnitt „5. YSF/C4FM“.
