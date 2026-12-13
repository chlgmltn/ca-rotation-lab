# ca-rotation-lab

> ⚠️ **실험 전용(TEST ONLY) 사설 PKI.** 이 저장소의 모든 키와 인증서는 로컬 실습용이며,
> 실제 서비스·시스템 Trust Store·macOS 키체인에 절대 등록하지 않는다.

OpenSSL로 구축한 사설 PKI 위에서 **Root CA 교체(Rotation)** 중 발생하는 TLS 연결 장애를 재현하고,
**Big Bang Rotation**(즉시 교체)과 **Dual Trust Rotation**(단계적 교체)을 비교하는 실험 프로젝트.

- Phase 1: 프로젝트 초기화 + 사설 PKI 구축 ✅
- Phase 2: Docker Compose HTTPS 테스트 환경 + 6조건 Baseline ✅ ([05](docs/05-docker-environment.md), [06](docs/06-baseline-results.md))
- Phase 3A: 공통 측정 프레임워크 (상주 클라이언트, 요청마다 TLS 검증, 런타임 신뢰 상태 추적) ✅ ([10](docs/10-measurement-framework.md), [11](docs/11-phase3a-results.md), [12 증적 보존](docs/12-evidence-retention.md))
- Phase 3B: E1 Big Bang · E1′ 클라이언트 먼저 · E2 Dual Trust 비교 실험, 각 3회 ✅ ([13 설계](docs/13-phase3b-e1-e2-design.md), [14 결과](docs/14-phase3b-results.md), [15 OpenSSL 증적](docs/15-openssl-evidence.md))
- 이후 계획 (2026-12-13 설계 변경): Availability · Safety · Observability 관점의 E1~E6 실험과
  CA Rotation Readiness Validator → [07 연구 설계](docs/07-research-design.md) · [08 재사용·갭 분석](docs/08-reuse-and-gap-analysis.md) · [09 Phase 계획](docs/09-phase-plan.md)

## 빠른 시작

```bash
brew install openssl@3      # macOS 기본 /usr/bin/openssl 은 LibreSSL 이므로 필요
make pki                    # OLD/NEW 두 계층 + 신뢰 번들 생성 후 자동 검증
make inspect                # 모든 인증서의 Subject/Issuer/SAN/유효기간/확장 출력
make verify                 # 검증만 다시 실행 (리포트: results/pki/verify-latest.log)
make rebuild                # 기존 산출물을 덮어쓰고 새로 생성
make clean                  # 생성된 키·인증서 전부 삭제

# Phase 2 (Docker Desktop 필요)
make up                     # nginx + client-a(Old) / client-b(Dual) / client-c(New) 기동
make baseline               # 서버 Old/New × Trust Old/Dual/New = 6조건 → results/baseline/
make safety                 # 외부 차단·호스트명 검증·Trust Store 격리 점검
make tls-check              # 호스트에서 openssl s_client 로 127.0.0.1:8443 확인

# Phase 3A (측정 프레임워크)
make measure-check          # 프레임워크 검증 시나리오 → results/runs/<run_id>/
make clock                  # 호스트 ↔ Docker VM 시계 오프셋 측정

# Phase 3B (E1/E2)
make e1 / make e1-order / make e2   # 시나리오 1회 실행 → results/runs/<run_id>/
make phase3b-compare        # 전 실행 비교 → results/phase3b/comparison.md
make down
```

## 디렉토리 구조

```
ca-rotation-lab/
├── Makefile                     진입점 (pki / rebuild / verify / inspect / clean / up / down / ps / baseline / safety / tls-check / measure-check / clock)
├── compose.yaml                 Phase 2: server(nginx) + client-a/b/c, labnet(internal) + edge
├── config/
│   ├── lab.env                  실험 파라미터: 호스트명, 곡선, 유효기간, 조직명
│   ├── openssl/
│   │   ├── root-ca.cnf          Root CA self-sign + Intermediate 발급 정책·확장
│   │   ├── intermediate-ca.cnf  Intermediate CSR + 서버 인증서 발급 정책·확장
│   │   └── server-csr.cnf       서버 CSR의 DN/SAN
│   └── nginx/                   nginx.conf, cert-profiles/{old,new}.conf
├── docker/
│   ├── server/                  40-select-cert.sh (초기 인증서), switch-cert (실행 중 전환)
│   └── client/                  Dockerfile, tls_probe.py, tls-check.sh, trust-set.sh,
│                                client_agent.py (상주 에이전트), tls-diag.sh (OpenSSL 진단)
├── scripts/
│   ├── lib/common.sh            OpenSSL 3 탐지, 세대(old/new) 변수, 키 생성·권한 유틸
│   ├── init-pki.sh              전체 생성 오케스트레이션 (old → new → bundles → verify)
│   ├── create-hierarchy.sh      한 계층 생성: Root → Intermediate → Server
│   ├── build-trust-bundles.sh   클라이언트 신뢰 번들 (old / new / dual)
│   ├── verify-pki.sh            체인·호스트명·키쌍·SKI/AKI·확장·권한·음성 테스트
│   ├── inspect-cert.sh          인증서 필드 출력
│   ├── check-tls.sh             호스트에서 openssl s_client 로 실행 중인 서버 확인
│   └── clean-pki.sh             생성물 삭제
├── pki/                         (생성물, git 제외)  old/  new/  bundles/
├── experiments/
│   ├── baseline/                run-baseline.sh (6조건), safety-checks.sh
│   └── framework/               labctl.py (runner), scenarios.py, analyze.py
├── results/                     실험 결과: pki/, baseline/, runs/<run_id>/, phase3b/ (*.log 는 선별 보존, docs/12)
└── docs/
    ├── 01-pki-design.md         PKI 구조와 설계 결정
    ├── 02-openssl-commands.md   사용한 OpenSSL 명령어와 각 목적
    ├── 03-verification-results.md  실제 실행·검증 결과
    ├── 04-limitations-and-next-steps.md
    ├── 05-docker-environment.md    Phase 2 아키텍처·Compose·네트워크·마운트
    ├── 06-baseline-results.md      6조건 Baseline 실제 결과와 분석 (= E0)
    ├── 07-research-design.md       설계 변경: 목표, 서비스 모델, 상태 모델, E0~E6 사전 등록 가설
    ├── 08-reuse-and-gap-analysis.md  기존 구현 재사용 여부와 추가 구현 항목
    ├── 09-phase-plan.md            Phase 3~7 계획과 완료 기준
    ├── 10-measurement-framework.md Phase 3A 측정 프레임워크 설계 (스키마, 시간 기준, 신뢰 저장소 정책)
    ├── 11-phase3a-results.md       Phase 3A 실행·검증 결과 (실패 실행 포함)
    ├── 12-evidence-retention.md    실험 증적 보존 정책과 민감정보 점검
    ├── 13-phase3b-e1-e2-design.md  E1/E2 실행 설계·사전 예측 (실행 전 작성)
    ├── 14-phase3b-results.md       E1/E1′/E2 결과 비교
    └── 15-openssl-evidence.md      과제 보고서용 OpenSSL 명령·결과 정리
```

## 생성되는 PKI

```
OLD (G1)                                   NEW (G2)
CA Rotation Lab OLD Root CA G1  (P-384)    CA Rotation Lab NEW Root CA G2  (P-384)
 └─ OLD Intermediate CA G1      (P-256)     └─ NEW Intermediate CA G2      (P-256)
     └─ service.rotation.test   (P-256)         └─ service.rotation.test   (P-256)
```

두 계층은 키·DN·SKI가 모두 다르며 서로 교차 서명하지 않는다. 서버 인증서 두 장은 같은 호스트명을
쓰므로, 클라이언트가 어떤 Root를 신뢰하느냐에 따라서만 TLS 성공/실패가 갈린다.

| 신뢰 번들 (`pki/bundles/`) | 포함 Root | OLD 서버 | NEW 서버 |
|---|---|---|---|
| `trust-old.pem`  | OLD | ✅ | ❌ |
| `trust-new.pem`  | NEW | ❌ | ✅ |
| `trust-dual.pem` | OLD + NEW | ✅ | ✅ |

## 보안 원칙

- 개인키는 `private/` (0700) 아래 0400 권한으로 생성되며 `.gitignore`로 제외된다 (`make verify`가 확인).
- 모든 인증서 O = `ca-rotation-lab TEST PKI - NOT FOR PRODUCTION`, 호스트는 예약 TLD `.test`.
- Intermediate CA의 **Name Constraints**가 `rotation.test`, `localhost`, `127.0.0.0/8` 외 이름을 거부한다.
  실수로 신뢰되더라도 실제 도메인 인증서를 위조하는 데 쓸 수 없다.
- 스크립트는 시스템 Trust Store, 키체인, 시스템 `openssl.cnf`를 읽거나 수정하지 않는다.
