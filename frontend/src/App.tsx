import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from '@/components/AppShell';
import { useAuth } from '@/features/auth/AuthContext';
import { LoginPage } from '@/features/auth/LoginPage';
import type { UserRole } from '@/features/auth/types';

const WorkspaceHomePage = lazy(() =>
  import('@/features/dashboard/WorkspaceHomePage').then((m) => ({ default: m.WorkspaceHomePage })),
);
const TicketsPage = lazy(() =>
  import('@/features/tickets/TicketsPage').then((m) => ({ default: m.TicketsPage })),
);
const TicketDetailPage = lazy(() =>
  import('@/features/tickets/TicketDetailPage').then((m) => ({ default: m.TicketDetailPage })),
);
const AssetsPage = lazy(() =>
  import('@/features/assets/AssetsPage').then((m) => ({ default: m.AssetsPage })),
);
const AssetDetailPage = lazy(() =>
  import('@/features/assets/AssetDetailPage').then((m) => ({ default: m.AssetDetailPage })),
);
const LicensesPage = lazy(() =>
  import('@/features/licenses/LicensesPage').then((m) => ({ default: m.LicensesPage })),
);
const KbPage = lazy(() => import('@/features/kb/KbPage').then((m) => ({ default: m.KbPage })));
const SlaAdminPage = lazy(() =>
  import('@/features/admin/SlaAdminPage').then((m) => ({ default: m.SlaAdminPage })),
);
const AuditLogsPage = lazy(() =>
  import('@/features/admin/AuditLogsPage').then((m) => ({ default: m.AuditLogsPage })),
);

function RoleGuard({ roles, children }: { roles: UserRole[]; children: React.ReactNode }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (!roles.includes(user.role)) return <Navigate to="/" replace />;
  return <>{children}</>;
}

function PageLoader() {
  return (
    <div className="py-16 text-center text-sm text-slate-400">화면을 불러오는 중입니다...</div>
  );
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
    <Suspense fallback={<PageLoader />}>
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
    </Suspense>
  );
}
