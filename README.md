<div align="center">

# FlashTix - Automated Multi-VM Flash-Sale Ticket Booking Lab

**Course:** CYB403 Cloud Computing Security  
**Group:** 1

</div>

---

## Overview

This repository contains the Infrastructure-as-Code, configuration management, application source code, load-testing suite, and security assessment deliverables for Group 1's Flash-Sale Ticket Booking domain.

The environment provisions four isolated virtual machines:

- **Web Tier VM (`web-vm`):** Apache HTTP Server hosting the FlashTix web application.
- **Database Tier VM (`db-vm`):** PostgreSQL storing persistent event, seat, and booking data.
- **Cache and High-Availability Tier (`redis-1`, `redis-2`):** Two dedicated VMs running Redis with Redis Sentinel for high availability and automatic failover.

## Group 1 Domain and Testing Twist

- **Application Domain:** Flash-Sale Ticket Booking
- **Operational / Load Twist (k6):** Heavy read/write bursts on seat availability keys and cache stampede behavior.
- **Security Testing Twist:** Race conditions / double-booking logic and unauthenticated API abuse.

## Architecture and Network Topology

All VMs operate on an isolated private network (`192.168.56.0/24`):

| VM Name | IP Address | Role / Services | Ports |
| :--- | :--- | :--- | :--- |
| web-vm | 192.168.56.10 | Apache HTTP Server + Application | 80, 22 |
| db-vm | 192.168.56.11 | PostgreSQL | 5432, 22 |
| redis-1 | 192.168.56.12 | Redis Primary + Sentinel | 6379, 26379, 22 |
| redis-2 | 192.168.56.13 | Redis Replica + Sentinel | 6379, 26379, 22 |

## Objectives

1. Provision and configure the multi-tier infrastructure reproducibly using Vagrant and Ansible without hardcoded secrets.
2. Configure Redis Sentinel across two VMs and test automatic failover under active traffic.
3. Evaluate performance under normal load, spike load, and failover using k6 with explicit thresholds.
4. Identify, exploit, remediate, and re-test security vulnerabilities aligned with the Group 1 twist.

## Repository Structure

```text
flashtix-lab/
├── Vagrantfile
├── ansible/          # Inventory, playbooks, and roles
├── app/              # Web application source and schema
├── k6/               # Load and stress test scripts
├── security/         # Security test scripts
├── docs/             # Living lab report, diagrams, and audit logs
└── README.md