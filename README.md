```markdown
# FlashTix - Automated Multi-VM Flash-Sale Ticket Booking Lab

**Course:** CYB403 Cloud Computing Security  
**Group:** Group 1  
**Repository:** https://github.com/Emmy1223/flashtix-lab

---

## Overview

This repository contains the Infrastructure-as-Code, configuration management, application source code, load-testing suite, and security assessment deliverables for Group 1's Flash-Sale Ticket Booking domain (FlashTix).

The primary deliverable architecture consists of four dedicated virtual machines provisioned with Vagrant and configured with Ansible:

- **Web Tier (`web-vm`):** Apache HTTP Server with `mod_wsgi` hosting the FlashTix Flask application and single-page frontend.
- **Database Tier (`db-vm`):** PostgreSQL storing persistent event, seat, and booking records with IP-restricted access.
- **Cache and High-Availability Tier (`redis-1`, `redis-2`):** Two Redis nodes configured in primary/replica replication with Redis Sentinel monitoring on both VMs for automatic failover.

An equivalent 6-container **Docker Compose** verification stack (`docker-compose.yml`) is included for fast local testing of the application, Sentinel failover, k6 load tests, and security tests on any machine without depending on local VirtualBox state.

---

## Group 1 Domain and Testing Twist

- **Application Domain:** Flash-Sale Ticket Booking
- **Operational / Load Twist (k6):** Heavy read/write bursts on seat availability keys and cache stampede behavior during flash-sale windows.
- **Security Testing Twist:** Race conditions / double-booking logic and unauthenticated API abuse.

---

## Architecture and Network Topology

### Primary Multi-VM Topology (`192.168.56.0/24`)

| VM Name | IP Address | Role / Services | Ports |
| :--- | :--- | :--- | :--- |
| `web-vm` | `192.168.56.10` | Apache HTTP Server + FlashTix Flask App | 80, 22 |
| `db-vm` | `192.168.56.11` | PostgreSQL 14 | 5432, 22 |
| `redis-1` | `192.168.56.12` | Redis Primary + Sentinel | 6379, 26379, 22 |
| `redis-2` | `192.168.56.13` | Redis Replica + Sentinel | 6379, 26379, 22 |

### Docker Compose Verification Stack (`172.28.0.0/16`)

| Service | Container | Internal IP | Role |
| :--- | :--- | :--- | :--- |
| `db` | `flashtix-db` | `172.28.0.2` | PostgreSQL 15 (`app/schema.sql` seed) |
| `redis-1` | `flashtix-redis-1` | `172.28.0.12` | Redis Primary |
| `redis-2` | `flashtix-redis-2` | `172.28.0.13` | Redis Replica (`replicaof redis-1`) |
| `sentinel-1` | `flashtix-sentinel-1` | `172.28.0.14` | Redis Sentinel (`mymaster`, quorum 1) |
| `sentinel-2` | `flashtix-sentinel-2` | `172.28.0.15` | Redis Sentinel (`mymaster`, quorum 1) |
| `web` | `flashtix-web` | dynamic | Flask App + Frontend (`0.0.0.0:8080->5000`) |

Traffic isolation:
- Only the Web Tier is exposed for HTTP (`8080` on host in Docker, port `80` on `web-vm`).
- PostgreSQL (`5432`) and Redis/Sentinel (`6379`, `26379`) remain internal and require authentication (`requirepass`, `masterauth`, `scram-sha-256`).
- The Web Tier discovers the active Redis primary through Sentinel.

---

## Repository Structure

```text
flashtix-lab/
├── Vagrantfile
├── docker-compose.yml
├── ansible/
│   ├── inventory.ini
│   ├── playbook.yml
│   └── roles/
│       ├── common/
│       ├── db/
│       ├── redis_sentinel/
│       └── web/
├── app/
│   ├── app.py
│   ├── flashtix.wsgi
│   ├── index.html
│   ├── requirements.txt
│   └── schema.sql
├── k6/
│   └── flash_sale.js
├── security/
│   ├── test_race_condition.py
│   └── test_unauth_abuse.ps1
├── docs/
│   ├── Lab_Report.md
│   ├── Failover_Report.md
│   ├── k6_Performance_Report.md
│   └── Security_Assessment_Log.md
└── README.md
```

---

## Application Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | FlashTix ticket-booking frontend (`index.html`) |
| `GET` | `/health` | Health check returning `{"status":"ok"}` |
| `GET` | `/api/events/1/seats` | Returns 50 seats; reads Redis replica first (`"source":"cache"`), falls back to PostgreSQL (`"source":"db"`) and populates cache with 10s TTL |
| `POST` | `/api/tickets/book` | Requires `Authorization: Bearer <token>` and `Idempotency-Key`; atomic Redis Lua lock (`SISMEMBER`/`SADD`) + PostgreSQL conditional update + booking insert; invalidates seat cache |
| `POST` | `/api/tickets/cancel` | Requires Bearer token; deletes booking, resets seat to `available`, removes Redis lock, invalidates seat cache |

Example booking request:
```json
{
  "event_id": 1,
  "seat_id": 1,
  "user_id": "user1"
}
```

Local lab credentials (overridable via environment variables `DB_PASS`, `REDIS_PASS`, `API_TOKEN`, `REDIS_SENTINELS`):
- API Bearer token: `flashtix-secure-token-2026`
- Database: `flashtix`, user `flashtix_user`, password `FlashTix_DB_Pass_2026`
- Redis password: `FlashTix_Redis_Pass_2026`

---

## Quick Start with Docker Compose (Fast Local Verification)

### Prerequisites
- Docker Desktop installed and running
- Git

### Steps
1. Clone the repository and enter the directory:
   ```bash
   git clone https://github.com/Emmy1223/flashtix-lab.git
   cd flashtix-lab
   ```
2. Build and start all services:
   ```powershell
   docker compose up -d --build
   ```
3. Check container health:
   ```powershell
   docker compose ps
   ```
4. Verify endpoints and open the UI:
   - UI: `http://127.0.0.1:8080/`
   - Health: `http://127.0.0.1:8080/health`
   - Seats: `http://127.0.0.1:8080/api/events/1/seats`
5. Stop the stack:
   ```powershell
   docker compose down
   ```

---

## Full Multi-VM Deployment with Vagrant and Ansible

### Prerequisites
- VirtualBox
- Vagrant
- WSL Ubuntu with Ansible installed
- Vagrant private keys copied to WSL with `chmod 600`

### Steps
1. Provision the four VMs:
   ```powershell
   vagrant validate
   vagrant up
   ```
2. Verify VMs and inter-VM connectivity:
   ```powershell
   vagrant status
   vagrant ssh web-vm -c "ping -c 2 192.168.56.11 && ping -c 2 192.168.56.12 && ping -c 2 192.168.56.13"
   ```
3. Test Ansible connectivity and apply playbook from WSL:
   ```bash
   cd /mnt/c/Users/HI/Documents/Projects/CYB403/flashtix-lab
   ansible all -i ansible/inventory.ini -m ping
   ansible-playbook -i ansible/inventory.ini ansible/playbook.yml
   ```
4. Clean rebuild verification:
   ```powershell
   vagrant destroy -f
   vagrant up
   ```

---

## Redis Sentinel Failover Verification

With Docker running:

1. Check current master:
   ```powershell
   docker exec flashtix-sentinel-1 redis-cli -p 26379 -a FlashTix_Redis_Pass_2026 --no-auth-warning sentinel get-master-addr-by-name mymaster
   ```
2. Check replica status on `redis-2`:
   ```powershell
   docker exec flashtix-redis-2 redis-cli -a FlashTix_Redis_Pass_2026 --no-auth-warning INFO replication
   ```
3. Stop primary `redis-1`:
   ```powershell
   docker stop flashtix-redis-1
   ```
4. Watch Sentinel failover events:
   ```powershell
   docker logs -f flashtix-sentinel-1
   ```
5. Confirm new master (`172.28.0.13`), test booking, then restart old primary:
   ```powershell
   docker start flashtix-redis-1
   ```
6. Verify `redis-1` rejoins as replica.

Detailed timestamps and analysis are documented in `docs/Failover_Report.md`.

---

## k6 Load Testing

Run baseline and stress tests:

```powershell
k6 run k6/flash_sale.js
```

Cache-miss path test (flush seat cache first):
```powershell
docker exec flashtix-redis-1 redis-cli -a FlashTix_Redis_Pass_2026 --no-auth-warning DEL event:1:seats
k6 run k6/flash_sale.js
```

Thresholds:
- Error rate `< 2%`
- p95 latency `< 300 ms`
- p99 latency `< 800 ms`

Results and bottleneck analysis are documented in `docs/k6_Performance_Report.md`.

---

## Security Testing

### Race Condition / Double-Booking Test
```powershell
python security/test_race_condition.py
```
Expected: 20 concurrent booking requests for the same seat produce exactly one `201 Created` and nineteen `409 Conflict`, with one row in `bookings`.

### Unauthenticated API Abuse Test
```powershell
powershell -ExecutionPolicy Bypass -File security/test_unauth_abuse.ps1
```
Expected: missing or invalid Bearer token returns `401 Unauthorized`.

### Exposure Check
```powershell
docker compose ps
```
Only port `8080` (web) is published on the host; PostgreSQL (`5432`) and Redis/Sentinel (`6379`, `26379`) remain internal and authenticated.

Full findings, severity ratings, fixes, and re-test evidence are in `docs/Security_Assessment_Log.md`.

---

## Documentation

- `docs/Lab_Report.md` - Master lab report markdown
- `docs/Failover_Report.md` - Part B Redis Sentinel failover evidence
- `docs/k6_Performance_Report.md` - Part C k6 thresholds and results
- `docs/Security_Assessment_Log.md` - Part D security tests and remediation log
```