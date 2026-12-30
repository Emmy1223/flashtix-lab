import asyncio
import os
import subprocess
import uuid
from datetime import datetime, timezone

import httpx
import pytest


BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8080").rstrip("/")
TOKEN = os.environ.get("API_TOKEN")
EVENT_ID = int(os.environ.get("EVENT_ID", "1"))


def evidence_line(test: str, method: str, path: str, payload: dict, response: httpx.Response) -> None:
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(
        f"[{stamp}] {test}: {method} {path} payload={payload!r} "
        f"status={response.status_code} response={response.text[:500]!r}"
    )


def require_token() -> str:
    if not TOKEN:
        pytest.fail("Set API_TOKEN in the environment or .env before running API tests.")
    return TOKEN


def db_value(sql: str) -> str:
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "db", "psql", "-U", "flashtix_user", "-d", "flashtix", "-Atc", sql],
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    return result.stdout.strip()


def first_available_seat(client: httpx.Client) -> int:
    response = client.get(f"{BASE_URL}/api/events/{EVENT_ID}/seats")
    response.raise_for_status()
    items = response.json().get("data", [])
    seat = next((item for item in items if item.get("status") == "available"), None)
    if not seat:
        pytest.skip("No available seat is listed for the test event.")
    return int(seat["id"])


@pytest.mark.authentication
def test_authentication_rejections_do_not_change_booking_rows() -> None:
    token = require_token()
    seat_id = 1
    before = int(db_value(f"SELECT count(*) FROM bookings WHERE seat_id={seat_id};"))
    payload = {"event_id": EVENT_ID, "seat_id": seat_id, "user_id": "security-check"}
    cases = [
        ("book missing token", "/api/tickets/book", None, payload, 401),
        ("book invalid token", "/api/tickets/book", "Bearer wrong-token", payload, 401),
        ("book malformed token", "/api/tickets/book", "Bearer", payload, 401),
        ("cancel missing token", "/api/tickets/cancel", None, {"event_id": EVENT_ID, "seat_id": seat_id}, 401),
        ("cancel invalid token", "/api/tickets/cancel", "Bearer wrong-token", {"event_id": EVENT_ID, "seat_id": seat_id}, 401),
        ("cancel malformed token", "/api/tickets/cancel", "Bearer", {"event_id": EVENT_ID, "seat_id": seat_id}, 401),
        ("malformed booking", "/api/tickets/book", f"Bearer {token}", {"event_id": "bad", "seat_id": None}, 400),
        ("malformed cancellation", "/api/tickets/cancel", f"Bearer {token}", {"event_id": "bad", "seat_id": None}, 400),
    ]
    with httpx.Client(timeout=10) as client:
        for name, path, auth, body, expected in cases:
            headers = {"Authorization": auth} if auth else {}
            response = client.post(f"{BASE_URL}{path}", headers=headers, json=body)
            evidence_line(name, "POST", path, body, response)
            print(f"{name}: expected={expected} actual={response.status_code}")
            assert response.status_code == expected, f"{name}: {response.text}"
    after = int(db_value(f"SELECT count(*) FROM bookings WHERE seat_id={seat_id};"))
    print(f"seat {seat_id} booking rows before={before} after={after}")
    assert after == before, "Rejected or malformed requests changed the booking rows."


@pytest.mark.workflow
def test_valid_api_booking_and_cancellation() -> None:
    token = require_token()
    with httpx.Client(timeout=10) as client:
        seat_id = first_available_seat(client)
        headers = {"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid.uuid4())}
        booking = client.post(
            f"{BASE_URL}/api/tickets/book",
            headers=headers,
            json={"event_id": EVENT_ID, "seat_id": seat_id, "user_id": f"pytest-{uuid.uuid4().hex[:10]}"},
        )
        evidence_line("valid booking", "POST", "/api/tickets/book", {"event_id": EVENT_ID, "seat_id": seat_id, "user_id": "<generated>"}, booking)
        assert booking.status_code == 201, booking.text
        cancel = client.post(
            f"{BASE_URL}/api/tickets/cancel",
            headers={"Authorization": f"Bearer {token}"},
            json={"event_id": EVENT_ID, "seat_id": seat_id},
        )
        evidence_line("valid cancellation", "POST", "/api/tickets/cancel", {"event_id": EVENT_ID, "seat_id": seat_id}, cancel)
        assert cancel.status_code == 200, cancel.text
        assert db_value(f"SELECT status FROM seats WHERE id={seat_id} AND event_id={EVENT_ID};") == "available"
        assert db_value(f"SELECT count(*) FROM bookings WHERE seat_id={seat_id};") == "0"


@pytest.mark.race
def test_async_race_books_one_row_and_cleans_up() -> None:
    token = require_token()
    with httpx.Client(timeout=10) as client:
        seat_id = first_available_seat(client)

    async def send_batch() -> list[httpx.Response]:
        async with httpx.AsyncClient(timeout=10) as client:
            async def book(index: int) -> httpx.Response:
                return await client.post(
                    f"{BASE_URL}/api/tickets/book",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Idempotency-Key": str(uuid.uuid4()),
                    },
                    json={
                        "event_id": EVENT_ID,
                        "seat_id": seat_id,
                        "user_id": f"pytest-race-{index}-{uuid.uuid4().hex[:8]}",
                    },
                )
            return await asyncio.gather(*(book(i) for i in range(20)))

    responses = asyncio.run(send_batch())
    statuses = [response.status_code for response in responses]
    print(
        f"[{datetime.now(timezone.utc).isoformat(timespec='seconds')}] race: "
        f"20 POST /api/tickets/book payload={{'event_id': {EVENT_ID}, 'seat_id': {seat_id}, 'user_id': '<unique per request>'}} "
        f"statuses={statuses}"
    )
    try:
        assert statuses.count(201) == 1
        assert statuses.count(409) == 19
        assert int(db_value(f"SELECT count(*) FROM bookings WHERE seat_id={seat_id};")) == 1
        assert db_value(f"SELECT status FROM seats WHERE id={seat_id} AND event_id={EVENT_ID};") == "booked"
    finally:
        if statuses.count(201) > 0:
            cleanup = httpx.post(
                f"{BASE_URL}/api/tickets/cancel",
                headers={"Authorization": f"Bearer {token}"},
                json={"event_id": EVENT_ID, "seat_id": seat_id},
                timeout=10,
            )
            evidence_line("race cleanup", "POST", "/api/tickets/cancel", {"event_id": EVENT_ID, "seat_id": seat_id}, cleanup)
            assert cleanup.status_code == 200, cleanup.text
    assert int(db_value(f"SELECT count(*) FROM bookings WHERE seat_id={seat_id};")) == 0


@pytest.mark.regression
def test_cancellation_rejects_wrong_event_without_deleting_booking() -> None:
    token = require_token()
    with httpx.Client(timeout=10) as client:
        seat_id = first_available_seat(client)
        headers = {
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": str(uuid.uuid4()),
        }

        booking = client.post(
            f"{BASE_URL}/api/tickets/book",
            headers=headers,
            json={
                "event_id": EVENT_ID,
                "seat_id": seat_id,
                "user_id": f"pytest-regression-{uuid.uuid4().hex[:10]}",
            },
        )
        evidence_line(
            "regression setup booking",
            "POST",
            "/api/tickets/book",
            {"event_id": EVENT_ID, "seat_id": seat_id},
            booking,
        )
        assert booking.status_code == 201, booking.text

        try:
            wrong_event = client.post(
                f"{BASE_URL}/api/tickets/cancel",
                headers={"Authorization": f"Bearer {token}"},
                json={"event_id": 999999, "seat_id": seat_id},
            )
            evidence_line(
                "wrong event cancellation",
                "POST",
                "/api/tickets/cancel",
                {"event_id": 999999, "seat_id": seat_id},
                wrong_event,
            )

            assert wrong_event.status_code == 404, wrong_event.text
            assert db_value(
                f"SELECT count(*) FROM bookings WHERE seat_id={seat_id};"
            ) == "1"
            assert db_value(
                f"SELECT status FROM seats WHERE id={seat_id} AND event_id={EVENT_ID};"
            ) == "booked"

            print(
                f"PASS: wrong event ID rejected; booking preserved for seat {seat_id}."
            )

        finally:
            cleanup = client.post(
                f"{BASE_URL}/api/tickets/cancel",
                headers={"Authorization": f"Bearer {token}"},
                json={"event_id": EVENT_ID, "seat_id": seat_id},
            )
            evidence_line(
                "regression cleanup",
                "POST",
                "/api/tickets/cancel",
                {"event_id": EVENT_ID, "seat_id": seat_id},
                cleanup,
            )
            assert cleanup.status_code == 200, cleanup.text

        assert db_value(
            f"SELECT count(*) FROM bookings WHERE seat_id={seat_id};"
        ) == "0"
        assert db_value(
            f"SELECT status FROM seats WHERE id={seat_id} AND event_id={EVENT_ID};"
        ) == "available"
        print(f"PASS: regression test cleanup verified for seat {seat_id}.")
