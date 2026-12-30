# FlashTix Part D Run Summary

- Generated: 2026-12-30T00:18:00+01:00
- Target: `http://127.0.0.1:8080`
- Result: **PASS**
- Passed: 5; failed: 0
- Selected checks: authentication, workflow, race, browser, exposure

## Findings

| Finding | Severity / result | Evidence / recommendation |
|---|---|---|
| Automated checks selected in this run | PASS | See `pytest-report.html` and `live-console.txt`; 5 passed, 0 failed. |
| Shared-token cancellation has no per-user ownership check | Medium (Integrity) | Use server-verified user identity and require booking ownership for cancellation. |
| External service exposure from outside the local Compose network | Unverified | Repeat port and authentication probes from an independent host on each relevant network path. |

See `pytest-report.html` and `live-console.txt` for per-test output and evidence. The local Compose check cannot establish reachability from every external network path. This application uses a shared bearer token and does not implement per-user booking ownership.
