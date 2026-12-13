"""Tests for ngenicpy."""

import asyncio
from datetime import UTC, datetime, timedelta
import json

import httpx
import pytest

from ngenicpy import ApiException, AsyncNgenic, ClientException, Ngenic
from ngenicpy.models import Room, SetpointSchedule, Tune
from ngenicpy.models.measurement import Measurement, MeasurementType
from ngenicpy.models.node import Node, NodeType
from ngenicpy.models.node_status import NodeStatus

API_TOKEN = "test-token"
TUNE_UUID = "f453152b-98d9-e611-80c3-0123456789ab"
ROOM_UUID = "f8600246-1fdf-e611-80c3-123456789abc"
NODE_UUID = "78668e1c-1fdf-e611-80c3-23456789abcd"

TUNE_JSON = {
    "isInstalled": True,
    "isNetworkConnected": True,
    "name": "Johanna Johansson",
    "priceArea": 3,
    "tuneName": "Villa Rosebud",
    "tuneUuid": TUNE_UUID,
    "userName": "johanna.johansson@example.domain",
}

ROOM_JSON = {
    "uuid": ROOM_UUID,
    "hasDefaultValues": False,
    "name": "Main hallway",
    "nodeUuid": NODE_UUID,
    "targetTemperature": 21.5,
}

NODE_JSON = {
    "uuid": NODE_UUID,
    "type": 0,
}

NODE_STATUS_JSON = [
    {
        "nodeUuid": NODE_UUID,
        "battery": 3,
        "maxBattery": 4,
        "radioStatus": 3,
        "maxRadioStatus": 4,
    }
]

MEASUREMENT_JSON = {
    "time": "2026-12-13T15:00:00Z",
    "value": 21.4,
    "hasValue": True,
}


def _make_sync_client(handler) -> Ngenic:
    client = Ngenic(token=API_TOKEN)
    client._session.close()
    client._session = httpx.Client(
        headers=client._auth_headers,
        transport=httpx.MockTransport(handler),
    )
    return client


def _make_async_client(handler) -> AsyncNgenic:
    client = AsyncNgenic(token=API_TOKEN)
    client._session = httpx.AsyncClient(
        headers=client._auth_headers,
        transport=httpx.MockTransport(handler),
    )
    return client


def test_sync_tunes_rooms_nodes_and_measurements():
    """Test sync client end-to-end across tunes, rooms, nodes, status, and measurements."""
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url)))
        assert request.headers["Authorization"] == f"Bearer {API_TOKEN}"
        path = request.url.path
        if path.endswith("/tunes/"):
            return httpx.Response(200, json=[TUNE_JSON])
        if path.endswith(f"/tunes/{TUNE_UUID}"):
            return httpx.Response(200, json=TUNE_JSON)
        if path.endswith(f"/tunes/{TUNE_UUID}/rooms/"):
            return httpx.Response(200, json=[ROOM_JSON])
        if path.endswith(f"/tunes/{TUNE_UUID}/rooms/{ROOM_UUID}"):
            if request.method == "PUT":
                body = json.loads(request.content.decode())
                assert body["name"] == "Hallway"
                return httpx.Response(204)
            return httpx.Response(200, json=ROOM_JSON)
        if path.endswith(f"/tunes/{TUNE_UUID}/gateway/nodes/"):
            return httpx.Response(200, json=[NODE_JSON])
        if path.endswith(f"/tunes/{TUNE_UUID}/nodestatus"):
            return httpx.Response(200, json=NODE_STATUS_JSON)
        if path.endswith(f"/tunes/{TUNE_UUID}/measurements/{NODE_UUID}/types"):
            return httpx.Response(200, json=["temperature_C", "unknown_future_type"])
        if path.endswith(f"/tunes/{TUNE_UUID}/measurements/{NODE_UUID}/latest"):
            return httpx.Response(200, json=MEASUREMENT_JSON)
        return httpx.Response(404)

    with _make_sync_client(handler) as ngenic:
        tunes = ngenic.tunes()
        assert len(tunes) == 1
        assert isinstance(tunes[0], Tune)
        assert tunes[0].uuid() == TUNE_UUID
        assert tunes[0]["name"] == "Johanna Johansson"

        tune = ngenic.tune(TUNE_UUID)
        assert isinstance(tune, Tune)

        rooms = tune.rooms()
        assert len(rooms) == 1
        assert isinstance(rooms[0], Room)

        room = tune.room(ROOM_UUID)
        assert room["name"] == "Main hallway"
        room["name"] = "Hallway"
        room.update()

        nodes = tune.nodes()
        assert len(nodes) == 1
        node = nodes[0]
        assert isinstance(node, Node)
        assert node.get_type() == NodeType.SENSOR

        status = node.status()
        assert isinstance(status, NodeStatus)
        assert status.battery_percentage() == 75
        assert status.radio_signal_percentage() == 75

        types = node.measurement_types()
        assert types == [MeasurementType.TEMPERATURE, MeasurementType.UNKNOWN]

        measurement = node.measurement(MeasurementType.TEMPERATURE)
        assert isinstance(measurement, Measurement)
        assert measurement.get_type() == MeasurementType.TEMPERATURE
        assert measurement["value"] == 21.4


def test_async_tunes_rooms_and_measurements():
    """Test async client parity."""

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/tunes/"):
            return httpx.Response(200, json=[TUNE_JSON])
        if path.endswith(f"/tunes/{TUNE_UUID}/rooms/{ROOM_UUID}"):
            if request.method == "PUT":
                return httpx.Response(204)
            return httpx.Response(200, json=ROOM_JSON)
        if path.endswith(f"/tunes/{TUNE_UUID}/gateway/nodes/"):
            return httpx.Response(200, json=[NODE_JSON])
        if path.endswith(f"/tunes/{TUNE_UUID}/measurements/{NODE_UUID}/latest"):
            return httpx.Response(204)
        return httpx.Response(404)

    async def _run() -> None:
        async with _make_async_client(handler) as ngenic:
            tunes = await ngenic.async_tunes()
            assert len(tunes) == 1
            tune = tunes[0]

            room = await tune.async_room(ROOM_UUID)
            assert room["targetTemperature"] == 21.5
            room["targetTemperature"] = 22.0
            await room.async_update()

            nodes = await tune.async_nodes()
            measurement = await nodes[0].async_measurement(MeasurementType.TEMPERATURE)
            assert measurement is None

    asyncio.run(_run())


def test_caching_and_invalidation():
    """Test GET response caching and invalidate_cache=True."""
    count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal count
        count += 1
        return httpx.Response(200, json=[TUNE_JSON])

    with _make_sync_client(handler) as ngenic:
        ngenic.tunes()
        ngenic.tunes()
        assert count == 1

        ngenic.tunes(invalidate_cache=True)
        assert count == 2


def test_missing_key_raises_attribute_error_and_unknown_enums():
    """Test NgenicBase.__getitem__ contract and enum _missing_ fallbacks."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=TUNE_JSON)

    with _make_sync_client(handler) as ngenic:
        tune = ngenic.tune(TUNE_UUID)
        with pytest.raises(AttributeError):
            _ = tune["nonExistentKey"]

    assert NodeType(999) == NodeType.UNKNOWN
    assert MeasurementType("brand_new_metric") == MeasurementType.UNKNOWN


def test_error_handling_401_429_timeout_and_invalid_json():
    """Test ClientException and ApiException formatting for HTTP and parsing errors."""

    def handler_401(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"message": "Unauthorized"})

    with _make_sync_client(handler_401) as ngenic:
        with pytest.raises(ClientException) as exc_info:
            ngenic.tunes()
        assert "Unauthorized" in str(exc_info.value)
        assert isinstance(exc_info.value.__cause__, httpx.HTTPStatusError)
        assert exc_info.value.__cause__.response.status_code == 401

    def handler_429_with_header(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"X-RateLimit-Reset": "60"})

    with _make_sync_client(handler_429_with_header) as ngenic:
        with pytest.raises(ClientException) as exc_info:
            ngenic.tunes()
        assert "retry again after 60" in str(exc_info.value)

    def handler_429_without_header(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429)

    with _make_sync_client(handler_429_without_header) as ngenic:
        with pytest.raises(ClientException) as exc_info:
            ngenic.tunes()
        assert "retry again after unknown" in str(exc_info.value)

    def handler_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out")

    with _make_sync_client(handler_timeout) as ngenic:
        with pytest.raises(ClientException) as exc_info:
            ngenic.tunes()
        assert "Connection timed out" in str(exc_info.value)

    def handler_invalid_json(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not-json")

    with _make_sync_client(handler_invalid_json) as ngenic:
        with pytest.raises(ApiException):
            ngenic.tunes()


def test_async_close_error_retries_once():
    """Test _async_request retries once on httpx.CloseError."""
    attempts = 0

    def handler_recover(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise httpx.CloseError("connection closed")
        return httpx.Response(200, json=[TUNE_JSON])

    async def _run_recover() -> None:
        async with _make_async_client(handler_recover) as ngenic:
            tunes = await ngenic.async_tunes()
            assert len(tunes) == 1
            assert attempts == 2

    asyncio.run(_run_recover())

    fail_attempts = 0

    def handler_always_fail(request: httpx.Request) -> httpx.Response:
        nonlocal fail_attempts
        fail_attempts += 1
        raise httpx.CloseError("connection closed")

    async def _run_fail() -> None:
        async with _make_async_client(handler_always_fail) as ngenic:
            with pytest.raises(ClientException):
                await ngenic.async_tunes()
            assert fail_attempts == 2

    asyncio.run(_run_fail())


def test_setpoint_schedule_create_update_and_delete():
    """Test SetpointSchedule POST/PUT/DELETE lifecycle."""
    methods: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        methods.append(request.method)
        if request.method == "GET":
            return httpx.Response(200, json=[])
        return httpx.Response(204)

    with _make_sync_client(handler) as ngenic:
        tune = Tune(ngenic._session, TUNE_JSON)
        schedule = tune.setpoint_schedule("Home Assistant away schedule")
        assert isinstance(schedule, SetpointSchedule)
        assert not schedule.active()

        # Inactive schedule without UUID skips HTTP call
        schedule.update()
        assert methods == ["GET"]

        # Activating without UUID sends POST
        now = datetime.now(UTC)
        schedule.set_schedule(now, now + timedelta(days=2))
        schedule.update()
        assert methods == ["GET", "POST"]

        # Existing schedule with UUID sends PUT when active, DELETE when deactivated
        schedule["uuid"] = "sched-1"
        schedule.update()
        schedule.deactivate_away()
        schedule.update()
        assert methods == ["GET", "POST", "PUT", "DELETE"]


def test_setpoint_schedules_list_options_and_delete():
    """Test listing schedules, auto_tune/lowest_setpoint options, and delete()."""
    now = datetime.now(UTC).replace(second=0, microsecond=0)
    existing_schedules = [
        {
            "uuid": "sched-1",
            "name": "Winter vacation",
            "startTime": (now - timedelta(hours=1)).isoformat(),
            "endTime": (now + timedelta(days=3)).isoformat(),
            "autoTune": False,
            "lowestSetpoint": 16.5,
        },
        {
            "uuid": "sched-2",
            "name": "Home Assistant away schedule",
            "startTime": (now + timedelta(days=1)).isoformat(),
            "endTime": (now + timedelta(days=5)).isoformat(),
            "autoTune": True,
            "lowestSetpoint": 12,
        },
    ]
    recorded: list[tuple[str, str, dict | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode()) if request.content else None
        recorded.append((request.method, request.url.path, body))
        if request.method == "GET":
            return httpx.Response(200, json=existing_schedules)
        return httpx.Response(204)

    with _make_sync_client(handler) as ngenic:
        tune = Tune(ngenic._session, TUNE_JSON)
        schedules = tune.setpoint_schedules()
        assert len(schedules) == 2
        assert schedules[0].name() == "Winter vacation"
        assert schedules[0].active() is True
        assert schedules[0].auto_tune() is False
        assert schedules[0].lowest_setpoint() == 16.5

        schedules[0].set_schedule(
            now, now + timedelta(days=4), auto_tune=False, lowest_setpoint=15.0
        )
        schedules[0].update()
        assert recorded[-1][0] == "PUT"
        assert recorded[-1][2]["autoTune"] is False
        assert recorded[-1][2]["lowestSetpoint"] == 15.0

        schedules[0].delete()
        assert recorded[-1][0] == "DELETE"
        assert recorded[-1][1].endswith("/setpointschedules/sched-1")

    async def _run_async() -> None:
        async with _make_async_client(handler) as ngenic:
            tune = Tune(ngenic._session, TUNE_JSON)
            schedules = await tune.async_setpoint_schedules()
            assert len(schedules) == 2
            await schedules[1].async_delete()
            assert recorded[-1][0] == "DELETE"
            assert recorded[-1][1].endswith("/setpointschedules/sched-2")

    asyncio.run(_run_async())
