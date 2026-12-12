"""Operational endpoints and behaviour under failure."""

import json
import logging

import pytest

from backend.app.config import INSECURE_DEFAULT_KEY, Settings
from backend.app.db import session as db
from backend.app.observability import JsonFormatter


async def test_liveness_and_readiness(client):
    r = await client.get("/healthz")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    r = await client.get("/readyz")
    assert r.status_code == 200 and r.json()["database"] == "up"


async def test_readiness_fails_when_database_is_down(client, monkeypatch):
    async def broken_ping():
        raise ConnectionRefusedError("db down")

    monkeypatch.setattr(db, "ping", broken_ping)
    r = await client.get("/readyz")
    assert r.status_code == 503
    assert "busplus_db_up 0.0" in (await client.get("/metrics")).text
    # Liveness stays green: restarting the API would not fix the database.
    assert (await client.get("/healthz")).status_code == 200


async def test_request_id_is_propagated(client):
    r = await client.get("/healthz", headers={"x-request-id": "abc123"})
    assert r.headers["x-request-id"] == "abc123"


def test_json_log_format():
    record = logging.LogRecord("busplus", logging.INFO, __file__, 1, "hello %s", ("x",), None)
    entry = json.loads(JsonFormatter().format(record))
    assert entry["msg"] == "hello x" and entry["level"] == "INFO" and "request_id" in entry


@pytest.mark.parametrize("env", ["dev", "prod"])
def test_deployed_environments_refuse_the_default_secret(env, monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(environment=env, secret_key=INSECURE_DEFAULT_KEY, _env_file=None)
    with pytest.raises(ValueError):
        Settings(environment=env, secret_key="too-short", _env_file=None)
    assert Settings(environment=env, secret_key="x" * 40, _env_file=None).environment == env
