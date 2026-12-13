# 10. 공통 측정 프레임워크 (Phase 3A)

E1~E6에서 공통으로 쓰는 측정 기반이다. 실행 결과와 검증은 [11](11-phase3a-results.md)에 있다.

```bash
make up                 # 환경 기동 (클라이언트는 idle 모드, Phase 2와 동일)
make measure-check      # 측정 프레임워크 검증 시나리오 → results/runs/<run_id>/
make clock              # 호스트 ↔ Docker VM 시계 오프셋 측정
python3 experiments/framework/labctl.py analyze results/runs/<run_id>   # 원시 데이터로 분석 재실행
```

## 1. 구성

```mermaid
flowchart LR
  subgraph host["macOS host"]
    L["labctl.py<br/>runner: restore · steps · events · collect"]
    AN["analyze.py<br/>raw → analysis/"]
  end
  subgraph vm["Docker VM (one kernel clock)"]
    S["server (nginx)<br/>switch-cert<br/>/var/log/lab/{access.json.log,error.log}"]
    A["client-a agent<br/>per_request"]
    B["client-b agent<br/>startup_only"]
    C["client-c agent<br/>per_request (per_job: 3B)"]
    VA[("trust-a")]
    VB[("trust-b")]
    VC[("trust-c")]
  end
  L -- "docker compose exec / restart / stop" --> S & A & B & C
  A --- VA
  B --- VB
  C --- VC
  A & B & C -- "HTTPS, new TLS connection per request" --> S
  A & B & C -. "stdout JSONL" .-> L
  S -. "log files" .-> L
  L --> AN
```

| 파일 | 역할 |
|---|---|
| `docker/client/client_agent.py` | 상주 클라이언트. 요청 결과와 생명주기 이벤트를 stdout JSONL로 출력 |
| `docker/client/tls_probe.py` | Phase 2 검증 로직 (`build_context`). 에이전트가 import 한다. 변경점은 §8 |
| `docker/client/tls-diag.sh` | OpenSSL 진단 스냅샷 (`s_client` + 받은 체인 + 오프라인 `verify`) |
| `docker/client/entrypoint.sh` | 신뢰 저장소 최초 초기화, `CLIENT_MODE` 분기 |
| `experiments/framework/labctl.py` | 러너: 사전 점검, 시계 동기화, restore, 시나리오 단계, 수집 |
| `experiments/framework/scenarios.py` | 시나리오 정의 (3A: `framework-check`만) |
| `experiments/framework/analyze.py` | 원시 데이터 → 단계별 표, 이벤트-관측 연결, 로그 대조, 데이터 품질 |

## 2. 세 가지 수명의 분리

| 수명 | 식별자 | 시작 / 끝 | 기록 위치 |
|---|---|---|---|
| **서비스 프로세스** | `process.instance_id` (UUID) | 컨테이너 시작 / 정지·재시작 | 모든 요청 레코드, `process_start`·`process_stop` 이벤트 |
| **신뢰 컨텍스트** (L3 런타임) | `trust.runtime.sha256`, `loaded_at`, `load_count` | 로딩 정책에 따름 | 모든 요청 레코드, `trust_load` 이벤트 |
| **TLS 연결** | `connection.id` | 요청마다 새로 연결하고 응답 후 닫음 | 요청 레코드 (`connection.new = true`) |

### 신뢰 로딩 정책 (`TRUST_POLICY`)

| 정책 | 동작 | 클라이언트 | 모델 |
|---|---|---|---|
| `per_request` | 매 요청 직전에 파일을 읽어 **새 SSLContext**를 만든다 | client-a (Order Service) | 파일 변경이 다음 요청에 바로 반영 |
| `startup_only` | 프로세스 시작 시 한 번만 읽는다 | client-b (Settlement Worker) | 파일이 바뀌어도 **재시작 전까지 미반영** |
| `per_job` | (Phase 3B에서 구현) | client-c (CI/CD Runner) | 지금은 `per_request`로 동작 |

- 정책과 무관하게, 에이전트는 매 요청 직전에 **파일(L2)의 sha256을 관측**해 `trust.file`에 기록한다. 관측일 뿐 신뢰에는 쓰지 않는다.
  그래서 요청마다 `trust.file_matches_runtime`(L2 = L3?)을 기록할 수 있다.
- 런타임은 `build_context(cadata=<읽은 바이트>)`로 만든다. **해시한 바이트와 실제 신뢰한 바이트가 같다**는 것이 보장된다
  (파일을 두 번 읽을 때 생길 수 있는 경쟁 조건이 없다).

### 연결 정책 (`CONNECTION_POLICY`)

- 3A에서는 `new_per_request`만 허용한다. 매 요청마다 DNS → TCP → TLS 핸드셰이크(인증서 + 호스트명 검증) → HTTP GET → 연결 종료.
- 서버는 세션 재개를 끈 상태다(Phase 2). 따라서 **모든 요청이 실제 TLS 검증을 거친다.**
  - 검증 강제: `CERT_REQUIRED`, `check_hostname=True`, `VERIFY_X509_STRICT` (Phase 2 `build_context`의 assert).
  - 증거: 성공한 요청마다 `tls.verified=true`, `chain_len`, `trust_anchor_sha256`(검증된 체인의 앵커).
- keep-alive 연결 재사용은 07 §7에 따라 이후 변형 실험에서 별도의 정책 값으로 추가한다.

## 3. 신뢰 저장소 유지 정책

| 항목 | Phase 2 | Phase 3A |
|---|---|---|
| 저장 위치 | 컨테이너별 tmpfs | 클라이언트별 **named volume** (`trust-a/b/c` → `/lab/trust`) |
| 컨테이너 재시작 | 파일 소실, `TRUST_MODE`로 재초기화 | **파일 유지.** 새 프로세스는 유지된 파일을 읽는다 |
| 컨테이너 재생성 (`up --force-recreate`, `down`) | 재초기화 | 파일 유지 (볼륨이 남음) |
| `docker compose down -v` | — | 볼륨 삭제. 다음 기동 시 최초 초기화 |
| 내용 | Root 인증서만 | 동일 (개인키 없음, 안전 점검 7번으로 확인) |

### 명시적으로 구분하는 두 동작

| 동작 | 언제 | 무엇을 | 기록 |
|---|---|---|---|
| **신뢰 상태 초기화** (trust init) | 볼륨이 비어 있을 때만, entrypoint가 자동으로 | `TRUST_MODE` 번들 설치. **기존 파일은 절대 덮어쓰지 않는다** | 컨테이너 stderr |
| **실험 상태 복원** (experiment restore) | **모든 실행의 시작에**, 러너가 명시적으로 | 서버 프로파일과 각 클라이언트 신뢰 파일을 시나리오의 선언 상태로 설정 → 에이전트를 새 프로세스로 시작 → **관측으로 확인** | `restore.begin` → 단계별 이벤트 → `restore.verified` 또는 `restore.failed` |

- restore는 각 클라이언트가 2건 이상 요청을 보내고 그 레코드의 `runtime.sha256`이 선언한 번들의 sha256과 같아야 통과한다.
  15초 안에 확인되지 않으면 실행을 중단한다. **이전 실행이 남긴 상태를 가정하지 않는다** (11 §3: 일부러 오염시킨 상태에서도 통과).
- 실행 종료 시 에이전트를 멈추고(수집) idle 모드로 되돌린다. **신뢰 파일과 서버 프로파일은 되돌리지 않는다.** 되돌리는 것은 다음 실행의 restore가 한다.
- Phase 2 도구(`run-baseline.sh`)는 원래부터 각 클라이언트의 모드를 명시적으로 설정하므로 영향이 없다. 반면 `safety-checks.sh` 3·6번은
  암묵적인 상태에 기대고 있어서 수정했다 (§8).

## 4. 데이터 분리와 실행 디렉토리

`results/runs/<YYYYMMDDTHHMMSS>-<scenario>/`

| 경로 | 내용 | 원천 |
|---|---|---|
| `run.json` | 파라미터, 버전, git 커밋과 dirty 여부, 시계 동기화(시작·끝), 서버 로그 시작 오프셋, 기대 번들 해시 | 러너 |
| `requests.jsonl` | **실제 TLS/HTTPS 요청 결과**, 요청당 1줄 | 에이전트 stdout |
| `events.jsonl` | **상태 변경 이벤트**(러너) + **생명주기 이벤트**(에이전트) | 러너, 에이전트 |
| `server-logs/access.json.log` | nginx access log 원본 (이번 실행 구간) | 서버 볼륨 |
| `server-logs/error.log` | nginx error log 원본 (이번 실행 구간, info 레벨) | 서버 볼륨 |
| `diagnostics/Dnnn-<client>.txt`, `index.jsonl` | **OpenSSL 진단** 원본과 파싱된 색인. 반복 요청 데이터와 분리 | `tls-diag` |
| `checks/` | 사전 안전 점검 tail, 결과 분류 one-shot 점검 | 러너 |
| `raw/<client>.stdout.log`, `.stderr.log` | 수집한 컨테이너 출력 그대로 | docker logs |
| `analysis/` | 파생 데이터: `summary.md`, `phases.json`, `observations.jsonl`, `transitions.jsonl`, `analysis.json` | analyze.py |
| `NOTE.md` | (있으면) 실패하거나 무효인 실행의 사유 | 사람 |

**원시 파일은 분석이 수정하지 않는다.** `analysis/`는 언제든 `labctl.py analyze`로 다시 만들 수 있다. 실패한 실행도 지우지 않는다.

## 5. 스키마

### 5.1 `requests.jsonl` — `lab.request/v1`

```jsonc
{
  "schema": "lab.request/v1", "record": "request", "run_id": "...",
  "client": "client-b", "service_model": "settlement-worker",
  "process": {"instance_id": "<uuid>", "pid": 7, "started_at": "<iso>"},
  "seq": 42, "request_id": "client-b-<inst8>-000042",       // X-Lab-Request-Id 헤더로도 전송
  "scheduled_ns": 0, "missed_ticks": 0,                       // 고정 주기 스케줄과 건너뛴 틱
  "target": {"host": "service.rotation.test", "connect_host": "...", "port": 443, "path": "/"},
  "trust": {
    "policy": "startup_only",
    "file":    {"sha256": "...", "mode": "new", "error": null},          // L2: 요청 직전 관측
    "runtime": {"sha256": "...", "mode_at_load": "dual", "loaded_at": "...", "loaded_at_ns": 0,
                "load_count": 1, "roots": ["CA Rotation Lab OLD Root CA G1", "..."]},  // L3
    "file_matches_runtime": false
  },
  "ts_start_ns": 0, "ts_end_ns": 0,                           // Docker VM 시계 epoch ns
  "duration_ms": {"dns": 0.5, "connect": 0.2, "tls_handshake": 2.1, "http": 0.6, "total": 3.4},
  "connection": {"policy": "new_per_request", "new": true, "id": "<inst8>-42", "local_port": 0, "server_addr": "10.203.77.10"},
  "tls": {"verify_mode": "CERT_REQUIRED", "check_hostname": true, "attempted": true, "verified": true,
          "version": "TLSv1.3", "cipher": "...", "verify_code": null, "verify_message": null, "alert_reason": null,
          "peer": {"subject_cn": "...", "issuer_cn": "...", "serial": "...", "sha256": "..."},
          "chain_len": 3, "trust_anchor_sha256": "..."},
  "http": {"attempted": true, "status": 200, "served_profile": "old", "body_bytes": 99},
  "outcome": "ok", "failure_stage": null, "error": null
}
```

관측하지 못한 값은 `null`이다. 예: 검증에 실패하면 `tls.peer`, `chain_len`, `http.*`는 `null`.

### 5.2 결과 분류 (`outcome`)

| outcome | 의미 | `failure_stage` | 판별 근거 |
|---|---|---|---|
| `ok` | TLS 검증 성공 + HTTP 2xx | — | |
| `http_error` | TLS 검증 성공, HTTP 2xx 아님 | `http` | 응답 상태 코드 |
| `tls_verify_error` | **인증서·호스트명 검증 실패** | `tls_handshake` | `ssl.SSLCertVerificationError`, `verify_code`/`verify_message` 기록 |
| `tls_error` | 검증 외 TLS 실패 (상대 alert, 프로토콜 오류) | `tls_handshake` | `ssl.SSLError`, `alert_reason` 기록 |
| `connect_error` | **일반 연결 실패**: DNS 실패·시간 초과, TCP 거부·도달 불가·시간 초과 | `dns` / `connect` | `gaierror`, `ConnectionRefusedError`, 연결 전 타임아웃 |
| `timeout` | TCP 연결 **이후** 시간 초과 (TLS·HTTP) | `tls_handshake` / `http` | `TimeoutError` |
| `client_error` | 네트워크 시도 전 클라이언트 내부 실패 (예: 신뢰 저장소를 읽을 수 없음) | `trust_load` | |

### 5.3 `events.jsonl` — `lab.event/v1`

**러너 이벤트** (`source = "runner"`)

```jsonc
{
  "event_id": "R0023", "source": "runner",
  "kind": "state_change",           // state_change | marker | check | diagnostic | clock | lifecycle
  "action": "server.switch_cert", "target": "server", "params": {"profile": "new"},
  "expected": {"served_profile": "new"},
  "requested_at": {"host_ns": 0, "vm_ns_est": 0, "ts": "..."},        // ① 요청 시점
  "clock": {"offset_ns": -280000, "uncertainty_ms": 0.10},
  "command": {"argv": [...], "exit_code": 0, "status": "ok",           // ② 명령 처리 결과
              "stdout_tail": "...", "stderr_tail": "...",
              "completed_at": {"host_ns": 0, "vm_ns_est": 0, "ts": "..."}, "duration_ms": 108},
  "observed": {"status": "UNKNOWN", "note": "resolved by analysis, see analysis/observations.jsonl"}  // ③
}
```

**① 요청 시점, ② 명령 처리 결과, ③ 실제 관측 상태**를 나눠 기록한다. ③은 이벤트 기록 시점에는 알 수 없으므로 항상
`UNKNOWN`으로 남기고, 분석에서 `analysis/observations.jsonl`로 따로 계산한다(원시 이벤트는 고치지 않는다).

| action | 명령 | 비고 |
|---|---|---|
| `server.switch_cert` | `switch-cert old\|new` | 명령 완료 = reload 신호 전송. 새 worker가 실제로 바뀐 시점은 관측으로만 안다 |
| `client.trust_file_set` | `trust-set <mode>` | 명령 완료 = 파일 교체 완료(원자적 mv) |
| `client.restart` | `docker compose restart <client>` | 새 프로세스 |
| `server.stop` / `server.start` | `compose stop` / `compose up --wait` | `start`는 헬스체크 대기를 포함하므로 완료 시점이 관측보다 늦을 수 있다(음수 지연) |
| `clients.start_agents` / `stop_agents` / `return_idle` | compose up / stop | 생명주기 |
| `phase.begin` / `phase.end`, `restore.*`, `preflight.*`, `collect.begin` | 없음 (marker) | 단계 경계와 기대값 |
| `diagnostic.tls_diag`, `check.classification` | `tls-diag`, `client-agent --once` | 결과는 `diagnostics/`, `checks/`에 |
| `clock.sync` | 없음 | 시작·끝 시계 동기화 결과 |

**에이전트 이벤트** (`source = "client-x"`, `kind = "lifecycle"`, 시각은 `ts_ns`)

| action | 의미 |
|---|---|
| `process_start` / `process_stop` / `process_exit` | 프로세스 수명 (설정 포함) |
| `trust_load` | 런타임 신뢰가 (다른 내용으로) 로드됨: `reason` = `startup` / `file_changed` / `recovered`, `runtime` 정보 |
| `trust_load_failed` | 신뢰 파일 로드 실패 |
| `trust_file_change_observed` | 에이전트가 **파일** 해시 변화를 처음 본 시점 (정책과 무관) |

### 5.4 `server-logs/`

- `access.json.log` (`lab.nginx_access/v1`): `ts_msec`(ms), `remote_addr`, **`lab_request_id`**(클라이언트 `request_id`와 조인), `nginx_request_id`,
  `connection`, `connection_requests`, `status`, `sni`, `ssl_protocol`, `ssl_cipher`, `ssl_session_reused`, **`server_cert`**(응답한 프로파일), `request_time`, `user_agent`.
  헬스체크는 이 파일에 기록하지 않는다(stdout에는 Phase 2와 동일하게 기록).
- `error.log`: nginx 원본 형식, **1초 해상도**, info 레벨. 클라이언트는 고정 IP(10.203.77.11/12/13)로 식별한다.
- Phase 2의 stdout 로그(`lab` 형식)와 stderr error log는 그대로 유지한다. E0 러너는 이를 사용한다.

### 5.5 `diagnostics/` — OpenSSL 진단

`tls-diag`는 **새 프로세스**로 실행되며 **신뢰 파일(L2)**을 읽는다(`basis=trust_file`). 실행 중인 프로세스의 런타임(L3)과 다를 수 있다.
결과는 반복 요청 데이터와 섞지 않는다.

| 구간 | 내용 |
|---|---|
| 머리 | `basis`, `client`, `target`, `ts_start_ns`, `trust_file_sha256`, `trust_file_mode`, `trust_file_root=` |
| `=== s_client` | `openssl s_client -verify_return_error -verify_hostname -CAfile <신뢰 파일> -showcerts` 출력(세션 비밀값 `Session-ID`·`Resumption PSK`·`Master-Key`·티켓 바이트만 `[REDACTED]`, [12 §4](12-evidence-retention.md#4-민감정보-점검-2026-12-13-첫-커밋-전)), `session_secrets_redacted`, `s_client_exit`, `s_client_verify_return_code` |
| `=== served_chain` | 서버가 **실제로 보낸** 체인의 subject/issuer (핸드셰이크가 거부돼도 수신한 체인을 기록) |
| `=== verify` | 받은 체인을 신뢰 파일로 `openssl verify -x509_strict -purpose sslserver -verify_hostname` 오프라인 검증, `verify_exit`, `verify_error_code` |

`index.jsonl`에는 위 key=value를 해석 없이 파싱한 값과 이벤트 ID가 들어간다.

## 6. 시간 기준

| 시계 | 사용처 | 해상도 / 불확실성 |
|---|---|---|
| **Docker VM `CLOCK_REALTIME` (epoch ns)** — **기준 시계** | 요청 레코드, 에이전트 이벤트, `tls-diag`, nginx `$msec` | 모든 컨테이너가 같은 커널을 공유한다(server·client의 `/proc/sys/kernel/random/boot_id` 동일 확인). 컨테이너 간 시각을 바로 비교할 수 있다 |
| 컨테이너 내부 `CLOCK_MONOTONIC` | 한 요청 안의 구간(dns/connect/tls/http)과 고정 주기 스케줄 | 벽시계 보정의 영향을 받지 않는다 |
| 호스트 macOS 시계 | 러너 이벤트의 `host_ns` | VM 시계로 변환: `vm_ns_est = host_ns + offset` |
| nginx error log | 서버 측 TLS 실패 | **1초**, 컨테이너 UTC |

- **오프셋 측정**: 하나의 `docker compose exec` 파이프에서 호스트가 줄을 보내고 컨테이너가 `time.time_ns()`로 답하는 왕복을 15회 반복하고,
  최소 RTT 표본을 쓴다(NTP 방식). `offset = vm − (send + recv)/2`, 불확실성 = RTT/2. 실행 시작과 끝에 측정해 `run.json`에 남긴다.
  실측: 오프셋 −0.28 ~ −0.69 ms, 불확실성 ±0.10~0.14 ms (11 §2).
- **이벤트 시각의 의미**: 러너가 기록한 시각은 "명령을 요청한 시점"과 "명령이 반환된 시점"이다. 상태가 실제로 바뀐 시점이 아니다.
  `docker compose exec` 자체가 약 100~300 ms 걸리므로, 실제 적용 시점은 그 사이 어딘가이며 **관측(요청 결과)으로만** 정한다.
- **관측 지연**: 분석은 이벤트 이후 각 클라이언트에서 상태(outcome, served_profile, runtime_sha, file_sha, process)가 처음 바뀐 요청을 찾는다.
  지연의 분해능은 요청 주기(기본 500 ms)다. 상태가 실제로 바뀐 시점은 "바뀌기 직전 요청"과 "처음 바뀐 요청" 사이에 있으며,
  분석은 그 둘을 모두 기록한다(`previous_request_before_change_ns`, `observed_vm_ns`).

## 7. 분석 출력 (`analysis/summary.md`)

1. **단계 × 클라이언트**: 각 단계 시작 후 settle 시간(기본 1.5 s) 이후의 정상 상태 요청만으로 결과 분포를 보고, 시나리오 기대값과 비교한다.
2. **상태 변경 이벤트 → 관측**: 이벤트마다 클라이언트별 `OBSERVED`(변화 관측, 지연 포함) / `NO_CHANGE_OBSERVED`(요청은 있었으나 기록된 상태 변화 없음) / `UNKNOWN`(구간 안에 요청 없음).
3. 에이전트 생명주기 이벤트 타임라인.
4. OpenSSL 진단 표 (파일 기준).
5. 결과 분류 점검.
6. **서버 로그 대조**(데이터 무결성 확인용이며 E5 결과가 아니다): HTTP 응답을 받은 요청마다 access log가 정확히 1줄 있는가? 실패한 요청에 access log가 없는가? 클라이언트별 error log의 `unknown ca` 수가 수집한 검증 실패 요청 + 진단 실패 수와 일치하는가?
7. **데이터 품질**: 실효 요청률, 건너뛴 틱, 2배 주기를 넘는 공백, 프로세스 수, 런타임 신뢰 `null` 건수.

## 8. 기존 구현 변경 사항과 이유

| 파일 | 변경 | 이유 | 영향 확인 |
|---|---|---|---|
| `docker/client/tls_probe.py` | `build_context(cafile=None, *, cadata=None)` 키워드 인자 추가 (둘 중 하나만 허용) | 에이전트가 해시한 바이트 그대로를 신뢰 앵커로 써야 함 | 기존 호출(`cafile`) 동작 동일, E0 6/6 |
| `docker/client/entrypoint.sh` | 비어 있을 때만 초기화, `CLIENT_MODE` 분기 | 영속 신뢰 저장소, 상주 에이전트 | E0 6/6, 안전 점검 20/20 |
| `docker/client/Dockerfile` | `/lab/trust` 소유권, 에이전트·진단 도구 추가 | named volume 초기 권한 | 비루트 유지 |
| `compose.yaml` | tmpfs → named volume, 고정 IP(10.203.77.0/24), 에이전트 환경변수, `server-logs` 볼륨 | 영속성, 서버 로그의 클라이언트 식별, 원본 로그 수집 | internal 네트워크·read_only·cap_drop 유지 |
| `config/nginx/nginx.conf` | JSON access log·error log **파일 추가**, `/__lab/http-503` 추가 | ms 해상도와 요청 ID 조인, HTTP 오류 분류 점검 | 기존 stdout 로그 형식은 그대로 |
| `experiments/baseline/safety-checks.sh` | 3번: 읽기 전용 `trust-dual.pem` 명시 사용. 6번: 이전 모드로 복원 | 저장소 영속화 후 남은 상태에 따라 실패하던 회귀(11 §4) | 20/20 |
| `docker/client/tls-diag.sh` (3A 신규, 커밋 전 수정) | s_client 출력의 TLS 세션 비밀값을 `[REDACTED]`로 바꿔 기록 | 진단에 필요 없는 비밀값을 증적에 남기지 않음 (12 §4) | 분석은 해당 줄을 쓰지 않음 |
| Phase 1 인증서·스크립트 | **변경 없음** | | 72/72 |

## 9. 측정상의 한계

| 한계 | 영향 | 비고 |
|---|---|---|
| 요청 주기 분해능 | 장애 시작·종료 시점은 요청 간격(500 ms) 안에서만 특정 | 3B에서 주기를 바꾸려면 `--rate` |
| 장애 중 요청률 저하 | 연결 실패 시 요청당 최대 `REQUEST_TIMEOUT_S`(1.5 s)를 쓰므로 실효 요청률이 낮아진다 (P7: 5 s 동안 2~3건) | `missed_ticks`와 공백으로 기록됨. 고정 주기를 유지하려면 비동기 요청이 필요 |
| DNS 시간 초과 처리 | 시간이 초과된 조회 스레드는 백그라운드에서 끝날 때까지 남는다 (최대 4개) | 서버를 장시간 멈추는 실험에서만 의미 있음 |
| 러너 이벤트 시각 | `docker compose exec` 지연(약 100~300 ms) 때문에 적용 시점을 명령 시각으로 정할 수 없다 | 관측 기반 지연으로 대체 |
| error log 해상도 | 1초. 요청 단위 조인은 불가하며 초 단위 개수 대조만 가능 | access log는 ms와 요청 ID로 조인 |
| 서버 측 클라이언트 식별 | 고정 IP에 의존 | compose 고정 IP |
| 수집 경로 | 에이전트 출력은 Docker json-file 로그에서 수집한다. 컨테이너를 재생성하면 로그가 사라진다 | 러너는 수집 전에 에이전트를 멈추고, 수집이 불완전하면 재생성하지 않는다 |
| 런타임 상태 관측 | L3는 에이전트가 자기 상태를 보고한 값이다. 에이전트 코드가 맞다는 전제가 있다 | 실제 핸드셰이크 결과(성공·실패, 앵커 해시)로 교차 확인 |
| `per_job` | 미구현 (client-c는 임시로 `per_request`) | Phase 3B |
| git 상태 | 3A 실행들은 커밋 `fd1b412` + 미커밋 변경(dirty=True) 위에서 실행됐다 | 3B는 커밋된 상태에서 실행할 것을 권장 |
