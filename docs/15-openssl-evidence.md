# 15. OpenSSL 검증 증적 (과제 보고서용 정리)

E0~E2에서 **실제로 실행한** OpenSSL 명령과 그 결과를 한곳에 정리한다. 반복 측정 요청(Python `ssl`)과는 별도로 수집했으며,
**진단 요청은 성공률·실패 건수 집계에 포함하지 않는다**(진단은 `diagnostics/`, 반복 요청은 `requests.jsonl`).
세션 비밀값(`Session-ID`, `Resumption PSK`, 티켓)은 출력에서 `[REDACTED]`로 제거된다([12 §4](12-evidence-retention.md)).

## 1. 사용한 명령

### 1.1 컨테이너 안 진단 (`tls-diag`, 각 클라이언트의 신뢰 **파일** 기준)

```sh
# (1) 신뢰 파일에 든 Root 목록
openssl crl2pkcs7 -nocrl -certfile /lab/trust/ca-bundle.pem | openssl pkcs7 -print_certs -noout

# (2) 실제 핸드셰이크: 인증서 검증 + 호스트명 검증, 실패 시 오류로 종료, 서버가 보낸 체인 출력
openssl s_client -connect service.rotation.test:443 -servername service.rotation.test \
  -verify_hostname service.rotation.test -CAfile /lab/trust/ca-bundle.pem \
  -verify_return_error -showcerts </dev/null

# (3) 서버가 보낸 체인을 PEM으로 분리 → 각 인증서의 subject / issuer
openssl x509 -in c0.pem -noout -subject -issuer -nameopt RFC2253

# (4) 받은 체인을 같은 신뢰 파일로 오프라인 재검증 (TLS 서버 용도, 엄격 모드, 호스트명)
openssl verify -x509_strict -purpose sslserver -verify_hostname service.rotation.test \
  -CAfile /lab/trust/ca-bundle.pem -untrusted <중간 CA들> c0.pem
```

### 1.2 호스트 오프라인 검증 행렬 (Phase 1 산출물, OpenSSL 3.6.3)

```sh
openssl verify -x509_strict -purpose sslserver -verify_hostname service.rotation.test \
  -CAfile pki/bundles/trust-<old|dual|new>.pem \
  -untrusted pki/<old|new>/intermediate/certs/ca.cert.pem pki/<old|new>/server/server.cert.pem
```

원본 출력: [`results/phase3b/host-openssl-verify.txt`](../results/phase3b/host-openssl-verify.txt)

| 서버 인증서 \ 신뢰 번들 | trust-old | trust-dual | trust-new |
|---|---|---|---|
| OLD 체인 | `OK` (exit 0) | `OK` (exit 0) | `error 20 at 1 depth lookup: unable to get local issuer certificate` (exit 2) |
| NEW 체인 | `error 20 at 1 depth lookup` (exit 2) | `OK` (exit 0) | `OK` (exit 0) |

E0 Baseline(6조건, Python `ssl`과 `s_client` 모두 일치, [06](06-baseline-results.md))과 같은 행렬이다. **E1/E2의 모든 결과는 이 행렬로 설명된다.** 각 시점에 서버가 보내는 체인과 클라이언트 런타임이 신뢰하는 번들의 조합이 결과를 정한다.

## 2. E1/E2 단계별 OpenSSL 결과 (본 실행 9회 집계)

각 칸은 같은 시점·같은 클라이언트의 진단 3회(실행 3회) 결과다. 모든 칸에서 3회 모두 같았다.
`s_client` = `Verify return code`, `verify` = 오프라인 재검증 오류 코드(없으면 OK).

| 시나리오 | 시점 | 서버가 보낸 leaf 발급자 | client-a (파일 / s_client / verify) | client-b | client-c |
|---|---|---|---|---|---|
| 공통 | S0 교체 전 | OLD Intermediate G1 | old / 0 / OK | old / 0 / OK | old / 0 / OK |
| E1 | T+8 서버 NEW, b·c 미반영 | NEW Intermediate G2 | new / 0 / OK | old / **20** / **20** | old / **20** / **20** |
| E1 | T+40 전원 반영 | NEW Intermediate G2 | new / 0 / OK | new / 0 / OK | new / 0 / OK |
| E1′ | T+8 a만 new, 서버 OLD | OLD Intermediate G1 | new / **20** / **20** | old / 0 / OK | old / 0 / OK |
| E1′ | T+40 전원 반영, 서버 NEW | NEW Intermediate G2 | new / 0 / OK | new / 0 / OK | new / 0 / OK |
| E2 | T+33 ① dual, 서버 OLD | OLD Intermediate G1 | dual / 0 / OK | dual / 0 / OK | dual / 0 / OK |
| E2 | T+38 ② dual, 서버 NEW | NEW Intermediate G2 | dual / 0 / OK | dual / 0 / OK | dual / 0 / OK |
| E2 | T+80 ③ new, 서버 NEW | NEW Intermediate G2 | new / 0 / OK | new / 0 / OK | new / 0 / OK |

- 반복 측정 요청의 결과와 같다. 예: E1 T+8에 b·c의 반복 요청도 모두 verify code 20. 다만 진단은 **파일** 기준이고 반복 요청은 **런타임** 기준이다. Phase 3B에서는 apply를 통제했으므로 두 기준이 일치한다([14 §2](14-phase3b-results.md#2-실험-환경과-통제-변수)).
- E2의 T+33과 T+38은 같은 dual 파일로 서버 전환 **전과 후의 두 체인을 모두** 검증한 증거다. Dual Trust 구간에서 무중단이 가능한 이유를 보여 준다.

## 3. 대표 원본 출력

### 3.1 실패: E1, T+8, client-b (신뢰 파일 old, 서버 NEW)

`results/runs/20261213T163225-e1-bigbang/diagnostics/D005-client-b.txt` (발췌, O= 필드 생략)

```
trust_file_mode=old
trust_file_root=CA Rotation Lab OLD Root CA G1
depth=1 C=KR, OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Intermediate CA G2
verify error:num=20:unable to get local issuer certificate
Verification error: unable to get local issuer certificate
Verify return code: 20 (unable to get local issuer certificate)
s_client_exit=1
served_chain_0=CN=service.rotation.test,OU=NEW hierarchy (G2) server,... | issuer=CN=CA Rotation Lab NEW Intermediate CA G2,...
served_chain_1=CN=CA Rotation Lab NEW Intermediate CA G2,... | issuer=CN=CA Rotation Lab NEW Root CA G2,...
=== verify
error 20 at 1 depth lookup: unable to get local issuer certificate
error c0.pem: verification failed
verify_exit=2
```

해석: 서버는 NEW Intermediate까지 보냈다(depth 1). 그 발급자인 NEW Root가 클라이언트 신뢰 파일(OLD Root만 있음)에 없어 체인을 완성하지 못했다.
`s_client`(실제 핸드셰이크)와 `verify`(오프라인)가 같은 이유(20)로 실패했다.

### 3.2 성공: E2, T+38, client-c (신뢰 파일 dual, 서버 NEW)

`results/runs/20261213T163447-e2-dual-trust/diagnostics/D009-client-c.txt` (발췌)

```
trust_file_mode=dual
trust_file_root=CA Rotation Lab OLD Root CA G1
trust_file_root=CA Rotation Lab NEW Root CA G2
depth=2 C=KR, OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Root CA G2
verify return:1
depth=1 C=KR, OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Intermediate CA G2
verify return:1
depth=0 C=KR, OU=NEW hierarchy (G2) server, CN=service.rotation.test
verify return:1
Verification: OK
Verified peername: service.rotation.test
Verify return code: 0 (ok)
=== verify
c0.pem: OK
```

해석: dual 파일 안의 NEW Root(depth 2)가 신뢰 앵커가 되어 leaf → Intermediate → Root 체인이 완성됐다. 호스트명도 검증됐다(`Verified peername`).

### 3.3 서버 측 기록 (같은 실패가 서버에 남는 형태)

`results/runs/20261213T163225-e1-bigbang/server-logs/error.log` (info 레벨)

```
2026/12/13 07:32:50 [info] ... SSL_do_handshake() failed (SSL: error:0A000418:SSL routines::tlsv1 alert unknown ca:SSL alert number 48) while SSL handshaking, client: 10.203.77.11, server: 0.0.0.0:443
```

클라이언트가 verify code 20으로 거부하면서 보낸 TLS alert `unknown_ca`(48)가 서버에 기록된다. 같은 요청은 access log에 남지 않는다(HTTP 요청 전 실패).
9회 모두 클라이언트별 `unknown ca` 수 = 검증 실패 요청 수 + 실패한 진단 수로 일치했다. 이는 데이터 무결성 확인이며, 로그 레벨에 따른 관측성 비교(E5)는 수행하지 않았다.

## 4. 보고서에 옮길 때의 주의

- verify code 20의 의미는 "발급자 인증서를 신뢰 저장소에서 찾지 못함"이다. 서버 인증서 자체는 유효하다. 같은 체인이 다른 신뢰 번들로는 OK이기 때문이다(§1.2 행렬).
- E2의 OK는 Dual 번들에 Root 두 개가 함께 있기 때문이다. 어느 Root가 앵커가 됐는지는 `depth=2` 줄과 반복 요청의 `trust_anchor_sha256`으로 확인할 수 있다.
- 진단은 각 시점의 **스냅샷**이다(실행당 9~12회). 시간에 따른 장애 구간은 반복 측정 요청으로 측정했다([14](14-phase3b-results.md)).
