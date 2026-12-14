"""Routing und Seitenlogik der Box-Web-App (ohne Netzwerk, damit gut testbar).

``BoxWebApp.handle`` nimmt eine geparste Anfrage und liefert eine ``Response``.
Der HTTP-Server (``server.py``) ist nur die dünne Hülle darum.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from carendmr.version import __version__

from . import pages
from .auth import AdminAuth, SessionStore

SESSION_COOKIE = "carendmr_box_session"


@dataclass
class Response:
    body: str = ""
    status: int = 200
    location: str | None = None  # gesetzt → Weiterleitung (303)
    set_cookie: str | None = None
    clear_cookie: bool = False
    content_type: str = "text/html; charset=utf-8"
    download_name: str | None = None  # gesetzt → Datei-Download


@dataclass
class Request:
    method: str
    path: str
    form: dict = field(default_factory=dict)
    cookies: dict = field(default_factory=dict)
    client_ip: str = ""  # Absender (Fernwartung: Tailscale-Adressen, 0.2.1.310)


class BoxWebApp:
    """Verbindet Web-Seiten mit den Application-Diensten der Box."""

    def __init__(
        self,
        project_root: Path,
        *,
        auth: AdminAuth | None = None,
        sessions: SessionStore | None = None,
        station_factory=None,
        favorites_factory=None,
        audio_factory=None,
        test_login=None,
        fm_test=None,
        system_action=None,
        receive_service=None,
        contacts_factory=None,
        history_factory=None,
        codec_factory=None,
        updater_factory=None,
        restart_later=None,
        maintenance=None,
        diagnostics=None,
        talkgroup_names_factory=None,
        ysf_rooms_factory=None,
    ) -> None:
        self.project_root = Path(project_root)
        self._auth = auth or AdminAuth(self.project_root)
        self._sessions = sessions or SessionStore()
        self._station_factory = station_factory or self._default_station
        self._favorites_factory = favorites_factory or self._default_favorites
        self._audio_factory = audio_factory if audio_factory is not None else self._default_audio
        self._test_login = test_login  # für Tests; None → echter Verbindungstest
        self._fm_test = fm_test
        self._system_action = system_action
        # Der laufende Funkkern (nur im Box-Betrieb vorhanden): liefert den aktuellen
        # Sprecher für den Monitor. Kontakte/Historie liegen in SQLite und gehen auch
        # ohne ihn (eigene Dienste je Projektordner); Factories sind für Tests.
        self._receive_service = receive_service
        self._contacts_factory = contacts_factory
        self._history_factory = history_factory
        self._codec_factory = codec_factory
        self._updater_factory = updater_factory
        # Dienst-Neustart nach dem Update etwas verzögert, damit die Seite noch
        # ausgeliefert wird (die Web-Verwaltung läuft im selben Prozess).
        self._restart_later = restart_later
        # Fernwartung (0.2.1.310): RemoteMaintenance oder None (z. B. reines --box-web).
        self._maintenance = maintenance
        self._diagnostics = diagnostics  # für Tests: () -> list[(Bezeichnung, Wert)]
        # BrandMeister-Talkgroup-Liste für „Aus BrandMeister übernehmen“ (0.2.1.350).
        self._talkgroup_names_factory = talkgroup_names_factory or self._default_talkgroup_names
        # Raumliste von YSF 26200 für „Räume übernehmen“ (0.2.1.353), gespeichert in config/.
        self._ysf_rooms_factory = ysf_rooms_factory or self._default_ysf_rooms

    def attach_receive_service(self, receive_service) -> None:
        """Reicht den Funkkern nach (Web-Verwaltung lief schon vor dem Funk, 0.2.1.188)."""
        self._receive_service = receive_service

    @staticmethod
    def _default_station(project_root: Path):
        from carendmr.application.station_settings_service import StationSettingsService

        return StationSettingsService(project_root)

    @staticmethod
    def _default_favorites(project_root: Path):
        from carendmr.box.ysf_favorites import BoxFavorites

        return BoxFavorites(project_root)   # DMR/FM wie bisher, YSF eigene Datei (0.2.1.353)

    @staticmethod
    def _default_ysf_rooms(project_root: Path):
        from carendmr.ysf.rooms import YsfRoomBook

        return YsfRoomBook(project_root)

    @staticmethod
    def _default_talkgroup_names(project_root: Path):
        from carendmr.box.talkgroup_names import TalkgroupNames

        return TalkgroupNames(project_root)

    @staticmethod
    def _default_audio(project_root: Path):
        from carendmr.application.audio_setup_service import AudioSetupService

        return AudioSetupService(project_root)

    def attach_maintenance(self, maintenance) -> None:
        """Reicht die Fernwartung nach (sie entsteht nach der Web-Verwaltung)."""
        self._maintenance = maintenance

    # ------------------------------------------------------------- Routing
    def handle(self, request: Request) -> Response:
        from carendmr.box.remote_maintenance import is_tailscale_address

        if is_tailscale_address(request.client_ip):
            # Aus dem Tailscale-Netz nur während der Fernwartung, die Caren an der
            # Box gestartet hat (ihre Zustimmung). Das Kennwort gilt zusätzlich.
            maintenance = self._maintenance
            if maintenance is None or not maintenance.reachable:
                return self._render(pages.page(
                    "Fernwartung aus",
                    "<p>Die Fernwartung ist an der Box nicht eingeschaltet.</p>", nav=False),
                    status=403)
            maintenance.seen(request.client_ip)
        token = request.cookies.get(SESSION_COOKIE)
        authenticated = self._sessions.is_valid(token)
        path = request.path.rstrip("/") or "/"

        if path == "/anmelden":
            return self._login(request)
        if not authenticated:
            if path == "/" and not self._auth.is_configured():
                return self._render(pages.login_page(csrf="", first_time=True))
            return self._render(pages.login_page(csrf=""))
        if path == "/abmelden":
            return self._logout(token)
        if path == "/":
            return self._overview(request)
        if path == "/monitor":
            return self._monitor(request)
        if path == "/kontakte":
            return self._kontakte(request, token)
        if path == "/station":
            return self._station(request, token)
        if path == "/talkgroups":
            return self._talkgroups(request, token)
        if path == "/audio":
            return self._audio(request, token)
        if path == "/bedienung":
            return self._bedienung(request, token)
        if path == "/fm":
            return self._fm(request, token)
        if path == "/system":
            return self._system(request, token)
        if path == "/codec":
            return self._codec(request, token)
        if path == "/diagnose":
            return self._diagnose(request, token)
        if path == "/einrichtung":
            return self._render(pages.assistant_page(self._assistant_steps()))
        return self._render(pages.page("Nicht gefunden", "<p>Diese Seite gibt es nicht.</p>"), status=404)

    # ----------------------------------------------------------- Anmeldung
    def _login(self, request: Request) -> Response:
        if request.method != "POST":
            return Response(location="/")
        first_time = request.form.get("first_time") == "1"
        password = request.form.get("password", "")
        if not self._auth.is_configured() or first_time:
            if password != request.form.get("password2", ""):
                return self._render(pages.login_page("", "Die Kennwörter stimmen nicht überein.", first_time=True))
            try:
                self._auth.set_password(password)
            except ValueError as error:
                return self._render(pages.login_page("", str(error), first_time=True))
            return self._start_session()
        if self._auth.verify(password):
            return self._start_session()
        return self._render(pages.login_page("", "Falsches Kennwort."))

    def _start_session(self) -> Response:
        token = self._sessions.create()
        response = Response(location="/")
        response.set_cookie = token
        return response

    def _logout(self, token: str | None) -> Response:
        self._sessions.destroy(token)
        response = Response(location="/")
        response.clear_cookie = True
        return response

    # ------------------------------------------------------------ Seiten
    def _overview(self, request: Request) -> Response:
        station = self._station_factory(self.project_root)
        items: list[tuple[str, str]] = [("CarenDMR-Version", __version__)]
        try:
            config = station.load()
            items.append(("DMR-Station", "eingerichtet"))
            items.append(("Rufzeichen", config.callsign or "—"))
            items.append(("DMR-ID", str(config.dmr_id) if config.dmr_id else "—"))
            items.append(("Server", f"{config.host}:{config.port}"))
        except Exception:
            items.append(("DMR-Station", "noch nicht eingerichtet"))
        return self._render(pages.overview_page(items))

    # ------------------------------------------------------- Diagnose (0.2.1.310)
    def _radio_state(self) -> tuple[str, str] | None:
        if self._receive_service is None:
            return None
        try:
            snapshot = self._receive_service.state_store.get()
        except Exception:
            return None
        state = getattr(snapshot, "state", "")
        state = str(getattr(state, "value", state) or "")
        return state, str(getattr(snapshot, "message", "") or "")

    def _diagnose(self, request: Request, token: str | None) -> Response:
        from carendmr.box import diagnostics

        csrf = self._sessions.csrf_token(token) or ""
        maintenance = self._maintenance
        message = ""
        if request.method == "POST":
            if not self._sessions.check_csrf(token, request.form.get("csrf")):
                return self._render(pages.page("Diagnose", pages.error_box(
                    "Sitzung abgelaufen. Bitte die Seite neu laden.")))
            if request.form.get("aktion") == "wartung_beenden" and maintenance is not None:
                maintenance.end_remote()
                message = "Fernwartung beendet. Die Box verbindet den Funk wieder."
        elif request.form.get("log") == "1":
            response = Response(body=diagnostics.log_file(self.project_root))
            response.content_type = "text/plain; charset=utf-8"
            response.download_name = "carendmr-box.log"
            return response
        elif request.form.get("ping") == "1":
            response = Response(body="ok")
            response.content_type = "text/plain; charset=utf-8"
            return response
        if self._diagnostics is not None:
            rows = list(self._diagnostics())
        else:
            rows = diagnostics.collect(self.project_root, radio=self._radio_state())
        if maintenance is not None:
            rows.extend(maintenance.summary())
        active = bool(maintenance is not None and maintenance.reachable)
        return self._render(pages.diagnose_page(
            rows, diagnostics.log_tail(self.project_root), csrf,
            maintenance_active=active, message=message))

    # ------------------------------------------------------- Monitor/Kontakte
    def _contacts(self):
        if self._contacts_factory is not None:
            return self._contacts_factory(self.project_root)
        if self._receive_service is not None:
            return self._receive_service.contacts
        from carendmr.application.contact_service import ContactService

        return ContactService(self.project_root)

    def _history(self):
        if self._history_factory is not None:
            return self._history_factory(self.project_root)
        if self._receive_service is not None:
            return self._receive_service.history
        from carendmr.application.qso_history_service import QsoHistoryService

        return QsoHistoryService(self.project_root)

    def _current_call(self):
        if self._receive_service is None:
            return None
        try:
            return self._receive_service.state_store.get().current_call
        except Exception:
            return None

    def _monitor_data(self) -> dict:
        from carendmr.box.keypad.actions import spoken_ago, spoken_station

        current = self._current_call()
        cur = None
        if current is not None:
            contact = getattr(current, "contact", None)
            identity = contact.spoken_identity if contact else f"DMR-ID {current.source_id}"
            cur = {
                "identity": identity,
                "talkgroup": current.talkgroup,
                "timeslot": current.timeslot,
                "seconds": int(getattr(current, "elapsed_seconds", 0.0)),
            }
        recent = []
        try:
            entries = self._history().list_recent(10)
        except Exception:
            entries = ()
        for entry in entries:
            recent.append({
                "identity": spoken_station(entry.callsign, entry.name, entry.country, entry.source_id),
                "talkgroup": entry.talkgroup,
                "when": spoken_ago(entry.ended_at),
            })
        return {"current": cur, "recent": recent}

    def _monitor(self, request: Request) -> Response:
        data = self._monitor_data()
        if request.form.get("data") == "1":
            import json

            response = Response(body=json.dumps(data))
            response.content_type = "application/json; charset=utf-8"
            return response
        return self._render(pages.monitor_page(data["current"], data["recent"]))

    def _kontakte(self, request: Request, token: str | None) -> Response:
        csrf = self._sessions.csrf_token(token) or ""
        contacts = self._contacts()

        def show(error: str = "", message: str = "") -> Response:
            info = contacts.info()
            return self._render(pages.contacts_page(
                info.record_count, info.updated_at, csrf, error=error, message=message))

        if request.method != "POST":
            return show()
        if not self._sessions.check_csrf(token, request.form.get("csrf")):
            return show(error="Sitzung abgelaufen. Bitte erneut absenden.")
        if request.form.get("aktion") == "update":
            try:
                count, updated_at = contacts.update()
            except Exception as error:  # Download/Netz meldet Klartext
                return show(error=f"Aktualisierung fehlgeschlagen: {error}")
            return show(message=f"{count} Kontakte geladen (Stand {updated_at}).")
        return show(error="Unbekannte Aktion.")

    def _station(self, request: Request, token: str | None) -> Response:
        station = self._station_factory(self.project_root)
        draft = station.draft()
        password_set = bool(draft.get("password"))
        csrf = self._sessions.csrf_token(token) or ""
        if request.method != "POST":
            return self._render(pages.station_page(_visible(draft), csrf, password_set=password_set))

        if not self._sessions.check_csrf(token, request.form.get("csrf")):
            return self._render(pages.station_page(
                _visible(draft), csrf, error="Sitzung abgelaufen. Bitte erneut absenden.",
                password_set=password_set,
            ))

        submitted = _read_form(request.form, draft)
        values = _visible(submitted)
        action = request.form.get("aktion", "speichern")
        try:
            config = station.build_config(**submitted)
        except ValueError as error:
            return self._render(pages.station_page(values, csrf, error=str(error),
                                                   password_set=password_set))
        if action == "test":
            try:
                message = self._run_test(config)
            except Exception as error:  # Verbindungstest meldet Klartext
                return self._render(pages.station_page(values, csrf, error=str(error),
                                                       password_set=password_set))
            return self._render(pages.station_page(values, csrf, message=message,
                                                   password_set=bool(submitted["password"])))
        try:
            station.save_station(**submitted)
        except ValueError as error:
            return self._render(pages.station_page(values, csrf, error=str(error),
                                                   password_set=password_set))
        return self._render(pages.station_page(
            _visible(station.draft()), csrf, message="Station gespeichert.",
            password_set=bool(submitted["password"]),
        ))

    def _talkgroups(self, request: Request, token: str | None) -> Response:
        from carendmr.box.favorites import BoxChannel, BoxFavoritesError, BoxFavoritesService
        from carendmr.box.ysf_favorites import NETWORKS

        service = self._favorites_factory(self.project_root)
        network = request.form.get("netz", "dmr")
        if network not in NETWORKS:
            network = "dmr"
        csrf = self._sessions.csrf_token(token) or ""
        bm_query = " ".join(str(request.form.get("bm", "")).split())[:40] if network == "dmr" else ""

        def show(error: str = "", message: str = "", edit=None, focus=None) -> Response:
            return self._render(pages.favorites_page(
                network, service.favorites(network), service.hotlist(network),
                csrf, error=error, message=message, edit=edit, focus=focus,
                brandmeister=self._brandmeister_view(network, bm_query, service),
                ysf=self._ysf_view(network),
            ))

        if request.method != "POST":
            if request.form.get("export") == "1":
                response = Response(body=service.export_network(network))
                response.content_type = "application/json; charset=utf-8"
                response.download_name = f"carendmr-favoriten-{network}.json"
                return response
            edit = None
            raw_edit = str(request.form.get("edit", "")).strip()
            if raw_edit:
                try:
                    index = int(raw_edit)
                except ValueError:
                    index = -1
                favorites = service.favorites(network)
                if 0 <= index < len(favorites):
                    edit = (index, favorites[index])
            return show(edit=edit)

        if not self._sessions.check_csrf(token, request.form.get("csrf")):
            return show(error="Sitzung abgelaufen. Bitte erneut absenden.")

        action = request.form.get("aktion", "")
        try:
            if action in ("ysf_add", "ysf_refresh"):
                if network != "ysf":
                    raise BoxFavoritesError("Räume gibt es nur im YSF-Netz.")
                message = self._ysf_action(service, action, request.form)
            elif action in ("bm_add", "bm_refresh"):
                if network != "dmr":
                    raise BoxFavoritesError("BrandMeister-Talkgroups gibt es nur für DMR.")
                message = self._brandmeister_action(service, action, request.form)
            else:
                message = self._favorites_action(service, network, action, request.form)
        except BoxFavoritesError as error:
            return show(error=str(error))
        return show(message=message, focus=_moved_focus(action, request.form,
                                                        len(service.favorites(network))))

    def _brandmeister_view(self, network: str, query: str, service) -> dict | None:
        """Daten für den Abschnitt „Aus BrandMeister übernehmen“ (nur DMR)."""
        if network != "dmr":
            return None
        from carendmr.box.talkgroup_names import search_talkgroups

        names_service = self._talkgroup_names_factory(self.project_root)
        # Ohne Suchbegriff nichts herunterladen – die Seite soll sofort da sein.
        names = names_service.catalog() if query else names_service.stored()
        hits, total = search_talkgroups(names, query) if query else ([], 0)
        from carendmr.application.channel_rules import required_call_type

        keys = {fav.key("dmr") for fav in service.favorites("dmr")}
        present = {tg for tg, _ in hits if (tg, 2, required_call_type(tg, "group")[0]) in keys}
        return {
            "query": query, "hits": hits, "total": total, "count": len(names),
            "stored_at": names_service.stored_at(), "present": present,
        }

    def _ysf_view(self, network: str) -> dict | None:
        """Daten für YSF-Favoriten: Reflektor 26200 und seine Räume (nur YSF)."""
        if network != "ysf":
            return None
        from carendmr.box.ysf_favorites import YSF_DEFAULT_REFLECTOR

        book = self._ysf_rooms_factory(self.project_root)
        try:
            # Einmal laden (höchstens wenige Sekunden), danach 30 Tage aus der Datei.
            rooms = book.rooms(YSF_DEFAULT_REFLECTOR)
        except Exception as error:
            rooms = ()
            book.error = str(error)
        named = tuple(r for r in rooms if r.name and r.name != f"DGID {r.dgid}")
        return {"reflector": YSF_DEFAULT_REFLECTOR, "rooms": named,
                "error": getattr(book, "error", "")}

    def _ysf_action(self, service, action: str, form: dict) -> str:
        from carendmr.box.favorites import BoxFavoritesError
        from carendmr.box.ysf_favorites import YSF_DEFAULT_REFLECTOR, BoxYsfChannel

        book = self._ysf_rooms_factory(self.project_root)
        if action == "ysf_refresh":
            try:
                book.path.unlink(missing_ok=True)
            except OSError:
                pass
            rooms = book.rooms(YSF_DEFAULT_REFLECTOR)
            if not rooms:
                raise BoxFavoritesError(
                    f"Raumliste konnte nicht geladen werden ({book.error or 'kein Internet?'}).")
            return f"Raumliste neu geladen: {len(rooms)} Räume."
        names = {r.dgid: r.name for r in book.cached(YSF_DEFAULT_REFLECTOR)}
        selected = sorted({int(key[5:]) for key, value in form.items()
                           if key.startswith("room_") and value and key[5:].isdigit()})
        if not selected:
            raise BoxFavoritesError("Kein Raum angekreuzt.")
        added: list[str] = []
        skipped: list[str] = []
        for room in selected:
            name = str(names.get(room, "") or "").strip()
            try:
                service.add_favorite("ysf", BoxYsfChannel(YSF_DEFAULT_REFLECTOR, name, room))
                added.append(str(room))
            except BoxFavoritesError:
                skipped.append(str(room))
        parts = [f"{len(added)} {'Raum' if len(added) == 1 else 'Räume'} übernommen "
                 f"({', '.join(added)})." if added else "Nichts übernommen."]
        if skipped:
            parts.append(f"Schon in der Liste: {', '.join(skipped)}.")
        return " ".join(parts)

    def _brandmeister_action(self, service, action: str, form: dict) -> str:
        from carendmr.box.favorites import BoxChannel, BoxFavoritesError
        from carendmr.application.channel_rules import required_call_type

        names_service = self._talkgroup_names_factory(self.project_root)
        if action == "bm_refresh":
            try:
                count = names_service.refresh_now()
            except Exception as error:  # kein Internet o. Ä. – alte Liste bleibt
                raise BoxFavoritesError(
                    f"BrandMeister-Liste konnte nicht geladen werden ({error}). "
                    "Die bisher gespeicherte Liste gilt weiter.") from error
            return f"BrandMeister-Liste neu geladen: {count} Talkgroups."

        selected: list[int] = []
        for key, value in form.items():
            if key.startswith("tg_") and value and key[3:].isdigit():
                selected.append(int(key[3:]))
        if not selected:
            raise BoxFavoritesError("Keine Talkgroup angekreuzt.")
        names = names_service.stored()
        added: list[str] = []
        skipped: list[str] = []
        for talkgroup in sorted(set(selected)):
            name = str(names.get(str(talkgroup), "")).strip()
            try:
                call_type, _ = required_call_type(talkgroup, "group")  # 9990 Papagei → privat
                service.add_favorite("dmr", BoxChannel(talkgroup, name, 2, call_type))
                added.append(str(talkgroup))
            except BoxFavoritesError:
                skipped.append(str(talkgroup))
        parts = []
        if added:
            parts.append(f"{len(added)} {'Favorit' if len(added) == 1 else 'Favoriten'} übernommen "
                         f"({', '.join(added)}).")
        else:
            parts.append("Nichts übernommen.")
        if skipped:
            parts.append(f"Schon in der Liste: {', '.join(skipped)}.")
        return " ".join(parts)

    @staticmethod
    def _favorites_action(service, network: str, action: str, form: dict) -> str:
        from carendmr.box.favorites import BoxChannel, BoxFavoritesError

        def to_int(name: str) -> int:
            raw = str(form.get(name, "")).strip()
            try:
                return int(raw)
            except ValueError as error:
                raise BoxFavoritesError(f"„{name}“ muss eine Zahl sein.") from error

        def make_channel():
            if network == "ysf":   # Reflektor + Raum (0.2.1.353)
                from carendmr.box.ysf_favorites import BoxYsfChannel

                room = to_int("room") if str(form.get("room", "")).strip() else 0
                return BoxYsfChannel(to_int("talkgroup"), form.get("name", ""), room)
            return BoxChannel(
                talkgroup=to_int("talkgroup"),
                name=form.get("name", ""),
                timeslot=int(form.get("timeslot", 2) or 2),
                call_type=form.get("call_type", "group"),
            )

        if action == "add":
            channel = make_channel()
            service.add_favorite(network, channel)
            return "Favorit hinzugefügt."
        if action == "update":
            channel = make_channel()
            service.update_favorite(network, to_int("index"), channel)
            return "Favorit geändert."
        if action == "remove":
            service.remove_favorite(network, to_int("index"))
            return "Favorit entfernt."
        if action == "up":
            service.move_favorite(network, to_int("index"), -1)
            return "Verschoben."
        if action == "down":
            service.move_favorite(network, to_int("index"), +1)
            return "Verschoben."
        if action == "reorder":
            raw = str(form.get("order", "")).strip()
            try:
                order = [int(part) for part in raw.split(",") if part != ""]
            except ValueError as error:
                raise BoxFavoritesError("Ungültige Reihenfolge.") from error
            service.reorder(network, order)
            return "Reihenfolge gespeichert."
        if action == "assign":
            service.assign_hotlist(network, to_int("slot"), to_int("favorite"))
            return f"Auf Platz {form.get('slot')} gelegt."
        if action == "clear_slot":
            service.clear_hotlist(network, to_int("slot"))
            return f"Platz {form.get('slot')} geleert."
        if action == "import":
            added = service.import_network(
                network, form.get("import_text", ""), replace_existing=form.get("replace") == "1"
            )
            return f"{added} Favoriten geladen."
        raise BoxFavoritesError("Unbekannte Aktion.")

    def _audio(self, request: Request, token: str | None) -> Response:
        from carendmr.box.audio_settings import BoxAudioSettings, BoxAudioSettingsError

        levels = BoxAudioSettings(self.project_root)
        csrf = self._sessions.csrf_token(token) or ""

        inputs: list = []
        outputs: list = []
        current_in = current_out = None
        devices_ok = True
        audio = None
        if self._audio_factory is not None:
            try:
                audio = self._audio_factory(self.project_root)
                inputs, outputs = audio.scan()
                # Gespeicherte Auswahl bevorzugt anzeigen (nicht das Standardgerät).
                saved_in, saved_out = (
                    audio.saved_keys() if hasattr(audio, "saved_keys") else (None, None))
                current_in, current_out = audio.current_keys()
                current_in = saved_in or current_in
                current_out = saved_out or current_out
            except Exception:
                devices_ok = False
        else:
            devices_ok = False

        def show(error: str = "", message: str = "") -> Response:
            return self._render(pages.audio_page(
                inputs, outputs, current_in, current_out,
                levels.output_volume_percent(), levels.microphone_gain_percent(),
                csrf, boost_db=levels.tx_input_gain_db(),
                error=error, message=message, devices_available=devices_ok,
                agc_enabled=levels.agc_enabled(),
            ))

        if request.method != "POST":
            return show()
        if not self._sessions.check_csrf(token, request.form.get("csrf")):
            return show(error="Sitzung abgelaufen. Bitte erneut absenden.")

        action = request.form.get("aktion", "")
        try:
            if action == "save_levels":
                # Ein einziger Mikrofon-Regler: „Mikrofon-Lautstärke (dB)".
                # Der reine Abschwäch-Pegel in Prozent bleibt intern auf 100.
                agc = request.form.get("agc") == "1"
                levels.save(
                    output_volume_percent=request.form.get("volume", "100"),
                    microphone_gain_percent=100,
                    tx_input_gain_db=request.form.get("boost", "0"),
                    agc_enabled=agc,
                )
                # Läuft der Funk, sofort umschalten (sonst beim nächsten Start wirksam).
                if self._receive_service is not None:
                    try:
                        self._receive_service.set_agc_enabled(agc)
                    except Exception:
                        pass
                return show(message="Lautstärke gespeichert.")
            if audio is None:
                return show(error="Audiogeräte sind hier nicht verfügbar.")
            if action == "save_devices":
                audio.save(request.form.get("input", ""), request.form.get("output", ""))
                current_in = request.form.get("input", "")
                current_out = request.form.get("output", "")
                return show(message="Geräte gespeichert.")
            if action == "test":
                try:
                    audio.play_test_tone(request.form.get("output", ""))
                except Exception as error:
                    return show(error="Probeton nicht möglich: Das Gerät ist belegt oder "
                                "unterstützt die Rate nicht. Läuft gleichzeitig „main.py --box“? "
                                f"Dann zuerst beenden. ({error})")
                return show(message="Probeton abgespielt.")
        except (BoxAudioSettingsError, ValueError) as error:
            return show(error=str(error))
        return show(error="Unbekannte Aktion.")

    def _bedienung(self, request: Request, token: str | None) -> Response:
        from carendmr.box.keypad.config import load_keypad_config, save_behavior

        csrf = self._sessions.csrf_token(token) or ""

        def current() -> dict:
            config = load_keypad_config(self.project_root)
            return {
                "signal_before_tx": config.behavior.signal_before_tx,
                "signal_after_tx": config.behavior.signal_after_tx,
                "talkgroup_announce": config.behavior.talkgroup_announce,
                "volume_levels": config.behavior.volume_levels,
                "espeak_wpm": config.tts.espeak_wpm,
                "callsign_announce": "alphabet" if config.behavior.callsign_phonetic else "kurzform",
                "contact_update_days": config.behavior.contact_update_days,
                "second_network": config.behavior.second_network,
            }

        def show(values: dict | None = None, error: str = "", message: str = "") -> Response:
            return self._render(pages.bedienung_page(
                values if values is not None else current(), csrf, error=error, message=message))

        if request.method != "POST":
            return show()
        if not self._sessions.check_csrf(token, request.form.get("csrf")):
            return show(error="Sitzung abgelaufen. Bitte erneut absenden.")

        form = request.form
        values = {
            "signal_before_tx": form.get("signal_before_tx") == "1",
            "signal_after_tx": form.get("signal_after_tx") == "1",
            "talkgroup_announce": form.get("talkgroup_announce", "name_nummer"),
            "volume_levels": form.get("volume_levels", "10"),
            "espeak_wpm": form.get("espeak_wpm", "160"),
            "callsign_announce": form.get("rufzeichen_ansage", "alphabet"),
            "contact_update_days": form.get("kontakt_update_tage", "7"),
            "second_network": form.get("zweites_netz", "ysf"),
        }
        try:
            save_behavior(self.project_root, **values)
        except ValueError as error:
            return show(values=values, error=str(error))
        return show(message='Bedienung gespeichert. Signaltöne, Talkgroup- und '
                            'Rufzeichen-Ansage, Lautstärke-Stufen und das zweite Netz wirken sofort; '
                            'das Ansagetempo und der Kontakt-Update-Rhythmus nach '
                            '„System → Betrieb neu starten“.')

    def _fm(self, request: Request, token: str | None) -> Response:
        from carendmr.svxreflector.config import (
            SOFTWARE_NAME, FmConfigError, FmFunknetzConfig, fm_draft, save_fm_config,
        )

        draft = fm_draft(self.project_root)
        csrf = self._sessions.csrf_token(token) or ""

        def visible() -> dict:
            shown = dict(draft)
            shown.pop("key_set", None)
            return shown

        def show(error: str = "", message: str = "", values: dict | None = None) -> Response:
            return self._render(pages.fm_page(
                values if values is not None else visible(), csrf,
                error=error, message=message, key_set=draft.get("key_set", False),
            ))

        if request.method != "POST":
            return show()
        if not self._sessions.check_csrf(token, request.form.get("csrf")):
            return show(error="Sitzung abgelaufen. Bitte erneut absenden.")

        form = request.form
        values = {
            "callsign": form.get("callsign", "").strip().upper(),
            "host": form.get("host", draft["host"]).strip(),
            "software_name": SOFTWARE_NAME,  # fest (0.2.1.364), Formularwert zählt nicht
        }
        try:
            port = int(form.get("port", draft["port"]) or draft["port"])
            talkgroup = int(form.get("talkgroup", draft["talkgroup"]) or draft["talkgroup"])
        except ValueError:
            values.update({"port": form.get("port", ""), "talkgroup": form.get("talkgroup", "")})
            return show(error="Port und Talkgroup müssen Zahlen sein.", values=values)
        values.update({"port": port, "talkgroup": talkgroup})

        action = form.get("aktion", "speichern")
        key = form.get("auth_key", "")
        try:
            if action == "test":
                effective_key = key.strip() or self._fm_stored_key()
                config = FmFunknetzConfig(
                    callsign=values["callsign"], auth_key=effective_key, host=values["host"],
                    port=port, talkgroup=talkgroup, software_name=values["software_name"],
                )
                config.validate()
                message = self._run_fm_test(config)
                return show(message=message, values=values)
            save_fm_config(
                self.project_root, callsign=values["callsign"], auth_key=key,
                host=values["host"], port=port, talkgroup=talkgroup,
                software_name=values["software_name"],
                monitor_talkgroups=tuple(draft.get("monitor_talkgroups", [])),
            )
        except (FmConfigError, ValueError) as error:
            return show(error=str(error), values=values)
        except Exception as error:  # Verbindungstest meldet Klartext
            return show(error=str(error), values=values)
        new_draft = fm_draft(self.project_root)
        return self._render(pages.fm_page(
            {k: v for k, v in new_draft.items() if k != "key_set"}, csrf,
            message="FM-Zugang gespeichert.", key_set=new_draft.get("key_set", False),
        ))

    def _codec_service(self):
        if self._codec_factory is not None:
            return self._codec_factory(self.project_root)
        from carendmr.application.codec_setup_service import CodecSetupService

        return CodecSetupService(self.project_root)

    def _codec(self, request: Request, token: str | None) -> Response:
        from carendmr.application.codec_setup_service import (
            MANIFEST_FILE, SETUP_HINT, CodecSetupError, CodecState,
        )

        csrf = self._sessions.csrf_token(token) or ""
        service = self._codec_service()

        def show(error: str = "", message: str = "") -> Response:
            report = service.status()
            installed = None
            manifest = Path(service.firmware_path).parent / MANIFEST_FILE
            if report.ready and manifest.is_file():
                import json

                try:
                    installed = json.loads(manifest.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    installed = None
            # Der Hinweis aufs Hauptfenster gilt nur am PC.
            status = report.message.replace(SETUP_HINT, "").strip()
            return self._render(pages.codec_page(
                report.ready, status, installed, csrf, error=error, message=message,
                bridge_missing=report.state == CodecState.BRIDGE_MISSING))

        if request.method != "POST":
            return show()
        if not self._sessions.check_csrf(token, request.form.get("csrf")):
            return show(error="Sitzung abgelaufen. Bitte erneut absenden.")
        action = request.form.get("aktion", "")
        try:
            if action == "download":
                report = service.download_and_install()
                if not report.ready:
                    return show(error=report.message)
                return show(message="Sprach-Codec eingerichtet. Wirksam nach „System → Betrieb neu starten“.")
            if action == "remove":
                service.remove_files()
                return show(message="Codec-Dateien entfernt.")
        except CodecSetupError as error:
            return show(error=str(error))
        except Exception as error:  # Download/Netz meldet Klartext
            return show(error=f"Einrichtung fehlgeschlagen: {error}")
        return show(error="Unbekannte Aktion.")

    def _system(self, request: Request, token: str | None) -> Response:
        csrf = self._sessions.csrf_token(token) or ""

        def show(error: str = "", message: str = "") -> Response:
            return self._render(pages.system_page(csrf, error=error, message=message))

        if request.method != "POST":
            if request.form.get("backup") == "1":
                from carendmr.box.backup import backup_json

                response = Response(body=backup_json(self.project_root))
                response.content_type = "application/json; charset=utf-8"
                response.download_name = "carendmr-box-sicherung.json"
                return response
            return show()
        if not self._sessions.check_csrf(token, request.form.get("csrf")):
            return show(error="Sitzung abgelaufen. Bitte erneut absenden.")

        action = request.form.get("aktion", "")
        if action in ("update_check", "update_install"):
            from carendmr.box.updater import BoxUpdater, UpdateError

            updater = (self._updater_factory or BoxUpdater)(self.project_root)
            try:
                if action == "update_check":
                    info = updater.check()
                    if not info.update_available:
                        return show(message=f"Die Box ist aktuell (Version {info.installed}).")
                    note = getattr(info, "note", "")
                    return self._render(pages.system_page(
                        csrf, message=(f"Update verfügbar: {info.available} (installiert "
                                       f"{info.installed}, {info.behind} Änderungen)."
                                       + (f" {note}" if note else "")),
                        update_available=True))
                text = updater.install()
            except UpdateError as error:
                return show(error=str(error))
            if text.startswith("Update von"):
                (self._restart_later or _restart_service_later)()
                text += " Der Betrieb startet in wenigen Sekunden neu; danach die Seite neu laden."
            return show(message=text)
        if action == "restore":
            from carendmr.box.backup import BackupError, has_secret, parse_backup, restore_backup

            try:
                restored = restore_backup(self.project_root,
                                          parse_backup(request.form.get("backup_text", "")))
            except BackupError as error:
                return show(error=str(error))
            except Exception as error:  # Favoriten/Audio melden Klartext
                return show(error=f"Sicherung nicht eingespielt: {error}")
            notes = []
            if "DMR-Station" in restored and not has_secret(self.project_root, "station"):
                notes.append("Bitte unter „Station“ das BrandMeister-Passwort eintragen.")
            if "FM-Zugang" in restored and not has_secret(self.project_root, "fm"):
                notes.append("Bitte unter „FM-Funknetz“ den Key eintragen.")
            text = f"Sicherung eingespielt: {', '.join(restored)}. "
            text += " ".join(notes)
            text += " Wirksam nach „Betrieb neu starten“."
            return show(message=text.strip())
        if action == "change_password":
            if not self._auth.verify(request.form.get("old", "")):
                return show(error="Das aktuelle Kennwort ist falsch.")
            new1 = request.form.get("new1", "")
            if new1 != request.form.get("new2", ""):
                return show(error="Die neuen Kennwörter stimmen nicht überein.")
            try:
                self._auth.set_password(new1)
            except ValueError as error:
                return show(error=str(error))
            return show(message="Verwaltungskennwort geändert.")
        if action in ("reboot", "shutdown", "restart_service"):
            from carendmr.box.system_control import SystemControlError

            try:
                message = (self._system_action or self._default_system_action)(action)
            except SystemControlError as error:
                return show(error=str(error))
            return show(message=message)
        return show(error="Unbekannte Aktion.")

    @staticmethod
    def _default_system_action(action: str) -> str:
        from carendmr.box import system_control

        if action == "reboot":
            return system_control.reboot()
        if action == "restart_service":
            return system_control.restart_service()
        return system_control.shutdown()

    def _assistant_steps(self) -> list[tuple[str, str, bool]]:
        return [
            ("Verwaltungskennwort", "/system", self._auth.is_configured()),
            ("DMR-Station", "/station", self._step_station_done()),
            ("Sprach-Codec", "/codec", self._step_codec_done()),
            ("Audio", "/audio", (self.project_root / "config" / "audio.local.json").is_file()),
            ("FM-Funknetz", "/fm", self._step_fm_done()),
            ("Talkgroups und Favoriten", "/talkgroups", self._step_favorites_done()),
        ]

    def _step_station_done(self) -> bool:
        try:
            return bool(self._station_factory(self.project_root).load().callsign)
        except Exception:
            return False

    def _step_codec_done(self) -> bool:
        try:
            return bool(self._codec_service().status().ready)
        except Exception:
            return False

    def _step_fm_done(self) -> bool:
        from carendmr.svxreflector.config import fm_draft

        draft = fm_draft(self.project_root)
        return bool(draft.get("key_set")) and bool(draft.get("callsign"))

    def _step_favorites_done(self) -> bool:
        from carendmr.box.favorites import NETWORKS

        service = self._favorites_factory(self.project_root)
        return any(service.favorites(network) for network in NETWORKS)

    def _fm_stored_key(self) -> str:
        import json

        from carendmr.svxreflector.config import config_path

        path = config_path(self.project_root)
        if not path.is_file():
            return ""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return str(data.get("auth_key", "")).strip() if isinstance(data, dict) else ""
        except (OSError, ValueError):
            return ""

    def _run_fm_test(self, config) -> str:
        if self._fm_test is not None:
            return self._fm_test(config)
        from carendmr.svxreflector.client import Connected, SvxReflectorClient

        events: list = []
        client = SvxReflectorClient(config, events.append)
        try:
            connected = client.connect()
        finally:
            client.close()
        if isinstance(connected, Connected):
            return f"Verbindungstest erfolgreich: angemeldet als {config.callsign}, Talkgroup {connected.talkgroup}."
        return "Verbindungstest erfolgreich."

    def _run_test(self, config) -> str:
        if self._test_login is not None:
            return self._test_login(config)
        from carendmr.application.station_settings_service import StationSettingsService

        return StationSettingsService.test_login(config)

    # ------------------------------------------------------------ Technik
    @staticmethod
    def _render(body: str, *, status: int = 200) -> Response:
        return Response(body=body, status=status)


def _restart_service_later(delay: float = 3.0) -> None:
    import threading

    from carendmr.box import system_control

    def run() -> None:
        try:
            system_control.restart_service()
        except Exception:
            pass

    timer = threading.Timer(delay, run)
    timer.daemon = True
    timer.start()


def _moved_focus(action: str, form: dict, count: int) -> tuple[int, str] | None:
    """Nach ▲/▼ den Knopf des verschobenen Favoriten an seiner neuen Stelle fokussieren."""
    if action not in ("up", "down") or count <= 0:
        return None
    try:
        index = int(str(form.get("index", "")).strip())
    except ValueError:
        return None
    new = index - 1 if action == "up" else index + 1
    new = max(0, min(count - 1, new))
    return new, action


def _read_form(form: dict, draft: dict) -> dict:
    """Formularwerte in die Argumente von ``build_config``/``save_station``."""
    def number(name: str, fallback) -> int:
        raw = str(form.get(name, "")).strip()
        if not raw:
            return int(fallback or 0)
        try:
            return int(raw)
        except ValueError as error:
            raise ValueError(f"„{name}“ muss eine Zahl sein.") from error

    password = form.get("password", "")
    if not password:  # leer lassen = bestehendes Passwort behalten
        password = draft.get("password", "")
    return {
        "callsign": form.get("callsign", "").strip(),
        "dmr_id": number("dmr_id", draft.get("dmr_id", 0)),
        "password": password,
        "location": form.get("location", "").strip(),
        "host": form.get("host", draft.get("host", "")).strip(),
        "port": number("port", draft.get("port", 62031)),
        "latitude": float(draft.get("latitude", 0.0) or 0.0),
        "longitude": float(draft.get("longitude", 0.0) or 0.0),
    }


def _visible(values: dict) -> dict:
    """Werte fürs Formular – ohne das Passwort (wird nie angezeigt)."""
    shown = dict(values)
    shown.pop("password", None)
    shown.pop("latitude", None)
    shown.pop("longitude", None)
    return shown
