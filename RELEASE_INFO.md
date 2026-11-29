# CarenDMR 0.2.1.131

Behoben: Beim Herunterfahren (großer Kreis lang) war die Ansage „Die Box wird
heruntergefahren" nicht zu hören, weil der Pi sofort ausging. Die Ansage wird
jetzt zu Ende gesprochen, bevor heruntergefahren wird.

Testen: auf dem Pi `git pull` (bzw. Dienst neu starten), großen Kreis 3 s halten –
die Ansage kommt, dann fährt der Pi herunter.
