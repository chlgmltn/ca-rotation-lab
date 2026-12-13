# 11. Phase 3A 실행 및 검증 결과

- 일시: 2026-12-13 15:48 ~ 15:58 KST
- 코드 기준: 커밋 `fd1b412` + Phase 3A 미커밋 변경 (각 `run.json`에 `dirty=True`로 기록). 이 실행들에 이후 커밋 해시를 소급 적용하지 않는다.
  커밋 이후 재검증은 §7에 따로 기록한다.
- 환경: Docker 29.2.1 (linux/arm64), Compose 5.0.2, nginx 1.30.9, 클라이언트 Python 3.13.18 / OpenSSL 3.5.10, 호스트 OpenSSL 3.6.3
- 측정 조건: 클라이언트당 2 req/s, 요청마다 새 TLS 연결, 요청 타임아웃 1.5 s

> 이 문서의 결과는 **측정 프레임워크가 올바르게 기록하고 연결하는지**를 검증한 것이다. E1~E6 실험 결과가 아니며
> [07](07-research-design.md)의 가설을 검증하지 않는다. `framework-check`의 기대값은 E0 행렬과 클라이언트 로딩 정책에서 정해진다.

## 1. 요약

| 항목 | 결과 |
|---|---|
| 측정 프레임워크 검증 (`framework-check`) | **PASS** — 단계×클라이언트 24/24, 결과 분류 5/5. 2회 연속 (`20261213T155524`, `20261213T155721`) |
| 상태 오염 내성 | 서버 NEW, 클라이언트 신뢰 모드를 모두 틀리게 바꿔 둔 상태에서 실행 → restore가 관측으로 확인하고 PASS (`155721`) |
| 요청마다 실제 TLS 검증 | 386건/실행 모두 새 연결. 결과 내역은 아래 표 |
| 상태 변경 ↔ 요청 결과 연결 | 상태 변경 요청 후 **클라이언트에서 처음 관측되기까지**: 서버 전환 0.19~0.38 s, 파일 변경(`per_request`) 0.43~0.61 s. 내부 처리 시간이 아니다(§1.1) |
| 파일(L2)과 런타임(L3) 구분 | `startup_only` 클라이언트에서 파일 변경 후 `file_matches_runtime=false`가 지속되고, 재시작 시 새 프로세스가 유지된 파일을 로드 |
| 서버 로그 조인 | HTTP 응답 240건 모두 access log 정확히 1줄. HTTP 응답 없는 146건(검증 실패 + 일반 연결 실패)은 0줄. error log `unknown ca` 수 = 클라이언트 측 **인증서 검증 실패** 수 + 진단 실패 수 (전 클라이언트 일치) |
| E0 회귀 | 6/6 일치 (`results/baseline/20261213T155653/`), 기존 결과와 동일 |
| Phase 1 검증 / 안전 점검 | 72/72 / 20/20 |

**요청 결과 내역** (실행당 386건). "HTTP 응답 없는 요청 146건"은 실패 전체이며, 그중 **인증서 검증 실패**와 **일반 연결 실패**는 다른 것이다.

| 결과 | 실패 단계 | `155524` | `155721` | 발생 구간 |
|---|---|---|---|---|
| `ok` (TLS 검증 성공 + HTTP 200, `verified=true`, 앵커 해시 기록) | — | 240 | 240 | |
| `tls_verify_error` (**인증서 검증 실패**, 전부 `verify_code=20`) | `tls_handshake` | **133** | **132** | 신뢰하지 않는 Root의 체인을 받은 단계 |
| `connect_error` (**일반 연결 실패**) | `dns` / `connect` | 13 (10 / 3) | 14 (11 / 3) | P7 서버 정지 구간 |
| **HTTP 응답 없음 합계** | | **146** | **146** | |
| `http_error`, `tls_error`, `timeout`, `client_error` | | 0 | 0 | 반복 요청에서는 없음. 분류 점검(§3.4)에서 별도 확인 |

> **정정 (2026-12-13)**: 이 문서 초판과 Phase 3A 완료 보고에서 인증서 검증 실패를 "133~134건"이라고 적었다.
> `requests.jsonl`에서 다시 세어 보니 133건(`155524`), 132건(`155721`)이었다. 초판 값은 서버 error log 대조 값
> (검증 실패 요청 + 진단 실패)과 요청 수를 섞어 옮긴 오류였다. 원시 데이터와 분석 결과는 바뀌지 않았다.

### 1.1 해석의 범위

| 구분 | 내용 |
|---|---|
| **관측된 사실** | `startup_only`인 client-b에서 신뢰 **파일**(L2)이 new로 바뀐 뒤에도 실행 중인 프로세스의 **런타임**(L3)은 dual로 남았다. 이 상태에서 OLD 체인에 대한 요청은 성공했고(P5, 13/13), 같은 시점에 파일 기준 OpenSSL 진단은 `20`으로 실패했다(D004). 재시작 후에는 런타임이 파일과 같아졌다(P6) |
| **검증되지 않은 것** | 이 결과로 **E3b와 E6의 가설 전체가 검증된 것은 아니다.** framework-check는 측정 도구가 L2/L3 불일치를 기록할 수 있는지 확인하는 시나리오일 뿐이다. E3b(배포 완료로 보고된 상태와 실제 반영의 차이, 장애 영향)와 E6(Validator 판정의 정확도)은 각각 정의된 절차, 반복, 지표로 따로 실행해야 한다 |
| **관측 지연 ≠ 내부 처리 시간** | §3.2의 지연은 "러너가 상태 변경을 요청하거나 명령이 반환된 시점"부터 "클라이언트 요청에서 변화가 처음 보인 시점"까지다. 여기에는 `docker compose exec` 지연, nginx reload, 요청 주기(500 ms) 안의 위상이 섞여 있다. nginx reload나 파일 교체 자체에 걸린 시간을 측정한 것이 **아니다** |
| **보존** | 실패하거나 무효인 실행 4건과 각 `NOTE.md`, 변경 내역(§2, [10 §8](10-measurement-framework.md#8-기존-구현-변경-사항과-이유))을 그대로 둔다 |

## 2. 실행 기록 (실패 실행 포함)

모든 실행 디렉토리를 보존했다. 실패하거나 무효인 실행에는 `NOTE.md`로 사유를 남겼다.

| run_id | 상태 | 원인 / 비고 |
|---|---|---|
| `20261213T154824-framework-check` | ❌ FAIL (21/24, 분류 3/5) | ① 결과 분류 점검을 client-b 파일이 `new`인 시점에 배치하는 설계 오류. ② 서버 정지 시 Docker 내장 DNS가 약 5초 뒤에야 `EAI_AGAIN`을 반환했고, `getaddrinfo`는 소켓 타임아웃의 적용을 받지 않아 고정 주기 루프가 멈춤 (P7 정상 상태 요청 0건) |
| `20261213T155041-framework-check` | ⛔ ABORTED (사전 점검) | 안전 점검 3번 실패 3건. 신뢰 저장소 영속화 이후 앞 실행이 client-b를 `new`로 남겨 두었고, 점검 3번이 암묵적으로 `dual`을 가정함 (§4) |
| `20261213T155133-framework-check` | ⚠️ PASS, 단 수집 경계 결함 | 사후 대조에서 client-b의 `unknown ca` 1건이 수집되지 않은 요청에서 나왔음을 발견. 수집 이후 idle 전환 전까지 에이전트가 계속 요청함 |
| `20261213T155349-framework-check` | ⛔ INVALID | 수집 전 에이전트를 멈추도록 고쳤으나 `docker compose ps -q`가 정지된 컨테이너를 찾지 못해 0건 수집 후 컨테이너가 재생성되어 로그 소실 |
| `20261213T155524-framework-check` | ✅ PASS | 위 결함을 모두 수정한 첫 통과. `unknown ca` 대조 일치 |
| `20261213T155721-framework-check` | ✅ PASS | 상태를 일부러 오염시킨 뒤 실행. restore가 바로잡고 관측으로 확인 |

수정 내용: DNS 단계 분리와 시간 제한(`client_agent.resolve`), 결과 분류 점검 위치 이동, 수집 전 에이전트 정지, `ps -a -q` 사용,
수집이 불완전하면 컨테이너를 재생성하지 않음, 분석에 `unknown ca` 대조 추가.

## 3. `framework-check` 결과 (`20261213T155721`)

시나리오 ([scenarios.py](../experiments/framework/scenarios.py)): 초기 상태 서버 OLD, A=old(`per_request`), B=dual(`startup_only`), C=new(`per_request`).
restore 확인: 세 클라이언트 모두 요청 2건 이상, `runtime.sha256` = 선언한 번들 (A `fe7250b102f5`, B `bfb337eded7c`, C `f0bf10ad8966`).

### 3.1 단계 × 클라이언트 (정상 상태 = 단계 시작 1.5 s 이후 요청)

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
| P7 server stopped | client-c | 4 (3) | connect_error | {'connect_error': 3} | {'True': 3} | ✅ |
| P8 server started (profile from SERVER_CERT=old) | client-a | 12 (9) | ok | {'ok': 9} | {'True': 9} | ✅ |
| P8 server started (profile from SERVER_CERT=old) | client-b | 12 (9) | tls_verify_error:20 | {'tls_verify_error:20': 9} | {'True': 9} | ✅ |
| P8 server started (profile from SERVER_CERT=old) | client-c | 12 (9) | tls_verify_error:20 | {'tls_verify_error:20': 9} | {'True': 9} | ✅ |

- P4~P5: client-b의 **파일은 new, 런타임은 dual**이다(`file==runtime` False 13건). P5에서 서버가 OLD 체인을 보낼 때 client-b는 **성공**한다.
  같은 시점에 OpenSSL로 client-b의 **파일**을 기준으로 진단(D004)하면 `20`이 나온다. L2와 L3이 다른 판정을 내리는 상황을 프레임워크가 그대로 기록한다.
- P6: client-b를 재시작하자 유지된 파일(new)이 새 프로세스의 런타임이 되었다 (프로세스 ID 변경, `file==runtime` True, `20`으로 실패).
- P8: 서버 컨테이너를 다시 시작하면 서버 프로파일이 `SERVER_CERT` 기본값(old)으로 돌아간다. 프로파일은 컨테이너 내부 상태이기 때문이다(05 §5). 기대값에 반영되어 있다.

### 3.2 상태 변경 이벤트 → 첫 관측 (관측 지연이며 내부 처리 시간이 아님, §1.1)

| 이벤트 | 클라이언트 | 요청 시점부터 (ms) | 명령 완료 시점부터 (ms) | 관측된 변화 |
|---|---|---|---|---|
| R0023 `server.switch_cert new` | a / b / c | 219.6 / 193.4 / 201.4 | 111.9 / 85.7 / 93.7 | a: ok→`20`, b: served old→new, c: `20`→ok |
| R0026 `trust_file_set a=dual` | a | 607.3 | 468.1 | runtime_sha·file_sha 동시 변경, `20`→ok |
| R0029 `trust_file_set b=new` | b | 434.2 | 300.4 | **file_sha만** 변경 (runtime 불변) |
| R0032 `server.switch_cert old` | a / b / c | 323.2 / 291.1 / 302.7 | 170.0 / 138.0 / 149.6 | served new→old, c: ok→`20` |
| R0036 `client.restart b` | b | 764.2 | 159.4 | 프로세스 변경, runtime_sha 변경, ok→`20` |
| R0039 `server.stop` | a / b / c | 345.6 / 156.8 / 325.2 | −70.9 / −259.7 / −91.3 | → `connect_error` |
| R0042 `server.start` | a / b / c | 941.2 / 1247.3 / 1435.6 | −1807.1 / −1501.1 / −1312.7 | `connect_error` → ok / `20` |

- 다른 클라이언트의 파일 변경 이벤트에 대해서는 `NO_CHANGE_OBSERVED`가 기록된다 (클라이언트 간 독립성). restore 단계의 이벤트는 에이전트가 시작되기 전이므로 `UNKNOWN`이다.
- **음수 지연**: `server.stop`/`start` 명령은 컨테이너 정지와 헬스체크 대기를 포함한다. 그래서 명령이 반환되기 전에 상태 변화가 먼저 관측된다. 명령 완료 시각을 적용 시각으로 쓰면 안 된다는 근거다 (10 §6).
- 지연값은 요청 주기(500 ms) 안의 위상과 `docker compose exec` 지연이 섞인 값이다. 전략 비교 지표가 아니라 연결이 올바르게 되는지를 확인하는 값이다.

### 3.3 OpenSSL 진단 (신뢰 파일 기준)

| 진단 | 시점 | 파일 모드 | `s_client` | 오프라인 `verify` | 서버가 보낸 leaf의 발급자 |
|---|---|---|---|---|---|
| D001 client-a | P1 | old | 0 | 0 | OLD Intermediate CA G1 |
| D002 client-b | P1 | dual | 0 | 0 | OLD Intermediate CA G1 |
| D003 client-c | P1 | new | 20 | exit 2 / error 20 | OLD Intermediate CA G1 |
| D004 client-b | P5 | **new** | **20** | exit 2 / error 20 | OLD Intermediate CA G1 |

D004 시점에 client-b의 **실행 중인 프로세스는 같은 서버에 대해 13/13 성공**했다. 진단은 반복 요청과 다른 파일에 저장되므로 두 관점을 나란히 비교할 수 있다.

### 3.4 결과 분류 점검 (client-b, 같은 요청 코드 경로의 `--once`)

| 조건 | 기대 | 실제 |
|---|---|---|
| 정상 요청 | `ok` | `ok` |
| `/__lab/http-503` | `http_error` | `http_error` (TLS 검증 성공 후 503) |
| `:8080` (컨테이너 loopback에만 열림) | `connect_error` | `connect_error` (ECONNREFUSED) |
| `nxdomain.rotation.test` | `connect_error` | `connect_error` (DNS, `failure_stage=dns`) |
| SNI `unknown.rotation.test` | `tls_error` | `tls_error` (`TLSV1_UNRECOGNIZED_NAME`, 서버의 `ssl_reject_handshake`) |

인증서 검증 실패(`tls_verify_error`)는 단계 표의 P1·P2·P5·P6·P8에서 확인된다.

### 3.5 서버 로그 대조와 데이터 품질

| 항목 | `155524` | `155721` |
|---|---|---|
| 수집 요청 | 386 | 386 |
| HTTP 응답 요청 / access log 정확히 1줄 | 240 / 240 | 240 / 240 |
| HTTP 응답 없는 요청 (= 인증서 검증 실패 + 일반 연결 실패) / access log 있음 | 146 (133 + 13) / 0 | 146 (132 + 14) / 0 |
| access log 중 요청 외 라인 | 2 (결과 분류 점검) | 2 (결과 분류 점검) |
| error log `unknown ca` = 인증서 검증 실패 요청 + 진단 실패 (a / b / c) | 17=17+0 / 33=32+1 / 85=84+1 | 17=17+0 / 33=32+1 / 84=83+1 |
| 시계 오프셋 (vm − host), 시작 → 끝 | −0.687 → −0.576 ms (±0.10) | −0.280 → −0.629 ms (±0.10~0.14) |

데이터 품질 (`155721`): 클라이언트별 128~129건, 실효 요청률 1.87~1.88 req/s(목표 2). 부족분은 P7 서버 정지 구간에서
연결 실패 요청이 각각 최대 1.5 s를 쓰면서 생긴 건너뛴 틱 8개와 2배 주기 초과 공백 4개다. 런타임 신뢰 `null` 0건.

## 4. 기존 결과와의 비교 및 차이 원인

| 검증 | 이전 | 이번 | 차이 |
|---|---|---|---|
| Phase 1 `make verify` | 72/72 | 72/72 | 없음 (인증서 재생성 없음) |
| E0 `make baseline` | 6/6 (`20261213T145555`) | 6/6 (`20261213T155653`) | 판정, verify code, 앵커 위치(Dual: OLD=store[0], NEW=store[1]) 동일 |
| `make safety` | 20/20 | 20/20 | **수정 후** 동일. 수정 전에는 3건 실패 |

**안전 점검 회귀의 원인**: Phase 2의 점검 3번(호스트명 검증)은 client-b의 활성 저장소가 `dual`이라고 암묵적으로 가정했다.
Phase 2에서는 tmpfs 저장소가 컨테이너를 시작할 때마다 `TRUST_MODE`로 초기화됐기 때문에 이 가정이 항상 맞았다. 저장소를 영속화하자
앞선 실행이 남긴 모드(`new`)에서 OLD 체인을 검증하게 되었고, 결과가 기대한 `62`가 아니라 `20`이 되었다.
점검은 이제 읽기 전용 `trust-dual.pem`을 명시적으로 쓰며, 점검 6번은 고정값이 아니라 이전 모드로 복원한다.
**안전 요구사항 자체는 바뀌지 않았다.**

**E0 결과의 보존**: 원본 `results/baseline/20261213T145555/`는 수정하지 않았다. `latest-summary.md`, `safety-latest.txt`,
`host-tls-check-latest.txt`는 설계상 매 실행마다 갱신되는 파일이다.

## 5. 측정상의 한계

[10 §9](10-measurement-framework.md#9-측정상의-한계)에 정리했다. 결과 해석에 직접 영향을 주는 것은 다음과 같다.

1. 장애 시작·종료 시점의 분해능은 요청 주기(500 ms)다.
2. 연결 실패가 계속되는 동안에는 요청 하나가 최대 1.5 s를 쓰므로 고정 주기가 유지되지 않는다(건너뛴 틱으로 기록). 3B에서 장애 지속 시간을 계산할 때 이 구간의 요청 수가 적다는 점을 고려해야 한다.
3. 러너 이벤트의 명령 시각은 적용 시각이 아니다. 적용 시점은 관측으로만 정한다.
4. 서버 error log는 1초 해상도이며, 클라이언트 식별은 고정 IP에 의존한다.
5. 3A 실행들은 미커밋 코드에서 실행됐다(`dirty=True`).
6. `per_job` 정책은 아직 없다.

## 6. Phase 3B 착수 전 필요 사항

1. Phase 3A 변경을 커밋하고, 커밋된 상태에서 3B를 실행한다 (`run.json`의 `git.dirty=false`).
2. client-c의 `per_job` 정책 구현 (job마다 새 프로세스, runner 릴리스에 고정된 신뢰 파일).
3. E1/E2 시나리오 정의: 07 §6 절차와 08 §5의 초기 파라미터(배포 지연, B 재시작 시점, C 릴리스 주기)를 시험 실행 후 확정·동결.
4. 장애 지속 시간과 성공률 계산을 analyze.py에 추가 (07 §5 정의).
5. 반복 실행(조건당 3회 이상)과 실행 간 비교 표.

## 7. 커밋 이후 재검증

§1~§6은 커밋 전(`fd1b412` + 미커밋 변경, `dirty=true`) 실행이다. 이 절은 Phase 3A 커밋 **`9e121f6`** 이후 같은 시나리오와 회귀 점검을
다시 실행한 결과이며, 위 결과와 섞지 않는다.

- 일시: 2026-12-13 16:08 ~ 16:11 KST, 코드: `9e121f6`, 실행 전 작업 트리 clean
- 커밋 전 실행과의 코드 차이: 없음. 커밋 직전 수정(`tls-diag.sh` 세션 비밀값 제거, 12 §4)까지 포함한 상태로 커밋했다.
  커밋 전 실행 중 이 수정 이후에 돌린 것은 없다

| 점검 | 결과 | 기록 위치 | 커밋 기준 확인 방법 |
|---|---|---|---|
| `framework-check` | **PASS** — 24/24, 결과 분류 5/5, restore 관측 확인 | `results/runs/20261213T160831-framework-check/` | `run.json`: `git.commit=9e121f6…`, `git.dirty=false` |
| E0 `make baseline` | 6/6 일치. 결과 표가 원본 `20261213T145555`와 **글자 단위로 동일** | `results/baseline/20261213T161004/` | E0 러너는 git 상태를 기록하지 않는다. 실행 시점 HEAD가 `9e121f6`이고 트리가 clean이었음을 이 문서에 기록한다 |
| `make verify` | 72/72 | `results/pki/verify-latest.log` (git 제외) | 같음 |
| `make safety` | 20/20 | `results/baseline/safety-latest.txt` | 같음 |

`framework-check` (`20261213T160831`) 세부:

| 항목 | 값 |
|---|---|
| 요청 | 386건 = `ok` 240 + **인증서 검증 실패 133** (전부 `20`) + **일반 연결 실패 13** (dns 10 / connect 3) |
| 성공 요청의 검증 증거 | 240/240 `verified=true`, 앵커 해시 기록 |
| access log | HTTP 응답 240건 모두 정확히 1줄, HTTP 응답 없는 146건은 0줄 |
| error log `unknown ca` 대조 (a / b / c) | 17=17+0 / 33=32+1 / 85=84+1 — 일치 |
| client-b L2≠L3 | P4 9/9, P5 13/13 `file==runtime` False이며 P5에서 OLD 체인 요청 성공. 같은 시점 파일 기준 진단(D004) `20` |
| 첫 관측 지연 (요청 시점 기준, ms) | 서버 → new 216~224, a 파일 → dual 607, b 파일 → new 470(파일 해시만 변경), 서버 → old 324~328, b 재시작 821 |
| 진단 세션 비밀값 | 성공 진단 4개 블록 모두 `[REDACTED]`, `session_secrets_redacted=yes` |
| 시계 오프셋 (vm − host) | 시작 −0.487 ms ± 0.105, 끝 −0.765 ms ± 0.125 |
| 데이터 품질 | 클라이언트별 128~129건, 실효 1.87~1.88 req/s, 건너뛴 틱 8 (P7 서버 정지 구간) |

커밋 전 PASS 실행(`155524`, `155721`)과 비교하면 단계별 판정, 결과 분포(132~133 / 13~14), 로그 대조 결과가 같고,
관측 지연은 요청 주기 위상에 따라 수십 ms 범위에서 달라졌다. 위 지연은 관측 지연이며 내부 처리 시간이 아니다(§1.1).
