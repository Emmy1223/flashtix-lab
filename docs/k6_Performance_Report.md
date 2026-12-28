# k6 Performance Report (Part C)

| Mode | Checks Passed | http_req_failed | avg | p(95) | p(99) | Max VUs | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Baseline | 100.00% (799/799) | 0.00% | 35.29ms | 78.58ms | 107.74ms | 10 | Warm/normal load; all thresholds passed |
| Spike | 100.00% (8560/8560) | 50.00% (4280/8560) | 160.04ms | 364.21ms | N/A (not logged) | 75 | Cold cache; p95 & http_req_failed thresholds crossed |
| Failover | 100.00% (3926/3926) | 50.00% (1963/3926) | 118.44ms | 279.35ms | N/A (not logged) | 20 | Redis Sentinel failover; 0 interrupted iterations; http_req_failed threshold crossed |

## Bottleneck Analysis
- **Cold-cache & burst contention (Spike):** Clearing event:1:seats before Spike forced cache misses and burst booking contention, pushing average HTTP duration from 35.29ms to 160.04ms and p(95) to 364.21ms (388.19ms for expected_response:true), breaching the <300ms p(95) threshold.
- **Booking leg vs. read leg (http_req_failed = 50.00%):** Both Spike (4,280/8,560) and Failover (1,963/3,926) recorded exact 50% failed requests—matching 1-per-iteration POST /api/tickets/book traffic while GET /api/events/1/seats checks still passed 100%. Verify whether k6's default failed-request rule flags expected 409/sold-out/conflict responses or transient failover writes.
- **Sentinel failover resilience (Failover):** Latency stayed lower than Spike (avg 118.44ms, p(95) 279.35ms; expected_response:true p(95) 303.69ms) with 0 interrupted iterations, showing read-path stability while write/error thresholds still tripped during promotion.
