# FlashTix - Automated Multi-VM Flash-Sale Ticket Booking Lab

**Course:** CYB403 Cloud Computing Security  
**Group:** Group 1  
**Repository:** https://github.com/Emmy1223/flashtix-lab

---

## Overview

This repository contains the Infrastructure-as-Code, configuration management, application source code, load-testing suite, and security assessment deliverables for Group 1's Flash-Sale Ticket Booking domain (FlashTix).

The system is architected as a four-tier multi-VM environment:

- **Web Tier (`web-vm`):** Apache HTTP Server with `mod_wsgi` hosting the FlashTix Flask web application and single-page frontend.
- **Database Tier (`db-vm`):** PostgreSQL storing persistent event, seat, and booking records with IP-restricted access.
- **Cache and High-Availability Tier (`redis-1`, `redis-2`):** Two dedicated Redis nodes configured in primary/replica replication with Redis Sentinel monitoring on both VMs for automatic failover.

A matching `docker-compose.yml` stack is also included for rapid local verification of the application, Redis Sentinel failover, k6 load tests, and security tests on any machine without relying on local VM state.

---

## Group 1 Domain and Testing Twist

- **Application Domain:** Flash-Sale Ticket Booking
- **Operational / Load Twist (k6):** Heavy read/write bursts on seat availability keys and cache stampede behavior during flash-sale windows.
- **Security Testing Twist:** Race conditions / double-booking logic and unauthenticated API abuse.

---

## Architecture and Network Topology

### VirtualBox Multi-VM Topology (`192.168.56.0/24`)

| VM Name | IP Address | Role / Services | Open Ports |
| :--- | :--- | :--- | :--- |
| `web-vm` | `192.168.56.10` | Apache HTTP Server + FlashTix Flask App | 80, 22 |
| `db-vm` | `192.168.56.11` | PostgreSQL Database | 5432, 22 |
| `redis-1` | `192.168.56.12` | Redis Primary + Sentinel | 6379, 26379, 22 |
| `redis-2` | `192.168.56.13` | Redis Replica + Sentinel | 6379, 26379, 22 |

### Docker Compose Topology (`172.28.0.0/16`)

| Service | Container | Internal IP | Role |
| :--- | :--- | :--- | :--- |
| `db` | `flashtix-db` | dynamic | PostgreSQL 15 |
| `redis-1` | `flashtix-redis-1` | `172.28.0.12` | Redis Primary |
| `redis-2` | `flashtix-redis-2` | `172.28.0.13` | Redis Replica |
| `sentinel-1` | `flashtix-sentinel-1` | `172.28.0.14` | Redis Sentinel |
| `sentinel-2` | `flashtix-sentinel-2` | `172.28.0.15` | Redis Sentinel |
| `web` | `flashtix-web` | dynamic | Flask App + Frontend (`8080 -> 5000`) |

Traffic isolation:
- Only the web tier serves HTTP traffic (`8080` on host in Docker, port `80` on `web-vm`).
- Database (`5432`) and Redis/Sentinel (`6379`, `26379`) are internal only and require authentication.
- `web-vm` connects to PostgreSQL and discovers the active Redis primary via Redis Sentinel.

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