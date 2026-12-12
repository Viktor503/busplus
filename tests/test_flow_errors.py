"""User flow 3 (error and recovery paths): the API refuses bad input with a
clear 4xx and the client can recover (log in again, fix the request)."""

from datetime import UTC, datetime, timedelta

from backend.app.dependencies import create_access_token

from .conftest import auth

REPORT = {"trip_id": "T1", "route_id": "R1", "stop_id": "S2", "planned_arrival": "2030-01-02T08:05:00"}


async def test_reporting_without_login_is_refused_then_succeeds_after_login(client):
    r = await client.post("/delays/report", json=REPORT)
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"

    # Recovery: the user registers / logs in and retries the same request.
    r = await client.post("/register", json={"email": "retry@test.local", "password": "retry-123"})
    token = r.json()["access_token"]
    just_now = {**REPORT, "planned_arrival": (datetime.now(UTC) - timedelta(minutes=2)).isoformat()}
    r = await client.post("/delays/report", json=just_now, headers=auth(token))
    assert r.status_code == 201, r.text


async def test_tampered_token_is_refused(client, user_token):
    r = await client.get("/me", headers=auth(user_token[:-2] + "xx"))
    assert r.status_code == 401


async def test_expired_token_is_refused(client):
    token = create_access_token({"sub": "user1@test.local"}, expires_delta=timedelta(seconds=-5))
    r = await client.get("/me", headers=auth(token))
    assert r.status_code == 401


async def test_wrong_password_and_unknown_user(client):
    await client.post("/register", json={"email": "pw@test.local", "password": "right-pass"})
    r = await client.post("/login/json", json={"email": "pw@test.local", "password": "wrong-pass"})
    assert r.status_code == 401
    r = await client.post("/login/json", json={"email": "nobody@test.local", "password": "x"})
    assert r.status_code == 401


async def test_duplicate_registration(client):
    body = {"email": "dup@test.local", "password": "dup-pass-1"}
    assert (await client.post("/register", json=body)).status_code == 200
    r = await client.post("/register", json=body)
    assert r.status_code == 400
    assert r.json()["detail"] == "Email already registered"


async def test_too_short_password_is_a_validation_error_without_echoing_it(client):
    r = await client.post("/register", json={"email": "short@test.local", "password": "s3cr"})
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "password"]
    assert r.json()["detail"][0]["type"] == "string_too_short"
    # The submitted password must never come back in the response.
    assert "s3cr" not in r.text


async def test_unknown_references_are_404_not_500(client, user_token):
    for field, value, detail in [
        ("trip_id", "NOPE", "Trip not found"),
        ("route_id", "NOPE", "Route not found for trip"),
        ("stop_id", "NOPE", "Stop not found"),
    ]:
        r = await client.post("/delays/report", json={**REPORT, field: value}, headers=auth(user_token))
        assert r.status_code == 404, (field, r.text)
        assert r.json()["detail"] == detail


async def test_backdated_reports_can_be_disabled(client, user_token, monkeypatch):
    from backend.app.config import settings

    monkeypatch.setattr(settings, "allow_backdated_reports", False)
    r = await client.post("/delays/report-with-time", json=REPORT, headers=auth(user_token))
    assert r.status_code == 403
