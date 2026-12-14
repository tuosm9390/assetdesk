# AssetDesk 핵심 기술 & 아키텍처 학습 가이드 (Phase 0 ~ Phase 1)

> [!NOTE]
> 이 문서는 지금까지 구현한 **Phase 0(기반·인증·RBAC)**과 **Phase 1(ITAM 하드웨어·SaaS 라이선스 관리)** 코드를 완전히 이해하고, 포트폴리오 면접에서 설계 의도를 자신 있게 설명할 수 있도록 정리한 기술 레퍼런스입니다.

---

## 1. 전체 아키텍처와 프록시·컨테이너 구조

### 1.1 SPA + REST API 분리 구조와 Same-Origin 프록시
AssetDesk는 프론트엔드(React Vite SPA)와 백엔드(FastAPI)를 분리하되, 브라우저와 백엔드 사이에 **리버스 프록시**를 두는 구조입니다.

```mermaid
flowchart LR
    BROWSER["브라우저 (React SPA)"] -->|"/api/v1/* 요청 (동일 오리진)"| PROXY["개발: Vite Proxy / 배포: Vercel Rewrites"]
    PROXY -->|"내부 전달"| API["FastAPI 서버 (:8000)"]
    API -->|"asyncpg"| DB[("PostgreSQL 16")]
```

- **왜 이렇게 구성했는가?**
  - 프론트엔드(`localhost:5173` 또는 `*.vercel.app`)에서 백엔드(`localhost:8000` 또는 `*.onrender.com`)로 직접 요청하면 **Cross-Origin(다른 출처)**이 되어 **CORS Preflight(`OPTIONS`)**와 **서드파티 쿠키 차단(Safari/모바일의 `SameSite=None` 제한)** 문제가 발생합니다.
  - 개발 시 [vite.config.ts](file:///home/antigravity/assetdesk/frontend/vite.config.ts), 배포 시 [vercel.json](file:///home/antigravity/assetdesk/frontend/vercel.json)에서 `/api/*` 경로를 백엔드로 프록시하면, 브라우저는 **동일 오리진(Same-Origin)**으로 인식하여 `HttpOnly` Refresh 쿠키를 안전하게 주고받을 수 있습니다.

### 1.2 Docker Compose 핵심 개념
[docker-compose.yml](file:///home/antigravity/assetdesk/docker-compose.yml)에는 실무에서 자주 쓰이는 3가지 패턴이 들어가 있습니다.
1. **`healthcheck` + `depends_on: condition: service_healthy`**: DB 컨테이너가 단순히 "켜진" 시점이 아니라 `pg_isready`로 실제 쿼리를 받을 준비가 된 뒤에 백엔드를 시작해 기동 실패를 방지합니다.
2. **Named Volume (`postgres_data`, `backend_uploads`)**: 컨테이너를 재시작하거나 재생성해도 DB 데이터와 업로드 파일이 사라지지 않도록 영속화합니다.
3. **기동 시 자동 마이그레이션 (`alembic upgrade head && uvicorn ...`)**: 백엔드 컨테이너가 올라갈 때 최신 DB 스키마를 자동 반영합니다.

---

## 2. 인증(Authentication)과 인가(Authorization / RBAC)

### 2.1 왜 Access Token + Refresh Token 이중 구조를 쓰는가?
- **Access Token (JWT, 유효기간 30분)**: 프론트엔드 **JS 메모리 변수**([api.ts](file:///home/antigravity/assetdesk/frontend/src/lib/api.ts))에만 보관합니다. `localStorage`에 저장하지 않으므로 XSS 공격으로 영구 탈취될 위험을 줄입니다. 대신 새로고침하면 메모리에서 사라집니다.
- **Refresh Token (랜덤 48바이트, 유효기간 7일)**: 백엔드가 **`HttpOnly` 쿠키**(`path="/api/v1/auth"`)로 내려주고, DB의 `refresh_tokens` 테이블에는 **SHA-256 해시값**만 저장합니다([security.py](file:///home/antigravity/assetdesk/backend/app/core/security.py)).
  - **왜 해시해서 DB에 저장하는가?** 만약 DB가 유출되더라도 해시값만으로는 원본 리프레시 토큰을 복원해 악용할 수 없기 때문입니다.
  - **새로고침 시 세션 복구**: 페이지가 로드되면 [AuthContext.tsx](file:///home/antigravity/assetdesk/frontend/src/features/auth/AuthContext.tsx)가 `/api/v1/auth/refresh`를 호출하고, 브라우저가 자동으로 실어 보낸 `HttpOnly` 쿠키로 새 Access Token을 발급받습니다.

### 2.2 Refresh Token Rotation(회전)과 Single-Flight 패턴

```mermaid
sequenceDiagram
    participant UI as React (apiFetch)
    participant API as FastAPI (/api/v1)
    participant DB as PostgreSQL (refresh_tokens)

    UI->>API: GET /assets (만료된 Access Token)
    API-->>UI: 401 Unauthorized
    UI->>API: POST /auth/refresh (HttpOnly Cookie)
    API->>DB: 기존 Refresh Token 해시 조회 및 검증
    API->>DB: 기존 토큰 revoked=true 처리 + 새 토큰 저장 (Rotation)
    API-->>UI: 새 Access Token + 새 Refresh Cookie
    UI->>API: GET /assets (새 Access Token으로 자동 재시도)
    API-->>UI: 200 OK
```

- **Refresh Token Rotation**: 한 번 사용한 Refresh Token은 즉시 `revoked=True`로 무효화하고 새 토큰을 발급합니다([auth.py](file:///home/antigravity/assetdesk/backend/app/api/v1/auth.py)). 탈취된 이전 토큰의 재사용을 차단하는 표준 보안 기법입니다.
- **Single-Flight (`refreshPromise` 공유)**: 대시보드 로딩 시 API 3개가 동시에 `401`을 만나면, refresh 요청을 3번 보내지 않도록 진행 중인 `refreshPromise` 하나를 공유해 재사용합니다([api.ts](file:///home/antigravity/assetdesk/frontend/src/lib/api.ts)). 그렇지 않으면 첫 번째 요청이 토큰을 회전시켜 두·세 번째 요청이 실패하는 경합(Race Condition)이 발생합니다.

### 2.3 비밀번호 해싱: Argon2 (`pwdlib`)
- 일반 해시(SHA-256)는 속도가 너무 빨라 무차별 대입(Brute-force)에 취약합니다.
- **Argon2**는 메모리 비용(Memory-hard)과 연산 비용을 의도적으로 높여 GPU/ASIC 크래킹을 방어하는 최신 표준 알고리즘입니다. `pwdlib`를 사용해 솔트(Salt) 생성과 검증을 안전하게 처리합니다([security.py](file:///home/antigravity/assetdesk/backend/app/core/security.py)).

### 2.4 RBAC(역할 기반 접근 제어)와 데이터 스코핑
보안은 **프론트엔드 UI 숨김**만으로 절대 충분하지 않으며, 반드시 **백엔드 API 레벨**에서 강제해야 합니다.
1. **엔드포인트 권한 가드 (`Depends(require_roles(...))`)**: FastAPI의 의존성 주입(DI)으로 라우터 진입 전에 `EMPLOYEE` / `AGENT` / `ADMIN` 역할을 검사하고 권한이 없으면 `403 Forbidden`을 반환합니다([security.py](file:///home/antigravity/assetdesk/backend/app/core/security.py)).
2. **행/리소스 단위 스코핑 (Row-Level Scoping)**:
   - `/api/v1/assets/{id}` 상세 조회는 `EMPLOYEE`도 호출할 수 있지만, 서비스 계층에서 `asset.current_user_id != actor.id`이면 `403`으로 차단합니다([asset_service.py](file:///home/antigravity/assetdesk/backend/app/services/asset_service.py)).
   - `/api/v1/workspace/overview`는 임직원에게는 개인 집계만 반환하고 전사 운영 지표는 `null`로 마스킹합니다([admin.py](file:///home/antigravity/assetdesk/backend/app/api/v1/admin.py)).
3. **프론트엔드 UX 가드**: [AppShell.tsx](file:///home/antigravity/assetdesk/frontend/src/components/AppShell.tsx)의 사이드바 메뉴 필터링과 [App.tsx](file:///home/antigravity/assetdesk/frontend/src/App.tsx)의 `RoleGuard`는 백엔드 보안의 보조 수단으로 깔끔한 사용자 경험을 제공합니다.

---

## 3. 백엔드 계층 구조 (FastAPI + SQLAlchemy 2.0 Async + Alembic)

### 3.1 Layered Architecture (계층 분리)
```text
HTTP 요청 → api/v1/ (라우터) → schemas/ (Pydantic 검증) → services/ (비즈니스 로직) → models/ (ORM/DB)
```
- **API Router (`api/v1/`)**: HTTP 경로, 쿼리 파라미터, 상태 코드, 권한 의존성만 담당하고 얇게(Thin) 유지합니다.
- **Schemas (`schemas/`)**: Pydantic v2로 입력값 타입·범위(`ge=0`, `min_length=2`) 검증 및 응답 직렬화(`from_attributes=True`)를 담당합니다. `PATCH` 부분 수정에는 `payload.model_dump(exclude_unset=True)`를 사용해 클라이언트가 보낸 필드만 안전하게 업데이트합니다.
- **Services (`services/`)**: 상태 전이 규칙, 트랜잭션 경계(`commit`/`rollback`), 동시성 잠금, 감사 로그 기록 등 **핵심 도메인 로직**을 집중시킵니다.
- **표준 예외 처리 ([exceptions.py](file:///home/antigravity/assetdesk/backend/app/core/exceptions.py))**: 서비스가 HTTP에 종속되지 않도록 `ConflictError`, `NotFoundError`, `ForbiddenError` 같은 도메인 예외를 던지면 전역 예외 핸들러가 일관된 JSON(`{ "code": "...", "message": "..." }`)으로 변환합니다.

### 3.2 SQLAlchemy 2.0 Async 핵심 개념
- **AsyncSession & `expire_on_commit=False`** ([database.py](file:///home/antigravity/assetdesk/backend/app/core/database.py)):
  - 기본값(`True`)에서는 `commit()` 직후 ORM 객체의 속성이 만료되어, 속성에 다시 접근할 때 암묵적 Lazy Loading SQL이 발생합니다. 비동기(Async) 환경에서는 암묵적 I/O가 금지되므로 `MissingGreenlet` 에러가 납니다. 이를 방지하기 위해 `expire_on_commit=False`를 설정합니다.
- **N+1 쿼리 문제와 `selectinload()`**:
  - 자산 20건을 조회한 뒤 각 자산의 `current_user`와 `department`를 반복문에서 조회하면 `1 + 20 + 20 = 41`번의 쿼리가 날아갑니다(N+1 문제).
  - [asset_service.py](file:///home/antigravity/assetdesk/backend/app/services/asset_service.py)에서는 `.options(selectinload(HardwareAsset.current_user).selectinload(User.department))`를 사용해 `IN (...)` 쿼리 2~3번으로 한꺼번에 Eager Loading합니다.
- **PostgreSQL ↔ SQLite 호환 타입 ([base.py](file:///home/antigravity/assetdesk/backend/app/models/base.py))**:
  - 운영 DB는 PostgreSQL(`BIGINT`, `JSONB`), 단위 테스트는 인메모리 SQLite(`INTEGER` autoincrement, `JSON`)를 쓰기 위해 SQLAlchemy의 `.with_variant()`를 활용했습니다.

### 3.3 Alembic 데이터베이스 마이그레이션
- 개발 중 `Base.metadata.create_all()`만 쓰면 운영 중인 테이블에 컬럼을 추가·변경할 수 없고 변경 이력이 남지 않습니다.
- [alembic/env.py](file:///home/antigravity/assetdesk/backend/alembic/env.py)와 [0001_initial_schema.py](file:///home/antigravity/assetdesk/backend/alembic/versions/0001_initial_schema.py)를 통해 스키마 변경을 Git 코드처럼 버전 관리(`upgrade` / `downgrade`)합니다.

---

## 4. 데이터베이스 모델링과 동시성 제어 (ITAM 핵심 포인트)

### 4.1 왜 하드웨어와 SaaS 라이선스를 별도 테이블로 분리했는가?
| 구분 | 하드웨어 자산 (`hardware_assets`) | SaaS 라이선스 (`software_licenses`) |
| :--- | :--- | :--- |
| **식별 단위** | 물리 장비 1대마다 고유 `asset_tag`, `serial_number` | 상품(예: Figma) 1개에 `total_seats` 시트 풀 보유 |
| **할당 관계** | 동시에 **최대 1명**에게만 지급 (1:1 활성 배정) | 동시에 **최대 N명**에게 할당 (1:N 활성 시트) |
| **핵심 제약** | 같은 장비를 2명에게 중복 지급 불가 | `used_seats <= total_seats` 및 동일 사용자 중복 시트 불가 |

이 차이를 억지로 한 테이블에 합치면 `NULL` 컬럼과 조건 분기가 폭발합니다. 도메인 본질에 맞게 테이블을 분리한 것이 핵심 설계 결정입니다.

### 4.2 이중 방어 동시성 제어 (Double-Layer Concurrency Control)
IT 담당자 A와 B가 **정확히 같은 순간**에 마지막 재고 노트북 1대를 각자 다른 직원에게 지급하려 할 때 발생하는 **Race Condition(경합 조건)**을 두 겹으로 차단합니다.

```mermaid
sequenceDiagram
    participant A as 담당자 A 트랜잭션
    participant DB as PostgreSQL
    participant B as 담당자 B 트랜잭션

    A->>DB: SELECT ... FROM hardware_assets WHERE id=4 FOR UPDATE
    Note over DB: 행 잠금(Row Lock) 획득 (A)
    B->>DB: SELECT ... FROM hardware_assets WHERE id=4 FOR UPDATE
    Note over B,DB: A 커밋 전까지 대기(Wait)
    A->>DB: status=IN_STOCK 확인 -> ASSIGNED 변경 + INSERT asset_assignments
    A->>DB: COMMIT (잠금 해제)
    DB-->>B: 최신 행 반환 (status=ASSIGNED)
    B->>B: status != IN_STOCK 검증 실패 -> 409 Conflict 반환
```

1. **1차 방어 — 비관적 락 (`with_for_update()`)**:
   - [asset_service.py](file:///home/antigravity/assetdesk/backend/app/services/asset_service.py)와 [license_service.py](file:///home/antigravity/assetdesk/backend/app/services/license_service.py)에서 상태 검증 직전 `SELECT ... FOR UPDATE`로 해당 자산/라이선스 행을 잠급니다.
   - 특히 SaaS 라이선스처럼 "현재 활성 시트 수(`COUNT(*)`) < `total_seats`"를 확인하고 삽입하는 경우, 부모 `software_licenses` 행을 잠가야 두 요청이 동시에 마지막 1석을 통과하는 시트 초과 발급(Over-allocation)을 막을 수 있습니다.
2. **2차 방어 — PostgreSQL Partial Unique Index (부분 유니크 인덱스)**:
   - [asset.py](file:///home/antigravity/assetdesk/backend/app/models/asset.py): `uq_active_asset_assignment (asset_id) WHERE returned_at IS NULL`
   - [license.py](file:///home/antigravity/assetdesk/backend/app/models/license.py): `uq_active_license_assignment (license_id, user_id) WHERE revoked_at IS NULL`
   - 반납/회수된 과거 이력(`returned_at IS NOT NULL`)은 무제한으로 누적할 수 있으면서, **현재 활성 상태인 배정은 DB 엔진 자체가 중복 삽입을 물리적으로 차단**합니다.

### 4.3 상태 머신, 감사 로그, 오프보딩 트랜잭션 연동
- **상태 머신 (`ALLOWED_STATUS_TRANSITIONS`)**: 임의의 상태로 점프하는 것을 막고(`ASSIGNED` → `RETIRED` 직접 변경 차단, `RETIRED`는 종료 상태), 폐기(`RETIRED`)는 `ADMIN`만 수행하도록 강제합니다.
- **감사 로그 ([audit_service.py](file:///home/antigravity/assetdesk/backend/app/services/audit_service.py))**: 모든 상태 변경 직전 `before_state`와 직후 `after_state`를 **같은 DB 트랜잭션 안에서** 기록합니다. 메인 작업이 롤백되면 감사 로그도 함께 롤백되어 불일치가 생기지 않습니다.
- **크로스 도메인 원자적 연동**: 퇴사자 장비를 회수(`return_hardware_asset`)하거나 라이선스를 회수(`revoke_license_seat`)할 때, 같은 트랜잭션 안에서 해당 퇴사자(`Ticket.target_user_id`)의 미완료 오프보딩 체크리스트(`HARDWARE_RETURN`, `LICENSE_REVOKE`)를 자동으로 완료 처리합니다.

---

## 5. 프론트엔드 패턴 & 실무 UX 구현

### 5.1 서버 상태 관리: 왜 TanStack Query인가?
- 자산 목록, 라이선스 현황, 대시보드 집계는 브라우저가 소유한 UI 상태가 아니라 **서버(DB)가 원본인 서버 상태(Server State)**입니다.
- TanStack Query(`useQuery`, `useMutation`)는 캐싱, 로딩/에러 상태, 중복 요청 제거를 자동화합니다.
- 자산 지급/회수 성공 시 `queryClient.invalidateQueries({ queryKey: ['assets'] })`와 `['workspace-overview']`를 호출해 관련 화면의 숫자와 테이블을 자동으로 최신화합니다([AssetsPage.tsx](file:///home/antigravity/assetdesk/frontend/src/features/assets/AssetsPage.tsx)).

### 5.2 인증된 CSV 다운로드와 UTF-8 BOM
- 브라우저 기본 `<a href="/api/v1/assets/export/csv">`는 `Authorization: Bearer` 헤더를 실을 수 없습니다.
- 따라서 [api.ts](file:///home/antigravity/assetdesk/frontend/src/lib/api.ts)의 `apiDownload()`가 `fetch`로 토큰을 붙여 `Blob`을 받은 뒤 임시 Object URL로 다운로드를 트리거합니다.
- **왜 CSV 맨 앞에 `\ufeff` (UTF-8 BOM)을 붙였는가?** 한국어 Windows Microsoft Excel은 BOM 없는 UTF-8 CSV를 열면 EUC-KR/CP949로 오인해 한글이 깨집니다. 서버에서 `\ufeff` 3바이트를 선두에 추가해 엑셀에서 바로 한글이 정상 표시되도록 처리했습니다([asset_service.py](file:///home/antigravity/assetdesk/backend/app/services/asset_service.py)).

### 5.3 QR 자산 라벨 인쇄 & Storage 추상화
- **QR 인쇄 뷰 ([QrLabelModal.tsx](file:///home/antigravity/assetdesk/frontend/src/features/assets/QrLabelModal.tsx))**: `qrcode.react`로 자산 상세 URL을 SVG로 생성하고, Tailwind의 `print:hidden` / `print:border-solid` 유틸리티로 인쇄 시 모달 버튼·배경을 숨기고 스티커 영역만 출력합니다.
- **Storage 추상화 ([base.py](file:///home/antigravity/assetdesk/backend/app/storage/base.py), [local.py](file:///home/antigravity/assetdesk/backend/app/storage/local.py))**: Python `Protocol`(의존성 역전 원칙 DIP)로 파일 저장 인터페이스를 정의해 두어, 로컬 개발에서는 디스크(`LocalDiskStorage`)를 쓰고 배포 시 S3/Cloudflare R2 구현체로 서비스 코드 수정 없이 교체할 수 있습니다. (Path Traversal 공격 방어를 위해 `_safe_path`에서 상위 경로 탈출 검증 포함)

---

## 6. 비동기 테스트 전략 (`pytest-asyncio`)

- **의존성 오버라이드 (`app.dependency_overrides[get_db]`)**: [conftest.py](file:///home/antigravity/assetdesk/backend/app/tests/conftest.py)에서 FastAPI의 실제 DB 세션을 테스트용 인메모리 SQLite로 교체하고, `httpx.AsyncClient(transport=ASGITransport(app=app))`로 실제 네트워크 소켓 없이 전체 HTTP 미들웨어·인증·라우터·서비스·ORM을 통합 테스트합니다.
- **동시성 테스트에서 왜 `tmp_path` 파일 DB를 썼는가?**
  - 단일 `AsyncSession`은 동시에 두 쿼리를 실행할 수 없습니다.
  - [test_itam.py](file:///home/antigravity/assetdesk/backend/app/tests/test_itam.py)의 `test_concurrent_hardware_assignment_only_one_succeeds`에서는 요청마다 독립된 DB 세션을 열 수 있도록 파일 기반 SQLite(`tmp_path / "concurrent.db"`)에 `asyncio.gather()`로 두 지급 요청을 동시에 발사해, 정확히 `[200, 409]`가 반환됨을 검증합니다.

---

## 7. 면접 단골 질문 & 답변 포인트 (Cheat Sheet)

> [!TIP]
> 포트폴리오 발표나 기술 면접에서 아래 질문이 나오면 실제 코드 근거와 함께 답변할 수 있습니다.

1. **Q. 왜 Next.js가 아니라 React(Vite) + FastAPI 조합을 선택했나요?**
   - **답변 요점**: 사내 IT 헬프데스크는 100% 로그인 뒤에 있는 업무용 대시보드라 SEO나 SSR 이점이 거의 없습니다. FastAPI 백엔드를 별도로 두는 상황에서 Next.js를 쓰면 인증/BFF 레이어가 이중화되므로, Vite SPA + Vercel Rewrites 프록시 조합으로 구조를 단순화하고 FastAPI의 비동기·Pydantic·OpenAPI 강점을 살렸습니다.
2. **Q. Access Token을 `localStorage`가 아니라 메모리에 두고 Refresh Token을 `HttpOnly` 쿠키에 둔 이유는?**
   - **답변 요점**: `localStorage`는 XSS 스크립트로 즉시 탈취될 수 있습니다. Access Token은 짧은 수명(30분)으로 메모리에만 유지하고, Refresh Token은 JS에서 접근 불가능한 `HttpOnly` 쿠키 + DB 해시 저장 + Rotation(1회용 회전)을 적용해 탈취 피해를 최소화했습니다.
3. **Q. 두 명의 IT 담당자가 동시에 같은 재고 노트북을 지급하면 어떻게 되나요?**
   - **답변 요점**: 1차로 서비스 트랜잭션에서 `SELECT ... FOR UPDATE` 행 잠금을 걸어 직렬화하고, 2차로 PostgreSQL의 부분 유니크 인덱스(`WHERE returned_at IS NULL`)로 DB 레벨에서 중복 활성 배정을 물리적으로 차단해 후속 요청에 `409 Conflict`를 반환합니다. 이를 `asyncio.gather` 통합 테스트로 검증했습니다.
4. **Q. 왜 하드웨어와 SaaS 라이선스를 별도 테이블로 모델링했나요?**
   - **답변 요점**: 하드웨어는 시리얼 기반 1:1 소유권 생애주기(재고·지급·수리·폐기)를 가지는 반면, SaaS 라이선스는 시트 풀(`total_seats`) 기반 1:N 점유율과 갱신일/월간 비용 관리가 핵심입니다. 두 도메인의 제약 조건과 인덱스가 다르므로 분리 설계했습니다.
5. **Q. 자산 회수 시 오프보딩 티켓과 어떻게 연동되나요?**
   - **답변 요점**: 퇴사자 장비 회수나 라이선스 회수 트랜잭션 내에서 해당 임직원(`target_user_id`)의 미완료 오프보딩 체크리스트 항목을 찾아 자동으로 완료 처리합니다. 별도 수동 체크 누락으로 인한 장비 미회수·보안 사고를 구조적으로 방지합니다.
6. **Q. SQLAlchemy Async에서 N+1 문제와 `expire_on_commit`은 어떻게 다뤘나요?**
   - **답변 요점**: 비동기 세션에서는 Lazy Loading이 허용되지 않으므로 `expire_on_commit=False`를 설정하고, 연관 관계(현재 사용자·부서·배정 이력)는 `selectinload()`로 명시적 Eager Loading해 N+1 쿼리를 방지했습니다.
