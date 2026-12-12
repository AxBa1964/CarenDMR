// DigiFunk Studio (Stufe 1 0.2.1.337, Stufe 2 0.2.1.338) – ohne Fremdbibliothek und ohne Internet.
// Texte nur per textContent (nie innerHTML mit Daten). Senden (PTT) gibt es hier nicht.
const API = "/api/v1";
const $ = (sel, root = document) => root.querySelector(sel);
const state = { csrf: "", snapshot: {}, rev: {}, route: "", favNetwork: "", favorites: null, settings: null, events: null,
  people: null, keys: null, stations: null, wifi: null, networks: null, backup: null, history: null, historyFilter: "",
  seenChange: null };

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
function ask(text, ok = "OK", danger = false) {
  const dialog = $("#ask");
  $("#ask-text").textContent = text;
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
  $("#foot").textContent = `DigiFunk ${session.version || ""} · nur im Heimnetz · Senden nur am Gerät`;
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
  parts.push(pill(s.wifi && s.wifi.ssid ? "#5dade2" : "#888", wifiText(s.wifi)));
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
  $("#channel-big").textContent = channelText(s.channel, s.network);
  const ch = s.channel;
  $("#channel-meta").textContent = ch ? (s.network === "ysf" ? (ch.room_name || "YSF")
    : `TS ${ch.timeslot} · ${ch.call_type === "private" ? "Privatruf" : "Gruppe"}`) : "Kein Kanal gewählt";
  const nets = $("#networks");
  const wanted = (s.networks || []).join(",") + "|" + s.network;
  if (nets.dataset.key !== wanted) {
    nets.dataset.key = wanted;
    nets.replaceChildren(...(s.networks || []).map((name) => el("button", {
      type: "button", text: name.toUpperCase(), "aria-pressed": String(name === s.network),
      onclick: () => api("/network", { network: name }).then(() => toast(`Netz ${name.toUpperCase()}`)).catch(fail),
    })));
  }
  const volume = $("#volume");
  if (document.activeElement !== volume && s.volume != null) volume.value = s.volume;
  $("#volume-text").textContent = s.volume != null ? `${s.volume} %` : "";
  $("#mute").setAttribute("aria-pressed", String(!!s.muted));
  const facts = [["Station", s.station || "–"], ["Netz", (s.network || "–").toUpperCase()], ["Zustand", s.state_text || "–"],
    ["Verbindung", s.link ? s.link.text : "–"], ["WLAN", wifiText(s.wifi)], ["Version", s.version || "–"]];
  $("#facts").replaceChildren(...facts.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })]));
  const recent = s.recent || [];
  $("#recent").replaceChildren(...(recent.length ? recent.map((h) => el("li", {},
    el("b", { text: h.callsign }),
    el("span", { text: [h.name, heardPlace(h), h.talkgroup ? `TG ${h.talkgroup}` : ""].filter(Boolean).join(" · ") }),
    el("span", { class: "age", text: ago(h.seconds) }))) : [el("li", { class: "muted", text: "Noch niemand gehört." })]));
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
let volumeTimer = 0;
$("#volume").addEventListener("input", (event) => {
  $("#volume-text").textContent = `${event.target.value} %`;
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
    changed(data.change, `${label}: gespeichert${item.restart ? " (wirkt nach Neustart)" : ""}`);
  } catch (error) { fail(error); loadSettings(true); }
}

function control(item) {
  const id = `set-${item.key}`;
  const save = (value) => saveSetting(item, value, item.label);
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
const CARE_ROUTES = ["leute", "tasten", "einrichtung", "sicherung", "verlauf"];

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
    card.hidden = data[key] === null;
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
  $("#keypad").replaceChildren(...data.buttons.map((button) => el("div", { class: "keycap" + (button.short.action === "none" && button.long.action === "none" ? " empty" : "") },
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

// ------------------------------------------------------------ Einrichtung: Stationen
async function loadStations(quiet = false) {
  try { state.stations = await api("/stations"); renderStations(); }
  catch (error) { if (!quiet && error.status !== 404) fail(error); }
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
      el("b", { text: item.name }), el("span", { class: "muted small", text: `${dateText(item.created)} · ${item.favorites} Gruppen · ${item.rounds} Funkrunden` })),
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
    const what = p.kind === "sicherung" ? "Gruppen, Funkrunden, Einstellungen, Tasten und Station werden ersetzt." : "Gruppen, FAV 1–4 und Funkrunden werden ersetzt.";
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

function reloadView(quiet = false) {
  const loaders = { gruppen: () => loadFavorites(state.favNetwork, quiet), einstellungen: () => loadSettings(quiet),
    leute: () => loadPeople(quiet), tasten: () => loadKeys(quiet), einrichtung: () => { loadStations(quiet); loadWifi(quiet); },
    sicherung: () => loadBackup(quiet), verlauf: () => loadHistory(quiet) };
  const load = loaders[state.route];
  if (load) load();
}

// ------------------------------------------------------------ Bereiche
const ROUTES = ["cockpit", "gruppen", "einstellungen", ...CARE_ROUTES];
function route() {
  if ($("#app").hidden) return;
  const name = (location.hash.match(/^#\/(\w+)/) || [])[1];
  const target = ROUTES.includes(name) ? name : "cockpit";
  const changed = state.route !== target;
  state.route = target;
  for (const view of ROUTES) $(`#view-${view}`).hidden = view !== target;
  document.querySelectorAll(".nav a[data-route]").forEach((a) => {
    if (a.dataset.route === target) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  document.title = `${$(`#h-${target}`).textContent} – DigiFunk Studio`;
  if (target === "cockpit") renderCockpit();
  if (target === "gruppen") loadFavorites(state.favNetwork || state.snapshot.network);
  if (target === "einstellungen") loadSettings();
  if (target === "leute") loadPeople();
  if (target === "tasten") loadKeys();
  if (target === "einrichtung") { loadStations(); loadWifi(); }
  if (target === "sicherung") loadBackup();
  if (target === "verlauf") loadHistory();
  if (changed) $(`#h-${target}`).focus();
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
