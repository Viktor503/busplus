"""End-to-end smoke test against a running deployment (stdlib only).

    python scripts/smoke_test.py http://127.0.0.1:8080/api

Walks the three documented user flows through the real stack (nginx -> API ->
PostgreSQL with the real Szeged GTFS data). Used by CI after `docker compose up`
and after every Kubernetes deployment. Exit code 0 = all flows work.
"""

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import UTC, datetime, timedelta

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080/api").rstrip("/")


def call(method, path, body=None, token=None, form=False):
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        if form:
            data = urllib.parse.urlencode(body).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=10) as r:  # noqa: S310
            return r.status, json.loads(r.read() or "null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or "null")


def check(name, cond, detail=""):
    print(f"[{'OK' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail and not cond else ""))
    if not cond:
        sys.exit(1)


def wait_ready(timeout=240):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            status, body = call("GET", "/readyz")
            if status == 200:
                return
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(2)
    check("API ready", False, f"not ready after {timeout}s")


def main():
    print(f"Smoke test against {BASE}")
    wait_ready()

    # Flow 1: guest browses the timetable.
    status, routes = call("GET", "/bus-management/")
    check("route list", status == 200 and len(routes) > 0, f"{status} {routes!r:.200}")
    route = routes[0]["route_id"]
    status, directions = call("GET", f"/bus-management/{route}")
    check("directions of a route", status == 200 and len(directions) > 0)
    direction = directions[0]["direction_id"]
    status, (stops, _) = call("GET", f"/bus-management/{route}?direction_id={direction}")
    check("stops in a direction", status == 200 and len(stops) > 0)
    stop = stops[0]["stop_id"]
    status, departures = call("GET", f"/bus-management/{route}?direction_id={direction}&stop_id={stop}")
    check("departures today", status == 200 and isinstance(departures, list))

    # Flow 3 (error path) first: reporting without login is refused...
    trip = departures[0]["trip_id"] if departures else None
    report = {
        "trip_id": trip or "x",
        "route_id": route,
        "stop_id": stop,
        # Planned two minutes ago (UTC, timezone-aware; the API converts it to
        # Budapest time): a valid 120 s delay in every environment.
        "planned_arrival": (datetime.now(UTC) - timedelta(minutes=2)).isoformat(),
    }
    status, _ = call("POST", "/delays/report", report)
    check("report without login is refused (401)", status == 401)

    # Flow 2: register, log in, report, see it aggregated.
    email, password = f"smoke-{uuid.uuid4().hex[:8]}@example.com", "smoke-pass-123"
    status, _ = call("POST", "/register", {"email": email, "password": password})
    check("register", status == 200)
    status, body = call("POST", "/login", {"username": email, "password": password}, form=True)
    check("login", status == 200)
    token = body["access_token"]
    status, _ = call("POST", "/login/json", {"email": email, "password": "wrong"})
    check("wrong password is refused (401)", status == 401)

    if trip:
        status, created = call("POST", "/delays/report", report, token=token)
        check("report a delay", status == 201, f"{status} {created}")
        status, agg = call("GET", f"/delays/aggregate/trip/{trip}")
        check("report counted in aggregate", status == 200 and agg["count"] >= 1)
    else:
        print("[SKIP] no departures today for the first stop; delay report not exercised")
    status, _ = call("POST", "/delays/report", {**report, "trip_id": "no-such-trip"}, token=token)
    check("unknown trip is a 404, not a 500", status == 404)

    print("All smoke checks passed.")


if __name__ == "__main__":
    main()
