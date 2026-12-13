# 04. 제한 사항과 다음 단계

## 제한 사항

| 항목 | 현재 상태 | 영향 / 운영 환경과의 차이 |
|---|---|---|
| CA 개인키 보호 | 암호화되지 않은 PEM 파일 (0400) | 운영에서는 오프라인 Root, HSM, 패스프레이즈를 사용한다. 자동화된 로컬 실험을 위해 생략했다. |
| 폐기 정보 | CRL/OCSP 미발행, CDP·AIA 확장 없음 | `crlnumber`와 `index.txt`는 준비되어 있다. 폐기 기반 롤백 실험이 필요하면 추가한다. |
| Root DN | OLD/NEW가 서로 다른 DN | "같은 DN, 새 키" rekey 방식에서 생기는 발급자 혼동은 재현하지 않는다. |
| 교차 서명 | 없음 | 실제 Root Rotation에서 자주 쓰는 cross-sign(NEW Root를 OLD Root가 서명) 경로는 아직 없다. |
| Name Constraints | `rotation.test`, `localhost`, `127.0.0.0/8` | Docker 서비스명(예: `nginx`)이나 IPv6 `::1`로 접속하면 검증이 실패한다. Docker 네트워크 alias를 `*.rotation.test`로 맞추거나 `lab.env`와 `root-ca.cnf`를 함께 수정해야 한다. |
| 서버 SAN | `service.rotation.test`, `localhost`, `127.0.0.1` | 다른 호스트명이 필요하면 `LAB_SAN_EXTRA`에 추가하고 `make rebuild`. |
| 재현성 | 절차는 결정적, 키·일련번호·지문은 실행마다 다름 | 문서의 지문/SKI 값은 2026-12-13 실행 기준이다. 최신 값은 `make inspect`와 `results/pki/verify-latest.log`로 확인한다. |
| 유효기간 | 생성 시점 기준 | 만료 장애 실험은 `-days`를 짧게 하거나 시간 조작(`faketime` 등)이 필요하다. |
| 검증 범위 | `openssl verify` 기반 정적 검증 | 실제 TLS 핸드셰이크(s_server/s_client, nginx, Python `ssl`)는 다음 단계에서 확인한다. |
| 플랫폼 | macOS ARM64 + Homebrew OpenSSL 3.6.3에서 검증 | 스크립트는 bash 3.2 호환이며 GNU `stat`도 처리하지만 Linux에서는 아직 실행하지 않았다. |

## 다음 단계에서 필요한 것

> 2026-12-13: 아래 1~2는 Phase 2에서 완료했다 ([05](05-docker-environment.md), [06](06-baseline-results.md)). 3~5는 설계 변경에 따라 [07](07-research-design.md)·[09](09-phase-plan.md)로 대체되었다. 아래 원문은 기록으로 보존한다.

1. **TLS 동작 확인**: `openssl s_server`/`s_client`로 `server.fullchain.pem` + `trust-*.pem` 조합별 핸드셰이크 성공·실패를 확인한다 (PKI가 실제 TLS 스택에서 그대로 동작하는지).
2. **Docker Compose 환경**
   - nginx: `ssl_certificate` = `server.fullchain.pem`, `ssl_certificate_key` = `server.key.pem` (읽기 전용 볼륨 마운트, 컨테이너 사용자 권한 고려: 키가 0400 이므로 uid 매핑 또는 컨테이너 내부 복사 필요).
   - 클라이언트(Python): `ssl.create_default_context(cafile=...)`로 `trust-old/new/dual.pem` 지정. 시스템 저장소는 쓰지 않도록 `load_default_certs()` 미호출.
   - 네트워크 alias를 `service.rotation.test`로 지정해 Name Constraints와 맞춘다.
3. **Rotation 시나리오 정의**
   - Big Bang: 서버 인증서와 클라이언트 신뢰 번들을 OLD → NEW로 동시에 교체. 배포 순서 차이로 생기는 불일치 구간을 측정.
   - Dual Trust: ① 모든 클라이언트를 `trust-dual`로 → ② 서버를 NEW 인증서로 → ③ 클라이언트를 `trust-new`로.
   - 롤백: 각 단계에서 이전 상태로 되돌렸을 때 연결 성공 여부.
4. **측정 지표 수집 코드** (`experiments/`): 시간별 연결 성공률, 장애 지속 시간, 실패 원인(`SSLCertVerificationError`의 verify code: 20 `unable to get local issuer certificate`, 62 `hostname mismatch` 등)을 `results/`에 CSV로 저장.
5. **선택 확장**: cross-signed NEW Intermediate, 같은 DN rekey, CRL 기반 폐기, 만료 직전 Root 시나리오.
