# CarenDMR-Box – Spracherkennung (Stand 04.12.2026, umgesetzt in 0.2.1.208)

> **Umgesetzt in 0.2.1.208.** Bedienung: Handbuch Abschnitt 12, Einrichtung am
> Pi: `docs/box/software/CARENDMR_BOX_PI_EINRICHTUNG.md` Abschnitt 11. Abschnitt 7 unten:
> Messergebnisse und Abweichungen vom ersten Entwurf.

Frage: Inwieweit lässt sich eine Spracherkennung in die Box einbauen, damit
Caren Befehle sprechen kann statt Tastengriffe zu merken?

Kurzantwort: **Machbar, als Ergänzung zu den Tasten, nicht als Ersatz.**
Am besten passt eine Offline-Erkennung mit **festem, kleinem Wortschatz**
(Vosk, kleines deutsches Modell), ausgelöst per Tastengriff. Ein Weckwort
(„Hey Box“) und freie Sprache sind auf dem Pi 4B mit 1 GB RAM nicht sinnvoll.

Offene Messungen am Pi stehen in Abschnitt 7.

## 1. Was die Spracherkennung leisten soll

Befehle, die heute Tastengriffe oder Kombinationen brauchen:

| Gesprochen (Beispiel) | Wirkung (vorhandene Aktion) |
|---|---|
| „Talkgroup zwei sechs zwei“ / „Talkgroup zweihundertzweiundsechzig“ | Nummerneingabe → `tg_entry_finish("262")` |
| „Deutschland“, „Papagei“, … (Namen aus der Favoritenliste) | Favorit wählen |
| „Platz drei“ | `select_hotlist(3)` |
| „lauter“, „leiser“, „Lautstärke fünf“ | `volume_step` bzw. Stufe setzen |
| „Wo bin ich“, „Status“ | `where_am_i`, `full_status` |
| „Wer war das“ | `who_was_that` |
| „Stumm“, „Empfang an“ | `toggle_receive_mute` |
| „AGC an / aus“ | `toggle_agc` |
| „Wiederholen“ | `repeat_last` |
| „Netz wechseln“ | `switch_network` |

Gefährliche Befehle (Herunterfahren, Neustart, Favorit löschen, WLAN-Einrichtung)
**bleiben bei den Tasten** mit ihrer 3-Sekunden-Bestätigung. Senden (PTT) wird
**nie** per Sprache ausgelöst.

Vorteil: Die Erkennung ruft genau die Aktionen auf, die die Tasten schon
nutzen (`carendmr/box/keypad/actions.py`, `BoxKeypadActions`). Es entsteht
keine zweite Bedienlogik, und jede Aktion sagt ihr Ergebnis an wie bisher.

## 2. Auslösen: Tastengriff statt Weckwort

- **Vorschlag: ◀ und ▶ zusammen halten = „Befehl sprechen“** (diese Kombination
  ist noch frei; belegt sind + −, Info ◯, Platz 1 ◯, X Info). Kurzer Ton beim
  Drücken, sprechen, loslassen; dann erkennt die Box und sagt das Ergebnis an.
  Mit Caren abstimmen.
- Kein Dauerlauschen: spart Rechenzeit, nichts wird versehentlich ausgelöst
  (Funkgespräche aus dem Lautsprecher klingen wie Befehle), und es wird nichts
  aufgenommen, wenn die Taste nicht gedrückt ist.
- Ein Weckwort bräuchte ein eigenes Modell, das ständig mitläuft, und ein für
  Deutsch trainiertes Wort. Das lohnt erst, wenn der Tastengriff sich nicht
  bewährt.

## 3. Technik-Optionen

| Option | Bewertung |
|---|---|
| **Vosk, `vosk-model-small-de-0.15`** | **Empfohlen.** Offline, Lizenz Apache 2.0, Modell 45 MB. Laut Hersteller „Lightweight wideband model for Android and RPi“; kleine Modelle brauchen „about 300Mb of memory in runtime“; pip-Pakete u. a. für „Raspbian on Raspberry Pi 3/4“ und „Linux on arm64“. Kleine Modelle erlauben einen veränderbaren Wortschatz – damit lassen sich die Favoritennamen zur Laufzeit einspeisen. |
| Vosk, große deutsche Modelle (1,9–4,4 GB) | Zu groß für 1 GB RAM. |
| Whisper (whisper.cpp, tiny/base) | Erkennt freie Sprache gut, ist aber für kurze Befehle überdimensioniert und auf dem Pi 4 langsamer; kein fester Wortschatz. Nur als Vergleich messen. |
| Cloud-Dienste | Nein: Sprachdaten verlassen das Haus, Zugangsschlüssel nötig, Ausfall bei schlechtem Internet. Passt nicht zum Offline-Prinzip der Box. |

Quellen: alphacephei.com/vosk/models, /vosk/install (abgerufen 04.12.2026).
Noch zu prüfen: die genaue Python-Schnittstelle für den festen Wortschatz
(Beispiel „fixed small vocabulary“ im Ordner `python/example` von vosk-api)
und welche Python-Version das ARM64-Paket für Raspberry Pi OS unterstützt.

## 4. Einbau in die Box (Skizze)

- Neues Paket `carendmr/box/voice/`, Qt-frei:
  - `CommandRecognizer` (Schnittstelle) mit `VoskRecognizer` und
    `FakeRecognizer` für Tests.
  - `grammar.py`: Wortschatz aus festen Befehlen, Zahlwörtern und den
    Favoritennamen beider Netze; wird neu gebaut, wenn sich die Favoriten
    ändern.
  - `parser.py`: erkannten Text auf eine Aktion abbilden („zwei sechs zwei“
    und „zweihundertzweiundsechzig“ → 262). Rein textbasiert, voll testbar.
- Mikrofon: dieselbe I2S-Aufnahme wie beim Senden. Während der Befehlsaufnahme
  wird der Empfang kurz stumm geschaltet (sonst hört das Mikrofon den
  Lautsprecher mit), es wird **nicht** gesendet.
- Unsichere Erkennung: Die Box fragt nicht lange nach, sondern sagt
  „Nicht verstanden.“ – Caren kann sofort neu sprechen oder die Taste nehmen.
- Ein/Aus in der Web-Verwaltung (Seite Bedienung); Modell wird wie Piper bei
  der Einrichtung geladen, nicht ins Repository gelegt.
- Läuft das Modell nicht (fehlt, zu wenig Speicher), bleibt alles wie heute;
  der Griff sagt „Spracherkennung ist nicht eingerichtet.“

## 5. Risiken und offene Fragen

- **Arbeitsspeicher:** Pi 4B mit 1 GB. Box-Programm, Codec-Emulation, Piper
  und ca. 300 MB für Vosk müssen gemeinsam passen. Am Pi messen
  (`free -m` während Empfang + Ansage + Erkennung). Notfalls Modell nur bei
  Bedarf laden oder Piper-Modell `low`.
- **Antwortzeit:** Ziel unter 1 s nach dem Loslassen. Am Pi messen.
- **Erkennungsqualität** mit dem INMP441 und Carens Stimme: Test mit 20
  Befehlen, Trefferquote notieren. Fester Wortschatz hilft stark.
- **Ähnlich klingende Favoritennamen** (z. B. „Bayern“ / „Bayern Süd“):
  bei Mehrdeutigkeit lieber nachfragen oder Nummer verwenden.
- **Rufzeichen** per Sprache (Buchstabieralphabet) wäre möglich, wird aber
  vorerst nicht gebraucht.

## 6. Schrittplan (Vorschlag)

1. Messung am Pi: Vosk installieren, kleines Modell, 10 Testbefehle per
   Kommandozeile (`--voice-test`), Speicher und Zeit messen. Erst danach
   entscheiden.
2. Parser + Wortschatz + Tests (ohne Hardware).
3. Tastengriff, Aufnahme, Empfang stumm, Anbindung an `BoxKeypadActions`.
4. Web-Verwaltung: Ein/Aus, Modell herunterladen, Testseite.
5. Test mit Caren, Trefferquote und Wortschatz nachschärfen.

## 7. Umsetzung 0.2.1.208 und Messung

Code: `carendmr/box/voice/` (`numbers.py` Zahlwörter, `commands.py` Text →
Befehl und Wortschatz, `recognizer.py` Vosk, `service.py` Ablauf, `cli.py`
Testbefehl `--box-voice-test`). Tastengriff: `GestureRecognizer` meldet für
◀ + ▶ `COMBO` beim Drücken und `COMBO_END` beim Loslassen; die Aktionen
`voice_start`/`voice_stop` in `BoxKeypadActions` rufen dieselben Funktionen
wie die Tasten. Mikrofon: `BoxOperation.record_microphone` (16 kHz mono, wie
beim Senden, ohne zu senden); der Empfang wird währenddessen gedämpft.

Probelauf in der Cloud (x86_64, kein Pi) mit dem echten Modell
`vosk-model-small-de-0.15` und 29 von espeak-ng gesprochenen Befehlen:

| Variante | Ergebnis |
|---|---|
| ohne festen Wortschatz | fast nichts brauchbar („Wo bin ich“ → „in ich“) |
| fester Wortschatz, Einzelwörter | 16 von 22 richtig |
| **fester Wortschatz, Phrasen (umgesetzt)** | **28 von 29 richtig**, 0,02–0,08 s je Befehl, Modell lädt in 0,5 s |

Erkenntnisse daraus (im Code umgesetzt):

- Vosk liefert auch Teile einer Phrase einzeln: Mit „netz wechseln“ im
  Wortschatz wurde „sechs“ als „netz“ erkannt. Netzwechsel heißt deshalb
  „Funknetz wechseln“ bzw. „umschalten“.
- „talkgroup“ kennt das Modell nicht, „talk group“ schon.
- „ein/eine“ im Wortschatz machte aus „zwei sechs zwei“ „eine zwei“ – nur
  Einzelziffern (plus „zwo“, „zehn“) im Wortschatz.
- Offen: „zwo“ am Ende einer Nummer ging verloren (espeak-Aussprache?);
  mit echter Stimme am Pi prüfen.

Noch am Pi zu messen: Ladezeit und Erkennungszeit auf dem Pi 4B, Speicher
(`free -m`) im Betrieb, Trefferquote mit Carens Stimme und dem INMP441.
Installation: Vosk hängt beim Import von `srt` ab; in der venv ließ es sich
normal installieren.

## 8. Erster Test am Pi und Nachbesserung (0.2.1.209)

Pi 4B, `--box-voice-test`, gesprochen jeweils „Talk Group neun neun neun null“
bzw. „TG 9990“: Modell lädt in **1,9 s**, Erkennung **ca. 0,4 s**.

| Erkannt | Ursache | Abhilfe 0.2.1.209 |
|---|---|---|
| „… null **eins**“ (2×) | Geräusch nach dem Sprechen | leises Ende abschneiden, echte Stille anfügen, unsichere Wörter am Ende verwerfen (`min_sicherheit` 0,45) |
| „**to uk** neun neun neun null“ (2×) | Kurzwörter aus einem Favoritennamen verdrängen „talk group“ | Namenswörter unter 3 Buchstaben nicht im Wortschatz; Ziffernfolge zählt auch ohne Befehlswort |
| „**war wide** eins“ („TG 9990“) | „TG“ fehlte im Wortschatz | Phrase „t g“ (am Modell geprüft: „te ge“ wird zu „zehn ge“) |

In der Cloud am echten Modell zusätzlich gefunden und behoben:

- „wide“ (aus „World-wide“) wurde sicher (1,0) statt „zwei“ erkannt. Enthält
  das Ergebnis eine Zahl, erkennt die Box dieselbe Aufnahme ein zweites Mal
  **ohne** Favoritennamen und nimmt dann diesen Zahlenbefehl (am Pi ca. 0,4 s
  mehr, nur bei Zahlen).
- Ohne Stille nach dem letzten Wort ging es verloren; mit 0,6 s Stille nicht.
- Ein richtiges „sieben“ hatte nur 0,59–0,67 Sicherheit – daher Schwelle 0,45
  statt 0,6.

Probelauf danach (30 Testsätze, mit und ohne Geräusch am Ende): 29 richtig,
offen nur „zwo“ am Ende (espeak-Stimme; mit echter Stimme prüfen).

## 9. Leere Erkennung nach 0.2.1.209 (behoben in 0.2.1.210)

Am Pi lieferte 0.2.1.209 nur noch leeren Text („“), Erkennung 0,2 statt 0,4 s.
Nachgestellt: Ein Knackser beim Öffnen des Mikrofons war das lauteste Stück der
Aufnahme; das neue Kürzen des leisen Endes richtete sich danach und ließ von 4 s
nur 0,29 s übrig. Abhilfe: Knackser in den ersten 0,1 s stumm (nur wenn deutlich
lauter als der Rest – pauschal stumm machte „leiser“ zu „eins“), Maßstab für
Kürzen und Anheben ist die typische Lautstärke (90-%- bzw. 99,9-%-Wert), die
ersten 0,3 s zählen beim Kürzen nicht mit. Probelauf: 29 von 30 wie vorher,
Knackser am Anfang, in der Mitte und am Ende ohne Einfluss.

Ob am Pi wirklich ein Knackser die Ursache war, ist nicht bewiesen – dafür zeigt
`--box-voice-test` jetzt den Befund je Aufnahme und speichert sie als WAV.
