"""Generate the Grafana dashboard (dashboard as code).

    python scripts/gen_dashboard.py   # writes deploy/monitoring/grafana/dashboards/busplus.json

CI regenerates it and fails if the committed JSON differs.
"""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "deploy/monitoring/grafana/dashboards/busplus.json"
USER = 'route!~"/metrics|/healthz|/readyz",namespace=~"$namespace"'
PROM = {"type": "prometheus", "uid": "prometheus"}
LOKI = {"type": "loki", "uid": "loki"}

_panels: list[dict] = []
_next_id = 1


def panel(kind, title, targets, x, y, w, h, unit=None, desc="", **extra):
    global _next_id
    p = {
        "id": _next_id,
        "type": kind,
        "title": title,
        "description": desc,
        "datasource": targets[0].get("datasource", PROM),
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": [{"refId": chr(65 + i), **t} for i, t in enumerate(targets)],
        "fieldConfig": {"defaults": {}, "overrides": []},
        "options": {},
    }
    if unit:
        p["fieldConfig"]["defaults"]["unit"] = unit
    for k, v in extra.items():
        if k == "defaults":
            p["fieldConfig"]["defaults"].update(v)
        else:
            p[k] = v
    _next_id += 1
    _panels.append(p)


def q(expr, legend=""):
    return {"datasource": PROM, "expr": expr, "legendFormat": legend}


def thresholds(*steps):
    return {
        "thresholds": {
            "mode": "absolute",
            "steps": [{"color": c, "value": v} for v, c in steps],
        },
        "color": {"mode": "thresholds"},
    }


def row(title, y):
    global _next_id
    _panels.append(
        {
            "id": _next_id,
            "type": "row",
            "title": title,
            "collapsed": False,
            "gridPos": {"x": 0, "y": y, "w": 24, "h": 1},
        }
    )
    _next_id += 1


row("SLO (a kiválasztott időtartamra)", 0)
panel(
    "stat",
    "Rendelkezésre állás (SLI)",
    [
        q(
            f'1 - ((sum(increase(busplus_http_requests_total{{{USER},status=~"5.."}}[$__range])) or vector(0)) '
            f"/ sum(increase(busplus_http_requests_total{{{USER}}}[$__range])))"
        )
    ],
    0,
    1,
    6,
    5,
    unit="percentunit",
    desc="Nem 5xx válaszok aránya. SLO: 99,5%.",
    defaults={**thresholds((None, "red"), (0.995, "green")), "decimals": 3},
)
panel(
    "stat",
    "Késleltetés: < 300 ms arány (SLI)",
    [
        q(
            f'sum(increase(busplus_http_request_duration_seconds_bucket{{{USER},le="0.3"}}[$__range])) '
            f"/ sum(increase(busplus_http_request_duration_seconds_count{{{USER}}}[$__range]))"
        )
    ],
    6,
    1,
    6,
    5,
    unit="percentunit",
    desc="300 ms alatt kiszolgált kérések aránya. SLO: 95%.",
    defaults={**thresholds((None, "red"), (0.95, "green")), "decimals": 2},
)
panel(
    "stat",
    "Hibakeret maradék",
    [
        q(
            f'1 - (((sum(increase(busplus_http_requests_total{{{USER},status=~"5.."}}[$__range])) or vector(0)) '
            f"/ sum(increase(busplus_http_requests_total{{{USER}}}[$__range]))) / 0.005)"
        )
    ],
    12,
    1,
    6,
    5,
    unit="percentunit",
    desc="A 0,5%-os hibakeretből mennyi maradt az időszakban (negatív = túllépve).",
    defaults={**thresholds((None, "red"), (0.25, "orange"), (0.5, "green")), "decimals": 1},
)
panel(
    "stat",
    "Aktív riasztások",
    [q('count(ALERTS{alertname=~"Busplus.*",alertstate="firing"}) or vector(0)')],
    18,
    1,
    6,
    5,
    defaults=thresholds((None, "green"), (1, "red")),
)

row("Forgalom és hibák", 6)
panel(
    "timeseries",
    "Kérések / s útvonal szerint",
    [q(f"sum by (route) (rate(busplus_http_requests_total{{{USER}}}[1m]))", "{{route}}")],
    0,
    7,
    12,
    8,
    unit="reqps",
)
panel(
    "timeseries",
    "Hibaarány (5xx) és burn rate",
    [
        q('busplus:error_ratio:rate5m{namespace=~"$namespace"}', "5m {{namespace}}"),
        q('busplus:error_ratio:rate1h{namespace=~"$namespace"}', "1h {{namespace}}"),
        q("vector(0.005)", "SLO küszöb (0,5%)"),
    ],
    12,
    7,
    12,
    8,
    unit="percentunit",
)
panel(
    "timeseries",
    "Késleltetés p50 / p95 / p99",
    [
        q(
            f"histogram_quantile({p}, sum by (le) (rate(busplus_http_request_duration_seconds_bucket{{{USER}}}[5m])))",
            f"p{int(p * 100)}",
        )
        for p in (0.5, 0.95, 0.99)
    ],
    0,
    15,
    12,
    8,
    unit="s",
)
panel(
    "timeseries",
    "Válaszok státuszkód szerint",
    [q(f"sum by (status) (rate(busplus_http_requests_total{{{USER}}}[1m]))", "{{status}}")],
    12,
    15,
    12,
    8,
    unit="reqps",
)

row("Alkalmazás", 23)
panel(
    "timeseries",
    "Késésjelentések / perc",
    [q('sum(rate(busplus_delay_reports_total{namespace=~"$namespace"}[5m])) * 60', "jelentés/perc")],
    0,
    24,
    8,
    7,
)
panel(
    "timeseries",
    "Jelentett késés medián / p90",
    [
        q(
            f'histogram_quantile({p}, sum by (le) (rate(busplus_reported_delay_seconds_bucket{{namespace=~"$namespace"}}[15m])))',
            f"p{int(p * 100)}",
        )
        for p in (0.5, 0.9)
    ],
    8,
    24,
    8,
    7,
    unit="s",
)
panel(
    "timeseries",
    "Elutasított bejelentkezések oka szerint",
    [
        q(
            'sum by (reason) (rate(busplus_auth_failures_total{namespace=~"$namespace"}[5m])) * 60',
            "{{reason}}",
        )
    ],
    16,
    24,
    8,
    7,
)
panel(
    "stat",
    "Adatbázis elérhető",
    [q('min(busplus_db_up{namespace=~"$namespace"})')],
    0,
    31,
    4,
    5,
    defaults={
        **thresholds((None, "red"), (1, "green")),
        "mappings": [{"type": "value", "options": {"0": {"text": "NEM"}, "1": {"text": "IGEN"}}}],
    },
)
panel(
    "stat",
    "Futó API példányok",
    [q('count(up{job="busplus-api",namespace=~"$namespace"} == 1)')],
    4,
    31,
    4,
    5,
)
panel(
    "table",
    "Futó verziók (kiadás / visszaállítás nyoma)",
    [
        {
            **q('count by (namespace, version, environment) (busplus_build_info{namespace=~"$namespace"})'),
            "format": "table",
            "instant": True,
        }
    ],
    8,
    31,
    16,
    5,
)

row("Naplók (Loki, docker compose)", 36)
panel(
    "logs",
    "API naplók (JSON)",
    [{"datasource": LOKI, "expr": '{service="api"} | json'}],
    0,
    37,
    24,
    10,
    options={"showTime": True, "wrapLogMessage": True, "sortOrder": "Descending"},
)

dashboard = {
    "uid": "busplus-overview",
    "title": "BusPlus – áttekintés és SLO",
    "tags": ["busplus", "slo"],
    "timezone": "browser",
    "schemaVersion": 39,
    "version": 1,
    "refresh": "30s",
    "time": {"from": "now-1h", "to": "now"},
    "templating": {
        "list": [
            {
                "name": "namespace",
                "label": "Környezet",
                "type": "query",
                "datasource": PROM,
                "query": "label_values(busplus_build_info, namespace)",
                "includeAll": True,
                "multi": True,
                "current": {"text": "All", "value": "$__all"},
                "refresh": 2,
            }
        ]
    },
    "panels": _panels,
}

if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dashboard, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")
