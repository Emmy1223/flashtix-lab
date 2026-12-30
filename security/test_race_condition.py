from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
import uuid

base = os.environ.get("BASE_URL", "http://127.0.0.1:8080").rstrip("/")
token = os.environ.get("API_TOKEN")
seat_id = int(os.environ.get("SEAT_ID", "1"))
event_id = int(os.environ.get("EVENT_ID", "1"))
if not token:
    sys.exit("Set API_TOKEN to the local lab token before running this test.")


def post_booking(index):
    body = json.dumps({"event_id": event_id, "seat_id": seat_id, "user_id": f"security-race-{index}"}).encode()
    req = urllib.request.Request(
        f"{base}/api/tickets/book", data=body, method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
               "Idempotency-Key": str(uuid.uuid4())},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.status, response.read().decode(errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode(errors="replace")


with ThreadPoolExecutor(max_workers=20) as pool:
    results = list(pool.map(post_booking, range(20)))
counts = {status: sum(code == status for code, _ in results) for status in (201, 409)}
other = [(code, body) for code, body in results if code not in (201, 409)]
print(f"target={base} event_id={event_id} seat_id={seat_id} requests=20")
print(f"HTTP 201={counts[201]} HTTP 409={counts[409]} other={len(other)}")
for status, body in other:
    print(f"unexpected HTTP {status}: {body}")

query = "SELECT count(*) FROM bookings b JOIN seats s ON s.id=b.seat_id WHERE b.seat_id=%s AND s.event_id=%s;"
try:
    check = subprocess.run(
        ["docker", "compose", "exec", "-T", "db", "psql", "-U", "flashtix_user", "-d", "flashtix", "-Atc",
         f"SELECT count(*) FROM bookings b JOIN seats s ON s.id=b.seat_id WHERE b.seat_id={seat_id} AND s.event_id={event_id};"],
        check=True, capture_output=True, text=True, timeout=15,
    )
except (OSError, subprocess.SubprocessError) as exc:
    sys.exit(f"Booking requests completed, but database row verification failed: {exc}")
rows = int(check.stdout.strip())
print(f"database booking rows for target seat={rows}")
if counts[201] != 1 or counts[409] != 19 or other or rows != 1:
    sys.exit(1)
print("PASS: exactly one request created a booking; all others conflicted; database has one row.")
