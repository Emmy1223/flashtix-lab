import asyncio
import os
import subprocess
import sys
import uuid

import httpx


BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8080").rstrip("/")
TOKEN = os.environ.get("API_TOKEN")
EVENT_ID = int(os.environ.get("EVENT_ID", "1"))
REQUEST_COUNT = 20


async def main() -> int:
    if not TOKEN:
        print("Set API_TOKEN to the local lab token before running this test.", file=sys.stderr)
        return 2

    async with httpx.AsyncClient(timeout=10) as client:
        seats_response = await client.get(f"{BASE_URL}/api/events/{EVENT_ID}/seats")
        seats_response.raise_for_status()
        seat_data = seats_response.json().get("data", [])
        requested_seat = os.environ.get("SEAT_ID")
        if requested_seat:
            seat_id = int(requested_seat)
            seat = next((item for item in seat_data if item.get("id") == seat_id), None)
            if not seat or seat.get("status") != "available":
                print(f"Seat {seat_id} is not available; select an available seat first.", file=sys.stderr)
                return 2
        else:
            seat = next((item for item in seat_data if item.get("status") == "available"), None)
            if not seat:
                print("No available seat found. Set SEAT_ID to a known available seat.", file=sys.stderr)
                return 2
            seat_id = int(seat["id"])

        async def book(index: int) -> tuple[int, str]:
            response = await client.post(
                f"{BASE_URL}/api/tickets/book",
                headers={
                    "Authorization": f"Bearer {TOKEN}",
                    "Idempotency-Key": str(uuid.uuid4()),
                },
                json={
                    "event_id": EVENT_ID,
                    "seat_id": seat_id,
                    "user_id": f"security-async-{index}-{uuid.uuid4().hex[:8]}",
                },
            )
            return response.status_code, response.text

        results = await asyncio.gather(*(book(i) for i in range(REQUEST_COUNT)))

    created = sum(status == 201 for status, _ in results)
    conflicts = sum(status == 409 for status, _ in results)
    unexpected = [(status, body) for status, body in results if status not in (201, 409)]
    print(f"target={BASE_URL} event_id={EVENT_ID} seat_id={seat_id} requests={REQUEST_COUNT}")
    print(f"HTTP 201={created} HTTP 409={conflicts} other={len(unexpected)}")
    for status, body in unexpected:
        print(f"unexpected HTTP {status}: {body}")

    query = (
        "SELECT count(*) FROM bookings b JOIN seats s ON s.id=b.seat_id "
        f"WHERE b.seat_id={seat_id} AND s.event_id={EVENT_ID};"
    )
    try:
        check = subprocess.run(
            ["docker", "compose", "exec", "-T", "db", "psql", "-U", "flashtix_user", "-d", "flashtix", "-Atc", query],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Database row verification failed: {exc}", file=sys.stderr)
        return 2

    rows = int(check.stdout.strip())
    print(f"database booking rows for target seat={rows}")
    if created != 1 or conflicts != REQUEST_COUNT - 1 or unexpected or rows != 1:
        print("FAIL: concurrent booking result or database row count was unexpected.")
        return 1
    print("PASS: one request created a booking; the other requests conflicted; database has one row.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
