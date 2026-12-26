"""Hardware-Schicht des Box-Tastenbetriebs (0.2.1.363).

``run_box_keypad`` bekommt optional ein ``BoxHardware``. Ohne Angabe (der Normalfall
auf dem Pi) gilt ``PI_HARDWARE``: Jedes Feld ist dann ``None`` bzw. ``True`` und der
Runner nimmt genau die bisherigen Pi-Bausteine (GPIO-Tasten, Vibration über GPIO,
HDMI-Statusanzeige, WLAN-Einrichtung, Fernwartung, systemctl, Selbst-Update).

Der PC-Simulator (``carendmr/box/simulator``) ersetzt nur diese Bausteine; die
Bedienlogik (Gesten, Aktionen, Ansagen, Funkkern, Mischer) bleibt derselbe Code.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class BoxHardware:
    """Austauschbare Hardware-Bausteine. ``None`` heißt: Pi-Vorgabe verwenden."""

    # Tastenquelle: ``factory(gpio_map, feed) -> Objekt mit .errors und .close()``.
    button_source: Callable[[dict[str, int], Callable[[str, bool, float], None]], Any] | None = None
    # Vibration: ``factory(gpio_pin) -> (pulse, close)``.
    vibration: Callable[[int], tuple[Callable[[], None], Callable[[], None]]] | None = None
    # Stimme: ``factory(tts_config, player, say) -> Voice``.
    voice: Callable[[Any, Callable, Callable[[str], None]], Any] | None = None
    # Statusanzeige: wie ``start_status_display(project_root, actions, controller)``.
    status_display: Callable[[Path, Any, Any], Callable[[str], None]] | None = None
    # Herunterfahren: ``None`` = Pi (systemctl bzw. verwalteter Modus).
    shutdown: Callable[[], None] | None = None
    # Pi-Funktionen, die es nur auf der echten Box gibt.
    network_setup: bool = True        # WLAN-Datei, Onboarding, Hotspot (Info + Kreis)
    reboot: bool = True               # Platz 1 + Kreis halten
    remote_maintenance: bool = True   # Tailscale (Platz 4 + Kreis)
    self_update: bool = True          # Update-Angebot per Sprache („Ja“)
    # Zweites Netz fest vorgeben (``"fm"``, ``"ysf"``, ``"aus"``); ``None`` = Einstellung.
    second_network: str | None = None
    # Andere FM-Zugangsdatei (z. B. Testreflektor); ``None`` = fm_funknetz.local.json.
    fm_config_path: Path | None = None
    # FM-Senden erlauben – nur gegen einen Reflektor im Heimnetz (Simulator, 0.2.1.363).
    # Auf dem Pi aus: FM bleibt dort nur Empfang, bis CarenFM freigegeben ist.
    fm_transmit: bool = False
    # Gleich im zweiten Netz starten, ohne DMR-Station (Simulator --nur-fm).
    start_in_second_network: bool = False
    # Von außen beenden (Fenster geschlossen); ``None`` = nur Strg+C/Aus-Taste.
    stop_event: threading.Event | None = None
    # Wird aufgerufen, sobald die Box läuft (Simulator: Status/Anzeige anbinden).
    on_started: Callable[[dict[str, Any]], None] | None = None
    # Faktor für Quittungs-, PTT- und Abschalttöne (0 = stumm, 1 = unverändert), bei
    # jedem Ton neu gefragt. None (Vorgabe): Töne wie immer, ohne Umweg.
    tone_gain: Callable[[], float] | None = None
    # Ansage beim Ausschalten im verwalteten Modus (anderes Gerät, 0.2.1.447). None (Vorgabe):
    # Box-Text „Nach dem Ton können Sie den Strom ziehen“.
    shutdown_message: str | None = None


PI_HARDWARE = BoxHardware()


class NoTailscale:
    """Ersatz für ``TailscaleControl`` ohne Fernwartung (Simulator): „nicht installiert“."""

    def installed(self) -> bool:
        return False

    def _unavailable(self, *_args, **_kwargs):
        raise RuntimeError("Fernwartung gibt es nur auf der echten Box.")

    up = down = summary = whois = _unavailable
