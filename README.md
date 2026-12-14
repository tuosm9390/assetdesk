# AssetDesk — 사내 IT 헬프데스크(ITSM) & 자산 관리(ITAM)

사내 임직원의 IT 장애·요청 처리(ITSM)와 하드웨어·SaaS 라이선스 자산 생애주기 관리(ITAM)를 하나로 통합한 풀스택 포트폴리오 프로젝트입니다.

## 기술 스택
- **Frontend**: React 19 (Vite + TypeScript), React Router, TanStack Query, Tailwind CSS v4, Lucide Icons
- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2.0 (Async), Alembic, Pydantic v2, Argon2 + PyJWT
- **Database**: PostgreSQL 16 (테스트 환경: `aiosqlite` 인메모리 지원)
- **Infra**: Docker Compose (로컬) / Vercel + Render·Railway + Neon·Supabase + R2 (배포)

## 빠른 시작 (Docker Compose)
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend Swagger Docs: `http://localhost:8000/docs`

## 데모 계정 (비밀번호: `demo1234!`)
로그인 화면에서 버튼 클릭 한 번으로 역할별 체험이 가능합니다.
- **일반 임직원**: `employee@assetdesk.demo` (김민수 · 프로덕트개발팀)
- **IT 담당자**: `agent@assetdesk.demo` (이지현 · IT운영팀)
- **관리자**: `admin@assetdesk.demo` (박서준 · IT운영팀)

## 구현 현황
- **Phase 0**: 모노레포(Docker Compose), PostgreSQL 16 전체 스키마(Alembic), JWT Access/Refresh 회전, RBAC, 3역할 데모 로그인 & 초기화
- **Phase 1 (ITAM)**:
  - 하드웨어 자산 생애주기(입고·지급·회수·수리·분실·폐기), `SELECT ... FOR UPDATE` + Partial Unique Index 동시성 제어
  - SaaS 라이선스 시트 풀 관리(점유율·월간 추정 비용·30일 이내 갱신 임박·시트 초과 발급 차단)
  - 자산/라이선스 회수 시 퇴사 오프보딩 체크리스트 자동 완료 연동, 인쇄용 QR 자산 스티커 라벨, UTF-8 BOM CSV 내보내기
- **Phase 2 · 3 (ITSM · SLA · 온보딩 자동화)**:
  - 티켓 리스트/칸반 보드(드래그앤드롭 상태 전이), 내 보유 자산 자동 연동, 공개 댓글 vs 담당자 전용 내부 메모 완전 격리
  - KST 영업시간(월~금 09:00~18:00, 공휴일 제외) SLA 계산 엔진, `WAITING_FOR_USER` 일시정지 및 요청자 회신 시 자동 재개
  - 입·퇴사(온보딩/오프보딩) 체크리스트 자동 생성(보유 하드웨어·SaaS 자동 수집) 및 미완료 시 해결 차단 가드, 첨부파일(Storage 추상화), CSAT 만족도 평가, 관리자 SLA·공휴일 설정
- **Phase 4 (지식베이스 · 운영 대시보드 · SSE 실시간 알림 · 감사 로그)**:
  - 지식베이스(KB) CRUD·검색·도움됨 투표 및 티켓 등록 모달 내 실시간 FAQ 추천(Ticket Deflection)
  - Recharts 기반 IT 운영 대시보드(SLA 준수율·자산 가동률·월간 SaaS 비용·카테고리/자산 차트·30일 이내 만료 임박 경고)
  - FastAPI SSE(`EventSource`) 실시간 알림 벨 + 선택적 Slack Incoming Webhook, 관리자 감사 로그(Before/After JSON Diff 뷰)

## 단계별 학습 가이드 (`docs/study/`)
- [Phase 0 · 1 학습 가이드](docs/study/phase0_1_foundation_itam.md) — 아키텍처, JWT+RBAC, SQLAlchemy Async, 동시성 제어(`FOR UPDATE` + Partial Unique Index)
- [Phase 2 · 3 학습 가이드](docs/study/phase2_3_itsm_sla.md) — KST 영업시간 SLA 엔진, 티켓 상태 머신, 오프보딩 자동화, Identity Map 트러블슈팅
- [Phase 4 학습 가이드](docs/study/phase4_kb_dashboard_sse_audit.md) — SSE vs WebSocket, Slack 내결함성, KB 추천, 운영 KPI, JSON Diff

## 로컬 테스트 및 빌드
```bash
# Backend
cd backend && uv sync --dev && uv run pytest -v && uv run ruff check .

# Frontend
cd frontend && npm install && npm run build
```
