// Behind nginx (docker compose, Kubernetes) the API is same-origin under /api.
// The Python dev server on :5173 has no proxy, so it calls uvicorn directly.
export const API_BASE =
  window.location.port === "5173" ? "http://127.0.0.1:8000" : "/api";

// Timezone of the GTFS feed; planned departure times are local to it.
export const FEED_TZ = "Europe/Budapest";
