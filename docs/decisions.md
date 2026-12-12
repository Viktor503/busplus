# Architektúra-döntések (ADR)

Rövid döntési napló. Mindegyik pont: **kontextus → döntés → indoklás → elvetett alternatívák → következmények**.
A szempont mindenhol ugyanaz: egy ember tartja karban, egy laptopon is reprodukálhatónak kell lennie,
és minden eszköznek egy konkrét igényt kell kiszolgálnia (nem az eszközök száma számít).

---

## ADR-1 – Moduláris monolit: FastAPI + PostgreSQL

**Kontextus.** A rendszer egy város (Szeged) GTFS-menetrendjét szolgálja ki, és a felhasználók késést jelentenek.
Egy fejlesztő, kis forgalom, de relációs adat: 244 ezer `stop_times` sor, sok join és naptárlogika.

**Döntés.** Egyetlen FastAPI-szolgáltatás (async SQLAlchemy + asyncpg) PostgreSQL-lel, plusz egy statikus
frontend nginx mögött. A GTFS-import külön, egyszer lefutó folyamat (`backend/scripts/zip_to_db.py`).

**Indoklás.** A menetrend-lekérdezések (irányok, megállók, aznap közlekedő járatok a `calendar` és
`calendar_dates` alapján) természetesen SQL-esek. Az aggregálás (`array_agg`, `avg`) a DB-ben fut.
Egyetlen deploy egység esetén egyszerű a verzióváltás és a visszaállítás.

**Elvetett.** Mikroszolgáltatások (import, auth, késés külön): egy főnél csak üzemeltetési teher, valódi
skálázási igény nélkül. SQLite: nincs `array_agg`, és nem ad valósághű prod környezetet.

**Következmény.** A tesztek valódi PostgreSQL ellen futnak (CI-ban service container).

## ADR-2 – Konténer-image: egyszer építjük, ugyanazt léptetjük elő

**Döntés.** Két image: `busplus-api` (Python 3.12 slim, uv.lock-ból `--frozen`, nem root, uid 10001)
és `busplus-web` (nginx-unprivileged, uid 101, a `/api/*` reverse proxy). A main ágon minden commit
`sha-<commit>` taget kap. Egy release (`vX.Y.Z` tag) **nem épít újra**: ugyanazt a digestet
látja el az `X.Y.Z` taggel (`docker buildx imagetools create`).

**Indoklás.** Ami prodba megy, bájtra azonos azzal, amit a CI tesztelt és szkennelt. A frontend és az
API azonos originről fut, így nincs CORS-konfiguráció, és nincs API URL beégetve a JS-be.

**Következmény.** Az image-ek GHCR-ben vannak, SBOM- és provenance-attesztációval (ADR-8).

## ADR-3 – Kubernetes (kind) + Kustomize overlay-ek, nem Helm

**Kontextus.** Kell deklaratív telepítés, két elkülönített környezet, verzióváltás és visszaállítás.
Felhő-előfizetés nincs, a bírálónak tiszta gépen kell tudnia reprodukálni.

**Döntés.** Helyi Kubernetes [kind](https://kind.sigs.k8s.io/)-dal (`deploy/kind/cluster.yaml`). A manifestek
`deploy/base`-ben vannak, a környezetek `deploy/overlays/dev` és `deploy/overlays/prod` overlay-ek.
A két környezet külön namespace-ben fut (`busplus-dev`, `busplus-prod`), saját adatbázissal,
secrettel, konfiggal és NodePorttal.

| | dev | prod |
|---|---|---|
| API / web replika | 1 / 1 | 2 / 2 + PodDisruptionBudget |
| `ALLOW_BACKDATED_REPORTS` | true (terheléses teszthez) | false |
| Log szint | DEBUG | INFO |
| Mikor változik | minden main commit | jóváhagyott release tag |

**Indoklás.** A Kustomize sima YAML, a különbségek az overlay-ekben egy pillantással láthatók
(`kubectl kustomize deploy/overlays/prod`). A Helm-sablonozás egy alkalmazásnál, két környezetnél csak
indirekció lenne. Saját chartot nem kell karbantartani. A harmadik féltől származó stackhez (monitoring)
viszont Helm chartot használunk, mert azt mások tartják karban.

**Elvetett.** Docker Compose "prodként": nincs benne rolling update, readiness-alapú forgalomirányítás
és rollout history. A compose csak a helyi fejlesztői környezet (ADR-7). Menedzselt felhő (EKS/GKE):
költség, és a bíráló nem tudná reprodukálni.

**Verzióváltás és visszaállítás.** `RollingUpdate` beállítás: `maxUnavailable: 0`, `maxSurge: 1`, readiness
probe a `/readyz`-n. Egy hibás verzió sosem veszi át a forgalmat, a régi podok kiszolgálnak tovább
(bizonyíték: `docs/evidence/rollback-drill.txt`). Visszaállítás: Git revert / `rollback.yml`, vészhelyzetben
`kubectl rollout undo` (`revisionHistoryLimit: 10`).

## ADR-4 – PostgreSQL egyszerű StatefulSetként

**Döntés.** Egy példányos `postgres:19` StatefulSet PVC-vel. Logikai mentés (`pg_dump`) éjszakai
CronJobbal és **minden deploy előtt** (Argo CD Sync hook a -1-es wave-ben).

**Indoklás.** Egy fő, egy laptop: egy operátor (CloudNativePG) vagy egy menedzselt DB jobb HA-t adna,
de a reprodukálhatóság rovására. A követelmény a *kipróbált* helyreállítás. Ezt a mentés + visszaállítás
gyakorlat igazolja (`docs/evidence/backup-restore-drill.txt`, RTO ≈ 16 s).

**Következmény / kockázat.** A DB pod újraindulása alatt néhány kérés 500-at kap (mért: 2 db 3907-ből,
`docs/evidence/failure-drill.txt`). Ezt a hibakeret elnyeli. Valódi prodban a következő lépés a
CloudNativePG lenne replikával és WAL-archiválással (PITR).

## ADR-5 – GitOps Argo CD-vel, a kiadás egy Git commit

**Döntés.** Argo CD ("app of apps": `deploy/argocd/root.yaml` → `deploy/argocd/apps/*`) szinkronizálja a
clustert a `main` ághoz, automatikus sync + `prune` + `selfHeal` beállítással. Kiadás = a CI átírja az overlay
image tagjét (`scripts/set_image_tag.py`) és commitol:

- main push → CI → image `sha-…` → commit `deploy(dev): …` → Argo CD szinkronizálja a dev-et
- `vX.Y.Z` tag → CI → re-tag → GitHub Release (generált release notes + SBOM) → jóváhagyás a
  `production` environmentben → commit `deploy(prod): …` → Argo CD szinkronizálja a prodot
- visszaállítás: `rollback.yml` (workflow_dispatch) vagy `git revert` a deploy commitra

**Indoklás.** A kívánt állapot és annak teljes története a Gitben van: minden telepítés egy commit, ki és mikor
csinálta, és visszavonható. A clusterbe a CI-nak nincs hozzáférése (nincs kubeconfig secret a GitHubon):
Argo CD *húz*, a CI nem *tol*. A `selfHeal` miatt a kézi `kubectl edit` módosítások visszaállnak.

**Elvetett.** Flux: egyenértékű, de az Argo CD UI-ja és a sync wave/hook modellje (mentés → seed → app)
jobban illik ide. `kubectl apply` a CI-ból: push alapú, cluster-hitelesítő kellene a GitHubon, és
eltérés-felismerés sincs.

**Sorrend egy sync-en belül (sync wave-ek):** -2 adatbázis + backup PVC → -1 deploy előtti mentés (hook)
→ 0 seed/migráció (hook, idempotens) → 1 API + web.

## ADR-6 – Titokkezelés: nincs titok Gitben, futáskor generált secretek

**Döntés.**
- Helyben: `.env` (git-ignore-olt), sablon: `.env.example`. A compose hiányzó érték esetén megáll
  (`${VAR:?}`).
- Kubernetesben: a `scripts/k8s/create-secrets.sh` a clusterben generál véletlen `SECRET_KEY`-t és DB-jelszót
  (egyszer; újrafuttatáskor megtartja őket). A manifestek csak `secretKeyRef`-fel hivatkoznak rájuk.
- CI: csak a GitHub által adott, rövid életű `GITHUB_TOKEN` (GHCR push, release, deploy commit) és OIDC
  (attesztáció). Nincs hosszú életű titok a repóban vagy a GitHub secretek között.
- Az alkalmazás `ENVIRONMENT=dev|prod` esetén nem indul el alapértelmezett vagy 32 karakternél rövidebb
  `SECRET_KEY`-jel (`backend/app/config.py`, teszt: `tests/test_ops.py`).
- gitleaks fut a teljes git historyn minden CI-futásban.

**Elvetett.** Sealed Secrets / SOPS: a titkosított secret a Gitben jobban illik a GitOpshoz, de a
visszafejtő kulcs clusterenként más, így egy tiszta gépen reprodukáló bíráló nem tudná visszafejteni a
commitolt secreteket. External Secrets Operator: külső secret store kellene hozzá (Vault, felhős KMS).
Valódi felhős környezetben ez lenne a következő lépés.

**Előzmény.** A korábbi `3ba98f8` commit tartalmazott egy `.env`-et egy fejlesztői JWT-kulccsal. A javítás
lépései: `docs/security.md`.

## ADR-7 – Megfigyelhetőség: Prometheus + Grafana, JSON-naplók, Loki helyben

**Döntés.**
- Metrikák: saját `prometheus_client` middleware (`backend/app/observability.py`). Útvonal-*sablon* szerinti
  címkék (`/delays/stop/{stop_id}`), így a kardinalitás korlátos. Üzleti metrikák is vannak:
  késésjelentések, jelentett késés eloszlása, elutasított loginok oka, DB elérhetőség, futó verzió.
- Naplók: egy JSON-objektum soronként stdout-ra, `request_id`-vel. Az nginx `X-Request-ID`-t ad, így egy
  kérés végigkövethető a proxyn és az API-n.
- Compose: Prometheus + Grafana + Loki (Alloy gyűjti a konténernaplókat).
  Kubernetes: kube-prometheus-stack (Argo CD-vel, rögzített chart-verzióval), ServiceMonitor,
  PrometheusRule és a Grafana-dashboard ConfigMapként.
- **Egy forrás**: a szabályfájl (`deploy/monitoring/rules/busplus-slo.rules.yml`) és a dashboard
  (`scripts/gen_dashboard.py` → JSON) ugyanaz compose-ban és Kubernetesben. A CI ellenőrzi, hogy a
  generált fájlok naprakészek.

**SLO-k** (részletesen: `docs/observability.md`): rendelkezésre állás 99,5% (nem 5xx), késleltetés: a kérések
95%-a 300 ms alatt. Riasztás multi-window multi-burn-rate módszerrel (Google SRE Workbook).

**Elvetett.** OpenTelemetry + tracing: egy szolgáltatásnál a request ID-s naplók elég kontextust adnak.
Loki Kubernetesben: a naplók ott `kubectl logs`-szal (JSON) olvashatók. A Loki a compose stackben mutatja meg
a központosított naplózást, hogy a kind cluster erőforrásigénye kicsi maradjon.

## ADR-8 – Ellátási lánc: Trivy, SBOM, provenance, Dependabot

**Döntés.**
- Függőségek: `uv.lock` commitolva, minden build `--frozen`. Dependabot hetente (uv, Docker, Actions).
- Szkennelés: Trivy (függőségek, OS-csomagok, Dockerfile/Kubernetes misconfig, titkok). A CI elbukik
  javítható HIGH/CRITICAL sérülékenységre vagy HIGH misconfigra. SARIF a GitHub Security fülre. gitleaks
  a historyra. Ruff `S` (bandit) szabályok a forráskódra.
- SBOM: CycloneDX és SPDX (Trivy) minden CI-futás artifactjaként, BuildKit SBOM-attesztáció az image
  mellett a registryben, és az SPDX fájlok a GitHub Release-hez csatolva.
- Provenance: `actions/attest-build-provenance` (Sigstore, keyless OIDC). Ellenőrzés:
  `gh attestation verify oci://ghcr.io/viktor503/busplus-api:<tag> --owner Viktor503`.
- Az eszközök (Trivy, gitleaks) rögzített verziójú konténer-image-ből futnak, nem harmadik féltől
  származó GitHub Actionből: kisebb ellátási lánc a CI-ban.

**Elvetett.** Grype + Syft: egyenértékű, de a Trivy egy eszközzel lefedi a vuln, a misconfig, a secret
és az SBOM feladatot. Snyk: fiókot és tokent igényel.

## ADR-9 – IaC és konfigurációkezelés Terraform nélkül

**Kontextus.** Nincs felhőerőforrás (VPC, menedzselt DB, DNS), amit Terraform kezelhetne.

**Döntés.** Az infrastruktúra kódként:
- cluster: `deploy/kind/cluster.yaml` (kind verzió rögzítve, ez rögzíti a Kubernetes-verziót is),
- platform: `scripts/k8s/bootstrap.sh` idempotensen telepíti a rögzített Argo CD verziót és a root
  Applicationt, onnantól minden más Gitből jön (monitoring stack rögzített chart-verzióval is),
- alkalmazás: Kustomize base + overlay-ek, konfiguráció ConfigMapGeneratorral (a tartalom hash-e a
  névben van, így konfigváltozáskor a podok automatikusan újraindulnak),
- konfiguráció: 12-factor, minden környezetfüggő érték környezeti változóból jön
  (`backend/app/config.py`), ugyanaz az image fut mindenhol,
- verziók rögzítve: Python (`.python-version`, `uv.lock`), uv, base image-ek, Postgres major,
  Prometheus/Grafana/Loki tagek, Helm chart, Argo CD, kind, CI-eszközök.

**Elvetett.** Terraform `kind` providerrel: ugyanazt a clustert hozná létre egy extra eszközzel és
state-fájllal. Felhőben (pl. EKS + RDS) a Terraform/OpenTofu lenne a helyes választás a cluster és a DB
létrehozására, Argo CD-vel a cluster felett.
