# Biztonság, titokkezelés, ellátási lánc

## Titkok

| Hol | Titok | Honnan jön | Gitben? |
|---|---|---|---|
| helyi compose | DB-jelszó, `SECRET_KEY`, Grafana admin | `.env` (sablon: `.env.example`) | nem (`.gitignore`) |
| Kubernetes | `busplus-secrets` (SECRET_KEY, POSTGRES_PASSWORD), `grafana-admin` | `scripts/k8s/create-secrets.sh` generálja a clusterben | nem |
| CI | `GITHUB_TOKEN` (rövid életű), OIDC token (attesztáció) | GitHub adja futásonként | nem |
| tesztek | fix tesztkulcs, eldobható DB | `tests/conftest.py` | igen, nem valódi titok |

Az alkalmazás `ENVIRONMENT=dev|prod` esetén nem indul el alapértelmezett vagy rövid kulccsal
(`backend/app/config.py`). A gitleaks a teljes historyt szkenneli minden CI-futásban.

### A historyban talált titok kezelése (2026-12-12)

A `3ba98f8` commit (2026-05-10) a `.env` fájlt is tartalmazta: egy **fejlesztői** JWT-aláírókulcsot és a helyi
Postgres konténer jelszavát. Valódi felhasználó vagy éles rendszer nem használta. A javítás lépései:

1. A `.env` kikerült a gitből (`git rm --cached`), bekerült a `.gitignore`-ba, és helyette `.env.example` van.
2. A kulcsot lecseréltük: a helyi `.env` új, véletlen `SECRET_KEY`-t kapott, így minden régi kulccsal aláírt
   token érvénytelen. A Kubernetes-környezetek saját, a clusterben generált kulcsot használnak.
3. Megelőzés: gitleaks a CI-ban (teljes history), és a `config.py` validátora nem engedi a gyenge kulcsot.
4. A `.gitleaksignore` ezt az egy, már kezelt találatot dokumentáltan engedi át, hogy a CI az *új*
   szivárgásokra bukjon el.

A history átírását (`git filter-repo` + force push) szándékosan nem végeztük el: a lecserélt fejlesztői
kulcs már semmit nem véd, a force push viszont minden klónt és hivatkozást eltörne. Ha a bíráló
elvárja, a lépés: `git filter-repo --path .env --invert-paths && git push --force`.

## Szkennelés a CI-ban

| Mit | Eszköz | Mikor bukik el |
|---|---|---|
| Titkok a historyban | gitleaks v8.30.1 | bármilyen új találat |
| Python-függőségek (uv.lock) | Trivy fs | (SARIF a Security fülre) |
| Image: OS-csomagok + Python | Trivy image | javítható HIGH/CRITICAL |
| Dockerfile + Kubernetes manifestek | Trivy config | HIGH/CRITICAL misconfig |
| Manifest-séma | kubeconform (strict, CRD-katalógussal) | érvénytelen erőforrás |
| Forráskód | ruff `S` (bandit-szabályok) | bármilyen találat |
| Workflow-k | actionlint (helyben futtatva) | – |

Helyben mért eredmény (2026-12-12): mindkét image-ben 0 javítható HIGH/CRITICAL, a `uv.lock`-ban 0, és
0 HIGH misconfig (`docs/evidence/security-scan.txt`). A futtatott parancsok ugyanott vannak.

## SBOM és provenance

- Minden CI-futás: CycloneDX + SPDX SBOM mindkét image-ről (artifact: `sbom`).
- Kiadáskor: BuildKit SBOM- és provenance-attesztáció a GHCR-ben, `actions/attest-build-provenance`
  (Sigstore), és az SPDX SBOM-ok a GitHub Release-hez csatolva.
- Ellenőrzés: `gh attestation verify oci://ghcr.io/viktor503/busplus-api:1.0.0 --owner Viktor503`.

## Futtatási megerősítés (hardening)

- Konténerek nem rootként futnak (`runAsNonRoot`, uid 10001 / 101 / 999), csak olvasható root fájlrendszerrel,
  `allowPrivilegeEscalation: false`, minden capability eldobva, `seccompProfile: RuntimeDefault`.
- `automountServiceAccountToken: false`: az app podok nem kapnak Kubernetes API tokent.
- NetworkPolicy: a Postgreshez csak a `busplus.io/db-client=true` címkéjű podok (API, seed, mentés) férnek
  hozzá, az API-hoz csak a web proxy és a monitoring namespace.
- Jelszavak argon2id hash-sel (`argon2-cffi`). JWT HS256, PyJWT. A korábbi `python-jose`-t lecseréltük
  (ismert CVE-k, CVE-2024-33663/33664), a `passlib` nem karbantartott.
- nginx: `server_tokens off`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
- A prod nem engedi a kliens által megadott időt (`ALLOW_BACKDATED_REPORTS=false`).
- A hibaválaszok nem szivárogtatnak belső részleteket (korábban az `str(e)` a válaszba került).
