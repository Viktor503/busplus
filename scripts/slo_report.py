"""Print the current SLI/SLO status from Prometheus as Markdown.

    python scripts/slo_report.py http://127.0.0.1:9090 [window]

window defaults to 1h (any PromQL duration). Used for docs/evidence/slo-report.md.
"""

import json
import sys
import urllib.parse
import urllib.request
from datetime import UTC, datetime

PROM = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:9090").rstrip("/")
WINDOW = sys.argv[2] if len(sys.argv) > 2 else "1h"
USER = 'route!~"/metrics|/healthz|/readyz"'


def query(expr: str) -> list:
    url = f"{PROM}/api/v1/query?" + urllib.parse.urlencode({"query": expr})
    with urllib.request.urlopen(url, timeout=10) as r:  # noqa: S310
        return json.load(r)["data"]["result"]


def by_ns(expr: str) -> dict[str, float]:
    return {s["metric"].get("namespace", "-"): float(s["value"][1]) for s in query(expr)}


def main() -> None:
    total = by_ns(f"sum by (namespace) (increase(busplus_http_requests_total{{{USER}}}[{WINDOW}]))")
    errors = by_ns(
        f'sum by (namespace) (increase(busplus_http_requests_total{{{USER},status=~"5.."}}[{WINDOW}]))'
    )
    fast = by_ns(
        f'sum by (namespace) (increase(busplus_http_request_duration_seconds_bucket{{{USER},le="0.3"}}[{WINDOW}]))'
    )
    count = by_ns(
        f"sum by (namespace) (increase(busplus_http_request_duration_seconds_count{{{USER}}}[{WINDOW}]))"
    )
    p95 = by_ns(
        "histogram_quantile(0.95, sum by (namespace, le) "
        f"(rate(busplus_http_request_duration_seconds_bucket{{{USER}}}[{WINDOW}])))"
    )
    reports = by_ns(f"sum by (namespace) (increase(busplus_delay_reports_total[{WINDOW}]))")
    alerts = query('ALERTS{alertname=~"Busplus.*",alertstate="firing"}')

    print(f"# SLO report - window {WINDOW}, generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC\n")
    print(f"Source: {PROM}\n")
    print(
        "| Environment | Requests | 5xx | Availability (SLO 99.5%) | Error budget left | "
        "< 300 ms (SLO 95%) | p95 latency | Delay reports |"
    )
    print("|---|---|---|---|---|---|---|---|")
    for ns in sorted(total):
        t, e = total[ns], errors.get(ns, 0.0)
        avail = 1 - e / t if t else float("nan")
        budget = 1 - (e / t) / 0.005 if t else float("nan")
        lat = fast.get(ns, 0) / count[ns] if count.get(ns) else float("nan")
        ok_a = "OK" if avail >= 0.995 else "BREACH"
        ok_l = "OK" if lat >= 0.95 else "BREACH"
        print(
            f"| {ns} | {t:.0f} | {e:.0f} | {avail:.3%} {ok_a} | {budget:.1%} | {lat:.2%} {ok_l} | "
            f"{p95.get(ns, float('nan')) * 1000:.0f} ms | {reports.get(ns, 0):.0f} |"
        )
    print(f"\nFiring BusPlus alerts: {len(alerts)}")
    for a in alerts:
        print(f"- {a['metric']['alertname']} ({a['metric'].get('namespace', '')})")


if __name__ == "__main__":
    main()
