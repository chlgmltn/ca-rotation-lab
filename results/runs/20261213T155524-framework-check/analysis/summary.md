# Run 20261213T155524-framework-check

- scenario: `framework-check` — Phase 3A measurement-framework validation (not an E1-E6 experiment)
- framework-check expectations are derived from the E0 matrix and the client trust policies; they are not E1-E6 hypotheses.
- rate: 2.0 req/s per client, connection policy new_per_request
- git: `fd1b4122421388021b1e3e1a1e722dcd983d5219` dirty=True
- versions: {"docker": "29.2.1 linux/arm64", "compose": "5.0.2", "nginx": "nginx version: nginx/1.30.9", "client": "Python 3.13.18 / OpenSSL 3.5.10 1 Dec 2026"}
- clock offset (vm − host): start -0.687 ms ± 0.099, end -0.576 ms ± 0.128
- restore verified by observation: **True**; failed runner commands: 0
- **framework validation: PASS** (24/24 phase×client checks, classification checks 5/5)

## Phase × client (steady state = requests starting ≥ settle time after phase begin)

| phase | client | n (steady) | expected | steady outcomes | file==runtime (steady) | pass |
|---|---|---|---|---|---|---|
| P1 server=old | client-a | 16 (13) | ok | {'ok': 13} | {'True': 13} | ✅ |
| P1 server=old | client-b | 16 (13) | ok | {'ok': 13} | {'True': 13} | ✅ |
| P1 server=old | client-c | 16 (13) | tls_verify_error:20 | {'tls_verify_error:20': 13} | {'True': 13} | ✅ |
| P2 server=new | client-a | 16 (13) | tls_verify_error:20 | {'tls_verify_error:20': 13} | {'True': 13} | ✅ |
| P2 server=new | client-b | 16 (13) | ok | {'ok': 13} | {'True': 13} | ✅ |
| P2 server=new | client-c | 16 (13) | ok | {'ok': 13} | {'True': 13} | ✅ |
| P3 a: file old->dual (per_request) | client-a | 12 (9) | ok | {'ok': 9} | {'True': 9} (exp True) | ✅ |
| P3 a: file old->dual (per_request) | client-b | 12 (9) | ok | {'ok': 9} | {'True': 9} (exp True) | ✅ |
| P3 a: file old->dual (per_request) | client-c | 12 (9) | ok | {'ok': 9} | {'True': 9} (exp True) | ✅ |
| P4 b: file dual->new, no restart (startup_only) | client-a | 12 (9) | ok | {'ok': 9} | {'True': 9} | ✅ |
| P4 b: file dual->new, no restart (startup_only) | client-b | 12 (9) | ok | {'ok': 9} | {'False': 9} (exp False) | ✅ |
| P4 b: file dual->new, no restart (startup_only) | client-c | 12 (9) | ok | {'ok': 9} | {'True': 9} | ✅ |
| P5 server=old, b runtime=dual file=new | client-a | 16 (13) | ok | {'ok': 13} | {'True': 13} | ✅ |
| P5 server=old, b runtime=dual file=new | client-b | 16 (13) | ok | {'ok': 13} | {'False': 13} (exp False) | ✅ |
| P5 server=old, b runtime=dual file=new | client-c | 16 (13) | tls_verify_error:20 | {'tls_verify_error:20': 13} | {'True': 13} | ✅ |
| P6 b restarted (runtime=new) | client-a | 16 (13) | ok | {'ok': 13} | {'True': 13} | ✅ |
| P6 b restarted (runtime=new) | client-b | 16 (13) | tls_verify_error:20 | {'tls_verify_error:20': 13} | {'True': 13} (exp True) | ✅ |
| P6 b restarted (runtime=new) | client-c | 16 (13) | tls_verify_error:20 | {'tls_verify_error:20': 13} | {'True': 13} | ✅ |
| P7 server stopped | client-a | 3 (2) | connect_error | {'connect_error': 2} | {'True': 2} | ✅ |
| P7 server stopped | client-b | 4 (3) | connect_error | {'connect_error': 3} | {'True': 3} | ✅ |
| P7 server stopped | client-c | 3 (2) | connect_error | {'connect_error': 2} | {'True': 2} | ✅ |
| P8 server started (profile from SERVER_CERT=old) | client-a | 12 (9) | ok | {'ok': 9} | {'True': 9} | ✅ |
| P8 server started (profile from SERVER_CERT=old) | client-b | 12 (9) | tls_verify_error:20 | {'tls_verify_error:20': 9} | {'True': 9} | ✅ |
| P8 server started (profile from SERVER_CERT=old) | client-c | 12 (9) | tls_verify_error:20 | {'tls_verify_error:20': 9} | {'True': 9} | ✅ |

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
| R0011 | clients.start_agents | {"mode": "agent", "rate_hz": 2.0} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0011 | clients.start_agents | {"mode": "agent", "rate_hz": 2.0} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0011 | clients.start_agents | {"mode": "agent", "rate_hz": 2.0} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0023 | server.switch_cert | {"profile": "new"} | client-a | OBSERVED | 213.1 | 102.0 | {"outcome": ["ok", "tls_verify_error:20"], "served_profile": ["old", null]} |
| R0023 | server.switch_cert | {"profile": "new"} | client-b | OBSERVED | 230.2 | 119.1 | {"served_profile": ["old", "new"]} |
| R0023 | server.switch_cert | {"profile": "new"} | client-c | OBSERVED | 232.1 | 121.0 | {"outcome": ["tls_verify_error:20", "ok"], "served_profile": [null, "new"]} |
| R0026 | client.trust_file_set | {"mode": "dual"} | client-a | OBSERVED | 598.7 | 459.0 | {"outcome": ["tls_verify_error:20", "ok"], "served_profile": [null, "new"], "runtime_sha": ["fe7250b102f5", "bfb337eded7c"], "file_sha": ["fe7250b102f5", "bfb337eded7c"]} |
| R0026 | client.trust_file_set | {"mode": "dual"} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0026 | client.trust_file_set | {"mode": "dual"} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0029 | client.trust_file_set | {"mode": "new"} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0029 | client.trust_file_set | {"mode": "new"} | client-b | OBSERVED | 467.3 | 325.5 | {"file_sha": ["bfb337eded7c", "f0bf10ad8966"]} |
| R0029 | client.trust_file_set | {"mode": "new"} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0032 | server.switch_cert | {"profile": "old"} | client-a | OBSERVED | 305.3 | 158.3 | {"served_profile": ["new", "old"]} |
| R0032 | server.switch_cert | {"profile": "old"} | client-b | OBSERVED | 319.9 | 172.9 | {"served_profile": ["new", "old"]} |
| R0032 | server.switch_cert | {"profile": "old"} | client-c | OBSERVED | 325.0 | 178.0 | {"outcome": ["ok", "tls_verify_error:20"], "served_profile": ["new", null]} |
| R0036 | client.restart | {} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0036 | client.restart | {} | client-b | OBSERVED | 772.1 | 180.8 | {"outcome": ["ok", "tls_verify_error:20"], "served_profile": ["old", null], "runtime_sha": ["bfb337eded7c", "f0bf10ad8966"], "process": ["0fdbdb1d", "d0abf631"]} |
| R0036 | client.restart | {} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0039 | server.stop | {} | client-a | OBSERVED | 295.6 | -97.4 | {"outcome": ["ok", "connect_error"], "served_profile": ["old", null]} |
| R0039 | server.stop | {} | client-b | OBSERVED | 181.0 | -212.0 | {"outcome": ["tls_verify_error:20", "connect_error"]} |
| R0039 | server.stop | {} | client-c | OBSERVED | 317.6 | -75.4 | {"outcome": ["tls_verify_error:20", "connect_error"]} |
| R0042 | server.start | {} | client-a | OBSERVED | 916.4 | -1793.2 | {"outcome": ["connect_error", "ok"], "served_profile": [null, "old"]} |
| R0042 | server.start | {} | client-b | OBSERVED | 1307.6 | -1402.0 | {"outcome": ["connect_error", "tls_verify_error:20"]} |
| R0042 | server.start | {} | client-c | OBSERVED | 939.0 | -1770.6 | {"outcome": ["connect_error", "tls_verify_error:20"]} |

## Agent lifecycle events

| t (s) | client | action | detail |
|---|---|---|---|
| 12.65 | client-a | process_start | {} |
| 12.652 | client-a | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 12.667 | client-b | process_start | {} |
| 12.669 | client-c | process_start | {} |
| 12.669 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "bfb337eded7c", "roots": ["CA Rotation Lab OLD Root CA G1", "CA Rotation Lab NEW Root CA G2"]}} |
| 12.671 | client-c | trust_load | {"reason": "startup", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 37.655 | client-a | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "bfb337eded7c", "mode": "dual"}} |
| 37.657 | client-a | trust_load | {"reason": "file_changed", "runtime": {"sha": "bfb337eded7c", "roots": ["CA Rotation Lab OLD Root CA G1", "CA Rotation Lab NEW Root CA G2"]}} |
| 43.671 | client-b | trust_file_change_observed | {"previous_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file": {"sha": "f0bf10ad8966", "mode": "new"}} |
| 58.17 | client-b | process_stop | {"reason": "signal"} |
| 58.533 | client-b | process_start | {} |
| 58.535 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 81.039 | client-b | process_stop | {"reason": "signal"} |
| 81.153 | client-a | process_stop | {"reason": "signal"} |
| 81.171 | client-c | process_stop | {"reason": "signal"} |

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
- requests_with_http_response: 240
- of_which_exactly_one_access_line: 240
- requests_without_http_response: 146
- of_which_with_access_line: 0
- access_lines_not_in_requests: 2
- of_which_classification_checks: 2

| client | requests tls_verify_error | diag s_client verify failures | error.log unknown_ca | reconciled | error.log by kind |
|---|---|---|---|---|---|
| - | 0 | 0 | - | - | {'other': 33} |
| client-a | 17 | 0 | 17 | True | {'client_closed': 1, 'tls_alert_unknown_ca': 17} |
| client-b | 32 | 1 | 33 | True | {'client_closed': 1, 'other': 1, 'tls_alert_unknown_ca': 33} |
| client-c | 84 | 1 | 85 | True | {'tls_alert_unknown_ca': 85} |

## Data quality

| client | requests | span s | effective rate | missed ticks | gaps > 2×interval | max gap ms | processes | null runtime trust |
|---|---|---|---|---|---|---|---|---|
| client-a | 129 | 68.0 | 1.882 | 8 | 4 | 1507.4 | 1 | 0 |
| client-b | 128 | 67.9 | 1.871 | 8 | 4 | 1506.6 | 2 | 0 |
| client-c | 129 | 68.0 | 1.882 | 8 | 4 | 1505.6 | 1 | 0 |
