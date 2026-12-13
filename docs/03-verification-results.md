# 03. 실행 및 검증 결과

아래 내용은 모두 실제 실행 출력이다 (경로는 프로젝트 기준 상대경로로 표기).
키·일련번호·지문·SKI는 실행할 때마다 달라지며, 최신 결과는 `make inspect`와 `results/pki/verify-latest.log`에서 확인한다.

- 실행 일시: 2026-12-13 14:43 KST
- 환경: macOS 26.6.2 (arm64), OpenSSL 3.6.3 9 Jun 2026 (Library: OpenSSL 3.6.3 9 Jun 2026)
- 재현 명령: `make clean && make pki`

## 1. 요약

```
72 passed, 0 failed
```

| 구분 | 결과 |
|---|---|
| OLD 체인 (Root → Intermediate → Server) | ✅ `OK` |
| NEW 체인 (Root → Intermediate → Server) | ✅ `OK` |
| 호스트명 `service.rotation.test` / `localhost` / IP `127.0.0.1` | ✅ 두 서버 모두 일치 |
| `trust-dual.pem` 으로 두 서버 검증 | ✅ 둘 다 `OK` |
| 다른 계층의 Root만 신뢰 | ❌ (의도된 실패) `error 20 unable to get local issuer certificate` |
| Intermediate 누락 | ❌ (의도된 실패) `error 20` |
| SAN에 없는 호스트명 | ❌ (의도된 실패) `error 62 hostname mismatch` |
| Name Constraints 밖 인증서 (`www.example.com`) | ❌ (의도된 실패) `error 47 permitted subtree violation` |
| 키쌍 일치, AKI ↔ SKI 연결 | ✅ 6개 인증서 모두 |
| 개인키 권한 0400 / `private/` 0700 | ✅ |
| 개인키 git 제외 (`git check-ignore`) | ✅ |

**Rotation 실험 관점의 핵심**: `error 20`이 이번 실험에서 관찰할 대표 장애다. 클라이언트가 서버 체인의 Root를
신뢰하지 않으면 TLS 핸드셰이크가 이 오류로 실패한다. Big Bang 교체 시 서버·클라이언트 교체 시점이 어긋나는
구간에서 이 오류가 발생할 것으로 예상하며, Dual Trust 번들은 그 구간을 없앤다.

## 2. 생성 로그 (OLD 계층)

`create-hierarchy.sh`가 실행한 OpenSSL 명령 그대로이다. NEW 계층은 경로와 이름만 다르다.

```
[create-hierarchy.sh] OpenSSL: OpenSSL 3.6.3 9 Jun 2026 (Library: OpenSSL 3.6.3 9 Jun 2026)
[create-hierarchy.sh] Building OLD hierarchy in pki/old
[create-hierarchy.sh] [1/3] CA Rotation Lab OLD Root CA G1
  $ openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-384 -pkeyopt ec_param_enc:named_curve -out pki/old/root/private/ca.key.pem
  $ openssl req -config config/openssl/root-ca.cnf -new -x509 -key pki/old/root/private/ca.key.pem -days 1825 -extensions v3_root_ca -out pki/old/root/certs/ca.cert.pem
[create-hierarchy.sh] [2/3] CA Rotation Lab OLD Intermediate CA G1
  $ openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -pkeyopt ec_param_enc:named_curve -out pki/old/intermediate/private/ca.key.pem
  $ openssl req -config config/openssl/intermediate-ca.cnf -new -key pki/old/intermediate/private/ca.key.pem -out pki/old/intermediate/csr/ca.csr.pem
  $ openssl ca -config config/openssl/root-ca.cnf -batch -notext -extensions v3_intermediate_ca -days 1095 -in pki/old/intermediate/csr/ca.csr.pem -out pki/old/intermediate/certs/ca.cert.pem
Using configuration from config/openssl/root-ca.cnf
Check that the request matches the signature
Signature ok
Certificate Details:
        Serial Number:
            eb:89:19:e1:31:23:7c:10:88:df:86:d0:23:f8:6f:db
        Validity
            Not Before: Dec 13 05:43:13 2026 GMT
            Not After : Dec 12 05:43:13 2029 GMT
        Subject:
            countryName               = KR
            organizationName          = ca-rotation-lab TEST PKI - NOT FOR PRODUCTION
            organizationalUnitName    = OLD hierarchy (G1)
            commonName                = CA Rotation Lab OLD Intermediate CA G1
        X509v3 extensions:
            X509v3 Basic Constraints: critical
                CA:TRUE, pathlen:0
            X509v3 Key Usage: critical
                Certificate Sign, CRL Sign
            X509v3 Extended Key Usage: 
                TLS Web Server Authentication, TLS Web Client Authentication
            X509v3 Subject Key Identifier: 
                A3:F5:08:E4:21:FD:B2:2B:FE:E6:60:C6:3F:3B:F1:BE:96:86:D3:94
            X509v3 Authority Key Identifier: 
                15:91:41:4B:C8:83:87:1F:8A:7B:AF:51:AC:D6:D5:D1:0D:E2:FD:84
            X509v3 Name Constraints: critical
                Permitted:
                  DNS:rotation.test
                  DNS:localhost
                  IP:127.0.0.0/255.0.0.0
Certificate is to be certified until Dec 12 05:43:13 2029 GMT (1095 days)

Write out database with 1 new entries
Database updated
[create-hierarchy.sh] [3/3] Server certificate for service.rotation.test
  $ openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -pkeyopt ec_param_enc:named_curve -out pki/old/server/private/server.key.pem
  $ openssl req -config config/openssl/server-csr.cnf -new -key pki/old/server/private/server.key.pem -out pki/old/server/server.csr.pem
  $ openssl ca -config config/openssl/intermediate-ca.cnf -batch -notext -extensions server_cert -days 397 -in pki/old/server/server.csr.pem -out pki/old/server/server.cert.pem
Using configuration from config/openssl/intermediate-ca.cnf
Check that the request matches the signature
Signature ok
Certificate Details:
        Serial Number:
            9b:d2:29:b4:5e:ad:77:de:56:1e:a2:28:9e:9a:9c:3f
        Validity
            Not Before: Dec 13 05:43:13 2026 GMT
            Not After : Jan 14 05:43:13 2028 GMT
        Subject:
            countryName               = KR
            organizationName          = ca-rotation-lab TEST PKI - NOT FOR PRODUCTION
            organizationalUnitName    = OLD hierarchy (G1) server
            commonName                = service.rotation.test
        X509v3 extensions:
            X509v3 Basic Constraints: critical
                CA:FALSE
            X509v3 Key Usage: critical
                Digital Signature
            X509v3 Extended Key Usage: 
                TLS Web Server Authentication
            X509v3 Subject Key Identifier: 
                B3:4E:A6:FA:73:6C:8B:B0:C9:89:D4:F3:51:0F:50:9A:48:32:01:93
            X509v3 Authority Key Identifier: 
                A3:F5:08:E4:21:FD:B2:2B:FE:E6:60:C6:3F:3B:F1:BE:96:86:D3:94
            X509v3 Subject Alternative Name: 
                DNS:service.rotation.test, DNS:localhost, IP Address:127.0.0.1
Certificate is to be certified until Jan 14 05:43:13 2028 GMT (397 days)

Write out database with 1 new entries
Database updated
[create-hierarchy.sh] OLD hierarchy done
```

<details><summary>NEW 계층 생성 로그</summary>

```
[create-hierarchy.sh] OpenSSL: OpenSSL 3.6.3 9 Jun 2026 (Library: OpenSSL 3.6.3 9 Jun 2026)
[create-hierarchy.sh] Building NEW hierarchy in pki/new
[create-hierarchy.sh] [1/3] CA Rotation Lab NEW Root CA G2
  $ openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-384 -pkeyopt ec_param_enc:named_curve -out pki/new/root/private/ca.key.pem
  $ openssl req -config config/openssl/root-ca.cnf -new -x509 -key pki/new/root/private/ca.key.pem -days 3650 -extensions v3_root_ca -out pki/new/root/certs/ca.cert.pem
[create-hierarchy.sh] [2/3] CA Rotation Lab NEW Intermediate CA G2
  $ openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -pkeyopt ec_param_enc:named_curve -out pki/new/intermediate/private/ca.key.pem
  $ openssl req -config config/openssl/intermediate-ca.cnf -new -key pki/new/intermediate/private/ca.key.pem -out pki/new/intermediate/csr/ca.csr.pem
  $ openssl ca -config config/openssl/root-ca.cnf -batch -notext -extensions v3_intermediate_ca -days 1095 -in pki/new/intermediate/csr/ca.csr.pem -out pki/new/intermediate/certs/ca.cert.pem
Using configuration from config/openssl/root-ca.cnf
Check that the request matches the signature
Signature ok
Certificate Details:
        Serial Number:
            40:3c:3f:3a:b4:55:3d:40:f8:10:6f:83:ad:6c:30:5c
        Validity
            Not Before: Dec 13 05:43:13 2026 GMT
            Not After : Dec 12 05:43:13 2029 GMT
        Subject:
            countryName               = KR
            organizationName          = ca-rotation-lab TEST PKI - NOT FOR PRODUCTION
            organizationalUnitName    = NEW hierarchy (G2)
            commonName                = CA Rotation Lab NEW Intermediate CA G2
        X509v3 extensions:
            X509v3 Basic Constraints: critical
                CA:TRUE, pathlen:0
            X509v3 Key Usage: critical
                Certificate Sign, CRL Sign
            X509v3 Extended Key Usage: 
                TLS Web Server Authentication, TLS Web Client Authentication
            X509v3 Subject Key Identifier: 
                4B:6F:86:30:3C:F8:F8:0E:06:21:86:C1:8A:B3:2B:98:9E:B7:00:15
            X509v3 Authority Key Identifier: 
                53:1A:07:67:F5:C2:07:D4:3E:B0:4E:18:0C:26:DB:59:D3:D5:57:8D
            X509v3 Name Constraints: critical
                Permitted:
                  DNS:rotation.test
                  DNS:localhost
                  IP:127.0.0.0/255.0.0.0
Certificate is to be certified until Dec 12 05:43:13 2029 GMT (1095 days)

Write out database with 1 new entries
Database updated
[create-hierarchy.sh] [3/3] Server certificate for service.rotation.test
  $ openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -pkeyopt ec_param_enc:named_curve -out pki/new/server/private/server.key.pem
  $ openssl req -config config/openssl/server-csr.cnf -new -key pki/new/server/private/server.key.pem -out pki/new/server/server.csr.pem
  $ openssl ca -config config/openssl/intermediate-ca.cnf -batch -notext -extensions server_cert -days 397 -in pki/new/server/server.csr.pem -out pki/new/server/server.cert.pem
Using configuration from config/openssl/intermediate-ca.cnf
Check that the request matches the signature
Signature ok
Certificate Details:
        Serial Number:
            1c:e1:93:3f:fc:6c:22:55:c4:92:36:81:4c:b3:c5:d1
        Validity
            Not Before: Dec 13 05:43:13 2026 GMT
            Not After : Jan 14 05:43:13 2028 GMT
        Subject:
            countryName               = KR
            organizationName          = ca-rotation-lab TEST PKI - NOT FOR PRODUCTION
            organizationalUnitName    = NEW hierarchy (G2) server
            commonName                = service.rotation.test
        X509v3 extensions:
            X509v3 Basic Constraints: critical
                CA:FALSE
            X509v3 Key Usage: critical
                Digital Signature
            X509v3 Extended Key Usage: 
                TLS Web Server Authentication
            X509v3 Subject Key Identifier: 
                C4:46:F5:83:51:39:69:7B:78:4A:E7:B3:43:C0:26:53:D0:58:D3:C6
            X509v3 Authority Key Identifier: 
                4B:6F:86:30:3C:F8:F8:0E:06:21:86:C1:8A:B3:2B:98:9E:B7:00:15
            X509v3 Subject Alternative Name: 
                DNS:service.rotation.test, DNS:localhost, IP Address:127.0.0.1
Certificate is to be certified until Jan 14 05:43:13 2028 GMT (397 days)

Write out database with 1 new entries
Database updated
[create-hierarchy.sh] NEW hierarchy done
```

</details>

## 3. 인증서 필드 (`make inspect`)

```

===== OLD Root CA =====
file: pki/old/root/certs/ca.cert.pem
subject=CN=CA Rotation Lab OLD Root CA G1,OU=OLD hierarchy (G1),O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
issuer=CN=CA Rotation Lab OLD Root CA G1,OU=OLD hierarchy (G1),O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
serial=63199B7C3CA21D4BA3E04B6A39D30A8EC1B562BC
notBefore=Dec 13 05:43:13 2026 GMT
notAfter=Dec 12 05:43:13 2031 GMT
sha256 Fingerprint=BF:F8:19:E9:D2:81:8D:B2:5A:39:C0:71:EA:5D:C0:B7:B7:E5:0E:9F:74:DC:2F:86:9E:6E:E5:E5:54:13:92:6B
X509v3 Basic Constraints: critical
    CA:TRUE
X509v3 Key Usage: critical
    Certificate Sign, CRL Sign
X509v3 Subject Key Identifier: 
    15:91:41:4B:C8:83:87:1F:8A:7B:AF:51:AC:D6:D5:D1:0D:E2:FD:84
X509v3 Authority Key Identifier: 
    15:91:41:4B:C8:83:87:1F:8A:7B:AF:51:AC:D6:D5:D1:0D:E2:FD:84
public key: Public-Key: (384 bit) NIST CURVE: P-384
signature : ecdsa-with-SHA384

===== OLD Intermediate CA =====
file: pki/old/intermediate/certs/ca.cert.pem
subject=CN=CA Rotation Lab OLD Intermediate CA G1,OU=OLD hierarchy (G1),O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
issuer=CN=CA Rotation Lab OLD Root CA G1,OU=OLD hierarchy (G1),O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
serial=EB8919E131237C1088DF86D023F86FDB
notBefore=Dec 13 05:43:13 2026 GMT
notAfter=Dec 12 05:43:13 2029 GMT
sha256 Fingerprint=07:9F:6E:AC:43:EC:BD:5B:79:23:02:97:A2:44:2C:A3:97:BF:03:AC:93:98:92:74:94:73:A6:CA:5C:65:5B:32
X509v3 Basic Constraints: critical
    CA:TRUE, pathlen:0
X509v3 Key Usage: critical
    Certificate Sign, CRL Sign
X509v3 Extended Key Usage: 
    TLS Web Server Authentication, TLS Web Client Authentication
X509v3 Subject Key Identifier: 
    A3:F5:08:E4:21:FD:B2:2B:FE:E6:60:C6:3F:3B:F1:BE:96:86:D3:94
X509v3 Authority Key Identifier: 
    15:91:41:4B:C8:83:87:1F:8A:7B:AF:51:AC:D6:D5:D1:0D:E2:FD:84
X509v3 Name Constraints: critical
    Permitted:
      DNS:rotation.test
      DNS:localhost
      IP:127.0.0.0/255.0.0.0
public key: Public-Key: (256 bit) NIST CURVE: P-256
signature : ecdsa-with-SHA384

===== OLD Server =====
file: pki/old/server/server.cert.pem
subject=CN=service.rotation.test,OU=OLD hierarchy (G1) server,O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
issuer=CN=CA Rotation Lab OLD Intermediate CA G1,OU=OLD hierarchy (G1),O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
serial=9BD229B45EAD77DE561EA2289E9A9C3F
notBefore=Dec 13 05:43:13 2026 GMT
notAfter=Jan 14 05:43:13 2028 GMT
sha256 Fingerprint=AD:8A:80:87:E6:45:A2:31:AC:67:4D:18:89:43:CB:BE:D4:10:6B:58:55:06:8A:56:38:04:BE:5A:EB:1C:36:2B
X509v3 Basic Constraints: critical
    CA:FALSE
X509v3 Key Usage: critical
    Digital Signature
X509v3 Extended Key Usage: 
    TLS Web Server Authentication
X509v3 Subject Key Identifier: 
    B3:4E:A6:FA:73:6C:8B:B0:C9:89:D4:F3:51:0F:50:9A:48:32:01:93
X509v3 Authority Key Identifier: 
    A3:F5:08:E4:21:FD:B2:2B:FE:E6:60:C6:3F:3B:F1:BE:96:86:D3:94
X509v3 Subject Alternative Name: 
    DNS:service.rotation.test, DNS:localhost, IP Address:127.0.0.1
public key: Public-Key: (256 bit) NIST CURVE: P-256
signature : ecdsa-with-SHA256

===== NEW Root CA =====
file: pki/new/root/certs/ca.cert.pem
subject=CN=CA Rotation Lab NEW Root CA G2,OU=NEW hierarchy (G2),O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
issuer=CN=CA Rotation Lab NEW Root CA G2,OU=NEW hierarchy (G2),O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
serial=40A24B1299964BFD70B563AFA73BD794A5496374
notBefore=Dec 13 05:43:13 2026 GMT
notAfter=Dec 10 05:43:13 2036 GMT
sha256 Fingerprint=D2:7A:83:1A:1D:25:0B:9C:A3:D2:56:CA:90:94:8C:0F:D4:16:F2:28:30:5C:C7:37:0D:CB:E3:EC:A1:4B:DD:12
X509v3 Basic Constraints: critical
    CA:TRUE
X509v3 Key Usage: critical
    Certificate Sign, CRL Sign
X509v3 Subject Key Identifier: 
    53:1A:07:67:F5:C2:07:D4:3E:B0:4E:18:0C:26:DB:59:D3:D5:57:8D
X509v3 Authority Key Identifier: 
    53:1A:07:67:F5:C2:07:D4:3E:B0:4E:18:0C:26:DB:59:D3:D5:57:8D
public key: Public-Key: (384 bit) NIST CURVE: P-384
signature : ecdsa-with-SHA384

===== NEW Intermediate CA =====
file: pki/new/intermediate/certs/ca.cert.pem
subject=CN=CA Rotation Lab NEW Intermediate CA G2,OU=NEW hierarchy (G2),O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
issuer=CN=CA Rotation Lab NEW Root CA G2,OU=NEW hierarchy (G2),O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
serial=403C3F3AB4553D40F8106F83AD6C305C
notBefore=Dec 13 05:43:13 2026 GMT
notAfter=Dec 12 05:43:13 2029 GMT
sha256 Fingerprint=53:28:4F:4B:5A:F8:37:5E:4F:ED:D0:62:FD:10:FE:E9:07:44:94:51:1A:8F:D7:5E:CC:50:9E:1A:B1:38:15:18
X509v3 Basic Constraints: critical
    CA:TRUE, pathlen:0
X509v3 Key Usage: critical
    Certificate Sign, CRL Sign
X509v3 Extended Key Usage: 
    TLS Web Server Authentication, TLS Web Client Authentication
X509v3 Subject Key Identifier: 
    4B:6F:86:30:3C:F8:F8:0E:06:21:86:C1:8A:B3:2B:98:9E:B7:00:15
X509v3 Authority Key Identifier: 
    53:1A:07:67:F5:C2:07:D4:3E:B0:4E:18:0C:26:DB:59:D3:D5:57:8D
X509v3 Name Constraints: critical
    Permitted:
      DNS:rotation.test
      DNS:localhost
      IP:127.0.0.0/255.0.0.0
public key: Public-Key: (256 bit) NIST CURVE: P-256
signature : ecdsa-with-SHA384

===== NEW Server =====
file: pki/new/server/server.cert.pem
subject=CN=service.rotation.test,OU=NEW hierarchy (G2) server,O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
issuer=CN=CA Rotation Lab NEW Intermediate CA G2,OU=NEW hierarchy (G2),O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION,C=KR
serial=1CE1933FFC6C2255C49236814CB3C5D1
notBefore=Dec 13 05:43:13 2026 GMT
notAfter=Jan 14 05:43:13 2028 GMT
sha256 Fingerprint=57:1A:F6:F8:48:F3:46:C1:29:5A:39:09:9D:DC:48:12:7B:6A:F1:94:D0:11:F1:D3:A0:08:4B:30:68:2E:3A:CB
X509v3 Basic Constraints: critical
    CA:FALSE
X509v3 Key Usage: critical
    Digital Signature
X509v3 Extended Key Usage: 
    TLS Web Server Authentication
X509v3 Subject Key Identifier: 
    C4:46:F5:83:51:39:69:7B:78:4A:E7:B3:43:C0:26:53:D0:58:D3:C6
X509v3 Authority Key Identifier: 
    4B:6F:86:30:3C:F8:F8:0E:06:21:86:C1:8A:B3:2B:98:9E:B7:00:15
X509v3 Subject Alternative Name: 
    DNS:service.rotation.test, DNS:localhost, IP Address:127.0.0.1
public key: Public-Key: (256 bit) NIST CURVE: P-256
signature : ecdsa-with-SHA256
```

## 4. 전체 검증 리포트 (`make verify`)

```
# ca-rotation-lab PKI verification report
date    : 2026-12-13 14:43:14 KST
openssl : OpenSSL 3.6.3 9 Jun 2026 (Library: OpenSSL 3.6.3 9 Jun 2026) (/opt/homebrew/opt/openssl@3/bin/openssl)
host    : service.rotation.test

## OLD hierarchy (G1)

### Chain verification
  PASS Root is a valid self-signed trust anchor
       $ openssl verify -x509_strict -CAfile pki/old/root/certs/ca.cert.pem pki/old/root/certs/ca.cert.pem
       -> pki/old/root/certs/ca.cert.pem: OK
  PASS Intermediate verifies against Root
       $ openssl verify -x509_strict -CAfile pki/old/root/certs/ca.cert.pem pki/old/intermediate/certs/ca.cert.pem
       -> pki/old/intermediate/certs/ca.cert.pem: OK
  PASS Server verifies: Root -> Intermediate -> Server, purpose sslserver, hostname service.rotation.test
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname service.rotation.test -CAfile pki/old/root/certs/ca.cert.pem -untrusted pki/old/intermediate/certs/ca.cert.pem pki/old/server/server.cert.pem
       -> pki/old/server/server.cert.pem: OK
  PASS Server fullchain file verifies the same way
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname service.rotation.test -CAfile pki/old/root/certs/ca.cert.pem -untrusted pki/old/server/server.fullchain.pem pki/old/server/server.cert.pem
       -> pki/old/server/server.cert.pem: OK
  PASS Server verifies for localhost
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname localhost -CAfile pki/old/root/certs/ca.cert.pem -untrusted pki/old/intermediate/certs/ca.cert.pem pki/old/server/server.cert.pem
       -> pki/old/server/server.cert.pem: OK
  PASS Server verifies for IP 127.0.0.1
       $ openssl verify -x509_strict -purpose sslserver -verify_ip 127.0.0.1 -CAfile pki/old/root/certs/ca.cert.pem -untrusted pki/old/intermediate/certs/ca.cert.pem pki/old/server/server.cert.pem
       -> pki/old/server/server.cert.pem: OK
  PASS Server verifies with the dual-trust bundle
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname service.rotation.test -CAfile pki/bundles/trust-dual.pem -untrusted pki/old/intermediate/certs/ca.cert.pem pki/old/server/server.cert.pem
       -> pki/old/server/server.cert.pem: OK

### Must fail
  PASS Server is rejected by a client trusting only the new Root
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname service.rotation.test -CAfile pki/new/root/certs/ca.cert.pem -untrusted pki/old/intermediate/certs/ca.cert.pem pki/old/server/server.cert.pem
       -> error 20 at 1 depth lookup: unable to get local issuer certificate
  PASS Server is rejected when the Intermediate is not supplied
       $ openssl verify -x509_strict -purpose sslserver -CAfile pki/old/root/certs/ca.cert.pem pki/old/server/server.cert.pem
       -> error 20 at 0 depth lookup: unable to get local issuer certificate
  PASS Server is rejected for a hostname not in its SAN (www.example.com)
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname www.example.com -CAfile pki/old/root/certs/ca.cert.pem -untrusted pki/old/intermediate/certs/ca.cert.pem pki/old/server/server.cert.pem
       -> error 62 at 0 depth lookup: hostname mismatch
  PASS Mixed chain is rejected: old Root + new Intermediate + new server
       $ openssl verify -x509_strict -purpose sslserver -CAfile pki/old/root/certs/ca.cert.pem -untrusted pki/new/intermediate/certs/ca.cert.pem pki/new/server/server.cert.pem
       -> error 20 at 1 depth lookup: unable to get local issuer certificate
  PASS Name constraints: Intermediate-signed cert for www.example.com is rejected
       $ openssl verify -x509_strict -purpose sslserver -CAfile pki/old/root/certs/ca.cert.pem -untrusted pki/old/intermediate/certs/ca.cert.pem <tmpdir>/c.pem
       -> error 47 at 0 depth lookup: permitted subtree violation

### Key pairs and identifier linkage
  PASS Root key matches Root certificate
  PASS Intermediate key matches Intermediate certificate
  PASS Server key matches server certificate
  PASS Root AKI == Root SKI (15:91:41:4B:C8:83:87:1F:8A:7B:AF:51:AC:D6:D5:D1:0D:E2:FD:84)
  PASS Intermediate AKI == Root SKI
  PASS Server AKI == Intermediate SKI (A3:F5:08:E4:21:FD:B2:2B:FE:E6:60:C6:3F:3B:F1:BE:96:86:D3:94)

### Extensions
  PASS Root: basicConstraints critical CA:TRUE
  PASS Root: keyUsage keyCertSign, cRLSign
  PASS Intermediate: CA:TRUE, pathlen:0
  PASS Intermediate: nameConstraints permit rotation.test
  PASS Server: CA:FALSE
  PASS Server: keyUsage digitalSignature
  PASS Server: EKU serverAuth
  PASS Server: SAN contains DNS:service.rotation.test

### File permissions
  PASS key pki/old/root/private/ca.key.pem mode 400
  PASS key pki/old/intermediate/private/ca.key.pem mode 400
  PASS key pki/old/server/private/server.key.pem mode 400
  PASS dir pki/old/root/private mode 700
  PASS dir pki/old/intermediate/private mode 700
  PASS dir pki/old/server/private mode 700

## NEW hierarchy (G2)

### Chain verification
  PASS Root is a valid self-signed trust anchor
       $ openssl verify -x509_strict -CAfile pki/new/root/certs/ca.cert.pem pki/new/root/certs/ca.cert.pem
       -> pki/new/root/certs/ca.cert.pem: OK
  PASS Intermediate verifies against Root
       $ openssl verify -x509_strict -CAfile pki/new/root/certs/ca.cert.pem pki/new/intermediate/certs/ca.cert.pem
       -> pki/new/intermediate/certs/ca.cert.pem: OK
  PASS Server verifies: Root -> Intermediate -> Server, purpose sslserver, hostname service.rotation.test
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname service.rotation.test -CAfile pki/new/root/certs/ca.cert.pem -untrusted pki/new/intermediate/certs/ca.cert.pem pki/new/server/server.cert.pem
       -> pki/new/server/server.cert.pem: OK
  PASS Server fullchain file verifies the same way
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname service.rotation.test -CAfile pki/new/root/certs/ca.cert.pem -untrusted pki/new/server/server.fullchain.pem pki/new/server/server.cert.pem
       -> pki/new/server/server.cert.pem: OK
  PASS Server verifies for localhost
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname localhost -CAfile pki/new/root/certs/ca.cert.pem -untrusted pki/new/intermediate/certs/ca.cert.pem pki/new/server/server.cert.pem
       -> pki/new/server/server.cert.pem: OK
  PASS Server verifies for IP 127.0.0.1
       $ openssl verify -x509_strict -purpose sslserver -verify_ip 127.0.0.1 -CAfile pki/new/root/certs/ca.cert.pem -untrusted pki/new/intermediate/certs/ca.cert.pem pki/new/server/server.cert.pem
       -> pki/new/server/server.cert.pem: OK
  PASS Server verifies with the dual-trust bundle
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname service.rotation.test -CAfile pki/bundles/trust-dual.pem -untrusted pki/new/intermediate/certs/ca.cert.pem pki/new/server/server.cert.pem
       -> pki/new/server/server.cert.pem: OK

### Must fail
  PASS Server is rejected by a client trusting only the old Root
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname service.rotation.test -CAfile pki/old/root/certs/ca.cert.pem -untrusted pki/new/intermediate/certs/ca.cert.pem pki/new/server/server.cert.pem
       -> error 20 at 1 depth lookup: unable to get local issuer certificate
  PASS Server is rejected when the Intermediate is not supplied
       $ openssl verify -x509_strict -purpose sslserver -CAfile pki/new/root/certs/ca.cert.pem pki/new/server/server.cert.pem
       -> error 20 at 0 depth lookup: unable to get local issuer certificate
  PASS Server is rejected for a hostname not in its SAN (www.example.com)
       $ openssl verify -x509_strict -purpose sslserver -verify_hostname www.example.com -CAfile pki/new/root/certs/ca.cert.pem -untrusted pki/new/intermediate/certs/ca.cert.pem pki/new/server/server.cert.pem
       -> error 62 at 0 depth lookup: hostname mismatch
  PASS Mixed chain is rejected: new Root + old Intermediate + old server
       $ openssl verify -x509_strict -purpose sslserver -CAfile pki/new/root/certs/ca.cert.pem -untrusted pki/old/intermediate/certs/ca.cert.pem pki/old/server/server.cert.pem
       -> error 20 at 1 depth lookup: unable to get local issuer certificate
  PASS Name constraints: Intermediate-signed cert for www.example.com is rejected
       $ openssl verify -x509_strict -purpose sslserver -CAfile pki/new/root/certs/ca.cert.pem -untrusted pki/new/intermediate/certs/ca.cert.pem <tmpdir>/c.pem
       -> error 47 at 0 depth lookup: permitted subtree violation

### Key pairs and identifier linkage
  PASS Root key matches Root certificate
  PASS Intermediate key matches Intermediate certificate
  PASS Server key matches server certificate
  PASS Root AKI == Root SKI (53:1A:07:67:F5:C2:07:D4:3E:B0:4E:18:0C:26:DB:59:D3:D5:57:8D)
  PASS Intermediate AKI == Root SKI
  PASS Server AKI == Intermediate SKI (4B:6F:86:30:3C:F8:F8:0E:06:21:86:C1:8A:B3:2B:98:9E:B7:00:15)

### Extensions
  PASS Root: basicConstraints critical CA:TRUE
  PASS Root: keyUsage keyCertSign, cRLSign
  PASS Intermediate: CA:TRUE, pathlen:0
  PASS Intermediate: nameConstraints permit rotation.test
  PASS Server: CA:FALSE
  PASS Server: keyUsage digitalSignature
  PASS Server: EKU serverAuth
  PASS Server: SAN contains DNS:service.rotation.test

### File permissions
  PASS key pki/new/root/private/ca.key.pem mode 400
  PASS key pki/new/intermediate/private/ca.key.pem mode 400
  PASS key pki/new/server/private/server.key.pem mode 400
  PASS dir pki/new/root/private mode 700
  PASS dir pki/new/intermediate/private mode 700
  PASS dir pki/new/server/private mode 700

## OLD vs NEW independence
  PASS OLD and NEW Roots use different keys
  PASS OLD and NEW Roots have different subjects
  PASS OLD and NEW Roots have different SKIs
  PASS OLD and NEW servers use different keys
  PASS OLD and NEW servers present the same SAN (same hostname)
  PASS trust-dual.pem contains exactly 2 Root certificates

## Git exclusion of private keys
  PASS all private key files are git-ignored
  PASS no private key is tracked by git

## Summary
72 passed, 0 failed
```
