import { Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from '@/components/AppShell';
import { AuditLogsPage } from '@/features/admin/AuditLogsPage';
import { SlaAdminPage } from '@/features/admin/SlaAdminPage';
import { AssetDetailPage } from '@/features/assets/AssetDetailPage';
import { AssetsPage } from '@/features/assets/AssetsPage';
import { useAuth } from '@/features/auth/AuthContext';
import { LoginPage } from '@/features/auth/LoginPage';
import type { UserRole } from '@/features/auth/types';
import { WorkspaceHomePage } from '@/features/dashboard/WorkspaceHomePage';
import { KbPage } from '@/features/kb/KbPage';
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
        <Route path="/kb" element={<KbPage />} />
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
              <AuditLogsPage />
            </RoleGuard>
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
