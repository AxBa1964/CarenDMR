# CarenDMR 0.2.1.141

Sprach-Ansagen stottern beim Umschalten nicht mehr: Ansagen/Töne werden mit
größerem Ausgabepuffer abgespielt (latency=high). Empfang unverändert.

Wichtig: Beim dmix in /etc/asound.conf KEINE großen Puffer setzen – buffer_size
8192 ließ den Empfang roboterhaft/langsam klingen. Die einfache asound.conf aus
docs/CARENDMR_BOX_PI_EINRICHTUNG.md Abschnitt 8.4 verwenden.
