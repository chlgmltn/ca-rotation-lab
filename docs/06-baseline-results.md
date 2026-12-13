# 06. Baseline 검증 결과 (Phase 2)

- 실행: `make baseline` → `results/baseline/20261213T145555/`
- 일시: 2026-12-13 14:55 KST, Docker 29.2.1 (linux/arm64), Compose 5.0.2
- 서버: nginx 1.30.9 / 클라이언트: Python 3.13.18 + OpenSSL 3.5.10 / 호스트: OpenSSL 3.6.3
- 조건당 연결 2개: Python `tls-probe`(HTTPS GET) 1개와 `openssl s_client` 1개. 반복 요청은 하지 않았다.
- 판정: **PASS = 체인 검증 + 호스트명 검증 성공, HTTP 200 수신.** 실패는 verify code로 기록한다.

## 1. 결과 매트릭스

| # | 서버 인증서 | 클라이언트 | Trust Store | 예상 | Python `ssl` | OpenSSL `s_client` | 일치 |
|---|---|---|---|---|---|---|---|
| 1 | OLD | client-a | Old  | PASS | ✅ PASS (HTTP 200) | ✅ `0 (ok)` | ✅ |
| 2 | OLD | client-b | Dual | PASS | ✅ PASS (HTTP 200) | ✅ `0 (ok)` | ✅ |
| 3 | OLD | client-c | New  | FAIL | ❌ `20 unable to get local issuer certificate` | ❌ `20` | ✅ |
| 4 | NEW | client-a | Old  | FAIL | ❌ `20 unable to get local issuer certificate` | ❌ `20` | ✅ |
| 5 | NEW | client-b | Dual | PASS | ✅ PASS (HTTP 200) | ✅ `0 (ok)` | ✅ |
| 6 | NEW | client-c | New  | PASS | ✅ PASS (HTTP 200) | ✅ `0 (ok)` | ✅ |

**예상과 실제 불일치: 0 / 6.** 두 클라이언트 구현(Python, OpenSSL CLI)의 결과도 모든 조건에서 같다.

조건별 상세 (`results.jsonl`):

| # | TLS | 서버 인증서 발급자 | 검증 체인 길이 | 사용된 신뢰 앵커 (SHA-256 앞 16자) | 저장소 내 위치 | handshake / 전체 (ms) |
|---|---|---|---|---|---|---|
| 1 | TLSv1.3, TLS_AES_256_GCM_SHA384 | OLD Intermediate CA G1 | 3 | `bff819e9d2818db2` (OLD Root) | store[0] | 7.26 / 7.95 |
| 2 | TLSv1.3, TLS_AES_256_GCM_SHA384 | OLD Intermediate CA G1 | 3 | `bff819e9d2818db2` (OLD Root) | store[0] | 7.02 / 7.69 |
| 3 | – | – | – | – | – | – / 6.52 |
| 4 | – | – | – | – | – | – / 5.87 |
| 5 | TLSv1.3, TLS_AES_256_GCM_SHA384 | NEW Intermediate CA G2 | 3 | `d27a831a1d250b9c` (NEW Root) | **store[1]** | 6.44 / 7.07 |
| 6 | TLSv1.3, TLS_AES_256_GCM_SHA384 | NEW Intermediate CA G2 | 3 | `d27a831a1d250b9c` (NEW Root) | store[0] | 6.31 / 6.90 |

`trust-dual.pem`은 [OLD Root, NEW Root] 순서다. 2번은 store[0](OLD), 5번은 store[1](NEW)로 체인을 완성했다.
즉 Dual Trust 클라이언트는 **서버가 보낸 체인에 맞는 Root를 골라서** 검증한다. 두 Root가 모두 있다고 아무 Root로나 통과하는 것이 아니다.

## 2. 결과 분석

### 성공 조건 (1, 2, 5, 6)

서버는 `leaf + Intermediate`를 보내고, 클라이언트는 Intermediate의 AKI/Issuer에 맞는 Root를 자기 저장소에서 찾아
`depth=2 → 1 → 0` 순서로 검증한다. 5번(NEW 서버 + Dual) 조건의 OpenSSL 출력:

```
depth=2 C=KR, O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION, OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Root CA G2
depth=1 C=KR, O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION, OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Intermediate CA G2
depth=0 C=KR, O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION, OU=NEW hierarchy (G2) server, CN=service.rotation.test
 0 s:C=KR, ..., OU=NEW hierarchy (G2) server, CN=service.rotation.test
   i:C=KR, ..., OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Intermediate CA G2
 1 s:C=KR, ..., OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Intermediate CA G2
   i:C=KR, ..., OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Root CA G2
Verification: OK
Verify return code: 0 (ok)
```

### 실패 조건 (3, 4): `error 20 unable to get local issuer certificate`

4번(NEW 서버 + Old Trust)의 OpenSSL 출력:

```
depth=1 C=KR, ..., OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Intermediate CA G2
verify error:num=20:unable to get local issuer certificate
 0 s:..., CN=service.rotation.test
   i:..., CN=CA Rotation Lab NEW Intermediate CA G2
 1 s:..., CN=CA Rotation Lab NEW Intermediate CA G2
   i:..., CN=CA Rotation Lab NEW Root CA G2
Verification error: unable to get local issuer certificate
Verify return code: 20 (unable to get local issuer certificate)
```

- 클라이언트는 depth 1(Intermediate)까지 올라갔지만, 그 발급자인 NEW Root를 저장소에서 찾지 못했다.
  체인 자체는 올바르다. **"신뢰하는 Root가 없다"**는 의미의 오류다.
- 만료(`10`), 서명 오류(`7`), 호스트명 불일치(`62`)가 아니라 정확히 `20`이 나온다. 그래서 Rotation 실험에서
  "신뢰 저장소가 서버 체인을 따라가지 못해 생긴 장애"를 다른 원인과 구분하는 지표로 쓸 수 있다.
- Python은 이 오류를 `ssl.SSLCertVerificationError`(`verify_code=20`)로 올린다. 실제 애플리케이션 로그에 남는 형태가 이것이다.

### 서버 측 관찰 (`server.log`)

같은 실행의 nginx 로그를 클라이언트 IP로 대응시킨 결과 (client-a=172.26.0.4, client-b=.5, client-c=.3):

```
[server=old] client-a  "GET / HTTP/1.1" 200 cert=old
[server=old] client-b  "GET / HTTP/1.1" 200 cert=old
[server=old] client-c  SSL_do_handshake() failed ... tlsv1 alert unknown ca: SSL alert number 48   (probe)
[server=old] client-c  SSL_do_handshake() failed ... tlsv1 alert unknown ca: SSL alert number 48   (s_client)
[server=new] client-a  SSL_do_handshake() failed ... tlsv1 alert unknown ca: SSL alert number 48   (probe)
[server=new] client-a  SSL_do_handshake() failed ... tlsv1 alert unknown ca: SSL alert number 48   (s_client)
[server=new] client-b  "GET / HTTP/1.1" 200 cert=new
[server=new] client-c  "GET / HTTP/1.1" 200 cert=new
```

- 검증에 실패한 클라이언트는 TLS alert **48 `unknown_ca`**를 보내고 연결을 끊는다. 서버는 HTTP 요청을 받지 못하므로
  **access log에는 아무것도 남지 않고** error log(info 레벨)에만 남는다. 서버의 2xx/5xx 지표만 보는 모니터링으로는
  Rotation 장애가 보이지 않는다는 뜻이다. 그래서 nginx `error_log`를 `info`로 설정했다.
- 성공 요청의 access log에는 `cert=old|new`가 기록되어, 서버가 실제로 어떤 인증서로 응답했는지 서버 쪽에서도 확인된다.

## 3. 예상과 실제의 차이

**판정 결과에는 차이가 없었다.** 실행 과정에서 확인한, 해석할 때 주의할 점은 다음과 같다.

1. **`s_client`는 검증에 실패해도 `New, TLSv1.3, Cipher is ...`를 출력한다.** 협상된 파라미터를 출력할 뿐이며
   연결이 성립했다는 뜻이 아니다. 판정은 `Verify return code`와 종료 코드(`openssl_exit=1`)로만 한다. 실제로 서버는
   alert 48을 받고 HTTP 요청은 오지 않았다.
2. **TLS 1.3에서는 실패가 클라이언트 쪽에서 결정된다.** 서버는 인증서를 보낸 뒤 클라이언트의 alert로만 실패를 안다.
   Phase 3에서 장애 지속 시간을 잴 때는 클라이언트 측 측정이 기준이어야 한다.
3. **실행 중 고친 측정 도구 문제 (환경 문제가 아님):**
   - 호스트명 음성 테스트를 처음에 `server_hostname=other.rotation.test`로 작성했다. Python은 이 값을 SNI로도 쓰므로
     서버가 `unrecognized_name`(alert 112)으로 먼저 거부해 인증서 검증까지 가지 못했다. 그래서 서버가 신뢰되는 인증서를
     주되 SAN에는 없는 이름 `mismatch.rotation.test`를 추가해, 순수한 호스트명 불일치(`62`)를 재현했다.
   - 서버 로그를 단계별로 나눌 때 초 단위 `--since`를 써서 경계 1초 안의 로그가 두 단계에 중복으로 들어갔다.
     마이크로초 단위 `--since/--until` 구간으로 바꿨다. 위 로그는 수정 후 결과다.

## 4. 안전 요구사항 검증

`make safety` (`results/baseline/safety-latest.txt`): **20 PASS / 0 FAIL**

| 요구사항 | 확인 방법 | 결과 |
|---|---|---|
| 요청은 Docker 내부/localhost로 한정 | client-a에서 `1.1.1.1:443` 접속, `example.com` 해석 | `Network unreachable`, `gaierror` |
| | `tls-probe`/`tls-check --host www.example.com` | 접속 전 `refusing non-lab host` |
| | 서버 포트 publish | `127.0.0.1:8443->443/tcp` 만 |
| 인증서 검증을 끄거나 우회하지 않음 | `tls-probe`가 `CERT_REQUIRED`·`check_hostname`을 assert, `x509_strict=true` 기록 | 모든 결과 JSON에 기록 |
| | `s_client -verify_return_error`, 헬스체크는 내부 HTTP | 검증 생략 경로 없음 |
| 호스트명 검증 포함 | `mismatch.rotation.test` (신뢰 체인, SAN 불일치) | Python·probe·OpenSSL 모두 `62 hostname mismatch` |
| | 모르는 SNI (`nope.rotation.test`) | 서버가 alert 112 `unrecognized_name`으로 거부 |
| 시스템 신뢰 저장소 미변경 | 비루트(uid 10001) + `read_only` 루트 FS | `touch /etc/ssl/certs/x` → `Read-only file system` |
| | 시스템 저장소에 실험 Root 존재 여부 | `0`개 |
| | `SSL_CERT_FILE`/`SSL_CERT_DIR` 환경변수 | 없음 |
| | 시스템 저장소만으로 실험 서버 접속 | `20` 실패 (실험 Root는 lab 저장소에만 있음) |
| 클라이언트별 독립 Trust Store | client-a를 `new`로 변경 | client-b는 `dual` 유지, 이후 client-a 복구 |
| CA 키 비노출 | 서버/클라이언트에서 `ca.key.pem`·개인키 검색 | 서버: 자체 서버 키 2개뿐, 클라이언트: 0개 |
| 호스트 macOS 키체인/Trust Store | `check-tls.sh`가 `-CAfile`만 사용 | 변경 없음 |

## 5. 호스트에서 OpenSSL로 확인 (`make tls-check`, 서버 = OLD)

```
host check: trust=old  ... Verify return code: 0 (ok)
host check: trust=dual ... Verify return code: 0 (ok)
host check: trust=new  ... Verify return code: 20 (unable to get local issuer certificate)
```

전체 출력은 `results/baseline/host-tls-check-latest.txt`에 있다. 서버가 보낸 PEM 체인은 `scripts/check-tls.sh dual --chain`으로 볼 수 있다.

## 6. Rotation 실험(Phase 3)에 주는 시사점

| 전환 | Old 클라이언트 | Dual 클라이언트 | New 클라이언트 |
|---|---|---|---|
| 서버 OLD → NEW | ❌ 실패 시작 (#1 → #4) | ✅ 유지 (#2 → #5) | ✅ 복구 (#3 → #6) |
| 서버 NEW → OLD (롤백) | ✅ 복구 | ✅ 유지 | ❌ 실패 시작 |

- **Big Bang**: 서버 교체 순간 아직 Old 저장소를 가진 클라이언트가 `20`으로 실패한다. 클라이언트를 먼저 New로
  바꾸면 반대로 서버 교체 전까지 실패한다. 순서와 무관하게 불일치 구간이 생긴다.
- **Dual Trust**: Dual 클라이언트는 서버가 OLD든 NEW든 성공한다. 모든 클라이언트를 먼저 Dual로 바꾸면 서버 교체와
  롤백 모두 무중단이 된다. New 단독 저장소로 넘어가는 마지막 단계는 서버 롤백 가능성을 없애므로 시점 결정이 필요하다.

## 7. 재현

```bash
make pki && make up && make baseline && make safety && make tls-check
```

결과 파일: `results/baseline/<시각>/{summary.md, results.jsonl, openssl/*.txt, server.log, env.txt}`,
`results/baseline/latest-summary.md`, `safety-latest.txt`, `host-tls-check-latest.txt`.
