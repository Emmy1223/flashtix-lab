CREATE TABLE IF NOT EXISTS events (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    sale_start_time TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS seats (
    id SERIAL PRIMARY KEY,
    event_id INT REFERENCES events(id) ON DELETE CASCADE,
    seat_number VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'available',
    version INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS bookings (
    id SERIAL PRIMARY KEY,
    seat_id INT UNIQUE REFERENCES seats(id) ON DELETE CASCADE,
    user_id VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO events (name, sale_start_time)
VALUES ('Flash Sale Concert 2026', NOW())
ON CONFLICT DO NOTHING;

INSERT INTO seats (event_id, seat_number, status)
SELECT 1, 'A-' || generate_series(1, 50), 'available'
WHERE NOT EXISTS (SELECT 1 FROM seats WHERE event_id = 1);