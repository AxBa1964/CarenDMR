"""DigiFunk – Funkgerät für Sehende auf dem Raspberry Pi 5.

Konzept: docs/digifunk/DIGIFUNK_KONZEPT.md. Start: ``python main.py --digifunk``.

Aufbau (Qt-frei bis auf ``window.py``):
- ``actions``   – Funktionskatalog (was eine Taste auslösen kann), Texte de/en
- ``bindings``  – frei belegbare Tasten, Datei ``config/digifunk_tasten.local.json``
- ``settings``  – Sprache, letzter Kanal, Vollbild
- ``i18n``      – Oberflächentexte Deutsch/Englisch
- ``radio``     – Funkbedienung über austauschbare Netz-Bausteine (zuerst DMR)
- ``window``    – Qt-Hauptansicht 1024×600 für Touch und Tastatur

Box-Code (``carendmr/box/``) wird nur importiert, nie geändert.
"""
