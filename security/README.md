# FlashTix Part D Security Tests

This folder contains the automated security checks for FlashTix. The tests target the local Docker Compose app at `http://127.0.0.1:8080` by default.

## What the checks do

| Check | Files | What it verifies |
|---|---|---|
| Concurrent booking | `test_race_condition.py`, `test_race_condition_async.py`, `test_api_security.py` | Sends 20 booking requests for one available seat. Exactly one should return HTTP 201 and the other 19 HTTP 409. The database row count is checked too. The pytest API race test cancels its test booking afterward. The standalone race scripts leave the successful booking in place. |
| Authentication and input validation | `test_api_security.py`, `test_unauth_abuse.ps1` | Missing, fake, or malformed bearer tokens should return HTTP 401. Malformed request data should return HTTP 400. Rejected requests must not change booking rows. |
| Normal API flow | `test_api_security.py`, `test_authorized_booking_flow.ps1` | Uses the configured API token to book and cancel an available test seat, expecting HTTP 201 and HTTP 200. |
| Browser flow | `test_browser_flow.py` | Opens visible Chrome, books an available seat, cancels it, and saves full-page screenshots. The API token is masked in the browser and screenshots. |
| Service exposure | `test_service_exposure.py`, `test_exposure.ps1` | Checks that Postgres, both Redis nodes, and both Sentinel instances have no host port mapping; checks unauthenticated Redis/Sentinel access returns `NOAUTH`; checks a no-password PostgreSQL login is refused. These are local Compose-network checks, not an external internet scan. |

## Requirements

- Docker Desktop running, with the FlashTix Compose stack available.
- Python 3.11 or newer and pip.
- Google Chrome for the visible Selenium browser check.
- A local `.env` file containing distinct random `DB_PASS`, `REDIS_PASS`, and `API_TOKEN` values. Create it from `.env.example` if needed. Never commit or share `.env`.

## Quick start in PowerShell

Run commands from the repository root:

```powershell
docker compose up -d --build
python -m pip install -r security/requirements.txt
python security/security_tester.py
```

The dashboard uses `API_TOKEN` from the current environment or the local `.env`, opens Chrome for the browser check, displays named test progress, and writes timestamped evidence under `docs/security-evidence/`.

## Run individual checks

```powershell
$env:API_TOKEN = (Get-Content .env | Where-Object { $_ -match '^API_TOKEN=' } | Select-Object -First 1).Substring(10)

# Pytest API, race, browser, and service-exposure checks
python -m pytest -v --capture=tee-sys --html docs/security-evidence/pytest-report.html --self-contained-html security/test_api_security.py security/test_browser_flow.py security/test_service_exposure.py

# PowerShell abuse checks and service exposure checks
powershell -ExecutionPolicy Bypass -File security/test_unauth_abuse.ps1
powershell -ExecutionPolicy Bypass -File security/test_exposure.ps1

# Standalone 20-request race check (requires API_TOKEN in this shell)
python security/test_race_condition_async.py
```

The token-setting line above reads the local token into the current PowerShell session without printing it. Do not copy the value into a command transcript or commit `.env`.

Optional settings: `BASE_URL` changes the target URL, `EVENT_ID` changes the event, and `SEAT_ID` selects a seat for standalone race scripts. Choose a known available test seat. The direct race script `test_race_condition.py` defaults to seat 1 and leaves the successful booking in place, so prefer the pytest race test or choose a disposable available seat.

## Evidence and report

The dashboard writes `pytest-report.html`, `live-console.txt`, `test-results.json`, `security-summary.md`, and browser screenshots in a timestamped folder under `docs/security-evidence/`. The consolidated findings, severity, CIA impact, remediation, limitations, and re-test results are in [`docs/Security_Assessment_Log.md`](../docs/Security_Assessment_Log.md).

The current app uses one shared bearer token and does not implement per-user booking ownership. The automated tests cannot verify cross-user ownership until the app has server-verified user identities. The local service exposure test does not establish reachability from every external network path.
