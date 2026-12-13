# 01. PKI 설계

## 1. 목표

Root CA Rotation 실험을 위해 **서로 완전히 독립된 두 인증서 계층**을 만든다.

- 같은 호스트명(`service.rotation.test`)에 대해 두 서버 인증서가 존재한다.
- 두 인증서는 서로 다른 Root에 묶여 있어, 클라이언트의 신뢰 설정만으로 연결 성공/실패가 결정된다.
- 이 구조 위에서 다음 단계의 Big Bang / Dual Trust 실험을 수행한다.

## 2. 구조

```mermaid
flowchart TB
  subgraph OLD["OLD hierarchy (G1)"]
    OR["OLD Root CA G1<br/>EC P-384 · 5년<br/>self-signed"] --> OI["OLD Intermediate CA G1<br/>EC P-256 · 3년<br/>pathlen:0 · nameConstraints"]
    OI --> OS["service.rotation.test<br/>EC P-256 · 397일<br/>serverAuth"]
  end
  subgraph NEW["NEW hierarchy (G2)"]
    NR["NEW Root CA G2<br/>EC P-384 · 10년<br/>self-signed"] --> NI["NEW Intermediate CA G2<br/>EC P-256 · 3년<br/>pathlen:0 · nameConstraints"]
    NI --> NS["service.rotation.test<br/>EC P-256 · 397일<br/>serverAuth"]
  end
  TO["trust-old.pem"] -.-> OR
  TN["trust-new.pem"] -.-> NR
  TD["trust-dual.pem"] -.-> OR
  TD -.-> NR
```

| 항목 | Root CA | Intermediate CA | Server |
|---|---|---|---|
| 키 | EC P-384 | EC P-256 | EC P-256 |
| 서명 알고리즘 | ecdsa-with-SHA384 (자기서명) | ecdsa-with-SHA384 (Root가 서명) | ecdsa-with-SHA256 (Intermediate가 서명) |
| 유효기간 | OLD 1825일 / NEW 3650일 | 1095일 | 397일 |
| 생성 방식 | `req -x509` | `req -new` → Root의 `ca` | `req -new` → Intermediate의 `ca` |

OLD Root를 NEW Root보다 짧게 둔 것은 "기존 Root 만료가 다가와 교체한다"는 현실적인 시나리오를 반영한 것이다.
모든 값은 `config/lab.env`에서 바꿀 수 있다.

## 3. X.509 확장 필드와 선택 이유

| 확장 | Root | Intermediate | Server | 이유 |
|---|---|---|---|---|
| Basic Constraints | **critical** `CA:TRUE` | **critical** `CA:TRUE, pathlen:0` | **critical** `CA:FALSE` | CA 여부를 명시. `pathlen:0`은 Intermediate가 하위 CA를 만들지 못하게 한다. 서버 인증서가 CA로 오용되는 것을 막는다. |
| Key Usage | **critical** `keyCertSign, cRLSign` | **critical** `keyCertSign, cRLSign` | **critical** `digitalSignature` | CA 키는 인증서/CRL 서명에만 쓴다. ECDSA 서버 키는 핸드셰이크 서명만 하므로 `keyEncipherment`가 필요 없다 (RSA 키 전송 방식에서만 필요, TLS 1.3에는 없음). |
| Extended Key Usage | – | `serverAuth, clientAuth` | `serverAuth` | 서버 인증서는 TLS 서버 용도로만 쓴다. Intermediate의 EKU는 OpenSSL이 하위 체인의 용도 제한으로 처리한다 (다음 단계의 mTLS 가능성 때문에 `clientAuth` 포함). |
| Subject Alt Name | – | – | `DNS:service.rotation.test, DNS:localhost, IP:127.0.0.1` | 현대 TLS 클라이언트는 CN이 아니라 SAN으로 호스트명을 검증한다. 로컬 테스트용으로 localhost/127.0.0.1을 추가했다. |
| Subject Key Identifier | `hash` | `hash` | `hash` | 공개키의 SHA-1 해시. 자식의 AKI와 짝을 이뤄 체인을 구성한다. |
| Authority Key Identifier | `keyid:always` (= 자기 SKI) | `keyid:always` (= Root SKI) | `keyid:always` (= Intermediate SKI) | 발급자 키를 식별한다. **Rotation 시 같은 이름의 CA가 여러 개일 때 올바른 발급자를 고르는 핵심 필드.** |
| Name Constraints | – | **critical** permitted `DNS:rotation.test`, `DNS:localhost`, `IP:127.0.0.0/8` | – | 안전장치. 실험 PKI가 실수로 신뢰되더라도 실제 도메인 인증서를 발급·검증할 수 없게 한다. |

### CSR 확장을 복사하지 않음 (`copy_extensions = none`)

서버 CSR에도 SAN이 들어 있지만, 발급 CA는 이를 무시하고 `[ server_cert ]` 섹션의 값을 직접 넣는다.
CSR 요청자가 `CA:TRUE`나 임의의 SAN을 끼워 넣는 것을 원천 차단하기 위한 CA 운영의 기본 원칙이다.

### 일련번호

각 CA의 `serial` 파일을 `openssl rand -hex 16`(128비트 난수)으로 초기화한다. 예측 불가능한 일련번호는
RFC 5280/CA-Browser Forum 권고이며, 재생성할 때마다 이전 실행과 겹치지 않는다.

## 4. OLD와 NEW를 구분하는 방법

| 구분 요소 | OLD | NEW |
|---|---|---|
| Root CN | `CA Rotation Lab OLD Root CA G1` | `CA Rotation Lab NEW Root CA G2` |
| OU | `OLD hierarchy (G1)` | `NEW hierarchy (G2)` |
| 키 / SKI | 독립 생성 | 독립 생성 |
| 서버 CN / SAN | `service.rotation.test` (동일) | `service.rotation.test` (동일) |

**Root의 DN을 일부러 다르게 했다.** 실제 운영에서는 같은 DN으로 키만 바꾸는 "rekey" 방식도 있으나,
이 경우 클라이언트가 이름으로 발급자를 찾다가 엉뚱한 Root를 고르는 문제가 생긴다.
이번 실험의 1차 목표는 Big Bang과 Dual Trust의 비교이므로 혼동이 없는 DN 분리 방식을 택했다.
같은 DN rekey 시나리오는 확장 실험 후보로 남긴다 ([04](04-limitations-and-next-steps.md)).

## 5. 실험용 인증서와 운영 인증서의 분리

1. **조직명**: 모든 인증서 O = `ca-rotation-lab TEST PKI - NOT FOR PRODUCTION`
2. **도메인**: 예약 TLD `.test` (RFC 6761). 공용 DNS에서 해석되지 않는다.
3. **Name Constraints**: Intermediate가 `rotation.test`, `localhost`, `127.0.0.0/8` 외에는 서명해도 검증 실패 (`error 47: permitted subtree violation`, 검증 결과 참조).
4. **신뢰 범위**: Root는 `pki/bundles/*.pem` 파일로만 존재하고, 실험 클라이언트가 `-CAfile`/`cafile=`로 명시적으로 지정할 때만 신뢰된다. 시스템 Trust Store와 키체인은 건드리지 않는다.
5. **설정 격리**: `common.sh`가 `OPENSSL_CONF`를 해제하고 모든 명령에 프로젝트의 `-config`를 넘긴다.

## 6. 파일 접근 권한

| 대상 | 권한 | 비고 |
|---|---|---|
| `*/private/` 디렉토리 | `0700` | 소유자만 접근 |
| 개인키 `*.key.pem` | `0400` | `umask 077`로 생성해 생성 순간부터 다른 사용자에게 노출되지 않음 |
| 인증서·CSR·번들 | `0644` | 공개 정보 |

`.gitignore`가 `**/private/`, `*.key`, `*.key.pem`, 생성 디렉토리 전체(`pki/old/`, `pki/new/`, `pki/bundles/`)를
제외한다. `verify-pki.sh`가 실제로 `git check-ignore`로 모든 키 파일이 무시되는지 확인한다.

## 7. 파일별 책임

| 파일 | 책임 |
|---|---|
| `config/lab.env` | 실험 파라미터의 단일 출처 (조직명, 도메인, 호스트명, SAN, 곡선, 유효기간) |
| `config/openssl/root-ca.cnf` | Root의 DN, self-sign 확장(`v3_root_ca`), Intermediate 발급 정책·확장(`v3_intermediate_ca`), Name Constraints |
| `config/openssl/intermediate-ca.cnf` | Intermediate의 DN, 서버 인증서 발급 정책·확장(`server_cert`) |
| `config/openssl/server-csr.cnf` | 서버 CSR의 DN과 요청 SAN |
| `scripts/lib/common.sh` | OpenSSL 3 탐지(LibreSSL 배제), `lab.env` 로드, 세대별 경로/이름, `$ENV::` 변수 주입, 키 생성·권한 유틸 |
| `scripts/create-hierarchy.sh` | 한 세대의 Root → Intermediate → Server 생성, fullchain 생성, 권한 정리. 기존 산출물이 있으면 `--force` 없이는 거부 |
| `scripts/build-trust-bundles.sh` | `trust-old/new/dual.pem` 생성 |
| `scripts/init-pki.sh` | 전체 생성 순서 조율 후 검증 실행 |
| `scripts/verify-pki.sh` | 72개 항목 검증, `results/pki/verify-<시각>.log` 및 `verify-latest.log` 기록, 실패 수를 종료 코드로 반환 |
| `scripts/inspect-cert.sh` | 인증서 필드 출력 |
| `scripts/clean-pki.sh` | `pki/old`, `pki/new`, `pki/bundles`만 삭제 |

두 세대가 **같은 `.cnf` 파일을 공유**하고 `$ENV::CA_DIR`, `$ENV::CA_CN` 등으로 값만 주입한다.
덕분에 OLD와 NEW의 차이가 키와 이름뿐임이 구조적으로 보장되며, 실험 결과의 차이를 설정 차이로 오해할 여지가 없다.

## 8. 생성되는 파일 (계층당)

```
pki/<old|new>/
├── root/
│   ├── certs/ca.cert.pem            Root 인증서 (trust anchor)
│   ├── private/ca.key.pem           Root 개인키 (0400)
│   ├── index.txt, serial, crlnumber `openssl ca` 데이터베이스 (발급 이력)
│   └── newcerts/<serial>.pem        Root가 발급한 인증서 사본 (= Intermediate)
├── intermediate/
│   ├── certs/ca.cert.pem            Intermediate 인증서
│   ├── certs/ca-chain.cert.pem      Intermediate + Root
│   ├── csr/ca.csr.pem               Intermediate CSR
│   ├── private/ca.key.pem           Intermediate 개인키 (0400)
│   └── index.txt, serial, ...       발급 이력 (= 서버 인증서)
└── server/
    ├── server.cert.pem              서버 leaf 인증서
    ├── server.fullchain.pem         leaf + Intermediate (nginx ssl_certificate 용)
    ├── server.csr.pem               서버 CSR
    └── private/server.key.pem       서버 개인키 (0400)
pki/bundles/
├── trust-old.pem  trust-new.pem  trust-dual.pem
```

`fullchain`에 Root를 넣지 않은 이유: Root는 클라이언트가 이미 신뢰하고 있어야 하는 대상이며, 서버가
보내더라도 신뢰 근거가 되지 않는다. Rotation 실험에서 "서버가 무엇을 보내는가"와 "클라이언트가 무엇을
신뢰하는가"를 명확히 분리하기 위함이다.
