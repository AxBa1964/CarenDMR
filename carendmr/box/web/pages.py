"""Barrierefreie HTML-Bausteine der Box-Web-App (ADR-0014).

Schlichtes, semantisches HTML: Überschriften, beschriftete Felder, Fehler als
Text am Anfang, ohne Maus bedienbar, funktioniert ohne JavaScript. Kein
externes CSS oder Skript.
"""
from __future__ import annotations

from html import escape

_STYLE = """
:root{
  color-scheme: light dark;
  --bg:#eef1f5; --card:#ffffff; --text:#1a2230; --muted:#5b6676;
  --accent:#0d7d74; --accent-text:#ffffff; --border:#d4dae2;
  --error-bg:#fdecea; --error-bd:#b3261e; --error-tx:#611a15;
  --ok-bg:#e7f4e4; --ok-bd:#1b7a32; --ok-tx:#14341a;
  --radius:12px; --shadow:0 1px 3px rgba(16,24,40,.09),0 1px 2px rgba(16,24,40,.06);
}
@media (prefers-color-scheme: dark){
  :root{
    --bg:#0f1621; --card:#17202c; --text:#e7edf4; --muted:#9aa7b6;
    --accent:#2bb3a6; --accent-text:#07221f; --border:#2a3745;
    --error-bg:#3b1513; --error-bd:#e06a63; --error-tx:#f8d7d5;
    --ok-bg:#16311a; --ok-bd:#4fae5e; --ok-tx:#d6f0d2;
  }
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.55;
  margin:0;background:var(--bg);color:var(--text);padding:0 16px 48px}
a{color:var(--accent)}
pre.log{white-space:pre-wrap;word-break:break-word;max-height:28rem;overflow:auto;font-size:.82rem;
  background:rgba(0,0,0,.04);padding:10px;border-radius:8px}
.topbar{display:flex;align-items:center;gap:10px;max-width:68rem;margin:0 auto;padding:18px 0 10px}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:1.15rem;color:var(--text)}
.brand svg{width:28px;height:28px;flex:none;color:var(--accent)}
nav{display:flex;flex-wrap:wrap;gap:6px;max-width:68rem;margin:0 auto;
  padding:6px 0 10px;border-bottom:1px solid var(--border)}
nav a{display:inline-block;padding:8px 13px;border-radius:999px;text-decoration:none;
  color:var(--text);background:transparent}
nav a:hover{background:rgba(13,125,116,.12)}
main{max-width:68rem;margin:18px auto 0;background:var(--card);border:1px solid var(--border);
  border-radius:var(--radius);box-shadow:var(--shadow);padding:24px 26px}
h1{font-size:1.6rem;margin:0 0 .4rem}
h2{font-size:1.2rem;margin:1.6rem 0 .25rem;padding-top:1.1rem;border-top:1px solid var(--border)}
h2:first-of-type{border-top:0;padding-top:.25rem}
label{display:block;margin-top:1rem;font-weight:600}
.hint{font-weight:400;color:var(--muted)}
input[type=text],input[type=number],input[type=password],select,textarea{
  width:100%;max-width:34rem;padding:.6rem .7rem;font-size:1rem;margin-top:.35rem;
  border:1px solid var(--border);border-radius:8px;background:var(--card);color:var(--text)}
textarea{max-width:48rem;resize:vertical}
input:focus-visible,select:focus-visible,textarea:focus-visible,
button:focus-visible,a:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
button{margin-top:1.25rem;margin-right:.5rem;padding:.65rem 1.25rem;font-size:1rem;font-weight:600;
  color:var(--accent-text);background:var(--accent);border:1px solid transparent;
  border-radius:8px;cursor:pointer}
button:hover{filter:brightness(1.08)}
form{margin-top:.5rem}
dl{margin-top:1rem;display:grid;grid-template-columns:auto 1fr;gap:.4rem 1.25rem}
dt{font-weight:700;color:var(--muted)}
dd{margin:0}
ol,ul{padding-left:1.3rem}
li{margin:.55rem 0}
.error{border:1px solid var(--error-bd);background:var(--error-bg);color:var(--error-tx);
  padding:.75rem 1rem;border-radius:8px;margin-top:1rem}
.ok{border:1px solid var(--ok-bd);background:var(--ok-bg);color:var(--ok-tx);
  padding:.75rem 1rem;border-radius:8px;margin-top:1rem}
/* Favoriten- und Hotliste als ruhige Tabelle */
table.fav{width:100%;border-collapse:collapse;margin:.6rem 0 .2rem}
table.fav caption{text-align:left;color:var(--muted);font-size:.9rem;padding:.2rem 0 .4rem}
table.fav th{text-align:left;color:var(--muted);font-weight:600;font-size:.88rem;
  padding:.3rem .55rem;border-bottom:1px solid var(--border)}
table.fav td{padding:.45rem .55rem;border-bottom:1px solid var(--border);vertical-align:middle}
table.fav tr:last-child td{border-bottom:0}
table.fav form{margin:0;display:inline}
table.fav select{width:auto;max-width:20rem;margin-top:0;display:inline-block}
.cell-actions{white-space:nowrap;text-align:right;width:1%}
.fav-name{font-weight:600}
.fav-detail{color:var(--muted);font-weight:400}
.drag-handle{cursor:grab;color:var(--muted);width:1.4rem;text-align:center;
  user-select:none;font-size:1.1rem}
tr[draggable]{cursor:default}
tr.dragging{opacity:.45}
.iconbtn{margin:0 0 0 .25rem;padding:.4rem .6rem;font-size:1rem;line-height:1;min-width:2.3rem;
  vertical-align:middle}
.iconbtn.wide{min-width:0;padding:.4rem .8rem}
a.iconbtn{display:inline-block;background:var(--accent);color:var(--accent-text);
  border:1px solid transparent;border-radius:8px;text-decoration:none;text-align:center}
a.iconbtn:hover{filter:brightness(1.08)}
.cancel{margin-left:.8rem}
details{margin-top:1.1rem;border:1px solid var(--border);border-radius:8px;
  padding:0 .85rem;background:var(--card)}
details[open]{padding-bottom:.6rem}
summary{cursor:pointer;font-weight:600;padding:.7rem 0;list-style-position:inside}
.visually-hidden{position:absolute !important;width:1px;height:1px;padding:0;margin:-1px;
  overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
.slider{display:flex;align-items:center;gap:14px;margin-top:.4rem}
.slider input[type=range]{flex:1;max-width:26rem;accent-color:var(--accent);height:1.6rem}
.slider output{font-weight:700;min-width:5rem;color:var(--accent)}
@media (max-width:30rem){main{padding:18px 16px}}
""".strip()

_BRAND_ICON = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
    '<circle cx="12" cy="14" r="3"></circle>'
    '<path d="M7.8 9.8a6 6 0 0 1 8.4 0"></path>'
    '<path d="M5 7a9 9 0 0 1 14 0"></path></svg>'
)


def page(title: str, body: str, *, nav: bool = True) -> str:
    """Rahmen einer Seite. ``title`` erscheint als Titel und als erste H1."""
    header = f'<header class="topbar"><span class="brand">{_BRAND_ICON}CarenDMR-Box</span></header>'
    navigation = (
        '<nav aria-label="Hauptmenü"><a href="/">Übersicht</a>'
        '<a href="/monitor">Monitor</a>'
        '<a href="/station">DMR-Station</a>'
        '<a href="/talkgroups">Talkgroups</a>'
        '<a href="/audio">Audio</a>'
        '<a href="/bedienung">Bedienung</a>'
        '<a href="/fm">FM-Funknetz</a>'
        '<a href="/kontakte">Kontakte</a>'
        '<a href="/codec">Sprach-Codec</a>'
        '<a href="/einrichtung">Einrichtung</a>'
        '<a href="/system">System</a>'
        '<a href="/diagnose">Diagnose</a>'
        '<a href="/abmelden">Abmelden</a></nav>'
        if nav else ""
    )
    return (
        "<!doctype html>\n"
        '<html lang="de">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape(title)} – CarenDMR-Box</title>\n"
        f"<style>{_STYLE}</style>\n</head>\n<body>\n"
        f"{header}\n{navigation}\n<main>\n<h1>{escape(title)}</h1>\n{body}\n</main>\n</body>\n</html>\n"
    )


def error_box(message: str) -> str:
    if not message:
        return ""
    return f'<p class="error" role="alert">{escape(message)}</p>'


def ok_box(message: str) -> str:
    if not message:
        return ""
    return f'<p class="ok" role="status">{escape(message)}</p>'


def _field(
    name: str, label: str, value: str = "", *, kind: str = "text",
    hint: str = "", required: bool = False, inputmode: str = "",
    minimum: int | None = None, maximum: int | None = None,
) -> str:
    attrs = f'type="{kind}" id="{name}" name="{escape(name)}" value="{escape(value)}"'
    if required:
        attrs += " required"
    if inputmode:
        attrs += f' inputmode="{inputmode}"'
    if kind == "number" and minimum is not None:
        attrs += f' min="{minimum}"'
    if kind == "number" and maximum is not None:
        attrs += f' max="{maximum}"'
    if kind == "password":
        attrs += ' autocomplete="new-password"'
    hint_html = f' <span class="hint">{escape(hint)}</span>' if hint else ""
    return (
        f'<label for="{name}">{escape(label)}{hint_html}</label>\n'
        f"<input {attrs}>"
    )


def login_page(csrf: str, error: str = "", *, first_time: bool = False) -> str:
    if first_time:
        intro = (
            "<p>Beim ersten Start legen Sie das Verwaltungskennwort fest. "
            "Damit schützen Sie die Einstellungen der Box.</p>"
        )
        button, title = "Kennwort festlegen", "Erststart"
        extra = _field("password2", "Kennwort wiederholen", kind="password", required=True)
    else:
        intro = "<p>Bitte mit dem Verwaltungskennwort anmelden.</p>"
        button, title = "Anmelden", "Anmelden"
        extra = ""
    body = (
        error_box(error) + intro
        + '<form method="post" action="/anmelden">\n'
        + f'<input type="hidden" name="csrf" value="{escape(csrf)}">\n'
        + f'<input type="hidden" name="first_time" value="{"1" if first_time else "0"}">\n'
        + _field("password", "Verwaltungskennwort", kind="password", required=True)
        + ("\n" + extra if extra else "")
        + f'\n<button type="submit">{button}</button>\n</form>'
    )
    return page(title, body, nav=False)


def overview_page(items: list[tuple[str, str]], *, message: str = "") -> str:
    rows = "\n".join(
        f"<dt>{escape(label)}</dt><dd>{escape(value)}</dd>" for label, value in items
    )
    body = ok_box(message) + f"<dl>\n{rows}\n</dl>"
    return page("Übersicht", body)


def station_page(
    values: dict, csrf: str, *, error: str = "", message: str = "", password_set: bool = False
) -> str:
    pw_hint = "gesetzt – leer lassen, um es zu behalten" if password_set else "noch nicht gesetzt"
    body = (
        error_box(error) + ok_box(message)
        + '<form method="post" action="/station">\n'
        + f'<input type="hidden" name="csrf" value="{escape(csrf)}">\n'
        + _field("callsign", "Rufzeichen", str(values.get("callsign", "")), required=True)
        + "\n" + _field("dmr_id", "DMR-ID", str(values.get("dmr_id", "") or ""),
                        kind="number", required=True, inputmode="numeric")
        + "\n" + _field("password", "Hotspot-Passwort (BrandMeister)", kind="password", hint=pw_hint)
        + "\n" + _field("location", "Standort (Locator)", str(values.get("location", "")),
                        hint="z. B. JO52")
        + "\n" + _field("host", "Server", str(values.get("host", "")))
        + "\n" + _field("port", "Port", str(values.get("port", "")),
                        kind="number", inputmode="numeric")
        + '\n<button type="submit" name="aktion" value="speichern">Speichern</button>\n'
        + '<button type="submit" name="aktion" value="test">Verbindung testen</button>\n'
        + "</form>"
    )
    return page("DMR-Station", body)


def _hidden(csrf: str, network: str) -> str:
    return (
        f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
        f'<input type="hidden" name="netz" value="{escape(network)}">'
    )


# Dünne Hülle: verschiebt Zeilen mit der Maus und schickt die neue Reihenfolge
# als Aktion „reorder" ab. Ohne JavaScript bleiben die ▲/▼-Tasten der Weg –
# die eigentliche Umsortier-Logik liegt serverseitig (BoxFavoritesService.reorder).
_FAV_DRAG_SCRIPT = """
<script>
(function(){
  var body=document.getElementById('fav-rows');
  if(!body) return;
  var dragEl=null;
  body.addEventListener('dragstart',function(e){
    var tr=e.target.closest('tr[draggable]');
    if(!tr){return;}
    dragEl=tr; tr.classList.add('dragging');
    if(e.dataTransfer){e.dataTransfer.effectAllowed='move';
      try{e.dataTransfer.setData('text/plain',tr.getAttribute('data-index'));}catch(err){}}
  });
  body.addEventListener('dragover',function(e){
    if(!dragEl){return;}
    e.preventDefault();
    var tr=e.target.closest('tr[draggable]');
    if(!tr||tr===dragEl){return;}
    var rect=tr.getBoundingClientRect();
    var after=(e.clientY-rect.top)>rect.height/2;
    body.insertBefore(dragEl, after?tr.nextSibling:tr);
  });
  body.addEventListener('dragend',function(){
    if(dragEl){dragEl.classList.remove('dragging');}
    dragEl=null;
  });
  body.addEventListener('drop',function(e){
    e.preventDefault();
    var rows=body.querySelectorAll('tr[draggable]');
    var order=[];
    for(var i=0;i<rows.length;i++){order.push(rows[i].getAttribute('data-index'));}
    document.getElementById('reorder-order').value=order.join(',');
    try{sessionStorage.setItem('favScroll',String(window.scrollY||window.pageYOffset||0));}catch(err){}
    document.getElementById('reorder-form').submit();
  });
})();
</script>
""".strip()


# Scrollposition nach dem Umsortieren halten (0.2.1.192): vor jedem Absenden die
# Position merken, nach dem Laden wiederherstellen; den verschobenen Eintrag
# fokussieren (Tastatur/Screenreader bleiben am selben Favoriten).
_FAV_SCROLL_SCRIPT = """
<script>
(function(){
  try{var y=sessionStorage.getItem('favScroll');
    if(y!==null){sessionStorage.removeItem('favScroll');window.scrollTo(0,parseInt(y,10)||0);}}catch(e){}
  var f=document.querySelector('[data-focus]');
  if(f){try{f.focus({preventScroll:true});}catch(e){f.focus();}}
  document.addEventListener('submit',function(){
    try{sessionStorage.setItem('favScroll',String(window.scrollY||window.pageYOffset||0));}catch(e){}
  },true);
})();
</script>
""".strip()


def favorites_page(
    network: str, favorites, hotlist, csrf: str, *, error: str = "", message: str = "",
    edit=None, focus: tuple[int, str] | None = None, brandmeister: dict | None = None,
    ysf: dict | None = None,
) -> str:
    labels = {"dmr": "DMR", "ysf": "YSF", "fm": "FM-Funknetz"}
    net_label = labels.get(network, network)
    is_dmr = network == "dmr"
    is_ysf = network == "ysf"

    links = " · ".join(
        f'<a href="/talkgroups?netz={key}">zu {escape(label)} wechseln</a>'
        for key, label in labels.items() if key != network)
    switch = f'<p>Netz: <strong>{escape(net_label)}</strong> · {links}</p>'
    rooms = tuple((ysf or {}).get("rooms", ()))

    def room_input(field_id: str, current: int) -> str:
        """Raum (DG-ID) als Liste mit Namen, sonst als Zahlenfeld (0.2.1.353)."""
        if rooms:
            known = {r.dgid for r in rooms}
            options = [f'<option value="0"{" selected" if current == 0 else ""}>ohne Raum</option>']
            for r in rooms:
                sel = " selected" if r.dgid == current else ""
                options.append(f'<option value="{r.dgid}"{sel}>{escape(r.label())}</option>')
            if current and current not in known:
                options.append(f'<option value="{current}" selected>{current}</option>')
            return (f'<label for="{field_id}">Raum (DG-ID)</label>'
                    f'<select id="{field_id}" name="room">{"".join(options)}</select>')
        return _field("room", "Raum (DG-ID)", str(current), kind="number", inputmode="numeric",
                      hint="0–99, 0 = ohne Raum", minimum=0, maximum=99).replace(
                          'id="room"', f'id="{field_id}"').replace('for="room"', f'for="{field_id}"')

    # Bearbeiten-Formular (wenn ein Favorit über das ✎ gewählt wurde)
    edit_html = ""
    if edit is not None:
        e_index, e_ch = edit
        if is_dmr:
            ts_opts = "".join(
                f'<option value="{v}"{" selected" if e_ch.timeslot == v else ""}>{v}</option>'
                for v in (2, 1))
            ct_opts = (
                f'<option value="group"{" selected" if e_ch.call_type == "group" else ""}>Gruppe</option>'
                f'<option value="private"{" selected" if e_ch.call_type == "private" else ""}>privat</option>')
            edit_dmr = (
                '<label for="e_ts">Zeitschlitz</label>'
                f'<select id="e_ts" name="timeslot">{ts_opts}</select>'
                '<label for="e_ct">Rufart</label>'
                f'<select id="e_ct" name="call_type">{ct_opts}</select>')
        elif is_ysf:
            edit_dmr = room_input("e_room", int(e_ch.room or 0))
        else:
            edit_dmr = ""
        edit_html = (
            '<h2>Favorit bearbeiten</h2>\n'
            f'<form method="post" action="/talkgroups">{_hidden(csrf, network)}'
            f'<input type="hidden" name="index" value="{e_index}">'
            + _field("name", "Name", str(e_ch.name), hint="z. B. weltweit")
            + "\n" + _field("talkgroup", "Reflektor" if is_ysf else "Talkgroup",
                            str(e_ch.talkgroup), kind="number", required=True, inputmode="numeric")
            + "\n" + edit_dmr
            + '\n<button type="submit" name="aktion" value="update">Änderung speichern</button>'
            + f'<a href="/talkgroups?netz={network}" class="cancel">Abbrechen</a></form>'
        )

    # Welcher Favorit liegt gerade auf welchem Hotlist-Platz? (für die Vorauswahl)
    index_by_key = {fav.key(network): i for i, fav in enumerate(favorites)}

    def slot_select(slot: int, current_index) -> str:
        placeholder = "" if current_index is not None else " selected"
        options = [
            f'<option value="" disabled hidden{placeholder}>— frei, bitte wählen —</option>'
        ]
        for i, fav in enumerate(favorites):
            sel = " selected" if i == current_index else ""
            options.append(f'<option value="{i}"{sel}>{escape(fav.label())}</option>')
        return (
            f'<label class="visually-hidden" for="fav{slot}">Favorit für Taste {slot}</label>'
            f'<select id="fav{slot}" name="favorite">{"".join(options)}</select>'
        )

    # Hotliste 1–4 als kompakte Tabelle; Auswahlfeld zeigt die aktuelle Belegung.
    if favorites:
        hot_rows = []
        for slot in range(1, 5):
            current = hotlist[slot - 1] if slot - 1 < len(hotlist) else None
            current_index = index_by_key.get(current.key(network)) if current else None
            belegt = current.label() if current else "frei"
            assign = (
                f'<form method="post" action="/talkgroups">{_hidden(csrf, network)}'
                f'<input type="hidden" name="slot" value="{slot}">'
                f'{slot_select(slot, current_index)}'
                '<button class="iconbtn wide" type="submit" name="aktion" value="assign">Setzen</button>'
                '</form>'
            )
            clear = (
                f'<form method="post" action="/talkgroups">{_hidden(csrf, network)}'
                f'<input type="hidden" name="slot" value="{slot}">'
                f'<button class="iconbtn wide" type="submit" name="aktion" value="clear_slot" '
                f'aria-label="Taste {slot} leeren">Leeren</button></form>'
            ) if current else ""
            hot_rows.append(
                f"<tr><td><strong>{slot}</strong></td>"
                f"<td>{escape(belegt)}</td>"
                f"<td>{assign} {clear}</td></tr>"
            )
        hotlist_html = (
            "<h2>Hotliste (Tasten 1–4)</h2>\n"
            '<table class="fav"><caption>Die vier Tasten am Gerät. Das Auswahlfeld '
            "zeigt die aktuelle Belegung.</caption>\n"
            "<thead><tr><th>Taste</th><th>Belegt mit</th><th>Ändern</th></tr></thead>\n"
            "<tbody>\n" + "\n".join(hot_rows) + "\n</tbody></table>"
        )
    else:
        hotlist_html = (
            "<h2>Hotliste (Tasten 1–4)</h2>\n"
            '<p class="hint">Erst Favoriten anlegen, dann lassen sie sich auf die '
            "Tasten 1–4 legen.</p>"
        )

    # Favoritenliste als Tabelle: Drag-and-Drop (Maus) + ▲ ▼ ✕ (Tastatur/Screenreader).
    if favorites:
        fav_rows = []

        def mark(index: int, action: str) -> str:
            return " data-focus" if focus == (index, action) else ""

        for index, fav in enumerate(favorites):
            label = escape(fav.label())
            detail = escape(
                f" · TS{fav.timeslot} · {'privat' if fav.call_type == 'private' else 'Gruppe'}"
                if is_dmr else ""
            )
            fav_rows.append(
                f'<tr draggable="true" data-index="{index}">'
                '<td class="drag-handle" aria-hidden="true" title="Ziehen zum Sortieren">⠿</td>'
                f'<td><span class="fav-name">{label}</span>'
                f'<span class="fav-detail">{detail}</span></td>'
                '<td class="cell-actions">'
                f'<a class="iconbtn" href="/talkgroups?netz={network}&edit={index}" '
                f'aria-label="{label}: bearbeiten" title="bearbeiten">✎</a>'
                f'<form method="post" action="/talkgroups" style="display:inline">{_hidden(csrf, network)}'
                f'<input type="hidden" name="index" value="{index}">'
                f'<button class="iconbtn" type="submit" name="aktion" value="up" '
                f'aria-label="{label}: nach oben" title="nach oben"{mark(index, "up")}>▲</button>'
                f'<button class="iconbtn" type="submit" name="aktion" value="down" '
                f'aria-label="{label}: nach unten" title="nach unten"{mark(index, "down")}>▼</button>'
                f'<button class="iconbtn" type="submit" name="aktion" value="remove" '
                f'aria-label="{label}: entfernen" title="entfernen">✕</button>'
                "</form></td></tr>"
            )
        reorder_form = (
            f'<form method="post" action="/talkgroups" id="reorder-form">{_hidden(csrf, network)}'
            '<input type="hidden" name="aktion" value="reorder">'
            '<input type="hidden" name="order" id="reorder-order" value=""></form>'
        )
        list_html = (
            "<h2>Favoritenliste</h2>\n"
            '<table class="fav" id="fav-table"><caption>Mit der Maus ziehen zum '
            "Sortieren – oder die Tasten ▲ ▼ nutzen.</caption>\n"
            '<thead><tr><th aria-hidden="true"></th><th>Favorit</th>'
            '<th class="cell-actions">Sortieren / Entfernen</th></tr></thead>\n'
            '<tbody id="fav-rows">\n' + "\n".join(fav_rows) + "\n</tbody></table>\n"
            + reorder_form + "\n" + _FAV_DRAG_SCRIPT
        )
    else:
        list_html = '<h2>Favoritenliste</h2>\n<p class="hint">Noch keine Favoriten.</p>'

    # Favorit hinzufügen (ausklappbar, damit Liste und Hotliste im Vordergrund stehen)
    dmr_fields = (
        '<label for="timeslot">Zeitschlitz</label>'
        '<select id="timeslot" name="timeslot"><option value="2">2</option><option value="1">1</option></select>'
        '<label for="call_type">Rufart</label>'
        '<select id="call_type" name="call_type">'
        '<option value="group">Gruppe</option><option value="private">privat</option></select>'
    ) if is_dmr else (room_input("room", 0) if is_ysf else "")
    add_html = (
        "<details><summary>Favorit hinzufügen</summary>\n"
        f'<form method="post" action="/talkgroups">{_hidden(csrf, network)}'
        + _field("name", "Name", hint="z. B. Deutschland")
        + "\n" + (_field("talkgroup", "Reflektor", str((ysf or {}).get("reflector", 26200)),
                         kind="number", required=True, inputmode="numeric",
                         hint="5-stellige YSF-Nummer, z. B. 26200 DE-Deutschland")
                  if is_ysf else
                  _field("talkgroup", "Talkgroup", kind="number", required=True, inputmode="numeric"))
        + "\n" + dmr_fields
        + '\n<button type="submit" name="aktion" value="add">Hinzufügen</button></form>\n</details>'
    )

    # Import/Export (ausklappbar)
    io_html = (
        "<details><summary>Sichern und laden (Import/Export)</summary>\n"
        f'<p><a href="/talkgroups?netz={network}&export=1">Favoriten als Datei speichern (Export)</a></p>\n'
        f'<form method="post" action="/talkgroups">{_hidden(csrf, network)}'
        '<label for="import_text">Favoriten einfügen (JSON)</label>'
        '<textarea id="import_text" name="import_text" rows="5"></textarea>'
        '<label><input type="checkbox" name="replace" value="1"> bestehende Liste ersetzen</label>'
        '<button type="submit" name="aktion" value="import">Laden</button></form>\n</details>'
    )

    body = (error_box(error) + ok_box(message) + switch + edit_html
            + hotlist_html + list_html + _brandmeister_section(
                brandmeister, csrf, focus is None and not message and not error)
            + _ysf_rooms_section(ysf, favorites, csrf)
            + add_html + io_html + "\n" + _FAV_SCROLL_SCRIPT)
    return page(f"Talkgroups {net_label}", body)


def _ysf_rooms_section(view: dict | None, favorites, csrf: str) -> str:
    """Abschnitt „Räume von YSF 26200 übernehmen“: ankreuzen, übernehmen (0.2.1.353).

    Jeder Raum hat ein eigenes Ankreuzfeld (Name ``room_<DG-ID>``) mit Nummer und Namen.
    """
    if not view:
        return ""
    reflector = int(view.get("reflector", 26200))
    rooms = tuple(view.get("rooms", ()))
    present = {int(f.room or 0) for f in favorites if int(f.talkgroup) == reflector}
    refresh = (
        '<form method="post" action="/talkgroups#ysf">' + _hidden(csrf, "ysf")
        + '<button type="submit" name="aktion" value="ysf_refresh">Raumliste jetzt neu laden</button>'
        "</form>"
    )
    if not rooms:
        error = str(view.get("error", "") or "")
        why = f" ({escape(error)})" if error else ""
        return (f'<h2 id="ysf">Räume von YSF {reflector} übernehmen</h2>\n'
                f'<p class="hint">Die Raumliste ist gerade nicht verfügbar{why}. Räume lassen sich '
                "auch oben unter „Favorit hinzufügen“ mit Nummer eintragen.</p>\n" + refresh)
    rows = []
    for room in rooms:
        label = escape(room.label())
        if room.dgid in present:
            box = (f'<input type="checkbox" id="ysf_room_{room.dgid}" disabled checked '
                   f'aria-label="{label}, schon in der Favoritenliste">')
            state = "schon Favorit"
        else:
            box = (f'<input type="checkbox" id="ysf_room_{room.dgid}" name="room_{room.dgid}" '
                   f'value="1" aria-label="{label}">')
            state = ""
        rows.append(f"<tr><td>{box}</td><td>{room.dgid}</td><td>{escape(room.name)}</td>"
                    f"<td>{state}</td></tr>")
    button = ('<button type="submit" name="aktion" value="ysf_add">'
              "Ausgewählte Räume als Favoriten übernehmen</button>")
    return (
        f'<h2 id="ysf">Räume von YSF {reflector} übernehmen</h2>\n'
        '<p class="hint">Raumliste aus dem Dashboard des Reflektors (wird einmal geladen und '
        "gespeichert). Jeder Raum wird ein eigener Favorit.</p>\n"
        '<form method="post" action="/talkgroups#ysf">' + _hidden(csrf, "ysf")
        + '<table class="fav"><caption>Räume mit Namen</caption>\n'
        "<thead><tr><th>Auswahl</th><th>Raum</th><th>Name</th><th>Status</th></tr></thead>\n"
        "<tbody>\n" + "\n".join(rows) + "\n</tbody></table>"
        + button + "</form>\n" + refresh
    )


def _brandmeister_section(view: dict | None, csrf: str, may_focus: bool) -> str:
    """Abschnitt „Aus BrandMeister übernehmen“: suchen, ankreuzen, übernehmen (0.2.1.350).

    Ohne JavaScript: Suche per GET, Übernahme per POST. Jede Talkgroup hat ein
    eigenes Ankreuzfeld (Name ``tg_<Nummer>``) mit Nummer und Namen als Beschriftung.
    """
    if not view:
        return ""
    import time as _time

    query = str(view.get("query", ""))
    hits = view.get("hits", [])
    total = int(view.get("total", 0))
    count = int(view.get("count", 0))
    present = view.get("present", set())
    stored_at = view.get("stored_at")
    if count and stored_at:
        stand = _time.strftime("%d.%m.%Y", _time.localtime(stored_at))
        info = f"Gespeicherte BrandMeister-Liste: {count} Talkgroups, Stand {stand}."
    else:
        info = "Noch keine BrandMeister-Liste gespeichert – sie wird bei der ersten Suche geladen."
    search_form = (
        '<form method="get" action="/talkgroups#bm">'
        '<input type="hidden" name="netz" value="dmr">'
        + _field("bm", "Suchen nach Nummer oder Name", query,
                 hint="z. B. 262 für alle deutschen Talkgroups oder „Sachsen“")
        + '\n<button type="submit">Suchen</button></form>'
    )
    results = ""
    if query:
        focus_attr = ' tabindex="-1" data-focus' if may_focus else ""
        if not hits:
            reason = (f"Keine Talkgroup gefunden für „{escape(query)}“." if count
                      else "Die BrandMeister-Liste ist nicht verfügbar (kein Internet?).")
            results = f'<p role="status"{focus_attr}>{reason}</p>'
        else:
            more = (f" Gezeigt werden die ersten {len(hits)} – bitte genauer suchen."
                    if total > len(hits) else "")
            summary = (f'<p role="status"{focus_attr}>{total} Treffer für „{escape(query)}“. '
                       f"Gewünschte ankreuzen und übernehmen.{more}</p>")
            rows = []
            for talkgroup, name in hits:
                label = escape(f"{talkgroup} {name}".strip())
                if talkgroup in present:
                    box = (f'<input type="checkbox" id="bm_tg_{talkgroup}" disabled checked '
                           f'aria-label="{label}, schon in der Favoritenliste">')
                    state = "schon Favorit"
                else:
                    box = (f'<input type="checkbox" id="bm_tg_{talkgroup}" name="tg_{talkgroup}" '
                           f'value="1" aria-label="{label}">')
                    state = ""
                rows.append(f"<tr><td>{box}</td><td>{talkgroup}</td>"
                            f"<td>{escape(name)}</td><td>{state}</td></tr>")
            button = ('<button type="submit" name="aktion" value="bm_add">'
                      "Ausgewählte als Favoriten übernehmen</button>")
            results = (
                summary
                + '<form method="post" action="/talkgroups#bm">'
                + _hidden(csrf, "dmr")
                + f'<input type="hidden" name="bm" value="{escape(query)}">'
                + (button if len(hits) > 10 else "")
                + '<table class="fav"><caption>Übernommen wird mit dem BrandMeister-Namen, '
                "Zeitschlitz 2 und Gruppenruf (9990 Papagei als Privatruf).</caption>\n"
                "<thead><tr><th>Auswahl</th><th>Talkgroup</th><th>Name</th><th>Status</th></tr></thead>\n"
                "<tbody>\n" + "\n".join(rows) + "\n</tbody></table>"
                + button + "</form>"
            )
    refresh = (
        '<form method="post" action="/talkgroups#bm">' + _hidden(csrf, "dmr")
        + f'<input type="hidden" name="bm" value="{escape(query)}">'
        '<button type="submit" name="aktion" value="bm_refresh">BrandMeister-Liste jetzt neu laden</button>'
        "</form>"
    )
    return (
        '<h2 id="bm">Aus BrandMeister übernehmen</h2>\n'
        f'<p class="hint">{escape(info)}</p>\n'
        + search_form + "\n" + results + "\n" + refresh
    )


def _slider(name: str, label: str, value: int, *, minimum: int, maximum: int, step: int,
            unit_template: str, divisor: int, hint: str = "") -> str:
    """Schieberegler mit Wertanzeige. ``unit_template`` nutzt „{}" als Platzhalter
    (z. B. „Stufe {}" oder „{} dB"); der angezeigte Wert ist ``Wert / divisor``.
    """
    shown = unit_template.replace("{}", str(int(round(value / divisor))))
    hint_html = f' <span class="hint">{escape(hint)}</span>' if hint else ""
    return (
        f'<label for="{name}">{escape(label)}{hint_html}</label>\n'
        f'<div class="slider">'
        f'<input type="range" id="{name}" name="{escape(name)}" value="{int(value)}" '
        f'min="{minimum}" max="{maximum}" step="{step}" '
        f'data-unit="{escape(unit_template)}" data-divisor="{divisor}" '
        f'aria-describedby="{name}-out">'
        f'<output id="{name}-out" for="{name}">{escape(shown)}</output>'
        f'</div>'
    )


_SLIDER_SCRIPT = """
<script>
(function(){
  var sliders=document.querySelectorAll('input[type=range][data-unit]');
  for(var i=0;i<sliders.length;i++){
    (function(r){
      var out=document.getElementById(r.id+'-out');
      if(!out) return;
      function upd(){
        var d=parseFloat(r.getAttribute('data-divisor'))||1;
        var v=Math.round(parseFloat(r.value)/d);
        out.textContent=r.getAttribute('data-unit').replace('{}', v);
      }
      r.addEventListener('input', upd); upd();
    })(sliders[i]);
  }
})();
</script>
""".strip()


def audio_page(
    inputs, outputs, current_input, current_output, volume: int, gain: int, csrf: str,
    *, boost_db: int = 0, error: str = "", message: str = "", devices_available: bool = True,
    agc_enabled: bool = True,
) -> str:
    def options(choices, selected) -> str:
        return "".join(
            f'<option value="{escape(c.key)}"{" selected" if c.key == selected else ""}>'
            f"{escape(c.label)}</option>"
            for c in choices
        )

    if devices_available and (inputs or outputs):
        devices = (
            '<form method="post" action="/audio">'
            + f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
            + '<label for="input">Mikrofon</label>'
            + f'<select id="input" name="input">{options(inputs, current_input)}</select>'
            + '<label for="output">Lautsprecher</label>'
            + f'<select id="output" name="output">{options(outputs, current_output)}</select>'
            + '<button type="submit" name="aktion" value="save_devices">Geräte speichern</button>'
            + '<button type="submit" name="aktion" value="test">Probeton</button></form>'
        )
    else:
        devices = (
            '<p class="hint">Keine Audiogeräte gefunden. Die Geräteauswahl steht erst '
            "zur Verfügung, wenn eine USB-Soundkarte angeschlossen ist (auf dem Pi).</p>"
        )

    # Empfangslautstärke als Stufe 1–10 wie an der Box (Stufe = Prozent / 40).
    # Intern weiter in Prozent gespeichert; der Schieber rastet in 40%-Schritten.
    volume_snapped = max(40, min(400, int(round(volume / 40)) * 40))
    volume_form = (
        "<h2>Lautstärke und Mikrofon</h2>\n"
        f'<form method="post" action="/audio">'
        f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
        + _slider("volume", "Empfangslautstärke (Stufe 1–10)", volume_snapped,
                  minimum=40, maximum=400, step=40, unit_template="Stufe {}", divisor=40,
                  hint="wie die Tasten + und − an der Box")
        + "\n" + _slider("boost", "Mikrofon-Lautstärke (dB)", boost_db,
                         minimum=-20, maximum=24, step=1, unit_template="{} dB", divisor=1,
                         hint="−20 bis +24, 0 = unverändert, höher = lauter")
        + f'\n<label><input type="checkbox" name="agc" value="1"{" checked" if agc_enabled else ""}> '
        + 'Automatische Lautstärke-Angleichung (AGC) für den Empfang</label>'
        + '\n<p class="hint">Gleicht laute und leise Stationen an, damit alle ähnlich laut '
        + 'klingen. Wirkt sofort.</p>'
        + '\n<button type="submit" name="aktion" value="save_levels">Speichern</button></form>'
    )

    body = (
        error_box(error) + ok_box(message)
        + "<h2>Geräte</h2>\n" + devices + "\n" + volume_form + "\n" + _SLIDER_SCRIPT
    )
    return page("Audio", body)


def bedienung_page(values: dict, csrf: str, *, error: str = "", message: str = "") -> str:
    def checked(key: str) -> str:
        return " checked" if values.get(key) else ""

    mode = values.get("talkgroup_announce", "name_nummer")

    def opt(value: str, label: str) -> str:
        return f'<option value="{value}"{" selected" if mode == value else ""}>{escape(label)}</option>'

    callsign_mode = values.get("callsign_announce", "alphabet")

    def opt_call(value: str, label: str) -> str:
        sel = " selected" if callsign_mode == value else ""
        return f'<option value="{value}"{sel}>{escape(label)}</option>'

    update_days = str(values.get("contact_update_days", 7))
    second = str(values.get("second_network", "ysf"))

    def opt_net(value: str, label: str) -> str:
        sel = " selected" if second == value else ""
        return f'<option value="{value}"{sel}>{escape(label)}</option>'

    def opt_days(value: str, label: str) -> str:
        sel = " selected" if update_days == value else ""
        return f'<option value="{value}"{sel}>{escape(label)}</option>'

    body = (
        error_box(error) + ok_box(message)
        + '<p>Einstellungen für die Tastenbedienung der Box. Nach dem Speichern über '
        + '„System → Betrieb neu starten" aktivieren.</p>'
        + '<form method="post" action="/bedienung">'
        + f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
        + '<h2>Signaltöne beim Senden</h2>'
        + f'<label><input type="checkbox" name="signal_before_tx" value="1"{checked("signal_before_tx")}> '
        + 'Signalton vor dem Senden („jetzt sprechen")</label>'
        + f'<label><input type="checkbox" name="signal_after_tx" value="1"{checked("signal_after_tx")}> '
        + 'Doppelton nach dem Senden („zurück auf Empfang")</label>'
        + '<h2>Ansagen</h2>'
        + '<label for="tgmode">Talkgroup-Ansage</label>'
        + f'<select id="tgmode" name="talkgroup_announce">'
        + opt("name_nummer", "Name und Nummer") + opt("nummer", "nur Nummer")
        + opt("name", "nur Name") + '</select>'
        + '\n<label for="callmode">Rufzeichen-Ansage</label>'
        + '<select id="callmode" name="rufzeichen_ansage">'
        + opt_call("alphabet", "Buchstabieralphabet (NATO, z. B. Delta Lima 4 …)")
        + opt_call("kurzform", "Kurzform (Rufzeichen am Stück)") + '</select>'
        + '\n<h2>Funknetze</h2>'
        + '<label for="secondnet">X doppelt wechselt zwischen DMR und</label>'
        + '<select id="secondnet" name="zweites_netz">'
        + opt_net("ysf", "YSF (C4FM)") + opt_net("fm", "FM-Funknetz (nur Empfang)")
        + opt_net("aus", "keinem zweiten Netz") + '</select>'
        + '\n<p class="hint">Die YSF-Räume stehen unter „Talkgroups → YSF“. Das FM-Funknetz '
        + 'bleibt eingebaut und lässt sich hier jederzeit wieder wählen.</p>'
        + '\n<h2>Kontaktdaten</h2>'
        + '<label for="updays">Automatisch aktualisieren (RadioID: Rufzeichen, Name, Land)</label>'
        + '<select id="updays" name="kontakt_update_tage">'
        + opt_days("7", "wöchentlich") + opt_days("14", "alle 14 Tage")
        + opt_days("30", "alle 30 Tage") + opt_days("0", "nie (nur manuell)") + '</select>'
        + '\n<p class="hint">Die Box lädt die Kontaktdaten bei Fälligkeit im Hintergrund '
        + '(Funk läuft weiter) und meldet sich per Ansage. Jederzeit auch von Hand unter „Kontakte".</p>'
        + "\n" + _field("volume_levels", "Lautstärke-Stufen", str(values.get("volume_levels", 10)),
                        kind="number", inputmode="numeric", hint="2–20, Standard 10",
                        minimum=2, maximum=20)
        + "\n" + _field("espeak_wpm", "Ansagetempo (Wörter pro Minute)",
                        str(values.get("espeak_wpm", 160)), kind="number", inputmode="numeric",
                        hint="80–400, Standard 160 (gilt für die espeak-Stimme)",
                        minimum=80, maximum=400)
        + '\n<button type="submit">Speichern</button></form>'
    )
    return page("Bedienung", body)


def fm_page(values: dict, csrf: str, *, error: str = "", message: str = "", key_set: bool = False) -> str:
    key_hint = "gesetzt – leer lassen, um ihn zu behalten" if key_set else "noch nicht gesetzt"
    body = (
        error_box(error) + ok_box(message)
        + '<p>Zugang zum FM-Funknetz (SvxLink-Reflektor). Rufzeichen und Key vergibt der '
        + 'Betreiber des FM-Funknetzes.</p>'
        + '<form method="post" action="/fm">'
        + f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
        + _field("callsign", "Rufzeichen", str(values.get("callsign", "")), required=True,
                 hint="z. B. DK7EE-TRX")
        + "\n" + _field("auth_key", "Key", kind="password", hint=key_hint)
        + f'\n<p>Software-Kennung: <strong>{escape(str(values.get("software_name", "")))}</strong> '
        + '(fest, so beim FM-Funknetz angemeldet).</p>'
        + "\n" + _field("host", "Server", str(values.get("host", "")))
        + "\n" + _field("port", "Port", str(values.get("port", "")), kind="number", inputmode="numeric")
        + "\n" + _field("talkgroup", "Start-Talkgroup", str(values.get("talkgroup", "")),
                        kind="number", inputmode="numeric", hint="z. B. 20 (Testarea)")
        + '\n<button type="submit" name="aktion" value="speichern">Speichern</button>'
        + '<button type="submit" name="aktion" value="test">Verbindung testen</button></form>'
    )
    return page("FM-Funknetz", body)


# Datei-Auswahl liest die Sicherung in das Textfeld (Formular bleibt einfach
# urlencoded; ohne JavaScript kann man den Inhalt einfügen).
_BACKUP_FILE_SCRIPT = """
<script>
(function(){
  var f=document.getElementById('backup_file'), t=document.getElementById('backup_text');
  if(!f||!t||!window.FileReader) return;
  f.addEventListener('change',function(){
    if(!f.files||!f.files[0]) return;
    var r=new FileReader();
    r.onload=function(){t.value=String(r.result||'');};
    r.readAsText(f.files[0],'utf-8');
  });
})();
</script>
""".strip()


def system_page(csrf: str, *, error: str = "", message: str = "",
                update_available: bool = False) -> str:
    hidden = f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
    install = (f'<form method="post" action="/system" style="display:inline">{hidden}'
               '<button type="submit" name="aktion" value="update_install">Update installieren</button>'
               '</form>\n') if update_available else ""
    body = (
        error_box(error) + ok_box(message)
        + "<h2>Update</h2>\n"
        + f'<form method="post" action="/system" style="display:inline">{hidden}'
        + '<button type="submit" name="aktion" value="update_check">Nach Updates suchen</button></form>\n'
        + install
        + '<p class="hint">Holt den neuesten Stand von GitHub (wie „git pull“), installiert bei '
        + 'Bedarf die Box-Pakete nach und startet den Betrieb neu. Die Einstellungen bleiben.</p>\n'
        + "<h2>Verwaltungskennwort ändern</h2>\n"
        + f'<form method="post" action="/system"><input type="hidden" name="csrf" value="{escape(csrf)}">'
        + _field("old", "Aktuelles Kennwort", kind="password", required=True)
        + "\n" + _field("new1", "Neues Kennwort", kind="password", required=True)
        + "\n" + _field("new2", "Neues Kennwort wiederholen", kind="password", required=True)
        + '\n<button type="submit" name="aktion" value="change_password">Kennwort ändern</button></form>'
        + "\n<h2>Sicherung</h2>\n"
        + '<p><a href="/system?backup=1">Einstellungen als Datei speichern</a> '
        + '(Favoriten, Station, FM und Audio – ohne Kennwörter und Key).</p>'
        + "\n<h3>Sicherung einspielen</h3>\n"
        + f'<form method="post" action="/system"><input type="hidden" name="csrf" value="{escape(csrf)}">'
        + '<label for="backup_file">Sicherungsdatei wählen</label>'
        + '<input type="file" id="backup_file" accept=".json,application/json">'
        + '<label for="backup_text">oder Inhalt der Sicherung einfügen</label>'
        + '<textarea id="backup_text" name="backup_text" rows="5" required></textarea>'
        + '<p class="hint">Ersetzt Favoriten und Hotliste beider Netze, Audio, Station und '
        + 'FM-Zugang. BrandMeister-Passwort und FM-Key bleiben erhalten.</p>'
        + '<button type="submit" name="aktion" value="restore">Sicherung einspielen</button></form>\n'
        + _BACKUP_FILE_SCRIPT
        + "\n<h2>Box</h2>\n"
        + f'<form method="post" action="/system" style="display:inline"><input type="hidden" name="csrf" value="{escape(csrf)}">'
        + '<button type="submit" name="aktion" value="restart_service">Betrieb neu starten</button></form>\n'
        + f'<form method="post" action="/system" style="display:inline"><input type="hidden" name="csrf" value="{escape(csrf)}">'
        + '<button type="submit" name="aktion" value="reboot">Box neu starten</button></form>\n'
        + f'<form method="post" action="/system" style="display:inline"><input type="hidden" name="csrf" value="{escape(csrf)}">'
        + '<button type="submit" name="aktion" value="shutdown">Box herunterfahren</button></form>'
        + '\n<p class="hint">„Betrieb neu starten" startet nur die Box-Software neu (zurück '
        + 'in den normalen Tastenbetrieb); „Box neu starten"/„Herunterfahren" den ganzen '
        + 'Raspberry Pi. Wirken nur auf der Box.</p>'
    )
    return page("System", body)


_KEEPALIVE_SCRIPT = """
<script>
// Fernwartung: Die offene Seite hält die Verbindung aktiv (sonst endet sie nach 30 Minuten Ruhe).
setInterval(function(){fetch('/diagnose?ping=1',{credentials:'same-origin'}).catch(function(){});}, 60000);
</script>
"""


def diagnose_page(rows: list[tuple[str, str]], log_text: str, csrf: str, *,
                  maintenance_active: bool = False, message: str = "") -> str:
    """Box prüfen: Zustand, Fernwartung, letzte Log-Zeilen (0.2.1.310)."""
    items = "\n".join(f"<dt>{escape(label)}</dt><dd>{escape(value)}</dd>" for label, value in rows)
    end = ""
    if maintenance_active:
        end = ("<h2>Fernwartung</h2>\n"
               f'<form method="post" action="/diagnose"><input type="hidden" name="csrf" value="{escape(csrf)}">'
               '<button type="submit" name="aktion" value="wartung_beenden">Fernwartung beenden</button></form>\n'
               '<p class="hint">Beendet die Wartung an der Box: Tailscale geht aus, der Funk '
               'verbindet sich wieder. Solange diese Seite offen ist, bleibt die Wartung aktiv.</p>\n'
               + _KEEPALIVE_SCRIPT)
    log_html = (f"<pre class=\"log\" tabindex=\"0\">{escape(log_text)}</pre>" if log_text
                else "<p>Kein Log vorhanden.</p>")
    body = (
        ok_box(message)
        + '<p><a href="/diagnose">Neu laden</a></p>\n'
        + f"<dl>\n{items}\n</dl>\n"
        + end
        + "<h2>Letzte Log-Zeilen</h2>\n" + log_html
        + '\n<p><a href="/diagnose?log=1">Ganzes Log herunterladen</a></p>'
    )
    return page("Diagnose", body)


def _current_text(current: dict | None) -> str:
    if not current:
        return "Zurzeit spricht niemand."
    return (
        f"Es spricht {current['identity']} – Talkgroup {current['talkgroup']}, "
        f"Zeitschlitz {current['timeslot']}, seit {current['seconds']} Sekunden."
    )


def _recent_items(recent: list[dict]) -> str:
    if not recent:
        return "<li>Noch keine Station gehört.</li>"
    rows = []
    for item in recent:
        rows.append(
            f"<li>{escape(item['identity'])} – Talkgroup {escape(str(item['talkgroup']))}"
            f" – {escape(item['when'])}</li>"
        )
    return "\n".join(rows)


# Pollt die JSON-Daten und aktualisiert nur die Textbereiche (barrierefrei: der
# aktuelle Sprecher liegt in einer aria-live-Region, damit Screenreader nur die
# Änderung ansagen – kein störendes Neuladen der ganzen Seite).
_MONITOR_SCRIPT = """
<script>
(function () {
  function render(d) {
    var cur = document.getElementById('monitor-current');
    if (cur) {
      cur.textContent = d.current
        ? ('Es spricht ' + d.current.identity + ' – Talkgroup ' + d.current.talkgroup
           + ', Zeitschlitz ' + d.current.timeslot + ', seit ' + d.current.seconds + ' Sekunden.')
        : 'Zurzeit spricht niemand.';
    }
    var ol = document.getElementById('monitor-recent');
    if (ol) {
      ol.textContent = '';
      if (!d.recent || d.recent.length === 0) {
        var li0 = document.createElement('li');
        li0.textContent = 'Noch keine Station gehört.';
        ol.appendChild(li0);
      } else {
        d.recent.forEach(function (e) {
          var li = document.createElement('li');
          li.textContent = e.identity + ' – Talkgroup ' + e.talkgroup + ' – ' + e.when;
          ol.appendChild(li);
        });
      }
    }
  }
  function refresh() {
    fetch('/monitor?data=1', { headers: { 'Accept': 'application/json' } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d) render(d); })
      .catch(function () {});
  }
  setInterval(refresh, 5000);
  refresh();
})();
</script>
"""


def monitor_page(current: dict | None, recent: list[dict], *, live: bool = True) -> str:
    body = (
        '<section aria-labelledby="h-current">\n'
        '<h2 id="h-current">Aktuelle Station</h2>\n'
        f'<p id="monitor-current" aria-live="polite" role="status">{escape(_current_text(current))}</p>\n'
        "</section>\n"
        '<section aria-labelledby="h-recent">\n'
        '<h2 id="h-recent">Zuletzt gehört</h2>\n'
        f'<ol id="monitor-recent">\n{_recent_items(recent)}\n</ol>\n'
        "</section>\n"
        '<p class="hint">Aktualisiert sich automatisch. Rufzeichen und Namen stammen aus '
        'der Kontaktdatenbank (siehe „Kontakte").</p>'
    )
    if live:
        body += _MONITOR_SCRIPT
    return page("Monitor", body)


def contacts_page(record_count: int, updated_at: str, csrf: str, *,
                  error: str = "", message: str = "", busy: bool = False) -> str:
    if record_count > 0:
        stand = (f"<p>Aktuell {record_count} Kontakte geladen"
                 + (f", Stand {escape(updated_at)}." if updated_at else ".") + "</p>")
    else:
        stand = "<p>Noch keine Kontaktdaten geladen.</p>"
    body = (
        error_box(error) + ok_box(message)
        + "<p>Die Kontaktdatenbank löst DMR-IDs in Rufzeichen, Name und Land auf "
        + "(Quelle: RadioID.net). Sie wird für Ansagen „Wer war das?“ und den Monitor genutzt.</p>\n"
        + stand
        + '\n<form method="post" action="/kontakte">'
        + f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
        + '<button type="submit" name="aktion" value="update">Kontaktdaten aktualisieren</button></form>'
        + '\n<p class="hint">Der Download kann je nach Verbindung eine Weile dauern. '
        + 'Die Box braucht dafür Internetzugang (radioid.net).</p>'
    )
    return page("Kontakte", body)


def codec_page(ready: bool, status: str, installed: dict | None, csrf: str, *,
               error: str = "", message: str = "", bridge_missing: bool = False) -> str:
    """Sprach-Codec der Box (0.2.1.194): Status, Download einrichten, entfernen."""
    state = "bereit" if ready else "nicht eingerichtet"
    info = ""
    if installed:
        info = (f"<p>Eingerichtet am {escape(str(installed.get('installed_at', '—')))} "
                f"(Quelle: {escape(str(installed.get('source', '—')))}).</p>\n")
    hidden = f'<input type="hidden" name="csrf" value="{escape(csrf)}">'
    if bridge_missing:
        actions = ('<p class="hint">Die MD380-Bridge fehlt im Programmordner. Sie gehört zur '
                   'Box-Installation (siehe Einrichtungsanleitung); hier lässt sie sich nicht laden.</p>')
    else:
        actions = (
            f'<form method="post" action="/codec">{hidden}'
            '<button type="submit" name="aktion" value="download">'
            + ("Neu herunterladen und einrichten" if ready else "Herunterladen und einrichten")
            + "</button></form>\n"
            '<p class="hint">Lädt die Original-Firmware 2.32 von md380.org und das RAM-Abbild '
            "von md380tools (GitHub), prüft beide per SHA-256 und legt sie nur auf dieser Box "
            "ab. Dauert je nach Verbindung bis zu einer Minute. Wirksam nach „System → Betrieb "
            "neu starten“.</p>"
        )
        if ready:
            actions += (
                f'\n<form method="post" action="/codec">{hidden}'
                '<button type="submit" name="aktion" value="remove">Codec-Dateien entfernen</button></form>'
            )
    body = (
        error_box(error) + ok_box(message)
        + f"<p>Zustand: <strong>{state}</strong>. {escape(status)}</p>\n" + info
        + "<p>Für Senden und Empfangen emuliert CarenDMR den Sprach-Codec des MD380 "
        + "(wie DVSwitch, DroidStar, VoxDMR). Die Firmware wird nicht mitgeliefert, sondern "
        + "hier einmal geladen.</p>\n"
        + actions
    )
    return page("Sprach-Codec", body)


def assistant_page(steps: list[tuple[str, str, bool]]) -> str:
    """steps: (Titel, Link, erledigt)."""
    total = len(steps)
    done = sum(1 for _, _, ok in steps if ok)
    items = []
    for number, (title, link, ok) in enumerate(steps, start=1):
        status = "erledigt" if ok else "offen"
        items.append(
            f'<li>Schritt {number} von {total}: <a href="{escape(link)}">{escape(title)}</a> '
            f"– <strong>{status}</strong></li>"
        )
    body = (
        f"<p>Diese Liste führt durch die Einrichtung. {done} von {total} Schritten erledigt. "
        "Sie können jederzeit aufhören und später hier weitermachen.</p>\n"
        + "<ol>\n" + "\n".join(items) + "\n</ol>\n"
        + '<p><a href="/">Zur Übersicht (abbrechen)</a></p>'
    )
    return page("Einrichtung", body)
