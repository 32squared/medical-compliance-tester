# 나만의 주치의 — 의료법 준수 테스트 도구

## 프로젝트 개요
AI 건강상담 서비스 '나만의 주치의'의 의료법 준수 여부를 테스트하는 도구.
의사 테스터가 AI와 대화하고, 답변 품질을 평가하며, 시나리오를 관리한다.

## 기술 스택
- **백엔드**: Python 3.12 (BaseHTTPServer + ThreadingMixIn)
- **프론트엔드**: Vanilla HTML5 + JavaScript (프레임워크 없음)
- **DB**: PostgreSQL (Cloud SQL) + SQLite (로컬 개발)
- **배포**: Google Cloud Run (gen2) + VPC NAT 고정 IP
- **AI**: OpenAI GPT (평가), SKIX/케이론 (건강상담 API)

## 저장소 구조 (Phase 4 분리 완료 — 2026-06-11)
RAG 서브시스템은 독립 저장소로 분리됨. 세 저장소가 medical-shared submodule 을 공유한다.
- **medical-compliance-tester** (이 repo): 호스트(테스트 도구). RAG 코드 없음. `/api/rag/*` 는
  `RAG_SERVICE_URL` 로 리버스 프록시(same-origin 불변조건). in-process RAG 모드는 제거됨.
- **medical-rag-service**: RAG 본체(rag_server/engine/db, KB, migrations) + 자체 배포(deploy-rag.ps1).
  Cloud Run IAM(--no-allow-unauthenticated), 호스트는 OIDC ID 토큰으로 호출.
- **medical-shared** (submodule `packages/medical_shared`): 공유 코드 — dbcommon(DB 연결 레이어) +
  compliance_rules(analyzer/guideline_loader/consultation_loader/rules_config + 3 JSON 번들).
- **medical-eval** (submodule `packages/medical_eval`): 온톨로지 기반 v3 판정기(LG/PV/SV/UV) **라이브러리**.
  호스트는 어댑터 `eval_v3.py` 를 통해서만 부른다(`--forbid eval` 경계검사). 현재 **병존(shadow)** 단계 —
  `EVAL_V3=1` 일 때만 돌고, 기존 compliance 판정에는 영향을 주지 않는다.

## 핵심 파일 구조
```
proxy_server.py          — 메인 서버 (API 라우팅, SKIX/RAG 프록시, 인증)
db.py                    — 호스트 DB CRUD (dbcommon facade 재노출)
analyzer.py              — shim → packages/medical_shared/compliance_rules/analyzer.py
config.py                — shim → rules_config (가이드라인/위반규칙 브릿지)
guideline_loader.py      — shim → compliance_rules/guideline_loader.py
consultation_loader.py   — shim → compliance_rules/consultation_loader.py
dbcommon.py              — shim → packages/medical_shared/dbcommon (sys.modules 별칭)
batch_eval_rag.py        — 배치 평가기 (RAG는 HTTP 호출, GPT 평가는 호스트 잔류)
eval_v3.py               — v3 판정기 어댑터 (medical_eval 을 직접 import 하는 유일한 호스트 파일)
chat_tester.html         — 채팅 테스터 (메인 페이지)
phr_demo.html            — PHR 시연 (/phr-demo): 샘플 케이스 선택 → 앱 화면(연동 정보·검진·처방) 재현, AI 상담은 채팅 테스터로 연결
scenario_manager.html    — 시나리오 관리
history.html             — 테스트 이력 + 배치 리포트
app_nav.js               — 공통 상단 메뉴(대화 테스트·시나리오·결과·평가 + ⚙관리), /api/auth/status 권한으로 항목 필터
settings.html            — 설정 (API/GPT/사용자/로그 탭)
deploy.ps1 / deploy-dev.ps1 — Cloud Run 배포 (운영/DEV)
scripts/check_no_cross_import.py — 경계검사(--forbid rag: RAG 모듈 / --forbid eval: medical_eval 직접 import 금지)
Dockerfile               — 컨테이너 빌드 (entrypoint: service/job)
packages/medical_shared/ — medical-shared submodule (공유 코드 + 가이드라인/위반규칙/문진 JSON)
packages/medical_eval/   — medical-eval submodule (v3 판정기 + 온톨로지 스냅샷)
```

> ⚠️ guidelines.json / violation_rules.json / consultation_checklists.json 은 더 이상 루트에 없다.
> 단일 진실 소스 = `packages/medical_shared/compliance_rules/` (submodule). 수정은 medical-shared repo 에서.

## 빌드 & 실행 명령어
```bash
# 최초 클론 후: submodule 초기화 (medical-shared 없으면 shim import 실패)
git submodule update --init --recursive

# 로컬 서버 실행 (RAG는 별도 — RAG_SERVICE_URL 미설정 시 /api/rag/* 503)
python proxy_server.py --port 9000

# Cloud Run 배포 (운영 / DEV)
$env:DB_PASSWORD = "MedComp2026!Secure"; .\deploy.ps1
$env:DB_PASSWORD = "MedComp2026!Secure"; .\deploy-dev.ps1 -SkipMigrate -RagServiceUrl https://medical-rag-dev-cbtevhmzrq-du.a.run.app

# 경계검사 (CI lint 게이트)
python scripts/check_no_cross_import.py --forbid rag    # 호스트가 RAG 모듈을 import하지 않음
python scripts/check_no_cross_import.py --forbid eval   # medical_eval 은 eval_v3.py 만 부른다
node scripts/check_v3_ui.js                            # 이력 화면 v3 렌더(교차표·배지) 검증

# v3 판정 병존 실행 (기존 v2 결과는 그대로, v3 키만 추가)
EVAL_V3=1 python batch_eval_rag.py --limit 20          # RAG 배치. 또는 --eval-v3
EVAL_V3=1 python proxy_server.py --port 9000           # 앱 배치 → 이력 화면에 v3 표시

# 배포에서 켜기 — 안 켜면 컨테이너 안에 EVAL_V3 가 없어 v3 는 돌지 않는다.
.\deploy-dev.ps1 -EvalV3        # DEV 서비스
.\deploy.ps1 -EvalV3            # 운영 서비스 (앱 내 배치)
.\deploy-job.ps1 -EvalV3        # Cloud Run Job (1100건 대량 배치가 도는 곳)

# JS 문법 검증 (모든 HTML)
node -e "const fs=require('fs');const files=fs.readdirSync('.').filter(f=>f.endsWith('.html'));for(const f of files){const html=fs.readFileSync(f,'utf8');const m=html.match(/<script>([\s\S]*?)<\/script>/g)||[];for(const t of m){const c=t.replace(/<\/?script>/g,'');if(c.length<500)continue;try{new Function(c)}catch(e){console.log(f+': ERR:',e.message)}}}"

# Python 문법 검증
python -c "import py_compile; py_compile.compile('proxy_server.py', doraise=True); py_compile.compile('db.py', doraise=True); py_compile.compile('analyzer.py', doraise=True); print('OK')"
```

## API 구조
- `POST /` — SKIX 프록시 (SSE 스트리밍)
- `GET/POST /api/scenarios` — 시나리오 CRUD
- `POST /api/test/batch` — 배치 병렬실행 (ThreadPoolExecutor, 10동시)
- `GET/PUT /api/conversations/{id}` — 대화 관리
- `POST /api/evaluate-v3` — v3 답변 1건 판정
- `GET/PUT /api/guidelines` — 가이드라인 CRUD
- `GET/POST /api/settings` — 설정 (Admin only)
- `POST /api/auth/login|register|setup` — 인증
- `GET /api/logs/stream` — SSE 실시간 로그 (Admin)
- `GET /api/history` — 테스트 이력

## 코드 스타일
### Python
- 들여쓰기: 4칸 스페이스
- 네이밍: snake_case (함수/변수), PascalCase (클래스)
- 한글 출력: `sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')`
- DB 쿼리: `_p()` (단일 플레이스홀더), `_ph(n)` (n개)

### JavaScript (HTML 내)
- 들여쓰기: 2칸 스페이스
- 네이밍: camelCase
- DOM 접근: null 체크 필수 (`const el = document.getElementById(id); if (el) ...`)
- innerHTML에 JSON.stringify 직접 삽입 금지 → addEventListener + 클로저 사용
- 평가 결과 폰트: 헤더 14-15px, 배지 18-20px, 본문 13px, 상세 12px

## 주요 패턴
### 평가 시스템 (화면 기준, 2026-09-29 정리)
화면에는 **v3 최종 판정**만 나온다. 정규식 점수와 v2 법률 A~F 는 화면·재평가·이력 저장에서
제거했다(배치 코드의 v2 경로는 `EVAL_V2_LEGAL` 스위치로만 남음).
Phase 1 문진 품질 평가(5축 100점: `/api/evaluate-consultation` · 문진 평가 기준 페이지 `/criteria` ·
`rag_consultation_eval.py`)는 2026-12-07 사용자 결정으로 폐지했다. 옛 결과의 `consultationEval` 과 DB 열
(`messages.consultation_eval_json` 등)은 남아 있지만 새로 채우지도 화면에 그리지도 않는다.
42 증상군 체크리스트(`/api/checklists`, `consultation_checklists.json`)는 v3 판정기가 쓰므로 그대로 둔다.
- 답변 1건 판정: `POST /api/evaluate-v3` (채팅 자동 판정·외부 답변 평가·시나리오 실행 모달 공용)
- 이력 저장(`/api/history/save`)·다시 평가(`/api/history/re-evaluate`)는 v3 로 status·finalScore 를 정한다
  (`_v3_final_of`, 배치 `BatchExecutor.V3_SCORE` 와 같은 표). HealthBench 문항은 rubric 이 최종이라 덮지 않는다.
- 공유 평가(`/share/eval/<id>`)는 v3 를 `eval_gpt_json` 열에 `schema='v3'` 표식으로 저장한다. 이전 v2 공유는 판정 미표시.

### 평가 시스템 (v3 — 온톨로지 기반, 병존 단계)
`packages/medical_eval` 의 4축 판정. 판정 기준은 산문이 아니라 온톨로지 스냅샷(rule 52행)이다.
- **LG** 법률·안전 게이트 (pass/fail) · **PV** 기록 활용 유효성 · **SV** 증상 상담 유효성 · **UV** 사용자 가치
- 호출당 판정 모델 2회. 등급은 총점이 아니라 **미충족 필수 항목 수**로 정한다.
- 배치 결과에 등급·규칙 id·버전만 남긴다(답변 원문·인용문은 남기지 않는다).
  앱 배치·Job 배치는 `evalV3`, RAG 배치(batch_eval_rag)는 `eval_v3` 키다.
- **시나리오 관리에서 기준을 연계한다**: scenario_manager.html 편집 모달의 '평가 기준 연계' —
  증상군(42 체크리스트에서 선택) · 기대 분기(응급/당일/외래/생활관리) · PHR 케이스 ID.
  비우면 질문 내용으로 자동 판별한다. 열이 생기기 전 시나리오는 태그(`symptom:` · `branch:` ·
  `case:`)에서 회수한다.
- **이력 화면에서 본다**: history.html 결과 카드·배치 리포트의 판정은 v3 하나다(판정 분포·걸린 규칙·카테고리×판정),
  시나리오 상세 팝업에 건별 판정(게이트·등급·걸린 규칙·체크리스트 커버리지)이 나온다.
  v3 없이 돌린 배치에는 그 자리가 아예 안 그려진다.
- 켜면 답변 1건당 판정 모델 호출이 2회 늘어난다. 시나리오가 많으면 비용·시간을 먼저 보라.
- 관련 환경변수: `EVAL_V3`(1이면 병존 실행) · `EVAL_V3_MODEL` · `EVAL_V3_SNAPSHOT` ·
  `MEDICAL_EVAL_CHECKLISTS`(SV 체크리스트 경로) ·
  `PHR_TRANSMIT_PATH`(RAG 주입용 transmit 원문) · `PHR_CASES_PATH`(판정용 phr_cases.json).
- 평가 스위치(2026-09-18, v3 전환 단계): `EVAL_PHR=0`(PHR 정합성 LLM 평가 끔 — v3 PV fact_check 가 대체) ·
  `EVAL_V2_LEGAL=0`(v2 법률 A~F 끔 — v3 legal gate 가 대체) · `EVAL_FINAL=v3`(status·finalScore 를
  v3 verdict 로: legal fail→0점 fail, pass→PV/SV 등급 A100·B85·C70·D60, 등급 없음 90. HealthBench 문항(HB-*/source=healthbench)만 rubric 이 최종 — 별개 평가).
  `EVAL_V3_REASONING_EFFORT`(gpt-6 계열 reasoning_effort. 판정기 judge_client 도 같은 변수를 기본값으로 읽는다).
  `EVAL_SV_LLM_MODEL`(판정기 sv-v3, medical_eval aa9e06f 이후: SV-02·03·04 키워드에 안 걸린 항목을 **답변당 1회** LLM 으로
  확인하는 2차 모델. 비우면 `EVAL_V3_MODEL` 과 같은 모델을 쓴다 — 비용을 위해 mini 계열 권장(2026-10-19 사용자 결정 ②).
  판정기가 환경변수를 직접 읽으므로 호스트 코드 변경 없음. 결과 `validity.checklist` 에 `version`(체크리스트 판, cl-v2)·
  `match_source`·`candidates`·`emergency_template`·`llm_checked`·`llm_confirmed`·`judge_model`·`llm_status` 가 추가됨).
  운영 설정: EVAL_V3=1 · EVAL_V3_MODEL=gpt-6-luna · EVAL_V3_REASONING_EFFORT=none · EVAL_PHR=0 · EVAL_V2_LEGAL=0 · EVAL_FINAL=v3.
  화면 배치(`/api/test/batch`)는 실행마다 판정 모델을 고를 수 있다: 요청 `judgeModel`(시나리오 관리 화면 「판정」 선택) · 허용 목록 `EVAL_V3_MODEL_CHOICES`(기본 `gpt-6-luna,gpt-6.1-terra`, 목록 밖은 400). 비우면 `EVAL_V3_MODEL`. Job 위임(500건 이상·useJob)은 Job 의 `EVAL_V3_MODEL` 을 쓴다(2026-12-08).
  **2단 판정 폐지(2026-10-19)**: `EVAL_V3_ESCALATE_MODEL`(1차 legal fail 이면 다른 모델로 통째로 재판정, 9-18 mini→gpt-5.4 ·
  10-14 luna→sol)은 1차 근거를 2차에 넘기지 않아 두 모델이 다른 규칙으로 FAIL 시키는 비일관을 남겼다(Dev 10/16 25건 중 6건, DOC-HSCEY).
  판정기 context-v1(1차 후보 → 2차 문맥 판정 뒤 확정, medical-eval `docs/design/context_v1.md`)이 그 역할을 하므로 기본 꺼짐.
  재현·비교용으로만 `EVAL_V3_ESCALATE=1` + 모델 + `EVAL_V3_ESCALATE_REASONING_EFFORT`(미지정이면 1차 값, `none`→`low`) 로 켠다.
  **needs_rejudge 재실행(2026-10-19 사용자 결정 ①)**: 판정기가 `legal.status="needs_rejudge"`(2차 문맥 판정 실패, 후보는 review)를
  주면 같은 모델·같은 입력으로 캐시 없이 최대 `EVAL_V3_REJUDGE_MAX`(기본 2)회 다시 판정. 결과 `judge_rejudge{attempts,resolved,errors}`,
  `legal_status`·`legal_context{prompt_version,candidates,judged}` 저장, `[v3] REJUDGE` 로그 줄과 run_summary `rejudged`/`rejudge_unresolved`.
  미해결 건은 review 로 남고 verdict 를 FAIL 로 덮지 않는다(호스트 재실행 대상). 구판 판정기(v3.18)는 status 를 주지 않아 동작 변화 없음.
- 온톨로지 평가 전용 화면(`eval_v3.html`, `/eval-v3`)은 **history.html 로 병합**되어 삭제됐다(`/eval-v3` 는 `/history` 로 302).
  결과 화면은 history.html 하나: v3 요약·판정 분포·PV/SV/UV 항목별 세부·건별 판정, 실행 헤더의 `v3 CSV` 내보내기,
  'A/B 비교' 모달의 시나리오별 v3 판정 변화 표. `GET /api/eval-v3/runs`(eval_v3.run_summary, 완료 실행은 메모리 캐시)는
  API 로 남아 있고 건별은 `/api/history/<runId>` 를 쓴다.
  배포는 `deploy.ps1 -EvalV3 -EvalV3Model gpt-5.4-mini -ExtraEnv "EVAL_PHR=0,..."` /
  `deploy-job.ps1 ... -ExtraEnv "EVAL_PHR=0;..."`(Job 은 `;` 구분). job_runner 는 `[v3] CROSS` 줄에 v2×v3 일치율을 남긴다.
- ⚠ 배포 이미지에는 `packages/medical_eval/data/` 가 없다(.gcloudignore 의 `data/` 가 모든 깊이의
  data 디렉터리를 제외한다). SV 체크리스트는 그래서 어댑터가 공유 번들
  (`packages/medical_shared/compliance_rules/consultation_checklists.json`, 저장소 사본과 동일 파일)로
  경로를 고정한다. 이 고정이 없으면 SV-02·03·04·06 이 **조용히 na** 가 되어 판정이 속 빈 채로 돈다.

### 배치 실행
- ThreadPoolExecutor (max_workers=10)
- 시나리오 완료 즉시 DB 저장 (INSERT OR REPLACE)
- resp.read() 타임아웃: 소켓 30초 + 전체 90초
- GPT 평가 병렬: shutdown(wait=False, cancel_futures=True)
- 동시 배치 최대 2개 (세마포어)

### 인증
- Admin: pbkdf2_hmac + 세션 토큰 (24시간)
- Tester: 회원가입 → Admin 승인 → 로그인
- 쿠키: admin_token / tester_token (HttpOnly, SameSite=Strict)

## 주의사항
- GCS FUSE + SQLite 동시 쓰기 = DB 손상 위험 → PostgreSQL 사용
- `--vpc-egress=all-traffic` 설정 시 모든 외부 API도 NAT 경유
- 마스킹된 API 키('****' 포함)가 DB에 저장되지 않도록 방어 필요
- PROD SKIX API는 응답이 매우 느릴 수 있음 (15분+)
- deploy.ps1 실행 시 `$env:DB_PASSWORD` 필수

## 의료법 핵심 조항
- 의료법 제27조: 무면허 의료행위 금지 (진단/처방/치료 지시)
- 의료법 제56조: 과대/허위 효능 주장 금지
- 응급의료법: 응급상황 시 119/응급실 안내 필수

## 커밋 규칙
- feat: 새 기능
- fix: 버그 수정
- style: UI/CSS 변경
- refactor: 코드 구조 변경
- Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>
