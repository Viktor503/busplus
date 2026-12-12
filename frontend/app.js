// BusPlus frontend: schedule browsing, delay reporting, delay stats, admin.
// All data comes from the backend; there is no offline/sample fallback.
import { API_BASE, FEED_TZ } from "./lib/config.js";
import { isTablesRoute, readPathTokens } from "./lib/routes.js";

// ---------- state ----------
let currentUser = JSON.parse(localStorage.getItem("bp_user") || "null");
let routes = []; // all routes from backend, sorted
let selectedTokens = []; // route_short_name values selected on home
let departures = []; // [{departure_time, route_id, trip_id, trip_headsign}]
let stopDelays = []; // delay reports for the current stop today
const charts = {};

// legacy local-only fake delays from the old frontend
localStorage.removeItem("bp_delays");

// ---------- elements ----------
const $ = (id) => document.getElementById(id);
const routesList = $("routes-list");
const openTablesBtn = $("open-tables");
const routePanel = $("route-panel");
const routeTitle = $("route-title");
const routeSelect = $("route-select");
const dirSelect = $("direction-select");
const stopSelect = $("stop-select");
const scheduleArea = $("schedule-area");
const authModal = $("auth-modal");
const authForm = $("auth-form");
const navLogin = $("nav-login");
const navAdmin = $("nav-admin");
const navHome = $("nav-home");
const adminContent = $("admin-content");

const ROUTE_TYPES = { 0: "Villamos", 3: "Busz", 11: "Trolibusz", 109: "Vonat" };

// ---------- helpers ----------
function authHeaders() {
  const headers = { "Content-Type": "application/json" };
  const token = localStorage.getItem("bp_token");
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

async function api(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { ...authHeaders(), ...(options.headers || {}) },
  });
  if (res.status === 401 && currentUser) {
    logout(true);
  }
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body.detail) detail = typeof body.detail === "string" ? body.detail : describeValidation(body.detail);
    } catch (_) {}
    throw new Error(detail);
  }
  return res.status === 204 ? null : res.json();
}

// Turn a 422 detail list into readable Hungarian text. Never print the raw
// list: it may contain what the user typed (e.g. a password).
const FIELD_NAMES = { email: "E-mail", password: "Jelszó" };
function describeValidation(errors) {
  if (!Array.isArray(errors)) return "Érvénytelen adat.";
  return errors
    .map((e) => {
      const field = Array.isArray(e.loc) ? e.loc[e.loc.length - 1] : "";
      if (field === "password" && e.type === "string_too_short") return "A jelszó legalább 6 karakter legyen.";
      if (field === "password" && e.type === "string_too_long") return "A jelszó legfeljebb 128 karakter lehet.";
      if (field === "email" && e.type === "string_too_short") return "Az e-mail cím túl rövid.";
      return `${FIELD_NAMES[field] || field || "Mező"}: érvénytelen érték.`;
    })
    .join(" ");
}

const AUTH_MESSAGES = {
  "Email already registered": "Ezzel az e-mail címmel már regisztráltak.",
  "Invalid email or password": "Hibás e-mail cím vagy jelszó.",
};

function el(tag, props = {}, children = []) {
  const node = Object.assign(document.createElement(tag), props);
  children.forEach((c) => node.append(c));
  return node;
}

function showError(container, msg) {
  container.replaceChildren(el("p", { className: "error", textContent: msg }));
}

// Date/time "now" in the feed timezone, as parts.
function feedNow() {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: FEED_TZ,
      year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23",
    }).formatToParts(new Date()).map((p) => [p.type, p.value]),
  );
  return {
    date: `${parts.year}-${parts.month}-${parts.day}`,
    seconds: +parts.hour * 3600 + +parts.minute * 60 + +parts.second,
  };
}

function gtfsSeconds(t) {
  const [h, m, s] = String(t).split(":").map((x) => parseInt(x, 10));
  return h * 3600 + m * 60 + (s || 0);
}

// "YYYY-MM-DD" + GTFS "HH:MM:SS" (may be >= 24h) -> naive local ISO string
function plannedIso(serviceDate, gtfsTime) {
  const [y, mo, d] = serviceDate.split("-").map(Number);
  const secs = gtfsSeconds(gtfsTime);
  const dt = new Date(Date.UTC(y, mo - 1, d) + secs * 1000);
  return dt.toISOString().slice(0, 19); // naive, interpreted as Budapest time by backend
}

function hhmm(iso) {
  return String(iso).slice(11, 16);
}

function routeById(id) {
  return routes.find((r) => r.route_id === id);
}

function selectedRoutes() {
  return routes.filter((r) => selectedTokens.includes(r.route_short_name));
}

// Route ids currently in effect on the tables view (route-select filter).
function activeRouteIds() {
  const v = routeSelect.value;
  if (v && v !== "__all__") return [v];
  return selectedRoutes().map((r) => r.route_id);
}

// ---------- views / navigation ----------
function showView(id) {
  document.querySelectorAll(".view").forEach((v) => v.classList.add("hidden"));
  $(id).classList.remove("hidden");
  navHome.classList.toggle("active", id !== "view-admin");
  navAdmin.classList.toggle("active", id === "view-admin");
}

function go(path) {
  history.pushState({}, "", path);
  route();
}

function route() {
  selectedTokens = readPathTokens().filter((t) => routes.some((r) => r.route_short_name === t));
  if (isTablesRoute() && selectedTokens.length > 0) {
    showView("view-tables");
    openTables();
  } else {
    showView("view-home");
  }
  renderRouteCards();
}

// ---------- home: route cards ----------
async function loadRoutes() {
  routesList.replaceChildren(el("p", { textContent: "Járatok betöltése…" }));
  try {
    const data = await api("/bus-management/");
    routes = data.sort(
      (a, b) =>
        (a.route_type - b.route_type) ||
        a.route_short_name.localeCompare(b.route_short_name, "hu", { numeric: true }),
    );
  } catch (e) {
    showError(routesList, `Nem sikerült betölteni a járatokat a szerverről (${e.message}). Fut a backend és az adatbázis?`);
    return;
  }
  route();
}

function renderRouteCards() {
  routesList.replaceChildren();
  routes.forEach((r) => {
    const badge = el("span", { className: "route-badge", textContent: r.route_short_name });
    if (r.route_color) {
      badge.style.background = `#${r.route_color}`;
      badge.style.color = `#${r.route_text_color || "FFFFFF"}`;
    }
    const card = el("div", { className: "card" }, [
      el("h3", {}, [badge, " ", el("small", { textContent: ROUTE_TYPES[r.route_type] || "" })]),
      el("p", { textContent: r.route_long_name || "" }),
    ]);
    if (selectedTokens.includes(r.route_short_name)) card.classList.add("selected");
    card.onclick = () => {
      const t = r.route_short_name;
      selectedTokens = selectedTokens.includes(t)
        ? selectedTokens.filter((x) => x !== t)
        : [...selectedTokens, t];
      card.classList.toggle("selected");
      openTablesBtn.disabled = selectedTokens.length === 0;
    };
    routesList.append(card);
  });
  openTablesBtn.disabled = selectedTokens.length === 0;
}

openTablesBtn.onclick = () => {
  if (selectedTokens.length === 0) return;
  go(`/tables/${selectedTokens.map(encodeURIComponent).join(",")}`);
};

// ---------- tables view ----------
function openTables() {
  const sel = selectedRoutes();
  routePanel.classList.remove("hidden");
  routeTitle.textContent = `Járatok: ${sel.map((r) => r.route_short_name).join(", ")}`;

  routeSelect.replaceChildren();
  if (sel.length > 1) routeSelect.append(new Option("Összes kiválasztott", "__all__"));
  sel.forEach((r) => routeSelect.append(new Option(`${r.route_short_name} – ${r.route_long_name || ""}`, r.route_id)));
  routeSelect.onchange = loadDirections;
  dirSelect.onchange = loadStops;
  stopSelect.onchange = loadDepartures;
  loadDirections();
}

async function loadDirections() {
  dirSelect.replaceChildren();
  stopSelect.replaceChildren();
  scheduleArea.replaceChildren();
  try {
    const dirs = await api(`/bus-management/${encodeURIComponent(activeRouteIds().join(","))}`);
    dirs.forEach((d) => dirSelect.append(new Option(`→ ${d.trip_headsign}`, d.direction_id)));
  } catch (e) {
    return showError(scheduleArea, `Irányok betöltése sikertelen: ${e.message}`);
  }
  if (dirSelect.value) loadStops();
  else showError(scheduleArea, "Ehhez a járathoz nincs irány adat.");
  loadRouteStats();
}

async function loadStops() {
  stopSelect.replaceChildren();
  try {
    const [stops] = await api(
      `/bus-management/${encodeURIComponent(activeRouteIds().join(","))}?direction_id=${encodeURIComponent(dirSelect.value)}`,
    );
    stops.forEach((s) => stopSelect.append(new Option(s.stop_name || s.stop_id, s.stop_id)));
  } catch (e) {
    return showError(scheduleArea, `Megállók betöltése sikertelen: ${e.message}`);
  }
  if (stopSelect.value) loadDepartures();
}

async function loadDepartures() {
  const ids = activeRouteIds().join(",");
  const stopId = stopSelect.value;
  scheduleArea.replaceChildren(el("p", { textContent: "Menetrend betöltése…" }));
  try {
    [departures, stopDelays] = await Promise.all([
      api(`/bus-management/${encodeURIComponent(ids)}?direction_id=${encodeURIComponent(dirSelect.value)}&stop_id=${encodeURIComponent(stopId)}`),
      api(`/delays/stop/${encodeURIComponent(stopId)}?route_ids=${encodeURIComponent(ids)}`),
    ]);
  } catch (e) {
    return showError(scheduleArea, `Menetrend betöltése sikertelen: ${e.message}`);
  }
  renderSchedule();
  loadStopStats();
}

function renderSchedule() {
  const ids = activeRouteIds();
  const today = feedNow().date;
  if (departures.length === 0) {
    showError(scheduleArea, "Ma nincs indulás erről a megállóról ebben az irányban.");
    return;
  }

  // latest report per trip (today)
  const delayByTrip = new Map();
  stopDelays.forEach((d) => delayByTrip.set(d.trip_id, d));

  // hour -> route_id -> [departure]
  const grid = new Map();
  departures.forEach((dep) => {
    const h = parseInt(dep.departure_time, 10);
    if (!grid.has(h)) grid.set(h, new Map());
    const byRoute = grid.get(h);
    if (!byRoute.has(dep.route_id)) byRoute.set(dep.route_id, []);
    byRoute.get(dep.route_id).push(dep);
  });

  const head = el("tr", {}, [el("th", { textContent: "Óra" })]);
  ids.forEach((id) => head.append(el("th", { textContent: routeById(id)?.route_short_name || id })));

  const tbody = el("tbody");
  [...grid.keys()].sort((a, b) => a - b).forEach((h) => {
    const label = h >= 24 ? `${String(h - 24).padStart(2, "0")} (+1)` : String(h).padStart(2, "0");
    const tr = el("tr", {}, [el("td", { className: "hour-cell", textContent: label })]);
    ids.forEach((id) => {
      const td = el("td", { className: "minutes-cell" });
      const deps = grid.get(h).get(id) || [];
      if (deps.length === 0) td.textContent = "—";
      deps.forEach((dep) => td.append(minuteToken(dep, today, delayByTrip.get(dep.trip_id))));
      tr.append(td);
    });
    tbody.append(tr);
  });

  const table = el("table", { className: "schedule-table multi-route" }, [el("thead", {}, [head]), tbody]);
  const note = el("p", {
    className: "muted",
    textContent: `Mai menetrend (${today}). ${currentUser ? "Kattints egy indulásra a késés jelzéséhez." : "Késés jelzéséhez jelentkezz be."}`,
  });
  scheduleArea.replaceChildren(note, table);
}

function minuteToken(dep, today, delay) {
  const r = routeById(dep.route_id);
  const span = el("span", {
    className: "minute-token scheduled",
    textContent: dep.departure_time.slice(3, 5),
    title: `${r?.route_short_name || ""} → ${dep.trip_headsign || ""} (${dep.departure_time.slice(0, 5)})`,
  });
  if (r?.route_color) span.style.borderColor = `#${r.route_color}`;
  span.style.marginRight = "6px";

  if (delay) {
    const mins = Math.round(delay.delay_seconds / 60);
    span.classList.add("delayed");
    span.removeAttribute("title"); // the CSS tooltip replaces it
    span.dataset.tooltip =
      mins >= 0
        ? `${mins} percet késik – jelezve: ${hhmm(delay.reported_at)}`
        : `${-mins} perccel korábban – jelezve: ${hhmm(delay.reported_at)}`;
  }

  if (currentUser) {
    const btn = el("button", { className: "delay-btn", textContent: "Késés" });
    const report = (e) => {
      e.stopPropagation();
      reportDelay(dep, today);
    };
    btn.onclick = report;
    span.onclick = report;
    span.append(btn);
  }
  return span;
}

const MAX_EARLY_MINUTES = 15;
const MAX_LATE_MINUTES = 20; // same limits as the API

async function reportDelay(dep, today) {
  if (!currentUser) return openAuth();
  const now = feedNow();
  const plannedSecs = gtfsSeconds(dep.departure_time);
  // Early arrivals are reportable (negative delay), but only close to the
  // planned time; the API enforces the same 15 minute limit.
  if (plannedSecs - now.seconds > MAX_EARLY_MINUTES * 60) {
    alert(`Ez az indulás (${dep.departure_time.slice(0, 5)}) még több mint ${MAX_EARLY_MINUTES} perc múlva esedékes.`);
    return;
  }
  if (now.seconds - plannedSecs > MAX_LATE_MINUTES * 60) {
    alert(`Ez az indulás (${dep.departure_time.slice(0, 5)}) több mint ${MAX_LATE_MINUTES} perce volt esedékes, ehhez már nem jelezhető érkezés.`);
    return;
  }
  const late = Math.round((now.seconds - plannedSecs) / 60);
  const what = late > 0 ? `${late} perc késés` : late < 0 ? `${-late} perccel korábban` : "pontosan";
  if (!confirm(`Érkezés jelzése: ${routeById(dep.route_id)?.route_short_name} ${dep.departure_time.slice(0, 5)} — a busz most érkezett (${what})?`)) return;
  try {
    await api("/delays/report", {
      method: "POST",
      body: JSON.stringify({
        trip_id: dep.trip_id,
        route_id: dep.route_id,
        stop_id: stopSelect.value,
        planned_arrival: plannedIso(today, dep.departure_time),
      }),
    });
  } catch (e) {
    alert(`Késés jelzése sikertelen: ${e.message}`);
    return;
  }
  loadDepartures();
  loadRouteStats();
}

// ---------- delay statistics ----------
async function loadRouteStats() {
  const section = $("route-stats-section");
  const ids = activeRouteIds();
  try {
    const stats = await Promise.all(ids.map((id) => api(`/delays/aggregate/route/${encodeURIComponent(id)}`)));
    renderStats(section, $("route-stats-container"), "route-delay-histogram", stats, (s) => routeById(s.key)?.route_short_name || s.key);
  } catch (e) {
    section.classList.add("hidden");
  }
}

async function loadStopStats() {
  const section = $("stop-stats-section");
  const stopId = stopSelect.value;
  if (!stopId) return section.classList.add("hidden");
  try {
    const s = await api(`/delays/aggregate/stop/${encodeURIComponent(stopId)}`);
    renderStats(section, $("stop-stats-container"), "stop-delay-histogram", [s], () => stopSelect.selectedOptions[0]?.text || stopId);
  } catch (e) {
    section.classList.add("hidden");
  }
}

function renderStats(section, container, canvasId, stats, labelOf) {
  section.classList.remove("hidden");
  const fmt = (sec) => (sec == null ? "—" : `${(sec / 60).toFixed(1)} perc`);
  const rows = stats.map((s) =>
    el("tr", {}, [
      el("td", { textContent: labelOf(s) }),
      el("td", { textContent: String(s.count) }),
      el("td", { textContent: fmt(s.avg_delay) }),
      el("td", { textContent: fmt(s.min_delay) }),
      el("td", { textContent: fmt(s.max_delay) }),
      el("td", { textContent: s.latest_reported_at ? String(s.latest_reported_at).replace("T", " ").slice(0, 16) : "—" }),
    ]),
  );
  const head = el("tr", {}, ["", "Jelzések", "Átlag", "Min", "Max", "Utolsó jelzés"].map((h) => el("th", { textContent: h })));
  container.replaceChildren(el("table", { className: "stats-table" }, [head, ...rows]));

  // histogram in 1-minute buckets
  const all = stats.flatMap((s) => s.all_delay_seconds || []).map((sec) => Math.round(sec / 60));
  const canvas = $(canvasId);
  if (charts[canvasId]) charts[canvasId].destroy();
  if (all.length === 0 || typeof Chart === "undefined") {
    canvas.classList.add("hidden");
    if (all.length === 0) container.append(el("p", { className: "muted", textContent: "Még nincs jelzett késés." }));
    return;
  }
  canvas.classList.remove("hidden");
  const min = Math.min(...all), max = Math.max(...all);
  const labels = [], counts = [];
  for (let m = min; m <= max; m++) {
    labels.push(`${m}`);
    counts.push(all.filter((x) => x === m).length);
  }
  charts[canvasId] = new Chart(canvas, {
    type: "bar",
    data: { labels, datasets: [{ label: "Jelzések száma", data: counts, backgroundColor: "#2b6cb0" }] },
    options: {
      plugins: { legend: { display: false } },
      scales: {
        x: { title: { display: true, text: "Késés (perc)" } },
        y: { beginAtZero: true, ticks: { precision: 0 } },
      },
    },
  });
}

// ---------- auth ----------
$("close-auth").onclick = () => authModal.classList.add("hidden");
$("switch-register").onclick = () => {
  const registering = $("auth-submit").textContent === "Bejelentkezés";
  $("auth-title").textContent = registering ? "Regisztráció" : "Bejelentkezés";
  $("auth-submit").textContent = registering ? "Regisztráció" : "Bejelentkezés";
  $("switch-register").textContent = registering ? "Van fiókom" : "Regisztráció";
};

const authError = $("auth-error");

authForm.onsubmit = async (e) => {
  e.preventDefault();
  const email = $("email").value.trim();
  const password = $("password").value;
  const registering = $("auth-submit").textContent === "Regisztráció";
  try {
    const data = await api(registering ? "/register" : "/login/json", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    localStorage.setItem("bp_token", data.access_token);
    currentUser = { email: data.user.email, admin: data.user.admin };
    localStorage.setItem("bp_user", JSON.stringify(currentUser));
    authModal.classList.add("hidden");
    authForm.reset();
    authError.classList.add("hidden");
    updateAuthState();
  } catch (err) {
    authError.textContent = `${registering ? "Regisztráció" : "Bejelentkezés"} sikertelen: ${
      AUTH_MESSAGES[err.message] || err.message
    }`;
    authError.classList.remove("hidden");
    $("password").value = "";
  }
};

function openAuth() {
  authModal.classList.remove("hidden");
}

function logout(expired = false) {
  currentUser = null;
  localStorage.removeItem("bp_user");
  localStorage.removeItem("bp_token");
  if (expired) alert("A munkamenet lejárt, jelentkezz be újra.");
  updateAuthState();
}

function updateAuthState() {
  navLogin.textContent = currentUser
    ? `${currentUser.email}${currentUser.admin ? " (admin)" : ""} – Kijelentkezés`
    : "Bejelentkezés";
  navLogin.onclick = currentUser
    ? () => confirm("Kijelentkezés?") && logout()
    : openAuth;
  navAdmin.style.display = currentUser?.admin ? "inline-block" : "none";
  if (!currentUser?.admin && !$("view-admin").classList.contains("hidden")) route();
  if (!$("view-tables").classList.contains("hidden") && departures.length) renderSchedule();
}

// ---------- navigation ----------
navHome.onclick = () => go("/");
$("brand-home-link").onclick = (e) => {
  e.preventDefault();
  go("/");
};
navAdmin.onclick = () => {
  if (!currentUser?.admin) return alert("Csak adminnak. Jelentkezz be adminként.");
  showView("view-admin");
  renderAdmin();
};
window.addEventListener("popstate", route);

// ---------- admin ----------
const ADMIN_TABS = {
  routes: {
    path: "/admin/routes/",
    key: "route_id",
    fields: [
      ["route_id", "ID"],
      ["route_short_name", "Szám"],
      ["route_long_name", "Útvonal"],
      ["route_type", "Típus", "int"],
    ],
  },
  stops: {
    path: "/admin/stops/",
    key: "stop_id",
    fields: [
      ["stop_id", "ID"],
      ["stop_name", "Név"],
      ["stop_desc", "Leírás"],
      ["stop_lat", "Szél.", "float"],
      ["stop_lon", "Hossz.", "float"],
    ],
  },
  agencies: {
    path: "/admin/agencies/",
    key: "agency_id",
    fields: [
      ["agency_id", "ID"],
      ["agency_name", "Név"],
      ["agency_url", "URL"],
      ["agency_timezone", "Időzóna"],
    ],
  },
};

function parseField(value, type) {
  const v = value.trim();
  if (v === "") return null;
  if (type === "int") return parseInt(v, 10);
  if (type === "float") return parseFloat(v);
  return v;
}

document.querySelectorAll(".admin-tabs .tab").forEach((b) => {
  b.onclick = () => {
    document.querySelectorAll(".admin-tabs .tab").forEach((t) => t.classList.remove("active"));
    b.classList.add("active");
    renderAdmin();
  };
});

async function renderAdmin() {
  const tabName = document.querySelector(".admin-tabs .tab.active").dataset.tab;
  const tab = ADMIN_TABS[tabName];
  adminContent.replaceChildren(el("p", { textContent: "Betöltés…" }));
  let items;
  try {
    items = await api(tab.path);
  } catch (e) {
    return showError(adminContent, `Betöltés sikertelen: ${e.message}`);
  }

  const filter = el("input", { type: "search", placeholder: "Szűrés…" });
  const addBtn = el("button", { className: "btn-add-item", textContent: "+ Új elem" });
  const header = el("div", { className: "admin-header" }, [filter, el("span", { textContent: ` ${items.length} elem ` }), addBtn]);

  const thead = el("tr", {}, [...tab.fields.map(([, label]) => el("th", { textContent: label })), el("th")]);
  const tbody = el("tbody");

  const rowFor = (item, isNew = false) => {
    const tr = el("tr");
    const cells = tab.fields.map(([name, , type]) => {
      const td = el("td", {
        className: "editable",
        contentEditable: isNew || name !== tab.key ? "true" : "false",
        textContent: item[name] ?? "",
      });
      td.dataset.field = name;
      td.dataset.type = type || "str";
      return td;
    });
    const collect = () =>
      Object.fromEntries(cells.map((td) => [td.dataset.field, parseField(td.textContent, td.dataset.type)]));

    const save = async () => {
      const data = collect();
      try {
        if (isNew) {
          await api(tab.path, { method: "POST", body: JSON.stringify(data) });
          renderAdmin();
        } else {
          await api(`${tab.path.replace(/\/$/, "")}/${encodeURIComponent(item[tab.key])}`, {
            method: "PUT",
            body: JSON.stringify(data),
          });
          Object.assign(item, data);
          tr.style.background = "#e6ffed";
          setTimeout(() => (tr.style.background = ""), 800);
        }
      } catch (e) {
        alert(`Mentés sikertelen: ${e.message}`);
      }
    };

    if (!isNew) {
      cells.forEach((td) => {
        td.onblur = () => {
          const changed = tab.fields.some(([name, , type]) => {
            const c = cells.find((x) => x.dataset.field === name);
            return parseField(c.textContent, type) !== (item[name] ?? null);
          });
          if (changed) save();
        };
        td.onkeydown = (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            td.blur();
          }
        };
      });
    }

    const actions = el("td");
    if (isNew) {
      actions.append(el("button", { className: "btn-edit", textContent: "Mentés", onclick: save }));
    } else {
      actions.append(
        el("button", {
          className: "btn-delete",
          textContent: "Törlés",
          onclick: async () => {
            if (!confirm(`Biztosan törlöd: ${item[tab.key]}?`)) return;
            try {
              await api(`${tab.path.replace(/\/$/, "")}/${encodeURIComponent(item[tab.key])}`, { method: "DELETE" });
              tr.remove();
            } catch (e) {
              alert(`Törlés sikertelen: ${e.message}`);
            }
          },
        }),
      );
    }
    tr.append(...cells, actions);
    tr.dataset.search = tab.fields.map(([n]) => item[n] ?? "").join(" ").toLowerCase();
    return tr;
  };

  items.forEach((item) => tbody.append(rowFor(item)));
  addBtn.onclick = () => tbody.prepend(rowFor({}, true));
  filter.oninput = () => {
    const q = filter.value.toLowerCase();
    tbody.querySelectorAll("tr").forEach((tr) => {
      tr.style.display = !tr.dataset.search || tr.dataset.search.includes(q) ? "" : "none";
    });
  };

  adminContent.replaceChildren(header, el("table", { className: "admin-table" }, [el("thead", {}, [thead]), tbody]));
}

// ---------- init ----------
updateAuthState();
loadRoutes();
