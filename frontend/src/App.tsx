import { Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from '@/components/AppShell';
import { PhasePlaceholderPage } from '@/components/PhasePlaceholderPage';
import { useAuth } from '@/features/auth/AuthContext';
import { LoginPage } from '@/features/auth/LoginPage';
import type { UserRole } from '@/features/auth/types';
import { WorkspaceHomePage } from '@/features/dashboard/WorkspaceHomePage';

function RoleGuard({ roles, children }: { roles: UserRole[]; children: React.ReactNode }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (!roles.includes(user.role)) return <Navigate to="/" replace />;
  return <>{children}</>;
}

export function App() {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        세션을 확인하는 중입니다...
      </div>
    );
  }

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <LoginPage />} />
      <Route element={user ? <AppShell /> : <Navigate to="/login" replace />}>
        <Route path="/" element={<WorkspaceHomePage />} />
        <Route
          path="/tickets"
          element={
            <PhasePlaceholderPage
              phase="Phase 2 ~ 3"
              title="IT 헬프데스크 티켓"
              description="티켓-자산 연동, 리스트/칸반 뷰, 공개 댓글·내부 메모 분리, 영업시간 기준 SLA 및 입·퇴사 체크리스트 자동화가 구현될 영역입니다."
            />
          }
        />
        <Route
          path="/assets"
          element={
            <PhasePlaceholderPage
              phase="Phase 1"
              title="하드웨어 자산 관리"
              description="하드웨어 CRUD, 다중 필터 검색, Row Lock 기반 지급·회수 트랜잭션, QR 자산 라벨 및 CSV 대장 내보내기가 구현될 영역입니다."
            />
          }
        />
        <Route
          path="/licenses"
          element={
            <RoleGuard roles={['AGENT', 'ADMIN']}>
              <PhasePlaceholderPage
                phase="Phase 1"
                title="SaaS 라이선스 관리"
                description="시트 풀 기반 라이선스 할당/회수, 초과 발급 방지 잠금, 갱신일 임박 경고가 구현될 영역입니다."
              />
            </RoleGuard>
          }
        />
        <Route
          path="/kb"
          element={
            <PhasePlaceholderPage
              phase="Phase 4"
              title="지식베이스 (FAQ)"
              description="사내 IT 문제 해결 가이드 검색 및 티켓 작성 시 관련 문서 실시간 추천이 구현될 영역입니다."
            />
          }
        />
        <Route
          path="/admin/sla"
          element={
            <RoleGuard roles={['ADMIN']}>
              <PhasePlaceholderPage
                phase="Phase 3"
                title="SLA 정책 및 공휴일 관리"
                description="우선순위(P1~P4)별 최초 응답·해결 목표 시간과 영업시간 제외 공휴일을 설정하는 관리자 화면입니다."
              />
            </RoleGuard>
          }
        />
        <Route
          path="/admin/audit-logs"
          element={
            <RoleGuard roles={['ADMIN']}>
              <PhasePlaceholderPage
                phase="Phase 4"
                title="감사 로그 (Audit Log)"
                description="자산 배정·회수, 라이선스 할당, 티켓 상태 변경 전/후 JSON 스냅샷을 추적하는 관리자 화면입니다."
              />
            </RoleGuard>
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
