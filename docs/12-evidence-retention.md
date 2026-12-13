# 12. 실험 증적 보존 정책 (2026-12-13)

실험 결과를 Git에 무엇을 넣고 무엇을 빼는지, 그리고 그 이유를 정한다. 적용 대상은 `results/`이고 Phase 3A부터 적용한다.
Phase 1~2의 기존 규칙(`results/**/*.log` 제외)은 바꾸지 않고 그 위에 예외를 추가한다.

## 1. 항상 보존 (Git 포함)

| 자료 | 위치 | 이유 |
|---|---|---|
| 요청 결과 | `results/runs/<run>/requests.jsonl` | 모든 분석의 1차 데이터 |
| 이벤트 | `results/runs/<run>/events.jsonl` | 상태 변경(요청 시점·명령 결과·관측 상태)과 생명주기 |
| 실행 메타데이터 | `run.json` | 버전, git 커밋과 dirty 여부, 시계 동기화 |
| OpenSSL 진단 | `diagnostics/` | 반복 요청과 분리된 OpenSSL 관점. 세션 비밀값은 제거(§4) |
| 점검 결과 | `checks/` | 사전 안전 점검, 결과 분류 점검 |
| 분석 결과 | `analysis/` | 요약(`summary.md`)과 파생 데이터. `labctl.py analyze`로 다시 만들 수 있지만 검토 편의를 위해 포함 |
| 실패·무효 사유 | `NOTE.md` | 실패한 실행도 지우지 않는다 |
| E0 요약 | `results/baseline/<시각>/summary.md`, `results.jsonl` 등 | Phase 2 규칙 그대로 |

## 2. 기본 제외 (`results/**/*.log`)

| 자료 | 크기 (실행당) | 제외 이유 | 재현 방법 |
|---|---|---|---|
| `raw/<client>.stdout.log` | 약 700 KB | `requests.jsonl` + 에이전트 이벤트와 **내용이 같다.** 6개 실행 전체에서 raw의 모든 줄이 두 JSONL에 그대로 있음을 확인했다(누락 0줄) | JSONL이 원본 줄을 그대로 담고 있다 |
| `raw/<client>.stderr.log` | 0 바이트 | 내용 없음 | — |
| `server-logs/*.log` (선별 외) | 약 170 KB | 용량. 같은 조건의 다른 실행과 내용이 겹친다 | 로컬에만 남는다. 다시 실행하면 같은 형식으로 생성된다 |
| `results/baseline/<시각>/*.log`, `results/pki/*.log` | — | Phase 1~2 규칙 (Phase 1 로그에 홈 디렉터리 경로가 남았던 이력) | `make baseline`, `make verify` |

제외된 파일은 작업 디렉터리에는 그대로 남아 있다. 삭제하지 않았다.

## 3. 선별 보존하는 원시 서버 로그

기준: **대표 성공 실행 1개**와, **원인 분석의 근거가 서버 로그에 있는 실패 실행**만 보존한다. `.gitignore`에 실행별로 예외를 명시한다.

| 실행 | 상태 | 보존 이유 |
|---|---|---|
| `20261213T155721-framework-check` | ✅ PASS (상태 오염 후 실행) | 대표 성공 실행. access/error log 대조 결과의 근거 |
| `20261213T160831-framework-check` | ✅ PASS (커밋 `9e121f6`, clean) | 커밋된 코드 기준 대표 성공 실행 (11 §7) |
| `20261213T163225-e1-bigbang` | Phase 3B E1 본 실행 1회차 | 전략별 대표 실행. 15 §3.3의 error log 인용 원본 |
| `20261213T163337-e1-clients-first` | Phase 3B E1′ 본 실행 1회차 | 전략별 대표 실행 |
| `20261213T163447-e2-dual-trust` | Phase 3B E2 본 실행 1회차 | 전략별 대표 실행 |
| `20261213T154824-framework-check` | ❌ FAIL | 첫 실패 실행. 결과 분류 점검 실패(`20`)와 서버 정지(P7) 구간을 서버 측 기록과 대조할 수 있는 근거 |
| `20261213T155133-framework-check` | ⚠️ 수집 경계 결함 | 수집되지 않은 요청의 `alert unknown ca` 1건이 error log에만 남아 있다. 결함 발견의 직접 근거 |

보존하지 않는 실행:

| 실행 | 이유 |
|---|---|
| `20261213T155524-framework-check` | 155721과 같은 조건의 성공 실행. 요약과 JSONL은 보존 |
| `20261213T155349-framework-check` | 실패 원인이 수집 단계(컨테이너 조회)에 있다. 서버 로그는 원인과 관계없다 |
| `20261213T155041-framework-check` | 사전 점검에서 중단되어 서버 로그가 없다 |

이후 실행(3B 포함)도 같은 기준을 따른다. 보존하려면 `.gitignore`에 예외 줄을 추가하고 이 표에 사유를 적는다.

## 4. 민감정보 점검 (2026-12-13, 첫 커밋 전)

| 점검 | 방법 | 결과 |
|---|---|---|
| 개인키 | `PRIVATE KEY` 문자열, `*.key`, `private/` | 결과 파일에는 없음. 문자열 일치는 모두 안전 점검 항목의 제목이다 |
| 비밀번호, 토큰, API 키, 인증 헤더, AWS 자격 증명 | 대소문자 무시 패턴 검색 | 일치 없음. `server_tokens off`(nginx 설정)와 `Extended master secret: no`(s_client 출력)만 일치했고 둘 다 비밀값이 아니다 |
| 환경변수 | 에이전트 `process_start` 이벤트, `run.json` | 실험 설정값(클라이언트 이름, 정책, 요청률 등)만 있다. 호스트 환경변수는 기록하지 않는다 |
| 개인 정보 | 홈 디렉터리 경로, 사용자 이름, 이메일 | 결과 파일, 문서, 코드 모두 일치 없음 |
| 네트워크 식별자 | access log | 내부 네트워크 IP(10.203.77.11~13)와 실험용 User-Agent만 있다 |
| **TLS 세션 비밀값** | s_client의 `SSL-Session` 블록 | **발견.** 성공한 핸드셰이크의 진단 9개 파일에 `Session-ID`, `Resumption PSK`, 세션 티켓 바이트가 있었다 |

### TLS 세션 비밀값 처리

- 값 자체는 이 실험 환경에서만 쓰인 일회성 세션 값이고 패킷 캡처도 없다. 하지만 비밀값이고 진단에도 필요 없으므로 **커밋 전에 제거했다.**
- `docker/client/tls-diag.sh`가 이후로는 출력할 때 해당 줄을 `[REDACTED]`로 바꾸고 `session_secrets_redacted=yes`를 남긴다.
- 기존 진단 파일 9개에 같은 식을 적용했다. 파일별로 바꾼 줄 수는 [`results/runs/REDACTION-LOG.md`](../results/runs/REDACTION-LOG.md)에 있다.
  인증서(PEM), 검증 코드, 받은 체인, 오프라인 verify 결과는 바꾸지 않았다. 분석은 이 줄들을 쓰지 않으며, 재분석 결과는 같다(155721: PASS 24/24, 5/5).
- 커밋 `fd1b412`의 기존 결과에는 세션 비밀값이 없다(같은 패턴으로 검색해 확인).

## 5. 커밋 시점과 실행 코드의 관계

- 커밋 `fd1b412` 이후, Phase 3A 커밋 전에 실행한 결과는 `run.json`에 `git.commit=fd1b412…`, `git.dirty=true`로 남아 있다. **나중에 만든 커밋 해시를 이 실행들에 소급해 적지 않는다.**
- 커밋 이후의 재검증 실행은 별도 디렉터리와 [11 §7](11-phase3a-results.md#7-커밋-이후-재검증)에 따로 기록한다.

## 6. Phase 3B 적용 (2026-12-13)

- 시험 실행 3회와 본 실행 9회 **모두** `requests.jsonl`, `events.jsonl`, `run.json`, `code.patch`, `diagnostics/`, `checks/`, `analysis/`를 보존한다.
- 원시 서버 로그는 전략별 대표 실행 1회(각 1회차, 결과를 보기 전에 정한 기준)만 보존한다. 나머지 8회의 서버 로그는 로컬에만 있다. 모든 실행의 대조 결과(access/error log ↔ 요청)는 `analysis/`에 남아 있다.
- `raw/*.log`는 이전과 같이 제외한다(JSONL과 내용 동일).
- 새 진단 파일의 세션 비밀값은 `tls-diag`가 기록 시점에 제거했다. 커밋 전 검색으로 남은 값이 없음을 확인했다.
- `results/phase3b/`: 비교표(`comparison.md/json`)와 호스트 `openssl verify` 행렬 출력을 보존한다.
