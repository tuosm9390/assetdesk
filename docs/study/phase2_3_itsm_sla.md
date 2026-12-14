# Phase 2 · 3 학습 가이드 — ITSM 코어, 영업시간 SLA 엔진, 온보딩 자동화

> [!NOTE]
> 이 문서는 **Phase 2 · 3**에서 구현한 티켓 상태 머신, KST 영업시간 SLA 엔진, 입·퇴사 체크리스트 자동화, 내부 메모 격리, 첨부파일 처리, 칸반 보드 UI의 핵심 원리와 실제 개발 중 발견·해결한 트러블슈팅을 정리합니다.

---

## 1. 시간대(Timezone) 설계와 영업시간 기준 SLA 계산 엔진

### 1.1 "저장은 UTC, 비즈니스 연산은 로컬 타임존(KST)" 원칙
[sla_engine.py](file:///home/antigravity/assetdesk/backend/app/services/sla_engine.py)는 모든 타임스탬프를 DB에 **UTC(`DateTime(timezone=True)`)**로 저장하되, 영업시간(월~금 `09:00~18:00`) 판정만 Python 표준 라이브러리 `zoneinfo.ZoneInfo("Asia/Seoul")`로 변환해 수행합니다.

- **왜 서버 로컬 시간이나 naive `datetime.now()`를 쓰면 안 되는가?**
  - 클라우드 컨테이너(Docker, Render, Railway)의 기본 OS 시간대는 대부분 `UTC`입니다. 개발자 PC(KST)에서는 맞아 보이던 계산이 배포 시 9시간 어긋나는 장애가 흔히 발생합니다.
  - DB와 API 계약은 항상 UTC(ISO-8601 `Z` / `+00:00`)로 통일하고, **비즈니스 규칙(영업시간·공휴일)**만 명시적 타임존(`KST`)으로 변환해 계산한 뒤 다시 UTC로 되돌리는 것이 표준 패턴입니다.

### 1.2 영업시간 가산 알고리즘 (`add_sla_minutes`) 흐름

```mermaid
flowchart TD
    START["접수 시각 (UTC) + 목표 분 (minutes)"] --> BIZ{"business_hours_only?"}
    BIZ -->|"False (P1 24x7)"| SIMPLE["단순 가산: start + minutes"]
    BIZ -->|"True (P2~P4)"| CONV["KST 변환 및 영업시간 창 스냅"]
    CONV --> LOOP{"남은 시간 > 0?"}
    LOOP -->|"Yes"| AVAIL["당일 18:00까지 잔여 영업시간 계산"]
    AVAIL --> FIT{"남은 시간 <= 당일 잔여?"}
    FIT -->|"Yes"| ADD["cursor += 남은 시간, 종료"]
    FIT -->|"No"| NEXT["남은 시간 -= 당일 잔여, 다음 영업일 09:00 이동 (주말·공휴일 스킵)"]
    NEXT --> LOOP
    ADD --> RET["UTC로 변환 후 반환"]
    SIMPLE --> RET
```

- **경계 케이스 처리**:
  - **금요일 17:30에 P2(480분=8시간) 접수**: 금요일 잔여 30분 차감 → 토·일 스킵 → 월요일 09:00부터 450분(7시간 30분) 가산 → **월요일 16:30 마감**.
  - **공휴일 스킵**: `holidays` 테이블 날짜를 `set[date]`로 조회해 `O(1)`로 판정합니다.
  - **일시정지(Pause) 연장**: `WAITING_FOR_USER` 진입 시 `sla_paused_at`을 기록하고, 복귀 시 [`calculate_elapsed_sla_minutes`](file:///home/antigravity/assetdesk/backend/app/services/sla_engine.py#L65-L98)로 **실제 영업시간 중 일시정지된 분**만 계산해 `sla_resolution_due_at`을 뒤로 연장합니다. 주말 동안 대기한 시간이 마감일을 불필요하게 며칠씩 늘리지 않도록 정밀하게 설계했습니다.

---

## 2. 티켓 상태 머신(FSM)과 역할별 전이 규칙

[ticket_service.py](file:///home/antigravity/assetdesk/backend/app/services/ticket_service.py)는 유한 상태 머신(Finite State Machine)으로 티켓의 잘못된 상태 점프를 차단합니다.

```mermaid
stateDiagram-v2
    [*] --> OPEN : 요청 등록 (SLA 마감 계산)
    OPEN --> IN_PROGRESS : 담당자 착수 (FRT 기록)
    OPEN --> CANCELLED : 요청자/담당자 취소
    IN_PROGRESS --> WAITING_FOR_USER : 추가 확인 요청 (SLA 일시정지)
    WAITING_FOR_USER --> IN_PROGRESS : 회신/재개 (SLA 연장·재개)
    IN_PROGRESS --> RESOLVED : 해결 완료 (체크리스트 완료 가드)
    WAITING_FOR_USER --> RESOLVED : 담당자 해결 완료
    RESOLVED --> CLOSED : 요청자 확인 종료
    RESOLVED --> IN_PROGRESS : 재오픈 (Reopen)
    CLOSED --> [*]
    CANCELLED --> [*]
```

### 핵심 도메인 불변식(Invariant)과 자동 부수효과
1. **역할별 전이 매트릭스 (`EMPLOYEE_ALLOWED_TRANSITIONS`)**:
   - 일반 임직원(`EMPLOYEE`)은 본인 티켓에 대해 `취소(OPEN→CANCELLED)`, `회신 재개(WAITING_FOR_USER→IN_PROGRESS)`, `종료 확인(RESOLVED→CLOSED)`, `재오픈(RESOLVED→IN_PROGRESS)`만 허용됩니다. 임의로 `RESOLVED`로 바꾸는 행위는 `403 Forbidden`으로 차단합니다.
2. **요청자 회신 시 자동 SLA 재개**:
   - 티켓이 `WAITING_FOR_USER`일 때 요청자가 댓글을 남기면 [`add_ticket_comment`](file:///home/antigravity/assetdesk/backend/app/services/ticket_service.py#L469-L515)가 자동으로 `IN_PROGRESS`로 전이시켜 SLA 타이머를 재개합니다. 실무 헬프데스크(Zendesk, Jira Service Management)의 표준 자동화 동작입니다.
3. **미완료 체크리스트 완료 가드 (`INCOMPLETE_CHECKLIST`)**:
   - `RESOLVED` 전이 시 미완료 `TicketChecklist` 항목이 1건이라도 남아 있으면 `400 Bad Request`로 차단해 장비·계정 회수 누락을 방지합니다.

---

## 3. 크로스 도메인 양방향 자동화 (ITSM ↔ ITAM)

AssetDesk가 단순 게시판이 아닌 **통합 IT 운영 플랫폼**임을 보여주는 핵심 구조입니다.

1. **ITSM → ITAM (퇴사 오프보딩 티켓 생성 시)**:
   - [`_auto_generate_checklists`](file:///home/antigravity/assetdesk/backend/app/services/ticket_service.py#L160-L246)가 대상 퇴사자(`target_user_id`)의 `hardware_assets`와 활성 `license_assignments`를 DB에서 조회해 **장비 1대당 `HARDWARE_RETURN`, 라이선스 1개당 `LICENSE_REVOKE`** 체크리스트 항목(`ref_id` 연결)을 자동 생성합니다.
2. **ITAM → ITSM (자산/라이선스 회수 시)**:
   - Phase 1의 [`return_hardware_asset`](file:///home/antigravity/assetdesk/backend/app/services/asset_service.py)과 [`revoke_license_seat`](file:///home/antigravity/assetdesk/backend/app/services/license_service.py)가 실행되면, 연결된 오프보딩 체크리스트가 **자동으로 완료(`is_completed = True`)**됩니다.
3. **데이터 정합성 보호**:
   - 임직원이 일반 티켓 생성 시 `hardware_asset_id`를 넘기면, 서비스가 해당 자산의 `current_user_id == actor.id`인지 검증해 타인의 장비를 연결하는 요청을 `403`으로 차단합니다.

---

## 4. 내부 메모 보안 격리와 실제 SQLAlchemy 트러블슈팅

### 4.1 내부 메모(`is_internal=True`) 이중 격리
- **쓰기 격리**: `EMPLOYEE`가 `is_internal=True`로 댓글 POST 요청 시 `403 Forbidden` 차단.
- **읽기 격리**: [`_build_detail_out`](file:///home/antigravity/assetdesk/backend/app/services/ticket_service.py#L139-L150)에서 `EMPLOYEE` 응답 직렬화 시 `c.is_internal == True` 항목을 서버에서 완전히 제거합니다. 브라우저 개발자 도구(Network 탭)에서도 내부 메모 내용이 절대 노출되지 않습니다.

### 4.2 실제 트러블슈팅 사례: SQLAlchemy Identity Map 캐시 함정
> [!WARNING]
> **면접에서 활용하기 좋은 실전 트러블슈팅 사례**
> - **현상**: 통합 테스트([test_itsm.py](file:///home/antigravity/assetdesk/backend/app/tests/test_itsm.py))에서 같은 세션으로 댓글을 연속 2건 등록했을 때, 두 번째 응답의 `comments` 길이가 2가 아니라 1로 반환되는 버그가 발생했습니다.
> - **원인**: 비동기 환경에서 `expire_on_commit=False`를 쓰면 `commit()` 후에도 SQLAlchemy 세션의 **Identity Map**에 기존 `Ticket` 객체와 이미 로드된 `ticket.comments` 리스트가 캐시됩니다. `db.add(TicketComment(...))`로 새 행을 넣은 뒤 일반 `select(Ticket)`으로 재조회하면 SQLAlchemy가 캐시된 `ticket.comments`를 덮어쓰지 않고 그대로 반환합니다.
> - **해결**: [`_load_ticket_detail_entity`](file:///home/antigravity/assetdesk/backend/app/services/ticket_service.py#L106-L132)의 쿼리에 `.execution_options(populate_existing=True)`를 추가해, 재조회 시 DB의 최신 관계 컬렉션으로 Identity Map을 강제 갱신하도록 수정했습니다.

---

## 5. 파일 첨부(`multipart/form-data`)와 프론트엔드 핵심 패턴

### 5.1 안전한 파일 업로드·다운로드
- **서버 검증 ([ticket_service.py](file:///home/antigravity/assetdesk/backend/app/services/ticket_service.py))**:
  - 0바이트 빈 파일 및 5MB 초과 파일 차단.
  - 파일명의 `/`, `\`를 `_`로 치환하고 `uuid4` 프리픽스를 붙여 파일명 충돌과 Path Traversal을 이중 방어합니다.
  - 다운로드 응답 헤더에 `Content-Disposition: attachment; filename*=UTF-8''{quote(name)}` (RFC 5987)을 적용해 한글 파일명이 깨지지 않게 처리합니다([tickets.py](file:///home/antigravity/assetdesk/backend/app/api/v1/tickets.py)).
- **프론트엔드 `FormData` 주의점 ([api.ts](file:///home/antigravity/assetdesk/frontend/src/lib/api.ts))**:
  - `body instanceof FormData`일 때는 `Content-Type: application/json`을 넣지 않고 비워 두어야 합니다. 브라우저가 `multipart/form-data; boundary=----WebKitFormBoundary...` 헤더를 자동 생성해야 FastAPI의 `UploadFile`이 파싱할 수 있습니다.

### 5.2 HTML5 Drag-and-Drop 칸반 보드 ([TicketsPage.tsx](file:///home/antigravity/assetdesk/frontend/src/features/tickets/TicketsPage.tsx))
- 별도 무거운 라이브러리 없이 브라우저 네이티브 DnD 이벤트(`draggable`, `onDragStart`의 `dataTransfer.setData`, `onDragOver`의 `e.preventDefault()`, `onDrop`)로 칸반 상태 이동을 구현했습니다.
- **서버 규칙 우선(Server-authoritative) 에러 피드백**: 미완료 체크리스트가 있는 오프보딩 티켓을 `해결 완료(RESOLVED)` 칼럼으로 드래그하면, 서버가 반환한 `400 INCOMPLETE_CHECKLIST` 메시지를 보드 상단 배너에 즉시 표시해 사용자에게 이유를 명확히 안내합니다.

---

## 6. Phase 2 · 3 면접 예상 질문 & 답변 포인트

1. **Q. 영업시간 기준 SLA 계산을 어떻게 설계하고 검증했나요?**
   - **답변**: 모든 타임스탬프는 UTC로 저장하고 `zoneinfo(Asia/Seoul)`로 변환해 월~금 `09:00~18:00` 및 `holidays` 테이블 공휴일을 제외하는 순수 함수 엔진([sla_engine.py](file:///home/antigravity/assetdesk/backend/app/services/sla_engine.py))으로 분리했습니다. 금요일 17:30 접수, 주말·공휴일 경계, `WAITING_FOR_USER` 일시정지 연장 시나리오를 단위 테스트 6건으로 검증했습니다.
2. **Q. 티켓 댓글에서 담당자 내부 메모가 임직원에게 유출되지 않도록 어떻게 보장했나요?**
   - **답변**: UI에서 탭을 숨기는 것 외에, 백엔드 API 작성 시 `EMPLOYEE`의 `is_internal=True` 요청을 `403`으로 차단하고, 상세 조회 응답 직렬화 단계에서 `EMPLOYEE` 역할이면 내부 메모를 아예 필터링해 네트워크 페이로드 자체에 포함되지 않게 했습니다.
3. **Q. SQLAlchemy 비동기 세션 사용 중 겪었던 트러블슈팅이 있나요?**
   - **답변**: `expire_on_commit=False` 설정 하에서 동일 세션 내 자식 레코드(`TicketComment`) 삽입 후 부모(`Ticket`)를 재조회할 때 Identity Map 캐시로 인해 새 댓글이 누락되는 문제를 통합 테스트로 발견했고, `execution_options(populate_existing=True)`로 해결했습니다.
