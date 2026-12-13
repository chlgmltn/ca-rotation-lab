# 02. 인증서 생성 과정과 OpenSSL 명령어

모든 명령은 `scripts/create-hierarchy.sh <old|new>`가 실행하며, 실행 시 `$ openssl ...` 형태로 그대로 출력된다.
아래는 OLD 계층 기준이며 NEW는 경로(`pki/new/...`)와 환경변수 값만 다르다.

> **OpenSSL 버전**: macOS의 `/usr/bin/openssl`은 LibreSSL 3.3.6이다. `common.sh`가
> `/opt/homebrew/opt/openssl@3/bin/openssl`(검증 시 OpenSSL 3.6.3)을 찾아 사용하며, 다른 경로는 `OPENSSL=/path` 로 지정한다.

## 0. 환경변수 주입

OpenSSL 설정 파일은 `$ENV::이름` 으로 환경변수를 읽는다. 스크립트가 다음 값을 export 한 뒤 명령을 실행한다.

| 변수 | 예 (OLD Root 단계) | 사용처 |
|---|---|---|
| `CA_DIR` | `pki/old/root` | `openssl ca` 데이터베이스·키·인증서 위치 |
| `CA_CN`, `CA_OU` | `CA Rotation Lab OLD Root CA G1`, `OLD hierarchy (G1)` | CA의 DN |
| `LAB_ORG`, `LAB_COUNTRY` | `ca-rotation-lab TEST PKI - NOT FOR PRODUCTION`, `KR` | 모든 DN |
| `LAB_DOMAIN` | `rotation.test` | Name Constraints |
| `LAB_HOSTNAME`, `SERVER_SAN`, `SERVER_OU` | `service.rotation.test`, `DNS:service.rotation.test,DNS:localhost,IP:127.0.0.1` | 서버 CSR/인증서 |

## 1. CA 디렉토리 초기화

```bash
mkdir -p pki/old/root/{certs,csr,newcerts,private}
chmod 700 pki/old/root/private
: > pki/old/root/index.txt                    # 발급 이력 DB (빈 파일)
openssl rand -hex 16 > pki/old/root/serial    # 128비트 난수 시작 일련번호
echo 1000 > pki/old/root/crlnumber            # 향후 CRL 발행용
```

`openssl ca`는 `index.txt`에 발급한 인증서를 기록하고 `serial`을 1씩 증가시킨다. 이 이력은 다음 단계의
폐기(CRL)·롤백 실험에서 "어떤 CA가 무엇을 발급했는가"의 근거가 된다.

## 2. Root CA

### 2-1. 개인키 생성

```bash
( umask 077
  openssl genpkey -algorithm EC \
    -pkeyopt ec_paramgen_curve:P-384 -pkeyopt ec_param_enc:named_curve \
    -out pki/old/root/private/ca.key.pem )
chmod 400 pki/old/root/private/ca.key.pem
```

| 옵션 | 목적 |
|---|---|
| `genpkey -algorithm EC` | OpenSSL 3 권장 키 생성 명령 (구식 `ecparam -genkey` 대체) |
| `ec_paramgen_curve:P-384` | Root는 수명이 길어 한 단계 강한 곡선을 사용 |
| `ec_param_enc:named_curve` | 곡선 파라미터를 이름(OID)으로 인코딩. 명시적 파라미터는 TLS 라이브러리가 거부할 수 있음 |
| `umask 077` | 파일이 생성되는 순간부터 소유자 전용 권한 |

### 2-2. 자기서명 인증서

```bash
openssl req -config config/openssl/root-ca.cnf \
  -new -x509 -key pki/old/root/private/ca.key.pem \
  -days 1825 -extensions v3_root_ca \
  -out pki/old/root/certs/ca.cert.pem
```

| 옵션 | 목적 |
|---|---|
| `-new -x509` | CSR을 거치지 않고 바로 자기서명 인증서 생성 (Subject = Issuer) |
| `-config root-ca.cnf` | `[req_dn]`의 DN, `default_md = sha384` 사용 |
| `-extensions v3_root_ca` | `CA:TRUE`, `keyCertSign/cRLSign`, SKI, AKI 적용 |
| `-days 1825` | OLD Root 5년 (NEW는 3650) |

## 3. Intermediate CA

### 3-1. 개인키

```bash
( umask 077; openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
    -pkeyopt ec_param_enc:named_curve -out pki/old/intermediate/private/ca.key.pem )
chmod 400 pki/old/intermediate/private/ca.key.pem
```

### 3-2. CSR

```bash
openssl req -config config/openssl/intermediate-ca.cnf \
  -new -key pki/old/intermediate/private/ca.key.pem \
  -out pki/old/intermediate/csr/ca.csr.pem
```

CSR은 "이 공개키와 이 DN으로 인증서를 발급해 달라"는 요청이며, 요청자 개인키로 서명되어 키 소유를 증명한다.

### 3-3. Root가 서명

```bash
CA_DIR=pki/old/root \
openssl ca -config config/openssl/root-ca.cnf -batch -notext \
  -extensions v3_intermediate_ca -days 1095 \
  -in  pki/old/intermediate/csr/ca.csr.pem \
  -out pki/old/intermediate/certs/ca.cert.pem
```

| 옵션 | 목적 |
|---|---|
| `ca` | `x509 -req`와 달리 정책(`policy_strict`) 검사, DB 기록, 일련번호 관리를 수행하는 CA 명령 |
| `-batch` | 확인 프롬프트 없이 서명 (자동화) |
| `-notext` | 출력 파일에 사람이 읽는 텍스트를 붙이지 않고 PEM만 기록 |
| `-extensions v3_intermediate_ca` | `CA:TRUE, pathlen:0`, EKU, Name Constraints 적용 |
| `policy_strict` | C와 O가 Root와 **일치**해야 서명. 다른 조직의 CSR 서명을 거부 |

```bash
cat pki/old/intermediate/certs/ca.cert.pem pki/old/root/certs/ca.cert.pem \
  > pki/old/intermediate/certs/ca-chain.cert.pem
```

## 4. 서버 인증서

```bash
( umask 077; openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
    -pkeyopt ec_param_enc:named_curve -out pki/old/server/private/server.key.pem )

openssl req -config config/openssl/server-csr.cnf \
  -new -key pki/old/server/private/server.key.pem \
  -out pki/old/server/server.csr.pem

CA_DIR=pki/old/intermediate \
openssl ca -config config/openssl/intermediate-ca.cnf -batch -notext \
  -extensions server_cert -days 397 \
  -in  pki/old/server/server.csr.pem \
  -out pki/old/server/server.cert.pem

cat pki/old/server/server.cert.pem pki/old/intermediate/certs/ca.cert.pem \
  > pki/old/server/server.fullchain.pem
```

| 단계 | 목적 |
|---|---|
| `-extensions server_cert` | `CA:FALSE`, `digitalSignature`, `serverAuth`, SAN(`$ENV::SERVER_SAN`), SKI/AKI |
| `-days 397` | 공개 CA의 TLS 인증서 최대 유효기간 관행과 맞춤 |
| `copy_extensions = none` | CSR의 SAN을 복사하지 않고 CA가 SAN을 직접 결정 |
| `server.fullchain.pem` | TLS 서버가 보낼 체인 (leaf + Intermediate). Root는 포함하지 않음 |

## 5. 신뢰 번들

```bash
cp  pki/old/root/certs/ca.cert.pem pki/bundles/trust-old.pem
cp  pki/new/root/certs/ca.cert.pem pki/bundles/trust-new.pem
cat pki/old/root/certs/ca.cert.pem pki/new/root/certs/ca.cert.pem > pki/bundles/trust-dual.pem
```

`trust-dual.pem`이 Dual Trust 전략의 핵심 산출물이다. 클라이언트가 이 번들을 쓰는 동안에는 서버가 OLD/NEW 중
무엇을 내보내도 검증에 성공한다.

## 6. 검증 명령

### 체인 검증

```bash
openssl verify -x509_strict -purpose sslserver \
  -verify_hostname service.rotation.test \
  -CAfile    pki/old/root/certs/ca.cert.pem \
  -untrusted pki/old/intermediate/certs/ca.cert.pem \
  pki/old/server/server.cert.pem
```

| 옵션 | 목적 |
|---|---|
| `-CAfile` | 신뢰 앵커. **여기에 들어간 인증서만 신뢰된다** (시스템 저장소를 쓰지 않음) |
| `-untrusted` | 체인 구성에 쓸 중간 인증서. 신뢰하지는 않고, 서명 검증으로만 연결됨 (TLS 핸드셰이크에서 서버가 보내는 Intermediate와 동일한 역할) |
| `-x509_strict` | RFC 5280 엄격 검사 (AKI 누락, 잘못된 확장 등 거부) |
| `-purpose sslserver` | Key Usage/EKU가 TLS 서버 용도에 맞는지 검사 |
| `-verify_hostname` / `-verify_ip` | SAN과 호스트명/IP 일치 검사 (TLS 클라이언트와 동일) |

### 키쌍 일치 확인

```bash
openssl pkey -in server.key.pem -pubout | openssl sha256
openssl x509 -in server.cert.pem -noout -pubkey | openssl sha256   # 두 해시가 같아야 함
```

### 인증서 필드 확인

```bash
openssl x509 -in pki/old/server/server.cert.pem -noout -nameopt RFC2253 \
  -subject -issuer -serial -startdate -enddate -fingerprint -sha256 \
  -ext basicConstraints,keyUsage,extendedKeyUsage,subjectAltName,subjectKeyIdentifier,authorityKeyIdentifier,nameConstraints
```

`scripts/inspect-cert.sh old|new|<파일>`이 위 명령에 공개키 종류와 서명 알고리즘을 덧붙여 출력한다.

### Name Constraints 음성 테스트

```bash
# 임시 디렉토리에서 Intermediate 키로 www.example.com 인증서를 직접 서명 (CA DB에 기록하지 않음)
openssl x509 -req -in r.pem -CA intermediate.cert.pem -CAkey intermediate.key.pem \
  -CAcreateserial -CAserial <tmp>/srl -days 1 -extfile ext.cnf -out c.pem
openssl verify -x509_strict -purpose sslserver -CAfile root.pem -untrusted intermediate.cert.pem c.pem
# -> error 47 at 0 depth lookup: permitted subtree violation
```

CA 키를 가진 사람이 정책을 우회해 서명하더라도, 신뢰하는 쪽에서 실제 도메인 인증서를 받아들이지 않음을 보인다.
임시 키·인증서는 검사 직후 삭제된다.
