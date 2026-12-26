// DigiFunk Studio (Stufe 1 0.2.1.337, Stufe 2 0.2.1.338, Stufe 3 0.2.1.339, Runden/Aktivität/QSO 0.2.1.341) – ohne Fremdbibliothek und ohne Internet
// Ein Studio für mehrere Geräte (0.2.1.440): Das Gerät meldet seine Bereiche (session.device.features),
// oben schaltet man zwischen DigiFunk und Portable um.
// (nur die Kartenkacheln kommen von OpenStreetMap).
// Texte nur per textContent (nie innerHTML mit Daten). Senden (PTT) gibt es hier nicht.
const API = "/api/v1";
const $ = (sel, root = document) => root.querySelector(sel);
const state = { csrf: "", snapshot: {}, rev: {}, route: "", favNetwork: "", favorites: null, settings: null, events: null,
  people: null, keys: null, stations: null, wifi: null, networks: null, backup: null, history: null, historyFilter: "",
  seenChange: null, keySelected: "", log: null, logTab: "table", logSort: { key: "worked_at", dir: -1 }, logNet: "",
  logLimit: 200, stats: null, mapData: null, recordings: null, recKind: "", pc: null, pcContent: "",
  rounds: null, roundEdit: null, activity: null, device: { kind: "digifunk", name: "DigiFunk", features: [] }, deviceCards: null };

// ------------------------------------------------------------ Geräte (0.2.1.440)
const DEVICES = [
  { kind: "digifunk", name: "DigiFunk", url: "http://digifunk.local:8090/studio/" },
  { kind: "portable", name: "Portable", url: "http://digifunk-portable.local:8090/studio/" },
];
const has = (feature) => state.device.features.includes(feature);
function deviceUrls() {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem("studio-devices") || "{}") || {}; } catch { saved = {}; }
  return Object.fromEntries(DEVICES.map((d) => [d.kind, typeof saved[d.kind] === "string" && saved[d.kind] ? saved[d.kind] : d.url]));
}
function cleanUrl(text) {
  let value = String(text || "").trim();
  if (!value) return "";
  if (!/^https?:\/\//i.test(value)) value = `http://${value}`;
  try {
    const url = new URL(value);
    if (!url.port) url.port = "8090";
    if (url.pathname === "/" || !url.pathname.startsWith("/studio")) url.pathname = "/studio/";
    url.hash = "";
    return url.href;
  } catch { return ""; }
}
function renderDevices() {
  const urls = deviceUrls();
  const box = $("#devices");
  box.replaceChildren(...DEVICES.map((d) => el("a", { href: urls[d.kind], text: d.name,
      "aria-current": d.kind === state.device.kind ? "page" : null,
      title: d.kind === state.device.kind ? `Du bist im Studio von ${d.name}` : `Zum Studio von ${d.name} (${urls[d.kind]})` })),
    el("button", { type: "button", class: "ghost", text: "…", title: "Adressen der Geräte", "aria-label": "Adressen der Geräte",
      onclick: openDevicesDialog }));
}
function openDevicesDialog() {
  const urls = deviceUrls();
  $("#dev-digifunk").value = urls.digifunk;
  $("#dev-portable").value = urls.portable;
  const dialog = $("#devices-dialog");
  dialog.returnValue = "";
  dialog.showModal();
  dialog.addEventListener("close", () => {
    if (dialog.returnValue === "reset") localStorage.removeItem("studio-devices");
    if (dialog.returnValue === "yes") {
      const saved = {};
      for (const d of DEVICES) {
        const url = cleanUrl($(`#dev-${d.kind}`).value);
        if (url && url !== d.url) saved[d.kind] = url;
      }
      localStorage.setItem("studio-devices", JSON.stringify(saved));
    }
    renderDevices();
  }, { once: true });
}
function applyDevice(device) {
  if (device && Array.isArray(device.features)) state.device = { ...state.device, ...device };
  const name = state.device.name || "DigiFunk";
  $("#login-device").textContent = state.device.kind === "digifunk" ? "" : name;
  if (state.device.pair_hint) $("#pair-hint").textContent = `(${state.device.pair_hint})`;
  document.querySelectorAll(".nav a[data-route]").forEach((a) => { a.hidden = !has(a.dataset.route); });
  $("#card-stations").hidden = !has("stationen");
  $("#tab-spectrum").parentElement.hidden = !has("spektrum");        // nur „Zuletzt gehört“ → ohne Umschalter
  $("#link-title").textContent = state.device.kind === "digifunk" ? "Verbindung" : "Gerät";
  $("#card-password").hidden = !has("kennwort");                     // Portable: Kennwort im Browser (0.2.1.444)
  $("#log-network").hidden = !has("netze");                          // Portable: nur DMR
  if (!has("runden")) $("#backup-help").replaceChildren();             // Portable: eigener Text (ohne Runden/Station)
  if (!has("runden")) $("#backup-help").append(el("b", { text: "Paket" }), " = Gruppen und FAV 1–4 – zum Weitergeben, auch an den DigiFunk. ",
    el("b", { text: "Gerätesicherung" }), " = zusätzlich Einstellungen und Tasten, Mikrofon, Funkfreunde, Sperrliste – ohne Station und QRZ-Schlüssel. Jede Nacht automatisch, die letzten 7.");
  for (const [route, label] of Object.entries(state.device.labels || {})) {   // z. B. Portable: Ausguck → Sperrliste
    const span = document.querySelector(`.nav a[data-route="${route}"] span`);
    if (span) span.textContent = label;
    NAV_NAMES[route] = label;
  }
  if (!has("spektrum") && lowerTab() === "spectrum") showLowerTab("recent");
  document.body.dataset.device = state.device.kind;
  renderDevices();
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) if (child !== null && child !== undefined) node.append(child);
  return node;
}

// ------------------------------------------------------------ Schnittstelle
class ApiError extends Error { constructor(message, status, data = {}) { super(message); this.status = status; this.data = data; } }

async function api(path, body) {
  const options = { method: body === undefined ? "GET" : "POST", credentials: "same-origin", headers: {} };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.headers["X-CSRF-Token"] = state.csrf;
    options.body = JSON.stringify(body);
  }
  let response;
  try { response = await fetch(API + path, options); }
  catch { throw new ApiError("DigiFunk ist nicht erreichbar – gleiches Netz? Gerät an?", 0); }
  const data = await response.json().catch(() => ({}));
  if (response.status === 401) { showLogin(); throw new ApiError(data.error || "Bitte anmelden.", 401); }
  if (!response.ok) throw new ApiError(data.error || `Fehler ${response.status}`, response.status, data);
  return data;
}

// ------------------------------------------------------------ Meldung mit „Rückgängig“
let toastTimer = 0;
function toast(text, { error = false, undo = null, seconds = 5 } = {}) {
  const box = $("#toast");
  box.replaceChildren(el("span", { text }));
  if (undo) box.append(el("button", { type: "button", text: "Rückgängig", onclick: () => { box.hidden = true; undo(); } }));
  box.classList.toggle("error", error);
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.hidden = true; }, seconds * 1000);
}
const fail = (error) => toast(error.message || String(error), { error: true, seconds: 8 });

// Rückfrage (eigenes Fenster statt confirm(), damit es zum Design passt)
function ask(text, ok = "OK", danger = false, check = "") {
  const dialog = $("#ask");
  $("#ask-text").textContent = text;
  $("#ask-check-label").hidden = !check;
  $("#ask-check-text").textContent = check;
  $("#ask-check").checked = false;
  const button = $("#ask-ok");
  button.textContent = ok;
  button.className = danger ? "danger" : "primary";
  dialog.returnValue = "";
  dialog.showModal();
  button.focus();
  return new Promise((resolve) => dialog.addEventListener("close", () => resolve(dialog.returnValue === "yes"), { once: true }));
}

// Jede Änderung kommt mit einem Verlaufseintrag zurück → Meldung mit „Rückgängig“ (über den Verlauf)
function changed(change, message, { restart = false } = {}) {
  if (change) state.seenChange = change.id;
  const text = message || (change && change.text) || "Gespeichert";
  toast(text, { undo: change && change.undo ? () => undoChange(change.id) : null, seconds: change && change.undo ? 10 : 5 });
  if (restart) offerRestart();
}
async function undoChange(id) {
  try {
    const data = await api("/undo", { id });
    if (data.change) state.seenChange = data.change.id;
    toast(data.change ? data.change.text : "Zurückgenommen", { undo: data.change && data.change.undo ? () => undoChange(data.change.id) : null });
    reloadView();
    if (data.restart) offerRestart();
  } catch (error) { fail(error); }
}
async function offerRestart() {
  if (await ask("Das wirkt erst nach einem Neustart von DigiFunk. Jetzt neu starten?", "Neu starten")) {
    api("/restart", {}).then(() => toast("DigiFunk startet neu – gleich wieder da …", { seconds: 15 })).catch(fail);
  }
}

// ------------------------------------------------------------ Anmeldung
function showLogin(message = "") {
  stopEvents();
  $("#app").hidden = true;
  $("#login").hidden = false;
  $("#login-error").textContent = message;
  $("#pair-code").focus();
}

async function loggedIn(csrf) {
  state.csrf = csrf;
  $("#login").hidden = true;
  $("#app").hidden = false;
  startEvents();
  route();
}

async function start() {
  applyTheme(localStorage.getItem("digifunk-theme") || "dark");
  const pair = /pair=(\d{6})/.exec(location.hash);
  if (pair) history.replaceState(null, "", location.pathname + "#/cockpit");   // Code nicht im Verlauf lassen
  let session;
  try { session = await api("/session"); } catch (error) { showLogin(error.message); return; }
  applyDevice(session.device);
  const where = state.device.kind === "portable" ? "nur über WLAN oder Hotspot des Geräts" : "nur im Heimnetz";
  $("#foot").textContent = `${state.device.kind === "portable" ? "DigiFunk Portable" : "DigiFunk"} ${session.version || ""} · ${where} · Senden nur am Gerät`;
  if (!session.configured) {
    showLogin("Die Web-Verwaltung hat noch kein Kennwort – bitte am Gerät festlegen.");
    return;
  }
  if (pair && !session.logged_in) {
    try { const data = await api("/pair", { code: pair[1] }); await loggedIn(data.csrf); return; }
    catch (error) { showLogin(error.message); return; }
  }
  if (session.logged_in) await loggedIn(session.csrf); else showLogin();
}

$("#pair-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try { const data = await api("/pair", { code: $("#pair-code").value.replace(/\D/g, "") }); await loggedIn(data.csrf); }
  catch (error) { $("#login-error").textContent = error.message; }
});
$("#password-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try { const data = await api("/login", { password: $("#password").value }); $("#password").value = ""; await loggedIn(data.csrf); }
  catch (error) { $("#login-error").textContent = error.message; }
});
$("#logout").addEventListener("click", async () => {
  try { await api("/logout", {}); } catch { /* egal */ }
  showLogin("Abgemeldet.");
});

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("digifunk-theme", theme);
}
$("#theme").addEventListener("click", () => applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));

// ------------------------------------------------------------ Live
function startEvents() {
  stopEvents();
  const source = new EventSource(API + "/events");
  source.addEventListener("state", (event) => onSnapshot(JSON.parse(event.data)));
  source.onerror = () => {
    $("#top-status").replaceChildren(el("span", { class: "pill", text: "Verbindung zu DigiFunk unterbrochen …" }));
  };
  state.events = source;
}
function stopEvents() { if (state.events) { state.events.close(); state.events = null; } }

function onSnapshot(snap) {
  const old = state.rev;
  state.snapshot = snap;
  state.rev = snap.rev || {};
  renderTop();
  if (state.route === "cockpit") renderCockpit();
  if (state.route === "tasten") renderFrontLive();
  if (state.route === "geraet") deviceTick();
  // Am Gerät geändert → hier neu laden (und umgekehrt sieht das Gerät es sofort)
  if (state.route === "einstellungen" && old.settings && old.settings !== state.rev.settings) loadSettings(true);
  const net = state.favNetwork;
  if (state.route === "gruppen" && net && old[net] && old[net] !== state.rev[net]) loadFavorites(net, true);
  if (state.route === "cockpit" && old.dmr !== undefined && (old.dmr !== state.rev.dmr || old.ysf !== state.rev.ysf)) {
    state.quick = null; loadQuick();
  }
  // Stufe 2: jede Änderung (Gerät oder Browser) steht im Verlauf → offene Seite auffrischen
  if (old.history !== undefined && old.history !== state.rev.history && CARE_ROUTES.includes(state.route)) reloadView(true);
  const last = snap.last_change;
  if (last && state.seenChange !== null && last.id > state.seenChange && last.source === "device") {
    toast(last.text, { undo: last.undo ? () => undoChange(last.id) : null, seconds: 8 });
  }
  if (last && (state.seenChange === null || last.id > state.seenChange)) state.seenChange = last.id;
}

const STATE_COLORS = { connected: "#2ecc71", transmitting: "#e74c3c", connecting: "#f0c040", error: "#e74c3c" };
function pill(color, text) {
  const dot = el("span", { class: "dot" });
  dot.style.background = color; dot.style.color = color;
  return el("span", { class: "pill" }, dot, el("span", { text }));
}
function wifiText(wifi) {
  if (!wifi || !wifi.ssid) return "kein WLAN";
  const name = wifi.profile || wifi.ssid;
  return wifi.signal == null ? `WLAN ${name}` : `WLAN ${name} · ${wifi.signal} %`;
}
function renderTop() {
  const s = state.snapshot;
  const parts = [];
  if (s.state) parts.push(pill(STATE_COLORS[s.state] || "#888", `${(s.network || "").toUpperCase()} · ${s.state_text || s.state}`));
  if (s.link) parts.push(pill(s.link.color, s.link.text));
  if (s.internet) parts.push(pill(s.internet.color, s.internet.text));
  else parts.push(pill(s.wifi && s.wifi.ssid ? "#5dade2" : "#888", wifiText(s.wifi)));
  $("#top-status").replaceChildren(...parts);
}

// ------------------------------------------------------------ Cockpit
function heardPlace(h) { return [h.city, h.country].filter(Boolean).join(", "); }
function ago(seconds) {
  if (seconds < 60) return `vor ${Math.round(seconds)} s`;
  if (seconds < 3600) return `vor ${Math.round(seconds / 60)} min`;
  return `vor ${Math.round(seconds / 3600)} h`;
}
function channelText(ch, network) {
  if (!ch) return "–";
  if (network === "ysf") return ch.room != null ? `${ch.talkgroup} · Raum ${ch.room}` : `${ch.talkgroup}`;
  return ch.label;
}

function renderCockpit() {
  const s = state.snapshot;
  const now = $("#now");
  now.classList.toggle("live", !!s.current && !s.transmitting);
  now.classList.toggle("tx", !!s.transmitting);
  if (s.transmitting) {
    $("#now-call").textContent = s.station || "Du";
    $("#now-name").textContent = "sendest gerade";
    $("#now-meta").textContent = channelText(s.channel, s.network);
  } else if (s.current) {
    const h = s.current;
    $("#now-call").textContent = h.callsign;
    $("#now-name").textContent = h.name || "";
    $("#now-meta").textContent = [heardPlace(h), h.talkgroup ? `TG ${h.talkgroup}` : "", h.room != null ? `Raum ${h.room}` : "",
      `${Math.round(h.seconds)} s`].filter(Boolean).join(" · ");
  } else {
    $("#now-call").textContent = "Ruhe";
    $("#now-name").textContent = s.channel ? `auf ${channelText(s.channel, s.network)}` : "";
    $("#now-meta").textContent = s.message || "";
  }
  $("#now-qso").hidden = !has("qso") || !qsoTarget();
  $("#channel-big").textContent = channelText(s.channel, s.network);
  const ch = s.channel;
  $("#channel-meta").textContent = ch ? (s.network === "ysf" ? (ch.room_name || "YSF")
    : `TS ${ch.timeslot} · ${ch.call_type === "private" ? "Privatruf" : "Gruppe"}`) : "Kein Kanal gewählt";
  const nets = $("#networks");
  nets.hidden = !has("netze") || (s.networks || []).length < 2;
  const wanted = (s.networks || []).join(",") + "|" + s.network;
  if (nets.dataset.key !== wanted) {
    nets.dataset.key = wanted;
    nets.replaceChildren(...(s.networks || []).map((name) => el("button", {
      type: "button", text: name.toUpperCase(), "aria-pressed": String(name === s.network),
      onclick: () => api("/network", { network: name }).then(() => toast(`Netz ${name.toUpperCase()}`)).catch(fail),
    })));
  }
  const volume = $("#volume");
  setVolumeScale(s.volume_levels);
  if (document.activeElement !== volume && s.volume != null) volume.value = s.volume;
  $("#volume-text").textContent = s.volume != null ? volumeText(s.volume) : "";
  $("#mute").setAttribute("aria-pressed", String(!!s.muted));
  const facts = s.facts || [["Station", s.station || "–"], ["Netz", (s.network || "–").toUpperCase()], ["Zustand", s.state_text || "–"],
    ["Verbindung", s.link ? s.link.text : "–"], ["WLAN", wifiText(s.wifi)], ["Version", s.version || "–"]];
  $("#facts").replaceChildren(...facts.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  const recent = s.recent || [];
  $("#recent").replaceChildren(...(recent.length ? recent.map((h) => el("li", {},
    el("b", { text: h.callsign }),
    el("span", { text: [h.name, heardPlace(h), h.talkgroup ? `TG ${h.talkgroup}` : ""].filter(Boolean).join(" · ") }),
    el("span", { class: "age", text: ago(h.seconds) }),
    has("qso") ? el("button", { type: "button", class: "ghost small pc-only", text: "QSO", title: `QSO mit ${h.callsign}`, onclick: () => openQso(h) }) : null))
    : [el("li", { class: "muted", text: "Noch niemand gehört." })]));
  renderQuick();
}

async function loadQuick() {
  const network = state.snapshot.network;
  if (!network) return;
  try { state.quick = await api(`/favorites?network=${encodeURIComponent(network)}`); renderQuick(); } catch { /* still */ }
}
function renderQuick() {
  const q = state.quick, s = state.snapshot;
  if (!q || q.network !== s.network) { if (s.network && !state.quickLoading) { state.quickLoading = true; loadQuick().finally(() => { state.quickLoading = false; }); } return; }
  const current = s.channel ? s.channel.talkgroup : null;
  const key = q.items.map((c) => c.label).join("|") + "#" + current;
  const box = $("#quick");
  if (box.dataset.key === key) return;
  box.dataset.key = key;
  box.replaceChildren(...q.items.map((ch, index) => el("button", {
    type: "button", class: ch.talkgroup === current ? "current" : "", text: channelText(ch, q.network),
    title: ch.name || "", onclick: () => api("/tune", { network: q.network, index }).catch(fail),
  })));
}

$("#tune-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const tg = $("#tune-tg").value.trim();
  if (!/^\d+$/.test(tg)) { toast("Bitte eine TG-Nummer eingeben.", { error: true }); return; }
  api("/tune", { talkgroup: Number(tg) }).then(() => { $("#tune-tg").value = ""; toast(`TG ${tg} gewählt`); }).catch(fail);
});
// Lautstärke: DigiFunk in Prozent (0–400), Portable in Stufen wie die Tasten (0.2.1.440)
function setVolumeScale(levels) {
  const volume = $("#volume");
  const scale = levels ? ["1", String(levels), "1"] : ["0", "400", "5"];
  if (volume.max !== scale[1] || volume.min !== scale[0]) { volume.min = scale[0]; volume.max = scale[1]; volume.step = scale[2]; }
  volume.dataset.levels = levels ? String(levels) : "";
}
function volumeText(value) {
  const levels = $("#volume").dataset.levels;
  return levels ? `Stufe ${value} von ${levels}` : `${value} %`;
}
let volumeTimer = 0;
$("#volume").addEventListener("input", (event) => {
  $("#volume-text").textContent = volumeText(event.target.value);
  clearTimeout(volumeTimer);
  volumeTimer = setTimeout(() => api("/volume", { volume: Number(event.target.value) }).catch(fail), 150);
});
$("#mute").addEventListener("click", () => {
  const muted = $("#mute").getAttribute("aria-pressed") !== "true";
  api("/volume", { muted }).catch(fail);
});

// ------------------------------------------------------------ Gruppen
async function loadFavorites(network, quiet = false) {
  try {
    const data = await api(`/favorites?network=${encodeURIComponent(network || "")}`);
    state.favorites = data;
    state.favNetwork = data.network;
    renderFavorites();
    if (quiet) $("#favlist").classList.add("flash");
  } catch (error) { if (!quiet) fail(error); }
}

async function favAction(body, message) {
  try {
    const data = await api("/favorites", { network: state.favNetwork, ...body });
    state.favorites = data;
    renderFavorites();
    if (message || data.change) changed(data.change, message);
  } catch (error) { fail(error); loadFavorites(state.favNetwork, true); }
}

function renderFavorites() {
  const data = state.favorites;
  if (!data) return;
  const ysf = data.network === "ysf";
  $("#fav-networks").replaceChildren(...data.networks.map((name) => el("button", {
    type: "button", text: name.toUpperCase(), "aria-pressed": String(name === data.network),
    onclick: () => loadFavorites(name),
  })));
  $("#add-options").hidden = ysf;
  $("#add-tg").placeholder = ysf ? "Reflektor-Nummer, z. B. 26200" : "z. B. 2623 oder Hessen";
  const current = state.snapshot.channel && state.snapshot.network === data.network ? state.snapshot.channel.talkgroup : null;
  const list = $("#favlist");
  const count = data.items.length;
  list.replaceChildren(...data.items.map((ch, index) => {
    const slots = data.hotlist.map((pos, slot) => pos === index ? slot + 1 : null).filter(Boolean);
    const name = el("input", { class: "fav-name", value: ch.name || "", "aria-label": `Name von ${ch.talkgroup}`, maxlength: "40" });
    name.addEventListener("change", () => favAction({ action: "rename", index, name: name.value }, "Name geändert"));
    name.addEventListener("keydown", (e) => { if (e.key === "Enter") name.blur(); });
    const hot = el("select", { "aria-label": `Schnelltaste für ${ch.talkgroup}` },
      el("option", { value: "", text: slots.length ? `FAV ${slots.join(", ")}` : "FAV –" }),
      ...[1, 2, 3, 4].map((slot) => el("option", { value: String(slot), text: `auf FAV ${slot}` })),
      ...slots.map((slot) => el("option", { value: `-${slot}`, text: `FAV ${slot} leeren` })));
    hot.addEventListener("change", () => {
      const value = Number(hot.value);
      if (value > 0) favAction({ action: "hotlist", slot: value, index }, `${ch.talkgroup} liegt auf FAV ${value}`);
      else if (value < 0) favAction({ action: "clear_hotlist", slot: -value }, `FAV ${-value} geleert`);
    });
    const tools = el("div", { class: "fav-tools" },
      ...(slots.length ? slots.map((slot) => el("span", { class: "badge", text: `FAV ${slot}` })) : []),
      ysf ? null : el("button", { type: "button", text: `TS ${ch.timeslot}`, title: "Zeitschlitz wechseln",
        onclick: () => favAction({ action: "timeslot", index }, "Zeitschlitz geändert") }),
      ysf ? null : el("button", { type: "button", text: ch.call_type === "private" ? "Privat" : "Gruppe", title: "Rufart wechseln",
        onclick: () => favAction({ action: "call_type", index }, "Rufart geändert") }),
      hot,
      el("button", { type: "button", text: "▲", "aria-label": `${ch.talkgroup} nach oben`, disabled: index === 0,
        onclick: () => move(index, index - 1) }),
      el("button", { type: "button", text: "▼", "aria-label": `${ch.talkgroup} nach unten`, disabled: index === count - 1,
        onclick: () => move(index, index + 1) }),
      el("button", { type: "button", text: "Hören", onclick: () => api("/tune", { network: data.network, index })
        .then(() => toast(`${channelText(ch, data.network)} gewählt`)).catch(fail) }),
      el("button", { type: "button", class: "danger", text: "Löschen", "aria-label": `${ch.talkgroup} löschen`,
        onclick: () => favAction({ action: "remove", index }, `${ch.label} gelöscht`) }));
    const item = el("li", { class: "fav" + (ch.talkgroup === current ? " current" : ""), draggable: "true", "data-index": String(index) },
      el("span", { class: "handle", "aria-hidden": "true", text: "⋮⋮" }),
      el("span", { class: "tg", text: String(ch.talkgroup) }),
      ysf && ch.room != null ? el("span", {}, name, el("span", { class: "muted small", text: ` Raum ${ch.room} ${ch.room_name || ""}` })) : name,
      tools);
    dragAndDrop(item, index);
    return item;
  }));
  if (!count) list.replaceChildren(el("li", { class: "muted", text: "Noch keine Gruppen – oben eine hinzufügen." }));
}

function move(from, to) {
  const count = state.favorites.items.length;
  if (to < 0 || to >= count || from === to) return;
  const order = [...Array(count).keys()];
  order.splice(to, 0, order.splice(from, 1)[0]);
  favAction({ action: "order", order }, "Reihenfolge gespeichert");
}

let dragFrom = null;
function dragAndDrop(item, index) {
  item.addEventListener("dragstart", (e) => { dragFrom = index; item.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(index)); });
  item.addEventListener("dragend", () => { item.classList.remove("dragging"); document.querySelectorAll(".fav").forEach((n) => n.classList.remove("drop-before", "drop-after")); });
  item.addEventListener("dragover", (e) => {
    if (dragFrom === null) return;
    e.preventDefault();
    const after = e.offsetY > item.offsetHeight / 2;
    item.classList.toggle("drop-after", after); item.classList.toggle("drop-before", !after);
  });
  item.addEventListener("dragleave", () => item.classList.remove("drop-before", "drop-after"));
  item.addEventListener("drop", (e) => {
    e.preventDefault();
    if (dragFrom === null) return;
    const after = item.classList.contains("drop-after");
    let to = index + (after ? 1 : 0);
    if (dragFrom < to) to -= 1;
    const from = dragFrom; dragFrom = null;
    move(from, to);
  });
}

// TG-Suche mit Vorschlägen (BrandMeister-Liste am Gerät)
let searchTimer = 0, choices = [], active = -1;
const addInput = $("#add-tg"), results = $("#tg-results");
function closeResults() { results.hidden = true; addInput.setAttribute("aria-expanded", "false"); active = -1; }
function showResults() {
  results.replaceChildren(...choices.map((c, i) => el("li", {
    role: "option", id: `tg-opt-${i}`, "aria-selected": String(i === active), text: `${c.talkgroup}  ${c.name}`,
    onmousedown: (e) => { e.preventDefault(); pick(i); },
  })));
  results.hidden = !choices.length;
  addInput.setAttribute("aria-expanded", String(!!choices.length));
  if (active >= 0) addInput.setAttribute("aria-activedescendant", `tg-opt-${active}`); else addInput.removeAttribute("aria-activedescendant");
}
function pick(i) { addInput.value = String(choices[i].talkgroup); addInput.dataset.name = choices[i].name; closeResults(); }
addInput.addEventListener("input", () => {
  delete addInput.dataset.name;
  clearTimeout(searchTimer);
  const text = addInput.value.trim();
  if (!text || state.favNetwork === "ysf") { choices = []; closeResults(); return; }
  searchTimer = setTimeout(async () => {
    try { choices = (await api(`/tg-search?q=${encodeURIComponent(text)}`)).results; active = -1; showResults(); } catch { /* still */ }
  }, 200);
});
addInput.addEventListener("keydown", (e) => {
  if (results.hidden) return;
  if (e.key === "ArrowDown") { active = Math.min(choices.length - 1, active + 1); showResults(); e.preventDefault(); }
  else if (e.key === "ArrowUp") { active = Math.max(0, active - 1); showResults(); e.preventDefault(); }
  else if (e.key === "Enter" && active >= 0) { pick(active); e.preventDefault(); }
  else if (e.key === "Escape") closeResults();
});
addInput.addEventListener("blur", () => setTimeout(closeResults, 150));
$("#add-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const tg = addInput.value.trim();
  if (!/^\d+$/.test(tg)) { toast("Bitte eine Nummer eingeben oder einen Vorschlag wählen.", { error: true }); return; }
  favAction({ action: "add", talkgroup: Number(tg), timeslot: Number($("#add-ts").value), call_type: $("#add-call").value,
    name: addInput.dataset.name || "" }, `${tg} hinzugefügt`).then(() => { addInput.value = ""; addInput.focus(); });
});

// ------------------------------------------------------------ Einstellungen
async function loadSettings(quiet = false) {
  try { state.settings = await api("/settings"); renderSettings(); }
  catch (error) { if (!quiet) fail(error); }
}

async function saveSetting(item, value, label) {
  try {
    const data = await api("/settings", { changes: { [item.key]: value } });
    state.settings = data;
    renderSettings();
    const shown = (item.kind === "step" || item.kind === "cycle") ? findSetting(data, item.key) : null;
    changed(data.change, shown ? `${label}: ${shown.value}` : `${label}: gespeichert${item.restart ? " (wirkt nach Neustart)" : ""}`);
  } catch (error) { fail(error); loadSettings(true); }
}

function findSetting(data, key) {
  for (const group of data.groups || []) for (const item of group.items) if (item.key === key) return item;
  return null;
}
function control(item) {
  const id = `set-${item.key}`;
  const save = (value) => saveSetting(item, value, item.label);
  if (item.kind === "step") {         // Portable: − Wert + wie am Gerät (0.2.1.440)
    return el("div", { class: "stepper", role: "group", "aria-label": item.label },
      el("button", { type: "button", id, text: "−", "aria-label": `${item.label} weniger`, onclick: () => save(-1) }),
      el("output", { text: item.value, "aria-live": "polite" }),
      el("button", { type: "button", text: "+", "aria-label": `${item.label} mehr`, onclick: () => save(1) }));
  }
  if (item.kind === "cycle") {        // Portable: Knopf zeigt den Wert, Klick = nächster Wert
    return el("button", { type: "button", class: item.active ? "cycle on" : "cycle", id, text: item.value,
      title: "Klicken = nächster Wert", onclick: () => save(1) });
  }
  if (item.kind === "bool") {
    return el("button", { type: "button", role: "switch", class: "switch", id, "aria-checked": String(!!item.value),
      "aria-label": item.label, disabled: item.readonly, onclick: () => save(!item.value) });
  }
  if (item.kind === "choice") {
    const select = el("select", { id, disabled: item.readonly },
      ...item.choices.map((c, i) => el("option", { value: String(i), text: c.label, selected: c.value === item.value })));
    select.addEventListener("change", () => save(item.choices[Number(select.value)].value));
    return select;
  }
  if (item.kind === "int") {
    const out = el("output", { for: id, text: `${item.value} ${item.unit}`.trim() });
    const range = el("input", { type: "range", id, min: String(item.min), max: String(item.max), step: String(item.step), value: String(item.value) });
    range.addEventListener("input", () => { out.textContent = `${range.value} ${item.unit}`.trim(); });
    range.addEventListener("change", () => save(Number(range.value)));
    return el("div", { class: "range" }, range, out);
  }
  if (item.kind === "time") {
    const input = el("input", { type: "time", id, value: item.value });
    input.addEventListener("change", () => input.value && save(input.value));
    return input;
  }
  if (item.kind === "tglist" || item.kind === "tg") {
    const text = item.kind === "tg" ? (item.value ? String(item.value) : "") : item.value.join(", ");
    const input = el("input", { id, value: text, inputmode: "numeric", placeholder: item.kind === "tg" ? "0 = keiner" : "z. B. 262, 2623, 91" });
    input.addEventListener("change", () => {
      const list = input.value.split(/[^0-9]+/).filter(Boolean).map(Number);
      save(item.kind === "tg" ? (list[0] || 0) : list);
    });
    return input;
  }
  return el("span", { text: String(item.value) });
}

function renderSettings() {
  const data = state.settings;
  if (!data) return;
  const query = $("#settings-search").value.trim().toLowerCase();
  const focused = document.activeElement && document.activeElement.id;
  const cards = data.groups.map((group) => {
    const rows = group.items.filter((item) => !query || `${item.label} ${item.hint} ${group.label}`.toLowerCase().includes(query))
      .map((item) => el("div", { class: "setting" + (item.kind === "tglist" ? " wide" : "") + (item.readonly ? " readonly" : "") },
        el("label", { for: `set-${item.key}`, text: item.label + (item.restart ? " (Neustart)" : "") }),
        control(item),
        item.hint ? el("div", { class: "hint", text: item.hint }) : null));
    return rows.length ? el("section", { class: "card", "aria-label": group.label }, el("h2", { text: group.label }), ...rows) : null;
  }).filter(Boolean);
  $("#settings").replaceChildren(...(cards.length ? cards : [el("p", { class: "muted", text: "Keine Einstellung gefunden." })]));
  if (focused && document.getElementById(focused)) document.getElementById(focused).focus();
}
$("#settings-search").addEventListener("input", renderSettings);

// ============================================================ Stufe 2: Pflege
const CARE_ROUTES = ["funkfreunde", "ausguck", "runden", "tasten", "einrichtung", "sicherung", "verlauf"];
// Navigation wie die Kacheln am Gerät (Wunsch Axel 13.12., 0.2.1.341): Funkfreunde und Ausguck teilen sich eine Ansicht
const VIEW_OF = { funkfreunde: "leute", ausguck: "leute" };
const PEOPLE_CARDS = { funkfreunde: ["friends"], ausguck: ["watch", "block"] };
const isPeople = (r) => r === "funkfreunde" || r === "ausguck";
const DESK_ROUTES = ["logbuch", "aufnahmen", "pc"];

function since(unix) {
  if (!unix) return "";
  return `zuletzt gehört ${ago(Date.now() / 1000 - unix)}`;
}
function dateText(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

// ------------------------------------------------------------ Leute
async function loadPeople(quiet = false) {
  try { state.people = await api("/people"); renderPeople(); } catch (error) { if (!quiet) fail(error); }
}
async function peopleAction(body, message) {
  try {
    const data = await api("/people", body);
    state.people = data;
    renderPeople();
    changed(data.change, message);
    return true;
  } catch (error) { fail(error); return false; }
}
function renderPeople() {
  const data = state.people;
  if (!data) return;
  const query = $("#people-search").value.trim().toLowerCase();
  const match = (item) => !query || `${item.label} ${item.dmr_id || ""}`.toLowerCase().includes(query);
  const lists = { friends: "friend", watch: "watch", block: "block" };
  for (const [key, kind] of Object.entries(lists)) {
    const card = $(`#card-${key}`);
    card.hidden = data[key] === null || !(PEOPLE_CARDS[state.route] || ["friends", "watch", "block"]).includes(key);
    if (data[key] === null) continue;
    const items = data[key].filter(match);
    $(`#list-${key}`).replaceChildren(...(items.length ? items.map((item) => personRow(kind, item))
      : [el("li", { class: "muted", text: query ? "Nichts gefunden." : "Noch niemand eingetragen." })]));
  }
}
function personRow(kind, item) {
  const station = item.callsign || `ID ${item.dmr_id}`;
  const parts = [el("b", { class: "call", text: station })];
  if (kind === "friend") {
    const name = el("input", { class: "fav-name", value: item.name || "", maxlength: "40", "aria-label": `Name von ${station}`, placeholder: "Name" });
    name.addEventListener("change", () => peopleAction({ action: "friend_update", index: item.index, station: item.callsign || String(item.dmr_id), name: name.value }));
    name.addEventListener("keydown", (e) => { if (e.key === "Enter") name.blur(); });
    parts.push(name);
  }
  const seen = el("span", { class: "muted small seen", text: since(item.seen) });
  const tools = el("div", { class: "fav-tools" });
  if (kind === "friend") {
    tools.append(el("label", { class: "inline small", for: `notify-${item.index}`, text: "Melden" }),
      el("button", { type: "button", role: "switch", class: "switch", id: `notify-${item.index}`, "aria-checked": String(item.notify),
        "aria-label": `${station} melden, wenn online`,
        onclick: () => peopleAction({ action: "friend_notify", index: item.index, notify: !item.notify }) }));
  }
  tools.append(el("button", { type: "button", class: "danger", text: kind === "block" ? "Freigeben" : "Entfernen",
    "aria-label": `${station} entfernen`, onclick: () => peopleAction({ action: `${kind}_remove`, index: item.index }) }));
  return el("li", { class: "person" }, el("div", { class: "who" }, ...parts), seen, tools);
}
$("#people-search").addEventListener("input", renderPeople);
const friendStation = $("#friend-station"), friendName = $("#friend-name");
friendStation.addEventListener("change", async () => {
  const text = friendStation.value.trim();
  if (!text || friendName.value.trim()) return;
  try { const data = await api(`/people/suggest?q=${encodeURIComponent(text)}`); if (data.name && !friendName.value) friendName.value = data.name; }
  catch { /* still */ }
});
$("#friend-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (await peopleAction({ action: "friend_add", station: friendStation.value, name: friendName.value })) {
    friendStation.value = ""; friendName.value = ""; friendStation.focus();
  }
});
document.querySelectorAll(".person-add[data-list]").forEach((form) => form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = form.querySelector("input");
  if (await peopleAction({ action: `${form.dataset.list}_add`, station: input.value })) { input.value = ""; input.focus(); }
}));

// ------------------------------------------------------------ Tasten
async function loadKeys(quiet = false) {
  try { state.keys = await api("/keys"); renderKeys(); } catch (error) { if (!quiet) fail(error); }
}
async function keyAction(body, message) {
  try { const data = await api("/keys", body); state.keys = data; renderKeys(); changed(data.change, message); }
  catch (error) { fail(error); loadKeys(true); }
}
function renderKeys() {
  const data = state.keys;
  if (!data) return;
  const focused = document.activeElement && document.activeElement.id;
  const reverse = $("#knob-reverse");
  reverse.hidden = data.knob_reverse === null;
  reverse.previousElementSibling.hidden = data.knob_reverse === null;
  reverse.setAttribute("aria-checked", String(!!data.knob_reverse));
  const pressName = { short: "kurz", long: "lang" };
  const portable = data.front === "portable";                 // Portable: Display + 3 × 3 Tasten (0.2.1.441)
  const front = portable || data.buttons.some((b) => b.id === "F1");
  $("#front-wrap").hidden = !front;
  $("#keys-help").textContent = portable
    ? "Taste im Bild anklicken, dann wählen, was kurz und lang drücken tun – wie am Gerät unter Einstellungen → Tasten. Fest: + und − (Lautstärke), ◀ ▶ kurz (blättern), OK kurz (Menü). Darunter: zwei Tasten zusammen drücken."
    : KEYS_HELP;
  if (front) (portable ? renderFrontPortable() : renderFront());
  if (portable) { renderCombos(data); return; }
  const rest = front ? data.buttons.filter((b) => !FRONT_KEYS.has(b.id)) : data.buttons;
  $("#keypad-title").textContent = "Tischaufbau und Handmikrofon";
  $("#keypad-title").hidden = !front || !rest.length;
  $("#keypad").replaceChildren(...rest.map((button) => el("div", { class: "keycap" + (button.short.action === "none" && button.long.action === "none" ? " empty" : "") },
    el("div", { class: "keycap-name", text: button.name }),
    ...data.presses.map((press) => {
      const id = `key-${button.id}-${press}`;
      const select = el("select", { id, "aria-label": `${button.name} ${pressName[press]}` },
        ...data.actions.map((a) => el("option", { value: a.value, text: a.label, selected: a.value === button[press].action })));
      select.addEventListener("change", () => keyAction({ action: "assign", button: button.id, press, value: select.value }));
      return el("label", { class: "keyslot", for: id }, el("span", { class: "muted small", text: pressName[press] }), select);
    }))));
  if (focused && document.getElementById(focused)) document.getElementById(focused).focus();
}
$("#knob-reverse").addEventListener("click", () => keyAction({ action: "knob_reverse", value: $("#knob-reverse").getAttribute("aria-checked") !== "true" }));
$("#keys-reset").addEventListener("click", async () => {
  if (await ask("Alle Tasten auf die Werkseinstellung zurücksetzen?", "Zurücksetzen", true)) keyAction({ action: "reset" });
});

// ------------------------------------------------------------ Einrichtung: Kennwort (Portable, 0.2.1.444)
$("#password-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  const password = String(form.get("password") || "");
  if (password !== String(form.get("repeat") || "")) { toast("Die beiden Kennwörter sind verschieden."); return; }
  try {
    const data = await api("/password", { password });
    event.target.reset();
    toast(data.message || "Kennwort gespeichert.");
  } catch (error) { fail(error); }
});

// ------------------------------------------------------------ Einrichtung: Stationen
async function loadStations(quiet = false) {
  try { state.stations = await api("/stations"); renderStations(); }
  catch (error) { if (error.status === 404) $("#card-stations").hidden = true; else if (!quiet) fail(error); }
}
async function stationAction(body, message) {
  try {
    const data = await api("/stations", body);
    if (data.restarting) { toast("Station wird gewechselt – DigiFunk startet neu …", { seconds: 15 }); return true; }
    state.stations = data; renderStations(); changed(data.change, message, { restart: data.restart });
    return true;
  } catch (error) { fail(error); return false; }
}
function renderStations() {
  const data = state.stations;
  if (!data) return;
  $("#stations").replaceChildren(...(data.stations.length ? data.stations.map((st) => {
    const edit = el("form", { class: "stack inset", hidden: true, autocomplete: "off" },
      el("label", { text: "Rufzeichen" }, el("input", { name: "callsign", value: st.callsign, maxlength: "12" })),
      el("label", { text: "DMR-ID" }, el("input", { name: "dmr_id", inputmode: "numeric", maxlength: "12",
        value: st.hotspot_suffix ? `${st.dmr_id}${String(st.hotspot_suffix).padStart(2, "0")}` : String(st.dmr_id) })),
      el("label", { text: "Neues Hotspot-Kennwort (leer = bleibt)" }, el("input", { name: "password", type: "password", autocomplete: "new-password" })),
      el("div", { class: "row" }, el("button", { type: "submit", class: "primary", text: "Speichern" }),
        el("button", { type: "button", class: "ghost", text: "Abbrechen", onclick: () => { edit.hidden = true; } })));
    edit.addEventListener("submit", (e) => {
      e.preventDefault();
      const f = new FormData(edit);
      stationAction({ action: "update", id: st.id, callsign: f.get("callsign"), dmr_id: f.get("dmr_id"), password: f.get("password") });
    });
    return el("li", { class: "line" + (st.active ? " current" : "") },
      el("div", { class: "who" }, el("b", { text: st.callsign }), el("span", { class: "muted", text: st.label.split(" · ")[1] || "" }),
        st.active ? el("span", { class: "badge", text: "aktiv" }) : null, st.pending ? el("span", { class: "badge", text: "nach Neustart" }) : null),
      el("div", { class: "fav-tools" },
        st.active ? null : el("button", { type: "button", class: "primary", text: "Wechseln", onclick: async () => {
          if (await ask(`Auf ${st.callsign} wechseln? DigiFunk startet dafür neu.`, "Wechseln")) stationAction({ action: "switch", id: st.id });
        } }),
        el("button", { type: "button", text: "Ändern", onclick: () => { edit.hidden = !edit.hidden; } }),
        st.active ? null : el("button", { type: "button", class: "danger", text: "Löschen", onclick: async () => {
          if (await ask(`${st.callsign} löschen? Auch ihre Listen und ihr Logbuch auf diesem Gerät werden gelöscht.`, "Löschen", true)) {
            stationAction({ action: "remove", id: st.id });
          }
        } })),
      edit);
  }) : [el("li", { class: "muted", text: "Noch keine Station – die Station aus der Ersteinrichtung erscheint, sobald eine zweite angelegt wird." })]));
}
$("#station-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target, f = new FormData(form);
  if (await stationAction({ action: "add", callsign: f.get("callsign"), dmr_id: f.get("dmr_id"), password: f.get("password") })) {
    form.reset(); $("#station-new").open = false;
  }
});

// ------------------------------------------------------------ Einrichtung: WLAN
function bars(signal) { return signal == null ? "" : signal >= 75 ? "▂▄▆█" : signal >= 50 ? "▂▄▆" : signal >= 25 ? "▂▄" : "▂"; }
async function loadWifi(quiet = false) {
  try { state.wifi = await api("/wifi"); renderWifi(); } catch (error) { if (!quiet) fail(error); }
}
async function wifiAction(body, message) {
  try {
    const data = await api("/wifi", body);
    state.wifi = data; renderWifi(); changed(data.change, message);
    return true;
  } catch (error) {
    if (error.data && error.data.confirm) {
      if (await ask(error.message, "Fortfahren")) return wifiAction({ ...body, confirm: true }, message);
      return false;
    }
    fail(error); return false;
  }
}
function renderWifi() {
  const data = state.wifi;
  if (!data) return;
  if (!data.available) {
    $("#wifi-state").textContent = "WLAN-Verwaltung ist hier nicht verfügbar (NetworkManager fehlt).";
    $("#wifi-scan").hidden = true;
    $("#wifi-profiles").replaceChildren();
    return;
  }
  const st = data.state || {};
  $("#wifi-state").textContent = st.ssid ? `Verbunden mit ${st.profile || st.ssid} (${st.ssid})${st.signal != null ? ` · ${st.signal} %` : ""}`
    : st.connected ? "Verbunden (Kabel)" : "Kein WLAN verbunden.";
  const list = data.profiles;
  const order = list.map((p) => p.uuid);
  const moveTo = (index, delta) => {
    const next = [...order];
    next.splice(index + delta, 0, next.splice(index, 1)[0]);
    wifiAction({ action: "order", order: next }, "Rangfolge gespeichert");
  };
  $("#wifi-profiles").replaceChildren(...(list.length ? list.map((p, index) => el("li", { class: "line" + (p.active ? " current" : "") },
    el("div", { class: "who" }, el("span", { class: "rank", text: String(index + 1) }), el("b", { text: p.name }),
      el("span", { class: "muted small", text: p.ssid !== p.name ? p.ssid : "" }),
      el("span", { class: "badge" + (p.active ? "" : " dim"), text: p.active ? "✓ verbunden" : p.in_range ? "in Reichweite" : "–" })),
    el("div", { class: "fav-tools" },
      el("button", { type: "button", text: "▲", "aria-label": `${p.name} bevorzugen`, disabled: index === 0, onclick: () => moveTo(index, -1) }),
      el("button", { type: "button", text: "▼", "aria-label": `${p.name} weiter nach hinten`, disabled: index === list.length - 1, onclick: () => moveTo(index, 1) }),
      p.active ? null : el("button", { type: "button", class: "primary", text: "Verbinden", onclick: () => wifiAction({ action: "connect", uuid: p.uuid }) }),
      el("button", { type: "button", text: "Umbenennen", onclick: async () => {
        const name = window.prompt(`Neuer Name für „${p.name}“`, p.name);
        if (name && name.trim() && name.trim() !== p.name) wifiAction({ action: "rename", uuid: p.uuid, name: name.trim() });
      } }),
      el("button", { type: "button", text: "Kennwort", onclick: () => openWifiForm({ uuid: p.uuid, name: p.name }) }),
      el("button", { type: "button", class: "danger", text: "Entfernen", onclick: async () => {
        if (await ask(`WLAN „${p.name}“ entfernen? Das Kennwort ist dann weg.`, "Entfernen", true)) wifiAction({ action: "remove", uuid: p.uuid });
      } }))))
    : [el("li", { class: "muted", text: "Noch kein Netz gespeichert." })]));
}
function renderNetworks() {
  const networks = state.networks || [];
  $("#wifi-networks").replaceChildren(...networks.map((n) => el("li", { class: "line" },
    el("div", { class: "who" }, el("span", { class: "signal", text: bars(n.signal), "aria-label": `${n.signal} Prozent` }), el("b", { text: n.ssid }),
      el("span", { class: "muted small", text: n.security === "open" ? "offen" : n.security === "enterprise" ? "802.1X" : "verschlüsselt" }),
      n.known ? el("span", { class: "badge dim", text: "gespeichert" }) : null),
    n.known ? null : el("button", { type: "button", text: "Hinzufügen …", onclick: () => openWifiForm({ ssid: n.ssid, security: n.security }) }))));
}
let wifiForm = {};
function openWifiForm(options) {
  wifiForm = options;
  const form = $("#wifi-form");
  form.reset();
  form.hidden = false;
  const passwordOnly = !!options.uuid;
  $("#wifi-form-title").textContent = passwordOnly ? `Kennwort für „${options.name}“` : options.ssid ? `Neues Netz: ${options.ssid}` : "Verstecktes Netz";
  for (const name of ["ssid", "kind", "name", "hidden"]) form.elements[name].closest("label").hidden = passwordOnly;
  form.elements.ssid.value = options.ssid || "";
  form.elements.ssid.closest("label").hidden = passwordOnly || !!options.ssid;
  $("#wifi-pass-label").hidden = options.security === "open";
  (passwordOnly || options.ssid ? form.elements.password : form.elements.ssid).focus();
}
$("#wifi-cancel").addEventListener("click", () => { $("#wifi-form").hidden = true; });
$("#wifi-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target, f = new FormData(form);
  let ok;
  if (wifiForm.uuid) ok = await wifiAction({ action: "password", uuid: wifiForm.uuid, password: f.get("password") }, "Kennwort geändert");
  else {
    toast("Verbinde … (bis zu 30 s)", { seconds: 30 });
    ok = await wifiAction({ action: "add", ssid: f.get("ssid"), kind: f.get("kind"), name: f.get("name"), password: f.get("password") || "",
      security: wifiForm.security || "psk", hidden: f.get("hidden") === "on" });
  }
  if (ok) { form.hidden = true; state.networks = null; renderNetworks(); }
});
$("#wifi-scan").addEventListener("click", async () => {
  const button = $("#wifi-scan");
  button.disabled = true; button.textContent = "Suche …";
  try {
    const data = await api("/wifi/scan");
    state.wifi = data; state.networks = data.networks; renderWifi(); renderNetworks();
    $("#wifi-networks").append(el("li", { class: "line" }, el("span", { class: "muted", text: "Netz nicht dabei?" }),
      el("button", { type: "button", text: "Verstecktes Netz …", onclick: () => openWifiForm({}) })));
  } catch (error) { fail(error); }
  finally { button.disabled = false; button.textContent = "Netze in Reichweite suchen …"; }
});

// ------------------------------------------------------------ Sicherung
async function loadBackup(quiet = false) {
  try { state.backup = await api("/backup"); renderBackup(); } catch (error) { if (!quiet) fail(error); }
}
async function backupAction(body) {
  try {
    const data = await api("/backup", body);
    state.backup = data; renderBackup();
    if (data.change) changed(data.change, data.message, { restart: data.restart }); else if (data.message) toast(data.message);
    return data;
  } catch (error) { fail(error); return null; }
}
function packageRow(item) {
  const kind = item.kind === "sicherung" ? "Sicherung" : "Paket";
  return el("li", { class: "line" + (state.previewId === item.id ? " current" : "") },
    el("div", { class: "who" }, el("span", { class: "badge" + (item.kind === "sicherung" ? "" : " dim"), text: kind }),
      el("b", { text: item.name }), el("span", { class: "muted small", text: `${dateText(item.created)} · ${item.favorites} Gruppen${has("runden") ? ` · ${item.rounds} Funkrunden` : ""}` })),
    el("div", { class: "fav-tools" },
      el("button", { type: "button", class: "primary", text: "Vorschau", onclick: () => showPreview(item) }),
      el("a", { class: "button", href: `${API}/backup/download?id=${encodeURIComponent(item.id)}`, download: "", text: "Herunterladen" }),
      el("button", { type: "button", class: "danger", text: "Löschen", "aria-label": `${item.name} löschen`, onclick: async () => {
        if (await ask(`„${item.name}“ löschen?`, "Löschen", true)) backupAction({ action: "remove", id: item.id });
      } })));
}
function renderBackup() {
  const data = state.backup;
  if (!data) return;
  $("#packages").replaceChildren(...(data.packages.length ? data.packages.map(packageRow)
    : [el("li", { class: "muted", text: "Noch kein Paket – oben sichern oder eine Datei einspielen." })]));
  $("#auto-packages").replaceChildren(...(data.auto.length ? data.auto.map(packageRow)
    : [el("li", { class: "muted", text: "Die erste automatische Sicherung entsteht heute Nacht (ab 3 Uhr) oder beim nächsten Start." })]));
}
function diffList(title, items, cls) {
  if (!items || !items.length) return null;
  return el("div", { class: "diff" }, el("h3", { text: `${title} (${items.length})` }),
    el("ul", { class: "chips static" }, ...items.map((t) => el("li", { class: cls, text: t }))));
}
async function showPreview(item) {
  state.previewId = item.id;
  renderBackup();
  const box = $("#preview");
  box.replaceChildren(el("h2", { text: "Vorschau" }), el("p", { class: "muted", text: "Lade …" }));
  let p;
  try { p = await api(`/backup/preview?id=${encodeURIComponent(item.id)}`); } catch (error) { fail(error); return; }
  const parts = [el("h2", { text: "Vorschau" }), el("h3", { class: "big", text: p.name }),
    el("p", { class: "muted", text: `${p.kind === "sicherung" ? "Gerätesicherung" : "Paket"} vom ${dateText(p.created)} · lädt: ${p.parts.join(", ") || "nichts"}` })];
  if (p.favorites) {
    const f = p.favorites;
    parts.push(el("p", { text: `Gruppen: ${f.added.length} neu, ${f.removed.length} fallen weg, ${f.kept} bleiben${f.order_changed ? " (neue Reihenfolge)" : ""}.` }));
    parts.push(diffList("Neu", f.added, "add"), diffList("Fallen weg", f.removed, "remove"));
  }
  if (p.hotlist && p.hotlist.length) {
    parts.push(el("div", { class: "diff" }, el("h3", { text: "FAV 1–4" }),
      el("ul", { class: "plain" }, ...p.hotlist.map((h) => el("li", { text: `FAV ${h.slot}: ${h.before || "–"} → ${h.after || "–"}` })))));
  }
  if (p.rounds) parts.push(el("p", { text: `Funkrunden: ${p.rounds.before} → ${p.rounds.after}${p.rounds.names.length ? ` (${p.rounds.names.join(", ")})` : ""}` }));
  if (p.settings && p.settings.length) parts.push(diffList("Einstellungen, die sich ändern", p.settings, ""));
  if (p.station) parts.push(el("p", { text: `Station: ${p.station} (das Hotspot-Kennwort bleibt wie es ist)` }));
  parts.push(el("div", { class: "row" }, el("button", { type: "button", class: "primary", text: "Jetzt laden", onclick: async () => {
    const what = !has("runden")
      ? (p.kind === "sicherung" ? `${["Gruppen", ...p.parts.filter((x) => x !== "Favoriten und Hotlist")].join(", ")} werden ersetzt.` : "Gruppen und FAV 1–4 werden ersetzt.")
      : p.kind === "sicherung" ? "Gruppen, Funkrunden, Einstellungen, Tasten und Station werden ersetzt." : "Gruppen, FAV 1–4 und Funkrunden werden ersetzt.";
    if (await ask(`„${p.name}“ laden? ${what} Vorher wird der aktuelle Stand gesichert.`, "Laden")) {
      const data = await backupAction({ action: "apply", id: item.id });
      if (data) showPreview(item);
    }
  } })));
  box.replaceChildren(...parts.filter(Boolean));
}
$("#backup-now").addEventListener("click", () => backupAction({ action: "save_backup" }));
$("#package-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (await backupAction({ action: "save_package", name: $("#package-name").value })) $("#package-name").value = "";
});
async function uploadFile(file) {
  if (!file) return;
  if (file.size > 1_000_000) { toast("Die Datei ist zu groß für ein Paket.", { error: true }); return; }
  const data = await backupAction({ action: "upload", file_name: file.name, content: await file.text() });
  const added = data && data.packages.find((p) => p.id.startsWith((file.name || "").replace(/\.json$/i, "").replace(/[^\w-]+/g, "_").slice(0, 40)));
  if (added) showPreview(added);
}
$("#upload").addEventListener("change", (e) => { uploadFile(e.target.files[0]); e.target.value = ""; });
const drop = $("#drop");
drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
drop.addEventListener("dragleave", () => drop.classList.remove("over"));
drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); uploadFile(e.dataTransfer.files[0]); });

// ------------------------------------------------------------ Verlauf
async function loadHistory(quiet = false) {
  try { state.history = await api("/history"); renderHistory(); } catch (error) { if (!quiet) fail(error); }
}
function renderHistory() {
  const data = state.history;
  if (!data) return;
  const filter = state.historyFilter;
  const entries = data.entries.filter((e) => !filter || e.source === filter);
  $("#history").replaceChildren(...(entries.length ? entries.map((e) => el("li", { class: "event" + (e.undone ? " undone" : "") },
    el("time", { datetime: e.time, text: dateText(e.time) }),
    el("span", { class: "badge" + (e.source === "device" ? "" : " dim"), text: e.source === "device" ? "Gerät" : "Browser" }),
    el("span", { class: "what", text: e.text + (e.undone ? " (zurückgenommen)" : "") }),
    e.undo ? el("button", { type: "button", text: "Rückgängig", onclick: () => undoChange(e.id) }) : el("span"))) :
    [el("li", { class: "muted", text: "Noch keine Änderung." })]));
}
document.querySelectorAll("#history-filter button").forEach((button) => button.addEventListener("click", () => {
  state.historyFilter = button.dataset.filter;
  document.querySelectorAll("#history-filter button").forEach((b) => b.setAttribute("aria-pressed", String(b === button)));
  renderHistory();
}));

// ============================================================ Stufe 3 (0.2.1.339): PC und Logbuch
const OSM = "https://tile.openstreetmap.org";
const SVG_NS = "http://www.w3.org/2000/svg";
function icon(kind) {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("class", "cap-icon");
  const paths = {
    power: ["M12 3v9", "M6.3 6.3a8 8 0 1 0 11.4 0"],
    mute: ["M4 9h4l5-4v14l-5-4H4z", "M16 9l5 6", "M21 9l-5 6"],
    save: ["M5 3h11l3 3v15H5z", "M8 3v5h7V3", "M8 13h8v8H8z"],
    heart: ["M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"],
  }[kind] || [];
  for (const d of paths) {
    const path = document.createElementNS(SVG_NS, "path");
    path.setAttribute("d", d);
    svg.append(path);
  }
  return svg;
}
function dur(seconds) {
  const s = Math.round(seconds || 0);
  if (s < 3600) return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  return `${Math.floor(s / 3600)}:${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}
function bytes(n) { return n >= 1e6 ? `${(n / 1e6).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(n / 1e3))} kB`; }
function qsoChannel(q) {
  if (q.network === "ysf") return `YSF ${q.talkgroup || "?"}${q.room != null ? ` · Raum ${q.room}` : ""}`;
  return q.talkgroup ? `TG ${q.talkgroup} · TS ${q.timeslot}` : "DMR";
}

// ------------------------------------------------------------ Tastenbild (wie die echte Front, Foto 12.12.)
// links: Ein/Aus (fest), Stumm, REC · Mitte: Display · rechts: LEDs, Drehregler (fest), ◀ ▶ / − + / Diskette Herz,
// darunter 5 × 3: F1 F2 F3 DMR YSF · F4 F5 F6 FN AGC · F7 F8 F9 FUNC PTT (fest)
const FRONT_LEFT = ["POWER", "MUTE", "REC"];
const FRONT_SIDE = ["TG_PREV", "TG_NEXT", "VOL_DOWN", "VOL_UP", "SAVE", "BUDDY"];
const FRONT_GRID = ["F1", "F2", "F3", "DMR", "YSF", "F4", "F5", "F6", "FN", "AGC", "F7", "F8", "F9", "FUNC", "PTT"];
const FRONT_FIXED = { POWER: "Ein/Aus", PTT: "Senden (PTT)", KNOB: "Drehregler: Lautstärke, drücken = Menü" };
const FRONT_KEYS = new Set([...FRONT_LEFT, ...FRONT_SIDE, ...FRONT_GRID]);
const CAP_TEXT = { TG_PREV: "◀", TG_NEXT: "▶", VOL_DOWN: "−", VOL_UP: "+", PLUS: "+", MINUS: "−", LEFT: "◀", RIGHT: "▶" };
const KEYS_HELP = "Jede Taste hat zwei Plätze: kurz drücken und lang drücken. Taste im Bild anklicken, dann die Funktion wählen. Liegt eine Funktion schon auf einer anderen Taste, wandert sie hierher (der Letzte gewinnt – wie am Gerät). Ein/Aus, PTT und der Drehregler sind fest (grau).";
const CAP_ICON = { POWER: "power", MUTE: "mute", SAVE: "save", BUDDY: "heart" };

function keyById(id) { return state.keys && state.keys.buttons.find((b) => b.id === id); }
function actionShort(button) {
  if (!button) return "";
  const parts = [];
  if (button.short.action !== "none") parts.push(button.short.label);
  if (button.long && button.long.action !== "none") parts.push(`lang: ${button.long.label}`);
  return parts.join(" · ") || "frei";
}
function fixedText(id) {
  const button = keyById(id);
  return (button && button.fixed) || (state.keys && state.keys.front === "portable" ? "" : FRONT_FIXED[id]) || "";
}
function frontCap(id, cls = "") {
  const fixed = fixedText(id);
  const button = keyById(id);
  if (!fixed && !button) return el("span", { class: "cap ghost-cap", "aria-hidden": "true" });
  const face = CAP_ICON[id] ? icon(CAP_ICON[id]) : el("span", { class: "cap-text", text: CAP_TEXT[id] || id });
  const name = fixed ? id : button.name;
  const label = fixed ? `${name}: fest – ${fixed}` : `${name}: ${actionShort(button)}`;
  const cap = el("button", { type: "button", class: `cap ${cls}${fixed ? " fixed" : ""}${state.keySelected === id ? " selected" : ""}`,
    "aria-label": label, title: label, "data-key": id, "aria-pressed": fixed ? null : String(state.keySelected === id),
    onclick: () => selectKey(id) }, face);
  if (!fixed) cap.append(el("span", { class: "cap-fn", "aria-hidden": "true", text: button.short.action === "none" ? "" : button.short.label }));
  return cap;
}
function renderFront() {
  const knob = el("button", { type: "button", class: "knob fixed", "aria-label": `Drehregler: fest – ${FRONT_FIXED.KNOB}`,
    title: FRONT_FIXED.KNOB, onclick: () => selectKey("KNOB") }, el("span", { class: "knob-mark", "aria-hidden": "true" }));
  $("#front").replaceChildren(
    el("div", { class: "front-left" }, ...FRONT_LEFT.map((id) => frontCap(id, "side"))),
    el("div", { class: "front-display", "aria-hidden": "true" },
      el("div", { class: "lcd", id: "front-lcd" }, el("div", { class: "lcd-top", id: "lcd-top" }), el("div", { class: "lcd-main", id: "lcd-main" }),
        el("div", { class: "lcd-sub", id: "lcd-sub" })),
      el("div", { class: "front-logo", text: "DigiFunk" }, el("small", { text: " by DK7EE" }))),
    el("div", { class: "front-right" },
      el("div", { class: "front-upper" },
        el("div", { class: "knob-zone" },
          el("div", { class: "leds" }, el("span", { class: "led rx", id: "led-rx", title: "RX" }, el("small", { text: "RX" })),
            el("span", { class: "led tx", id: "led-tx", title: "TX" }, el("small", { text: "TX" }))),
          knob),
        el("div", { class: "side-keys" }, ...FRONT_SIDE.map((id) => frontCap(id, "small")))),
      el("div", { class: "grid-keys" }, ...FRONT_GRID.map((id) => frontCap(id)))));
  renderFrontLive();
  renderKeyEditor();
}
function renderFrontLive() {
  if (!$("#front-lcd")) return;
  const s = state.snapshot;
  if ($("#led-rx")) {                                   // das Portable hat keine LEDs
    $("#led-rx").classList.toggle("on", !!s.current && !s.transmitting);
    $("#led-tx").classList.toggle("on", !!s.transmitting);
  }
  $("#lcd-top").textContent = `${(s.network || "dmr").toUpperCase()} · ${s.state_text || ""}`;
  $("#lcd-main").textContent = channelText(s.channel, s.network);
  $("#lcd-sub").textContent = s.transmitting ? "sendet …" : s.current ? `▶ ${s.current.callsign} ${s.current.name || ""}` : "";
}
function selectKey(id) {
  state.keySelected = id;
  document.querySelectorAll("#front .cap, #front .knob").forEach((cap) => {
    const on = cap.dataset.key === id || (id === "KNOB" && cap.classList.contains("knob"));
    cap.classList.toggle("selected", on);
    if (cap.hasAttribute("aria-pressed")) cap.setAttribute("aria-pressed", String(on));
  });
  renderKeyEditor();
  const first = $("#key-editor select");
  if (first) first.focus();
}
function renderKeyEditor() {
  const box = $("#key-editor");
  const id = state.keySelected;
  if (!id) { box.replaceChildren(el("h2", { text: "Taste" }), el("p", { class: "muted", text: "Eine Taste im Bild anklicken." })); return; }
  if (fixedText(id)) {
    const shown = keyById(id) ? keyById(id).name : id === "KNOB" ? "Drehregler" : id;
    box.replaceChildren(el("h2", { text: "Taste" }), el("h3", { class: "big", text: shown }),
      el("p", { text: `Fest belegt: ${fixedText(id)}.` }),
      el("p", { class: "muted small", text: id === "PTT" ? "Senden geht nur am Gerät – nie aus dem Browser." : "Diese Taste lässt sich nicht umbelegen." }));
    return;
  }
  const button = keyById(id);
  if (!button) return;
  const data = state.keys;
  const pressName = { short: "Kurz drücken", long: "Lang drücken" };
  if (data.front === "portable") {                          // je Druckart eigene Auswahl, fest = Text (0.2.1.446)
    box.replaceChildren(el("h2", { text: "Taste" }), el("h3", { class: "big", text: button.name }),
      ...data.presses.map((press) => {
        const slot = button[press];
        if (slot.fixed) return el("p", { class: "keyslot wide" }, el("span", { text: pressName[press] }),
          el("span", { class: "muted", text: slot.action === "fixed" ? `fest: ${slot.label}` : "–" }));
        const sid = `front-${id}-${press}`;
        const select = el("select", { id: sid },
          ...slot.choices.map((a) => el("option", { value: a.value, text: a.label, selected: a.value === slot.action })));
        select.addEventListener("change", () => keyAction({ action: "assign", button: id, press, value: select.value }));
        return el("label", { class: "keyslot wide", for: sid }, el("span", { text: pressName[press] }), select);
      }));
    return;
  }
  box.replaceChildren(el("h2", { text: "Taste" }), el("h3", { class: "big", text: button.name }),
    ...data.presses.map((press) => {
      const sid = `front-${id}-${press}`;
      const select = el("select", { id: sid },
        ...data.actions.map((a) => el("option", { value: a.value, text: a.label, selected: a.value === button[press].action })));
      select.addEventListener("change", () => keyAction({ action: "assign", button: id, press, value: select.value }));
      return el("label", { class: "keyslot wide", for: sid }, el("span", { text: pressName[press] }), select);
    }));
}

// Portable: zwei Tasten zusammen drücken (0.2.1.446)
function renderCombos(data) {
  const combos = data.combos || [];
  $("#keypad-title").textContent = "Zusammen drücken";
  $("#keypad-title").hidden = !combos.length;
  const focused = document.activeElement && document.activeElement.id;
  $("#keypad").replaceChildren(...combos.map((combo) => {
    const id = `combo-${combo.id}`;
    const select = el("select", { id, "aria-label": `${combo.name} zusammen` },
      ...combo.choices.map((a) => el("option", { value: a.value, text: a.label, selected: a.value === combo.action })));
    select.addEventListener("change", () => keyAction({ action: "assign", button: combo.id, press: "combo", value: select.value }));
    return el("div", { class: "keycap" + (combo.action === "none" ? " empty" : "") },
      el("div", { class: "keycap-name", text: combo.name }),
      el("label", { class: "keyslot combo", for: id }, select));
  }));
  if (focused && document.getElementById(focused)) document.getElementById(focused).focus();
}

// Portable (0.2.1.441): Display links, daneben 3 × 3 Tasten, rechts Lautsprecher über der Mikrofonbuchse
function renderFrontPortable() {
  const data = state.keys;
  $("#front").replaceChildren(el("div", { class: "front-portable" },
    el("div", { class: "front-display", "aria-hidden": "true" },
      el("div", { class: "lcd", id: "front-lcd" }, el("div", { class: "lcd-top", id: "lcd-top" }), el("div", { class: "lcd-main", id: "lcd-main" }),
        el("div", { class: "lcd-sub", id: "lcd-sub" })),
      el("div", { class: "front-logo", text: "DigiFunk Portable" }, el("small", { text: " by DK7EE" }))),
    el("div", { class: "grid-keys three" }, ...data.rows.flat().map((id) => frontCap(id))),
    el("div", { class: "front-side", "aria-hidden": "true" },
      el("div", { class: "speaker" }), el("div", { class: "rj45", title: "Mikrofonbuchse (Yaesu-Handmikro)" }))));
  renderFrontLive();
  renderKeyEditor();
}

// ------------------------------------------------------------ Logbuch: Tabelle
async function loadLogTab(quiet = false) {
  if (state.logTab === "stats") return loadStats(quiet);
  if (state.logTab === "map") return loadMap(quiet);
  return loadLog(quiet);
}
async function loadLog(quiet = false) {
  try { state.log = await api("/logbook"); renderLog(); } catch (error) { if (!quiet) fail(error); }
}
function logMatches(q, words) {
  const hay = `${q.callsign} ${q.name} ${q.city} ${q.country} ${q.talkgroup} ${q.network}`.toLowerCase();
  return words.every((w) => hay.includes(w));
}
function renderLog() {
  const data = state.log;
  if (!data) return;
  const words = $("#log-search").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const { key, dir } = state.logSort;
  const rows = data.qsos.filter((q) => (!state.logNet || q.network === state.logNet) && logMatches(q, words));
  rows.sort((a, b) => {
    const x = key === "country" ? `${a.country} ${a.city}` : a[key], y = key === "country" ? `${b.country} ${b.city}` : b[key];
    if (typeof x === "number" || typeof x === "boolean") return (Number(x) - Number(y)) * dir;
    return String(x || "").localeCompare(String(y || ""), "de") * dir;
  });
  document.querySelectorAll("#logtable th").forEach((th) => {
    const b = th.querySelector("button");
    if (!b) return;
    if (b.dataset.sort === key) th.setAttribute("aria-sort", dir > 0 ? "ascending" : "descending"); else th.removeAttribute("aria-sort");
  });
  const shown = rows.slice(0, state.logLimit);
  $("#log-summary").textContent = `${rows.length} von ${data.qsos.length} QSOs${data.qsos.length >= data.limit ? ` (die neuesten ${data.limit})` : ""}`
    + (data.qrz_ready ? " · QRZ.com eingerichtet" : "");
  $("#logrows").replaceChildren(...(shown.length ? shown.map((q) => el("tr", {},
    el("td", { class: "nowrap", text: dateText(q.worked_at) }),
    el("th", { scope: "row" }, el("b", { class: "call", text: q.callsign })),
    el("td", { text: q.name || "" }),
    el("td", { text: [q.city, q.country].filter(Boolean).join(", ") }),
    el("td", { class: "nowrap" }, el("span", { class: "badge" + (q.network === "ysf" ? "" : " dim"), text: q.network.toUpperCase() }), " ", qsoChannel(q)),
    el("td", {}, q.qrz ? el("span", { class: "ok", text: "✓", title: "bei QRZ.com", "aria-label": "bei QRZ.com" })
      : data.qrz_ready ? el("button", { type: "button", class: "mini", text: "senden", "aria-label": `${q.callsign} an QRZ.com senden`,
        onclick: () => logAction({ action: "send_qrz", id: q.id }) }) : el("span", { class: "muted", text: "–" })),
    el("td", {}, el("button", { type: "button", class: "mini danger", text: "Löschen", "aria-label": `QSO mit ${q.callsign} löschen`,
      onclick: () => deleteQso(q) })))) : [el("tr", {}, el("td", { colspan: "7", class: "muted", text: data.qsos.length ? "Nichts gefunden." : (state.device.kind === "digifunk" ? "Noch kein QSO geloggt – am Gerät mit der Diskette." : "Noch kein QSO geloggt – am Gerät: Zuletzt gehört → Station → QSO loggen.") }))]));
  $("#log-more").hidden = rows.length <= shown.length;
}
async function logAction(body) {
  try {
    const data = await api("/logbook", body);
    state.log = data; renderLog();
    if (data.change) changed(data.change, data.message); else if (data.message) toast(data.message);
    return true;
  } catch (error) { fail(error); return false; }
}
async function deleteQso(q) {
  const data = state.log;
  const udp = data.udp ? " Was per UDP an ein Logprogramm ging, bleibt dort." : "";
  const check = q.qrz && data.qrz_key ? "auch bei QRZ.com löschen" : "";
  if (await ask(`QSO mit ${q.callsign} vom ${dateText(q.worked_at)} löschen? Das geht nicht rückgängig.${udp}`, "Löschen", true, check)) {
    logAction({ action: "delete", id: q.id, qrz: !!check && $("#ask-check").checked });
  }
}
$("#log-search").addEventListener("input", () => { state.logLimit = 200; renderLog(); });
$("#log-more").addEventListener("click", () => { state.logLimit += 500; renderLog(); });
document.querySelectorAll("#logtable th button").forEach((b) => b.addEventListener("click", () => {
  const key = b.dataset.sort;
  state.logSort = { key, dir: state.logSort.key === key ? -state.logSort.dir : (key === "worked_at" ? -1 : 1) };
  renderLog();
}));
document.querySelectorAll("#log-network button").forEach((b) => b.addEventListener("click", () => {
  state.logNet = b.dataset.net;
  document.querySelectorAll("#log-network button").forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
  renderLog();
}));
function setLogTab(tab) {
  state.logTab = tab;
  document.querySelectorAll("#log-tabs button").forEach((o) => o.setAttribute("aria-pressed", String(o.dataset.tab === tab)));
  $("#log-table-panel").hidden = tab !== "table";
  $("#log-stats-panel").hidden = tab !== "stats";
  $("#log-map-panel").hidden = tab !== "map";
  loadLogTab();
}
document.querySelectorAll("#log-tabs button").forEach((b) => b.addEventListener("click", () => setLogTab(b.dataset.tab)));

// ------------------------------------------------------------ Logbuch: Statistik
async function loadStats(quiet = false) {
  try { state.stats = await api("/logbook/stats"); renderStats(); } catch (error) { if (!quiet) fail(error); }
}
const WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const MONTHS = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
function barChart(title, items, { vertical = false, every = 1 } = {}) {
  const max = Math.max(1, ...items.map((i) => i.value));
  return el("article", { class: "card" }, el("h2", { text: title }),
    el("ol", { class: vertical ? "vbars" : "hbars", "aria-label": title }, ...items.map((i, n) => {
      const bar = el("span", { class: "bar", "aria-hidden": "true" });
      if (vertical) bar.style.height = `${(i.value / max) * 100}%`; else bar.style.width = `${(i.value / max) * 100}%`;
      const shown = !vertical || n % every === 0;          // senkrecht: Beschriftung nur jede n-te
      return el("li", { title: `${i.label}: ${i.value}`, "aria-label": `${i.label}: ${i.value}` },
        el("span", { class: "bar-label", "aria-hidden": "true", text: shown ? (i.short || i.label) : "" }),
        el("span", { class: "bar-track" }, bar),
        el("span", { class: "bar-value", "aria-hidden": "true", text: vertical && !i.value ? "" : String(i.value) }));
    })));
}
function tile(value, label) { return el("div", { class: "stat" }, el("b", { text: String(value) }), el("span", { text: label })); }
function renderStats() {
  const s = state.stats;
  if (!s) return;
  const box = $("#log-stats-panel");
  if (!s.total) { box.replaceChildren(el("p", { class: "muted", text: "Noch kein QSO geloggt – dann gibt es hier Zahlen." })); return; }
  const months = s.by_month.map((m) => ({ label: `${MONTHS[Number(m.month.slice(5)) - 1]} ${m.month.slice(0, 4)}`,
    short: MONTHS[Number(m.month.slice(5)) - 1].slice(0, 1), value: m.qsos }));
  const hours = s.by_hour.map((v, h) => ({ label: `${h} Uhr`, short: String(h), value: v }));
  box.replaceChildren(
    el("div", { class: "stats-tiles" }, tile(s.total, "QSOs"), tile(s.stations, "Stationen"), tile(s.countries, "Länder"),
      tile(s.this_month, "diesen Monat"), tile(s.today, "heute")),
    el("p", { class: "muted small", text: `Erstes QSO ${dateText(s.first)} · letztes ${dateText(s.last)}` + Object.entries(s.networks).map(([n, c]) => ` · ${n.toUpperCase()} ${c}`).join("") }),
    el("div", { class: "grid stats-grid" },
      barChart("QSOs je Monat", months, { vertical: true }),
      barChart("Uhrzeit (Ortszeit)", hours, { vertical: true, every: 3 }),
      s.new_countries.length ? el("article", { class: "card" }, el("h2", { text: "Neue Länder" }),
        el("ol", { class: "rows" }, ...s.new_countries.map((c) => el("li", { class: "line" },
          el("div", { class: "who" }, el("b", { text: c.country }), el("span", { class: "muted small", text: `zuerst ${c.callsign} · ${dateText(c.first)}` })))))) : null,
      barChart("Länder", s.by_country.slice(0, 15).map((c) => ({ label: c.country, value: c.qsos }))),
      barChart("Talkgroups und Reflektoren", s.by_talkgroup.map((t) => ({ label: `${t.network === "ysf" ? "YSF" : "TG"} ${t.talkgroup}`, value: t.qsos }))),
      barChart("Häufigste Stationen", s.top_stations.map((t) => ({ label: t.name ? `${t.callsign} ${t.name}` : t.callsign, value: t.qsos }))),
      barChart("Wochentag", s.by_weekday.map((v, i) => ({ label: WEEKDAYS[i], value: v })))));
}

// ------------------------------------------------------------ Logbuch: Karte (OpenStreetMap, ohne Bibliothek)
const TILE = 256;
const mapView = { zoom: 2, cx: 0, cy: 0, fitted: false, polls: 0, timer: 0 };
function project(lat, lon, zoom) {
  const size = TILE * 2 ** zoom, r = Math.max(-85, Math.min(85, lat)) * Math.PI / 180;
  return [(lon + 180) / 360 * size, (1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 * size];
}
function km(a, b) {
  const rad = Math.PI / 180, dLat = (b.lat - a.lat) * rad, dLon = (b.lon - a.lon) * rad;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.min(1, Math.sqrt(h)));
}
async function loadMap(quiet = false) {
  clearTimeout(mapView.timer);
  try { state.mapData = await api("/logbook/map"); } catch (error) { if (!quiet) fail(error); return; }
  if (!mapView.fitted) fitMap(); else drawMap();
  renderMapList();
  const d = state.mapData;
  if (d.pending && mapView.polls < 60 && state.route === "logbuch" && state.logTab === "map") {
    mapView.polls += 1;
    mapView.timer = setTimeout(() => loadMap(true), 5000);
  }
}
function mapPoints() {
  const d = state.mapData || { points: [] };
  return d.own ? [...d.points, d.own] : d.points;
}
function fitMap() {
  const box = $("#map"), w = box.clientWidth || 800, h = box.clientHeight || 480, pts = mapPoints();
  if (!pts.length) { mapView.zoom = 2; [mapView.cx, mapView.cy] = project(30, 10, 2); drawMap(); return; }
  let zoom = 12;
  for (; zoom > 1; zoom -= 1) {
    const xy = pts.map((p) => project(p.lat, p.lon, zoom));
    const xs = xy.map((p) => p[0]), ys = xy.map((p) => p[1]);
    if (Math.max(...xs) - Math.min(...xs) < w - 80 && Math.max(...ys) - Math.min(...ys) < h - 80) {
      mapView.cx = (Math.max(...xs) + Math.min(...xs)) / 2; mapView.cy = (Math.max(...ys) + Math.min(...ys)) / 2; break;
    }
  }
  if (zoom === 1) [mapView.cx, mapView.cy] = project(30, 10, 1);
  mapView.zoom = Math.min(zoom, pts.length === 1 ? 8 : 12);
  if (pts.length === 1) [mapView.cx, mapView.cy] = project(pts[0].lat, pts[0].lon, mapView.zoom);
  mapView.fitted = true;
  drawMap();
}
function zoomTo(zoom, mx = null, my = null) {
  const box = $("#map"), w = box.clientWidth, h = box.clientHeight;
  zoom = Math.max(1, Math.min(17, zoom));
  if (zoom === mapView.zoom) return;
  const ax = mx === null ? w / 2 : mx, ay = my === null ? h / 2 : my;
  const f = 2 ** (zoom - mapView.zoom);
  const wx = mapView.cx - w / 2 + ax, wy = mapView.cy - h / 2 + ay;
  mapView.cx = wx * f - ax + w / 2; mapView.cy = wy * f - ay + h / 2;
  mapView.zoom = zoom;
  drawMap();
}
function drawMap() {
  const box = $("#map");
  const w = box.clientWidth || 800, h = box.clientHeight || 480, z = mapView.zoom, n = 2 ** z;
  mapView.cy = Math.max(0, Math.min(n * TILE, mapView.cy));
  const left = mapView.cx - w / 2, top = mapView.cy - h / 2;
  const tiles = [];
  for (let ty = Math.floor(top / TILE); ty <= Math.floor((top + h) / TILE); ty++) {
    if (ty < 0 || ty >= n) continue;
    for (let tx = Math.floor(left / TILE); tx <= Math.floor((left + w) / TILE); tx++) {
      const wrapped = ((tx % n) + n) % n;
      const img = el("img", { src: `${OSM}/${z}/${wrapped}/${ty}.png`, alt: "", draggable: "false", referrerpolicy: "strict-origin-when-cross-origin", class: "tile" });
      img.style.left = `${Math.round(tx * TILE - left)}px`; img.style.top = `${Math.round(ty * TILE - top)}px`;
      tiles.push(img);
    }
  }
  $("#map-tiles").replaceChildren(...tiles);
  const d = state.mapData || { points: [] };
  const marks = d.points.map((p) => mapMark(p, left, top, false));
  if (d.own) marks.push(mapMark({ ...d.own, callsign: state.snapshot.station || "Ich", name: d.own.locator || "" }, left, top, true));
  $("#map-marks").replaceChildren(...marks.filter(Boolean));
  const hint = d.hint === "qrz" ? "Standorte kommen aus QRZ.com – dafür am Gerät den QRZ.com-Zugang (XML) einrichten."
    : d.pending ? `${d.points.length} von ${d.stations} Stationen auf der Karte – weitere werden bei QRZ.com nachgeschlagen …`
    : `${d.points.length} von ${d.stations} Stationen auf der Karte.`;
  $("#map-hint").textContent = hint + (d.own ? "" : " Eigener Standort fehlt (Locator am Gerät eintragen).");
}
function mapMark(p, left, top, own) {
  const [x, y] = project(p.lat, p.lon, mapView.zoom);
  const size = TILE * 2 ** mapView.zoom;
  let px = x - left;
  if (px < -size / 2) px += size; else if (px > size / 2 + ($("#map").clientWidth || 0)) px -= size;
  const label = own ? `Eigener Standort ${p.name || ""}` : `${p.callsign}${p.name ? " " + p.name : ""} · ${p.qsos} QSO${p.qsos > 1 ? "s" : ""}`;
  const mark = el("button", { type: "button", class: own ? "mark own" : "mark", title: label, "aria-label": label, tabindex: "-1",
    onclick: () => toast(own ? label : `${label}${p.country ? " · " + p.country : ""}${p.grid ? " · " + p.grid : ""} · zuletzt ${dateText(p.last)}`) },
    el("span", { text: own ? "⌂" : p.callsign }));
  mark.style.left = `${Math.round(px)}px`; mark.style.top = `${Math.round(y - top)}px`;
  return mark;
}
function renderMapList() {
  const d = state.mapData;
  if (!d) return;
  const items = d.points.map((p) => ({ ...p, km: d.own ? km(d.own, p) : null }));
  items.sort((a, b) => (b.km ?? 0) - (a.km ?? 0) || b.qsos - a.qsos);
  $("#map-list").replaceChildren(...(items.length ? items.map((p) => el("li", { class: "line" },
    el("div", { class: "who" }, el("b", { class: "call", text: p.callsign }), el("span", { text: p.name || "" }),
      el("span", { class: "muted small", text: [p.country, p.km != null ? `${Math.round(p.km).toLocaleString("de-DE")} km` : ""].filter(Boolean).join(" · ") })),
    el("button", { type: "button", class: "mini", text: "Zeigen", "aria-label": `${p.callsign} auf der Karte zeigen`, onclick: () => {
      mapView.zoom = Math.max(mapView.zoom, 7); [mapView.cx, mapView.cy] = project(p.lat, p.lon, mapView.zoom); drawMap(); $("#map").focus();
    } }))) : [el("li", { class: "muted", text: "Noch keine Station mit bekanntem Standort." })]));
}
(() => {
  const box = $("#map");
  let drag = null;
  box.addEventListener("pointerdown", (e) => { if (e.target.closest(".mark")) return; drag = { x: e.clientX, y: e.clientY }; box.setPointerCapture(e.pointerId); box.classList.add("dragging"); });
  box.addEventListener("pointermove", (e) => {
    if (!drag) return;
    mapView.cx -= e.clientX - drag.x; mapView.cy -= e.clientY - drag.y; drag = { x: e.clientX, y: e.clientY };
    requestAnimationFrame(drawMap);
  });
  const end = () => { drag = null; box.classList.remove("dragging"); };
  box.addEventListener("pointerup", end); box.addEventListener("pointercancel", end);
  box.addEventListener("wheel", (e) => {
    e.preventDefault();
    const r = box.getBoundingClientRect();
    zoomTo(mapView.zoom + (e.deltaY < 0 ? 1 : -1), e.clientX - r.left, e.clientY - r.top);
  }, { passive: false });
  box.addEventListener("dblclick", (e) => { const r = box.getBoundingClientRect(); zoomTo(mapView.zoom + 1, e.clientX - r.left, e.clientY - r.top); });
  box.addEventListener("keydown", (e) => {
    const step = { ArrowLeft: [-120, 0], ArrowRight: [120, 0], ArrowUp: [0, -120], ArrowDown: [0, 120] }[e.key];
    if (step) { mapView.cx += step[0]; mapView.cy += step[1]; drawMap(); e.preventDefault(); }
    else if (e.key === "+" || e.key === "=") { zoomTo(mapView.zoom + 1); e.preventDefault(); }
    else if (e.key === "-") { zoomTo(mapView.zoom - 1); e.preventDefault(); }
  });
  $("#map-in").addEventListener("click", () => zoomTo(mapView.zoom + 1));
  $("#map-out").addEventListener("click", () => zoomTo(mapView.zoom - 1));
  $("#map-fit").addEventListener("click", fitMap);
  window.addEventListener("resize", () => { if (state.logTab === "map" && state.route === "logbuch") drawMap(); });
})();

// ------------------------------------------------------------ Aufnahmen
async function loadRecordings(quiet = false) {
  try { state.recordings = await api("/recordings"); renderRecordings(); } catch (error) { if (!quiet) fail(error); }
}
const REC_KIND = { recording: "Aufnahme", round: "Funkrunde", clip: "Durchgang" };
function recUrl(item, extra = "") { return `${API}/recordings/file?id=${encodeURIComponent(item.id)}${extra}`; }
function renderRecordings() {
  const data = state.recordings;
  if (!data) return;
  const items = data.items.filter((i) => !state.recKind || i.kind === state.recKind);
  $("#recordings").replaceChildren(...(items.length ? items.map((item) => el("li", { class: "line" + (state.playing === item.id ? " current" : "") },
    el("div", { class: "who" }, el("span", { class: "badge" + (item.kind === "clip" ? " dim" : ""), text: REC_KIND[item.kind] }),
      el("b", { text: item.kind === "clip" ? `${item.title} · TG ${item.talkgroup}` : item.title }),
      el("span", { class: "muted small", text: `${dateText(item.started)} · ${dur(item.seconds)} · ${bytes(item.bytes)}` }),
      item.active ? el("span", { class: "badge", text: "läuft gerade" }) : null),
    el("div", { class: "fav-tools" },
      el("button", { type: "button", class: "primary", text: state.playing === item.id ? "Spielt" : "Abspielen", onclick: () => play(item) }),
      el("a", { class: "button", href: recUrl(item, "&download=1"), download: "", text: "Herunterladen" }),
      item.labels ? el("a", { class: "button", href: recUrl(item, "&labels=1"), download: "", text: "Textmarken" }) : null,
      item.active ? null : el("button", { type: "button", class: "danger", text: "Löschen", "aria-label": `${REC_KIND[item.kind]} vom ${dateText(item.started)} löschen`,
        onclick: async () => {
          if (await ask(`${REC_KIND[item.kind]} vom ${dateText(item.started)} löschen? Das geht nicht rückgängig.`, "Löschen", true)) {
            try { const d = await api("/recordings", { action: "remove", id: item.id }); state.recordings = d; renderRecordings(); changed(d.change); }
            catch (error) { fail(error); }
          }
        } })))) : [el("li", { class: "muted", text: data.items.length ? "Nichts von dieser Art." : "Noch keine Aufnahme – am Gerät mit REC oder bei einer Funkrunde." })]));
}
function play(item) {
  const player = $("#player");
  state.playing = item.id;
  $("#player-card").hidden = false;
  $("#player-title").textContent = `${REC_KIND[item.kind]} · ${item.kind === "clip" ? item.title : item.title} · ${dateText(item.started)}`;
  player.src = recUrl(item);
  player.play().catch(() => { /* Browser will erst eine Geste – Knopf im Spieler */ });
  renderRecordings();
}
document.querySelectorAll("#rec-filter button").forEach((b) => b.addEventListener("click", () => {
  state.recKind = b.dataset.kind;
  document.querySelectorAll("#rec-filter button").forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
  renderRecordings();
}));

// ------------------------------------------------------------ Abgleich mit dem Desktop
const PC_STATE = { same: "gleich", names: "Name anders", device: "nur Gerät", pc: "nur PC" };
async function compareDesktop(content, fileName) {
  try {
    state.pc = await api("/desktop/compare", { content, file_name: fileName });
    state.pcContent = content; state.pcFile = fileName;
    renderPc();
  } catch (error) { fail(error); }
}
function renderPc() {
  const d = state.pc;
  if (!d) return;
  $("#pc-result").hidden = false;
  const c = d.counts;
  $("#pc-title").textContent = `Vergleich mit „${d.file_name || "Datei"}“`;
  $("#pc-counts").textContent = `${c.same || 0} gleich · ${c.names || 0} mit anderem Namen · ${c.pc || 0} nur am PC · ${c.device || 0} nur am Gerät`;
  $("#pc-take-missing").disabled = !c.pc;
  const fmt = (r) => `TS ${r.timeslot} · ${r.call_type === "private" ? "Privat" : "Gruppe"}`;
  $("#pc-rows").replaceChildren(...d.rows.map((r, i) => {
    const pick = r.state === "pc" || r.state === "names";
    return el("tr", { class: `cmp-${r.state}` },
      el("td", {}, pick ? el("input", { type: "checkbox", class: "pc-pick", "data-row": String(i),
        "aria-label": `${r.talkgroup} ${r.state === "pc" ? "aufs Gerät übernehmen" : "Namen vom PC übernehmen"}` }) : null),
      el("th", { scope: "row", text: String(r.talkgroup) }),
      el("td", { class: "nowrap", text: fmt(r) }),
      el("td", { text: r.device === null ? "–" : (r.device || "(ohne Name)") }),
      el("td", { text: r.pc === null ? "–" : (r.pc || "(ohne Name)") }),
      el("td", {}, el("span", { class: `badge state-${r.state}`, text: PC_STATE[r.state] })));
  }));
}
async function takeDesktop(rows) {
  if (!rows.length) { toast("Nichts ausgewählt.", { error: true }); return; }
  try {
    const d = await api("/desktop/take", { items: rows.map((r) => ({ talkgroup: r.talkgroup, timeslot: r.timeslot, call_type: r.call_type,
      name: r.pc || "", rename: r.state === "names" })) });
    changed(d.change, d.message);
    compareDesktop(state.pcContent, state.pcFile);
  } catch (error) { fail(error); }
}
$("#pc-take-missing").addEventListener("click", () => takeDesktop(state.pc.rows.filter((r) => r.state === "pc")));
$("#pc-take-selected").addEventListener("click", () => takeDesktop([...document.querySelectorAll(".pc-pick:checked")].map((b) => state.pc.rows[Number(b.dataset.row)])));
async function desktopFile(file) {
  if (!file) return;
  if (file.size > 60_000) { toast("Die Datei ist zu groß für eine Favoriten-Liste.", { error: true }); return; }
  compareDesktop(await file.text(), file.name);
}
$("#pc-upload").addEventListener("change", (e) => { desktopFile(e.target.files[0]); e.target.value = ""; });
const pcDrop = $("#pc-drop");
pcDrop.addEventListener("dragover", (e) => { e.preventDefault(); pcDrop.classList.add("over"); });
pcDrop.addEventListener("dragleave", () => pcDrop.classList.remove("over"));
pcDrop.addEventListener("drop", (e) => { e.preventDefault(); pcDrop.classList.remove("over"); desktopFile(e.dataTransfer.files[0]); });

// ------------------------------------------------------------ Befehlspalette (Strg+K)
const NAV_NAMES = { cockpit: "Cockpit", gruppen: "Meine Gruppen", logbuch: "Logbuch", runden: "Runden", funkfreunde: "Funkfreunde",
  ausguck: "Ausguck", aufnahmen: "Aufnahmen", aktivitaet: "Aktivität", einstellungen: "Einstellungen", tasten: "Tasten",
  einrichtung: "Einrichtung", sicherung: "Sicherung", pc: "PC-Abgleich", verlauf: "Verlauf", geraet: "Gerät" };
function go(routeName, after) { location.hash = `#/${routeName}`; if (after) setTimeout(after, 60); }
function peopleCommand(kind, station) {
  const body = kind === "friend" ? { action: "friend_add", station, name: "" } : { action: `${kind}_add`, station };
  return () => api("/people", body).then((d) => { changed(d.change); if (isPeople(state.route)) { state.people = d; renderPeople(); } }).catch(fail);
}
function paletteCommands(text) {
  const q = text.trim();
  const list = [];
  let m;
  if ((m = /^(?:tg\s*)?(\d{1,8})$/i.exec(q))) list.push({ label: `TG ${m[1]} wählen`, run: () => api("/tune", { talkgroup: Number(m[1]) }).then(() => toast(`TG ${m[1]} gewählt`)).catch(fail) });
  if ((m = /^(?:freund|funkfreund|friend)\s+(\S+)/i.exec(q))) list.push({ need: "funkfreunde", label: `Funkfreund ${m[1].toUpperCase()} eintragen`, run: peopleCommand("friend", m[1]) });
  if ((m = /^(?:beobachten|ausguck|watch)\s+(\S+)/i.exec(q))) list.push({ need: "beobachten", label: `${m[1].toUpperCase()} beobachten (Ausguck)`, run: peopleCommand("watch", m[1]) });
  if ((m = /^(?:sperren|block)\s+(\S+)/i.exec(q))) list.push({ need: "ausguck", label: `${m[1].toUpperCase()} sperren`, run: peopleCommand("block", m[1]) });
  if ((m = /^(?:log|logbuch|qso)\s+(\S.*)$/i.exec(q))) list.push({ need: "logbuch", label: `Logbuch: „${m[1]}“ suchen`, run: () => {
    $("#log-search").value = m[1]; if (state.logTab !== "table") setLogTab("table"); go("logbuch", renderLog); } });
  if ((m = /^(?:einstellung|setting)\s+(\S.*)$/i.exec(q))) list.push({ label: `Einstellung „${m[1]}“ suchen`, run: () => {
    $("#settings-search").value = m[1]; go("einstellungen", renderSettings); } });
  const fixed = [
    ...Object.entries(NAV_NAMES).map(([r, name]) => ({ need: r, label: `Gehe zu ${name}`, run: () => go(r) })),
    { need: "sicherung", label: "Sicherung jetzt (Gerät sichern)", run: () => api("/backup", { action: "save_backup" }).then((d) => toast(d.message || "Gesichert")).catch(fail) },
    ...(state.snapshot.networks || []).map((n) => ({ need: "netze", label: `Netz ${n.toUpperCase()}`, run: () => api("/network", { network: n }).then(() => toast(`Netz ${n.toUpperCase()}`)).catch(fail) })),
    { label: state.snapshot.muted ? "Stumm aus" : "Stumm ein", run: () => api("/volume", { muted: !state.snapshot.muted }).catch(fail) },
    { need: "logbuch", label: "Logbuch: Statistik", run: () => { go("logbuch"); setLogTab("stats"); } },
    { need: "logbuch", label: "Logbuch: Karte", run: () => { go("logbuch"); setLogTab("map"); } },
    { need: "logbuch", label: "ADIF herunterladen", run: () => { location.href = `${API}/logbook/adif`; } },
    { need: "pc", label: "Gruppen für den PC herunterladen", run: () => { location.href = `${API}/desktop/export`; } },
    { label: "Hell oder dunkel umschalten", run: () => applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark") },
    { label: "Abmelden", run: () => $("#logout").click() },
    ...((state.quick && state.quick.items) || []).map((ch, index) => ({ label: `Hören: ${channelText(ch, state.quick.network)}`,
      run: () => api("/tune", { network: state.quick.network, index }).then(() => toast(`${channelText(ch, state.quick.network)} gewählt`)).catch(fail) })),
  ];
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  return [...list, ...fixed.filter((c) => words.every((w) => c.label.toLowerCase().includes(w)))]
    .filter((c) => !c.need || has(c.need)).slice(0, 12);
}
let paletteItems = [], paletteActive = 0;
function renderPalette() {
  paletteItems = paletteCommands($("#palette-input").value);
  paletteActive = Math.min(paletteActive, Math.max(0, paletteItems.length - 1));
  $("#palette-list").replaceChildren(...(paletteItems.length ? paletteItems.map((c, i) => el("li", { role: "option", id: `pal-${i}`,
    "aria-selected": String(i === paletteActive), text: c.label, onmousedown: (e) => { e.preventDefault(); runPalette(i); } }))
    : [el("li", { class: "muted", text: "Kein Befehl – z. B. „TG 2623“, „Freund DL1ABC“, „Sicherung“." })]));
  if (paletteItems.length) $("#palette-input").setAttribute("aria-activedescendant", `pal-${paletteActive}`);
  else $("#palette-input").removeAttribute("aria-activedescendant");
}
function openPalette() {
  if ($("#app").hidden) return;
  const dialog = $("#palette");
  if (dialog.open) return;
  $("#palette-input").value = "";
  paletteActive = 0;
  if (!state.quick && state.snapshot.network) loadQuick();
  renderPalette();
  dialog.showModal();
  $("#palette-input").focus();
}
function runPalette(i) {
  const command = paletteItems[i];
  $("#palette").close();
  if (command) command.run();
}
$("#palette-input").addEventListener("input", () => { paletteActive = 0; renderPalette(); });
$("#palette-input").addEventListener("keydown", (e) => {
  if (e.key === "ArrowDown") { paletteActive = Math.min(paletteItems.length - 1, paletteActive + 1); renderPalette(); e.preventDefault(); }
  else if (e.key === "ArrowUp") { paletteActive = Math.max(0, paletteActive - 1); renderPalette(); e.preventDefault(); }
  else if (e.key === "Enter") { runPalette(paletteActive); e.preventDefault(); }
});
$("#palette").addEventListener("click", (e) => { if (e.target === $("#palette")) $("#palette").close(); });
$("#palette-open").addEventListener("click", openPalette);
document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); }
});

// ============================================================ Runden, Aktivität, QSO (0.2.1.341)
// ------------------------------------------------------------ Runden
const MINUTES_TEXT = (m, off) => (m ? `${m} min` : off);
async function loadRounds(quiet = false) {
  try { state.rounds = await api("/rounds"); renderRounds(); } catch (error) { if (!quiet) fail(error); }
}
function renderRounds() {
  const data = state.rounds;
  if (!data) return;
  $("#round-next").textContent = data.next ? `Nächste Runde: ${data.next.label} am ${data.next.at}` : "Keine aktive Runde geplant.";
  const list = $("#round-list");
  list.replaceChildren(...(data.rounds.length ? data.rounds.map((r) => {
    const toggle = el("input", { type: "checkbox", "aria-label": `${r.label} aktiv` });
    toggle.checked = r.enabled;
    toggle.addEventListener("change", () => roundAction({ action: "enabled", id: r.id, enabled: toggle.checked }));
    const meta = [`${r.days_text} · ${r.start} Uhr`, `TG ${r.talkgroup} · TS ${r.timeslot}`,
      r.remind_minutes ? `Erinnerung ${r.remind_minutes} min vorher` : "ohne Erinnerung",
      r.switch ? "wechselt" : "wechselt nicht", r.record_minutes ? `Aufnahme ${r.record_minutes} min` : ""].filter(Boolean);
    return el("li", { class: `round${r.enabled ? "" : " off"}${state.roundEdit === r.id ? " selected" : ""}` },
      el("label", { class: "round-toggle", title: "aktiv" }, toggle),
      el("button", { type: "button", class: "round-main", onclick: () => editRound(r) },
        el("b", { text: r.label }), el("span", { class: "muted", text: meta.join(" · ") })));
  }) : [el("li", { class: "muted", text: "Noch keine Runde – „Neue Runde“ anlegen." })]));
}
function roundOptions(select, values, off) {
  select.replaceChildren(...values.map((v) => el("option", { value: String(v), text: MINUTES_TEXT(v, off) })));
}
function editRound(r) {
  const data = state.rounds;
  if (!data) return;
  state.roundEdit = r ? r.id : "";
  const form = $("#round-form");
  form.hidden = false;
  $("#round-form-title").textContent = r ? `Runde ${r.label} ändern` : "Neue Runde";
  $("#r-name").value = r ? r.name : "";
  $("#r-tg").value = r ? r.talkgroup : "";
  $("#r-ts").value = String(r ? r.timeslot : 2);
  $("#r-start").value = r ? r.start : "19:30";
  roundOptions($("#r-remind"), data.remind_choices, "keine");
  roundOptions($("#r-record"), data.record_choices, "aus");
  $("#r-remind").value = String(r ? r.remind_minutes : 5);
  $("#r-record").value = String(r ? r.record_minutes : 0);
  $("#r-switch").checked = r ? r.switch : true;
  $("#r-enabled").checked = r ? r.enabled : true;
  const days = r ? r.days : [0, 1, 2, 3, 4, 5, 6];
  $("#r-days").replaceChildren(el("legend", { text: "Wochentage" }), ...data.weekdays.map((name, i) => {
    const box = el("input", { type: "checkbox", value: String(i) });
    box.checked = days.includes(i);
    return el("label", { class: "day" }, box, el("span", { text: name }));
  }));
  $("#r-remove").hidden = !r;
  renderRounds();
  $("#r-name").focus();
}
async function roundAction(body) {
  try {
    const data = await api("/rounds", body);
    state.rounds = data;
    changed(data.change);
    renderRounds();
    return true;
  } catch (error) { fail(error); loadRounds(true); return false; }
}
$("#round-new").addEventListener("click", () => editRound(null));
$("#r-cancel").addEventListener("click", () => { $("#round-form").hidden = true; state.roundEdit = null; renderRounds(); });
$("#round-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const days = [...$("#r-days").querySelectorAll("input:checked")].map((b) => Number(b.value));
  const body = { action: "put", id: state.roundEdit || "", name: $("#r-name").value.trim(), talkgroup: $("#r-tg").value.trim(),
    timeslot: Number($("#r-ts").value), start: $("#r-start").value, days, remind_minutes: Number($("#r-remind").value),
    record_minutes: Number($("#r-record").value), switch: $("#r-switch").checked, enabled: $("#r-enabled").checked };
  if (await roundAction(body)) { $("#round-form").hidden = true; state.roundEdit = null; renderRounds(); }
});
$("#r-remove").addEventListener("click", async () => {
  const r = (state.rounds.rounds || []).find((x) => x.id === state.roundEdit);
  if (!r || !(await ask(`Runde ${r.label} löschen?`, "Löschen", true))) return;
  if (await roundAction({ action: "remove", id: r.id })) { $("#round-form").hidden = true; state.roundEdit = null; renderRounds(); }
});

// ------------------------------------------------------------ Aktivität
let activityTimer = 0;
function startActivity() { loadActivity(); clearInterval(activityTimer); activityTimer = setInterval(() => loadActivity(true), 2000); }
function stopActivity() { clearInterval(activityTimer); activityTimer = 0; }
async function loadActivity(quiet = false) {
  try { state.activity = await api("/activity"); renderActivity(); renderBars(); } catch (error) { if (!quiet) fail(error); }
}
const FEED_TEXT = { on: "Verbunden mit dem Last-Heard von BrandMeister.", connecting: "Verbinde mit dem Last-Heard …",
  off: "Last-Heard aus.", error: "Last-Heard nicht erreichbar – später noch einmal." };
function renderActivity() {
  const a = state.activity;
  if (!a || state.route !== "aktivitaet") return;
  const scan = $("#scan-on");
  if (document.activeElement !== scan) scan.checked = a.scanner;
  scan.disabled = !a.dmr;
  $("#act-state").textContent = a.dmr ? (FEED_TEXT[a.feed] || a.feed) : "Aktivität gibt es nur im DMR-Netz (BrandMeister).";
  $("#act-list").replaceChildren(...(a.rows.length ? a.rows.map((row) => {
    let text, cls = "act";
    if (row.active) { text = `${row.active.station} spricht seit ${row.active.seconds} s`; cls += " live"; }
    else if (row.last) text = `zuletzt ${row.last.station} ${ago(row.last.ago)} · ${row.count} Durchgänge in der letzten Stunde`;
    else text = "ruhig";
    return el("li", { class: cls },
      el("div", {}, el("b", { text: row.label }), el("span", { class: "muted", text })),
      el("button", { type: "button", class: "ghost", text: "Hinhören", onclick: () => activityAction({ action: "go", talkgroup: row.talkgroup }) }));
  }) : [el("li", { class: "muted", text: a.dmr ? "Keine Gruppen in „Meine Gruppen“." : "–" })]));
  renderSpectrum();
}
async function activityAction(body) {
  try { const data = await api("/activity", body); state.activity = data; renderActivity(); renderBars(); if (data.message) toast(data.message); }
  catch (error) { fail(error); }
}
$("#scan-on").addEventListener("change", (e) => activityAction({ action: "scan", on: e.target.checked }));

function renderSpectrum() {
  const sp = state.activity && state.activity.spectrum;
  if (!sp) return;
  $("#spec-hint").textContent = sp.own.length ? `Eigene Liste, ${sp.effective.length} von höchstens ${sp.max} TGs.`
    : `Leer heißt: wie „Meine Gruppen“ (${sp.effective.length} TGs). Eine Änderung legt eine eigene Liste an.`;
  const list = $("#spec-list");
  const n = sp.effective.length;
  list.replaceChildren(...(n ? sp.effective.map((tg, i) => {
    const name = sp.names[String(tg)] || "";
    const home = sp.home === tg, alert = sp.alerts.includes(tg);
    return el("li", { class: "spec" },
      el("span", { class: "spec-tg" }, el("b", { text: `TG ${tg}` }), el("span", { class: "muted", text: name })),
      el("button", { type: "button", class: `ghost icon${alert ? " on" : ""}`, "aria-pressed": String(alert), title: "Melden (Glocke)",
        "aria-label": `TG ${tg} melden`, text: "🔔", onclick: () => specToggleAlert(tg) }),
      el("button", { type: "button", class: `ghost icon${home ? " on" : ""}`, "aria-pressed": String(home), title: "Hauskanal",
        "aria-label": `TG ${tg} als Hauskanal`, text: "⌂", onclick: () => specSave({ spectrum_home: home ? 0 : tg }) }),
      el("button", { type: "button", class: "ghost icon", title: "nach oben", "aria-label": `TG ${tg} nach oben`, text: "↑",
        disabled: i === 0, onclick: () => specMove(i, -1) }),
      el("button", { type: "button", class: "ghost icon", title: "nach unten", "aria-label": `TG ${tg} nach unten`, text: "↓",
        disabled: i === n - 1, onclick: () => specMove(i, 1) }),
      el("button", { type: "button", class: "ghost icon danger-text", title: "entfernen", "aria-label": `TG ${tg} entfernen`, text: "✕",
        disabled: n <= 1, onclick: () => specRemove(tg) }));
  }) : [el("li", { class: "muted", text: "Keine TGs." })]));
  for (const [id, key] of [["#spec-speech", "speech"], ["#spec-confirm", "confirm"]]) if (document.activeElement !== $(id)) $(id).checked = !!sp[key];
  if (document.activeElement !== $("#spec-main")) $("#spec-main").checked = sp.main_tab === "spectrum";
  $("#spec-reset").disabled = !sp.own.length;
}
async function specSave(changes) {
  try {
    const data = await api("/settings", { changes });
    changed(data.change);
    await loadActivity(true);
  } catch (error) { fail(error); }
}
function specList() { return [...state.activity.spectrum.effective]; }
function specMove(i, step) {
  const list = specList();
  const j = i + step;
  if (j < 0 || j >= list.length) return;
  [list[i], list[j]] = [list[j], list[i]];
  specSave({ spectrum_talkgroups: list });
}
function specRemove(tg) {
  const sp = state.activity.spectrum;
  const list = specList().filter((x) => x !== tg);
  const changes = { spectrum_talkgroups: list };
  if (sp.alerts.includes(tg)) changes.spectrum_alerts = sp.alerts.filter((x) => x !== tg);
  if (sp.home === tg) changes.spectrum_home = 0;
  specSave(changes);
}
function specToggleAlert(tg) {
  const alerts = state.activity.spectrum.alerts;
  specSave({ spectrum_alerts: alerts.includes(tg) ? alerts.filter((x) => x !== tg) : [...alerts, tg] });
}
$("#spec-add").addEventListener("submit", (e) => {
  e.preventDefault();
  const tg = Number($("#spec-tg").value.replace(/\D/g, ""));
  if (!tg) return;
  const list = specList();
  if (list.includes(tg)) { toast(`TG ${tg} ist schon drin`); return; }
  if (list.length >= state.activity.spectrum.max) { toast("Das Spektrum ist voll – erst eine TG entfernen.", { error: true }); return; }
  $("#spec-tg").value = "";
  specSave({ spectrum_talkgroups: [...list, tg] });
});
$("#spec-speech").addEventListener("change", (e) => specSave({ spectrum_alert_speech: e.target.checked }));
$("#spec-confirm").addEventListener("change", (e) => specSave({ spectrum_confirm: e.target.checked }));
$("#spec-main").addEventListener("change", (e) => specSave({ main_tab: e.target.checked ? "spectrum" : "recent" }));
$("#spec-reset").addEventListener("click", async () => {
  if (await ask("Spektrum wieder wie „Meine Gruppen“?", "Zurücksetzen")) specSave({ spectrum_talkgroups: [] });
});

// ------------------------------------------------------------ QSO (nur am PC)
let qsoTimer = 0, qsoPartner = null, qsoPhotoTries = 0;
function qsoTarget() {
  const s = state.snapshot;
  if (s.current && !s.transmitting) return s.current;
  return (s.recent || [])[0] || null;
}
function openQso(heard) {
  if (!heard) { toast("Noch niemand gehört."); return; }
  qsoPartner = { callsign: heard.callsign || "", source_id: heard.source_id || 0 };
  qsoPhotoTries = 0;
  $("#qso-photo").replaceChildren(el("span", { class: "muted", text: "Foto wird geladen …" }));
  $("#qso-qrz").checked = false;
  const dialog = $("#qso");
  if (!dialog.open) dialog.showModal();
  loadQso();
  clearInterval(qsoTimer);
  qsoTimer = setInterval(loadQso, 2000);
  $("#qso-log").focus();
}
function closeQso() { clearInterval(qsoTimer); qsoTimer = 0; if ($("#qso").open) $("#qso").close(); }
async function loadQso(body) {
  if (!qsoPartner) return;
  const query = `?callsign=${encodeURIComponent(qsoPartner.callsign)}&source_id=${qsoPartner.source_id}`;
  try {
    const data = body ? await api("/qso", { ...qsoPartner, ...body }) : await api(`/qso${query}`);
    renderQso(data);
    if (data.message) toast(data.message, { seconds: 8 });
  } catch (error) { if (body) fail(error); }
}
function compassSvg(bearing) {
  const ns = "http://www.w3.org/2000/svg";
  const make = (tag, attrs) => { const n = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); return n; };
  const parts = [make("circle", { r: "52", class: "rose-ring" })];
  for (const [text, x, y] of [["N", 0, -38], ["O", 40, 5], ["S", 0, 47], ["W", -40, 5]]) {
    const t = make("text", { x, y, class: "rose-letter", "text-anchor": "middle" }); t.textContent = text; parts.push(t);
  }
  if (bearing != null) {
    const g = make("g", { transform: `rotate(${bearing})` });
    g.append(make("path", { d: "M0,-44 L9,4 L0,-4 L-9,4 Z", class: "rose-needle" }));
    parts.push(g);
  }
  parts.push(make("circle", { r: "4", class: "rose-hub" }));
  $("#qso-rose").replaceChildren(...parts);
}
function renderQso(q) {
  $("#qso-call").textContent = q.callsign;
  $("#qso-name").textContent = q.name || "";
  $("#qso-place").textContent = q.place || "";
  $("#qso-extra").textContent = [q.grid, ...(q.extra || [])].filter(Boolean).join(" · ");
  const h = state.snapshot.current;
  $("#qso-speaking").hidden = !(h && !state.snapshot.transmitting && ((q.source_id && h.source_id === q.source_id) || h.callsign === q.callsign));
  compassSvg(q.bearing);
  $("#qso-rose").setAttribute("aria-label", q.bearing != null ? `Richtung ${q.compass}, ${q.bearing} Grad` : "keine Richtung");
  $("#qso-distance").textContent = q.distance_km != null ? `${q.distance_km.toLocaleString("de-DE")} km · ${q.compass} · ${q.bearing}°` : "";
  $("#qso-hint").textContent = q.hint || "";
  $("#qso-log").disabled = !q.loggable;
  $("#qso-log").title = q.loggable ? "" : "Steht nicht in der Empfangshistorie";
  $("#qso-qrz").disabled = !q.qrz_ready;
  const box = $("#qso-photo");
  if (q.photo_url && !box.querySelector("img") && qsoPhotoTries < 15) {
    qsoPhotoTries += 1;
    const img = el("img", { alt: `Foto ${q.callsign}`, src: `${q.photo_url}&t=${qsoPhotoTries}` });
    img.addEventListener("load", () => box.replaceChildren(img));
    img.addEventListener("click", () => img.classList.toggle("big"));
  } else if (!q.photo_url && !box.querySelector("img")) {
    box.replaceChildren(el("span", { class: "muted", text: q.qrz ? "kein Foto" : "ohne QRZ.com kein Foto" }));
  }
}
$("#now-qso").addEventListener("click", () => openQso(qsoTarget()));
$("#qso-close").addEventListener("click", closeQso);
$("#qso").addEventListener("close", () => { clearInterval(qsoTimer); qsoTimer = 0; });
$("#qso-log").addEventListener("click", () => loadQso({ action: "log", adif: $("#qso-adif").checked, qrz: $("#qso-qrz").checked }));
$("#qso-friend").addEventListener("click", () => peopleCommand("friend", qsoPartner.callsign || String(qsoPartner.source_id))());
$("#qso-watch").addEventListener("click", () => peopleCommand("watch", qsoPartner.callsign || String(qsoPartner.source_id))());

// ------------------------------------------------------------ Gerät (Portable, 0.2.1.440)
async function loadDevice(quiet = false) {
  try { state.deviceCards = await api("/device"); renderDevice(); } catch (error) { if (!quiet) fail(error); }
}
let deviceLoadedAt = 0;
function deviceTick() {               // Angaben am Gerät ändern sich (Internet, Update): alle 5 s auffrischen
  if (Date.now() - deviceLoadedAt > 5000) { deviceLoadedAt = Date.now(); loadDevice(true); }
}
async function deviceAction(button) {
  if (button.confirm && !(await ask(button.confirm, button.label, /neu starten|nur lte|hotspot/i.test(button.confirm)))) return;
  try {
    const data = await api("/device", { action: button.action });
    state.deviceCards = data; renderDevice();
    if (data.message) toast(data.message, { seconds: 8 });
  } catch (error) { fail(error); }
}
function renderDevice() {
  const data = state.deviceCards;
  if (!data) return;
  $("#device-cards").replaceChildren(...data.cards.map((card) => el("article", { class: "card", "aria-label": card.title },
    el("h2", { text: card.title }),
    el("dl", { class: "facts" }, ...card.lines.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })])),
    card.message ? el("p", { class: "muted small", text: card.message }) : null,
    card.buttons.length ? el("div", { class: "buttons" }, ...card.buttons.map((b) => el("button", {
      type: "button", text: b.label, disabled: !b.enabled, "aria-pressed": b.active === undefined ? null : String(!!b.active),
      onclick: () => deviceAction(b) }))) : null)));
}

function reloadView(quiet = false) {
  const loaders = { gruppen: () => loadFavorites(state.favNetwork, quiet), einstellungen: () => loadSettings(quiet),
    funkfreunde: () => loadPeople(quiet), ausguck: () => loadPeople(quiet), runden: () => loadRounds(quiet),
    aktivitaet: () => loadActivity(quiet), tasten: () => loadKeys(quiet), einrichtung: () => { if (has("stationen")) loadStations(quiet); loadWifi(quiet); },
    sicherung: () => loadBackup(quiet), verlauf: () => loadHistory(quiet), logbuch: () => loadLogTab(quiet),
    aufnahmen: () => loadRecordings(quiet), geraet: () => loadDevice(quiet) };
  const load = loaders[state.route];
  if (load) load();
}

// ------------------------------------------------------------ Bereiche
const ROUTES = ["cockpit", "gruppen", "einstellungen", "aktivitaet", "geraet", ...CARE_ROUTES, ...DESK_ROUTES];
function route() {
  if ($("#app").hidden) return;
  let name = (location.hash.match(/^#\/(\w+)/) || [])[1];
  if (name === "leute") name = "funkfreunde";              // alte Lesezeichen (bis 0.2.1.340)
  const target = ROUTES.includes(name) && has(name) ? name : "cockpit";
  const changed = state.route !== target;
  state.route = target;
  const view = VIEW_OF[target] || target;
  document.querySelectorAll("main > section.view").forEach((section) => { section.hidden = section.id !== `view-${view}`; });
  if (view === "leute") $("#h-leute").textContent = NAV_NAMES[target];
  stopActivity();
  if (target === "cockpit" && lowerTab() === "spectrum") startActivity();
  document.querySelectorAll(".nav a[data-route]").forEach((a) => {
    if (a.dataset.route === target) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  document.title = `${$(`#h-${view}`).textContent} – DigiFunk Studio`;
  if (target === "cockpit") renderCockpit();
  if (target === "gruppen") loadFavorites(state.favNetwork || state.snapshot.network);
  if (target === "einstellungen") loadSettings();
  if (isPeople(target)) { renderPeople(); loadPeople(); }
  if (target === "runden") loadRounds();
  if (target === "aktivitaet") startActivity();
  if (target === "tasten") loadKeys();
  if (target === "einrichtung") { if (has("stationen")) loadStations(); loadWifi(); }
  if (target === "geraet") loadDevice();
  if (target === "sicherung") loadBackup();
  if (target === "verlauf") loadHistory();
  if (target === "logbuch") loadLogTab();
  if (target === "aufnahmen") loadRecordings();
  if (changed) $(`#h-${view}`).focus();
}
window.addEventListener("hashchange", () => {
  const pair = /pair=(\d{6})/.exec(location.hash);
  if (pair) {           // QR-Code in einem schon offenen Fenster
    history.replaceState(null, "", location.pathname + "#/cockpit");
    api("/pair", { code: pair[1] }).then((data) => loggedIn(data.csrf)).catch((error) => showLogin(error.message));
    return;
  }
  route();
});
start();

// ------------------------------------------------------------ Cockpit: Zuletzt gehört | Spektrum (0.2.1.342)
function lowerTab() { return localStorage.getItem("digifunk-lower") === "spectrum" ? "spectrum" : "recent"; }
function showLowerTab(tab) {
  localStorage.setItem("digifunk-lower", tab);
  const spectrum = tab === "spectrum";
  $("#tab-recent").setAttribute("aria-selected", String(!spectrum));
  $("#tab-spectrum").setAttribute("aria-selected", String(spectrum));
  $("#lower-title").textContent = spectrum ? "Spektrum" : "Zuletzt gehört";
  $("#recent").hidden = spectrum;
  $("#spectrum-box").hidden = !spectrum;
  if (state.route === "cockpit") { if (spectrum) startActivity(); else stopActivity(); }
  renderBars();
}
$("#tab-recent").addEventListener("click", () => showLowerTab("recent"));
$("#tab-spectrum").addEventListener("click", () => showLowerTab("spectrum"));
showLowerTab(lowerTab());

function renderBars() {
  const a = state.activity;
  const box = $("#bars");
  if (!a || $("#spectrum-box").hidden) return;
  if (!a.dmr) {
    $("#bars-live").textContent = "";
    box.replaceChildren(el("p", { class: "muted", text: "Das Spektrum gibt es im Browser nur im DMR-Netz (BrandMeister)." }));
    return;
  }
  if (!a.bars.length) { $("#bars-live").textContent = ""; box.replaceChildren(el("p", { class: "muted", text: "Keine TGs im Spektrum." })); return; }
  const here = state.snapshot && state.snapshot.channel;
  const live = a.bars.filter((bar) => bar.active);
  $("#bars-live").textContent = live.length
    ? live.map((bar) => `${bar.station || "jemand"} auf TG ${bar.talkgroup}`).join(" · ") : "Gerade spricht niemand.";
  box.replaceChildren(...a.bars.map((bar) => {
    const name = bar.name ? ` ${bar.name}` : "";
    const label = bar.active ? `TG ${bar.talkgroup}${name}: ${bar.station || "jemand"} spricht`
      : `TG ${bar.talkgroup}${name}: ${bar.level > 0.2 ? "eben noch aktiv" : "ruhig"}`;
    const isHere = here && here.call_type === "group" && Number(here.talkgroup) === bar.talkgroup;
    const fill = el("span", { class: "fill" });
    fill.style.height = `${Math.round(Math.max(0.06, Math.min(1, bar.level)) * 100)}%`;
    const button = el("button", { type: "button", role: "listitem", title: label, "aria-label": label,
      class: "bar" + (bar.active ? " live" : "") + (isHere ? " here" : ""), onclick: () => visitBar(bar) },
      el("span", { class: "track" }, fill),
      el("span", { class: "tg", text: String(bar.talkgroup) }));
    return button;
  }));
}
async function visitBar(bar) {
  const sp = state.activity && state.activity.spectrum;
  if (sp && sp.confirm && !window.confirm(`Auf TG ${bar.talkgroup} wechseln?`)) return;
  await activityAction({ action: "visit", talkgroup: bar.talkgroup });
}
