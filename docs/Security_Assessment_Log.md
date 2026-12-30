# FlashTix Security Assessment Log — Part D

**Assessment date:** 30 December 2026  
**Target:** `http://127.0.0.1:8080`  
**Environment:** Authorized local Docker Compose lab  
**Assessment area:** Security testing

## 1. Scope and limitations

The assessment covered API authentication, malformed request handling, concurrent ticket booking, cancellation validation, booking ownership, and local exposure of PostgreSQL, Redis and Sentinel services.

Testing was conducted against the supplied application in a local Docker environment.

External network reachability was not independently tested. Local Docker port inspection must not be interpreted as proof that the application or its services are inaccessible from every external network.

## 2. Runtime test results

The latest automated API security test suite completed successfully.

| Test | Observed result | Status |
|---|---|---|
| Missing API token | HTTP 401 | PASS |
| Invalid API token | HTTP 401 | PASS |
| Malformed API token | HTTP 401 | PASS |
| Unauthorized cancellation attempts | HTTP 401 | PASS |
| Malformed booking request | HTTP 400 | PASS |
| Malformed cancellation request | HTTP 400 | PASS |
| Valid booking | HTTP 201 | PASS |
| Valid cancellation | HTTP 200 | PASS |
| Concurrent booking | 1 HTTP 201, 19 HTTP 409 | PASS |
| Wrong event ID during cancellation | HTTP 404; booking preserved | PASS |
| Regression-test cleanup | HTTP 200 | PASS |

**Latest automated test summary:** 4 passed, 0 failed.

The race-condition test sent 20 concurrent booking requests for the same seat. Exactly one request succeeded, while the other 19 were rejected with HTTP 409.

The authentication tests also confirmed the response message `Unauthorized API abuse blocked` for rejected requests.

Pytest reported five warnings concerning unregistered test markers and an AnyIO/pytest deprecation. These warnings did not cause test failures.

## 3. Confirmed security findings

### Finding 1 — Missing booking ownership verification

- **Affected endpoint:** `POST /api/tickets/cancel`
- **Classification:** CWE-862 — Missing Authorization
- **Potential OWASP mapping:** API1:2023 — Broken Object Level Authorization
- **Severity:** Medium
- **CIA impact:** Integrity
- **Status:** CONFIRMED — remediation outstanding.

A controlled test created a booking with a generated user ID. A cancellation request using the shared API token and seat ID successfully cancelled the booking without verifying the booking owner's identity.

Observed results:
- Booking creation: HTTP 201.
- Cancellation without ownership verification: HTTP 200.
- Booking rows remaining: 0.

The current application uses a shared API token and does not demonstrate individual user authentication. The finding concerns the absence of trusted per-user ownership enforcement in the current API design.

**Recommended remediation:**

Implement individual user authentication. Derive the user's identity from a trusted server-side authentication mechanism and verify that the authenticated user owns the booking before allowing cancellation.

### Finding 2 — Missing event-seat relationship validation

- **Affected endpoint:** `POST /api/tickets/cancel`
- **Classification:** CWE-20 — Improper Input Validation (candidate classification)
- **Severity:** Medium
- **CIA impact:** Integrity
- **Initial status:** CONFIRMED
- **Current status:** REMEDIATED — regression test passed.

The initial test submitted a valid seat ID with an incorrect event ID. The application returned HTTP 200 and deleted the booking without validating that the seat belonged to the supplied event.

The cancellation handler was updated to verify the seat and event relationship before deleting the booking.

**Retest evidence:**
- Valid booking creation: HTTP 201.
- Cancellation using incorrect event ID: HTTP 404.
- Original booking remained intact.
- Cancellation using the correct event ID: HTTP 200.
- Cleanup verified successfully.

The regression test was subsequently included in the complete API test suite and passed.

A stale Redis reservation for seat 3 was also identified during testing. It was removed individually after the database confirmed that the seat was available and had no associated booking.

## 4. Concurrent booking assessment

**Status: PASSED**

Twenty concurrent requests attempted to book the same seat.

Observed results:
- HTTP 201 Created: 1.
- HTTP 409 Conflict: 19.
- Other responses: 0.

The test cleanup successfully cancelled the test booking.

The final database check confirmed that seat 3 was available and had zero associated booking records.

## 5. Unauthorized API abuse and input validation

**Status: PASSED**

Requests without a token, with an invalid token, and with a malformed token were rejected.

Both booking and cancellation endpoints returned HTTP 401 for unauthorized requests.

Malformed booking and cancellation payloads returned HTTP 400.

The database booking count remained unchanged after rejected requests.

## 6. Browser workflow

**Status: PASSED — previous runtime evidence**

Visible Selenium testing completed a booking and cancellation workflow. Browser screenshots were generated during the earlier runtime assessment.

This result is separate from the latest four-test pytest suite.

## 7. Database, Redis and Sentinel exposure

**Status: LOCAL CHECKS PASSED**

Docker Compose inspection confirmed that the following services had no published host port mappings:

- PostgreSQL — 5432.
- Redis-1 — 6379.
- Redis-2 — 6379.
- Sentinel-1 — 26379.
- Sentinel-2 — 26379.

Unauthenticated Redis and Sentinel protocol checks returned `NOAUTH Authentication required`.

The unauthenticated PostgreSQL connection attempt was refused.

These checks establish the observed local Docker configuration and protocol responses. They do not establish external firewall or public network reachability.

## 8. Public GitHub credential exposure

**Status: UNRESOLVED — repository-owner action required**

The public GitHub repository was identified during the assessment as containing hard-coded database, Redis and API credentials.

These credentials must be treated as compromised.

Recommended actions for the repository owner:
1. Rotate all exposed credentials that may have been used.
2. Remove hard-coded credentials from public source files and documentation.
3. Use environment variables or a secure secrets manager.
4. Ensure `.env` files remain excluded from Git.
5. Review repository history and address exposed credentials in previous commits.

Local assessment changes do not establish that the public GitHub repository has been corrected. The contributor does not claim that remote credentials have been rotated or public history cleaned.

## 9. Local Git and credential-handling checks

The following local checks were completed:

- `.env` is ignored by `.gitignore`.
- `.env.example` contains placeholder values.
- No local Git remote was configured.
- No local commits were present during the earlier repository inspection.
- Local Compose configuration uses environment-variable substitutions for sensitive values.

These checks do not prove that the public repository or its history is free of exposed credentials.

## 10. External network reachability

**Status: NOT INDEPENDENTLY TESTED**

No public deployment IP address or hostname was available for external reachability testing.

The local Docker checks must not be presented as proof of external network security.

## 11. Evidence locations

Latest automated API regression evidence:

`docs/security-evidence/20261230-083234/api_security_regression.txt`

Earlier runtime evidence:

`docs/security-evidence/20261230-071145/`

Manual finding evidence:

`docs/security-evidence/20261230-071145/manual_findings.txt`

Earlier browser screenshots and local exposure evidence are retained in their respective security-evidence directories.

## 12. Final assessment conclusion

The latest automated API security suite passed all four tests.

The assessment verified unauthorized request rejection, malformed input handling, normal booking and cancellation, concurrent booking protection, and the corrected event-seat relationship validation.

One integrity-related finding remains unresolved: cancellation does not verify individual booking ownership using a trusted user identity.

Public GitHub credential exposure also remains unresolved pending action by the repository owner. External network reachability was not independently tested.

Accordingly, the local API regression tests passed, but the overall security assessment retains outstanding findings and limitations.
