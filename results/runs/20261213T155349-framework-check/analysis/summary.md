# Run 20261213T155349-framework-check

- scenario: `framework-check` — Phase 3A measurement-framework validation (not an E1-E6 experiment)
- framework-check expectations are derived from the E0 matrix and the client trust policies; they are not E1-E6 hypotheses.
- rate: 2.0 req/s per client, connection policy new_per_request
- git: `fd1b4122421388021b1e3e1a1e722dcd983d5219` dirty=True
- versions: {"docker": "29.2.1 linux/arm64", "compose": "5.0.2", "nginx": "nginx version: nginx/1.30.9", "client": "Python 3.13.18 / OpenSSL 3.5.10 1 Dec 2026"}
- clock offset (vm − host): start -0.711 ms ± 0.093, end -0.710 ms ± 0.126
- restore verified by observation: **True**; failed runner commands: 0
- **framework validation: FAIL** (0/24 phase×client checks, classification checks 5/5)

## Phase × client (steady state = requests starting ≥ settle time after phase begin)

| phase | client | n (steady) | expected | steady outcomes | file==runtime (steady) | pass |
|---|---|---|---|---|---|---|
| P1 server=old | client-a | 0 (0) | ok | {} | {} | ❌ |
| P1 server=old | client-b | 0 (0) | ok | {} | {} | ❌ |
| P1 server=old | client-c | 0 (0) | tls_verify_error:20 | {} | {} | ❌ |
| P2 server=new | client-a | 0 (0) | tls_verify_error:20 | {} | {} | ❌ |
| P2 server=new | client-b | 0 (0) | ok | {} | {} | ❌ |
| P2 server=new | client-c | 0 (0) | ok | {} | {} | ❌ |
| P3 a: file old->dual (per_request) | client-a | 0 (0) | ok | {} | {} (exp True) | ❌ |
| P3 a: file old->dual (per_request) | client-b | 0 (0) | ok | {} | {} (exp True) | ❌ |
| P3 a: file old->dual (per_request) | client-c | 0 (0) | ok | {} | {} (exp True) | ❌ |
| P4 b: file dual->new, no restart (startup_only) | client-a | 0 (0) | ok | {} | {} | ❌ |
| P4 b: file dual->new, no restart (startup_only) | client-b | 0 (0) | ok | {} | {} (exp False) | ❌ |
| P4 b: file dual->new, no restart (startup_only) | client-c | 0 (0) | ok | {} | {} | ❌ |
| P5 server=old, b runtime=dual file=new | client-a | 0 (0) | ok | {} | {} | ❌ |
| P5 server=old, b runtime=dual file=new | client-b | 0 (0) | ok | {} | {} (exp False) | ❌ |
| P5 server=old, b runtime=dual file=new | client-c | 0 (0) | tls_verify_error:20 | {} | {} | ❌ |
| P6 b restarted (runtime=new) | client-a | 0 (0) | ok | {} | {} | ❌ |
| P6 b restarted (runtime=new) | client-b | 0 (0) | tls_verify_error:20 | {} | {} (exp True) | ❌ |
| P6 b restarted (runtime=new) | client-c | 0 (0) | tls_verify_error:20 | {} | {} | ❌ |
| P7 server stopped | client-a | 0 (0) | connect_error | {} | {} | ❌ |
| P7 server stopped | client-b | 0 (0) | connect_error | {} | {} | ❌ |
| P7 server stopped | client-c | 0 (0) | connect_error | {} | {} | ❌ |
| P8 server started (profile from SERVER_CERT=old) | client-a | 0 (0) | ok | {} | {} | ❌ |
| P8 server started (profile from SERVER_CERT=old) | client-b | 0 (0) | tls_verify_error:20 | {} | {} | ❌ |
| P8 server started (profile from SERVER_CERT=old) | client-c | 0 (0) | tls_verify_error:20 | {} | {} | ❌ |

## State-change events → first observed change per client

Lag = first request whose observed state differs from the previous request, minus the event time. Resolution ≈ one request interval; runner times carry the clock uncertainty above. `NO_CHANGE_OBSERVED` = requests were made but nothing they record changed; `UNKNOWN` = no request in the window.

| event | action | params | client | status | lag from requested (ms) | lag from command completed (ms) | changed |
|---|---|---|---|---|---|---|---|
| R0007 | server.switch_cert | {"profile": "old"} | client-a | UNKNOWN | None | None |  |
| R0007 | server.switch_cert | {"profile": "old"} | client-b | UNKNOWN | None | None |  |
| R0007 | server.switch_cert | {"profile": "old"} | client-c | UNKNOWN | None | None |  |
| R0008 | client.trust_file_set | {"mode": "old"} | client-a | UNKNOWN | None | None |  |
| R0008 | client.trust_file_set | {"mode": "old"} | client-b | UNKNOWN | None | None |  |
| R0008 | client.trust_file_set | {"mode": "old"} | client-c | UNKNOWN | None | None |  |
| R0009 | client.trust_file_set | {"mode": "dual"} | client-a | UNKNOWN | None | None |  |
| R0009 | client.trust_file_set | {"mode": "dual"} | client-b | UNKNOWN | None | None |  |
| R0009 | client.trust_file_set | {"mode": "dual"} | client-c | UNKNOWN | None | None |  |
| R0010 | client.trust_file_set | {"mode": "new"} | client-a | UNKNOWN | None | None |  |
| R0010 | client.trust_file_set | {"mode": "new"} | client-b | UNKNOWN | None | None |  |
| R0010 | client.trust_file_set | {"mode": "new"} | client-c | UNKNOWN | None | None |  |
| R0011 | clients.start_agents | {"mode": "agent", "rate_hz": 2.0} | client-a | UNKNOWN | None | None |  |
| R0011 | clients.start_agents | {"mode": "agent", "rate_hz": 2.0} | client-b | UNKNOWN | None | None |  |
| R0011 | clients.start_agents | {"mode": "agent", "rate_hz": 2.0} | client-c | UNKNOWN | None | None |  |
| R0023 | server.switch_cert | {"profile": "new"} | client-a | UNKNOWN | None | None |  |
| R0023 | server.switch_cert | {"profile": "new"} | client-b | UNKNOWN | None | None |  |
| R0023 | server.switch_cert | {"profile": "new"} | client-c | UNKNOWN | None | None |  |
| R0026 | client.trust_file_set | {"mode": "dual"} | client-a | UNKNOWN | None | None |  |
| R0026 | client.trust_file_set | {"mode": "dual"} | client-b | UNKNOWN | None | None |  |
| R0026 | client.trust_file_set | {"mode": "dual"} | client-c | UNKNOWN | None | None |  |
| R0029 | client.trust_file_set | {"mode": "new"} | client-a | UNKNOWN | None | None |  |
| R0029 | client.trust_file_set | {"mode": "new"} | client-b | UNKNOWN | None | None |  |
| R0029 | client.trust_file_set | {"mode": "new"} | client-c | UNKNOWN | None | None |  |
| R0032 | server.switch_cert | {"profile": "old"} | client-a | UNKNOWN | None | None |  |
| R0032 | server.switch_cert | {"profile": "old"} | client-b | UNKNOWN | None | None |  |
| R0032 | server.switch_cert | {"profile": "old"} | client-c | UNKNOWN | None | None |  |
| R0036 | client.restart | {} | client-a | UNKNOWN | None | None |  |
| R0036 | client.restart | {} | client-b | UNKNOWN | None | None |  |
| R0036 | client.restart | {} | client-c | UNKNOWN | None | None |  |
| R0039 | server.stop | {} | client-a | UNKNOWN | None | None |  |
| R0039 | server.stop | {} | client-b | UNKNOWN | None | None |  |
| R0039 | server.stop | {} | client-c | UNKNOWN | None | None |  |
| R0042 | server.start | {} | client-a | UNKNOWN | None | None |  |
| R0042 | server.start | {} | client-b | UNKNOWN | None | None |  |
| R0042 | server.start | {} | client-c | UNKNOWN | None | None |  |

## Agent lifecycle events

| t (s) | client | action | detail |
|---|---|---|---|

## OpenSSL diagnostics (basis = trust FILE, separate process)

| diag | client | label | trust file mode | s_client verify code | offline verify exit / error | served chain leaf issuer |
|---|---|---|---|---|---|---|
| D001-client-a | client-a | P1 | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D002-client-b | client-b | P1 | dual | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D003-client-c | client-c | P1 | new | 20 | 2 / 20 | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D004-client-b | client-b | P5 b file-based view | new | 20 | 2 / 20 | CN=CA Rotation Lab OLD Intermediate CA G1 |

## Classification checks (one-shot, same request code path)

| args | expected | actual | match |
|---|---|---|---|
| `` | ok | ok | ✅ |
| `--path /__lab/http-503` | http_error | http_error | ✅ |
| `--port 8080` | connect_error | connect_error | ✅ |
| `--host nxdomain.rotation.test` | connect_error | connect_error | ✅ |
| `--host unknown.rotation.test --connect-host service.rotation.test` | tls_error | tls_error | ✅ |

## Server log correlation (integrity of the join, not an E5 result)

- access_lines: 242
- requests_with_http_response: 0
- of_which_exactly_one_access_line: 0
- requests_without_http_response: 0
- of_which_with_access_line: 0
- access_lines_not_in_requests: 242
- of_which_classification_checks: 2

| client | requests tls_verify_error | diag s_client verify failures | error.log unknown_ca | reconciled | error.log by kind |
|---|---|---|---|---|---|
| - | 0 | 0 | - | - | {'other': 33} |
| client-a | 0 | 0 | 17 | False | {'client_closed': 1, 'tls_alert_unknown_ca': 17} |
| client-b | 0 | 1 | 33 | False | {'client_closed': 1, 'other': 1, 'tls_alert_unknown_ca': 33} |
| client-c | 0 | 1 | 85 | False | {'tls_alert_unknown_ca': 85} |

## Data quality

| client | requests | span s | effective rate | missed ticks | gaps > 2×interval | max gap ms | processes | null runtime trust |
|---|---|---|---|---|---|---|---|---|
| client-a | 0 | None | None | None | None | None | None | None |
| client-b | 0 | None | None | None | None | None | None | None |
| client-c | 0 | None | None | None | None | None | None | None |
