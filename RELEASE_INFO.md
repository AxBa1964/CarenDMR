# CarenDMR 0.2.1.142

Verbindungs-Timeout von 12 auf 20 s verlängert: Auf belegten/langsamen Talkgroups
(z. B. TG91) oder direkt nach schnellem Umschalten kam der Aufbau manchmal knapp
nach 12 s - die Box meldete faelschlich "noch nicht verbunden". Bei Timeout wird
jetzt der Zustand (CONNECTING/ERROR) mitgeloggt.
