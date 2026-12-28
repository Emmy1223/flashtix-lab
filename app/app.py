import os
import json
import uuid
import psycopg2 # type: ignore
from psycopg2 import pool # type: ignore
from flask import Flask, request, jsonify, send_from_directory # pyright: ignore[reportMissingImports]
from redis.sentinel import Sentinel # pyright: ignore[reportMissingImports]

app = Flask(__name__)

DB_HOST = os.environ.get("DB_HOST", "192.168.56.11")
DB_PASS = os.environ.get("DB_PASS", "FlashTix_DB_Pass_2026")
REDIS_PASS = os.environ.get("REDIS_PASS", "FlashTix_Redis_Pass_2026")
API_TOKEN = os.environ.get("API_TOKEN", "flashtix-secure-token-2026")

db_pool = pool.SimpleConnectionPool(
    1, 20,
    host=DB_HOST,
    database="flashtix",
    user="flashtix_user",
    password=DB_PASS
)

_sentinels_env = os.environ.get(
    "REDIS_SENTINELS",
    "192.168.56.12:26379,192.168.56.13:26379"
)
SENTINEL_HOSTS = []
for item in _sentinels_env.split(","):
    host, port = item.strip().split(":")
    SENTINEL_HOSTS.append((host, int(port)))

sentinel = Sentinel(
    SENTINEL_HOSTS,
    socket_timeout=0.5,
    password=REDIS_PASS,
    sentinel_kwargs={"password": REDIS_PASS}
)

RESERVE_SEAT_LUA = """
local booked = redis.call('SISMEMBER', KEYS[1], ARGV[1])
if booked == 1 then
    return 0
end
redis.call('SADD', KEYS[1], ARGV[1])
return 1
"""

def get_redis_master():
    return sentinel.master_for("mymaster", socket_timeout=0.5, password=REDIS_PASS)

def get_redis_replica():
    return sentinel.slave_for("mymaster", socket_timeout=0.5, password=REDIS_PASS)

@app.route("/", methods=["GET"])
def index():
    return send_from_directory("/var/www/flashtix", "index.html")

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200

@app.route("/images/<path:filename>", methods=["GET"])
def serve_image(filename):
    return send_from_directory("/var/www/flashtix/images", filename)

@app.route("/api/events/<int:event_id>/seats", methods=["GET"])
def get_seats(event_id):
    cache_key = f"event:{event_id}:seats"
    try:
        r = get_redis_replica()
        cached = r.get(cache_key)
        if cached:
            decoded = cached.decode()
            try:
                data = json.loads(decoded)
            except Exception:
                data = decoded
            return jsonify({"source": "cache", "data": data}), 200
    except Exception:
        pass

    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, seat_number, status FROM seats WHERE event_id=%s ORDER BY id;",
                (event_id,)
            )
            rows = cur.fetchall()
        seat_list = [{"id": r[0], "seat": r[1], "status": r[2]} for r in rows]
        try:
            r = get_redis_master()
            r.setex(cache_key, 10, json.dumps(seat_list))
        except Exception:
            pass
        return jsonify({"source": "db", "data": seat_list}), 200
    finally:
        db_pool.putconn(conn)

@app.route("/api/tickets/book", methods=["POST"])
def book_ticket():
    auth_header = request.headers.get("Authorization")
    if auth_header != f"Bearer {API_TOKEN}":
        return jsonify({"error": "Unauthorized API abuse blocked"}), 401

    data = request.get_json(silent=True) or {}
    event_id = data.get("event_id", 1)
    seat_id = data.get("seat_id")
    user_id = data.get("user_id")
    idem_key = request.headers.get("Idempotency-Key", str(uuid.uuid4()))

    if not all([seat_id, user_id]):
        return jsonify({"error": "Missing fields"}), 400

    lock_key = f"event:{event_id}:booked_seats"
    try:
        r = get_redis_master()
        acquired = r.eval(RESERVE_SEAT_LUA, 1, lock_key, str(seat_id))
        if not acquired:
            return jsonify({"error": "Seat already reserved"}), 409
    except Exception as e:
        return jsonify({"error": f"Redis unavailable: {str(e)}"}), 503

    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE seats SET status='booked', version=version+1 "
                "WHERE id=%s AND event_id=%s AND status='available' RETURNING id;",
                (seat_id, event_id)
            )
            if cur.rowcount == 0:
                conn.rollback()
                try:
                    r.srem(lock_key, str(seat_id))
                except Exception:
                    pass
                return jsonify({"error": "Seat unavailable"}), 409

            cur.execute(
                "INSERT INTO bookings (seat_id, user_id, idempotency_key) "
                "VALUES (%s, %s, %s) RETURNING id;",
                (seat_id, user_id, idem_key)
            )
            booking_id = cur.fetchone()[0]
            conn.commit()

        try:
            r.delete(f"event:{event_id}:seats")
        except Exception:
            pass

        return jsonify({"status": "booked", "seat_id": seat_id, "booking_id": booking_id}), 201
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        db_pool.putconn(conn)
@app.route("/api/tickets/cancel", methods=["POST"])
def cancel_ticket():
    auth_header = request.headers.get("Authorization")
    if auth_header != f"Bearer {API_TOKEN}":
        return jsonify({"error": "Unauthorized API abuse blocked"}), 401

    data = request.get_json(silent=True) or {}
    event_id = data.get("event_id", 1)
    seat_id = data.get("seat_id")

    if not seat_id:
        return jsonify({"error": "Missing seat_id"}), 400

    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM bookings WHERE seat_id=%s RETURNING id;",
                (seat_id,)
            )
            deleted = cur.fetchone()
            if not deleted:
                conn.rollback()
                return jsonify({"error": "No booking found for seat"}), 404

            cur.execute(
                "UPDATE seats SET status='available', version=version+1 "
                "WHERE id=%s AND event_id=%s RETURNING id;",
                (seat_id, event_id)
            )
            conn.commit()

        lock_key = f"event:{event_id}:booked_seats"
        cache_key = f"event:{event_id}:seats"
        try:
            r = get_redis_master()
            r.srem(lock_key, str(seat_id))
            r.delete(cache_key)
        except Exception:
            pass

        return jsonify({"status": "cancelled", "seat_id": seat_id}), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        db_pool.putconn(conn)
@app.route("/api/status", methods=["GET"])
def system_status():
    db_ok = False
    redis_master = "unknown"
    try:
        conn = db_pool.getconn()
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
            cur.fetchone()
        db_pool.putconn(conn)
        db_ok = True
    except Exception:
        pass

    try:
        m = sentinel.discover_master("mymaster")
        redis_master = f"{m[0]}:{m[1]}"
    except Exception:
        redis_master = "unavailable"

    return jsonify({
        "api": "ok",
        "database": "ok" if db_ok else "degraded",
        "redis_master": redis_master
    }), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)