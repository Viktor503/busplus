# BusPlus

Szeged buszmenetrendje (nyílt GTFS-adat) közösségi késésjelzéssel: a vendég menetrendet böngész, a
regisztrált felhasználó jelzi, ha a busz késik, és a rendszer járatonként, vonalanként és megállónként
statisztikát számol. FastAPI + PostgreSQL + nginx. Futtatható docker compose-zal, illetve Kubernetesen
Argo CD-vel, GitOps módon.

[![CI](https://github.com/Viktor503/busplus/actions/workflows/ci.yml/badge.svg)](https://github.com/Viktor503/busplus/actions/workflows/ci.yml)
[![Release](https://github.com/Viktor503/busplus/actions/workflows/release.yml/badge.svg)](https://github.com/Viktor503/busplus/actions/workflows/release.yml)

| Dokumentum | Tartalom |
|---|---|
| [docs/architecture.md](docs/architecture.md) | komponensek, adatfolyam, repo-szerkezet |
| [docs/decisions.md](docs/decisions.md) | architektúra-döntések indoklással (ADR-1…9) |
| [docs/user-flows.md](docs/user-flows.md) | a felhasználói folyamatok és az őket ellenőrző tesztek |
| [docs/observability.md](docs/observability.md) | metrikák, naplók, dashboard, SLI/SLO, riasztások |
| [docs/runbook.md](docs/runbook.md) | kiadás, visszaállítás, mentés, riasztás-kezelés |
| [docs/security.md](docs/security.md) | titokkezelés, szkennelés, SBOM, hardening |
| [docs/ai-usage.md](docs/ai-usage.md) | az AI-használat és szakmai ellenőrzése |
| [docs/evidence/](docs/evidence/) | bizonyítékok: tesztek, szkennelés, drillek, SLO-riport, dashboard |

---

## 1. Gyorsindítás (tiszta gépen, ~3 perc)

Előfeltétel: **Docker** (Compose v2) és **git**. Python sem kell hozzá.

```bash
git clone https://github.com/Viktor503/busplus.git && cd busplus
cp .env.example .env          # állíts be saját értékeket (lásd a fájl tetejét)
docker compose up -d --build  # db → seed (GTFS-import) → api → web, + Prometheus, Loki, Grafana
python3 scripts/smoke_test.py http://127.0.0.1:8080/api   # 11 ellenőrzés a teljes rendszeren
```

| Szolgáltatás | URL |
|---|---|
| Webes felület | http://127.0.0.1:8080 |
| API + Swagger | http://127.0.0.1:8000/docs (a portot az `API_PORT` állítja) |
| Grafana (BusPlus dashboard, anonim nézet) | http://127.0.0.1:3000 |
| Prometheus | http://127.0.0.1:9090 |

Admin felhasználó: `uv run python scripts/create_admin_user.py` (a `.env`-beli `DB_URL`-lel a compose adatbázisához kapcsolódik, lásd 2.).
Forgalom a dashboardhoz: `python3 scripts/load_test.py --seconds 120`. Leállítás: `docker compose down`
(adatokkal együtt: `down -v`).

## 2. Fejlesztés helyben

Előfeltétel: [uv](https://docs.astral.sh/uv/). A Python-verziót (`.python-version`) és a függőségeket
(`uv.lock`) a uv rögzíti.

```bash
uv sync                                   # .venv a lock fájlból
docker compose up -d db                   # csak az adatbázis
uv run python -m backend.scripts.zip_to_db  # séma + GTFS-import (idempotens; --reset újratölt)
uv run uvicorn backend.app.main:app --reload
cd frontend && python3 dev_server.py      # http://127.0.0.1:5173 → közvetlenül az API-t hívja
```

**Tesztek** (eldobható `busplus_test` adatbázist hoz létre ugyanabban a Postgresben):

```bash
TEST_DB_URL=postgresql+asyncpg://busplus:<jelszó>@localhost:5432/busplus_test uv run pytest --cov
uv run ruff check . && uv run ruff format --check .
```

## 3. Kubernetes + GitOps (kind, Argo CD)

Előfeltétel: Docker, [kind](https://kind.sigs.k8s.io/) v0.33, kubectl.

```bash
scripts/k8s/bootstrap.sh
```

A szkript idempotens. Létrehozza a clustert (`deploy/kind/cluster.yaml`), telepíti a rögzített verziójú
Argo CD-t, a clusterben generál secreteket (`scripts/k8s/create-secrets.sh`), és alkalmazza a root
Applicationt. Innentől **Argo CD a Gitből** telepít mindent: `busplus-dev`, `busplus-prod`, monitoring
(kube-prometheus-stack + a BusPlus szabályai és dashboardja).

| | URL |
|---|---|
| dev | http://127.0.0.1:30080 |
| prod | http://127.0.0.1:30081 |
| Grafana | http://127.0.0.1:30300 |
| Argo CD | https://127.0.0.1:30443 (`admin`, jelszó: lásd a szkript kimenetét) |

> A GHCR-csomagoknak (busplus-api, busplus-web) **publikusnak** kell lenniük, hogy a cluster le tudja
> húzni őket (GitHub → Packages → Package settings → Change visibility). Registry nélkül, a saját munkapéldányból:
> `scripts/k8s/deploy-local.sh dev` (helyben építi az image-eket, és betölti őket a kind clusterbe).

## 4. CI/CD

```mermaid
flowchart LR
  pr[push / PR] --> ci
  subgraph ci[ci.yml]
    lint[ruff + generált fájlok] & test[pytest + Postgres<br/>coverage ≥ 80%] & sec[gitleaks<br/>teljes history] & iac[kubeconform<br/>Trivy config] & img[image build<br/>Trivy gate, SBOM] --> e2e[compose e2e<br/>smoke + SLI]
  end
  main[push main] --> rel1[release.yml: CI → GHCR sha-… + provenance + SBOM] --> dev[commit: deploy/overlays/dev] --> argo1[Argo CD → busplus-dev]
  tag[tag vX.Y.Z] --> rel2[re-tag ugyanaz az image → GitHub Release + SBOM] --> appr{{jóváhagyás<br/>environment: production}} --> prod[commit: deploy/overlays/prod] --> argo2[Argo CD → busplus-prod]
  rb[rollback.yml<br/>kézi indítás] --> ov[commit: overlay → korábbi tag] --> argo1 & argo2
```

- **Kiadás:** `git tag v1.0.0 && git push origin v1.0.0`. A prod-promócióhoz állíts be kötelező jóváhagyót a
  `production` environmentben (Settings → Environments).
- **Visszaállítás:** Actions → *Rollback* (környezet + tag + indok), részletesen: [docs/runbook.md](docs/runbook.md#visszaallitas).
- A clusterhez a CI-nak nincs hozzáférése: a CI Gitbe ír, és Argo CD húz (ADR-5).

## 5. Megfelelés a követelményeknek

| Terület | Hol található | Bizonyíték |
|---|---|---|
| Érdemi rendszer, indokolt architektúra | GTFS-import és menetrend-számítás, késés-aggregálás, JWT; [architecture.md](docs/architecture.md), [decisions.md](docs/decisions.md) | – |
| Reprodukálható helyi környezet | `docker compose up` (1. pont), `uv.lock`, `.env.example`, rögzített image-verziók | CI `e2e` job tiszta runneren |
| Automatizált tesztek, CI | `tests/` (44 teszt, 84% lefedettség), `.github/workflows/ci.yml` | [pytest.txt](docs/evidence/pytest.txt), Actions futások |
| Legalább 3 folyamat, köztük hibaút | [user-flows.md](docs/user-flows.md) | pytest + `scripts/smoke_test.py` |
| Artifact, scan, SBOM, titkok | GHCR + attesztáció, Trivy, gitleaks, SBOM; [security.md](docs/security.md) | [security-scan.txt](docs/evidence/security-scan.txt), `sbom` artifact, Release-csatolmányok |
| Deklaratív telepítés, környezetek, verzióváltás, visszaállítás | `deploy/` (Kustomize base + dev/prod), rolling update, rollback 3 módon | [rollback-drill.txt](docs/evidence/rollback-drill.txt) |
| CD/GitOps | `deploy/argocd/`, `release.yml`, `rollback.yml` | deploy commitok a `git log -- deploy/overlays` alatt |
| IaC, konfigurációkezelés | `deploy/kind/`, `scripts/k8s/bootstrap.sh`, ConfigMapGenerator, 12-factor `config.py`; ADR-9 | – |
| Metrikák, naplózás, dashboard, SLI/SLO | `backend/app/observability.py`, `deploy/monitoring/`; [observability.md](docs/observability.md) | [slo-report.md](docs/evidence/slo-report.md), [grafana-dashboard.png](docs/evidence/grafana-dashboard.png), [alerting-drill.txt](docs/evidence/alerting-drill.txt) |
| Megbízhatóság, helyreállítás | mentés (CronJob + deploy előtt), restore szkriptek, PDB, probe-ok; [runbook.md](docs/runbook.md) | [backup-restore-drill.txt](docs/evidence/backup-restore-drill.txt), [failure-drill.txt](docs/evidence/failure-drill.txt) |
| AI-munkafolyamat ellenőrzése | [ai-usage.md](docs/ai-usage.md) | 14 dokumentált, ellenőrzéssel talált hiba |
