# AI 레이어 Day 2 학습 가이드 — pgvector, kb_chunks 스키마, Gemini MRL 768차원 & HNSW 인덱스

> [!NOTE]
> 이 문서는 AssetDesk에 AI 레이어(RAG Q&A)를 얹는 2주 데모 중 **Day 2** 작업(KB 9개 시드 보강, `pgvector` 확장 활성화, `kb_chunks` 테이블 및 HNSW 코사인 인덱스 마이그레이션, `GEMINI_API_KEY` 설정 분리)을 이해하는 데 필요한 핵심 개념을 정리합니다.

---

## 1. RAG용 KB 문서 구조화와 거절(Refusal) 평가 불변식

### 1.1 왜 문서를 `제목 → 대상 → 절차 → 안 되면` 순서로 작성했는가?
RAG(Retrieval-Augmented Generation) 성능의 절반은 **문서 구조와 청킹(Chunking)**에서 결정됩니다.
- 모든 시드 문서([seed_service.py](file:///home/antigravity/assetdesk/backend/app/services/seed_service.py))를 `## 대상` / `## 절차` / `## 안 되면` 섹션으로 통일하면, Day 3에서 마크다운 헤더나 문단 단위로 청킹할 때 **질문 의도(대상·증상)와 해결 단계(절차)가 하나의 청크 안에서 맥락을 잃지 않고 깔끔하게 묶입니다**.

### 1.2 거절(Refusal) 테스트 불변식을 테스트 코드로 보호하는 이유
- 실무 사내 챗봇에서 가장 위험한 실패는 **문서에 없는 정책을 그럴듯하게 지어내는 환각(Hallucination)**입니다.
- [kb_eval_questions.md](file:///home/antigravity/assetdesk/docs/eval/kb_eval_questions.md)에 정의된 4개 거절 주제(`연차`, `대기자 순번`, `서버 IP`, `액정`)를 일부러 시드에서 비워 두고, [`test_seeded_nine_kb_articles_eval_queries_and_refusal_guard`](file:///home/antigravity/assetdesk/backend/app/tests/test_ops_kb_sse_audit.py#L63-L93)로 CI마다 미포함 여부를 자동 검증합니다.

---

## 2. 왜 별도 벡터 DB 대신 PostgreSQL + `pgvector`인가?

```mermaid
flowchart LR
    ART["kb_articles (원본 KB 문서)"] -->|"1:N FK (ON DELETE CASCADE)"| CHK["kb_chunks (텍스트 청크 + vector(768))"]
    CHK --> HNSW["HNSW 코사인 인덱스 (vector_cosine_ops)"]
```

| 비교 항목 | 별도 벡터 DB (Pinecone / Chroma 등) | PostgreSQL + `pgvector` (선택) |
| :--- | :--- | :--- |
| **데이터 정합성** | KB 문서 삭제 시 벡터 DB 동기화 누락 위험 | **`FK ON DELETE CASCADE`**로 원본 삭제 시 청크 자동 삭제 |
| **트랜잭션 & 필터** | 메타데이터 동기화 별도 구현 필요 | `JOIN kb_articles WHERE is_published = true` 단일 SQL 처리 |
| **인프라 복잡도** | DB 2종 운영 및 배포 비용 증가 | 기존 PostgreSQL 16(Neon/Docker) 하나로 통합 운영 |

- **Docker/CI 이미지 교체 이유**: 기본 `postgres:16-alpine` 이미지에는 `pgvector` C 확장이 포함되어 있지 않아 `CREATE EXTENSION vector`가 실패합니다. [docker-compose.yml](file:///home/antigravity/assetdesk/docker-compose.yml)과 [.github/workflows/ci.yml](file:///home/antigravity/assetdesk/.github/workflows/ci.yml)을 공식 **`pgvector/pgvector:pg16`** 이미지로 교체했습니다.

---

## 3. Gemini 임베딩 768차원 선택 근거 (MRL & HNSW 2000차원 제한)

### 3.1 MRL (Matryoshka Representation Learning)
- `gemini-embedding-001` (및 `gemini-embedding-2`)의 기본 출력 차원은 **3072차원**이지만, 마트료시카 인형처럼 앞쪽 일부 차원만 잘라도 핵심 의미 정보가 보존되도록 학습(MRL)되어 있습니다.
- 공식 권장 `output_dimensionality` 값은 **`768`, `1536`, `3072`**입니다.

### 3.2 왜 3072가 아니라 768차원인가?
1. **`pgvector` `vector` 타입의 HNSW 인덱스 상한은 2,000차원**입니다. 3072차원은 기본 `vector` HNSW 인덱스를 생성할 수 없습니다(`halfvec`으로 우회 가능하나 메모리/호환성 부담 증가).
2. **저장 공간과 메모리 효율**: 768차원은 3072차원 대비 벡터 저장 용량과 HNSW 그래프 RAM 사용량이 **1/4**로 줄어들면서도 검색 품질 저하가 매우 작습니다.
3. **Day 3 구현 시 주의사항 (L2 정규화)**: `gemini-embedding-001`은 기본 3072차원일 때만 자동 정규화되므로, Day 3에서 `output_dimensionality=768`로 호출한 뒤에는 **L2 정규화(`v / ||v||`)**를 거쳐 저장해야 코사인 유사도 품질이 최적으로 유지됩니다.

---

## 4. HNSW 코사인 거리 인덱스 (`0002_pgvector_kb_chunks.py`)

[0002_pgvector_kb_chunks.py](file:///home/antigravity/assetdesk/backend/alembic/versions/0002_pgvector_kb_chunks.py)에서 생성한 인덱스 정의는 다음과 같습니다.

```sql
CREATE INDEX ix_kb_chunks_embedding_hnsw
ON kb_chunks USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

- **HNSW (Hierarchical Navigable Small World) vs. IVFFlat**:
  - `IVFFlat`은 먼저 데이터가 충분히 쌓인 뒤 클러스터링 학습을 거쳐 인덱스를 만들어야 하지만, **`HNSW`는 빈 테이블(마이그레이션 시점)에서도 즉시 생성**할 수 있고 검색 속도·재현율(Recall) 균형이 뛰어납니다.
- **`vector_cosine_ops`**: 코사인 거리 연산자(`<=>`, `0`에 가까울수록 유사)를 인덱스가 가속하도록 지정합니다. 텍스트 임베딩 검색의 표준 거리 척도입니다.
- **`m = 16`, `ef_construction = 64`**:
  - `m`: 각 노드가 그래프 계층당 연결할 최대 이웃 수 (클수록 정확도↑, 메모리·빌드 시간↑, 기본값 16).
  - `ef_construction`: 인덱스 구축 시 탐색할 후보 리스트 크기 (클수록 그래프 품질↑, 빌드 시간↑, 기본값 64).

---

## 5. ORM 타입 호환 (`with_variant`)과 API 키 보안

- **PostgreSQL ↔ SQLite 단위 테스트 양립 ([ops.py](file:///home/antigravity/assetdesk/backend/app/models/ops.py))**:
  - `EmbeddingVector = JSON().with_variant(Vector(768), "postgresql")`로 선언해, 운영 PostgreSQL에서는 네이티브 `vector(768)` 타입을 쓰면서도 기존 인메모리 SQLite(`aiosqlite`) 테스트 23건이 깨지지 않고 그대로 동작합니다.
- **시크릿 격리 ([.env.example](file:///home/antigravity/assetdesk/.env.example), [config.py](file:///home/antigravity/assetdesk/backend/app/core/config.py))**:
  - `.env.example`에는 키 이름(`GEMINI_API_KEY=`)만 비워 커밋하고, 실제 키는 `.gitignore`로 차단된 `.env`에만 보관합니다. 키가 비어 있으면 Day 3 이후 Mock 모드로 안전하게 동작합니다.
