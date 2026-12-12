# Megfigyelhetőség: metrikák, naplók, dashboard, SLI/SLO

## Metrikák (`GET /metrics`, Prometheus formátum)

| Metrika | Típus | Címkék | Mire jó |
|---|---|---|---|
| `busplus_http_requests_total` | counter | method, route (sablon), status | forgalom, hibaarány → rendelkezésre állás SLI |
| `busplus_http_request_duration_seconds` | histogram | method, route | késleltetés, a 0,3 s bucket → latency SLI |
| `busplus_http_requests_in_progress` | gauge | – | telítettség |
| `busplus_delay_reports_total` | counter | – | üzleti forgalom: késésjelzések |
| `busplus_reported_delay_seconds` | histogram | – | a jelentett késések eloszlása, negatív = korai érkezés (üzleti metrika) |
| `busplus_auth_failures_total` | counter | reason | rossz jelszó, lejárt/hamis/hiányzó token |
| `busplus_db_up` | gauge | – | a readiness-ellenőrzés DB-eredménye |
| `busplus_build_info` | gauge | version, environment | melyik verzió fut hol (kiadás és rollback nyoma) |

A `route` címke az útvonal-*sablon* (`/delays/stop/{stop_id:path}`), nem a konkrét URL, így a
kardinalitás korlátos. A Kubernetes-ben a `namespace` címke (busplus-dev / busplus-prod) választja el a
környezeteket. Compose-ban ugyanez a címke `compose` értékkel szerepel, így a szabályok és a dashboard
mindkét helyen változtatás nélkül működnek.

## Naplók

Soronként egy JSON-objektum stdout-ra (`LOG_JSON=true`):

```json
{"ts": "2026-12-12T11:53:54+0000", "level": "INFO", "logger": "busplus.access", "msg": "request",
 "request_id": "ec2eb544c0342d5efb7587a479ca3ba6", "method": "POST", "path": "/delays/report",
 "route": "/delays/report", "status": 201, "duration_ms": 15.2}
```

- A `request_id`-t az nginx generálja (`X-Request-ID`), az API átveszi és visszaküldi a válaszban: egy kérés
  végigkövethető.
- A `/metrics`, `/healthz` és `/readyz` hívások nem kerülnek az access logba (zaj).
- Compose: az Alloy gyűjti a konténernaplókat a Lokiba, a `level` címkével. Grafana → BusPlus dashboard →
  "Naplók" panel, vagy Explore: `{service="api"} | json | status >= 500`.
- Kubernetes: `kubectl -n busplus-prod logs -l app.kubernetes.io/name=busplus-api` (lásd ADR-7).

A terheléses és tesztadatok késései nem egyenletes vagy normális eloszlásúak, hanem a valósághoz
hasonlóan ferdék (`scripts/delay_model.py`): ~15% korai érkezés (−Exp, átlag 60 s, legfeljebb 5 perc), a
többi +Exp eloszlású, vonalanként eltérő átlaggal (75–300 s), 20 percnél levágott hosszú farokkal (a határ fölötti értéket újrahúzza, nem vágja). Mért
eredmény 312 jelzésen: 14,4% korai, medián 85 s, átlagos késés 191 s, p90 441 s, maximum 21 perc.

## Dashboard

`deploy/monitoring/grafana/dashboards/busplus.json`, kódból generálva (`scripts/gen_dashboard.py`).
Compose-ban és Kubernetesben ugyanaz a fájl. Panelek:

- **SLO:** rendelkezésre állás, < 300 ms arány, hibakeret maradék, aktív riasztások
- **Forgalom és hibák:** kérések/s útvonal szerint, 5xx arány a burn rate-tel és az SLO-küszöbbel,
  p50/p95/p99, státuszkódok
- **Alkalmazás:** késésjelentések/perc, jelentett késés medián/p90, elutasított loginok oka, DB elérhetőség,
  futó példányok, futó verziók
- **Naplók** (Loki, compose)

Képernyőképek: `docs/evidence/grafana-dashboard.png`.

## SLI-k és SLO-k

| SLO | SLI (PromQL alap) | Cél | Hibakeret (30 nap) |
|---|---|---|---|
| Rendelkezésre állás | nem 5xx válaszok / összes felhasználói kérés | **99,5%** | 0,5% ≈ 3,6 óra teljes kiesés |
| Késleltetés | 300 ms alatti kérések / összes felhasználói kérés | **95%** | 5% lassú kérés |

*Felhasználói kérés* = minden, kivéve a `/metrics`, `/healthz` és `/readyz` hívásokat. A 4xx nem hiba:
a rendszer helyesen utasít el egy rossz kérést.

**Miért ezek a számok?** A menetrend nem életmentő rendszer, és egy fő üzemelteti (nincs 24/7 ügyelet).
99,9% havi 43 perc kiesést engedne, ami egyetlen DB-újraindulással vagy egy rosszul sikerült
visszaállítással elfogyna. A 99,5% reális, és még jelent valamit. A 300 ms az a határ, ami alatt a
menetrendtábla azonnalinak hat. A mért p95 terhelés alatt jóval ez alatt van (`docs/evidence/slo-report.md`).

**Felvételi szabályok** (`deploy/monitoring/rules/busplus-slo.rules.yml`):
`busplus:error_ratio:rate{5m,30m,1h,6h}`, `busplus:latency_good_ratio:rate{5m,30m}`,
`busplus:latency_p95_seconds:5m`, `busplus:requests:rate5m`.

**Riasztások** (multi-window, multi-burn-rate, Google SRE Workbook 5. fejezet):

| Riasztás | Feltétel | Súlyosság |
|---|---|---|
| BusplusErrorBudgetFastBurn | 1 h és 5 m hibaarány > 14,4 × 0,5% | page |
| BusplusErrorBudgetSlowBurn | 6 h és 30 m hibaarány > 6 × 0,5% | ticket |
| BusplusLatencySLOBreach | 30 m alatt < 95% a 300 ms alatti | ticket |
| BusplusApiDown | `up == 0` 1 percig | page |
| BusplusDatabaseDown | `busplus_db_up == 0` 1 percig | page |

Mindegyikhez van runbook: [runbook.md](runbook.md).

## Bizonyítékok

- `docs/evidence/slo-report.md`: SLI-értékek terhelés után, a Prometheusból lekérdezve (`scripts/slo_report.py`)
- `docs/evidence/prometheus-rules.txt`: a betöltött szabályok és riasztások állapota
- `docs/evidence/grafana-dashboard.png`: a dashboard terhelés alatt
- CI `e2e` job: a smoke teszt után ellenőrzi, hogy a felvételi szabály valódi forgalomból ad értéket
