# Run 20261213T163749-e1-clients-first

- scenario: `e1-clients-first` — E1' (H1'): trust-new applied at a/b/c delays first, server NEW after the last client
- E1/E2 run (docs/13). Only S0 has expectations: it is the precondition that every client connects with OLD trust. Hypotheses are compared in docs/14, not here.
- rate: 2.0 req/s per client, connection policy new_per_request
- git: `3f6f0379a7874945577df3c8cecfc9d65032afe3` dirty=True
- versions: {"docker": "29.2.1 linux/arm64", "compose": "5.0.2", "nginx": "nginx version: nginx/1.30.9", "client": "Python 3.13.18 / OpenSSL 3.5.10 1 Dec 2026"}
- clock offset (vm − host): start -0.490 ms ± 0.096, end -0.478 ms ± 0.121
- restore verified by observation: **True**; failed runner commands: 0
- **run validity: VALID** (S0 precondition 6/6; validity is not a hypothesis result)


## Rotation (Phase 3B, docs/13)

- run validity: **VALID**
- strategy `big_bang_clients_first`, window [T0, T0+45 s), common window [T0, T0+45 s)
- max schedule lateness of state changes: 154.2 ms; gates: []
- completion (server NEW seen in access log and every client's runtime = final bundle): T0+30.597 s
- server switch requested at T0+[30.154] s, command completed T0+[30.269] s; access log first NEW T0+30.49 s, last OLD T0+30.095 s; first client success served NEW T0+30.483 s

### Schedule (planned vs actual, seconds after T0)

| event | action | target | params | planned | requested | completed | late ms | exit |
|---|---|---|---|---|---|---|---|---|
| R0019 | client.trust_file_set | client-a | {"mode": "new", "apply": true} | 0 | 0.0 | 0.082 | 0.1 | 0 |
| R0020 | diagnostic.tls_diag | client-a | {"label": "T+8 a new-only, server OLD", "file": "D004-client-a.txt"} | 8 | 8.001 | 8.208 | 0.0 | 0 |
| R0023 | client.trust_file_set | client-b | {"mode": "new", "apply": true} | 20 | 20.005 | 20.147 | 0.0 | 0 |
| R0024 | client.restart | client-b | {"apply": true, "mode": "new"} | 20 | 20.148 | 20.824 | 0.0 | 0 |
| R0025 | client.trust_file_set | client-c | {"mode": "new", "apply": true} | 30 | 30.005 | 30.154 | 0.0 | 0 |
| R0026 | server.switch_cert | server | {"profile": "new"} | 30 | 30.154 | 30.269 | 154.2 | 0 |
| R0027 | diagnostic.tls_diag | client-a | {"label": "T+40 all applied, server NEW", "file": "D007-client-a.txt"} | 40 | 40.005 | 40.206 | 0.0 | 0 |

### Requests by window (diagnostics and checks are not included)

| window | client | attempts | ok | success rate | TLS verified | verify errors (codes) | HTTPS 2xx | HTTP error | connect/other TLS fail |
|---|---|---|---|---|---|---|---|---|---|
| S0 | client-a | 21 | 21 | 1.0 | 21 | 0  | 21 | 0 | 0 |
| S0 | client-b | 21 | 21 | 1.0 | 21 | 0  | 21 | 0 | 0 |
| S0 | client-c | 21 | 21 | 1.0 | 21 | 0  | 21 | 0 | 0 |
| S0 | ALL | 63 | 63 | 1.0 | 63 | 0  | 63 | 0 | 0 |
| rotation | client-a | 90 | 29 | 0.3222 | 29 | 61 {'20': 61} | 29 | 0 | 0 |
| rotation | client-b | 90 | 71 | 0.7889 | 71 | 19 {'20': 19} | 71 | 0 | 0 |
| rotation | client-c | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| rotation | ALL | 270 | 190 | 0.7037 | 190 | 80 {'20': 80} | 190 | 0 | 0 |
| common | client-a | 90 | 29 | 0.3222 | 29 | 61 {'20': 61} | 29 | 0 | 0 |
| common | client-b | 90 | 71 | 0.7889 | 71 | 19 {'20': 19} | 71 | 0 | 0 |
| common | client-c | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| common | ALL | 270 | 190 | 0.7037 | 190 | 80 {'20': 80} | 190 | 0 | 0 |
| T0-20 a applied (server old) | client-a | 40 | 0 | 0.0 | 0 | 40 {'20': 40} | 0 | 0 | 0 |
| T0-20 a applied (server old) | client-b | 40 | 40 | 1.0 | 40 | 0  | 40 | 0 | 0 |
| T0-20 a applied (server old) | client-c | 40 | 40 | 1.0 | 40 | 0  | 40 | 0 | 0 |
| T0-20 a applied (server old) | ALL | 120 | 80 | 0.6667 | 80 | 40 {'20': 40} | 80 | 0 | 0 |
| T20-30 b applied (server old) | client-a | 20 | 0 | 0.0 | 0 | 20 {'20': 20} | 0 | 0 | 0 |
| T20-30 b applied (server old) | client-b | 20 | 1 | 0.05 | 1 | 19 {'20': 19} | 1 | 0 | 0 |
| T20-30 b applied (server old) | client-c | 20 | 20 | 1.0 | 20 | 0  | 20 | 0 | 0 |
| T20-30 b applied (server old) | ALL | 60 | 21 | 0.35 | 21 | 39 {'20': 39} | 21 | 0 | 0 |
| T30-45 c applied, server NEW | client-a | 30 | 29 | 0.9667 | 29 | 1 {'20': 1} | 29 | 0 | 0 |
| T30-45 c applied, server NEW | client-b | 30 | 30 | 1.0 | 30 | 0  | 30 | 0 | 0 |
| T30-45 c applied, server NEW | client-c | 30 | 30 | 1.0 | 30 | 0  | 30 | 0 | 0 |
| T30-45 c applied, server NEW | ALL | 90 | 89 | 0.9889 | 89 | 1 {'20': 1} | 89 | 0 | 0 |
| overall | client-a | 115 | 54 | 0.4696 | 54 | 61 {'20': 61} | 54 | 0 | 0 |
| overall | client-b | 114 | 95 | 0.8333 | 95 | 19 {'20': 19} | 95 | 0 | 0 |
| overall | client-c | 115 | 115 | 1.0 | 115 | 0  | 115 | 0 | 0 |
| overall | ALL | 344 | 264 | 0.7674 | 264 | 80 {'20': 80} | 264 | 0 | 0 |
| transition | client-a | 61 | 0 | 0.0 | 0 | 61 {'20': 61} | 0 | 0 | 0 |
| transition | client-b | 61 | 42 | 0.6885 | 42 | 19 {'20': 19} | 42 | 0 | 0 |
| transition | client-c | 62 | 62 | 1.0 | 62 | 0  | 62 | 0 | 0 |
| transition | ALL | 184 | 104 | 0.5652 | 104 | 80 {'20': 80} | 104 | 0 | 0 |

### Outage episodes (consecutive non-ok requests; duration = first fail → first ok after)

| client | first fail (T0+s) | last fail | recovered | failed requests | outcomes | duration s | lower bound s |
|---|---|---|---|---|---|---|---|
| client-a | 0.107 | 30.116 | 30.617 | 61 | {'tls_verify_error:20': 61} | 30.51 | 30.009 |
| client-b | 20.977 | 29.982 | 30.483 | 19 | {'tls_verify_error:20': 19} | 9.506 | 9.006 |
| client-c | — | — | — | 0 | — | 0 | 0 |

### Controls

| client | runtime = final bundle first seen (T0+s) | requests with file≠runtime in window | gaps > 2× interval (T0+s, s) | processes | final state |
|---|---|---|---|---|---|
| client-a | 0.107 | 0  | [] | 1 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |
| client-b | 20.977 | 0  | [] | 2 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |
| client-c | 30.597 | 0  | [] | 1 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |

### OpenSSL diagnostics: served chain vs trust file

| label | client | trust file | served leaf issuer | s_client verify code | offline verify error |
|---|---|---|---|---|---|
| S0 | client-a | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| S0 | client-b | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| S0 | client-c | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| T+8 a new-only, server OLD | client-a | new | CN=CA Rotation Lab OLD Intermediate CA G1 | 20 | 20 |
| T+8 a new-only, server OLD | client-b | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| T+8 a new-only, server OLD | client-c | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| T+40 all applied, server NEW | client-a | new | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |
| T+40 all applied, server NEW | client-b | new | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |
| T+40 all applied, server NEW | client-c | new | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |

## Phase × client (steady state = requests starting ≥ settle time after phase begin)

| phase | client | n (steady) | expected | steady outcomes | file==runtime (steady) | pass |
|---|---|---|---|---|---|---|
| S0 pre-rotation (all trust old, server old) | client-a | 20 (17) | ok | {'ok': 17} | {'True': 17} | ✅ |
| S0 pre-rotation (all trust old, server old) | client-b | 20 (17) | ok | {'ok': 17} | {'True': 17} | ✅ |
| S0 pre-rotation (all trust old, server old) | client-c | 20 (17) | ok | {'ok': 17} | {'True': 17} | ✅ |
| tail | client-a | 9 (6) | None | {'ok': 6} | {'True': 6} | ✅ |
| tail | client-b | 9 (6) | None | {'ok': 6} | {'True': 6} | ✅ |
| tail | client-c | 9 (6) | None | {'ok': 6} | {'True': 6} | ✅ |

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
| R0009 | client.trust_file_set | {"mode": "old"} | client-a | UNKNOWN | None | None |  |
| R0009 | client.trust_file_set | {"mode": "old"} | client-b | UNKNOWN | None | None |  |
| R0009 | client.trust_file_set | {"mode": "old"} | client-c | UNKNOWN | None | None |  |
| R0010 | client.trust_file_set | {"mode": "old"} | client-a | UNKNOWN | None | None |  |
| R0010 | client.trust_file_set | {"mode": "old"} | client-b | UNKNOWN | None | None |  |
| R0010 | client.trust_file_set | {"mode": "old"} | client-c | UNKNOWN | None | None |  |
| R0011 | clients.start_agents | {"mode": "agent", "rate_hz": 2.0} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0011 | clients.start_agents | {"mode": "agent", "rate_hz": 2.0} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0011 | clients.start_agents | {"mode": "agent", "rate_hz": 2.0} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0019 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | OBSERVED | 107.2 | 25.0 | {"outcome": ["ok", "tls_verify_error:20"], "served_profile": ["old", null], "runtime_sha": ["fe7250b102f5", "f0bf10ad8966"], "file_sha": ["fe7250b102f5", "f0bf10ad8966"]} |
| R0019 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0019 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0023 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0023 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0023 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0024 | client.restart | {"apply": true, "mode": "new"} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0024 | client.restart | {"apply": true, "mode": "new"} | client-b | OBSERVED | 829.0 | 152.5 | {"outcome": ["ok", "tls_verify_error:20"], "served_profile": ["old", null], "runtime_sha": ["fe7250b102f5", "f0bf10ad8966"], "file_sha": ["fe7250b102f5", "f0bf10ad8966"], "process": ["860f974f", "265c2129"]} |
| R0024 | client.restart | {"apply": true, "mode": "new"} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0025 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0025 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | UNKNOWN | None | None |  |
| R0025 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0026 | server.switch_cert | {"profile": "new"} | client-a | OBSERVED | 462.7 | 347.8 | {"outcome": ["tls_verify_error:20", "ok"], "served_profile": [null, "new"]} |
| R0026 | server.switch_cert | {"profile": "new"} | client-b | OBSERVED | 328.9 | 214.0 | {"outcome": ["tls_verify_error:20", "ok"], "served_profile": [null, "new"]} |
| R0026 | server.switch_cert | {"profile": "new"} | client-c | OBSERVED | 442.8 | 327.9 | {"served_profile": ["old", "new"], "runtime_sha": ["fe7250b102f5", "f0bf10ad8966"], "file_sha": ["fe7250b102f5", "f0bf10ad8966"]} |

## Agent lifecycle events

| t (s) | client | action | detail |
|---|---|---|---|
| 12.531 | client-c | process_start | {} |
| 12.533 | client-c | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 12.556 | client-a | process_start | {} |
| 12.557 | client-a | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 12.57 | client-b | process_start | {} |
| 12.572 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 24.55 | client-a | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "f0bf10ad8966", "mode": "new"}} |
| 24.55 | client-a | trust_load | {"reason": "file_changed", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 45.073 | client-b | process_stop | {"reason": "signal"} |
| 45.418 | client-b | process_start | {} |
| 45.419 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 55.039 | client-c | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "f0bf10ad8966", "mode": "new"}} |
| 55.04 | client-c | trust_load | {"reason": "file_changed", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 69.921 | client-b | process_stop | {"reason": "signal"} |
| 70.034 | client-c | process_stop | {"reason": "signal"} |
| 70.057 | client-a | process_stop | {"reason": "signal"} |

## OpenSSL diagnostics (basis = trust FILE, separate process)

| diag | client | label | trust file mode | s_client verify code | offline verify exit / error | served chain leaf issuer |
|---|---|---|---|---|---|---|
| D001-client-a | client-a | S0 | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D002-client-b | client-b | S0 | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D003-client-c | client-c | S0 | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D004-client-a | client-a | T+8 a new-only, server OLD | new | 20 | 2 / 20 | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D005-client-b | client-b | T+8 a new-only, server OLD | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D006-client-c | client-c | T+8 a new-only, server OLD | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D007-client-a | client-a | T+40 all applied, server NEW | new | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D008-client-b | client-b | T+40 all applied, server NEW | new | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D009-client-c | client-c | T+40 all applied, server NEW | new | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |

## Classification checks (one-shot, same request code path)

| args | expected | actual | match |
|---|---|---|---|

## Server log correlation (integrity of the join, not an E5 result)

- access_lines: 264
- requests_with_http_response: 264
- of_which_exactly_one_access_line: 264
- requests_without_http_response: 80
- of_which_with_access_line: 0
- access_lines_not_in_requests: 0
- of_which_classification_checks: 0

| client | requests tls_verify_error | diag s_client verify failures | error.log unknown_ca | reconciled | error.log by kind |
|---|---|---|---|---|---|
| - | 0 | 0 | - | - | {'other': 10} |
| client-a | 61 | 1 | 62 | True | {'client_closed': 2, 'tls_alert_unknown_ca': 62} |
| client-b | 19 | 0 | 19 | True | {'client_closed': 3, 'tls_alert_unknown_ca': 19} |
| client-c | 0 | 0 | 0 | True | {'client_closed': 3} |

## Data quality

| client | requests | span s | effective rate | missed ticks | gaps > 2×interval | max gap ms | processes | null runtime trust |
|---|---|---|---|---|---|---|---|---|
| client-a | 115 | 57.0 | 2.0 | 0 | 0 | 509.5 | 1 | 0 |
| client-b | 114 | 56.8 | 1.988 | 0 | 0 | 855.3 | 2 | 0 |
| client-c | 115 | 57.0 | 2.0 | 0 | 0 | 521.5 | 1 | 0 |
