# Architektúra

## A rendszer

A BusPlus Szeged buszmenetrendjét mutatja (a DAKK nyilvános GTFS-adataiból), és a bejelentkezett
felhasználók jelezhetik, ha egy busz késik. A késésjelzésekből a rendszer járatonként, vonalanként és
megállónként statisztikát számol. A menetrend táblázatában a jelzett indulások pirosan jelennek meg.

| Követelmény | Megvalósítás |
|---|---|
| Felhasználói / API belépési pont | Webes UI (nginx), REST API (FastAPI, OpenAPI: `/docs`), JWT-hitelesítés |
| Tartós adattárolás | PostgreSQL (GTFS-menetrend, felhasználók, késésjelzések), PVC-n, mentéssel |
| Kiegészítő feldolgozás / integráció | GTFS-import (külső nyílt adat, ZIP → 8 tábla, ~320 ezer sor); menetrend-számítás a `calendar` + `calendar_dates` szabályaiból (éjfél utáni `25:10:00` időpontokkal együtt); késés-aggregálás; időzóna-kezelés (Europe/Budapest) |
| Nem csak CRUD | Aznap közlekedő járatok számítása, irányok a leggyakoribb célállomással, késés = szerveridő − menetrend helyi időben |

## Komponensek

```mermaid
flowchart LR
  user([Felhasználó<br/>böngésző]) -->|HTTP :8080 / NodePort| web
  subgraph ns[namespace: busplus-dev / busplus-prod]
    web[busplus-web<br/>nginx: statikus UI<br/>+ /api proxy] -->|/api/* → :8000| api
    api[busplus-api<br/>FastAPI, 1-2 replika<br/>/healthz /readyz /metrics] -->|asyncpg pool| db[(PostgreSQL 19<br/>StatefulSet + PVC)]
    seed[[seed Job<br/>GTFS import<br/>Argo sync hook]] --> db
    backup[[backup CronJob<br/>+ deploy előtti mentés]] -->|pg_dump| pvc[(backups PVC)]
    backup --> db
  end
  gtfs[(GTFS ZIP<br/>Szeged)] -.-> seed
  subgraph mon[namespace: monitoring]
    prom[Prometheus<br/>SLO szabályok, riasztások] --> graf[Grafana<br/>dashboard]
  end
  prom -->|ServiceMonitor scrape| api
  subgraph argocd[namespace: argocd]
    argo[Argo CD]
  end
  git[(GitHub repo<br/>deploy/ = kívánt állapot)] -->|pull, sync| argo
  argo -->|apply| ns
  argo -->|apply| mon
  ci[GitHub Actions<br/>CI + release] -->|image push| ghcr[(GHCR)]
  ci -->|deploy commit| git
  ghcr -->|image pull| ns
```

**Kérés útja:** böngésző → nginx (`X-Request-ID`) → API (JSON napló ugyanazzal a request ID-val,
metrika útvonal-sablon szerint) → PostgreSQL (közös connection pool, `pool_pre_ping`, így a DB újraindulását
is túléli).

**Egészség-végpontok:** a `/healthz` (liveness) szándékosan nem nézi a DB-t, mert az API újraindítása
nem javítja meg az adatbázist. A `/readyz` (readiness) `SELECT 1`-et futtat 2 s timeouttal: ha a DB nem
elérhető, a pod kikerül a Service mögül, és a `busplus_db_up` metrika 0 lesz.

## Kód és repository

```
backend/app/           FastAPI alkalmazás
  config.py            környezeti változókból jövő beállítások (12-factor), titok-ellenőrzés
  observability.py     JSON-napló, Prometheus-metrikák, request-middleware
  db/session.py        közös engine + pool, get_session dependency
  db/models/           GTFS + users + lates SQLAlchemy modellek
  routers/             users (auth), bus_management (menetrend), late (késések), admin
backend/scripts/       GTFS-import (zip_to_db.py) + a szegedi feed
frontend/              statikus UI + nginx-konfig + Dockerfile
tests/                 pytest: felhasználói folyamatok, hibautak, admin, ops, GTFS-import
deploy/base, overlays/ Kubernetes-manifestek (Kustomize), dev és prod
deploy/argocd/         Argo CD: root app, AppProject, alkalmazások
deploy/monitoring/     Prometheus-szabályok, Grafana-dashboard, ServiceMonitor (compose + k8s)
deploy/kind/           helyi cluster definíció
scripts/               smoke és terheléses teszt, mentés/visszaállítás, k8s bootstrap, drillek, CI-segédek
.github/workflows/     ci.yml, release.yml, rollback.yml
docs/                  ez a dokumentáció + docs/evidence (bizonyítékok)
```

## Felhasználói folyamatok

Részletesen, a hozzájuk tartozó automatizált ellenőrzésekkel: [user-flows.md](user-flows.md).

1. **Vendég menetrendet néz:** vonal → irány → megálló → aznapi indulások.
2. **Regisztrált felhasználó késést jelez:** regisztráció → login → jelzés → megjelenik a táblázatban és a statisztikában.
3. **Hiba- és helyreállítási út:** lejárt vagy hamis token, rossz jelszó, nem létező járat → érthető 4xx, a
   felhasználó újra bejelentkezik vagy javít; üzemeltetési oldalon DB-kiesés → 503 readiness, öngyógyulás;
   adatvesztés → visszaállítás mentésből.
4. **Admin:** megállók, vonalak és üzemeltetők kezelése (401 bejelentkezés nélkül, 403 nem-adminnak).

## Döntések

Lásd [decisions.md](decisions.md) (ADR-1 … ADR-9).
