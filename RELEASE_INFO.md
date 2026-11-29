# CarenDMR 0.2.1.154

Box: Die WLAN-Datei auf der Boot-Partition verbindet nicht mehr neu, wenn die Box
schon mit genau diesem Netz verbunden ist – sie entfernt dann nur die Datei und
meldet „Schon mit WLAN … verbunden". Das verhindert den kurzen Verbindungs-Reset
(der beim Testen die SSH-Sitzung kappen konnte). Auf einer frischen Karte oder
ohne Netz verbindet sie wie gewohnt.
