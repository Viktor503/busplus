"""Steady synthetic traffic with an availability tally (stdlib only).

    python scripts/load_test.py http://127.0.0.1:8080/api --seconds 120 --workers 4

Mimics real users: browse the timetable, sometimes report an arrival with a
delay from scripts/delay_model.py (skewed: mostly a little late, a few early,
a long late tail).
Prints per-second failures and a final success ratio, so it doubles as the
availability probe during rollouts, pod kills and restores (docs/evidence).
"""

import argparse
import json
import random
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta

from delay_model import route_mean_late, sample_delay  # scripts/ is on sys.path when run directly


def request(base, method, path, body=None, token=None, timeout=5):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
            return r.status, json.loads(r.read() or "null")
    except urllib.error.HTTPError as e:
        return e.code, None
    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError):
        return 0, None  # connection-level failure


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="http://127.0.0.1:8080/api")
    ap.add_argument("--seconds", type=int, default=60)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--report-ratio", type=float, default=0.1)
    args = ap.parse_args()
    base = args.base.rstrip("/")

    status, routes = request(base, "GET", "/bus-management/")
    if status != 200:
        raise SystemExit(f"API not reachable: {status}")
    route_ids = [r["route_id"] for r in routes]
    rng = random.Random()
    route_late = {r: route_mean_late(rng) for r in route_ids}  # some lines are worse

    stats: Counter = Counter()
    per_second: Counter = Counter()
    lock = threading.Lock()
    stop_at = time.time() + args.seconds

    def record(status):
        ok = 200 <= status < 500  # 4xx is a correct answer to a bad request
        with lock:
            stats["ok" if ok else "fail"] += 1
            stats[f"status_{status}"] += 1
            if not ok:
                per_second[int(time.time())] += 1

    def worker():
        email = f"load-{uuid.uuid4().hex[:8]}@example.com"
        s, body = request(base, "POST", "/register", {"email": email, "password": "load-pass-123"})
        record(s)
        token = body["access_token"] if body else None
        while time.time() < stop_at:
            route = random.choice(route_ids)
            s, dirs = request(base, "GET", f"/bus-management/{route}")
            record(s)
            if not dirs:
                time.sleep(0.5)  # back off while the API is failing
                continue
            d = random.choice(dirs)["direction_id"]
            s, res = request(base, "GET", f"/bus-management/{route}?direction_id={d}")
            record(s)
            if not res or not res[0]:
                continue
            stop = random.choice(res[0])["stop_id"]
            s, deps = request(base, "GET", f"/bus-management/{route}?direction_id={d}&stop_id={stop}")
            record(s)
            s, _ = request(base, "GET", f"/delays/stop/{stop}?route_ids={route}")
            record(s)
            if deps and token and random.random() < args.report_ratio:
                # "The bus arrives now" with a delay drawn from the realistic
                # model, so planned = now - delay. Works in prod too (/report).
                dep = random.choice(deps)
                delay = sample_delay(rng, route_late[route])
                planned = datetime.now(UTC) - timedelta(seconds=delay)
                s, _ = request(
                    base,
                    "POST",
                    "/delays/report",
                    {
                        "trip_id": dep["trip_id"],
                        "route_id": route,
                        "stop_id": stop,
                        "planned_arrival": planned.isoformat(),
                    },
                    token=token,
                )
                record(s)
            time.sleep(random.uniform(0.05, 0.2))

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(args.workers)]
    start = time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    total = stats["ok"] + stats["fail"]
    print(f"duration      {time.time() - start:.0f}s")
    print(f"requests      {total}  ({total / max(time.time() - start, 1):.1f}/s)")
    print(f"failed        {stats['fail']}  (5xx or connection error)")
    print(f"success ratio {stats['ok'] / max(total, 1):.4%}")
    print(
        "status codes  "
        + ", ".join(f"{k[7:]}={v}" for k, v in sorted(stats.items()) if k.startswith("status_"))
    )
    if per_second:
        first = min(per_second)
        print(
            "failures/s    "
            + ", ".join(f"t+{s - int(start)}s:{n}" for s, n in sorted(per_second.items()))
            + f"  (window {max(per_second) - first + 1}s)"
        )


if __name__ == "__main__":
    main()
