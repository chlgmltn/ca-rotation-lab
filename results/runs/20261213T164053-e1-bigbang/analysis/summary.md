# Run 20261213T164053-e1-bigbang

- scenario: `e1-bigbang` — E1 Big Bang: server NEW and trust-new at T0, clients apply at a/b/c delays
- E1/E2 run (docs/13). Only S0 has expectations: it is the precondition that every client connects with OLD trust. Hypotheses are compared in docs/14, not here.
- rate: 2.0 req/s per client, connection policy new_per_request
- git: `3f6f0379a7874945577df3c8cecfc9d65032afe3` dirty=True
- versions: {"docker": "29.2.1 linux/arm64", "compose": "5.0.2", "nginx": "nginx version: nginx/1.30.9", "client": "Python 3.13.18 / OpenSSL 3.5.10 1 Dec 2026"}
- clock offset (vm − host): start -0.624 ms ± 0.100, end -0.531 ms ± 0.121
- restore verified by observation: **True**; failed runner commands: 0
- **run validity: VALID** (S0 precondition 6/6; validity is not a hypothesis result)


## Rotation (Phase 3B, docs/13)

- run validity: **VALID**
- strategy `big_bang`, window [T0, T0+45 s), common window [T0, T0+45 s)
- max schedule lateness of state changes: 91.6 ms; gates: []
- completion (server NEW seen in access log and every client's runtime = final bundle): T0+30.203 s
- server switch requested at T0+[0.0] s, command completed T0+[0.091] s; access log first NEW T0+0.212 s, last OLD T0+None s; first client success served NEW T0+0.21 s

### Schedule (planned vs actual, seconds after T0)

| event | action | target | params | planned | requested | completed | late ms | exit |
|---|---|---|---|---|---|---|---|---|
| R0019 | server.switch_cert | server | {"profile": "new"} | 0 | 0.0 | 0.091 | 0.1 | 0 |
| R0020 | client.trust_file_set | client-a | {"mode": "new", "apply": true} | 0 | 0.092 | 0.18 | 91.6 | 0 |
| R0021 | diagnostic.tls_diag | client-a | {"label": "T+8 server NEW, b/c still old", "file": "D004-client-a.txt"} | 8 | 8.005 | 8.196 | 0.0 | 0 |
| R0024 | client.trust_file_set | client-b | {"mode": "new", "apply": true} | 20 | 20.005 | 20.139 | 0.0 | 0 |
| R0025 | client.restart | client-b | {"apply": true, "mode": "new"} | 20 | 20.139 | 20.884 | 0.0 | 0 |
| R0026 | client.trust_file_set | client-c | {"mode": "new", "apply": true} | 30 | 30.005 | 30.126 | 0.0 | 0 |
| R0027 | diagnostic.tls_diag | client-a | {"label": "T+40 all applied", "file": "D007-client-a.txt"} | 40 | 40.005 | 40.216 | 0.0 | 0 |

### Requests by window (diagnostics and checks are not included)

| window | client | attempts | ok | success rate | TLS verified | verify errors (codes) | HTTPS 2xx | HTTP error | connect/other TLS fail |
|---|---|---|---|---|---|---|---|---|---|
| S0 | client-a | 21 | 21 | 1.0 | 21 | 0  | 21 | 0 | 0 |
| S0 | client-b | 21 | 21 | 1.0 | 21 | 0  | 21 | 0 | 0 |
| S0 | client-c | 21 | 21 | 1.0 | 21 | 0  | 21 | 0 | 0 |
| S0 | ALL | 63 | 63 | 1.0 | 63 | 0  | 63 | 0 | 0 |
| rotation | client-a | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| rotation | client-b | 89 | 48 | 0.5393 | 48 | 41 {'20': 41} | 48 | 0 | 0 |
| rotation | client-c | 90 | 30 | 0.3333 | 30 | 60 {'20': 60} | 30 | 0 | 0 |
| rotation | ALL | 269 | 168 | 0.6245 | 168 | 101 {'20': 101} | 168 | 0 | 0 |
| common | client-a | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| common | client-b | 89 | 48 | 0.5393 | 48 | 41 {'20': 41} | 48 | 0 | 0 |
| common | client-c | 90 | 30 | 0.3333 | 30 | 60 {'20': 60} | 30 | 0 | 0 |
| common | ALL | 269 | 168 | 0.6245 | 168 | 101 {'20': 101} | 168 | 0 | 0 |
| T0-20 server NEW, a applied | client-a | 40 | 40 | 1.0 | 40 | 0  | 40 | 0 | 0 |
| T0-20 server NEW, a applied | client-b | 40 | 0 | 0.0 | 0 | 40 {'20': 40} | 0 | 0 | 0 |
| T0-20 server NEW, a applied | client-c | 40 | 0 | 0.0 | 0 | 40 {'20': 40} | 0 | 0 | 0 |
| T0-20 server NEW, a applied | ALL | 120 | 40 | 0.3333 | 40 | 80 {'20': 80} | 40 | 0 | 0 |
| T20-30 b applied | client-a | 20 | 20 | 1.0 | 20 | 0  | 20 | 0 | 0 |
| T20-30 b applied | client-b | 19 | 18 | 0.9474 | 18 | 1 {'20': 1} | 18 | 0 | 0 |
| T20-30 b applied | client-c | 20 | 0 | 0.0 | 0 | 20 {'20': 20} | 0 | 0 | 0 |
| T20-30 b applied | ALL | 59 | 38 | 0.6441 | 38 | 21 {'20': 21} | 38 | 0 | 0 |
| T30-45 c applied | client-a | 30 | 30 | 1.0 | 30 | 0  | 30 | 0 | 0 |
| T30-45 c applied | client-b | 30 | 30 | 1.0 | 30 | 0  | 30 | 0 | 0 |
| T30-45 c applied | client-c | 30 | 30 | 1.0 | 30 | 0  | 30 | 0 | 0 |
| T30-45 c applied | ALL | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| overall | client-a | 115 | 115 | 1.0 | 115 | 0  | 115 | 0 | 0 |
| overall | client-b | 114 | 73 | 0.6404 | 73 | 41 {'20': 41} | 73 | 0 | 0 |
| overall | client-c | 115 | 55 | 0.4783 | 55 | 60 {'20': 60} | 55 | 0 | 0 |
| overall | ALL | 344 | 243 | 0.7064 | 243 | 101 {'20': 101} | 243 | 0 | 0 |
| transition | client-a | 60 | 60 | 1.0 | 60 | 0  | 60 | 0 | 0 |
| transition | client-b | 60 | 19 | 0.3167 | 19 | 41 {'20': 41} | 19 | 0 | 0 |
| transition | client-c | 61 | 1 | 0.0164 | 1 | 60 {'20': 60} | 1 | 0 | 0 |
| transition | ALL | 181 | 80 | 0.442 | 80 | 101 {'20': 101} | 80 | 0 | 0 |

### Outage episodes (consecutive non-ok requests; duration = first fail → first ok after)

| client | first fail (T0+s) | last fail | recovered | failed requests | outcomes | duration s | lower bound s |
|---|---|---|---|---|---|---|---|
| client-a | — | — | — | 0 | — | 0 | 0 |
| client-b | 0.199 | 20.197 | 21.037 | 41 | {'tls_verify_error:20': 41} | 20.838 | 19.998 |
| client-c | 0.199 | 29.698 | 30.203 | 60 | {'tls_verify_error:20': 60} | 30.004 | 29.499 |

### Controls

| client | runtime = final bundle first seen (T0+s) | requests with file≠runtime in window | gaps > 2× interval (T0+s, s) | processes | final state |
|---|---|---|---|---|---|
| client-a | 0.21 | 0  | [] | 1 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |
| client-b | 21.037 | 1 [20.197] | [] | 2 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |
| client-c | 30.203 | 0  | [] | 1 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |

### OpenSSL diagnostics: served chain vs trust file

| label | client | trust file | served leaf issuer | s_client verify code | offline verify error |
|---|---|---|---|---|---|
| S0 | client-a | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| S0 | client-b | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| S0 | client-c | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| T+8 server NEW, b/c still old | client-a | new | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |
| T+8 server NEW, b/c still old | client-b | old | CN=CA Rotation Lab NEW Intermediate CA G2 | 20 | 20 |
| T+8 server NEW, b/c still old | client-c | old | CN=CA Rotation Lab NEW Intermediate CA G2 | 20 | 20 |
| T+40 all applied | client-a | new | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |
| T+40 all applied | client-b | new | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |
| T+40 all applied | client-c | new | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |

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
| R0019 | server.switch_cert | {"profile": "new"} | client-a | UNKNOWN | None | None |  |
| R0019 | server.switch_cert | {"profile": "new"} | client-b | UNKNOWN | None | None |  |
| R0019 | server.switch_cert | {"profile": "new"} | client-c | UNKNOWN | None | None |  |
| R0020 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | OBSERVED | 118.7 | 30.1 | {"served_profile": ["old", "new"], "runtime_sha": ["fe7250b102f5", "f0bf10ad8966"], "file_sha": ["fe7250b102f5", "f0bf10ad8966"]} |
| R0020 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | OBSERVED | 107.0 | 18.4 | {"outcome": ["ok", "tls_verify_error:20"], "served_profile": ["old", null]} |
| R0020 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | OBSERVED | 107.6 | 19.0 | {"outcome": ["ok", "tls_verify_error:20"], "served_profile": ["old", null]} |
| R0024 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | UNKNOWN | None | None |  |
| R0024 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | UNKNOWN | None | None |  |
| R0024 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | UNKNOWN | None | None |  |
| R0025 | client.restart | {"apply": true, "mode": "new"} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0025 | client.restart | {"apply": true, "mode": "new"} | client-b | OBSERVED | 57.5 | -687.0 | {"file_sha": ["fe7250b102f5", "f0bf10ad8966"]} |
| R0025 | client.restart | {"apply": true, "mode": "new"} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0026 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0026 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0026 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | OBSERVED | 198.0 | 76.6 | {"outcome": ["tls_verify_error:20", "ok"], "served_profile": [null, "new"], "runtime_sha": ["fe7250b102f5", "f0bf10ad8966"], "file_sha": ["fe7250b102f5", "f0bf10ad8966"]} |

## Agent lifecycle events

| t (s) | client | action | detail |
|---|---|---|---|
| 12.418 | client-c | process_start | {} |
| 12.418 | client-b | process_start | {} |
| 12.419 | client-c | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 12.42 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 12.429 | client-a | process_start | {} |
| 12.431 | client-a | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 24.433 | client-a | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "f0bf10ad8966", "mode": "new"}} |
| 24.434 | client-a | trust_load | {"reason": "file_changed", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 44.42 | client-b | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "f0bf10ad8966", "mode": "new"}} |
| 44.921 | client-b | process_stop | {"reason": "signal"} |
| 45.259 | client-b | process_start | {} |
| 45.26 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 54.425 | client-c | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "f0bf10ad8966", "mode": "new"}} |
| 54.426 | client-c | trust_load | {"reason": "file_changed", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 69.765 | client-b | process_stop | {"reason": "signal"} |
| 69.92 | client-c | process_stop | {"reason": "signal"} |
| 69.931 | client-a | process_stop | {"reason": "signal"} |

## OpenSSL diagnostics (basis = trust FILE, separate process)

| diag | client | label | trust file mode | s_client verify code | offline verify exit / error | served chain leaf issuer |
|---|---|---|---|---|---|---|
| D001-client-a | client-a | S0 | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D002-client-b | client-b | S0 | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D003-client-c | client-c | S0 | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D004-client-a | client-a | T+8 server NEW, b/c still old | new | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D005-client-b | client-b | T+8 server NEW, b/c still old | old | 20 | 2 / 20 | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D006-client-c | client-c | T+8 server NEW, b/c still old | old | 20 | 2 / 20 | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D007-client-a | client-a | T+40 all applied | new | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D008-client-b | client-b | T+40 all applied | new | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D009-client-c | client-c | T+40 all applied | new | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |

## Classification checks (one-shot, same request code path)

| args | expected | actual | match |
|---|---|---|---|

## Server log correlation (integrity of the join, not an E5 result)

- access_lines: 243
- requests_with_http_response: 243
- of_which_exactly_one_access_line: 243
- requests_without_http_response: 101
- of_which_with_access_line: 0
- access_lines_not_in_requests: 0
- of_which_classification_checks: 0

| client | requests tls_verify_error | diag s_client verify failures | error.log unknown_ca | reconciled | error.log by kind |
|---|---|---|---|---|---|
| - | 0 | 0 | - | - | {'other': 10} |
| client-a | 0 | 0 | 0 | True | {'client_closed': 3} |
| client-b | 41 | 1 | 42 | True | {'client_closed': 2, 'tls_alert_unknown_ca': 42} |
| client-c | 60 | 1 | 61 | True | {'client_closed': 2, 'tls_alert_unknown_ca': 61} |

## Data quality

| client | requests | span s | effective rate | missed ticks | gaps > 2×interval | max gap ms | processes | null runtime trust |
|---|---|---|---|---|---|---|---|---|
| client-a | 115 | 57.0 | 2.0 | 0 | 0 | 504.0 | 1 | 0 |
| client-b | 114 | 56.8 | 1.988 | 0 | 0 | 840.1 | 2 | 0 |
| client-c | 115 | 57.0 | 2.0 | 0 | 0 | 505.1 | 1 | 0 |
