# Felhasználói folyamatok és automatizált ellenőrzésük

Minden folyamatot két szinten ellenőriz automatizált teszt:

- **pytest** (`tests/`): az API-n keresztül, valódi PostgreSQL-lel, kis kontrollált GTFS-adattal. CI: `test` job.
- **smoke test** (`scripts/smoke_test.py`): a teljes futó rendszeren (nginx → API → DB, valódi szegedi adattal).
  CI: `e2e` job (docker compose), illetve minden Kubernetes-telepítés után kézzel vagy a drillekben.

## 1. Vendég: menetrend böngészése

| Lépés | Végpont | Ellenőrzés |
|---|---|---|
| Vonalak listája (csak amelyiknek van járata) | `GET /bus-management/` | `test_route_list_hides_routes_without_trips` |
| Irányok, a leggyakoribb célállomás nevével | `GET /bus-management/{route}` | `test_directions_labelled_by_most_common_headsign` |
| Megállók menetrendi sorrendben | `GET /bus-management/{route}?direction_id=0` | `test_stops_in_travel_order` |
| Aznapi indulások, éjfél utániakkal (`25:15:00`) | `…&stop_id=S2&service_date=…` | `test_departures_on_a_service_day_include_after_midnight_trips` |
| Ünnepnapon (calendar_dates: kivétel) nincs járat | ugyanaz | `test_no_departures_when_calendar_dates_removes_the_service` |

Smoke: `route list`, `directions of a route`, `stops in a direction`, `departures today`.

## 2. Regisztrált felhasználó: késés jelzése

| Lépés | Végpont | Ellenőrzés |
|---|---|---|
| Regisztráció | `POST /register` | `test_register_login_report_and_aggregate` |
| Bejelentkezés (OAuth2 form és JSON) | `POST /login`, `POST /login/json` | ugyanaz |
| Késés jelzése (késés = most − menetrend, Budapest-időben) | `POST /delays/report` | `test_report_uses_server_clock_in_budapest_time` |
| Korai érkezés = negatív késés (pl. −3 perc), legfeljebb 15 perccel a menetrend előtt | `POST /delays/report` | `test_early_arrival_is_a_negative_delay`, `test_early_report_through_the_live_endpoint` |
| Időzóna-helyes számítás | `POST /delays/report-with-time` | `test_aware_timestamps_are_converted_to_budapest_local` |
| Megjelenik a megálló táblázatában | `GET /delays/stop/{stop}` | `test_register_login_report_and_aggregate` |
| Statisztika járatra/vonalra/megállóra | `GET /delays/aggregate/...` | ugyanaz + `test_ids_containing_a_slash_work_in_paths` |
| A jelzést a metrika is számolja | `GET /metrics` | `test_metrics_count_delay_reports` |

Smoke: `register`, `login`, `report a delay`, `report counted in aggregate`.

## 3. Hiba- és helyreállítási útvonalak

### Felhasználói oldal

| Helyzet | Rendszer válasza | Helyreállítás | Ellenőrzés |
|---|---|---|---|
| Jelzés bejelentkezés nélkül | 401 + `WWW-Authenticate: Bearer` | bejelentkezik, újrapróbálja → 201 | `test_reporting_without_login_is_refused_then_succeeds_after_login` |
| Lejárt token | 401 | újra bejelentkezik | `test_expired_token_is_refused` |
| Meghamisított token | 401 | – | `test_tampered_token_is_refused` |
| Rossz jelszó / nem létező fiók | 401 (nem árulja el, melyik) | – | `test_wrong_password_and_unknown_user` |
| Már regisztrált e-mail | 400 | bejelentkezik | `test_duplicate_registration` |
| Túl rövid jelszó | 422, a beírt jelszó **nem** kerül a válaszba; a felület magyar üzenetet mutat | javítja | `test_too_short_password_is_a_validation_error_without_echoing_it` |
| Nem létező járat/vonal/megálló | 404 (korábban 500 volt!) | javítja | `test_unknown_references_are_404_not_500` |
| Ütköző adat (admin: létező ID) | 409 | – | `test_admin_stop_crud` |
| Visszadátumozott jelzés prodban | 403 | – | `test_backdated_reports_can_be_disabled` |
| Jelzés >15 perccel indulás előtt vagy >20 perccel utána (rossz indulásra kattintott) | 422 | másik indulást választ | `test_reports_far_from_the_planned_time_are_refused` |

Smoke: `report without login is refused (401)`, `wrong password is refused (401)`, `unknown trip is a 404, not a 500`.

### Üzemeltetési oldal

| Helyzet | Viselkedés | Bizonyíték |
|---|---|---|
| Elérhetetlen adatbázis | `/readyz` 503, `busplus_db_up 0`, a liveness zöld marad (nincs felesleges restart) | `test_readiness_fails_when_database_is_down`, `docs/evidence/failure-drill.txt` |
| API pod összeomlik | a Deployment pótolja, a Service a másik replikára irányít: 0 hiba 5373 kérésből | `docs/evidence/failure-drill.txt` |
| Hibás release | a rollout megáll, a régi podok szolgálnak ki, `rollout undo` → 0 hiba 13 371 kérésből | `docs/evidence/rollback-drill.txt` |
| Adatvesztés | visszaállítás a legutóbbi mentésből, sorszámok egyeznek | `docs/evidence/backup-restore-drill.txt` |

## 4. Admin

`test_admin_endpoints_require_login_and_admin_role` (401/403), `test_admin_stop_crud` (CRUD + 409),
`test_admin_route_delete_cascades_to_trips_and_reports`.
