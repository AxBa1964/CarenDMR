"""Echte Tastatur-Aktionen der Box: bindet Gesten an Funk, Favoriten, Lautstärke
und Ansagen. Umsetzung der Schnittstelle ``KeypadActions`` (controller.py).

- PTT: senden ein/aus (sofort)
- 1–4: Hotlist-Platz wählen (verbinden) / lang: angesagten Favoriten dort speichern
- ◀/▶: durch die Favoriten blättern und ansagen / doppelt: wählen
- +/−: Empfang lauter/leiser (sofort wirksam, gespeichert)
- Info: „Wo bin ich" / voller Status / letzte Ansage wiederholen
- X: „Wer war das?" (aktueller/letzter Sprecher) / doppelt: Netz wechseln (DMR ↔ YSF) /
  halten: Talkgroup-Nummer eingeben (0.2.1.201)
- ◯: kurz Empfang stumm/laut, lang Herunterfahren, dreimal Web-Verwaltung

Verbindungen laufen im Hintergrund, damit ein Tastendruck nie blockiert; PTT und
Lautstärke wirken sofort.
"""
from __future__ import annotations

import threading
from typing import Callable

from .announce import Announcer
from .config import BehaviorConfig
from .status_info import Runner, box_status

MIN_VOLUME_PERCENT = 0
MAX_VOLUME_PERCENT = 400
DEFAULT_VOLUME_STEP = 10

# Von Hand gestartet (ohne Dienst): Die Box fährt selbst herunter, poweroff sichert
# die Daten – darum die Wartezeit-Ansage.
DEFAULT_SHUTDOWN_MESSAGE = (
    "Die Box wird heruntergefahren. Bitte etwa zwanzig Sekunden warten, "
    "bis es still ist. Danach können Sie den Strom ziehen.")


TG_ENTRY_START = "Talkgroup eingeben."
TG_ENTRY_FM = "Nummerneingabe nur im DMR-Netz."
TG_ENTRY_CANCEL = "Eingabe abgebrochen."
DELETE_CONFIRM = "Zum Bestätigen beide Tasten 3 Sekunden weiter halten."
DELETE_NONE = "Erst mit den Pfeiltasten einen Favoriten wählen."

VOICE_DISABLED = "Spracherkennung ist ausgeschaltet."
VOICE_NOT_UNDERSTOOD = "Nicht verstanden."
VOICE_NOTHING = "Nichts gehört."
VOICE_CANCELLED = "Abgebrochen."
UPDATE_UNAVAILABLE = "Update per Sprache ist auf dieser Box nicht eingerichtet."

# Info dreimal kurz: Tastenhilfe (0.2.1.311). Teile werden nacheinander gesprochen;
# jeder Tastendruck beendet die Hilfe (KeypadController).
HELP_TAG = "hilfe"
KEY_HELP = (
    "Tastenhilfe. Jeder Tastendruck beendet die Hilfe.",
    "Platz eins bis vier kurz: den Favoriten auf diesem Platz wählen. "
    "Lang drücken: den angesagten Favoriten auf diesem Platz speichern.",
    "Pfeil links oder rechts kurz: in den Favoriten blättern. "
    "Doppelt drücken: den angesagten Favoriten wählen.",
    "Plus und Minus: lauter und leiser. Beide zusammen: Automatik für die Lautstärke ein oder aus.",
    "Die lange Leiste ist die Sendetaste. Halten zum Senden.",
    "Info kurz: wo bin ich. Info lang: voller Status. Info doppelt: letzte Ansage wiederholen. "
    "Info dreimal: diese Hilfe.",
    "X kurz: wer war das. X doppelt: Funknetz wechseln. "
    "X halten und Ziffern drücken: Talkgroup-Nummer eingeben.",
    "Großer Kreis kurz: Empfang stumm oder wieder an. Dreimal: Adresse der Web-Verwaltung. "
    "Drei Sekunden halten: Box ausschalten.",
    "Tasten zusammen. Info und Kreis: WLAN-Einrichtung. "
    "Platz eins und Kreis halten: Neustart. Platz vier und Kreis halten: Fernwartung. "
    "X und Info halten: angesagten Favoriten löschen. "
    "Pfeil links und rechts zusammen halten: Sprachbefehl.",
    "Ende der Hilfe.",
)

REBOOT_HINT = "Neustart. Zum Bestätigen beide Tasten 3 Sekunden weiter halten."
REBOOT_MESSAGE = ("Die Box startet neu. Das dauert etwa eine Minute, "
                  "danach meldet sie sich wieder.")


# Internationales Buchstabieralphabet (ICAO/NATO). „Whisky" wie vom Nutzer gewünscht.
_NATO_ALPHABET = {
    "A": "Alfa", "B": "Bravo", "C": "Charlie", "D": "Delta", "E": "Echo",
    "F": "Foxtrot", "G": "Golf", "H": "Hotel", "I": "India", "J": "Juliett",
    "K": "Kilo", "L": "Lima", "M": "Mike", "N": "November", "O": "Oscar",
    "P": "Papa", "Q": "Quebec", "R": "Romeo", "S": "Sierra", "T": "Tango",
    "U": "Uniform", "V": "Victor", "W": "Whisky", "X": "X-Ray", "Y": "Yankee",
    "Z": "Zulu",
}


def phonetic_callsign(callsign: str) -> str:
    """Buchstabiert ein Rufzeichen: „DL4FCT" → „Delta Lima 4, Foxtrot Charlie Tango".

    Buchstaben werden zu NATO-Wörtern, Ziffern bleiben Zahlen. Nach der ersten
    Ziffer (Regionskennung) kommt eine kleine Pause (Komma), wie in den Beispielen
    des Nutzers. Leeres/unbekanntes Zeichen bleibt, wie es ist.
    """
    text = (callsign or "").strip().upper()
    if not text:
        return ""
    tokens: list[str] = []
    split_after: int | None = None
    for char in text:
        if char in _NATO_ALPHABET:
            tokens.append(_NATO_ALPHABET[char])
        elif char.isdigit():
            tokens.append(char)
            if split_after is None:
                split_after = len(tokens)
        else:
            tokens.append(char)
    if split_after is not None and 0 < split_after < len(tokens):
        return " ".join(tokens[:split_after]) + ", " + " ".join(tokens[split_after:])
    return " ".join(tokens)


def spoken_station(callsign: str, name: str, country: str, source_id: int,
                   *, phonetic: bool = False) -> str:
    """Hörbare Kennung: „Rufzeichen, Name, Land" (fehlende Teile werden weggelassen).

    ``phonetic=True`` buchstabiert das Rufzeichen im NATO-Alphabet.
    """
    callsign = (callsign or "").strip()
    if callsign:
        spoken_call = phonetic_callsign(callsign) if phonetic else callsign
    else:
        spoken_call = f"DMR-ID {source_id}"
    parts = [spoken_call]
    if name.strip():
        parts.append(name.strip())
    if country.strip():
        parts.append(country.strip())
    return ", ".join(parts)


def spoken_ago(ended_at_iso: str, *, now=None) -> str:
    """Wandelt einen ISO-Zeitpunkt in „vor X Sekunden/Minuten/Stunden" um."""
    from datetime import datetime, timezone

    try:
        ended = datetime.fromisoformat(ended_at_iso)
        if ended.tzinfo is None:
            ended = ended.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return ""
    current = now or datetime.now(timezone.utc)
    seconds = max(0, int((current - ended).total_seconds()))
    if seconds < 90:
        return f"vor {seconds} Sekunden"
    minutes = seconds // 60
    if minutes < 90:
        return f"vor {minutes} Minuten"
    return f"vor {minutes // 60} Stunden"


class BoxKeypadActions:
    def __init__(
        self,
        operation,
        favorites,
        announcer: Announcer,
        *,
        network: str = "dmr",
        status_runner: Runner | None = None,
        volume_step_percent: int = DEFAULT_VOLUME_STEP,
        shutdown_action: Callable[[], None] | None = None,
        background: Callable[[Callable[[], None]], None] | None = None,
        vibrate: Callable[[], None] | None = None,
        ptt_tone: Callable[[], None] | None = None,
        ptt_end_tone: Callable[[], None] | None = None,
        signal_before_tx: bool = True,
        signal_after_tx: bool = True,
        talkgroup_mode: str = "name_nummer",
        volume_levels: int = 10,
        admin_action: Callable[[], str | None] | None = None,
        duck: Callable[[bool], None] | None = None,
        shutdown_tone: Callable[[], None] | None = None,
        shutdown_message: str = DEFAULT_SHUTDOWN_MESSAGE,
        behavior_provider: Callable[[], BehaviorConfig] | None = None,
        wifi_setup_action: Callable[[], None] | None = None,
        network_switch: Callable[[], tuple[str, object, str]] | None = None,
        reboot_action: Callable[[], object] | None = None,
        talkgroup_name: Callable[[int], str] | None = None,
        voice=None,
        voice_disabled_text: str = VOICE_DISABLED,
        updates=None,
        maintenance=None,
        callsign_provider: Callable[[], str] | None = None,
        second_network: Callable[[], str] | None = None,
    ) -> None:
        self._op = operation
        self._fav = favorites
        self._say = announcer
        self._network = network
        self._status_runner = status_runner
        # Rufzeichen der eingetragenen Station für den vollen Status (0.2.1.352),
        # live gelesen: eine Änderung in der Web-Verwaltung gilt sofort.
        self._callsign_provider = callsign_provider
        # Zweites Netz für X doppelt (0.2.1.353): „ysf“, „fm“ oder „aus“, live gelesen.
        self._second_network_provider = second_network
        self._step = int(volume_step_percent)
        self._shutdown = shutdown_action
        # Platz 1 + Kreis zusammen halten: Box neu starten (0.2.1.199).
        self._reboot = reboot_action
        self._background = background or self._default_background
        self._vibrate = vibrate
        # Kurzer „jetzt sprechen"-Piep (vor dem Öffnen des Mikrofons) und
        # Doppelton „zurück auf Empfang" (nach dem Schließen des Mikrofons).
        self._ptt_tone = ptt_tone
        self._ptt_end_tone = ptt_end_tone
        # Bedienung: feste Werte als Rückfall; mit behavior_provider werden sie live
        # aus der Datei gelesen (Web-Änderungen wirken dann sofort, ohne Neustart).
        self._behavior_fixed = BehaviorConfig(
            signal_before_tx=bool(signal_before_tx),
            signal_after_tx=bool(signal_after_tx),
            talkgroup_announce=talkgroup_mode,
            volume_levels=max(2, int(volume_levels)),
        )
        self._behavior_provider = behavior_provider
        # Startet die Web-Verwaltung (Affengriff: großer Kreis dreimal kurz).
        self._admin_action = admin_action
        # Empfang kurz stummschalten (z. B. während des End-Doppeltons).
        self._duck = duck
        # Letzter, deutlicher Ton beim Herunterfahren (Software ist danach weg).
        self._shutdown_tone = shutdown_tone
        self._shutdown_message = shutdown_message
        self._browse_index = -1
        # Info + Kreis zusammen: WLAN-Einrichtungs-Hotspot an/abbrechen (0.2.1.189).
        self._wifi_setup = wifi_setup_action
        # X doppelt: Netz DMR ↔ FM (0.2.1.196, seit 0.2.1.201 doppelt). Liefert (Netz, Operation, Ansage).
        self._network_switch = network_switch
        # X halten: Nummerneingabe; Name einer neuen TG aus der BM-Liste (0.2.1.201).
        self._talkgroup_name = talkgroup_name
        # X + Info: beim Drücken gemerkter Favorit, nach 3 s Halten gelöscht (0.2.1.202).
        self._pending_delete = None
        # ◀ + ▶ halten: Sprachbefehl (0.2.1.208). ``voice`` ist ein
        # VoiceCommandService oder None (ausgeschaltet / nicht eingerichtet).
        self._voice = voice
        self._voice_disabled_text = voice_disabled_text
        # Update per Sprache (0.2.1.211): ``UpdateOffer`` oder None.
        self._updates = updates
        self._voice_ducked = False
        # Fernwartung (0.2.1.310): RemoteMaintenance oder None. Während sie läuft,
        # ist der Funk aus – Senden, Verbinden, Netzwechsel und Hotspot sind gesperrt.
        self._maintenance = maintenance

    @staticmethod
    def _default_background(func: Callable[[], None]) -> None:
        threading.Thread(target=func, daemon=True).start()

    def _behavior(self) -> BehaviorConfig:
        """Aktuelle Bedien-Einstellungen – live aus der Datei, sonst die festen Werte."""
        if self._behavior_provider is not None:
            try:
                return self._behavior_provider()
            except Exception:
                pass
        return self._behavior_fixed

    def _spoken(self, channel) -> str:
        """Ansage-Text für eine Talkgroup je nach Einstellung.

        name_nummer: „Papagei, 9990" · nummer: „Talkgroup 9990" · name: „Papagei".
        Ohne Namen wird immer die Nummer gesagt.
        """
        name = (getattr(channel, "name", "") or "").strip()
        tg = channel.talkgroup
        mode = self._behavior().talkgroup_announce
        if self._network == "ysf":
            # YSF (0.2.1.353): Reflektor und Raum statt Talkgroup.
            room = int(getattr(channel, "room", 0) or 0)
            number = f"Raum {room}" if room else f"Reflektor {tg}"
            if mode == "nummer" or not name:
                return f"Reflektor {tg}, Raum {room}" if room else f"Reflektor {tg}"
            if mode == "name":
                return name
            return f"{name}, {number}"
        if mode == "nummer" or not name:
            return f"Talkgroup {tg}"
        if mode == "name":
            return name
        return f"{name}, {tg}"

    # ------------------------------------------------- Tastenhilfe (Info dreimal, 0.2.1.311)
    def key_help(self) -> None:
        """Info dreimal kurz: alle Tasten und Griffe ansagen."""
        sequence = getattr(self._say, "announce_sequence", None)
        if callable(sequence):
            sequence(KEY_HELP, tag=HELP_TAG)
        else:
            self._say.announce(" ".join(KEY_HELP))

    def help_running(self) -> bool:
        active = getattr(self._say, "tag_active", None)
        return bool(active(HELP_TAG)) if callable(active) else False

    def stop_help(self) -> None:
        self._say.silence()

    # ------------------------------------------- Fernwartung (Platz 4 + Kreis, 0.2.1.310)
    @property
    def maintenance_active(self) -> bool:
        m = self._maintenance
        return bool(m is not None and m.active)

    def _maintenance_blocks(self) -> bool:
        """Läuft die Fernwartung? Dann ansagen und True (Aktion nicht ausführen)."""
        if not self.maintenance_active:
            return False
        from carendmr.box.remote_maintenance import BUSY_TEXT

        self._say.announce(BUSY_TEXT, interrupt=False)
        return True

    def maintenance_hint(self) -> None:
        """Beide Tasten gedrückt: sagen, dass Weiterhalten die Fernwartung startet/beendet."""
        if self._maintenance is None:
            from carendmr.box.remote_maintenance import NOT_INSTALLED_TEXT

            self._say.announce(NOT_INSTALLED_TEXT)
            return
        self._maintenance.hint()

    def maintenance_toggle(self) -> None:
        """Beide Tasten 3 s gehalten: Fernwartung starten bzw. beenden."""
        if self._maintenance is None:
            return
        try:
            self._maintenance.toggle()
        except Exception as error:
            self._say.announce(f"Fernwartung nicht möglich: {error}")

    # --------------------------------------------------------------- PTT
    def ptt_start(self) -> None:
        # Lautsprecher zuerst still machen, damit nichts mitgesendet wird.
        self._say.silence()
        if self._maintenance_blocks():
            return
        blocked = getattr(self._op, "tx_blocked_reason", "")
        if blocked:
            # FM-Funknetz: Senden noch nicht freigegeben (CarenFM).
            self._say.announce(blocked, interrupt=False)
            return
        if not getattr(self._op, "ready", False):
            # Nicht sendebereit: Grund und Ort ansagen (0.2.1.212), z. B. „Noch nicht
            # verbunden. Die Box erreicht das Internet nicht …“.
            try:
                reason = str(getattr(self._op, "not_ready_reason", "") or "")
            except Exception:
                reason = ""
            self._say.announce(reason or "Noch nicht verbunden.", interrupt=False)
            return
        # „Jetzt sprechen"-Piep, solange das Mikrofon noch zu ist (kein Leak),
        # dann Mikrofon auf und Vibration als taktile Bestätigung.
        if self._behavior().signal_before_tx and self._ptt_tone is not None:
            self._ptt_tone()
        try:
            self._op.start_tx()
        except Exception as error:     # z. B. YSF: Mikrofon/Encoder nicht bereit
            self._say.announce(str(error) or "Senden nicht möglich.", interrupt=False)
            return
        if self._vibrate is not None:
            self._vibrate()

    def ptt_stop(self) -> None:
        was_transmitting = getattr(self._op, "transmitting", False)
        self._op.stop_tx()
        if not was_transmitting:
            return
        # Mikrofon ist jetzt zu: Doppelton „zurück auf Empfang" (kein Leak). Empfang
        # dabei kurz stumm, damit der gerade wieder anlaufende Empfang den Ton nicht
        # übertönt; danach wieder auf.
        if self._behavior().signal_after_tx and self._ptt_end_tone is not None:
            if self._duck is not None:
                self._duck(True)
            try:
                self._ptt_end_tone()
            finally:
                if self._duck is not None:
                    self._duck(False)
        if self._vibrate is not None:
            self._vibrate()

    # ------------------------------------------------- Favoriten/Hotliste
    def _favorites(self):
        # Vor dem Lesen neu laden, damit Änderungen aus der Web-Verwaltung
        # (während die Box läuft) sofort wirken.
        try:
            self._fav.load()
        except Exception:
            pass
        return self._fav.favorites(self._network)

    def _hotlist(self):
        try:
            self._fav.load()
        except Exception:
            pass
        return self._fav.hotlist(self._network)

    def select_hotlist(self, slot: int) -> None:
        hotlist = self._hotlist()
        channel = hotlist[slot - 1] if 1 <= slot <= len(hotlist) else None
        if channel is None:
            self._say.announce(f"Platz {slot} ist frei.")
            return
        self._select(channel, prefix=f"Platz {slot}, ")

    def save_hotlist(self, slot: int) -> None:
        favorites = self._favorites()
        if not 0 <= self._browse_index < len(favorites):
            self._say.announce("Erst mit den Pfeiltasten einen Favoriten wählen.")
            return
        try:
            self._fav.assign_hotlist(self._network, slot, self._browse_index)
        except Exception as error:
            self._say.announce(f"Speichern nicht möglich: {error}")
            return
        self._say.confirm()
        self._say.announce(f"Auf Platz {slot} gespeichert: {self._spoken(favorites[self._browse_index])}.")

    def browse(self, direction: int) -> None:
        favorites = self._favorites()
        if not favorites:
            self._say.announce("Keine Favoriten vorhanden.")
            return
        if self._browse_index < 0:
            self._browse_index = 0 if direction > 0 else len(favorites) - 1
        else:
            self._browse_index = (self._browse_index + direction) % len(favorites)
        self._say.announce(self._spoken(favorites[self._browse_index]))

    def select_browsed(self) -> None:
        favorites = self._favorites()
        if 0 <= self._browse_index < len(favorites):
            self._select(favorites[self._browse_index], prefix="")
        else:
            self._say.announce("Kein Favorit gewählt. Erst mit den Pfeiltasten blättern.")

    def _select(self, channel, *, prefix: str) -> None:
        """Favorit ansagen und verbinden. Schon verbunden → sofort „bereit"."""
        name = self._spoken(channel)
        if self._is_current(channel) and getattr(self._op, "ready", False):
            self._say.announce(f"{prefix}{name}, bereit.")
            return
        self._say.announce(f"{prefix}{name}, verbinde.")
        self._connect(channel)

    def _is_current(self, channel) -> bool:
        """Ist ``channel`` die bestehende Verbindung? Bei YSF zählt auch der Raum."""
        if self._op.talkgroup != channel.talkgroup:
            return False
        if self._network == "ysf":
            return int(getattr(self._op, "room", 0) or 0) == int(getattr(channel, "room", 0) or 0)
        return True

    # ---------------------------------------------------------- Lautstärke
    def _volume_level(self) -> int:
        levels = self._behavior().volume_levels
        step = MAX_VOLUME_PERCENT / levels
        return max(1, min(levels, round(self._op.output_volume_percent / step)))

    def volume_step(self, direction: int) -> None:
        # Bedienerfreundliche Stufen 1–10 statt krummer Prozente.
        levels = self._behavior().volume_levels
        step = MAX_VOLUME_PERCENT / levels
        level = self._volume_level()
        new_level = max(1, min(levels, level + (1 if direction > 0 else -1)))
        percent = int(round(new_level * step))
        try:
            self._op.set_output_volume_percent(percent)
        except Exception as error:
            self._say.announce(f"Lautstärke nicht möglich: {error}")
            return
        self._say.announce(f"Lautstärke {new_level}.")

    def set_volume_level(self, level: int) -> None:
        """Sprachbefehl „Lautstärke 7“: Stufe direkt setzen (1 … Anzahl Stufen)."""
        levels = self._behavior().volume_levels
        if not 1 <= int(level) <= levels:
            self._say.announce(f"Lautstärke geht von 1 bis {levels}.")
            return
        percent = int(round(int(level) * MAX_VOLUME_PERCENT / levels))
        try:
            self._op.set_output_volume_percent(percent)
        except Exception as error:
            self._say.announce(f"Lautstärke nicht möglich: {error}")
            return
        self._say.announce(f"Lautstärke {int(level)}.")

    # ----------------------------------------------------- AGC (+ und − zusammen)
    AGC_PULSE_GAP = 0.35   # Sekunden zwischen zwei Vibrationsstößen

    def toggle_agc(self) -> None:
        """+ und − zusammen: AGC umschalten, speichern, ansagen, Vibration 1× an / 2× aus."""
        new = not bool(self._op.agc_enabled)
        try:
            self._op.set_agc_enabled(new, persist=True)
        except Exception as error:
            self._say.announce(f"AGC nicht möglich: {error}")
            return
        self._say.announce("AGC eingeschaltet." if new else "AGC ausgeschaltet.")
        self._vibrate_times(1 if new else 2)

    def _vibrate_times(self, count: int) -> None:
        if self._vibrate is None or count <= 0:
            return
        vibrate = self._vibrate
        gap = self.AGC_PULSE_GAP

        def run() -> None:
            import time
            for i in range(count):
                if i:
                    time.sleep(gap)
                vibrate()
        self._background(run)

    def set_agc(self, enabled: bool) -> None:
        """Sprachbefehl „Automatik an/aus“: AGC gezielt setzen."""
        if bool(self._op.agc_enabled) == bool(enabled):
            self._say.announce("AGC ist schon eingeschaltet." if enabled
                               else "AGC ist schon ausgeschaltet.")
            return
        self.toggle_agc()

    # ----------------------------------------------------- Empfang stummschalten
    def toggle_receive_mute(self) -> None:
        """Große Kreis-Taste (kurz): Empfang stumm/laut umschalten (Ansagen bleiben)."""
        new = not self._op.receive_muted
        self._op.set_receive_muted(new)
        self._say.announce("Empfang stumm." if new else "Empfang wieder an.")

    def clear_receive_mute(self) -> bool:
        """Hebt eine Empfang-Stummschaltung auf (ohne Ansage); sonst nichts.

        Wird vor jeder anderen Taste aufgerufen, damit man nach z. B. einem
        Talkgroup-Wechsel nicht rätselt, warum nichts zu hören ist.
        """
        if self._op.receive_muted:
            self._op.set_receive_muted(False)
            return True
        return False

    # --------------------------------------------------------- Info/Status
    def where_am_i(self) -> None:
        talkgroup = self._op.talkgroup
        if talkgroup is None:
            where = "Keine Talkgroup verbunden."
        else:
            art = "Privatruf" if self._op.call_type == "private" else "Gruppenruf"
            where = f"Talkgroup {talkgroup}, {art}."
        # Lautstärke als Stufe ansagen (wie die Lauter/Leiser-Tasten), nicht als
        # krummen Prozentwert – sonst hieße es z. B. „280 Prozent" statt „Stufe 7".
        if self._network == "ysf":
            if talkgroup is None:
                where = "Kein Reflektor verbunden."
            else:
                room = int(getattr(self._op, "room", 0) or 0)
                name = self.favorite_name(talkgroup, room)
                where = f"Reflektor {talkgroup}"
                if room:
                    where += f", Raum {room}" + (f" {name}" if name else "")
                elif name:
                    where += f" {name}"
                where += "."
            self._say.announce(f"Netz YSF. {where} Lautstärke {self._volume_level()}.")
            return
        if self._network == "fm":
            where = (f"Talkgroup {talkgroup}, nur Empfang." if talkgroup is not None
                     else "Keine Talkgroup verbunden.")
            self._say.announce(f"Netz FM-Funknetz. {where} Lautstärke {self._volume_level()}.")
            return
        self._say.announce(f"Netz DMR. {where} Lautstärke {self._volume_level()}.")

    def full_status(self) -> None:
        status = box_status(runner=self._status_runner).spoken()
        station = self._station_callsign()
        if station:
            status = f"{station} {status}"
        self._say.announce(status)

    def _station_callsign(self) -> str:
        """„Rufzeichen Delta Lima 9, Alfa Foxtrot." – immer buchstabiert, damit es
        sicher verständlich ist. Ohne Station oder bei Lesefehler: leer."""
        if self._callsign_provider is None:
            return ""
        try:
            callsign = (self._callsign_provider() or "").strip()
        except Exception:
            return ""
        if not callsign:
            return ""
        return f"Rufzeichen {phonetic_callsign(callsign)}."

    def repeat_last(self) -> None:
        self._say.repeat()

    # --------------------------------------------------------- Schritt 3
    def who_was_that(self) -> None:
        """X kurz: Sagt an, wer gerade spricht bzw. zuletzt gehört wurde."""
        spoken_talker = getattr(self._op, "spoken_talker", None)
        if callable(spoken_talker):  # FM-Funknetz: Rufzeichen kommt vom Reflektor
            self._say.announce(spoken_talker())
            return
        phonetic = bool(getattr(self._behavior(), "callsign_phonetic", True))
        call = self._op.current_call()
        if call is not None:
            contact = getattr(call, "contact", None)
            if contact is not None:
                who = spoken_station(contact.callsign, contact.display_name,
                                     contact.country, call.source_id, phonetic=phonetic)
            else:
                who = f"DMR-ID {call.source_id}"
            self._say.announce(f"Es spricht {who}.")
            return
        entry = self._op.last_heard()
        if entry is not None:
            who = spoken_station(entry.callsign, entry.name, entry.country,
                                 entry.source_id, phonetic=phonetic)
            ago = spoken_ago(entry.ended_at)
            self._say.announce(f"Zuletzt gehört: {who}{(', ' + ago) if ago else ''}.")
            return
        self._say.announce("Noch keine Station gehört.")

    def switch_network(self) -> None:
        """X doppelt: Netz DMR ↔ zweites Netz (YSF oder FM-Funknetz, einstellbar)."""
        if self._network_switch is None:
            self._say.announce("Netzwechsel ist hier nicht verfügbar.")
            return
        if self._maintenance_blocks():
            return
        if getattr(self._op, "transmitting", False):
            return   # nie während des Sendens
        if self._network != "dmr":
            target = "DMR"
        else:
            target = {"ysf": "YSF", "fm": "FM-Funknetz"}.get(self._second_network(), "")
        if target:
            self._say.announce(f"Wechsle zu {target}.")
        switch = self._network_switch

        def work() -> None:
            try:
                network, operation, text = switch()
            except Exception as error:
                self._say.announce(f"Netzwechsel nicht möglich: {error}", interrupt=False)
                return
            self.set_network(network, operation)
            self._say.announce(text, interrupt=False)
        self._background(work)

    def _second_network(self) -> str:
        """Zweites Netz für die Ansage „Wechsle zu …“ (live aus der Einstellung)."""
        if self._second_network_provider is None:
            return "fm"
        try:
            return str(self._second_network_provider() or "")
        except Exception:
            return ""

    def announcing(self) -> bool:
        """True, solange eine Ansage läuft oder wartet (Haltezeit erst danach)."""
        return bool(getattr(self._say, "busy", False))

    # ------------------------------------------- Favorit löschen (X + Info halten)
    def _delete_target(self):
        """Zuletzt angesagter Favorit, sonst der verbundene (falls Favorit)."""
        favorites = self._favorites()
        if 0 <= self._browse_index < len(favorites):
            return favorites[self._browse_index]
        talkgroup = getattr(self._op, "talkgroup", None)
        for channel in favorites:
            if talkgroup is not None and self._is_current(channel):
                return channel
        return None

    def delete_hint(self) -> None:
        self._pending_delete = self._delete_target()
        if self._pending_delete is None:
            self._say.announce(DELETE_NONE)
            return
        self._say.announce(f"Favorit {self._spoken(self._pending_delete)} löschen? {DELETE_CONFIRM}")

    def delete_favorite(self) -> None:
        channel, self._pending_delete = self._pending_delete, None
        if channel is None:
            return
        network = self._network
        key = channel.key(network)
        favorites = self._favorites()
        index = next((i for i, fav in enumerate(favorites) if fav.key(network) == key), -1)
        if index < 0:
            self._say.announce("Dieser Favorit ist nicht mehr vorhanden.")
            return
        try:
            self._fav.remove_favorite(network, index)
            freed = []
            for slot, entry in enumerate(self._fav.hotlist(network), start=1):
                if entry is not None and entry.key(network) == key:
                    self._fav.clear_hotlist(network, slot)
                    freed.append(slot)
        except Exception as error:
            self._say.announce(f"Löschen nicht möglich: {error}")
            return
        self._browse_index = -1
        name = (channel.name or "").strip() or f"Talkgroup {channel.talkgroup}"
        text = f"{name} gelöscht."
        for slot in freed:
            text += f" Platz {slot} ist jetzt frei."
        self._say.announce(text)
        if self._vibrate is not None:
            self._vibrate()

    # ------------------------------------------- Nummerneingabe (X halten)
    def tg_entry_start(self) -> bool:
        if self._network != "dmr":
            self._say.announce(TG_ENTRY_FM)
            return False
        self._say.announce(TG_ENTRY_START)
        return True

    def tg_entry_digit(self, digit: str, digits: str) -> None:
        self._say.announce(digit)

    def tg_entry_delete(self, digits: str) -> None:
        self._say.announce(f"Gelöscht. {' '.join(digits)}" if digits else "Gelöscht. Leer.")

    def tg_entry_finish(self, digits: str) -> None:
        """X losgelassen: vorhandenen Favoriten wählen oder neu anlegen und verbinden."""
        talkgroup = int(digits) if digits.isdigit() else 0
        if not digits:
            self._say.announce(TG_ENTRY_CANCEL)
            return
        if talkgroup <= 0:
            self._say.announce("Ungültige Nummer. Eingabe abgebrochen.")
            return
        favorites = self._favorites()
        for index, channel in enumerate(favorites):
            if int(channel.talkgroup) == talkgroup:
                self._browse_index = index
                self._select(channel, prefix="")
                return
        self._say.announce(f"Talkgroup {talkgroup}.")
        self._background(lambda: self._add_and_connect(talkgroup))

    def _add_and_connect(self, talkgroup: int) -> None:
        from carendmr.application.channel_rules import required_call_type
        from carendmr.box.favorites import BoxChannel

        name = ""
        if self._talkgroup_name is not None:
            try:
                name = self._talkgroup_name(talkgroup) or ""
            except Exception:
                name = ""
        call_type, _ = required_call_type(talkgroup, "group")
        channel = BoxChannel(talkgroup, name, timeslot=2, call_type=call_type)
        try:
            channel = self._fav.add_favorite(self._network, channel)
        except Exception as error:
            self._say.announce(f"Favorit nicht angelegt: {error}", interrupt=False)
        else:
            favorites = self._favorites()
            self._browse_index = next(
                (i for i, fav in enumerate(favorites) if int(fav.talkgroup) == talkgroup), -1)
        spoken = f"{name}, " if name else ""
        self._say.announce(f"{spoken}neu in den Favoriten, verbinde.", interrupt=False)
        self._connect(channel)

    # ------------------------------------------- Lesezugriff (Statusanzeige 0.2.1.204)
    @property
    def network(self) -> str:
        return self._network

    @property
    def operation(self):
        return self._op

    def volume_level(self) -> tuple[int, int]:
        """(Stufe, Anzahl Stufen) wie bei den Lauter/Leiser-Tasten."""
        return self._volume_level(), self._behavior().volume_levels

    def hotlist_slots(self, *, reload: bool = False) -> tuple:
        """Hotlist-Plätze 1–4 des aktiven Netzes (BoxChannel oder None), ohne Ansage."""
        if reload:
            try:
                self._fav.load()
            except Exception:
                pass
        try:
            return tuple(self._fav.hotlist(self._network))
        except Exception:
            return ()

    def favorite_name(self, talkgroup: int | None, room: int | None = None) -> str:
        """Name des Favoriten mit dieser Talkgroup im aktiven Netz oder "".

        YSF: ohne ``room`` gilt der Raum der bestehenden Verbindung.
        """
        if talkgroup is None:
            return ""
        if self._network == "ysf":
            if room is None:
                room = int(getattr(self._op, "room", 0) or 0)
            try:
                for channel in self._fav.favorites("ysf"):
                    if int(channel.talkgroup) == int(talkgroup) and int(channel.room or 0) == int(room):
                        return (channel.name or "").strip()
            except Exception:
                pass
            return ""
        try:
            # Ohne Neuladen (die Anzeige fragt mehrmals pro Sekunde); neu geladen wird
            # über hotlist_slots(reload=True) alle 10 s.
            for channel in self._fav.favorites(self._network):
                if int(channel.talkgroup) == int(talkgroup):
                    return (channel.name or "").strip()
        except Exception:
            pass
        return ""

    def set_network(self, network: str, operation) -> None:
        """Aktives Netz und zugehörige Operation setzen (Favoriten/Hotliste je Netz)."""
        if network != self._network:
            self._browse_index = -1
        self._network = network
        self._op = operation

    # ------------------------------------------------------- Web-Verwaltung
    def start_admin(self) -> None:
        """Sagt die Adresse der Web-Verwaltung an (der Server läuft ohnehin ständig).

        Dreimal kurz auf den großen Kreis → die Box nennt Adresse und IP, damit man
        sie im Browser erreicht.
        """
        if self._admin_action is None:
            self._say.announce("Verwaltung ist hier nicht verfügbar.")
            return
        try:
            info = self._admin_action()
        except Exception as error:
            self._say.announce(f"Verwaltung konnte nicht starten: {error}")
            return
        self._say.announce(f"Verwaltung läuft. {info}" if info else "Verwaltung läuft.")

    # ------------------------------------------------- WLAN-Hotspot (Info + Kreis)
    def wifi_setup(self) -> None:
        """Info + großer Kreis zusammen: Einrichtungs-Hotspot starten bzw. abbrechen."""
        if self._wifi_setup is None:
            self._say.announce("WLAN-Einrichtung ist hier nicht verfügbar.")
            return
        if self._maintenance_blocks():
            return
        try:
            self._wifi_setup()
        except Exception as error:
            self._say.announce(f"WLAN-Einrichtung nicht möglich: {error}")

    # ------------------------------------------- Neustart (Platz 1 + Kreis halten)
    def reboot_hint(self) -> None:
        """Beide Tasten gedrückt: sagen, dass Weiterhalten neu startet."""
        self._say.announce(REBOOT_HINT)

    def reboot(self) -> None:
        """Beide Tasten 3 s gehalten: Box neu starten (wie ``sudo reboot``)."""
        if self._reboot is None:
            self._say.announce("Neustart ist hier nicht verfügbar.")
            return
        # Ansage zu Ende sprechen, bevor der Dienst beendet wird.
        self._say.say_blocking(REBOOT_MESSAGE)
        try:
            self._reboot()
        except Exception as error:
            self._say.announce(f"Neustart nicht möglich: {error}")

    # ----------------------------------------------------------- Ausschalten
    def shutdown(self) -> None:
        # Ansage zu Ende sprechen, BEVOR der Pi ausgeht (sonst wird sie abgeschnitten).
        # Die Software kann am Ende nicht mehr piepen, darum nennt die Ansage eine
        # Wartezeit und ein kurzer Abschalt-Ton quittiert den Start.
        self._say.say_blocking(self._shutdown_message)
        if self._shutdown_tone is not None:
            self._shutdown_tone()
        if self._shutdown is None:
            return
        try:
            self._shutdown()
        except Exception as error:
            self._say.announce(f"Herunterfahren nicht möglich: {error}")

    # ----------------------------------------------------------- Verbinden
    def _connect(self, channel) -> None:
        if self._maintenance_blocks():
            return
        timeslot = getattr(channel, "timeslot", 2) or 2
        call_type = getattr(channel, "call_type", "group") or "group"
        talkgroup = channel.talkgroup
        extra = {"room": int(getattr(channel, "room", 0) or 0)} if self._network == "ysf" else {}

        def work() -> None:
            try:
                ready = self._op.connect(talkgroup, timeslot, call_type, **extra)
            except Exception as error:
                import logging
                logging.getLogger("carendmr.box.keypad").exception(
                    "Verbindung fehlgeschlagen (TG=%s)", talkgroup)
                text = "Keine Verbindung."
                if self._network == "ysf" and str(error):
                    text = f"Keine Verbindung. {error}"
                self._say.announce(text, interrupt=False)
                return
            # Kurze Bestätigung, hinten angestellt (unterbricht die Auswahl nicht).
            self._say.announce("Bereit." if ready else "Verbindung noch nicht aktiv.",
                               interrupt=False)

        self._background(work)

    # ------------------------------------------- Sprachbefehl (◀ + ▶ halten, 0.2.1.208)
    def voice_start(self) -> None:
        """◀ + ▶ gedrückt: Signalton, Empfang kurz leise, Mikrofon auf."""
        if self._voice is None:
            self._say.announce(self._voice_disabled_text)
            return
        if getattr(self._op, "transmitting", False):
            return   # nie während des Sendens
        self._say.silence()
        if self._ptt_tone is not None:
            try:
                self._ptt_tone()
            except Exception:
                pass
        if self._duck is not None:
            try:
                self._duck(True)
                self._voice_ducked = True
            except Exception:
                self._voice_ducked = False
        if not self._voice.start():
            self._voice_undo_duck()

    def _voice_undo_duck(self) -> None:
        if self._voice_ducked and self._duck is not None:
            try:
                self._duck(False)
            except Exception:
                pass
        self._voice_ducked = False

    def voice_stop(self) -> None:
        """◀ oder ▶ losgelassen: Mikrofon zu, erkennen und ausführen (im Hintergrund)."""
        voice = self._voice
        if voice is None or not getattr(voice, "listening", False):
            return

        def run() -> None:
            try:
                command, text = voice.finish()
            except Exception as error:
                self._voice_undo_duck()
                self._say.announce(str(error) or VOICE_NOT_UNDERSTOOD)
                return
            self._voice_undo_duck()
            if command is None:
                self._say.announce(VOICE_NOT_UNDERSTOOD if text else VOICE_NOTHING)
                return
            self.run_voice_command(command)

        self._background(run)

    def run_voice_command(self, command) -> None:
        """Erkannten Befehl ausführen – über dieselben Aktionen wie die Tasten."""
        from carendmr.box.voice import commands as vc

        kind, value = command.kind, command.value
        if kind == vc.CANCEL:
            self._say.announce(VOICE_CANCELLED)
        elif kind == vc.HELP:
            self._say.announce(vc.HELP_TEXT)
        elif kind in (vc.TALKGROUP, vc.FAVORITE):
            self._voice_talkgroup(value)
        elif kind == vc.VOLUME_LEVEL:
            self.set_volume_level(int(value))
        elif kind == vc.LOUDER:
            self.volume_step(+1)
        elif kind == vc.QUIETER:
            self.volume_step(-1)
        elif kind == vc.HOTLIST:
            self.select_hotlist(int(value))
        elif kind == vc.WHERE:
            self.where_am_i()
        elif kind == vc.STATUS:
            self.full_status()
        elif kind == vc.WHO:
            self.who_was_that()
        elif kind == vc.REPEAT:
            self.repeat_last()
        elif kind == vc.MUTE:
            if not self._op.receive_muted:
                self.toggle_receive_mute()
            else:
                self._say.announce("Empfang ist schon stumm.")
        elif kind == vc.UNMUTE:
            if self._op.receive_muted:
                self.toggle_receive_mute()
            else:
                self._say.announce("Empfang ist an.")
        elif kind == vc.AGC_ON:
            self.set_agc(True)
        elif kind == vc.AGC_OFF:
            self.set_agc(False)
        elif kind == vc.AGC_TOGGLE:
            self.toggle_agc()
        elif kind == vc.NETWORK:
            self.switch_network()
        elif kind in (vc.UPDATE_CHECK, vc.YES, vc.NO):
            self._voice_update(kind)
        else:
            self._say.announce(VOICE_NOT_UNDERSTOOD)

    @property
    def update_pending(self) -> bool:
        """True, solange ein Update-Angebot auf „Ja“/„Nein“ wartet."""
        updates = self._updates
        return bool(updates is not None and updates.pending)

    def _voice_update(self, kind: str) -> None:
        """„Prüfe Update“, „Ja“, „Nein“ (0.2.1.211). Läuft im Hintergrund-Thread."""
        from carendmr.box.voice import commands as vc

        updates = self._updates
        if updates is None:
            self._say.announce(UPDATE_UNAVAILABLE)
        elif kind == vc.UPDATE_CHECK:
            from carendmr.box.update_offer import CHECKING

            self._say.announce(CHECKING)
            self._say.announce(updates.check(), interrupt=False)
        elif kind == vc.YES:
            updates.confirm(lambda text: self._say.announce(text, interrupt=False))
        else:
            self._say.announce(updates.decline())

    def _voice_talkgroup(self, digits: str) -> None:
        """Talkgroup per Sprache: vorhandenen Favoriten wählen, im DMR-Netz sonst anlegen."""
        if self._network != "dmr":
            for index, channel in enumerate(self._favorites()):
                if str(channel.talkgroup) == str(digits):
                    self._browse_index = index
                    self._select(channel, prefix="")
                    return
            self._say.announce(f"Talkgroup {digits} ist hier kein Favorit.")
            return
        self.tg_entry_finish(str(digits))

    def voice_favorites(self) -> list[tuple[str, str]]:
        """(Name, Talkgroup) der Favoriten des aktiven Netzes – für Wortschatz und Namen."""
        result = []
        for channel in self._favorites():
            name = (getattr(channel, "name", "") or "").strip()
            if name:
                result.append((name, str(channel.talkgroup)))
        return result
