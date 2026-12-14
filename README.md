# AssetDesk — 사내 IT 헬프데스크(ITSM) & 자산 관리(ITAM) 통합 플랫폼

> 사내 임직원의 IT 장애·요청 처리(**ITSM**)와 하드웨어·SaaS 라이선스 생애주기 관리(**ITAM**)를 하나의 워크플로우로 통합한 풀스택 포트폴리오 프로젝트입니다.

---

## 프로젝트 기획 배경
실제 사내 IT 운영 환경에서는 **헬프데스크 문의(메신저/이메일)**와 **자산 대장(엑셀/시트)**이 분리되어 다음과 같은 문제가 반복됩니다.
- 장애 접수 시 해당 직원이 보유한 장비 스펙·보증 기간·과거 수리 이력을 일일이 수동 조회해야 함
- 퇴사자 오프보딩 시 지급된 노트북과 유료 SaaS 시트 회수가 누락되어 보안 리스크와 구독 비용 낭비 발생
- 우선순위별 SLA 기준이 모호하고, 사용자 회신 대기 시간까지 처리 시간으로 잡혀 성과 측정이 왜곡됨

**AssetDesk**는 **티켓 ↔ 하드웨어 ↔ SaaS 라이선스 ↔ 임직원** 도메인을 단일 PostgreSQL 스키마로 통합하고, 실무 IT 운영 자동화와 풀스택 엔지니어링 완성도를 함께 구현했습니다.

---

## 시스템 아키텍처

```mermaid
flowchart TB
    USER["브라우저 (임직원 / IT 담당자 / 관리자)"]
    subgraph FRONT["Frontend (React 19 + Vite + TypeScript)"]
        SPA["SPA (React.lazy Code Splitting + TanStack Query + Recharts)"]
        PROXY["Same-Origin Proxy (Vite Proxy / Vercel Rewrites /api/*)"]
    end
    subgraph BACK["Backend (FastAPI + SQLAlchemy 2.0 Async)"]
        API["REST API (/api/v1) + RBAC Guards"]
        SSE["SSE Event Stream (/notifications/stream)"]
        SVC["Domain Services (SLA Engine / Onboarding / Asset Lock / Audit)"]
        STORAGE["StorageProvider Protocol (LocalDisk / S3·R2)"]
    end
    PG[("PostgreSQL 16 + Alembic")]
    R2["Cloudflare R2 / S3"]
    SLACK["Slack Incoming Webhook (선택)"]

    USER --> SPA --> PROXY --> API
    PROXY --> SSE
    API --> SVC --> PG
    SVC --> SSE
    SVC -.-> SLACK
    SVC --> STORAGE --> R2
```

---

## 핵심 엔지니어링 하이라이트

| 영역 | 구현 내용 | 기술적 포인트 |
| :--- | :--- | :--- |
| **인증 · RBAC 보안** | JWT Access(메모리) + Refresh(`HttpOnly` 쿠키 + DB SHA-256 해시 + Rotation), `Single-Flight` 토큰 갱신 | XSS/CSRF 균형 방어, `Depends(require_roles)` + 리소스 소유권 스코핑, 담당자 전용 내부 메모(`is_internal`) 네트워크 레벨 완전 격리 |
| **동시성 제어 (ITAM)** | 하드웨어 지급 및 SaaS 라이선스 시트 할당 트랜잭션 | `SELECT ... FOR UPDATE` 비관적 행 잠금 + PostgreSQL Partial Unique Index(`WHERE returned_at IS NULL`) 이중 방어 (`asyncio.gather` 동시 충돌 `[200, 409]` 검증) |
| **영업시간 SLA 엔진** | KST 월~금 `09:00~18:00` 및 공휴일 테이블 제외 마감 계산 | UTC 저장 / `zoneinfo(Asia/Seoul)` 연산, `WAITING_FOR_USER` 일시정지 및 요청자 회신 시 자동 재개·연장 |
| **양방향 오프보딩 자동화** | 퇴사 티켓 생성 시 보유 하드웨어·SaaS 자동 체크리스트화 | 자산/라이선스 회수 API 실행 시 연결된 체크리스트 자동 완료, 미완료 시 `RESOLVED` 차단 가드(`400 INCOMPLETE_CHECKLIST`) |
| **실시간 알림 & 내결함성** | FastAPI `StreamingResponse` SSE 브로커 + 선택적 Slack Webhook | 25초 Heartbeat, `Queue(maxsize=50)` 백프레셔 방어, Slack 3초 타임아웃 예외 격리 |
| **성능 & CI/CD** | `React.lazy` 라우트 분리 + Vite `manualChunks`, GitHub Actions CI | 초기 번들 분리, 실제 PostgreSQL 16 서비스 컨테이너에서 `alembic upgrade/downgrade` 왕복 검증 + 22개 자동화 테스트 |

---

## 기술 스택
- **Frontend**: React 19, TypeScript, Vite 6, React Router 7, TanStack Query 5, Tailwind CSS v4, Recharts, Lucide Icons, `qrcode.react`
- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2.0 (Async), Alembic, Pydantic v2, PyJWT, `pwdlib[argon2]`, `httpx`, `boto3`
- **Database & Storage**: PostgreSQL 16 (테스트: `aiosqlite`), Local Disk / Cloudflare R2 (S3 호환)
- **DevOps & Quality**: Docker Compose, GitHub Actions CI, Ruff, Pytest Async, Render Blueprint, Vercel Rewrites

---

## 빠른 시작

### 1. Docker Compose로 한 번에 실행 (권장)
```bash
cp .env.example .env
docker compose up --build
```
- **Frontend**: `http://localhost:5173`
- **Backend OpenAPI (Swagger)**: `http://localhost:8000/docs`

### 2. 데모 계정 원클릭 체험 (비밀번호: `demo1234!`)
로그인 화면과 좌측 하단 사이드바에서 버튼 클릭 한 번으로 역할을 전환해 모든 권한 화면을 체험할 수 있습니다.

| 역할 | 계정 | 담당자명 | 주요 체험 기능 |
| :--- | :--- | :--- | :--- |
| **일반 임직원 (`EMPLOYEE`)** | `employee@assetdesk.demo` | 김민수 (프로덕트개발팀) | 내 보유 장비·SaaS 확인, 장비 연동 티켓 등록(실시간 FAQ 추천), CSAT 만족도 평가 |
| **IT 담당자 (`AGENT`)** | `agent@assetdesk.demo` | 이지현 (IT운영팀) | 운영 대시보드 차트, 칸반 보드 드래그 상태 이동, 내부 메모, 하드웨어 지급·회수, QR 라벨, CSV 대장, SaaS 시트 관리 |
| **관리자 (`ADMIN`)** | `admin@assetdesk.demo` | 박서준 (IT운영팀) | 자산 폐기 승인, 우선순위별 SLA·공휴일 설정, 감사 로그(Before/After JSON Diff), 원클릭 데모 데이터 초기화 |

### 3. 로컬 테스트 및 빌드
```bash
# Backend (Ruff 린트 + 22개 비동기 단위/통합/동시성 테스트)
cd backend && uv sync --dev && uv run ruff check . && uv run pytest -v

# Frontend (TypeScript 엄격 검사 + Vite Code Splitting 프로덕션 빌드)
cd frontend && npm ci && npm run build
```

---

## 상세 문서 및 단계별 학습 가이드
- **클라우드 무료 배포 가이드**: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- **단계별 핵심 기술 학습 가이드 (`docs/study/`)**:
  - [Phase 0 · 1 학습 가이드](docs/study/phase0_1_foundation_itam.md) — 아키텍처, JWT+RBAC, SQLAlchemy Async, 동시성 제어(`FOR UPDATE` + Partial Unique Index)
  - [Phase 2 · 3 학습 가이드](docs/study/phase2_3_itsm_sla.md) — KST 영업시간 SLA 엔진, 티켓 상태 머신, 오프보딩 자동화, SQLAlchemy Identity Map 트러블슈팅
  - [Phase 4 학습 가이드](docs/study/phase4_kb_dashboard_sse_audit.md) — SSE vs WebSocket, Slack 내결함성, KB 추천(Ticket Deflection), 운영 KPI, JSON Diff
  - [Phase 5 학습 가이드](docs/study/phase5_ci_deploy_perf.md) — `asyncio.to_thread` 동기 SDK 래핑, Vite Code Splitting, PostgreSQL CI 마이그레이션 검증, 클라우드 배포 구조
