# CarenFM im Box-Simulator – Kurzanleitung (Windows)

Textfassung. Dem ZIP `CarenDMR-Box-Simulator-<Version>.zip` liegt ab 0.2.1.373 die gestaltete Fassung
`CarenFM-Anleitung.pdf` bei (`docs/box/software/CarenFM-Simulator_Anleitung.pdf`, erzeugt mit
`packaging/make_carenfm_anleitung.py`). Inhaltliche Änderungen in beiden pflegen.
Der Simulator zeigt am Windows-PC, wie sich die CarenDMR-Box für blinde Nutzer bedienen
lässt. Er startet denselben Box-Code wie auf dem Raspberry Pi. Ersetzt sind nur die Tasten
(Bildschirm und PC-Tastatur) und der Ton (Lautsprecher und Mikrofon des PCs).

## 1. Auspacken und starten

1. ZIP in einen beliebigen Ordner entpacken, z. B. `C:\CarenFM`. Eine Installation ist nicht nötig,
   Python auch nicht.
2. Im Ordner `CarenDMR-Box-Simulator` die Datei **`CarenFM-Simulator starten.bat`** doppelklicken.
3. Windows meldet beim ersten Start „Der Computer wurde durch Windows geschützt“, weil das
   Programm nicht signiert ist. Dann auf „Weitere Informationen“ und „Trotzdem ausführen“
   klicken. Fragt die Windows-Firewall nach, genügt „Private Netzwerke“.

Der Simulator startet gleich im FM-Funknetz und braucht keinen DMR-Zugang. Alle Daten bleiben
im Unterordner `daten` neben dem Programm. Zum Entfernen löscht man einfach den Ordner.

## 2. Zugang zum FM-Funknetz eintragen

Beim ersten Start fehlt der Zugang. Die Box sagt dann an, dass die FM-Zugangsdatei nicht
nutzbar ist, und wartet.

1. Im Browser **http://localhost:8080** öffnen. Beim ersten Aufruf legt man ein
   Verwaltungskennwort fest (nur für diesen Simulator), danach meldet man sich damit an.
2. **„FM-Funknetz“** wählen und Rufzeichen und Key eintragen. Server (`fm-funknetz.de`), Port
   und Start-Talkgroup (20) sind vorbelegt, die Software-Kennung ist `CarenFM`.
3. Mit **„Verbindung testen“** prüfen und dann **„Speichern“**.
4. Im Simulator **X doppelt** drücken (zweimal kurz X). Die Box wechselt ins FM-Funknetz und
   sagt „Netz FM-Funknetz, Talkgroup 20. Nur Empfang.“ an. Ab dem nächsten Start geht sie gleich
   dorthin.

## 3. Bedienung

| Box-Taste | PC-Taste | Wirkung |
|---|---|---|
| Platz 1–4 | 1–4 | Talkgroup auf dem Platz wählen (FM: 1 = TG 20 Test) |
| ◀ ▶ | ← → | Talkgroup blättern |
| + − | + − oder ↑ ↓ | Lautstärke |
| Info | I | Ansage: Netz, Talkgroup, Verbindung |
| PTT | Leertaste (halten) | Senden, nur solange gedrückt |
| großer Kreis | K oder Enter | kurz, lang (3 s) oder doppelt drücken |

Kurz, lang und doppelt ergeben sich wie an der Box aus der echten Drückzeit. Für
Tastenkombinationen hält man mehrere PC-Tasten gleichzeitig oder rastet eine Box-Taste mit
Rechtsklick ein. Jede Ansage steht rechts im Protokoll auch als Text.

**X doppelt** wechselt an der Box zwischen DMR und FM. Ohne DMR-Zugang gibt es hier kein
DMR. Wer versehentlich gewechselt hat, kommt mit X doppelt wieder ins FM-Netz zurück.

## 4. Was im FM-Funknetz passiert

- **Diese Version empfängt im FM-Funknetz nur.** Gesendet wird ausschließlich gegen einen
  Reflektor im eigenen Heimnetz (private Adresse oder `*.local`). Gegen fm-funknetz.de bleibt PTT
  gesperrt, und die Box sagt den Grund an. Senden ins Funknetz wird erst nach der Freigabe durch
  den Netzbetreiber eingeschaltet.
- Senden gibt es nur mit PTT. VOX und Selbstauftasten gibt es nicht. Ein Durchgang dauert
  höchstens 120 Sekunden, und der Pegel liegt standardmäßig 6 dB unter der Mikrofon-Verstärkung.
- Gemeldet wird `CarenFM` mit Versionsnummer, Knotenart `hotspot` und Protokoll 2.0.

## 5. Quellcode

Der Code ist offen (GPLv3): https://github.com/AxBa1964/CarenDMR

- FM-Verbindung: `carendmr/svxreflector/` (Anmeldung, Opus-Ton, Senden in `transmit.py`)
- FM-Betrieb der Box: `carendmr/box/fm_operation.py`
- Simulator: `carendmr/box/simulator/`, Hardware-Schicht `carendmr/box/hardware.py`

Rückmeldungen bitte an DK7EE.
