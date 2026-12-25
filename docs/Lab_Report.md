# CYB403 Lab Report - Group 1: Flash-Sale Ticket Booking (FlashTix)

**Course:** CYB403 Cloud Computing Security  
**Group:** 1  
**Submission Date:** 11/01/2026  
**Repository:** https://github.com/Emmy1223/flashtix-lab

---

## 1. Group Domain and Twist Summary

- **Application Domain:** Flash-Sale Ticket Booking
- **Operational / Load Twist (k6):** Heavy read/write bursts on seat availability keys; cache stampede on hot keys.
- **Security Testing Twist:** Race conditions / double-booking logic and unauthenticated API abuse.

---

## 2. Architecture and Network Topology (Part A)

### 2.1 VM Topology Table

| VM Name | IP Address | Role / Services | Open Ports |
| :--- | :--- | :--- | :--- |
| web-vm | 192.168.56.10 | Apache HTTP Server + Flask App | 80, 22 |
| db-vm | 192.168.56.11 | PostgreSQL | 5432, 22 |
| redis-1 | 192.168.56.12 | Redis Primary + Sentinel | 6379, 26379, 22 |
| redis-2 | 192.168.56.13 | Redis Replica + Sentinel | 6379, 26379, 22 |

### 2.2 Network Diagram

*(Insert architecture diagram here once created)*

---

## 3. Part A: Automated Infrastructure Provisioning and Configuration

### 3.1 Infrastructure as Code

- Provisioning tool: Vagrant
- Configuration tool: Ansible
- Base OS box: ubuntu/jammy64
- Network subnet: 192.168.56.0/24

### 3.2 Secret Handling
### Ansible Connectivity Verification (WSL to VirtualBox VMs)

Ansible is executed from WSL Ubuntu against the four VMs on `192.168.56.0/24`. Vagrant private keys were copied from `/mnt/c/.../.vagrant/machines/<vm>/virtualbox/private_key` to `~/.ssh/vagrant-keys/<vm>` and secured with `chmod 600` because `/mnt/c` mounts do not enforce Linux key permissions.

Command executed:
ansible all -i ansible/inventory.ini -m ping

Result:
- web-vm: SUCCESS (ping: pong)
- db-vm: SUCCESS (ping: pong)
- redis-1: SUCCESS (ping: pong)
- redis-2: SUCCESS (ping: pong)

### 3.3 Reproducibility Check

- **Command executed:** `vagrant destroy -f && vagrant up`
- **Result / Timestamp:**
- **Idempotency / Networking Issues Encountered and Resolved:**
  1. 

---

## 4. Part B: High Availability and Fault Tolerance (Redis Sentinel)

### 4.1 Sentinel Configuration Choices

- Monitored group: mymaster
- Quorum:
- down-after-milliseconds:
- failover-timeout:
- parallel-syncs:

### 4.2 Two-Node vs Three-Node Quorum Discussion

*(Explain split-brain risk, majority election, and partition behavior)*

### 4.3 Failover Simulation and Observations

- **Method of failure simulated:**
- **(a) Failover Duration (Sentinel log timestamps):**
- **(b) Request / Cache Degradation During Transition:**
- **(c) Recovery When Failed Node Returned:**

---

## 5. Part C: Performance and Load Testing (k6)

### 5.1 Test Setup and Thresholds

- Endpoints tested: cache-hit read, cache-miss read, DB-backed booking write burst
- Thresholds defined: error rate < 2%, p95 < 300ms, p99 < 800ms

### 5.2 Baseline vs Stress vs Failover Metrics

| Scenario | Throughput (req/s) | p95 Latency | p99 Latency | Error Rate | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Baseline Normal Load | | | | | |
| Spike / Cache Stampede | | | | | |
| During Redis Failover | | | | | |

### 5.3 Bottleneck Analysis

*(Identify whether bottlenecks occur at Apache, app layer, Redis, or DB)*

---

## 6. Part D: Security Assessment and Remediation Log

| # | Test Executed | Observed Result (Baseline) | Severity and CIA Impact | Automation Fix Applied | Re-Test Result |
| :- | :--- | :--- | :--- | :--- | :--- |
| 1 | Race Condition / Double-Booking | | | | |
| 2 | Unauthenticated API Abuse | | | | |
| 3 | Port Scan / Redis and DB Exposure | | | | |

---

## 7. Run Instructions

*(Document exact commands to reproduce the environment, run k6, and execute security tests)*

---

## 8. Appendix: Command Logs and Evidence

*(Paste terminal logs and outputs as steps are completed)*