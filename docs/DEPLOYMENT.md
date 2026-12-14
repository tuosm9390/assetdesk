# AssetDesk 클라우드 무료·저비용 배포 가이드

AssetDesk는 다음 4개 서비스의 무료 티어 조합으로 월 비용 0원에 상시 포트폴리오 데모를 운영할 수 있도록 설계되어 있습니다.

- **PostgreSQL 16**: [Neon](https://neon.tech) 또는 [Supabase](https://supabase.com)
- **Backend (FastAPI)**: [Render](https://render.com) (루트 `render.yaml` 블루프린트 포함) 또는 Railway
- **Object Storage (첨부파일)**: [Cloudflare R2](https://developers.cloudflare.com/r2/) (S3 호환, 월 10GB 무료)
- **Frontend (React SPA)**: [Vercel](https://vercel.com) (`frontend/vercel.json` `/api/*` 프록시 포함)

---

## 1단계: PostgreSQL 생성 (Neon 예시)
1. Neon에서 새 프로젝트(`assetdesk`)를 생성합니다.
2. Connection String을 복사한 뒤 드라이버 프리픽스를 `postgresql+asyncpg://`로 맞춥니다.
   ```text
   postgresql+asyncpg://<user>:<password>@<host>/<dbname>?ssl=require
   ```

## 2단계: Cloudflare R2 버킷 생성 (선택 — 첨부파일 영속화)
1. Cloudflare Dashboard → R2 → 버킷 `assetdesk-uploads` 생성.
2. API Token 발급 (`Object Read & Write` 권한) 후 아래 4개 값을 확보합니다.
   - `S3_BUCKET_NAME=assetdesk-uploads`
   - `S3_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com`
   - `S3_ACCESS_KEY_ID=<key_id>`
   - `S3_SECRET_ACCESS_KEY=<secret>`
   - `S3_REGION=auto`
> 참고: 첨부파일 영속화가 당장 필요하지 않다면 `STORAGE_BACKEND=local`로 먼저 배포해도 정상 동작합니다(컨테이너 재기동 시 임시 파일은 초기화됨).

## 3단계: FastAPI 백엔드 배포 (Render)
1. Render에서 **New → Blueprint**를 선택하고 이 GitHub 저장소를 연결하면 루트의 `render.yaml`이 자동 인식됩니다.
2. 필수 환경변수를 입력합니다.
   - `DATABASE_URL`: 1단계에서 준비한 `postgresql+asyncpg://...` URL
   - `COOKIE_SECURE=true`
   - `DEMO_MODE=true` (포트폴리오 원클릭 데모 및 초기화 활성화)
   - `CORS_ORIGINS=https://<your-vercel-domain>.vercel.app`
   - (선택) `SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...`
3. 배포 시 `Dockerfile`이 자동으로 `alembic upgrade head`를 실행한 뒤 Uvicorn을 기동하고, 빈 DB면 데모 시드 데이터를 자동 채웁니다.
4. `https://<your-render-host>.onrender.com/health`에서 `{"status":"ok"}` 응답을 확인합니다.

## 4단계: React 프론트엔드 배포 (Vercel)
1. `frontend/vercel.json`의 `destination` 주소를 3단계에서 발급된 실제 Render 도메인으로 수정합니다.
   ```json
   {
     "rewrites": [
       {
         "source": "/api/:path*",
         "destination": "https://<your-render-host>.onrender.com/api/:path*"
       },
       {
         "source": "/(.*)",
         "destination": "/index.html"
       }
     ]
   }
   ```
2. Vercel에서 저장소를 Import하고 **Root Directory**를 `frontend`로 지정한 뒤 Deploy합니다.
3. 발급된 Vercel URL로 접속해 `일반 임직원 / IT 담당자 / 관리자` 원클릭 데모 로그인과 모든 기능을 최종 점검합니다.

## 주의사항 (무료 티어 콜드 스타트)
- Render 무료 티어는 15분간 요청이 없으면 슬립 상태에 들어갑니다. 첫 접속 시 20~40초 정도 깨어나는 시간이 걸릴 수 있으므로, 포트폴리오 제출·면접 직전에 `/health`를 한 번 열어 워밍업해 두면 쾌적하게 시연할 수 있습니다.
