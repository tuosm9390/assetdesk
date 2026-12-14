import { Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from '@/components/AppShell';
import { PhasePlaceholderPage } from '@/components/PhasePlaceholderPage';
import { SlaAdminPage } from '@/features/admin/SlaAdminPage';
import { AssetDetailPage } from '@/features/assets/AssetDetailPage';
import { AssetsPage } from '@/features/assets/AssetsPage';
import { useAuth } from '@/features/auth/AuthContext';
import { LoginPage } from '@/features/auth/LoginPage';
import type { UserRole } from '@/features/auth/types';
import { WorkspaceHomePage } from '@/features/dashboard/WorkspaceHomePage';
import { LicensesPage } from '@/features/licenses/LicensesPage';
import { TicketDetailPage } from '@/features/tickets/TicketDetailPage';
import { TicketsPage } from '@/features/tickets/TicketsPage';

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
        <Route path="/tickets" element={<TicketsPage />} />
        <Route path="/tickets/:id" element={<TicketDetailPage />} />
        <Route path="/assets" element={<AssetsPage />} />
        <Route path="/assets/:id" element={<AssetDetailPage />} />
        <Route
          path="/licenses"
          element={
            <RoleGuard roles={['AGENT', 'ADMIN']}>
              <LicensesPage />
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
              <SlaAdminPage />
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
