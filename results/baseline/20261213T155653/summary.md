# Baseline result (20261213T155653)

Server certificate x client trust store, one HTTPS request per condition.
PASS = TLS handshake with chain + hostname verification succeeded and HTTP 200 was received.

| Server cert | Client | Trust | Expected | Python ssl | OpenSSL s_client | Match | Detail | Why |
|---|---|---|---|---|---|---|---|---|
| OLD | client-a | old | PASS | PASS | PASS | yes | HTTP 200, TLSv1.3, served=old, anchor=store[0] | OLD chain ends at OLD Root, which is trusted |
| OLD | client-b | dual | PASS | PASS | PASS | yes | HTTP 200, TLSv1.3, served=old, anchor=store[0] | OLD Root is one of the two trusted Roots |
| OLD | client-c | new | FAIL:20 | FAIL:20 | FAIL:20 | yes | cert_verify 20: unable to get local issuer certificate | OLD Intermediate's issuer (OLD Root) is not in the store |
| NEW | client-a | old | FAIL:20 | FAIL:20 | FAIL:20 | yes | cert_verify 20: unable to get local issuer certificate | NEW Intermediate's issuer (NEW Root) is not in the store |
| NEW | client-b | dual | PASS | PASS | PASS | yes | HTTP 200, TLSv1.3, served=new, anchor=store[1] | NEW Root is one of the two trusted Roots |
| NEW | client-c | new | PASS | PASS | PASS | yes | HTTP 200, TLSv1.3, served=new, anchor=store[0] | NEW chain ends at NEW Root, which is trusted |

Mismatches: 0 / 6

## Environment
```
date        : 2026-12-13 15:56:57 KST
docker      : 29.2.1 linux/arm64
compose     : 5.0.2
nginx       : nginx version: nginx/1.30.9
client      : Python 3.13.18 / OpenSSL 3.5.10 1 Dec 2026
client cli  : OpenSSL 3.5.10 1 Dec 2026 (Library: OpenSSL 3.5.10 1 Dec 2026)
host openssl: OpenSSL 3.6.3 9 Jun 2026 (Library: OpenSSL 3.6.3 9 Jun 2026)
client=client-a trust_mode=old
  trusted root: C=KR, O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION, OU=OLD hierarchy (G1), CN=CA Rotation Lab OLD Root CA G1
client=client-b trust_mode=dual
  trusted root: C=KR, O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION, OU=OLD hierarchy (G1), CN=CA Rotation Lab OLD Root CA G1
  trusted root: C=KR, O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION, OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Root CA G2
client=client-c trust_mode=new
  trusted root: C=KR, O=ca-rotation-lab TEST PKI - NOT FOR PRODUCTION, OU=NEW hierarchy (G2), CN=CA Rotation Lab NEW Root CA G2
```
