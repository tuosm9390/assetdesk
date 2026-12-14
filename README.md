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

## 로컬 테스트 및 빌드
```bash
# Backend
cd backend && uv sync --dev && uv run pytest -v && uv run ruff check .

# Frontend
cd frontend && npm install && npm run build
```
