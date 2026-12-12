"""User flow 1 (guest): pick a route -> direction -> stop -> see departures."""

from .conftest import HOLIDAY, SERVICE_DAY


async def test_route_list_hides_routes_without_trips(client):
    r = await client.get("/bus-management/")
    assert r.status_code == 200
    ids = {route["route_id"] for route in r.json()}
    assert ids == {"R1"}


async def test_directions_labelled_by_most_common_headsign(client):
    r = await client.get("/bus-management/R1")
    assert r.status_code == 200
    assert r.json() == [
        {"direction_id": "0", "trip_headsign": "Center"},
        {"direction_id": "1", "trip_headsign": "Depot"},
    ]


async def test_stops_in_travel_order(client):
    r = await client.get("/bus-management/R1", params={"direction_id": "0"})
    assert r.status_code == 200
    stops, route_ids = r.json()
    assert [s["stop_id"] for s in stops] == ["S1", "S2", "S3"]
    assert route_ids == ["R1"]


async def test_departures_on_a_service_day_include_after_midnight_trips(client):
    r = await client.get(
        "/bus-management/R1",
        params={"direction_id": "0", "stop_id": "S2", "service_date": SERVICE_DAY.isoformat()},
    )
    assert r.status_code == 200
    assert [(d["trip_id"], d["departure_time"]) for d in r.json()] == [
        ("T1", "08:05:00"),
        ("T2", "25:15:00"),
    ]


async def test_no_departures_when_calendar_dates_removes_the_service(client):
    r = await client.get(
        "/bus-management/R1",
        params={"direction_id": "0", "stop_id": "S2", "service_date": HOLIDAY.isoformat()},
    )
    assert r.status_code == 200
    assert r.json() == []


async def test_stop_without_direction_is_rejected(client):
    r = await client.get("/bus-management/R1", params={"stop_id": "S2"})
    assert r.status_code == 400
