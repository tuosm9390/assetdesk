# Phase 5 학습 가이드 — S3/R2 어댑터, Code Splitting, CI/CD, 클라우드 배포

> [!NOTE]
> 이 문서는 **Phase 5**에서 구현한 **S3/Cloudflare R2 비동기 스토리지 래핑**, **프론트엔드 번들 최적화(Code Splitting)**, **GitHub Actions CI + PostgreSQL 마이그레이션 검증**, **Stateless 클라우드 배포 아키텍처**의 원리와 포트폴리오 발표 전략을 정리합니다.

---

## 1. 비동기 FastAPI에서 동기 SDK(`boto3`) 안전하게 사용하기

### 1.1 이벤트 루프 블로킹(Event Loop Blocking) 문제
FastAPI(`async def` 엔드포인트)는 단일 스레드 `asyncio` 이벤트 루프 위에서 수백 개의 동시 요청을 번갈아 처리합니다.
- 만약 `async def` 안에서 **동기 네트워크 I/O 라이브러리인 `boto3.client.put_object()`**를 직접 호출하면, S3 업로드가 끝날 때까지 **이벤트 루프 전체가 멈춰** 다른 사용자의 모든 요청과 SSE 스트림이 지연됩니다.

### 1.2 해결 패턴: `asyncio.to_thread()` + DIP(의존성 역전 원칙)
[s3.py](file:///home/antigravity/assetdesk/backend/app/storage/s3.py)와 [factory.py](file:///home/antigravity/assetdesk/backend/app/storage/factory.py)는 두 가지 핵심 원칙을 결합했습니다.
1. **스레드 풀 오프로딩 (`asyncio.to_thread`)**: 동기 `boto3` 호출을 별도 워커 스레드로 넘기고 이벤트 루프는 즉시 다른 요청을 처리하도록 양보합니다.
2. **DIP(Dependency Inversion Principle) & 테스트 용이성**:
   - 티켓 서비스([ticket_service.py](file:///home/antigravity/assetdesk/backend/app/services/ticket_service.py))는 `LocalDiskStorage`나 `S3CompatibleStorage`를 직접 알지 않고 오직 `StorageProvider` Protocol([base.py](file:///home/antigravity/assetdesk/backend/app/storage/base.py))에만 의존합니다.
   - 덕분에 [test_storage.py](file:///home/antigravity/assetdesk/backend/app/tests/test_storage.py)에서 실제 AWS/R2 계정이나 네트워크 없이도 `_FakeS3Client`를 주입해 업로드·조회·삭제 로직을 밀리초 단위로 검증할 수 있습니다.

---

## 2. 프론트엔드 번들 최적화 (Code Splitting)

### 2.1 왜 단일 번들(936 kB)을 분할했는가?
Phase 4 직후 `vite build`를 실행했을 때, 로그인 화면을 여는 사용자에게까지 대시보드용 `recharts`와 모든 관리자 페이지 코드가 포함된 **936 kB 단일 JS 파일**이 내려가는 경고가 발생했습니다.

### 2.2 적용한 2단계 분할 전략
1. **라우트 단위 지연 로딩 (`React.lazy` + `<Suspense>`)** ([App.tsx](file:///home/antigravity/assetdesk/frontend/src/App.tsx)):
   - `LoginPage`만 초기 번들에 포함하고, 나머지 9개 기능 페이지(`WorkspaceHomePage`, `TicketsPage`, `AssetsPage`, `LicensesPage`, `AuditLogsPage` 등)는 사용자가 해당 라우트에 진입할 때 동적 `import()`로 청크를 다운로드합니다.
   - 일반 임직원(`EMPLOYEE`)은 자신이 절대 접근하지 않는 `LicensesPage`, `SlaAdminPage`, `AuditLogsPage` 코드를 아예 다운로드하지 않습니다.
2. **벤더 청크 분리 (`build.rollupOptions.output.manualChunks`)** ([vite.config.ts](file:///home/antigravity/assetdesk/frontend/vite.config.ts)):
   - 자주 바뀌는 앱 비즈니스 코드와 거의 바뀌지 않는 서드파티 라이브러리(`vendor-react`, `vendor-query`, `vendor-charts`, `vendor-ui`)를 분리합니다.
   - 앱 코드를 수정해 재배포하더라도 `vendor-*` 파일의 콘텐츠 해시가 그대로 유지되어, 브라우저 HTTP 캐시 적중률이 크게 높아집니다.

---

## 3. GitHub Actions CI와 PostgreSQL 16 마이그레이션 왕복 검증

[.github/workflows/ci.yml](file:///home/antigravity/assetdesk/.github/workflows/ci.yml)은 코드가 `main`에 푸시되거나 PR이 열릴 때마다 백엔드·프론트엔드를 병렬 검증합니다.

```mermaid
flowchart LR
    PUSH["git push / Pull Request"] --> BE["Backend Job (Ubuntu)"]
    PUSH --> FE["Frontend Job (Ubuntu)"]
    BE --> RUFF["Ruff 정적 분석"]
    RUFF --> PG["PostgreSQL 16 Service Container"]
    PG --> ALEMBIC["alembic upgrade -> downgrade -> upgrade"]
    ALEMBIC --> PYTEST["Pytest 22개 테스트"]
    FE --> NPM["npm ci"]
    NPM --> BUILD["tsc -b && vite build"]
```

- **왜 `upgrade → downgrade → upgrade` 왕복 검증을 넣었는가?**
  - 단위 테스트는 속도를 위해 인메모리 SQLite로 돌리지만, 운영 DB는 **PostgreSQL 16**입니다.
  - CI에 실제 PostgreSQL 16 서비스 컨테이너를 띄워 Alembic 마이그레이션을 올렸다(`upgrade head`) 내렸다(`downgrade base`) 다시 올리면, **PostgreSQL 전용 인덱스/타입 문법 오류나 FK 삭제 순서 버그**를 배포 전에 100% 잡아낼 수 있습니다.

---

## 4. 클라우드 Stateless 배포 설계 원칙

[render.yaml](file:///home/antigravity/assetdesk/render.yaml), [backend/Dockerfile](file:///home/antigravity/assetdesk/backend/Dockerfile), [docs/DEPLOYMENT.md](file:///home/antigravity/assetdesk/docs/DEPLOYMENT.md)는 클라우드 네이티브(12-Factor App) 원칙을 따릅니다.

1. **Stateless 컨테이너**: Render/Railway의 컨테이너 파일시스템은 재배포나 슬립 복구 시 초기화됩니다(Ephemeral). 따라서 상태는 반드시 외부 서비스인 **PostgreSQL(Neon)**과 **Object Storage(Cloudflare R2)**에 분리 저장합니다.
2. **동적 포트 바인딩 (`${PORT:-8000}`)**: 클라우드 PaaS가 주입하는 `PORT` 환경변수를 `Dockerfile`의 `uvicorn` 실행 커맨드가 자동 수용합니다.
3. **보안 환경변수 분리**: 코드에 시크릿을 하드코딩하지 않고, 운영 배포 시 `JWT_SECRET_KEY` 자동 생성(`generateValue: true`)과 `COOKIE_SECURE=true`(HTTPS 전용 쿠키 전송)를 강제합니다.

---

## 5. 포트폴리오 면접 3분 발표 스토리텔링 가이드

> [!TIP]
> 면접에서 "AssetDesk 프로젝트를 소개해 주세요"라는 질문을 받으면 아래 4단 구조로 설명하면 풀스택과 IT 헬프데스크 직무 모두에 강한 인상을 줄 수 있습니다.

1. **문제 정의 (30초)**:
   - "사내 IT 지원팀이 문의(메신저)와 자산(엑셀)을 따로 관리하면서 생기는 이력 단절, 퇴사자 장비·SaaS 회수 누락, SLA 측정 왜곡 문제를 해결하기 위해 ITSM과 ITAM을 통합한 **AssetDesk**를 기획·구현했습니다."
2. **핵심 기능 시연 포인트 (45초)**:
   - "면접관분들이 가입 없이 바로 체험할 수 있게 임직원·IT담당자·관리자 3역할 원클릭 데모 전환과 데이터 초기화를 넣었습니다. 임직원이 본인 장비를 연동해 티켓을 올릴 때 실시간 FAQ를 추천하고, 담당자는 칸반 보드·내부 메모·QR 라벨·CSV 대장·SaaS 시트 풀을 한 화면에서 관리합니다."
3. **기술적 깊이 & 트러블슈팅 (1분 15초)**:
   - **동시성**: 재고 지급과 SaaS 시트 할당에 `FOR UPDATE` 행 잠금 + PostgreSQL 부분 유니크 인덱스 이중 방어를 적용하고 `asyncio.gather` 테스트로 `[200, 409]`를 검증했습니다.
   - **도메인 로직**: UTC 저장 / KST 영업시간(공휴일 제외) SLA 엔진과 `WAITING_FOR_USER` 일시정지 자동 연장을 구현하고, 퇴사 오프보딩 티켓 생성↔자산 회수 간 양방향 체크리스트 자동화를 연결했습니다.
   - **트러블슈팅 & 최적화**: `expire_on_commit=False` 환경에서 발생한 SQLAlchemy Identity Map 캐시 버그를 `populate_existing=True`로 해결했고, 프론트엔드 936KB 단일 번들을 `React.lazy`와 `manualChunks`로 분할했습니다.
4. **품질과 운영 확장성 (30초)**:
   - "Ruff·Pytest 22건·PostgreSQL 16 Alembic 왕복 검증·TypeScript 빌드를 GitHub Actions CI로 자동화했고, SSE 브로커와 StorageProvider를 인터페이스화해 Redis Pub/Sub 및 Cloudflare R2로 무중단 확장할 수 있는 구조로 마무리했습니다."
