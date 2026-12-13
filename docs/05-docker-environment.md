# 05. Docker 기반 HTTPS 테스트 환경 (Phase 2)

Phase 1에서 만든 인증서를 **그대로** 사용해, nginx HTTPS 서버 1대와 서로 독립적인 TLS 클라이언트 3대를
Docker Compose로 구성한다. 이번 단계에서는 Old/New 서버 인증서 × Old/Dual/New 신뢰 저장소의 정적 조합(6조건)만
검증한다. 반복 요청과 Rotation 시나리오는 Phase 3에서 다룬다.

```bash
make pki        # (Phase 1) 인증서가 없을 때만
make up         # 서버 + client-a/b/c 기동 (healthcheck 통과까지 대기)
make ps         # 컨테이너 상태, 서버 인증서 프로파일, 클라이언트별 신뢰 모드
make baseline   # 6조건 Baseline → results/baseline/<시각>/
make safety     # 격리·검증·신뢰 저장소 안전 점검 → results/baseline/safety-latest.txt
make tls-check  # 호스트에서 openssl s_client 로 old/dual/new 번들 각각 확인
make down
```

> **2026-12-13 Phase 3A 변경**: 클라이언트 신뢰 저장소는 tmpfs에서 클라이언트별 named volume으로 바뀌었다. 재시작해도 파일이 유지되며,
> 볼륨이 비어 있을 때만 `TRUST_MODE`로 초기화된다. 아래 본문은 Phase 2 당시의 설명이다. 현재 정책은 [10 §3](10-measurement-framework.md#3-신뢰-저장소-유지-정책).

## 1. 아키텍처

```mermaid
flowchart LR
  subgraph host["macOS 호스트"]
    PKI["pki/ (Phase 1 산출물)"]
    HC["scripts/check-tls.sh<br/>openssl s_client"]
  end
  subgraph docker["Docker (Compose project: ca-rotation-lab)"]
    subgraph labnet["labnet: internal=true (외부 경로 없음)"]
      A["client-a<br/>Trust: Old"]
      B["client-b<br/>Trust: Dual"]
      C["client-c<br/>Trust: New"]
      S["server (nginx)<br/>alias service.rotation.test<br/>alias mismatch.rotation.test"]
    end
    E["edge: bridge<br/>(포트 publish 전용)"]
  end
  A -- "HTTPS :443 SNI=service.rotation.test" --> S
  B --> S
  C --> S
  S --- E
  HC -- "127.0.0.1:8443 → 443" --> E
  PKI -. "파일 단위 :ro 마운트" .-> S
  PKI -. "pki/bundles :ro" .-> A & B & C
```

| 구성 요소 | 이미지 | 역할 |
|---|---|---|
| `server` | `nginx:1.30-alpine` (검증 시 nginx 1.30.9) | `service.rotation.test:443` HTTPS, `200` 응답. Old/New 인증서 프로파일 전환 |
| `client-a/b/c` | `docker/client/Dockerfile` (`python:3.13-alpine3.25` + `openssl`) — Python 3.13.18 / OpenSSL 3.5.10 | 각자의 신뢰 저장소로 TLS 검증. Python `ssl`(애플리케이션 관점) + `openssl s_client`(체인 관점) |

세 클라이언트는 같은 이미지에서 빌드되지만 **신뢰 저장소는 컨테이너마다 별도의 tmpfs**에 있다. 기본 배치는
A = Old, B = Dual, C = New 이므로, 서버 인증서 하나에 대해 세 가지 신뢰 상태를 동시에 관찰할 수 있다.

## 2. Docker Compose 구성 (`compose.yaml`)

| 서비스 | 주요 설정 | 이유 |
|---|---|---|
| `server` | `SERVER_CERT=${SERVER_CERT:-old}` | 기동 시 초기 인증서 프로파일 |
| | `healthcheck`: `wget http://127.0.0.1:8080/healthz` | 컨테이너 내부 loopback 전용 HTTP. 헬스체크 때문에 TLS 검증을 생략하는 일이 없도록 |
| | `ports: 127.0.0.1:8443:443` | 호스트 loopback에만 공개. 외부 인터페이스에 노출하지 않음 |
| `client-*` | `TRUST_MODE=${CLIENT_X_TRUST:-old/dual/new}` | 클라이언트별 초기 신뢰 모드 |
| | `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges`, `USER lab (uid 10001)` | 루트 파일시스템(시스템 CA 저장소 포함)을 바꿀 수 없음 |
| | `tmpfs: /lab/trust`, `/tmp` | 쓰기 가능한 곳은 자기 신뢰 저장소와 임시 디렉토리뿐 |
| | `networks: [labnet]` 만 | 외부 인터넷·호스트로 가는 경로 없음 |
| | `depends_on: server (service_healthy)` | 서버 준비 후 기동 |
| | `init: true`, `command: sleep infinity` | 상주하며 `docker compose exec`로 구동 |

환경변수로 초기 상태를 바꿀 수 있다: `SERVER_CERT=new CLIENT_A_TRUST=dual make up`.

## 3. 네트워크 구조

| 네트워크 | 종류 | 연결 | 목적 |
|---|---|---|---|
| `ca-rotation-lab_labnet` | bridge, **`internal: true`** | server, client-a/b/c | 실험 트래픽 전용. 게이트웨이가 없어 외부 IP로 나가는 경로 자체가 없다 |
| `ca-rotation-lab_edge` | bridge | server만 | `127.0.0.1:8443` 포트 publish용. internal 네트워크만으로는 포트를 publish 할 수 없어 분리 |

검증 시 실제 값 (`docker network inspect`, 실행마다 바뀔 수 있음):

```
ca-rotation-lab_labnet internal=true  subnet=172.26.0.0/16  server=172.26.0.2 client-c=172.26.0.3 client-a=172.26.0.4 client-b=172.26.0.5
ca-rotation-lab_edge   internal=false subnet=172.27.0.0/16  server=172.27.0.2
```

### 이름 해석

- 서버는 labnet에서 네트워크 alias **`service.rotation.test`** 로 등록된다. Docker 내장 DNS가 이 이름을 서버 IP로
  해석하므로 `/etc/hosts`를 수정하지 않는다. Phase 1의 Name Constraints(`rotation.test`)와도 맞는다.
- **`mismatch.rotation.test`** alias는 호스트명 검증 음성 테스트 전용이다. 서버는 이 이름으로 들어온 요청에도
  같은(신뢰되는) 인증서를 주지만, 이 이름은 인증서 SAN에 없으므로 클라이언트는 반드시 `62 hostname mismatch`로 거부해야 한다.
- 외부 이름(`example.com`)은 해석되지 않는다 (`gaierror`, [safety 결과](06-baseline-results.md#4-안전-요구사항-검증)).

### 요청 범위 제한 (다층)

1. 네트워크: 클라이언트는 internal 네트워크에만 연결되어 있다.
2. 도구: `tls-probe`, `tls-check`는 `*.rotation.test`와 `localhost` 외 호스트를 **접속 전에 거부**한다.
3. 서버: SNI가 없거나 모르는 이름이면 `ssl_reject_handshake on`으로 핸드셰이크를 거부한다 (`unrecognized_name` alert 112).
4. 호스트 측 확인은 `127.0.0.1:8443`에만 접속한다.

## 4. 인증서 파일 마운트 구조

### 서버

| 호스트 (Phase 1) | 컨테이너 | 모드 |
|---|---|---|
| `pki/old/server/server.fullchain.pem` | `/etc/nginx/tls/old/fullchain.pem` | `:ro` |
| `pki/old/server/private/server.key.pem` | `/etc/nginx/tls/old/privkey.pem` | `:ro` |
| `pki/new/server/server.fullchain.pem` | `/etc/nginx/tls/new/fullchain.pem` | `:ro` |
| `pki/new/server/private/server.key.pem` | `/etc/nginx/tls/new/privkey.pem` | `:ro` |
| `config/nginx/nginx.conf` | `/etc/nginx/nginx.conf` | `:ro` |
| `config/nginx/cert-profiles/` | `/etc/nginx/cert-profiles/` | `:ro` |
| `docker/server/40-select-cert.sh` | `/docker-entrypoint.d/40-select-cert.sh` | `:ro` |
| `docker/server/switch-cert` | `/usr/local/bin/switch-cert` | `:ro` |

- 디렉토리가 아니라 **파일 단위**로 마운트하므로 CSR이나 다른 파일은 컨테이너에 들어가지 않는다.
- **Root/Intermediate CA 개인키(`pki/*/root`, `pki/*/intermediate`)는 어떤 컨테이너에도 마운트하지 않는다** (safety 7번에서 확인).
- `fullchain.pem` = 서버 leaf + Intermediate (Phase 1 산출물 그대로). Root는 보내지 않는다.

### 클라이언트

| 경로 | 종류 | 내용 |
|---|---|---|
| `/lab/bundles/` | 호스트 `pki/bundles` `:ro` 바인드 | `trust-old.pem`, `trust-dual.pem`, `trust-new.pem` — 공용 **카탈로그**. 검증에 직접 쓰지 않음 |
| `/lab/trust/ca-bundle.pem` | 컨테이너별 tmpfs | **이 클라이언트의 활성 신뢰 저장소**. `trust-set`이 카탈로그에서 복사 |
| `/lab/trust/mode` | 컨테이너별 tmpfs | 현재 모드 (`old` / `dual` / `new`) |
| `/etc/ssl/certs/ca-certificates.crt` | 이미지 기본 (읽기 전용) | 시스템 저장소. **사용·변경하지 않음**. 실험 Root가 없음을 확인 |

## 5. 상태 전환 방식

### 서버 인증서: `switch-cert old|new|status`

```
nginx.conf ──include──▶ /etc/nginx/active/cert.conf ──symlink──▶ /etc/nginx/cert-profiles/old.conf
                                                                  /etc/nginx/cert-profiles/new.conf
```

- 기동 시 `40-select-cert.sh`가 `$SERVER_CERT`로 심볼릭 링크를 만든다 (nginx 공식 이미지의 `/docker-entrypoint.d` 훅).
- `docker compose exec server switch-cert new`: 링크 교체 → `nginx -t` → `nginx -s reload`.
  `nginx -t`가 실패하면 이전 링크로 되돌리고 서비스를 건드리지 않는다.
- reload는 graceful하다. 새 worker가 새 인증서를 로드하고, 기존 worker는 진행 중인 연결을 마친 뒤 종료한다.
  **reload 이후 시작된 핸드셰이크부터** 새 인증서가 적용된다.
- 각 프로파일은 `$lab_server_cert` 변수를 설정한다. 응답 본문, `X-Lab-Server-Cert` 헤더, access log에 기록되어
  "어떤 인증서로 응답했는가"를 클라이언트와 서버 양쪽에서 확인할 수 있다.
- `ssl_session_cache off; ssl_session_tickets off;` — 세션 재개 없이 매 연결이 전체 핸드셰이크와 인증서 검증을
  거친다. Rotation 실험에서 재개된 세션이 인증서 변경을 가리는 일을 막는다.
- 활성 링크는 컨테이너 내부 상태다. 컨테이너를 **재생성**하면 `$SERVER_CERT` 값으로 돌아간다 (실험 재현성).

### 클라이언트 신뢰 저장소: `trust-set old|dual|new|status`

- `/lab/bundles/trust-<mode>.pem` → `/lab/trust/ca-bundle.pem.tmp` → `mv` (원자적 교체). 동시에 실행 중인
  probe는 이전 저장소나 새 저장소 중 하나만 본다.
- 컨테이너마다 tmpfs가 따로 있으므로 client-a를 바꿔도 client-b는 영향을 받지 않는다 (safety 6번).
- `tls-probe`는 요청마다 저장소를 새로 읽으므로 재시작 없이 바로 반영된다.

## 6. 클라이언트 도구

### `tls-probe` (`docker/client/tls_probe.py`)

애플리케이션과 같은 방식으로 HTTPS GET 한 번을 보내고 결과를 JSON 한 줄로 출력한다.

- `ssl.create_default_context(cafile=/lab/trust/ca-bundle.pem)`: `cafile`을 주면 **그 파일만** 신뢰 앵커로
  로드한다 (`load_default_certs()`를 호출하지 않음). Python 3.13에서는 `VERIFY_X509_STRICT`도 켜진다.
- 실행 시 `verify_mode == CERT_REQUIRED`, `check_hostname == True`를 assert 한다. 검증을 끄는 옵션은 없다.
- 기록 항목: TLS 버전, cipher, 서버 인증서 subject/issuer/serial/SAN, 검증된 체인 길이, 사용된 신뢰 앵커의
  SHA-256과 저장소 내 위치(`get_verified_chain()`), HTTP 상태, `X-Lab-Server-Cert`, 실패 시 `verify_code`/`verify_message`.
- 종료 코드: 성공 0, TLS/HTTP 실패 1, 사용 오류 2.

### `tls-check` (`docker/client/tls-check.sh`)

```bash
openssl s_client -connect service.rotation.test:443 -servername service.rotation.test \
  -verify_hostname service.rotation.test -CAfile /lab/trust/ca-bundle.pem \
  -verify_return_error -showcerts </dev/null
```

`-verify_return_error`로 검증 실패 시 핸드셰이크를 중단한다. 출력에서 `depth=` (검증 경로), `s:/i:` (서버가 보낸 체인),
`Verify return code`만 추린다.

### 호스트 측: `scripts/check-tls.sh <old|dual|new> [--chain]`

호스트의 OpenSSL 3.6.3으로 `127.0.0.1:8443`에 SNI·호스트명 `service.rotation.test`로 접속한다. Phase 1의
`pki/bundles/trust-*.pem`을 `-CAfile`로 지정하며, 시스템 저장소와 키체인은 쓰지 않는다. `--chain`은 서버가 보낸 PEM을 출력한다.

## 7. 파일별 책임 (Phase 2 추가분)

| 파일 | 책임 |
|---|---|
| `compose.yaml` | 서비스, 네트워크, 마운트, 하드닝 |
| `config/nginx/nginx.conf` | TLS 설정, 기본 서버 거부, `200` 응답, 헬스 엔드포인트, 로그 형식 |
| `config/nginx/cert-profiles/{old,new}.conf` | 인증서/키 경로와 `$lab_server_cert` |
| `docker/server/40-select-cert.sh` | 기동 시 초기 프로파일 선택 |
| `docker/server/switch-cert` | 실행 중 프로파일 전환 (검사 실패 시 롤백) |
| `docker/client/Dockerfile` | 클라이언트 이미지 (비루트, openssl 포함) |
| `docker/client/entrypoint.sh` | 기동 시 `trust-set $TRUST_MODE` |
| `docker/client/trust-set.sh` | 클라이언트 신뢰 저장소 관리 |
| `docker/client/tls_probe.py` | 애플리케이션 관점 TLS/HTTP 검증 |
| `docker/client/tls-check.sh` | OpenSSL 관점 체인/검증 확인 |
| `scripts/check-tls.sh` | 호스트에서 OpenSSL로 확인 |
| `experiments/baseline/run-baseline.sh` | 6조건 실행, 예상 비교, 결과 기록 |
| `experiments/baseline/safety-checks.sh` | 안전 요구사항 검증 |
| `Makefile` | `up / down / ps / baseline / safety / tls-check` 추가 (기존 타깃 변경 없음) |

## 8. Phase 1 대비 확인된 사항

- **Docker Desktop(macOS)의 바인드 마운트는 호스트 파일 권한을 컨테이너 안에서 강제하지 않는다.** 호스트에서 0400인
  서버 키가 컨테이너 안에서는 `root` 소유로 보이고, 비특권 `nginx` 사용자도 읽을 수 있었다. 그래서 Phase 1
  `docs/04`가 예상한 uid 매핑 작업은 필요 없었다. 대신 컨테이너 안의 보호는 다음에 의존한다:
  필요한 파일만 파일 단위 `:ro` 마운트, CA 키 미마운트, 클라이언트에는 어떤 개인키도 없음.
  Linux 네이티브 Docker에서는 권한이 그대로 적용되므로 nginx master(root)만 키를 읽을 수 있다.
- Phase 1 인증서, 설정, 스크립트는 변경하지 않았다. `make verify`는 여전히 72/72 통과한다.
