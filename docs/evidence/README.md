# Bizonyítékok

Minden fájl tényleges futás kimenete (2026-12-12). A futtató parancs vagy szkript mellette van, így
bármelyik megismételhető.

| Fájl | Mit bizonyít | Hogyan készült |
|---|---|---|
| [pytest.txt](pytest.txt) | 38 teszt zöld, 85% lefedettség, valódi PostgreSQL-lel | `uv run pytest -v --cov` |
| [security-scan.txt](security-scan.txt) | gitleaks (history): 0; Trivy: 0 javítható HIGH/CRITICAL (uv.lock, mindkét image), 0 HIGH misconfig; kubeconform: minden manifest érvényes; actionlint: tiszta | ugyanazok az eszközök és verziók, mint a CI-ban |
| [rollback-drill.txt](rollback-drill.txt) | egy induláskor összeomló release prodba kerül: a rollout megáll, a régi podok kiszolgálnak, `rollout undo` → **0 hibás kérés 13 371-ből** | `scripts/drills/rollback-drill.sh` (kind, busplus-prod) |
| [backup-restore-drill.txt](backup-restore-drill.txt) | adatvesztés (users + lates törölve) → visszaállítás a legutóbbi mentésből, a sorszámok egyeznek, RTO ≈ 16 s | `scripts/drills/backup-restore-drill.sh` (kind, busplus-dev) |
| [failure-drill.txt](failure-drill.txt) | API pod kill terhelés alatt: 0 hiba 5373 kérésből; DB pod kill: 2 hibás kérés 3907-ből, az API nem indul újra, magától helyreáll | `scripts/drills/failure-drill.sh` (kind, busplus-prod) |
| [alerting-drill.txt](alerting-drill.txt) | DB-leállás → `BusplusDatabaseDown` pending → firing (1 perc), majd a DB visszaindítása után feloldódik | compose, kézi lépések a fájlban |
| [load-test-compose.txt](load-test-compose.txt) | 240 s, 16 294 kérés, 100% siker | `scripts/load_test.py --seconds 240` |
| [load-test-db-outage.txt](load-test-db-outage.txt) | a riasztás-próba alatti terhelés: 6 percből 2 perc DB-kiesés → 99,36% siker. A kérések a kiesés alatt lógtak (70 kliens-timeout) → ebből lett a fail-fast javítás | `scripts/load_test.py --seconds 360` |
| [db-outage-fail-fast.txt](db-outage-fail-fast.txt) | a javítás után leállt DB mellett a kérés 3 s alatt hibával tér vissza (nem lóg), a DB visszajötte után azonnal 200 | `curl` a compose stack ellen |
| [slo-report.md](slo-report.md) | SLI-k terhelés után: 100% rendelkezésre állás, 100% < 300 ms, p95 21 ms | `scripts/slo_report.py http://127.0.0.1:9090 10m` |
| [prometheus-rules.txt](prometheus-rules.txt) | a 8 felvételi szabály és az 5 riasztás betöltve, `health=ok` | Prometheus `/api/v1/rules` |
| [grafana-dashboard.png](grafana-dashboard.png) | a dashboard valódi forgalommal és a DB-kieséssel: a hibaarány átlépi a 0,5%-os küszöböt, a hibakeretből 62% maradt, a riasztás tüske, a p99 kiugrás és a "DB elérhető" kiesés is látszik | headless Chrome, Grafana kiosk mód |

A CI-futások (tesztriport, coverage, SBOM-artifactok, Trivy SARIF a Security fülön) és a GitHub Release-ek
a GitHub Actions felületén érhetők el: https://github.com/Viktor503/busplus/actions
