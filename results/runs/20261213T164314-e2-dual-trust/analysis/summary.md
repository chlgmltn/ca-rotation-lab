# Run 20261213T164314-e2-dual-trust

- scenario: `e2-dual-trust` — E2 Dual Trust: (1) dual at a/b/c delays, gate, (2) server NEW, (3) new at a/b/c delays
- E1/E2 run (docs/13). Only S0 has expectations: it is the precondition that every client connects with OLD trust. Hypotheses are compared in docs/14, not here.
- rate: 2.0 req/s per client, connection policy new_per_request
- git: `3f6f0379a7874945577df3c8cecfc9d65032afe3` dirty=True
- versions: {"docker": "29.2.1 linux/arm64", "compose": "5.0.2", "nginx": "nginx version: nginx/1.30.9", "client": "Python 3.13.18 / OpenSSL 3.5.10 1 Dec 2026"}
- clock offset (vm − host): start -0.697 ms ± 0.100, end -0.414 ms ± 0.119
- restore verified by observation: **True**; failed runner commands: 0
- **run validity: VALID** (S0 precondition 6/6; validity is not a hypothesis result)


## Rotation (Phase 3B, docs/13)

- run validity: **VALID**
- strategy `dual_trust`, window [T0, T0+85 s), common window [T0, T0+45 s)
- max schedule lateness of state changes: 0.1 ms; gates: ['gate.confirmed']
- completion (server NEW seen in access log and every client's runtime = final bundle): T0+70.611 s
- server switch requested at T0+[36.005] s, command completed T0+[36.148] s; access log first NEW T0+36.458 s, last OLD T0+36.125 s; first client success served NEW T0+36.454 s

### Schedule (planned vs actual, seconds after T0)

| event | action | target | params | planned | requested | completed | late ms | exit |
|---|---|---|---|---|---|---|---|---|
| R0019 | client.trust_file_set | client-a | {"mode": "dual", "apply": true} | 0 | 0.0 | 0.126 | 0.1 | 0 |
| R0020 | client.trust_file_set | client-b | {"mode": "dual", "apply": true} | 20 | 20.003 | 20.186 | 0.0 | 0 |
| R0021 | client.restart | client-b | {"apply": true, "mode": "dual"} | 20 | 20.186 | 20.787 | 0.0 | 0 |
| R0022 | client.trust_file_set | client-c | {"mode": "dual", "apply": true} | 30 | 30.0 | 30.137 | 0.0 | 0 |
| R0023 | gate.confirmed | None | {"mode": "dual", "observed": {"client-a": {"ok": true, "requests_seen": 3, "runtime_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "expected_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file_matches_runtime": true, "instance_id": "6e860673439f473988faae09b8256144"}, "client-b": {"ok": true, "requests_seen": 3, "runtime_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "expected_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file_matches_runtime": true, "instance_id": "a30356c9e31443a0a3a396c9021f3d7b"}, "client-c": {"ok": true, "requests_seen": 4, "runtime_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "expected_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file_matches_runtime": true, "instance_id": "d4c88f1e64ae458eb2fe4ab9ae74a57a"}}} | 31 | 33.254 | None | 0.0 | None |
| R0024 | diagnostic.tls_diag | client-a | {"label": "T+33 dual, server OLD", "file": "D004-client-a.txt"} | 33 | 33.255 | 33.439 | 255.2 | 0 |
| R0027 | server.switch_cert | server | {"profile": "new"} | 36 | 36.005 | 36.148 | 0.0 | 0 |
| R0028 | diagnostic.tls_diag | client-a | {"label": "T+38 dual, server NEW", "file": "D007-client-a.txt"} | 38 | 38.005 | 38.199 | 0.0 | 0 |
| R0031 | client.trust_file_set | client-a | {"mode": "new", "apply": true} | 40 | 40.005 | 40.141 | 0.0 | 0 |
| R0032 | client.trust_file_set | client-b | {"mode": "new", "apply": true} | 60 | 60.005 | 60.14 | 0.0 | 0 |
| R0033 | client.restart | client-b | {"apply": true, "mode": "new"} | 60 | 60.141 | 60.655 | 0.0 | 0 |
| R0034 | client.trust_file_set | client-c | {"mode": "new", "apply": true} | 70 | 70.005 | 70.128 | 0.0 | 0 |
| R0035 | diagnostic.tls_diag | client-a | {"label": "T+80 all new", "file": "D010-client-a.txt"} | 80 | 80.0 | 80.185 | 0.0 | 0 |

### Requests by window (diagnostics and checks are not included)

| window | client | attempts | ok | success rate | TLS verified | verify errors (codes) | HTTPS 2xx | HTTP error | connect/other TLS fail |
|---|---|---|---|---|---|---|---|---|---|
| S0 | client-a | 21 | 21 | 1.0 | 21 | 0  | 21 | 0 | 0 |
| S0 | client-b | 21 | 21 | 1.0 | 21 | 0  | 21 | 0 | 0 |
| S0 | client-c | 21 | 21 | 1.0 | 21 | 0  | 21 | 0 | 0 |
| S0 | ALL | 63 | 63 | 1.0 | 63 | 0  | 63 | 0 | 0 |
| rotation | client-a | 170 | 170 | 1.0 | 170 | 0  | 170 | 0 | 0 |
| rotation | client-b | 169 | 169 | 1.0 | 169 | 0  | 169 | 0 | 0 |
| rotation | client-c | 170 | 170 | 1.0 | 170 | 0  | 170 | 0 | 0 |
| rotation | ALL | 509 | 509 | 1.0 | 509 | 0  | 509 | 0 | 0 |
| common | client-a | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| common | client-b | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| common | client-c | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| common | ALL | 270 | 270 | 1.0 | 270 | 0  | 270 | 0 | 0 |
| (1) T0-36 dual applied (server old) | client-a | 72 | 72 | 1.0 | 72 | 0  | 72 | 0 | 0 |
| (1) T0-36 dual applied (server old) | client-b | 72 | 72 | 1.0 | 72 | 0  | 72 | 0 | 0 |
| (1) T0-36 dual applied (server old) | client-c | 72 | 72 | 1.0 | 72 | 0  | 72 | 0 | 0 |
| (1) T0-36 dual applied (server old) | ALL | 216 | 216 | 1.0 | 216 | 0  | 216 | 0 | 0 |
| (2) T36-40 server NEW | client-a | 8 | 8 | 1.0 | 8 | 0  | 8 | 0 | 0 |
| (2) T36-40 server NEW | client-b | 8 | 8 | 1.0 | 8 | 0  | 8 | 0 | 0 |
| (2) T36-40 server NEW | client-c | 8 | 8 | 1.0 | 8 | 0  | 8 | 0 | 0 |
| (2) T36-40 server NEW | ALL | 24 | 24 | 1.0 | 24 | 0  | 24 | 0 | 0 |
| (3) T40-85 new applied | client-a | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| (3) T40-85 new applied | client-b | 89 | 89 | 1.0 | 89 | 0  | 89 | 0 | 0 |
| (3) T40-85 new applied | client-c | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| (3) T40-85 new applied | ALL | 269 | 269 | 1.0 | 269 | 0  | 269 | 0 | 0 |
| overall | client-a | 195 | 195 | 1.0 | 195 | 0  | 195 | 0 | 0 |
| overall | client-b | 193 | 193 | 1.0 | 193 | 0  | 193 | 0 | 0 |
| overall | client-c | 195 | 195 | 1.0 | 195 | 0  | 195 | 0 | 0 |
| overall | ALL | 583 | 583 | 1.0 | 583 | 0  | 583 | 0 | 0 |
| transition | client-a | 141 | 141 | 1.0 | 141 | 0  | 141 | 0 | 0 |
| transition | client-b | 140 | 140 | 1.0 | 140 | 0  | 140 | 0 | 0 |
| transition | client-c | 142 | 142 | 1.0 | 142 | 0  | 142 | 0 | 0 |
| transition | ALL | 423 | 423 | 1.0 | 423 | 0  | 423 | 0 | 0 |

### Outage episodes (consecutive non-ok requests; duration = first fail → first ok after)

| client | first fail (T0+s) | last fail | recovered | failed requests | outcomes | duration s | lower bound s |
|---|---|---|---|---|---|---|---|
| client-a | — | — | — | 0 | — | 0 | 0 |
| client-b | — | — | — | 0 | — | 0 | 0 |
| client-c | — | — | — | 0 | — | 0 | 0 |

### Controls

| client | runtime = final bundle first seen (T0+s) | requests with file≠runtime in window | gaps > 2× interval (T0+s, s) | processes | final state |
|---|---|---|---|---|---|
| client-a | 40.624 | 0  | [] | 1 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |
| client-b | 60.807 | 0  | [] | 3 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |
| client-c | 70.611 | 0  | [] | 1 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |

### OpenSSL diagnostics: served chain vs trust file

| label | client | trust file | served leaf issuer | s_client verify code | offline verify error |
|---|---|---|---|---|---|
| S0 | client-a | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| S0 | client-b | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| S0 | client-c | old | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| T+33 dual, server OLD | client-a | dual | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| T+33 dual, server OLD | client-b | dual | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| T+33 dual, server OLD | client-c | dual | CN=CA Rotation Lab OLD Intermediate CA G1 | 0 | None |
| T+38 dual, server NEW | client-a | dual | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |
| T+38 dual, server NEW | client-b | dual | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |
| T+38 dual, server NEW | client-c | dual | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |
| T+80 all new | client-a | new | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |
| T+80 all new | client-b | new | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |
| T+80 all new | client-c | new | CN=CA Rotation Lab NEW Intermediate CA G2 | 0 | None |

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
| R0019 | client.trust_file_set | {"mode": "dual", "apply": true} | client-a | OBSERVED | 122.6 | -3.5 | {"runtime_sha": ["fe7250b102f5", "bfb337eded7c"], "file_sha": ["fe7250b102f5", "bfb337eded7c"]} |
| R0019 | client.trust_file_set | {"mode": "dual", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0019 | client.trust_file_set | {"mode": "dual", "apply": true} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0020 | client.trust_file_set | {"mode": "dual", "apply": true} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0020 | client.trust_file_set | {"mode": "dual", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0020 | client.trust_file_set | {"mode": "dual", "apply": true} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0021 | client.restart | {"apply": true, "mode": "dual"} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0021 | client.restart | {"apply": true, "mode": "dual"} | client-b | OBSERVED | 767.1 | 166.5 | {"runtime_sha": ["fe7250b102f5", "bfb337eded7c"], "file_sha": ["fe7250b102f5", "bfb337eded7c"], "process": ["11031bff", "a30356c9"]} |
| R0021 | client.restart | {"apply": true, "mode": "dual"} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0022 | client.trust_file_set | {"mode": "dual", "apply": true} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0022 | client.trust_file_set | {"mode": "dual", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0022 | client.trust_file_set | {"mode": "dual", "apply": true} | client-c | OBSERVED | 612.2 | 475.2 | {"runtime_sha": ["fe7250b102f5", "bfb337eded7c"], "file_sha": ["fe7250b102f5", "bfb337eded7c"]} |
| R0027 | server.switch_cert | {"profile": "new"} | client-a | OBSERVED | 621.2 | 478.6 | {"served_profile": ["old", "new"]} |
| R0027 | server.switch_cert | {"profile": "new"} | client-b | OBSERVED | 449.1 | 306.5 | {"served_profile": ["old", "new"]} |
| R0027 | server.switch_cert | {"profile": "new"} | client-c | OBSERVED | 603.9 | 461.2 | {"served_profile": ["old", "new"]} |
| R0031 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | OBSERVED | 619.3 | 483.2 | {"runtime_sha": ["bfb337eded7c", "f0bf10ad8966"], "file_sha": ["bfb337eded7c", "f0bf10ad8966"]} |
| R0031 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0031 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0032 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0032 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | UNKNOWN | None | None |  |
| R0032 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0033 | client.restart | {"apply": true, "mode": "new"} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0033 | client.restart | {"apply": true, "mode": "new"} | client-b | OBSERVED | 666.8 | 152.2 | {"runtime_sha": ["bfb337eded7c", "f0bf10ad8966"], "file_sha": ["bfb337eded7c", "f0bf10ad8966"], "process": ["a30356c9", "8fa494eb"]} |
| R0033 | client.restart | {"apply": true, "mode": "new"} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0034 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0034 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0034 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | OBSERVED | 605.7 | 482.6 | {"runtime_sha": ["bfb337eded7c", "f0bf10ad8966"], "file_sha": ["bfb337eded7c", "f0bf10ad8966"]} |

## Agent lifecycle events

| t (s) | client | action | detail |
|---|---|---|---|
| 12.542 | client-b | process_start | {} |
| 12.544 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 12.546 | client-c | process_start | {} |
| 12.548 | client-c | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 12.561 | client-a | process_start | {} |
| 12.563 | client-a | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 24.564 | client-a | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "bfb337eded7c", "mode": "dual"}} |
| 24.564 | client-a | trust_load | {"reason": "file_changed", "runtime": {"sha": "bfb337eded7c", "roots": ["CA Rotation Lab OLD Root CA G1", "CA Rotation Lab NEW Root CA G2"]}} |
| 45.048 | client-b | process_stop | {"reason": "signal"} |
| 45.393 | client-b | process_start | {} |
| 45.395 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "bfb337eded7c", "roots": ["CA Rotation Lab OLD Root CA G1", "CA Rotation Lab NEW Root CA G2"]}} |
| 55.052 | client-c | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "bfb337eded7c", "mode": "dual"}} |
| 55.054 | client-c | trust_load | {"reason": "file_changed", "runtime": {"sha": "bfb337eded7c", "roots": ["CA Rotation Lab OLD Root CA G1", "CA Rotation Lab NEW Root CA G2"]}} |
| 65.064 | client-a | trust_file_change_observed | {"previous_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file": {"sha": "f0bf10ad8966", "mode": "new"}} |
| 65.066 | client-a | trust_load | {"reason": "file_changed", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 84.9 | client-b | process_stop | {"reason": "signal"} |
| 85.248 | client-b | process_start | {} |
| 85.249 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 95.05 | client-c | trust_file_change_observed | {"previous_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file": {"sha": "f0bf10ad8966", "mode": "new"}} |
| 95.052 | client-c | trust_load | {"reason": "file_changed", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 109.749 | client-b | process_stop | {"reason": "signal"} |
| 110.054 | client-c | process_stop | {"reason": "signal"} |
| 110.064 | client-a | process_stop | {"reason": "signal"} |

## OpenSSL diagnostics (basis = trust FILE, separate process)

| diag | client | label | trust file mode | s_client verify code | offline verify exit / error | served chain leaf issuer |
|---|---|---|---|---|---|---|
| D001-client-a | client-a | S0 | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D002-client-b | client-b | S0 | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D003-client-c | client-c | S0 | old | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D004-client-a | client-a | T+33 dual, server OLD | dual | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D005-client-b | client-b | T+33 dual, server OLD | dual | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D006-client-c | client-c | T+33 dual, server OLD | dual | 0 | 0 / None | CN=CA Rotation Lab OLD Intermediate CA G1 |
| D007-client-a | client-a | T+38 dual, server NEW | dual | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D008-client-b | client-b | T+38 dual, server NEW | dual | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D009-client-c | client-c | T+38 dual, server NEW | dual | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D010-client-a | client-a | T+80 all new | new | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D011-client-b | client-b | T+80 all new | new | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |
| D012-client-c | client-c | T+80 all new | new | 0 | 0 / None | CN=CA Rotation Lab NEW Intermediate CA G2 |

## Classification checks (one-shot, same request code path)

| args | expected | actual | match |
|---|---|---|---|

## Server log correlation (integrity of the join, not an E5 result)

- access_lines: 583
- requests_with_http_response: 583
- of_which_exactly_one_access_line: 583
- requests_without_http_response: 0
- of_which_with_access_line: 0
- access_lines_not_in_requests: 0
- of_which_classification_checks: 0

| client | requests tls_verify_error | diag s_client verify failures | error.log unknown_ca | reconciled | error.log by kind |
|---|---|---|---|---|---|
| - | 0 | 0 | - | - | {'other': 10} |
| client-a | 0 | 0 | 0 | True | {'client_closed': 4} |
| client-b | 0 | 0 | 0 | True | {'client_closed': 4} |
| client-c | 0 | 0 | 0 | True | {'client_closed': 4} |

## Data quality

| client | requests | span s | effective rate | missed ticks | gaps > 2×interval | max gap ms | processes | null runtime trust |
|---|---|---|---|---|---|---|---|---|
| client-a | 195 | 97.0 | 2.0 | 0 | 0 | 512.4 | 1 | 0 |
| client-b | 193 | 96.7 | 1.985 | 0 | 0 | 848.5 | 3 | 0 |
| client-c | 195 | 97.0 | 2.0 | 0 | 0 | 527.0 | 1 | 0 |
