// Minimal frontend app for BusPlus — schedule browsing, delay reporting, admin
(function () {
  const API_BASE = "http://127.0.0.1:8000";

  const sampleRoutes = [
    {
      id: 1,
      name: "5A",
      from: "Központ",
      to: "Városliget",
      directions: ["Központ → Városliget", "Városliget → Központ"],
      stops: ["Központ", "Főút", "Állomás", "Városliget"],
    },
    {
      id: 2,
      name: "12",
      from: "Töltés",
      to: "Déli pu.",
      directions: ["Töltés → Déli pu.", "Déli pu. → Töltés"],
      stops: ["Töltés", "Piac", "Déli pu."],
    },
    {
      id: 3,
      name: "7F",
      from: "Rózsák tere",
      to: "Repülőtér",
      directions: ["Rózsák → Repülőtér", "Repülőtér → Rózsák"],
      stops: ["Rózsák tere", "Kinizsi", "Repülőtér"],
    },
  ];

  // State
  let currentUser = JSON.parse(localStorage.getItem("bp_user") || "null");
  const delays = JSON.parse(localStorage.getItem("bp_delays") || "{}");
  let selectedRouteKeys = [];
  let selectedRouteIds = [];
  let selectedRouteTokens = [];
  let scheduledByRoute = new Map();
  let availableRoutes = [];

  // Helper function to get auth headers
  function getAuthHeaders() {
    const token = localStorage.getItem("bp_token");
    const headers = { "Content-Type": "application/json" };
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    return headers;
  }

  // Elements
  const routesList = document.getElementById("routes-list");
  const routePanel = document.getElementById("route-panel");
  const routeTitle = document.getElementById("route-title");
  const dirSelect = document.getElementById("direction-select");
  const stopSelect = document.getElementById("stop-select");
  const scheduleArea = document.getElementById("schedule-area");
  const authModal = document.getElementById("auth-modal");
  const authForm = document.getElementById("auth-form");
  const navLogin = document.getElementById("nav-login");
  const navAdmin = document.getElementById("nav-admin");
  const navHome = document.getElementById("nav-home");
  const viewAdmin = document.getElementById("view-admin");
  const adminContent = document.getElementById("admin-content");

  function getRouteId(route) {
    return String(route?.route_id || route?.id || route?.name || "");
  }

  function getRouteToken(route) {
    return String(route?.route_short_name || getRouteId(route));
  }

  function getRouteKey(route) {
    return String(route?.__uiKey || getRouteId(route));
  }

  function syncSelectionMeta() {
    // Derive stable IDs/tokens directly from the UI keys.
    // `__uiKey` format is `id::token` so we can parse even if `availableRoutes`
    // is not present or has been regenerated.
    const ids = new Set();
    const tokens = new Set();
    selectedRouteKeys.forEach((k) => {
      const parts = String(k).split("::");
      if (parts[0]) ids.add(parts[0]);
      if (parts[1]) tokens.add(parts[1]);
    });
    // Fallback: if no keys available but tokens were set (e.g. preselectFromPath),
    // derive ids from availableRoutes matching tokens.
    if (ids.size === 0 && selectedRouteTokens.length > 0) {
      availableRoutes.forEach((r) => {
        if (selectedRouteTokens.includes(getRouteToken(r))) {
          ids.add(getRouteId(r));
        }
      });
    }
    selectedRouteIds = [...ids];
    selectedRouteTokens = [...tokens];
  }

  function getSelectedRoutes() {
    // Prefer filtering by UI keys when present (most direct), otherwise
    // fall back to tokens/ids which are stable across data refreshes.
    if (selectedRouteKeys.length > 0) {
      return availableRoutes.filter((r) =>
        selectedRouteKeys.includes(getRouteKey(r)),
      );
    }
    if (selectedRouteTokens.length > 0 || selectedRouteIds.length > 0) {
      return availableRoutes.filter((r) => {
        const id = getRouteId(r);
        const token = getRouteToken(r);
        return (
          selectedRouteIds.includes(id) || selectedRouteTokens.includes(token)
        );
      });
    }
    return [];
  }

  function updatePathFromSelection() {
    if (selectedRouteTokens.length === 0) {
      history.replaceState({}, "", "/");
      return;
    }
    const path = `/${selectedRouteTokens.map(encodeURIComponent).join(",")}`;
    history.replaceState({}, "", path);
  }

  function readPathTokens() {
    const raw = decodeURIComponent(window.location.pathname || "/");
    const segment = raw.replace(/^\/+/, "").trim();
    if (!segment) return [];
    return segment
      .split(",")
      .map((v) => v.trim())
      .filter(Boolean);
  }

  function preselectFromPath() {
    const tokens = readPathTokens();
    if (tokens.length === 0) return false;
    const matched = [];
    availableRoutes.forEach((route) => {
      const token = getRouteToken(route);
      // Only match by route_short_name token, not by ID to avoid duplicate selection
      if (tokens.includes(token)) {
        matched.push(route);
      }
    });
    if (matched.length === 0) return false;
    selectedRouteKeys = matched.map((r) => getRouteKey(r));
    syncSelectionMeta();
    return true;
  }

  function renderRoutes() {
    routesList.innerHTML = "";
    // Try backend first
    fetch(`${API_BASE}/bus-management/`)
      .then((r) => {
        if (!r.ok) throw new Error("no routes");
        return r.json();
      })
      .then((data) => {
        availableRoutes = (Array.isArray(data) ? data : []).map((route) => ({
          ...route,
          __uiKey: `${getRouteId(route)}::${getRouteToken(route)}`,
        }));
        // sort available routes by route_short_name
        availableRoutes.sort((a, b) => {
          const aToken = getRouteToken(a).toLowerCase();
          const bToken = getRouteToken(b).toLowerCase();
          if (aToken < bToken) return -1;
          if (aToken > bToken) return 1;
          return 0;
        });
        if (selectedRouteKeys.length === 0) preselectFromPath();
        // data likely array of route objects
        availableRoutes.forEach((rt) => {
          const title =
            rt.route_short_name ||
            rt.route_long_name ||
            rt.route_id ||
            rt.name ||
            "Járat";
          const subtitle = rt.route_long_name || "";
          const c = document.createElement("div");
          const id = getRouteId(rt);
          const key = getRouteKey(rt);
          c.className = "card";
          if (selectedRouteKeys.includes(key)) c.classList.add("selected");
          c.innerHTML = `<h3>${title}</h3><p>${subtitle}</p>`;
          c.onclick = () => toggleRouteSelection(rt);
          routesList.appendChild(c);
        });
        if (selectedRouteKeys.length === 0 && availableRoutes[0]) {
          const first = availableRoutes[0];
          selectedRouteKeys = [getRouteKey(first)];
          syncSelectionMeta();
          updatePathFromSelection();
          renderRoutes();
          return;
        }
        syncSelectionMeta();
        openSelectedRoutes();
      })
      .catch(() => {
        // fallback sample
        availableRoutes = sampleRoutes.map((route) => ({
          ...route,
          __uiKey: `${getRouteId(route)}::${getRouteToken(route)}`,
        }));
        if (selectedRouteKeys.length === 0) preselectFromPath();
        availableRoutes.forEach((r) => {
          const c = document.createElement("div");
          c.className = "card";
          const key = getRouteKey(r);
          if (selectedRouteKeys.includes(key)) c.classList.add("selected");
          c.innerHTML = `<h3>${r.name}</h3><p>${r.from} ➜ ${r.to}</p>`;
          c.onclick = () => toggleRouteSelection(r);
          routesList.appendChild(c);
        });
        if (selectedRouteKeys.length === 0 && availableRoutes[0]) {
          const first = availableRoutes[0];
          selectedRouteKeys = [getRouteKey(first)];
          syncSelectionMeta();
          updatePathFromSelection();
          renderRoutes();
          return;
        }
        syncSelectionMeta();
        openSelectedRoutes();
      });
  }

  function toggleRouteSelection(route) {
    // Toggle by UI key (derived from id and token) so we keep a single
    // authoritative list `selectedRouteKeys` and derive tokens/ids from it.
    const key = `${getRouteId(route)}::${getRouteToken(route)}`;
    if (selectedRouteKeys.includes(key)) {
      selectedRouteKeys = selectedRouteKeys.filter((k) => k !== key);
    } else {
      selectedRouteKeys = [...selectedRouteKeys, key];
    }

    // Update metadata, URL and re-render.
    syncSelectionMeta();
    updatePathFromSelection();
    renderRoutes();
  }

  function openSelectedRoutes() {
    if (selectedRouteIds.length === 0) return;

    routePanel.classList.remove("hidden");
    const selectedNames = getSelectedRoutes().map((route) =>
      getRouteToken(route),
    );
    routeTitle.textContent = `Járatok: ${selectedNames.join(", ")}`;
    dirSelect.innerHTML = "";
    stopSelect.innerHTML = "";
    const routeIdsParam = selectedRouteIds.join(",");

    // fetch directions from backend
    fetch(`${API_BASE}/bus-management/${encodeURIComponent(routeIdsParam)}`)
      .then((r) => r.json())
      .then((data) => {
        // data is array of {direction_id, trip_headsign}
        dirSelect.innerHTML = "";
        if (Array.isArray(data)) {
          data.forEach((d) => {
            const label = d.trip_headsign || d.direction_id || d;
            const val = d.direction_id || d;
            dirSelect.appendChild(new Option(label, val));
          });
        } else {
          // fallback to route.directions
          (route.directions || []).forEach((d) =>
            dirSelect.appendChild(new Option(d, d)),
          );
        }
        // trigger initial stops load
        const dirVal = dirSelect.value;
        if (dirVal) {
          fetchStops(routeIdsParam, dirVal);
        }
      })
      .catch(() => {
        // fallback for sample data: use first selected route's options
        const first = getSelectedRoutes()[0];
        (first?.directions || []).forEach((d) =>
          dirSelect.appendChild(new Option(d, d)),
        );
        (first?.stops || []).forEach((s) =>
          stopSelect.appendChild(new Option(s, s)),
        );
        renderSchedule(dirSelect.value, stopSelect.value);
      });

    dirSelect.onchange = () => {
      const dirVal = dirSelect.value;
      const routeIdsParam = selectedRouteIds.join(",");
      fetchStops(routeIdsParam, dirVal);
    };
    stopSelect.onchange = () => {
      const dirVal = dirSelect.value;
      const stopId = stopSelect.value;
      const routeIdsParam = selectedRouteIds.join(",");
      fetchTrips(routeIdsParam, dirVal, stopId);
    };
  }

  function fetchStops(routeId, directionId) {
    stopSelect.innerHTML = "";
    fetch(
      `${API_BASE}/bus-management/${encodeURIComponent(routeId)}?direction_id=${encodeURIComponent(directionId)}`,
    )
      .then((r) => r.json())
      .then((data) => {
        // some backend handlers return [stopsArray, ids]
        let stops = data;
        if (Array.isArray(data) && data.length === 2 && Array.isArray(data[0]))
          stops = data[0];
        stops.forEach((s) => {
          const label = s.stop_name || s.stop_id || s;
          const val = s.stop_id || s.stop_name || s;
          stopSelect.appendChild(new Option(label, val));
        });
        // auto load trips for first stop
        if (stopSelect.value)
          fetchTrips(routeId, directionId, stopSelect.value);
      })
      .catch(() => {
        // fallback: no-op
      });
  }

  function fetchTrips(routeIdsParam, directionId, stopId) {
    scheduledByRoute = new Map();
    fetch(
      `${API_BASE}/bus-management/${encodeURIComponent(routeIdsParam)}?direction_id=${encodeURIComponent(directionId)}&stop_id=${encodeURIComponent(stopId)}`,
    )
      .then((r) => r.json())
      .then((data) => {
        // data is array of {departure_time, route_id}
        if (Array.isArray(data)) {
          data.forEach((item) => {
            const t = item.departure_time || item.departure || item;
            const itemRouteId = String(item.route_id || "");
            // expected format HH:MM:SS or HH:MM
            const parts = String(t).split(":");
            if (parts.length >= 2 && itemRouteId) {
              const h = parseInt(parts[0], 10);
              const m = parseInt(parts[1], 10);
              const key = `${h}|${m}`;
              if (!scheduledByRoute.has(itemRouteId)) {
                scheduledByRoute.set(itemRouteId, new Set());
              }
              scheduledByRoute.get(itemRouteId).add(key);
            }
          });
        }
        renderSchedule(directionId, stopId);
      })
      .catch(() => {
        renderSchedule(directionId, stopId);
      });
  }

  function renderSchedule(direction, stop) {
    scheduleArea.innerHTML = "";
    // Build a single table that includes all selected routes as separate columns.
    const selectedCards = Array.from(
      document.querySelectorAll(".card.selected"),
    );
    let selectedRoutes = [];
    if (selectedCards.length > 0) {
      const tokens = selectedCards.map((c) =>
        c.querySelector("h3")?.textContent.trim(),
      );
      selectedRoutes = availableRoutes.filter((r) =>
        tokens.includes(getRouteToken(r)),
      );
    } else {
      selectedRoutes = getSelectedRoutes();
    }

    if (selectedRoutes.length === 0) {
      scheduleArea.innerHTML = "<p>Válassz legalább egy járatot.</p>";
      return;
    }

    // Helper: color palette and deterministic index by token
    const palette = [
      "#cfe9ff",
      "#ffd6d6",
      "#e7ffd6",
      "#fff2bf",
      "#e9d6ff",
      "#dff3ff",
    ];
    function colorForToken(token) {
      let sum = 0;
      for (let i = 0; i < token.length; i++) sum += token.charCodeAt(i);
      return palette[sum % palette.length];
    }

    // Build departures per route: route -> Map(hour -> [minutes])
    const departuresPerRoute = new Map();
    const allHours = new Set();
    selectedRoutes.forEach((route) => {
      const rid = getRouteId(route);
      const set = scheduledByRoute.get(rid) || new Set();
      const byHour = new Map();
      set.forEach((item) => {
        const [hRaw, mRaw] = String(item).split("|");
        const h = parseInt(hRaw, 10);
        const m = parseInt(mRaw, 10);
        if (Number.isNaN(h) || Number.isNaN(m)) return;
        if (!byHour.has(h)) byHour.set(h, []);
        byHour.get(h).push(m);
        allHours.add(h);
      });
      departuresPerRoute.set(rid, byHour);
    });

    const hours = Array.from(allHours).sort((a, b) => a - b);
    if (hours.length === 0) {
      scheduleArea.innerHTML =
        "<p>Nincs indulási adat a kiválasztott irányhoz és megállóhoz.</p>";
      return;
    }

    const tbl = document.createElement("table");
    tbl.className = "schedule-table multi-route";
    const thead = document.createElement("thead");
    const headRow = document.createElement("tr");
    headRow.appendChild(
      Object.assign(document.createElement("th"), { textContent: "Óra" }),
    );
    // route order
    selectedRoutes.forEach((route) => {
      const th = document.createElement("th");
      th.textContent = getRouteToken(route);
      headRow.appendChild(th);
    });
    thead.appendChild(headRow);
    tbl.appendChild(thead);

    const tbody = document.createElement("tbody");
    hours.forEach((h) => {
      const tr = document.createElement("tr");
      const th = document.createElement("td");
      th.className = "hour-cell";
      th.textContent = String(h).padStart(2, "0");
      tr.appendChild(th);

      selectedRoutes.forEach((route) => {
        const routeId = getRouteId(route);
        const byHour = departuresPerRoute.get(routeId) || new Map();
        const mins = (byHour.get(h) || []).slice().sort((a, b) => a - b);
        const td = document.createElement("td");
        td.className = "minutes-cell";
        if (mins.length === 0) {
          td.textContent = "—";
          tr.appendChild(td);
          return;
        }
        const color = colorForToken(getRouteToken(route));
        mins.forEach((m) => {
          const span = document.createElement("span");
          span.className = "minute-token scheduled";
          span.textContent = String(m).padStart(2, "0");
          span.style.backgroundColor = color;
          span.style.borderColor = "rgba(0,0,0,0.05)";
          span.style.marginRight = "6px";

          const key = `${routeId}-${direction}-${stop}-${h}-${m}`;
          if (delays[key]) {
            span.classList.add("delayed");
            span.setAttribute("data-tooltip", delays[key].msg);
          }
          span.onclick = () => {
            if (!currentUser) return;
            toggleDelay(key, span);
          };
          if (currentUser) {
            const btn = document.createElement("button");
            btn.className = "delay-btn";
            btn.textContent = "Késés";
            btn.onclick = (e) => {
              e.stopPropagation();
              toggleDelay(key, span);
            };
            span.appendChild(btn);
          }
          td.appendChild(span);
        });
        tr.appendChild(td);
      });

      tbody.appendChild(tr);
    });

    tbl.appendChild(tbody);
    scheduleArea.appendChild(tbl);
  }

  function toggleDelay(key, td) {
    if (!currentUser) {
      alert("Jelentkezz be a késés jelzéséhez.");
      return;
    }
    if (delays[key]) {
      delete delays[key];
      td.classList.remove("delayed");
      td.removeAttribute("data-tooltip");
    } else {
      const now = new Date();
      const msg = `${Math.floor(Math.random() * 20) + 1} percet késik – jelezve: ${now.getHours()}:${String(now.getMinutes()).padStart(2, "0")}`;
      delays[key] = { by: currentUser.email, at: now.toISOString(), msg };
      td.classList.add("delayed");
      td.setAttribute("data-tooltip", msg);
    }
    localStorage.setItem("bp_delays", JSON.stringify(delays));
  }

  // Auth
  document.getElementById("close-auth").onclick = () =>
    authModal.classList.add("hidden");
  document.getElementById("switch-register").onclick = () => {
    const title = document.getElementById("auth-title");
    const submit = document.getElementById("auth-submit");
    if (submit.textContent === "Bejelentkezés") {
      title.textContent = "Regisztráció";
      submit.textContent = "Regisztráció";
    } else {
      title.textContent = "Bejelentkezés";
      submit.textContent = "Bejelentkezés";
    }
  };

  authForm.onsubmit = async (e) => {
    e.preventDefault();
    const email = document.getElementById("email").value.trim();
    const pw = document.getElementById("password").value;
    const submit = document.getElementById("auth-submit").textContent;

    try {
      if (submit === "Regisztráció") {
        // Call register endpoint
        const response = await fetch(`${API_BASE}/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, password: pw }),
        });

        if (!response.ok) {
          const error = await response.json();
          alert(`Regisztráció hiba: ${error.detail || "Hiba"}`);
          return;
        }

        const data = await response.json();
        alert("Regisztráció sikeres! Bejelentkeztünk.");

        // Save token and user
        localStorage.setItem("bp_token", data.access_token);
        currentUser = { email: data.user.email, admin: data.user.admin };
        localStorage.setItem("bp_user", JSON.stringify(currentUser));

        authModal.classList.add("hidden");
        updateAuthState();
      } else {
        // Call login endpoint
        const response = await fetch(`${API_BASE}/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, password: pw }),
        });

        if (!response.ok) {
          const error = await response.json();
          alert(`Bejelentkezés hiba: ${error.detail || "Hiba"}`);
          return;
        }

        const data = await response.json();

        // Save token and user
        localStorage.setItem("bp_token", data.access_token);
        currentUser = { email: data.user.email, admin: data.user.admin };
        localStorage.setItem("bp_user", JSON.stringify(currentUser));

        authModal.classList.add("hidden");
        updateAuthState();

        // ensure schedule shows delay controls immediately after login
        if (dirSelect.value && stopSelect.value) {
          fetchTrips(
            selectedRouteIds.join(","),
            dirSelect.value,
            stopSelect.value,
          );
        }
      }
    } catch (error) {
      console.error("Auth error:", error);
      alert("Hálózati hiba a bejelentkezés során: " + error.message);
    }
  };

  function openAuth() {
    authModal.classList.remove("hidden");
  }

  function updateAuthState() {
    if (currentUser) {
      navLogin.textContent =
        currentUser.email + (currentUser.admin ? " (admin)" : "");
    } else {
      navLogin.textContent = "Bejelentkezés";
    }
    if (currentUser && currentUser.admin) {
      navAdmin.style.display = "inline-block";
    } else {
      navAdmin.style.display = "none";
    }
    // When logged in: hide the auth modal and change login button into logout
    if (currentUser) {
      authModal.classList.add("hidden");
      authModal.style.display = "none";
      navLogin.onclick = () => {
        if (!confirm("Kijelentkezés?")) return;
        currentUser = null;
        localStorage.removeItem("bp_user");
        localStorage.removeItem("bp_token");
        // restore auth modal visibility
        authModal.style.display = "";
        updateAuthState();
        if (dirSelect.value && stopSelect.value) {
          fetchTrips(
            selectedRouteIds.join(","),
            dirSelect.value,
            stopSelect.value,
          );
        }
      };
    } else {
      authModal.style.display = "";
      navLogin.onclick = () => openAuth();
    }
  }

  // Navigation
  navHome.onclick = () => {
    document
      .querySelectorAll(".view")
      .forEach((v) => v.classList.add("hidden"));
    document.getElementById("view-home").classList.remove("hidden");
  };
  navAdmin.onclick = () => {
    if (!(currentUser && currentUser.admin)) {
      alert("Csak adminnak. Jelentkezz be adminként.");
      return;
    }
    document
      .querySelectorAll(".view")
      .forEach((v) => v.classList.add("hidden"));
    viewAdmin.classList.remove("hidden");
    renderAdmin();
  };

  // Admin UI (editable tables)
  function renderAdmin() {
    adminContent.innerHTML = "";
    const tabButtons = document.querySelectorAll(".admin-tabs .tab");
    const active = Array.from(tabButtons).find((b) =>
      b.classList.contains("active"),
    ).dataset.tab;
    const data = {
      routes: sampleRoutes,
      stops: ["Központ", "Főút", "Állomás", "Városliget", "Piac"],
      cities: ["Budapest", "Szeged"],
    };
    const section = document.createElement("div");
    if (active === "routes") {
      const tbl = document.createElement("table");
      tbl.className = "admin-table";
      const header = document.createElement("tr");
      ["ID", "Név", "From", "To"].forEach((h) => {
        const th = document.createElement("th");
        th.textContent = h;
        header.appendChild(th);
      });
      tbl.appendChild(header);
      data.routes.forEach((r) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `<td>${r.id}</td><td contenteditable class="editable">${r.name}</td><td contenteditable class="editable">${r.from}</td><td contenteditable class="editable">${r.to}</td>`;
        tbl.appendChild(tr);
      });
      section.appendChild(tbl);
    } else if (active === "stops") {
      const tbl = document.createElement("table");
      tbl.className = "admin-table";
      data.stops.forEach((s) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `<td contenteditable class="editable">${s}</td>`;
        tbl.appendChild(tr);
      });
      section.appendChild(tbl);
    } else {
      const tbl = document.createElement("table");
      tbl.className = "admin-table";
      data.cities.forEach((c) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `<td contenteditable class="editable">${c}</td>`;
        tbl.appendChild(tr);
      });
      section.appendChild(tbl);
    }
    adminContent.appendChild(section);
    document.querySelectorAll(".admin-tabs .tab").forEach(
      (b) =>
        (b.onclick = () => {
          document
            .querySelectorAll(".tab")
            .forEach((t) => t.classList.remove("active"));
          b.classList.add("active");
          renderAdmin();
        }),
    );
  }

  // init
  window.addEventListener("popstate", () => {
    selectedRouteKeys = [];
    selectedRouteIds = [];
    selectedRouteTokens = [];
    preselectFromPath();
    renderRoutes();
  });

  renderRoutes();
  updateAuthState();
  // expose small helpers (for dev/testing) that need closure access
  try {
    window.bpState = () => ({
      selectedRouteKeys: selectedRouteKeys.slice(),
      selectedRouteIds: selectedRouteIds.slice(),
      selectedRouteTokens: selectedRouteTokens.slice(),
    });
    window.toggleRouteByToken = (token) => {
      const route = availableRoutes.find(
        (r) => getRouteToken(r) === token || getRouteId(r) === token,
      );
      if (route) {
        toggleRouteSelection(route);
        return true;
      }
      return false;
    };
  } catch (e) {
    // ignore in production
  }
})();
