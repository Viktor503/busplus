# AI-támogatott munkafolyamat és szakmai ellenőrzése

## Hol és mire használtam AI-t

| Időszak | Eszköz | Feladat | Nyom a repóban |
|---|---|---|---|
| 2026. március–április | Claude (chat) | FastAPI mappaszerkezet, JWT-alapú regisztráció/login, SQLAlchemy-modellek | `docs/dev-notes.md` (megosztott beszélgetés linkje) |
| 2026. tavasz | AI kódasszisztens | a frontend első változata a promptból | `docs/ai-prompts-frontend.md` (a teljes prompt) |
| 2026-12-12 | Claude (AI agent) | GTFS-import javítása, menetrend- és időzóna-hibák, frontend újraírása (`d391adf`, `f6e7793`, `8a4bb18`) | ezek a commitok |
| 2026-12-12 | Claude Code (agent, terminálban) | a teljes DevOps-réteg: tesztek, konténerek, compose, Kubernetes, Argo CD, CI/CD, megfigyelhetőség, drillek, dokumentáció | az ezt követő commitok |

Az AI javaslatot tesz és kódot ír. **A döntés és a felelősség az enyém:** minden változtatást lefuttattam,
teszteltem, és a döntéseket (`docs/decisions.md`) a rendszer igényei alapján fogadtam el vagy vetettem el.

## Hogyan ellenőriztem az AI munkáját

Az alapelv: **AI által írt állítást csak futtatott bizonyíték alapján fogadok el.**

1. **Tesztek a valódi adatbázissal.** A 38 pytest-teszt Postgres ellen fut, nem mockkal. Egy AI-generált
   tesztnél azt is meg kell nézni, hogy *el tud-e bukni*: egy teszt, ami mindig zöld, nem bizonyít semmit.
2. **End-to-end a valódi rendszeren.** A smoke teszt a teljes stacken fut (nginx → API → Postgres, valódi
   szegedi GTFS-adattal). Ez talált olyan hibát, amit a kis tesztadat nem (lásd lent, 4. pont).
3. **Eszközös ellenőrzés minden generált konfigurációra:** `kubeconform -strict` (manifestek),
   `promtool check rules` (Prometheus-szabályok), `actionlint` (workflow-k), Trivy config (Dockerfile, k8s),
   `docker compose config`, ruff.
4. **Kipróbált üzemeltetés.** Telepítés helyi kind clusterre, majd szándékos hibák: hibás release, pod-kill,
   DB-kiesés, adatvesztés. A kimenetek a `docs/evidence/` mappában vannak.
5. **Kézi átnézés** biztonsági szempontból: titkok, jogosultságok, hibaüzenetek tartalma.

## Hibák, amelyeket az ellenőrzés talált

A "talált" oszlop azt mutatja, *melyik ellenőrzés* fogta meg. Ez a lényeg: önmagában az AI egyiket sem jelezte.

| # | Hiba | Eredet | Talált | Javítás |
|---|---|---|---|---|
| 1 | Minden kérés új DB-engine-t és kapcsolatot nyitott, majd eldobta | korábbi AI-generált kód | kódátnézés a refaktor előtt | közös engine + pool (`backend/app/db/session.py`), `pool_pre_ping` |
| 2 | Nem létező vonal/megálló esetén a FK-sértés `except Exception` ágon **500**-ként jött vissza, és a hibaüzenet (`str(e)`) belső részleteket adott ki | korábbi kód | hibautak átnézése a tesztíráskor (`test_unknown_references_are_404_not_500`) | előzetes validálás → 404, a részletek nem kerülnek a válaszba |
| 3 | `python-jose` ismert CVE-kkel, karbantartatlan `passlib`, és a PyPI `asyncio` csomag a függőségek között (egy régi Python 3.3-as backport: felesleges, és ütközhet a beépített modullal) | korábbi AI-javaslat | függőség-átnézés, Trivy | PyJWT + argon2-cffi, a felesleges csomagok törölve |
| 4 | A szegedi trip ID-kban `/` van (`24/0`), így az `/aggregate/trip/{trip_id}` **404**-et adott | korábbi kód | **e2e smoke teszt valódi adaton** (a pytest kis adata nem fogta meg) | `{trip_id:path}` + regressziós teszt |
| 5 | A `/report-with-time` az időzónás időt egyszerűen levágta (UTC-t helyi időként kezelte), 1-2 óra hibát okozva | korábbi kód | időzóna-teszt (`test_aware_timestamps_are_converted_to_budapest_local`) | konverzió Europe/Budapest-re |
| 6 | A dashboard "No data"-t mutatott a rendelkezésre állásra, amíg nem volt egy 5xx sem, mert a PromQL-osztás üres eredményt adott | **ebben a munkamenetben** AI-generált | Grafana-képernyőkép átnézése terhelés után | `or vector(0)` / `or 0 * …` a szabályokban és a dashboardon |
| 7 | A frontend image 71 HIGH/CRITICAL CVE-t tartalmazott (elavult alpine csomagok), az API 16-ot (bookworm) | **ebben a munkamenetben** választott base image | Trivy image scan | Debian trixie + `apt-get upgrade`, `apk upgrade`, a curl eltávolítva → 0 |
| 8 | Trivy: Postgres írható root fájlrendszerrel, a frontend Dockerfile-ban nincs `USER` | **ebben a munkamenetben** generált manifest | Trivy config | `readOnlyRootFilesystem` + emptyDir, `USER 101` |
| 9 | A restore szkript Git Bash alatt Windows-útvonallá alakította a `/backups/...` argumentumot, és félbehagyott visszaállítás után 0 replikán hagyta az API-t | **ebben a munkamenetben** generált szkript | a visszaállítási drill tényleges lefuttatása | `MSYS_NO_PATHCONV=1`, a replikaszám sosem marad 0 |
| 10 | A drill-szkriptek a Windows Store `python3` csonkját hívták, így a terhelésmérés csendben nem futott | **ebben a munkamenetben** generált szkript | a drill kimenetének átolvasása (hiányzó terhelési eredmény) | működő interpreter kiválasztása |
| 11 | A Kustomize nem kezeli megbízhatóan a YAML merge-kulcsot (`<<:`), amivel a mentési job duplikációt kerülte volna el | **ebben a munkamenetben** generált manifest | átnézés + `kubectl kustomize` render | explicit YAML |
| 12 | A deploy előtti mentés eredetileg `PreSync` hook volt: első telepítéskor a PVC még nem létezik, a job örökre várt volna | **ebben a munkamenetben** generált manifest | átnézés (az Argo CD fázisok sorrendje) | `Sync` hook a -1-es wave-ben, a PVC és a DB a -2-esben |
| 13 | Leállt adatbázis mellett a kérések az asyncpg alapértelmezett 60 s-os kapcsolódási timeoutjáig lógtak, a felhasználó nem kapott választ | **ebben a munkamenetben** generált session-kód | a riasztás-próba terheléses kimenete (70 kliens-timeout) | `connect_args={"timeout": 3}`, `pool_timeout=5` → 3 s alatt hiba (`db-outage-fail-fast.txt`) |
| 14 | Túl rövid jelszónál a 422-es válasz (FastAPI alapértelmezés) visszaküldte a beírt jelszót (`"input": …`), a frontend pedig ezt a nyers JSON-t egy popupban kiírta | korábbi kód (frontend: AI-generált) | **kézi teszt a böngészőben** (felhasználói visszajelzés) | saját 422-kezelő `input` nélkül, a frontend magyar szöveget mutat az űrlapon belül; regressziós teszt, ami a régi kóddal elbukik (`test_too_short_password_is_a_validation_error_without_echoing_it`) |

A 6–13. hibák azt mutatják, hogy a mostani munkamenet AI-kimenete is hibás volt több ponton. Ezek csak azért
nem kerültek be, mert minden lépést futtatással ellenőriztem.

## Amit nem bíztam az AI-ra

- **Biztonsági döntések:** a korábban commitolt kulcs kezelése (lecserélés + dokumentálás, a history
  átírása helyett: `docs/security.md`), a secretek generálása a clusterben, a prod tiltásai.
- **SLO-célok:** 99,5% és 300 ms a használati mintából és az egyszemélyes üzemeltetésből indoklva
  (`docs/observability.md`), nem "minél több kilences".
- **A bizonyítékok valódisága:** minden szám a `docs/evidence/` mappában tényleges futásból származik, a
  futtatható szkript ott van mellette (`scripts/drills/`, `scripts/slo_report.py`).

## Korlátok

- Az AI által írt tesztek csak azt ellenőrzik, amire gondoltak. A 4. hiba is csak e2e szinten jött elő,
  ezért van smoke teszt valódi adattal.
- A frontendhez nincs böngészős (pl. Playwright) teszt. A frontend–API szerződést a smoke teszt az nginx
  proxyn át ellenőrzi.
- A GitOps-folyamat (Argo CD a GitHubról) és a GHCR-kiadás csak push után fut le. A helyben futtatott
  ekvivalensek (kind + `deploy-local.sh`, ugyanazok a manifestek és image-ek) bizonyítják a működést, a CI-futások
  linkjei a README-ben vannak.
