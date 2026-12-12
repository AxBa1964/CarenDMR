// DigiFunk Studio (0.2.1.337) – Oberfläche ohne Fremdbibliothek und ohne Internet.
// Texte nur per textContent (nie innerHTML mit Daten). Senden (PTT) gibt es hier nicht.
const API = "/api/v1";
const $ = (sel, root = document) => root.querySelector(sel);
const state = { csrf: "", snapshot: {}, rev: {}, route: "", favNetwork: "", favorites: null, settings: null, events: null };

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
class ApiError extends Error { constructor(message, status) { super(message); this.status = status; } }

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
  if (!response.ok) throw new ApiError(data.error || `Fehler ${response.status}`, response.status);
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

async function favAction(body, message, undo) {
  try {
    const data = await api("/favorites", { network: state.favNetwork, ...body });
    state.favorites = data;
    renderFavorites();
    if (message) toast(message, { undo });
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
        onclick: () => favAction({ action: "remove", index }, `${ch.label} gelöscht`,
          () => favAction({ action: "add", talkgroup: ch.talkgroup, timeslot: ch.timeslot, call_type: ch.call_type, name: ch.name }, "Wieder da")) }));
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
  const back = [...Array(count).keys()];
  order.forEach((old, pos) => { back[old] = pos; });
  favAction({ action: "order", order }, "Reihenfolge gespeichert", () => favAction({ action: "order", order: back }, "Reihenfolge zurück"));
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
    const old = data.previous[item.key];
    state.settings = data;
    renderSettings();
    toast(`${label}: gespeichert${item.restart ? " (wirkt nach Neustart)" : ""}`,
      { undo: () => saveSetting(item, old, label) });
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

// ------------------------------------------------------------ Bereiche
const ROUTES = ["cockpit", "gruppen", "einstellungen"];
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
