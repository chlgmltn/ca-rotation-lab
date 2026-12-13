# Run 20261213T163447-e2-dual-trust

- scenario: `e2-dual-trust` — E2 Dual Trust: (1) dual at a/b/c delays, gate, (2) server NEW, (3) new at a/b/c delays
- E1/E2 run (docs/13). Only S0 has expectations: it is the precondition that every client connects with OLD trust. Hypotheses are compared in docs/14, not here.
- rate: 2.0 req/s per client, connection policy new_per_request
- git: `3f6f0379a7874945577df3c8cecfc9d65032afe3` dirty=True
- versions: {"docker": "29.2.1 linux/arm64", "compose": "5.0.2", "nginx": "nginx version: nginx/1.30.9", "client": "Python 3.13.18 / OpenSSL 3.5.10 1 Dec 2026"}
- clock offset (vm − host): start -20.981 ms ± 0.098, end -0.839 ms ± 0.122
- restore verified by observation: **True**; failed runner commands: 0
- **run validity: VALID** (S0 precondition 6/6; validity is not a hypothesis result)


## Rotation (Phase 3B, docs/13)

- run validity: **VALID**
- strategy `dual_trust`, window [T0, T0+85 s), common window [T0, T0+45 s)
- max schedule lateness of state changes: 0.1 ms; gates: ['gate.confirmed']
- completion (server NEW seen in access log and every client's runtime = final bundle): T0+70.185 s
- server switch requested at T0+[36.007] s, command completed T0+[36.166] s; access log first NEW T0+36.187 s, last OLD T0+36.181 s; first client success served NEW T0+36.184 s

### Schedule (planned vs actual, seconds after T0)

| event | action | target | params | planned | requested | completed | late ms | exit |
|---|---|---|---|---|---|---|---|---|
| R0019 | client.trust_file_set | client-a | {"mode": "dual", "apply": true} | 0 | 0.0 | 0.088 | 0.1 | 0 |
| R0020 | client.trust_file_set | client-b | {"mode": "dual", "apply": true} | 20 | 20.006 | 20.137 | 0.0 | 0 |
| R0021 | client.restart | client-b | {"apply": true, "mode": "dual"} | 20 | 20.137 | 20.843 | 0.0 | 0 |
| R0022 | client.trust_file_set | client-c | {"mode": "dual", "apply": true} | 30 | 30.003 | 30.141 | 0.0 | 0 |
| R0023 | gate.confirmed | None | {"mode": "dual", "observed": {"client-a": {"ok": true, "requests_seen": 2, "runtime_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "expected_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file_matches_runtime": true, "instance_id": "a02d3e64f6e44aaea4845ad5787b629b"}, "client-b": {"ok": true, "requests_seen": 2, "runtime_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "expected_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file_matches_runtime": true, "instance_id": "a2690566be0c4d0384b3439212c0aeed"}, "client-c": {"ok": true, "requests_seen": 2, "runtime_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "expected_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file_matches_runtime": true, "instance_id": "a0a318d9a0c5479d936717bc41156ab2"}}} | 31 | 32.516 | None | 0.0 | None |
| R0024 | diagnostic.tls_diag | client-a | {"label": "T+33 dual, server OLD", "file": "D004-client-a.txt"} | 33 | 33.004 | 33.199 | 0.0 | 0 |
| R0027 | server.switch_cert | server | {"profile": "new"} | 36 | 36.007 | 36.166 | 0.0 | 0 |
| R0028 | diagnostic.tls_diag | client-a | {"label": "T+38 dual, server NEW", "file": "D007-client-a.txt"} | 38 | 38.007 | 38.215 | 0.0 | 0 |
| R0031 | client.trust_file_set | client-a | {"mode": "new", "apply": true} | 40 | 40.006 | 40.149 | 0.0 | 0 |
| R0032 | client.trust_file_set | client-b | {"mode": "new", "apply": true} | 60 | 60.007 | 60.154 | 0.0 | 0 |
| R0033 | client.restart | client-b | {"apply": true, "mode": "new"} | 60 | 60.155 | 60.684 | 0.0 | 0 |
| R0034 | client.trust_file_set | client-c | {"mode": "new", "apply": true} | 70 | 70.007 | 70.142 | 0.0 | 0 |
| R0035 | diagnostic.tls_diag | client-a | {"label": "T+80 all new", "file": "D010-client-a.txt"} | 80 | 80.007 | 80.216 | 0.0 | 0 |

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
| common | client-b | 89 | 89 | 1.0 | 89 | 0  | 89 | 0 | 0 |
| common | client-c | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| common | ALL | 269 | 269 | 1.0 | 269 | 0  | 269 | 0 | 0 |
| (1) T0-36 dual applied (server old) | client-a | 72 | 72 | 1.0 | 72 | 0  | 72 | 0 | 0 |
| (1) T0-36 dual applied (server old) | client-b | 71 | 71 | 1.0 | 71 | 0  | 71 | 0 | 0 |
| (1) T0-36 dual applied (server old) | client-c | 72 | 72 | 1.0 | 72 | 0  | 72 | 0 | 0 |
| (1) T0-36 dual applied (server old) | ALL | 215 | 215 | 1.0 | 215 | 0  | 215 | 0 | 0 |
| (2) T36-40 server NEW | client-a | 8 | 8 | 1.0 | 8 | 0  | 8 | 0 | 0 |
| (2) T36-40 server NEW | client-b | 8 | 8 | 1.0 | 8 | 0  | 8 | 0 | 0 |
| (2) T36-40 server NEW | client-c | 8 | 8 | 1.0 | 8 | 0  | 8 | 0 | 0 |
| (2) T36-40 server NEW | ALL | 24 | 24 | 1.0 | 24 | 0  | 24 | 0 | 0 |
| (3) T40-85 new applied | client-a | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| (3) T40-85 new applied | client-b | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| (3) T40-85 new applied | client-c | 90 | 90 | 1.0 | 90 | 0  | 90 | 0 | 0 |
| (3) T40-85 new applied | ALL | 270 | 270 | 1.0 | 270 | 0  | 270 | 0 | 0 |
| overall | client-a | 195 | 195 | 1.0 | 195 | 0  | 195 | 0 | 0 |
| overall | client-b | 193 | 193 | 1.0 | 193 | 0  | 193 | 0 | 0 |
| overall | client-c | 195 | 195 | 1.0 | 195 | 0  | 195 | 0 | 0 |
| overall | ALL | 583 | 583 | 1.0 | 583 | 0  | 583 | 0 | 0 |
| transition | client-a | 141 | 141 | 1.0 | 141 | 0  | 141 | 0 | 0 |
| transition | client-b | 139 | 139 | 1.0 | 139 | 0  | 139 | 0 | 0 |
| transition | client-c | 141 | 141 | 1.0 | 141 | 0  | 141 | 0 | 0 |
| transition | ALL | 421 | 421 | 1.0 | 421 | 0  | 421 | 0 | 0 |

### Outage episodes (consecutive non-ok requests; duration = first fail → first ok after)

| client | first fail (T0+s) | last fail | recovered | failed requests | outcomes | duration s | lower bound s |
|---|---|---|---|---|---|---|---|
| client-a | — | — | — | 0 | — | 0 | 0 |
| client-b | — | — | — | 0 | — | 0 | 0 |
| client-c | — | — | — | 0 | — | 0 | 0 |

### Controls

| client | runtime = final bundle first seen (T0+s) | requests with file≠runtime in window | gaps > 2× interval (T0+s, s) | processes | final state |
|---|---|---|---|---|---|
| client-a | 40.179 | 0  | [] | 1 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |
| client-b | 60.853 | 1 [20.192] | [] | 3 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |
| client-c | 70.185 | 0  | [] | 1 | {'runtime_is_final': True, 'outcome': 'ok', 'served_profile': 'new'} |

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
| R0019 | client.trust_file_set | {"mode": "dual", "apply": true} | client-a | OBSERVED | 180.6 | 92.9 | {"runtime_sha": ["fe7250b102f5", "bfb337eded7c"], "file_sha": ["fe7250b102f5", "bfb337eded7c"]} |
| R0019 | client.trust_file_set | {"mode": "dual", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0019 | client.trust_file_set | {"mode": "dual", "apply": true} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0020 | client.trust_file_set | {"mode": "dual", "apply": true} | client-a | UNKNOWN | None | None |  |
| R0020 | client.trust_file_set | {"mode": "dual", "apply": true} | client-b | UNKNOWN | None | None |  |
| R0020 | client.trust_file_set | {"mode": "dual", "apply": true} | client-c | UNKNOWN | None | None |  |
| R0021 | client.restart | {"apply": true, "mode": "dual"} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0021 | client.restart | {"apply": true, "mode": "dual"} | client-b | OBSERVED | 54.7 | -651.5 | {"file_sha": ["fe7250b102f5", "bfb337eded7c"]} |
| R0021 | client.restart | {"apply": true, "mode": "dual"} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0022 | client.trust_file_set | {"mode": "dual", "apply": true} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0022 | client.trust_file_set | {"mode": "dual", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0022 | client.trust_file_set | {"mode": "dual", "apply": true} | client-c | OBSERVED | 181.9 | 44.2 | {"runtime_sha": ["fe7250b102f5", "bfb337eded7c"], "file_sha": ["fe7250b102f5", "bfb337eded7c"]} |
| R0027 | server.switch_cert | {"profile": "new"} | client-a | OBSERVED | 673.5 | 514.5 | {"served_profile": ["old", "new"]} |
| R0027 | server.switch_cert | {"profile": "new"} | client-b | OBSERVED | 516.0 | 357.0 | {"served_profile": ["old", "new"]} |
| R0027 | server.switch_cert | {"profile": "new"} | client-c | OBSERVED | 177.3 | 18.3 | {"served_profile": ["old", "new"]} |
| R0031 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | OBSERVED | 173.6 | 30.5 | {"runtime_sha": ["bfb337eded7c", "f0bf10ad8966"], "file_sha": ["bfb337eded7c", "f0bf10ad8966"]} |
| R0031 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0031 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0032 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | UNKNOWN | None | None |  |
| R0032 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0032 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | UNKNOWN | None | None |  |
| R0033 | client.restart | {"apply": true, "mode": "new"} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0033 | client.restart | {"apply": true, "mode": "new"} | client-b | OBSERVED | 697.9 | 168.9 | {"runtime_sha": ["bfb337eded7c", "f0bf10ad8966"], "file_sha": ["bfb337eded7c", "f0bf10ad8966"], "process": ["a2690566", "619cceac"]} |
| R0033 | client.restart | {"apply": true, "mode": "new"} | client-c | NO_CHANGE_OBSERVED | None | None |  |
| R0034 | client.trust_file_set | {"mode": "new", "apply": true} | client-a | NO_CHANGE_OBSERVED | None | None |  |
| R0034 | client.trust_file_set | {"mode": "new", "apply": true} | client-b | NO_CHANGE_OBSERVED | None | None |  |
| R0034 | client.trust_file_set | {"mode": "new", "apply": true} | client-c | OBSERVED | 177.9 | 43.1 | {"runtime_sha": ["bfb337eded7c", "f0bf10ad8966"], "file_sha": ["bfb337eded7c", "f0bf10ad8966"]} |

## Agent lifecycle events

| t (s) | client | action | detail |
|---|---|---|---|
| 12.248 | client-a | process_start | {} |
| 12.25 | client-a | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 12.254 | client-c | process_start | {} |
| 12.255 | client-c | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 12.264 | client-b | process_start | {} |
| 12.266 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "fe7250b102f5", "roots": ["CA Rotation Lab OLD Root CA G1"]}} |
| 24.277 | client-a | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "bfb337eded7c", "mode": "dual"}} |
| 24.278 | client-a | trust_load | {"reason": "file_changed", "runtime": {"sha": "bfb337eded7c", "roots": ["CA Rotation Lab OLD Root CA G1", "CA Rotation Lab NEW Root CA G2"]}} |
| 44.289 | client-b | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "bfb337eded7c", "mode": "dual"}} |
| 44.79 | client-b | process_stop | {"reason": "signal"} |
| 45.113 | client-b | process_start | {} |
| 45.114 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "bfb337eded7c", "roots": ["CA Rotation Lab OLD Root CA G1", "CA Rotation Lab NEW Root CA G2"]}} |
| 54.281 | client-c | trust_file_change_observed | {"previous_sha256": "fe7250b102f57062ba41a747417706296dc7e8f1f5f9af82d45f6596d7a2122a", "file": {"sha": "bfb337eded7c", "mode": "dual"}} |
| 54.282 | client-c | trust_load | {"reason": "file_changed", "runtime": {"sha": "bfb337eded7c", "roots": ["CA Rotation Lab OLD Root CA G1", "CA Rotation Lab NEW Root CA G2"]}} |
| 64.276 | client-a | trust_file_change_observed | {"previous_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file": {"sha": "f0bf10ad8966", "mode": "new"}} |
| 64.277 | client-a | trust_load | {"reason": "file_changed", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 84.622 | client-b | process_stop | {"reason": "signal"} |
| 84.949 | client-b | process_start | {} |
| 84.95 | client-b | trust_load | {"reason": "startup", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 94.282 | client-c | trust_file_change_observed | {"previous_sha256": "bfb337eded7c9429ffbce96cab7185c0757c773b0bbdae6b819fb73222c2b872", "file": {"sha": "f0bf10ad8966", "mode": "new"}} |
| 94.282 | client-c | trust_load | {"reason": "file_changed", "runtime": {"sha": "f0bf10ad8966", "roots": ["CA Rotation Lab NEW Root CA G2"]}} |
| 109.454 | client-b | process_stop | {"reason": "signal"} |
| 109.777 | client-a | process_stop | {"reason": "signal"} |
| 109.781 | client-c | process_stop | {"reason": "signal"} |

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
| client-a | 195 | 97.0 | 1.999 | 0 | 0 | 517.1 | 1 | 0 |
| client-b | 193 | 96.7 | 1.986 | 0 | 0 | 830.7 | 3 | 0 |
| client-c | 195 | 97.0 | 1.999 | 0 | 0 | 522.3 | 1 | 0 |
