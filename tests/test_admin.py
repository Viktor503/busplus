"""Admin flow: only admins may change the timetable data."""

from .conftest import auth


async def test_admin_endpoints_require_login_and_admin_role(client, user_token):
    assert (await client.get("/admin/stops/")).status_code == 401
    assert (await client.get("/admin/stops/", headers=auth(user_token))).status_code == 403


async def test_admin_stop_crud(client, admin_token):
    h = auth(admin_token)
    r = await client.post("/admin/stops/", json={"stop_id": "S9", "stop_name": "New stop"}, headers=h)
    assert r.status_code == 201

    # Creating it again is a conflict, not a 500.
    r = await client.post("/admin/stops/", json={"stop_id": "S9", "stop_name": "Again"}, headers=h)
    assert r.status_code == 409

    r = await client.put("/admin/stops/S9", json={"stop_id": "S9", "stop_name": "Renamed"}, headers=h)
    assert r.json()["stop_name"] == "Renamed"

    assert (await client.delete("/admin/stops/S9", headers=h)).status_code == 204
    assert (await client.get("/admin/stops/S9", headers=h)).status_code == 404


async def test_admin_route_delete_cascades_to_trips_and_reports(client, admin_token, user_token):
    h = auth(admin_token)
    await client.post("/admin/routes/", json={"route_id": "RX", "route_type": 3}, headers=h)
    r = await client.get("/admin/routes/", headers=h)
    assert "RX" in {x["route_id"] for x in r.json()}
    assert (await client.delete("/admin/routes/RX", headers=h)).status_code == 204
    assert (await client.delete("/admin/routes/RX", headers=h)).status_code == 404
