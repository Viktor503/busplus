"""User flow 2 (registered user): register -> log in -> report a delay ->
the report shows up on the timetable and in the aggregates."""

from datetime import datetime, timedelta

from .conftest import auth


async def test_register_login_report_and_aggregate(client):
    email, password = "flow@test.local", "flow-pass-1"

    r = await client.post("/register", json={"email": email, "password": password})
    assert r.status_code == 200
    assert r.json()["user"]["admin"] is False

    r = await client.post("/login", data={"username": email, "password": password})
    assert r.status_code == 200
    token = r.json()["access_token"]

    r = await client.get("/me", headers=auth(token))
    assert r.json() == {"email": email, "authenticated": True}

    report = {
        "trip_id": "T1",
        "route_id": "R1",
        "stop_id": "S2",
        "planned_arrival": "2030-01-02T08:05:00",
        "current_time": "2030-01-02T08:12:30",
    }
    r = await client.post("/delays/report-with-time", json=report, headers=auth(token))
    assert r.status_code == 201, r.text
    assert r.json()["delay_seconds"] == 450

    r = await client.get("/delays/stop/S2", params={"route_ids": "R1", "service_date": "2030-01-02"})
    assert r.status_code == 200
    assert [d["delay_seconds"] for d in r.json()] == [450]

    r = await client.get("/delays/aggregate/trip/T1")
    body = r.json()
    assert body["count"] == 1
    assert body["avg_delay"] == 450.0
    assert body["all_delay_seconds"] == [450]


async def test_report_uses_server_clock_in_budapest_time(client, user_token):
    """/report computes delay = now(Europe/Budapest) - planned, so a report
    against a departure one hour ago is about 3600 s late, whatever the
    server's own timezone is."""
    from backend.app.routers.late import now_feed_local

    planned = (now_feed_local() - timedelta(hours=1)).replace(microsecond=0)
    r = await client.post(
        "/delays/report",
        json={"trip_id": "T3", "route_id": "R1", "stop_id": "S1", "planned_arrival": planned.isoformat()},
        headers=auth(user_token),
    )
    assert r.status_code == 201, r.text
    expected = (now_feed_local() - planned).total_seconds()
    assert abs(r.json()["delay_seconds"] - expected) < 5


async def test_aware_timestamps_are_converted_to_budapest_local(client, user_token):
    # 07:05Z is 08:05 in Budapest in winter: the report is 120 s late.
    r = await client.post(
        "/delays/report-with-time",
        json={
            "trip_id": "T1",
            "route_id": "R1",
            "stop_id": "S3",
            "planned_arrival": "2030-01-02T08:05:00",
            "current_time": "2030-01-02T07:07:00Z",
        },
        headers=auth(user_token),
    )
    assert r.status_code == 201
    assert r.json()["delay_seconds"] == 120
    assert datetime.fromisoformat(r.json()["reported_at"]).hour == 8


async def test_metrics_count_delay_reports(client, user_token):
    before = await client.get("/metrics")
    r = await client.post(
        "/delays/report-with-time",
        json={
            "trip_id": "T1",
            "route_id": "R1",
            "stop_id": "S1",
            "planned_arrival": "2030-01-02T08:00:00",
            "current_time": "2030-01-02T08:01:00",
        },
        headers=auth(user_token),
    )
    assert r.status_code == 201
    after = await client.get("/metrics")

    def reports(text: str) -> float:
        line = next(x for x in text.splitlines() if x.startswith("busplus_delay_reports_total "))
        return float(line.split()[1])

    assert reports(after.text) == reports(before.text) + 1
    assert 'route="/delays/report-with-time"' in after.text


async def test_ids_containing_a_slash_work_in_paths(client):
    """Szeged GTFS trip ids look like "24/0"; they must not 404 as path params."""
    r = await client.get("/delays/aggregate/trip/24/0")
    assert r.status_code == 200
    assert r.json()["key"] == "24/0" and r.json()["count"] == 0
