# Üzemeltetési kézikönyv (runbook)

A riasztások `runbook` annotációja ide mutat. Minden eljárás ki van próbálva, a kimenetek a
`docs/evidence/` mappában vannak.

## Telepítés és kiadás

| Mit | Hogyan | Mi történik |
|---|---|---|
| dev telepítés | merge/push a `main`-re | CI → image `sha-<commit>` → commit `deploy(dev): …` → Argo CD sync (≈3 perc) |
| prod kiadás | `git tag v1.2.0 && git push origin v1.2.0` | CI → ugyanaz az image `1.2.0` taggel → GitHub Release + SBOM → **jóváhagyás** (environment `production`) → commit `deploy(prod): …` → Argo CD sync |
| ellenőrzés | `kubectl -n argocd get applications` | `Synced` + `Healthy` |
| működés | `python scripts/smoke_test.py http://127.0.0.1:30081/api` | 11 ellenőrzés OK |

Mi fut most az egyes környezetekben: `git log --oneline -- deploy/overlays/prod`, vagy Grafana → "Futó verziók".

<a id="visszaallitas"></a>
## Visszaállítás (rollback)

Három út, a preferálttól a vészhelyzetiig:

1. **GitOps (preferált):** GitHub → Actions → *Rollback* → environment + egy korábbi tag (pl. `1.0.0` vagy
   `sha-1a2b3c4`) + indoklás. A workflow ellenőrzi, hogy az image létezik, átírja az overlay-t és commitol.
   Argo CD visszaáll. Ugyanez kézzel: `git revert <deploy commit> && git push`.
2. **Argo CD:** `argocd app rollback busplus-prod <history-id>`, vagy a UI-ban History → Rollback.
   (Az automatikus sync ilyenkor felfüggesztődik. Utána rendezd a Gitet az 1. módszerrel.)
3. **Vészhelyzet, Argo CD nélkül:** `kubectl -n busplus-prod rollout undo deploy/busplus-api`.
   Próba: `scripts/drills/rollback-drill.sh`, eredmény: `docs/evidence/rollback-drill.txt`.
   Ha Argo CD fut, a `selfHeal` ezt visszaírja a Git szerinti állapotra, ezért utána kövesd az 1. pontot.

**Adatbázis és verzióváltás:** az app indításkor nem módosít sémát. A séma a seed jobban jön létre, és csak
additív változás megengedett, így a régi verzióra visszaállás biztonságos. Minden Argo CD sync előtt automatikus
mentés készül (`busplus-predeploy-backup` job): ha egy kiadás az *adatot* rontaná el, abból lehet visszaállítani.

## Mentés és visszaállítás

| | Kubernetes | docker compose |
|---|---|---|
| Automatikus | éjszakai CronJob (02:00) + minden deploy előtt, a 7 legfrissebb marad | – |
| Kézi mentés | `kubectl -n busplus-prod create job manual-$(date +%s) --from=cronjob/busplus-backup` | `scripts/backup.sh` |
| Mentések listája | `scripts/k8s/restore.sh busplus-prod --list` | `ls backups/` |
| Visszaállítás | `scripts/k8s/restore.sh busplus-prod [fájl]` | `scripts/restore.sh [fájl]` |

A visszaállítás idejére az API leáll (0 replika), így nem fut vele párhuzamosan írás. Mért RTO: ≈16 s
(`docs/evidence/backup-restore-drill.txt`). RPO: az utolsó mentés (legfeljebb 24 óra, illetve az utolsó deploy).

<a id="hibaarany-riasztas"></a>
## Riasztás: BusplusErrorBudgetFastBurn / SlowBurn

**Jelentés:** az 5xx arány 14,4× (1 órán belül a havi keret 2%-a) vagy 6× gyorsabban fogyasztja a 0,5%-os
hibakeretet.

1. Grafana → "Kérések / s útvonal szerint" és "Válaszok státuszkód szerint": melyik útvonal ad hibát?
2. Naplók: `kubectl -n busplus-prod logs -l app.kubernetes.io/name=busplus-api --since=15m | grep '"status": 5'`
   (compose: Grafana → Naplók panel). A `request_id` alapján az nginx naplóban is megtalálható.
3. Friss kiadás után kezdődött? (`git log -- deploy/overlays/prod`, Grafana "Futó verziók") → **rollback**, lásd fent.
4. DB-hiba a naplóban → lásd [Adatbázis nem elérhető](#adatbazis-nem-elerheto).

<a id="lassu-valaszok"></a>
## Riasztás: BusplusLatencySLOBreach

A kérések kevesebb mint 95%-a fut le 300 ms alatt (30 perces ablak).

1. Grafana "Késleltetés p50/p95/p99": egy útvonal lassú, vagy mind?
2. Egy útvonal: jellemzően a menetrend-lekérdezés (`/bus-management/{route_ids}`), mert a `stop_times`
   tábla nagy. DB-oldalon nézd meg (`EXPLAIN ANALYZE`), kell-e index.
3. Mind lassú: CPU-limit (`kubectl top pods`, ha van metrics-server), DB-pool kimerülés (`DB_POOL_SIZE`),
   vagy skálázni kell: `replicas` a prod overlay-ben (Git commit).

<a id="api-nem-elerheto"></a>
## Riasztás: BusplusApiDown

A Prometheus nem éri el egy API példány `/metrics` végpontját.

1. `kubectl -n <ns> get pods -l app.kubernetes.io/name=busplus-api`: CrashLoopBackOff? → `kubectl logs --previous`.
2. Friss kiadás után → rollback. Konfighiba (pl. hiányzó `SECRET_KEY`): az app szándékosan nem indul,
   a naplóban `SECRET_KEY must be set` szerepel → `scripts/k8s/create-secrets.sh`.
3. Mivel `maxUnavailable: 0`, egy hibás rollout a régi podokat nem állítja le: a felhasználók ilyenkor még
   kiszolgálást kapnak.

<a id="adatbazis-nem-elerheto"></a>
## Riasztás: BusplusDatabaseDown

A `/readyz` nem éri el a PostgreSQL-t (`busplus_db_up == 0`).

1. `kubectl -n <ns> get pod busplus-db-0` és `kubectl -n <ns> logs busplus-db-0`.
2. A pod újraindul magától (StatefulSet). Az API ezalatt nem indul újra (a liveness nem függ a DB-től),
   és a pool a DB visszatérése után magától újrakapcsolódik (`pool_pre_ping`). Mért kiesés: ~1 s, 2 hibás
   kérés (`docs/evidence/failure-drill.txt`).
3. Ha a PVC sérült: új PVC + `scripts/k8s/restore.sh` a mentésből.

## Titokcsere (rotáció)

- `SECRET_KEY`: `kubectl -n <ns> delete secret busplus-secrets`, majd `scripts/k8s/create-secrets.sh`, végül
  `kubectl -n <ns> rollout restart deploy/busplus-api`. Minden kiadott token érvénytelenné válik (újra be kell
  jelentkezni). Vigyázat: ez a DB-jelszót is újragenerálja. Egy már inicializált adatbázisnál a jelszót
  előbb a DB-ben is cserélni kell (`ALTER USER busplus PASSWORD '…'`), vagy csak a `SECRET_KEY` kulcsot
  szabad a secretben frissíteni.
- Helyben: új érték a `.env`-be, majd `docker compose up -d`.
