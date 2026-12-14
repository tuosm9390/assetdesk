# Phase 4 학습 가이드 — 실시간 SSE 알림, KB 추천, 운영 대시보드, 감사 로그 Diff

> [!NOTE]
> 이 문서는 **Phase 4**에서 구현한 **SSE(Server-Sent Events) 실시간 푸시**, **Slack Webhook 비동기 연동**, **지식베이스(KB) 실시간 추천(Ticket Deflection)**, **Recharts 운영 통계 대시보드**, **감사 로그 Before/After Diff 뷰**의 동작 원리와 설계 트레이드오프를 정리합니다.

---

## 1. 실시간 알림: 왜 WebSocket이 아니라 SSE(Server-Sent Events)인가?

### 1.1 SSE vs. WebSocket vs. Polling 비교
| 방식 | 통신 방향 | 프로토콜 / 인프라 | 자동 재연결 | AssetDesk 적합성 |
| :--- | :---: | :---: | :---: | :--- |
| **Polling** | 단방향 (클라이언트 반복 요청) | HTTP | - | 불필요한 트래픽 및 지연 발생 |
| **SSE (선택)** | **단방향 (서버 → 브라우저)** | **표준 HTTP (`text/event-stream`)** | **브라우저 내장 자동 재연결** | 알림·상태 푸시에 최적, 인프라 단순 |
| **WebSocket** | 양방향 | `ws://` 업그레이드 | 직접 구현 필요 | 채팅·협업 에디터용 (알림만엔 과설계) |

### 1.2 FastAPI 인메모리 Pub/Sub 브로커 구조 ([notification_service.py](file:///home/antigravity/assetdesk/backend/app/services/notification_service.py))

```mermaid
sequenceDiagram
    participant Agent as IT 담당자 브라우저 (EventSource)
    participant API as FastAPI (/notifications/stream)
    participant Broker as NotificationBroker (asyncio.Queue)
    participant Emp as 임직원 요청 (POST /tickets P1)

    Agent->>API: GET /api/v1/notifications/stream?token=...
    API->>Broker: subscribe(agent_id) -> asyncio.Queue 생성
    API-->>Agent: event: connected (HTTP 연결 유지)
    Note over API,Agent: 25초마다 ": heartbeat" 주석 전송 (프록시 타임아웃 방지)
    Emp->>API: POST /api/v1/tickets (priority=P1)
    API->>Broker: publish(agent_id, "notification", payload)
    Broker-->>API: queue.get() 즉시 깨어남
    API-->>Agent: event: notification / data: {...}
    Agent->>Agent: React Query ["notifications"] 무효화 -> 벨 배지 즉시 갱신
```

- **핵심 구현 디테일 ([ops.py](file:///home/antigravity/assetdesk/backend/app/api/v1/ops.py))**:
  1. **`X-Accel-Buffering: no` 및 `Cache-Control: no-cache`**: Nginx나 클라우드 리버스 프록시가 SSE 청크를 버퍼링해 알림이 뭉쳐서 늦게 도착하는 현상을 방지합니다.
  2. **25초 Heartbeat (`: heartbeat\n\n`)**: SSE 규격에서 콜론(`:`)으로 시작하는 줄은 클라이언트가 무시하는 주석입니다. Render/Nginx의 유휴 연결 종료(Idle Timeout, 보통 30~60초)를 막아 연결을 안정적으로 유지합니다.
  3. **백프레셔(Backpressure) 방어 (`Queue(maxsize=50)`)**: 네트워크가 끊겼거나 느린 클라이언트가 서버 메모리를 무한정 점유하지 않도록 큐 크기를 제한하고, 가득 차면 가장 오래된 이벤트를 버립니다.
  4. **`EventSource` 인증 처리**: 브라우저 표준 `EventSource` API는 `Authorization` 커스텀 헤더를 보낼 수 없으므로, 짧은 수명의 Access Token을 `?token=` 쿼리 파라미터로 검증하도록 구현했습니다([NotificationBell.tsx](file:///home/antigravity/assetdesk/frontend/src/components/NotificationBell.tsx)).
  5. **확장성 한계 인지 (면접 포인트!)**: 현재 `NotificationBroker`는 단일 FastAPI 워커 메모리 기반입니다. 멀티 인스턴스(수평 확장)로 스케일아웃할 때는 `asyncio.Queue` 앞단을 **Redis Pub/Sub**으로 교체하기만 하면 SSE 엔드포인트 구조는 그대로 유지됩니다.

---

## 2. 외부 연동 내결함성: 선택적 Slack Incoming Webhook

[send_slack_webhook](file:///home/antigravity/assetdesk/backend/app/services/notification_service.py#L51-L78)은 `SLACK_WEBHOOK_URL` 환경변수가 설정된 경우 P1 긴급 장애 티켓 접수 시 Slack Block Kit 메시지를 발송합니다.

- **핵심 설계 원칙 — 장애 격리 (Fault Isolation)**:
  - 외부 Slack API가 일시적으로 느리거나 장애가 나더라도 **사내 티켓 접수 트랜잭션이 절대 롤백되면 안 됩니다**.
  - 따라서 `httpx.AsyncClient(timeout=3.0)`으로 짧은 타임아웃을 강제하고, `try / except`로 예외를 흡수해 경고 로그만 남기도록 격리했습니다.

---

## 3. 지식베이스(KB) 실시간 추천과 Ticket Deflection

### 3.1 Ticket Deflection(티켓 편향/자가 해결)이란?
IT 헬프데스크 실무에서 가장 중요한 KPI 중 하나는 "반복되는 단순 문의(VPN 오류, 모니터 연결, 소프트웨어 신청)를 직원이 FAQ를 보고 스스로 해결하게 해 실제 티켓 접수량을 줄이는 것"입니다.

- **구현 흐름 ([kb_service.py](file:///home/antigravity/assetdesk/backend/app/services/kb_service.py), [TicketsPage.tsx](file:///home/antigravity/assetdesk/frontend/src/features/tickets/TicketsPage.tsx))**:
  1. 임직원이 티켓 등록 모달의 제목 입력창에 2글자 이상 입력하면 `GET /api/v1/kb/suggest?q=...`를 호출합니다.
  2. 백엔드는 입력 문장을 구분자로 토큰화해 게시된 문서의 **제목(가중치 4) · 태그(가중치 3) · 본문(가중치 1)** 점수를 합산하고, 동점 시 `helpful_count` / `view_count`가 높은 순으로 상위 3개 문서를 반환합니다.
  3. 추후 데이터가 수만 건으로 커지면 PostgreSQL의 `pg_trgm` GIN 인덱스 또는 `tsvector` Full-Text Search, 임베딩 벡터 검색(`pgvector`)으로 자연스럽게 교체할 수 있도록 서비스 함수를 독립시켜 두었습니다.

---

## 4. 운영 통계 대시보드와 핵심 IT 운영 지표(KPI)

[ops_service.py](file:///home/antigravity/assetdesk/backend/app/services/ops_service.py)와 [WorkspaceHomePage.tsx](file:///home/antigravity/assetdesk/frontend/src/features/dashboard/WorkspaceHomePage.tsx)는 실제 IT 운영팀장(Admin)과 매니저(Agent)가 매일 확인하는 4대 지표를 집계·시각화합니다.

| 지표 | 산식 / 정의 | 실무 의미 |
| :--- | :--- | :--- |
| **SLA 준수율 (%)** | `(기한 내 해결 또는 정상 진행 중인 티켓 / 전체 SLA 대상 티켓) × 100` | IT 지원팀의 약속된 응답·해결 품질 측정 |
| **MTTR (평균 해결 시간)** | `AVG(resolved_at - created_at)` (분 단위) | 장애 복구 속도 및 운영 병목 파악 |
| **자산 가동률 (%)** | `ASSIGNED 장비 수 / (전체 - RETIRED 폐기 장비 수) × 100` | 과잉 재고 또는 장비 부족(구매 시점) 판단 |
| **월간 SaaS 추정 비용** | 월 결제 상품 합계 + `(연 결제 상품 합계 / 12)` | 구독 비용 가시화 및 30일 이내 갱신 전 유휴 시트 회수 |

- **Recharts 반응형 차트 (`ResponsiveContainer`)**:
  - 카테고리별 문의 분포(`BarChart`)와 하드웨어 자산 상태 분포(`PieChart` 도넛형)를 `<ResponsiveContainer width="100%" height="100%">`로 감싸 데스크톱·태블릿 해상도 변화에 자동 대응합니다.

---

## 5. 감사 로그(Audit Log) JSON Diff 뷰

[AuditLogsPage.tsx](file:///home/antigravity/assetdesk/frontend/src/features/admin/AuditLogsPage.tsx)는 PostgreSQL `JSONB` 컬럼(`before_state`, `after_state`)에 저장된 변경 전/후 스냅샷을 키 단위로 비교합니다.

- **핵심 구현**:
  - `before_state`와 `after_state`의 키 합집합(`new Set([...keysBefore, ...keysAfter])`)을 구한 뒤, `JSON.stringify(beforeVal) !== JSON.stringify(afterVal)`인 필드만 빨간색(변경 전) / 초록색(변경 후)으로 하이라이트합니다.
  - 보안 감사 시 "누가, 언제, 어떤 장비의 소유자나 SLA 정책을 어떤 값에서 어떤 값으로 바꿨는가?"를 1초 만에 추적할 수 있습니다.

---

## 6. Phase 4 면접 예상 질문 & 답변 포인트

1. **Q. 실시간 알림에 WebSocket 대신 SSE를 선택한 이유와, 서버가 여러 대로 늘어나면 어떻게 확장할 건가요?**
   - **답변**: 알림은 서버에서 클라이언트로 내려주는 단방향 푸시이므로 표준 HTTP 기반에 자동 재연결까지 내장된 SSE가 WebSocket보다 가볍고 프록시 호환성이 좋습니다. 현재는 단일 인스턴스용 `asyncio.Queue` 브로커로 구현했지만, 다중 인스턴스로 스케일아웃 시 `NotificationBroker.publish/subscribe` 내부만 Redis Pub/Sub으로 교체하면 API 계약 변경 없이 수평 확장할 수 있습니다.
2. **Q. Slack Webhook 호출이 실패하면 티켓 등록도 실패하나요?**
   - **답변**: 아니요. 외부 메신저 알림은 부가 기능이므로 3초 타임아웃과 예외 격리(`try/except`)를 적용해, Slack 장애가 핵심 DB 트랜잭션(티켓 접수)에 영향을 주지 않도록 설계했습니다.
3. **Q. 티켓 작성 중 실시간으로 FAQ를 추천하는 기능을 넣은 의도는 무엇인가요?**
   - **답변**: IT 헬프데스크 실무에서 반복 문의(VPN, 충전, 라이선스 신청 등)를 자가 해결(Ticket Deflection)로 유도하는 것이 운영 효율의 핵심입니다. 제목 입력만으로 가중치 기반 관련 문서를 즉시 제안해 직원의 대기 시간을 줄이고 담당자의 업무 부하를 낮추는 UX를 구현했습니다.
