export function getRouteId(route) {
  return String(route?.route_id || route?.id || route?.name || "");
}

export function getRouteToken(route) {
  return String(route?.route_short_name || getRouteId(route));
}

export function getRouteKey(route) {
  return String(route?.__uiKey || getRouteId(route));
}

export function getRouteById(routes, routeId) {
  const normalizedId = String(routeId || "");
  return (
    (Array.isArray(routes)
      ? routes.find((route) => getRouteId(route) === normalizedId)
      : null) || null
  );
}

export function getSelectedRoutes(
  routes,
  selectedRouteKeys,
  selectedRouteTokens,
  selectedRouteIds,
) {
  const availableRoutes = Array.isArray(routes) ? routes : [];

  if (selectedRouteKeys.length > 0) {
    return availableRoutes.filter((route) =>
      selectedRouteKeys.includes(getRouteKey(route)),
    );
  }

  if (selectedRouteTokens.length > 0 || selectedRouteIds.length > 0) {
    return availableRoutes.filter((route) => {
      const id = getRouteId(route);
      const token = getRouteToken(route);
      return (
        selectedRouteIds.includes(id) || selectedRouteTokens.includes(token)
      );
    });
  }

  return [];
}

export function getCurrentPath() {
  const path = decodeURIComponent(window.location.pathname || "/");
  return path.replace(/\/+$/, "") || "/";
}

export function isTablesRoute(path = getCurrentPath()) {
  return path === "/tables" || path.startsWith("/tables/");
}

export function readPathTokens(path = getCurrentPath()) {
  if (path === "/") return [];

  let segment = "";
  if (path === "/tables") {
    segment = "";
  } else if (path.startsWith("/tables/")) {
    segment = path.slice("/tables/".length).trim();
  } else {
    segment = path.replace(/^\/+/, "").trim();
  }

  if (!segment) return [];
  return segment
    .split(",")
    .map((value) => value.trim())
    .filter(Boolean);
}

export function preselectFromPath(routes, selectedRouteTokens) {
  const tokens = readPathTokens();
  if (tokens.length === 0) return false;

  const matched = [];
  (Array.isArray(routes) ? routes : []).forEach((route) => {
    const token = getRouteToken(route);
    if (tokens.includes(token)) {
      matched.push(route);
    }
  });

  if (matched.length === 0) return false;
  selectedRouteTokens.splice(
    0,
    selectedRouteTokens.length,
    ...matched.map((route) => getRouteToken(route)),
  );
  return matched.map((route) => getRouteKey(route));
}

export function updatePathFromSelection(selectedRouteTokens) {
  if (!isTablesRoute()) return;
  if (!selectedRouteTokens || selectedRouteTokens.length === 0) {
    history.replaceState({}, "", "/");
    return;
  }

  const path = `/tables/${selectedRouteTokens.map(encodeURIComponent).join(",")}`;
  history.replaceState({}, "", path);
}
