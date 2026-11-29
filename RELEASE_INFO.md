# CarenDMR 0.2.1.143

Box: Empfang und Ansagen laufen jetzt durch EINEN Audio-Ausgang (wie bei der
stabilen PC-Version). Vorher öffnete die Box zwei konkurrierende Stroeme auf der
einen USB-Karte (Dauer-Empfang plus je Ansage ein eigener sd.play-Strom); ueber
ALSA-dmix fuehrte das unter Last zu verzerrtem/zeitlupigem Empfang oder
stotternden Ansagen, die ein Neustart kurz behob. Der neue BoxMixerOutput mischt
Empfang und Ansage/Ton selbst in einen Strom - dmix wird ueberfluessig. Kein
CPU-Problem (mit top bestaetigt). Der PC-Pfad bleibt unveraendert.
