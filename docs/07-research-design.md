# 07. 연구 설계 (설계 변경, 2026-12-13)

> 이 문서는 Phase 1~2 완료 후 변경된 프로젝트 목표와 실험 설계를 정의한다.
> **§6의 가설과 예상 결과는 실험 시작 전에 확정한 사전 등록(pre-registration)이다.** 실험 후 결과에 맞춰 고치지 않는다.
> 설계를 바꿔야 하면 §10 변경 이력에 날짜, 이유, 변경 내용을 남기고, 원래 가설도 함께 보존한다.

## 1. 목표

OpenSSL로 분산 서비스 환경의 **계획된 Root CA 교체** 장애를 재현하고, Dual Trust 전략의 효과와 한계를 검증한다.

| 관점 | 질문 |
|---|---|
| **Availability** | 교체 전략과 클라이언트 특성에 따라 연결 성공률과 장애 지속 시간이 어떻게 달라지는가? |
| **Safety** | 서버 인증서 전환, 기존 CA 제거, 롤백을 언제 해도 안전한가? 그 조건을 무엇으로 확인하는가? |
| **Observability** | TLS 신뢰 장애는 어떤 신호(클라이언트 로그, HTTP access log, TLS error log)에 어떻게 나타나는가? |

**최종 질문**: "배포가 완료됐다"는 상태(배포 기록, 파일)와 애플리케이션이 **실제로 메모리에 들고 있는 신뢰 상태**가
다를 수 있는가? 다르다면 실제 TLS 연결 증거에 기반한 **CA Rotation Readiness Validator**로 이를 잡아낼 수 있는가?

범위에서 제외: CA 침해(compromise) 대응과 긴급 폐기, 실제 EKS/Kubernetes 환경 구축, 실제 주문·정산·CI 기능 구현.

## 2. 문제 정의와 참고 자료

### 2.1 구성 요소마다 관리 주체와 갱신 시점이 다르다

참고: [Deep dive into Amazon EKS certificate authority rotation](https://aws.amazon.com/blogs/containers/deep-dive-into-amazon-eks-certificate-authority-rotation/)

이 프로젝트가 가져오는 것은 "CA 교체는 여러 구성 요소에 걸친 작업이고, 각 구성 요소의 관리 주체와 갱신 시점이 다르다"는
**운영상 제약**이다. 서버 인증서를 바꾸는 쪽과 그 서버를 신뢰하는 클라이언트를 갱신하는 쪽이 다르면, 한 번의 명령으로
모든 신뢰 관계를 동시에 바꿀 수 없다.

> ⚠️ 2026-12-13 기준, 자동 수집 도구로는 이 블로그 글의 본문을 가져오지 못했다 (탐색 메뉴만 반환됨).
> 이 글은 인용하지 않는다. EKS 관련 근거는 아래 §2.1.1의 AWS 공식 문서에서만 가져온다.

#### 2.1.1 AWS 공식 문서에서 확인한 내용 (2026-12-13 보완)

참고: [Rotate the EKS cluster certificate authority (CA)](https://docs.aws.amazon.com/eks/latest/userguide/certificate-authority-rotation.html)

**확인 범위**: 자동 수집으로 페이지 약 68,000자 중 앞부분 약 40,000자만 원문 그대로 확보했다. 나머지는 요약본만 얻었다.
**아래에는 원문으로 확인한 내용만 적는다.** 요약본에만 있던 내용(예: in-cluster 컨트롤러 재시작 필요 여부,
webhook·service account 관련 언급, CA 유효기간 수치)은 인용하지 않으며, 쓰려면 원문을 직접 확인해야 한다 (TODO).
페이지의 최종 수정일은 확보한 텍스트에 없었다.

| 항목 | 원문에서 확인한 내용 |
|---|---|
| 교체 대상 | API 서버 인증서를 서명하는 클러스터 CA. CA는 "finite validity period"를 가진다 |
| 시작 주체 | 고객이 언제든 시작할 수 있다. "If you do not initiate CA rotation yourself, we will automatically append a successor CA and activate it before the outgoing CA expires" |
| 단계 1 Append | "A successor CA is appended to the EKS cluster. From this point, the EKS cluster trusts both…" 인증서 서명은 여전히 기존(outgoing) CA가 한다 |
| 단계 2 Distribute | AWS가 관리형 구성 요소(control plane, Auto Mode, Fargate 노드)가 두 CA를 모두 신뢰하도록 갱신한다. `distributionStatus`가 `COMPLETE`가 되기 전에는 활성화할 수 없다 |
| 단계 3 Activate | 새(successor) CA로 서명한다. "The outgoing CA remains trusted but is no longer used for signing." 활성화 후 제한된 기간 동안 롤백할 수 있다 |
| Dual Trust 기간 | "the time between appending a successor CA (Stage 1) and retiring the outgoing CA". **기간의 길이와 기존 CA가 정확히 언제 신뢰에서 빠지는지는 확보한 원문에 없다** |
| 고객 책임 | 외부 클라이언트(워크스테이션, **CI/CD**, 모니터링, 자동화)와 고객이 관리하는 워커 노드(managed node group, Karpenter, self-managed, hybrid)를 **활성화 전에** successor CA를 신뢰하도록 갱신한 뒤 활성화한다 |
| 갱신 방식 예 | kubeconfig는 `aws eks update-kubeconfig`, 자체 kubeconfig를 가진 CI/CD는 `certificate-authority-data` 갱신. managed node group은 버전 업데이트 또는 새 launch template 필요("AWS does not merge user data") |
| 갱신 누락 시 | "Nodes not updated before the successor CA is activated will lose connectivity to the EKS cluster's API server until they are replaced or CA rollback is performed." 갱신하지 않은 클라이언트는 "will not be able to establish a connection" |
| 롤백 | "CA rollback is available to restore connectivity while you complete the remaining updates." (제한된 기간) |
| 알림 | 만료 약 2.5년 전부터 단계별 알림 일정이 있다 (AWS Health, Cluster Insights, email, EventBridge) |

**이 실험에 가져오는 점** (해석이며 EKS 동작에 대한 주장이 아니다)

1. Dual Trust는 실제 운영 모델의 중심이다. Append(신뢰 추가) → Distribute(신뢰 배포) → Activate(서명 전환) →
   기존 CA retire의 순서는 E2의 ①→②→③과 같은 구조다.
2. 관리형 구성 요소의 배포는 `distributionStatus`로 게이트하지만, **고객 관리 구성 요소(CI/CD 포함)의 갱신은 고객 책임**이다.
   배포 상태가 모든 클라이언트의 실제 신뢰 상태를 대변하지 않을 수 있다는 E3a/E3b/E6의 문제의식과 맞닿아 있다.
3. 갱신이 누락된 클라이언트는 활성화 이후 연결이 끊긴다. 복구 수단은 교체(재시작) 또는 롤백이다. 롤백이 연결을 복구할 수
   있는 이유는 활성화 후에도 기존 CA가 신뢰 상태로 남아 있기 때문이다 (E4-1과 같은 구조).

### 2.2 설정 파일 변경과 애플리케이션 반영은 별개다

참고: [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)

이 문서에서 가져오는 사실 (요지, "Mounted ConfigMaps are updated automatically" 절 등):

- 볼륨으로 마운트한 ConfigMap은 갱신되면 파일도 **결국(eventually)** 갱신된다. 지연은 kubelet sync 주기 + 캐시 전파 지연만큼 생길 수 있다.
- 환경변수로 소비한 ConfigMap은 자동 갱신되지 않으며 **Pod 재시작이 필요하다**.
- `subPath`로 마운트한 컨테이너는 ConfigMap 갱신을 **받지 못한다**.
- 문서는 파일이 바뀌었을 때 애플리케이션이 이를 다시 읽는지에 대해서는 다루지 않는다. 다시 읽는 것은 애플리케이션 책임이다.

→ **파일이 갱신됐다는 것과 프로세스가 새 신뢰 저장소를 쓴다는 것은 다른 사실이다.** E3b와 E6의 출발점이다.

### 2.3 실험 환경으로의 단순화 (모델링 매핑)

| 운영 개념 | 이 실험의 모델 | 비고 |
|---|---|---|
| 클러스터/내부 사설 CA | Phase 1 OLD(G1) / NEW(G2) 계층 | 서로 교차 서명 없음 |
| 서버 측 인증서 교체 (관리 주체 1) | `switch-cert old\|new` + graceful reload | 한 시점에 한 체인만 서빙 |
| 클라이언트 신뢰 번들 배포 (관리 주체 2, 3, …) | 클라이언트별 배포 시점·방식이 다른 trust 파일 갱신 | ConfigMap 볼륨 갱신에 해당 |
| 파일 전파 지연 | 클라이언트별 배포 지연 파라미터 | kubelet sync + cache 지연에 해당 |
| 환경변수·시작 시 로딩 | 프로세스 시작 시 1회 로딩 정책 (Client B) | Pod 재시작 필요에 해당 |
| 배포 누락 / `subPath` 고정 | 특정 클라이언트에 배포가 도달하지 않음 (Client C, E3a) | |
| 배포 완료 보고 | 배포 기록(ledger)의 상태 | "선언된 상태" |
| EKS 측 근거 | Append / Distribute / Activate / retire 순서. 관리형 배포는 `distributionStatus`로 게이트하고, CI/CD 등 고객 관리 클라이언트는 고객 책임. 미갱신 시 활성화 후 연결 상실 | §2.1.1 (원문 확인분만) |

**재현이 아니라 모델링이다.** 결과는 "이런 제약이 있으면 이런 현상이 생긴다"를 보이는 것이며, EKS나 Kubernetes 제품의
실제 동작을 주장하지 않는다.

## 3. 가상 서비스 환경

사내 주문 처리 플랫폼의 **Internal Order API**(`service.rotation.test`, 사설 PKI 기반 HTTPS)를 세 내부 클라이언트가 호출한다.
실제 비즈니스 기능은 구현하지 않고, **호출 패턴과 TLS 신뢰 설정의 로딩 방식만** 모델링한다.

| 컨테이너 | 서비스 모델 | 호출 패턴 | 신뢰 저장소 로딩 방식 | 신뢰 설정 갱신 경로 |
|---|---|---|---|---|
| client-a | **Order Service** | 상시, 고빈도 (예: 5 req/s) | **요청마다 파일 재로딩** (`per_request`) | 파일 갱신 즉시 반영 |
| client-b | **Settlement Worker** | 장시간 실행 프로세스, 주기적 배치 (예: 2초마다) | **프로세스 시작 시 1회 로딩** (`startup_only`) | 파일이 바뀌어도 **프로세스 재시작 전까지 미반영** |
| client-c | **CI/CD Runner** | 작업 단위 단발 실행 (예: 10초마다 job) | **job마다 새 프로세스**, 단 신뢰 파일은 runner 릴리스에 고정 (`per_job`) | **runner 자체 배포 주기**에만 갱신. 플랫폼 배포에서 누락될 수 있음 |

초기값(요청 주기, 배치 주기, job 주기, 배포 지연)은 Phase 3에서 확정하고 `config`에 기록한다. 확정 후에는 실험 간에 바꾸지 않는다.

## 4. 상태 모델

각 클라이언트 c의 신뢰 상태를 세 층으로 구분한다. 이 구분이 E3b와 E6의 핵심이다.

| 층 | 의미 | 관측 방법 | 도구 |
|---|---|---|---|
| **L1 선언 상태** | 배포 시스템이 "c에 번들 vX를 배포 완료"라고 기록한 상태 | 배포 ledger | 스크립트 |
| **L2 파일 상태** | c의 컨테이너에 실제로 놓인 trust 파일의 내용 | 파일 안 Root의 지문, `openssl verify -CAfile <파일>`로 새 체인 검증 | **OpenSSL** |
| **L3 런타임 상태** | c의 **실행 중인 프로세스**가 TLS 검증에 실제로 쓰는 신뢰 앵커 | 해당 프로세스의 실제 TLS 핸드셰이크 결과 | Python 프로세스 내부 probe + OpenSSL 체인 증거 |

`served(t)` = 시각 t에 서버가 보내는 체인의 Root, `R(c, t)` = L3 런타임 신뢰 앵커 집합이라고 할 때:

- **가용성 불변식**: 모든 c와 t에 대해 `served(t) ∈ R(c, t)` 이면 신뢰 장애가 없다.
- **전환 안전 조건**: 서버를 OLD에서 NEW로 바꾸기 전에 모든 c에 대해 `NEW ∈ R(c)`.
- **롤백 안전 조건**: NEW에서 OLD로 되돌리려면 모든 c에 대해 `OLD ∈ R(c)`. 즉 **기존 CA 제거는 롤백 가능성을 포기하는 결정이다.**
- 위 조건은 L3 기준이다. L1이나 L2로 판단하면 L1/L2 ≠ L3인 클라이언트에서 조건 판단이 틀린다 (가설 H3b, H6).

## 5. 측정 지표

| 지표 | 정의 | 관점 |
|---|---|---|
| 성공률 | 구간별, 클라이언트별 `ok / 전체 요청` | Availability |
| 장애 지속 시간 | 클라이언트별로 사건 후 첫 실패부터 그 뒤 첫 성공까지. 분해능 = 해당 클라이언트의 요청 주기 | Availability |
| 실패 요청 수, verify code 분포 | `20`(신뢰 앵커 없음), `62`(호스트명) 등 | Availability / Observability |
| 롤백 후 성공 여부 | 롤백 직후 구간의 클라이언트별 성공률 | Safety |
| 신호 가시성 | 각 장애가 각 로그 소스에 남는지, 남는다면 무엇으로 남는지 | Observability |
| 탐지 지연 | 첫 실패부터 각 소스에서 장애를 식별할 수 있는 첫 시점까지 | Observability |
| 판정 정확도 | Validator 판정(READY / NOT READY)과 실제 결과의 혼동 행렬 (TP/FP/FN/TN) | Safety / E6 |
| 예방된 장애 | Validator 게이트를 썼을 때 막힌 실패 요청 수 | E6 |

모든 요청 기록은 JSONL로 남긴다: 시각, 클라이언트, 요청 ID, 결과, verify code, 응답 프로파일, 런타임 번들 지문.
사건(배포, 재시작, 서버 전환, 롤백)은 별도의 이벤트 타임라인으로 기록한다.

## 6. 실험 계획 (사전 등록)

표기: ✅ 성공 지속, ❌ 실패(verify code 20), Δb = B 재시작까지 걸린 시간, Δc = C의 다음 릴리스까지 걸린 시간.
공통 조건: 매 실행 전 `make verify`(Phase 1)와 `make safety`(Phase 2)를 통과해야 한다. 검증 비활성화는 금지한다.

### E0. Baseline 신뢰 관계 (완료)

- Phase 2 결과를 그대로 쓴다: `results/baseline/20261213T145555/` (6조건 중 불일치 0, [06](06-baseline-results.md)).
- 이후 실험에서 "어떤 조합이 실패해야 하는가"의 기준표로 쓴다.

### E1. Big Bang Rotation

- **절차**: 시각 T0에 서버를 NEW로 전환하고 동시에 모든 클라이언트에 `trust-new` 배포를 시작한다. 각 클라이언트는 자기 갱신 경로대로 반영한다 (A 즉시, B 재시작 시점, C 다음 릴리스).
- **H1**: 반영이 늦는 클라이언트는 자기 반영 시점까지 `20`으로 실패한다. A ≈ 0, B ≈ Δb, C ≈ Δc 동안 실패한다.
- **H1′**: 클라이언트 배포를 서버 전환보다 먼저 하면(순서 변형), 실패가 서버 전환 **전** 구간으로 옮겨 갈 뿐 사라지지 않는다.
- **판정**: 클라이언트별 장애 지속 시간과 실패 수. 예상과 실제를 따로 기록한다.

### E2. Dual Trust Rotation

- **절차**: ① 모든 클라이언트에 `trust-dual` 배포 (각자 경로대로 반영, B는 재시작 포함) → ② 모든 클라이언트 반영을 **확인한 뒤** 서버를 NEW로 전환 → ③ `trust-new` 배포 (OLD 제거).
- **H2**: 같은 클라이언트 특성과 지연 조건에서 E1과 달리 모든 단계에서 신뢰 장애(`20`)가 0이다.
- **H2′ (비용)**: 무중단의 대가로 전체 교체 시간이 늘어난다. 단계 ①의 완료가 가장 느린 클라이언트(C)에 묶인다.
- **판정**: 단계별 실패 수와 E1 대비 장애 지속 시간, 전체 소요 시간.

### E3a. 신규 CA 배포 누락

- **절차**: E2를 따르되 단계 ①에서 client-c가 배포 대상에서 빠진다 (C는 OLD-only 유지). 이후 ② 서버 전환.
- **H3a**: ② 직후 C만 `20`으로 실패하고, 누락을 고칠 때까지 계속 실패한다. A와 B는 영향이 없다.
- **추가 관찰**: 배포 ledger가 누락을 정확히 기록하는 경우와 잘못 "완료"로 기록하는 경우를 구분한다.

### E3b. 파일 배포와 런타임 신뢰 상태의 불일치

- **절차**: E2를 따르되 단계 ①에서 client-b의 trust 파일만 `dual`로 갱신하고 **프로세스는 재시작하지 않는다.** 배포 ledger는 "완료"로 기록된다. 이후 ② 서버 전환.
- **H3b**: L1(ledger)과 L2(파일, `openssl verify` 통과)는 B를 준비 완료로 보이지만, ② 직후 B는 `20`으로 실패한다. 재시작하면 즉시 복구된다.
- 이 실험이 "배포 상태 ≠ 런타임 상태"를 직접 보이는 핵심 실험이다.

### E4. 롤백 검증

- **E4-1**: E2 단계 ②(서버 NEW, 클라이언트 dual) 후 서버를 OLD로 롤백 → **H4-1**: 모든 클라이언트 무중단.
- **E4-2**: E2 단계 ③(클라이언트 new-only) 후 서버를 OLD로 롤백
  - **H4-2 (2026-12-13 개정, §10 R1)**: 기존 CA를 신뢰에서 제거한 상태에서 서버 인증서만 기존 인증서로 되돌리면, 해당 클라이언트는 **기존 CA에 대한 신뢰를 복원하기 전까지** TLS 검증에 실패(`20`)할 것으로 예상한다. 서버 롤백만으로는 복구되지 않고, 클라이언트 신뢰 복원(파일 갱신, `startup_only`는 재시작까지)이 반영된 시점에 복구된다. 기존 CA 제거가 아직 런타임에 반영되지 않은 클라이언트(예: 재시작 전의 B)는 실패하지 않을 것으로 예상한다.
  - ~~(원안, fd1b412) new-only로 반영된 클라이언트 전원이 `20`으로 실패한다. 단, ③이 아직 반영되지 않은 클라이언트(예: 재시작 전의 B)는 오히려 성공한다.~~
- **H4**: 롤백 가능 여부는 L3 기준 "OLD ∈ R(c)"로 정확히 예측된다.

### E5. 관측 비교 (E1~E4 데이터 재사용)

- **소스**: (a) 클라이언트 로그 (JSONL), (b) nginx access log, (c) nginx error log.
- **H5-1 (2026-12-13 개정, §10 R2)**: TLS 인증서 검증 실패는 HTTP 요청이 만들어지기 전에 끝나므로 **HTTP access log에 기록되지 않는다**. 따라서 HTTP 응답(상태 코드) 기반 모니터링만으로는 장애가 탐지되지 않을 수 있다.
- **H5-2 (2026-12-13 개정, §10 R2)**: TLS 오류 로그(nginx error log)에서는 일부 실패를 관측할 수 있다. 다만 **관측 범위와 상세 원인 파악 가능성은 로그 설정(예: error_log 레벨)과 클라이언트 동작(예: 실패 시 어떤 alert를 보내는지)에 따라 달라질 수 있다.** E5에서 로그 레벨 조건별로 무엇이 남고 무엇이 남지 않는지 측정한다.
  - ~~(원안 H5-1, fd1b412) 신뢰 장애는 access log에 요청으로 기록되지 않는다. HTTP 상태 코드 기반 지표(5xx 비율)로는 보이지 않고, 요청 수 감소로만 간접적으로 드러난다.~~
  - ~~(원안 H5-2, fd1b412) error log에는 `alert unknown ca (48)`로 남지만 info 레벨이다. nginx 기본 `error_log` 레벨에서는 보이지 않는다.~~
- **H5-3**: 서버 로그만으로는 "어느 서비스가 왜" 실패했는지 직접 알 수 없다. 클라이언트 IP만 남고 verify code는 남지 않는다. 클라이언트 로그만이 `verify_code=20`과 서비스 이름을 함께 준다.
- **판정**: 장애별·소스별 가시성 표와 탐지 지연.

### E6. 배포·파일 기반 준비 상태 검증 vs 실제 연결 기반 검증

- **Validator 판정 수준**
  - **V1 (L1)**: 배포 ledger가 전원 완료라고 기록했는가?
  - **V2 (L2)**: 각 클라이언트의 trust 파일에 대해 OpenSSL로 `openssl verify -CAfile <배포된 파일> -untrusted <NEW Intermediate> <NEW 서버 인증서>`가 통과하는가?
  - **V3 (L3)**: 각 클라이언트의 **실행 중인 프로세스가 자기 런타임 신뢰 컨텍스트로** NEW 체인을 서빙하는 canary 엔드포인트와 실제 핸드셰이크에 성공하는가? 롤백 판정은 OLD canary로 한다. OpenSSL `s_client`는 같은 시점의 체인 증거로 함께 기록한다.
- **절차**: E2, E3a, E3b, E4-2 상황 각각에서 서버 전환(또는 롤백) 직전에 V1, V2, V3을 실행하고, 판정과 실제 결과를 비교한다. 그 다음 V3을 게이트로 썼을 때 실제 장애가 막히는지 확인한다.
- **H6 (예상 판정표)**

| 상황 | 실제로 전환 안전? | V1 | V2 | V3 |
|---|---|---|---|---|
| E2 (정상) | 안전 | READY | READY | READY |
| E3a (C 누락, ledger 정확) | 위험 | NOT READY | NOT READY | NOT READY |
| E3a′ (C 누락, ledger가 "완료"로 오기록) | 위험 | **READY (FP)** | NOT READY | NOT READY |
| E3b (B 미재시작) | 위험 | **READY (FP)** | **READY (FP)** | NOT READY |
| E4-2 롤백 판정 | 위험 | (판정 근거 없음) | 파일 기준 | NOT READY |

- **H6 요약**: V1과 V2는 E3b에서 거짓 양성(FP)을 낸다. V3만 모든 상황에서 실제 결과와 일치한다. V3 게이트를 쓰면 E3a/E3b의 신뢰 장애 요청이 0이 된다.
- **예상되는 한계** (결과와 함께 검증한다)
  - V3은 클라이언트 프로세스가 자기 컨텍스트로 probe 하는 **협조**가 필요하다. 별도 프로세스(사이드카, `docker exec openssl`)는 파일을 새로 읽으므로 V2와 같은 정보밖에 주지 못한다.
  - V3은 probe 시점의 스냅샷이다. probe와 전환 사이에 재시작이나 재배포가 일어나면 판정이 무효가 된다.
  - canary가 실제 서비스와 다른 이름(SNI)을 쓰므로 호스트명 차원의 문제는 잡지 못한다.

## 7. 통제 변수와 타당성 위협

| 항목 | 통제 방법 / 한계 |
|---|---|
| 연결 재사용 | 기본은 **요청마다 새 TLS 연결**로 신뢰 효과만 분리한다. keep-alive 연결이 서버 전환 후에도 살아남아 장애를 가리는 현상은 E3b 변형으로 별도 관찰한다 (nginx `keepalive_timeout` 기본 75초). |
| 세션 재개 | 서버에서 비활성화했다 (Phase 2). |
| 시간 분해능 | 장애 지속 시간은 요청 주기 단위로만 측정된다. 반올림 규칙을 결과에 명시한다. |
| 실행 환경 | Docker Desktop(macOS) 단일 호스트. 네트워크 지연과 스케줄링 지터가 있다. 실험마다 반복 횟수(최소 3회)와 개별 값을 모두 보고한다. |
| TLS 스택 | Python `ssl`(OpenSSL 3.5) 기준이다. 다른 런타임의 신뢰 저장소 로딩 방식은 직접 검증하지 않는다. "시작 시 1회 로딩"은 **모델링된 정책**이지 특정 런타임에 대한 주장이 아니다. |
| 서버 체인 | 서버는 한 시점에 한 체인만 서빙한다. cross-sign이나 SNI별 이중 서빙은 범위 밖이다. |
| 데이터 무결성 | 원시 로그(JSONL, nginx 로그, OpenSSL 출력)를 결과 폴더에 그대로 보존한다. 분석은 원시 로그에서 재계산할 수 있어야 한다. 실패한 실행도 삭제하지 않고 사유와 함께 남긴다. |

## 8. 산출물 범위

| 대상 | 실험 | 내용 |
|---|---|---|
| **과제 보고서 (MVP)** | E0, E1, E2 | OpenSSL 명령과 인증서 검증 원리(Phase 1), 전략별 연결 결과 비교, 1페이지 분량의 실제 결과 표/그림 |
| **기술 블로그 / 포트폴리오** | E3a, E3b, E4, E5, E6 | 실무형 문제 상황, Dual Trust의 한계, 관측 가능성 분석, Readiness Validator 설계와 효과 |

## 9. 역할 분담 원칙

- **OpenSSL이 검증의 기준이다**: 인증서 체인 판정(`openssl verify`), 서버가 보낸 체인 확인(`s_client -showcerts`), 파일 기반 준비 상태(V2), 결과 해석의 verify code 체계.
- **Python**: 장시간 실행 프로세스와 로딩 정책 모델링, 요청 생성, 런타임 probe(V3), 로그 집계.
- **Docker**: 격리, 클라이언트별 독립 상태, 재시작과 배포 시점 제어.

## 10. 변경 이력

| 날짜 | 변경 | 이유 |
|---|---|---|
| 2026-12-13 | 최초 작성 (Phase 1~2 완료 후 설계 변경 반영). **사전 등록 기준점 = 커밋 `fd1b412`** | 단순 Rotation 구현에서 Availability/Safety/Observability 분석 및 Readiness Validator로 목표 확장 |
| 2026-12-13 (R1) | H4-2 개정 (원안은 E4 절에 취소선으로 보존) | 원안은 "new-only 클라이언트가 실패한다"는 결과만 적었고, **복구 조건**(서버 롤백만으로는 부족하며 기존 CA 신뢰 복원이 런타임에 반영돼야 함)을 명시하지 않았다. Safety 관점의 판정 기준을 분명히 하기 위한 보완이다 |
| 2026-12-13 (R2) | H5-1, H5-2 개정 (원안은 E5 절에 취소선으로 보존) | 원안 H5-2는 "nginx 기본 레벨에서는 보이지 않는다"고 **단정**했으나, 이는 로그 레벨 설정과 클라이언트의 alert 동작에 좌우되는 문제다. 관측 가능 범위를 실험으로 측정하는 질문으로 바꾸고, H5-1은 "HTTP 응답 기반 모니터링만으로는 탐지되지 않을 수 있다"로 범위를 좁혔다 |
| 2026-12-13 | §2.1.1 AWS 공식 문서 내용 추가, §2.3 "EKS 측 근거" 기입 | 원문으로 확인한 범위만 기록. 블로그 글은 본문을 확보하지 못해 인용하지 않음 |
| 2026-12-13 (R3) | **가설 변경 없음.** E1/E2 실행 방식의 구현상 변경 D1~D4를 실행 전에 기록 ([13 §6](13-phase3b-e1-e2-design.md#6-07-대비-구현상-변경-실행-전-기록-07-10-r3)) | D1 C의 `per_job` 대신 정해진 시각의 신뢰 파일 갱신, D2 모든 클라이언트 2 req/s, D3 배포 시뮬레이터 대신 계획표 apply, D4 E2 반영 확인을 관측 게이트로. 사용자 범위 지시(per_job·배포 시뮬레이터 제외, 동일 요청 주기)에 따른 것이며 E1/E2 실행 전에 기록했다 |


**R1·R2가 결과를 본 뒤의 수정이 아님을 밝힌다.** 두 개정은 2026-12-13, Phase 3A 착수 시점의 사용자 설계 검토에 따른 것이다.
이 시점까지 실행한 것은 E0(Phase 2 Baseline, 2026-12-13 14:55)과 그 회귀 재실행, 그리고 Phase 3A의 **측정 프레임워크 검증 실행**
(`framework-check`)뿐이다. E1~E6은 한 번도 실행하지 않았다. `framework-check`는 E0 행렬과 클라이언트 로딩 정책에서 결과가
정해지는 조건만 사용하며, 롤백(E4)이나 로그 레벨 비교(E5)를 수행하지 않는다. 원안은 커밋 `fd1b412`에 그대로 남아 있다.
