import { NavLink, Outlet } from 'react-router-dom';
import {
  BookOpen,
  ClipboardList,
  KeyRound,
  Laptop,
  LayoutDashboard,
  LogOut,
  ShieldAlert,
  SlidersHorizontal,
  Ticket,
} from 'lucide-react';
import { NotificationBell } from '@/components/NotificationBell';
import { useAuth } from '@/features/auth/AuthContext';
import type { UserRole } from '@/features/auth/types';

interface NavItem {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
  roles: UserRole[];
}

const NAV_ITEMS: NavItem[] = [
  { to: '/', label: '워크스페이스 홈', icon: LayoutDashboard, roles: ['EMPLOYEE', 'AGENT', 'ADMIN'] },
  { to: '/tickets', label: 'IT 헬프데스크 티켓', icon: Ticket, roles: ['EMPLOYEE', 'AGENT', 'ADMIN'] },
  { to: '/assets', label: '하드웨어 자산', icon: Laptop, roles: ['EMPLOYEE', 'AGENT', 'ADMIN'] },
  { to: '/licenses', label: 'SaaS 라이선스', icon: KeyRound, roles: ['AGENT', 'ADMIN'] },
  { to: '/kb', label: '지식베이스 (FAQ)', icon: BookOpen, roles: ['EMPLOYEE', 'AGENT', 'ADMIN'] },
  { to: '/admin/sla', label: 'SLA · 공휴일 설정', icon: SlidersHorizontal, roles: ['ADMIN'] },
  { to: '/admin/audit-logs', label: '감사 로그 (Audit)', icon: ShieldAlert, roles: ['ADMIN'] },
];

const ROLE_LABELS: Record<UserRole, { text: string; className: string }> = {
  EMPLOYEE: { text: '일반 임직원', className: 'bg-sky-100 text-sky-800' },
  AGENT: { text: 'IT 담당자', className: 'bg-indigo-100 text-indigo-800' },
  ADMIN: { text: '관리자', className: 'bg-emerald-100 text-emerald-800' },
};

export function AppShell() {
  const { user, demoLogin, logout } = useAuth();
  if (!user) return null;

  const visibleNav = NAV_ITEMS.filter((item) => item.roles.includes(user.role));
  const roleMeta = ROLE_LABELS[user.role];

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 border-r border-slate-200 bg-white flex flex-col">
        <div className="h-16 px-5 flex items-center gap-2.5 border-b border-slate-200">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
            <ClipboardList className="h-4 w-4" />
          </span>
          <div>
            <p className="text-sm font-bold text-slate-900 leading-none">AssetDesk</p>
            <p className="text-[11px] text-slate-500 mt-0.5">ITSM + ITAM Console</p>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                    isActive
                      ? 'bg-indigo-50 text-indigo-700'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-200 space-y-3">
          <div className="rounded-lg bg-slate-50 p-3">
            <div className="flex items-center justify-between gap-2">
              <p className="text-sm font-semibold text-slate-900">{user.name}</p>
              <span className={`rounded px-1.5 py-0.5 text-[11px] font-semibold ${roleMeta.className}`}>
                {roleMeta.text}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5 truncate">
              {user.department?.name ?? '미배정'} · {user.job_title}
            </p>
          </div>

          <div className="space-y-1">
            <p className="text-[11px] font-semibold text-slate-400 uppercase px-1">
              데모 역할 빠른 전환
            </p>
            <div className="grid grid-cols-3 gap-1">
              {(['EMPLOYEE', 'AGENT', 'ADMIN'] as UserRole[]).map((role) => (
                <button
                  key={role}
                  type="button"
                  onClick={() => demoLogin(role)}
                  className={`rounded-md py-1 text-[11px] font-medium border transition cursor-pointer ${
                    user.role === role
                      ? 'border-indigo-500 bg-indigo-50 text-indigo-700'
                      : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  {role === 'EMPLOYEE' ? '임직원' : role === 'AGENT' ? '담당자' : '관리자'}
                </button>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={logout}
            className="w-full flex items-center justify-center gap-2 rounded-lg border border-slate-200 py-2 text-xs font-medium text-slate-600 hover:bg-slate-100 transition cursor-pointer"
          >
            <LogOut className="h-3.5 w-3.5" />
            로그아웃
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="h-14 border-b border-slate-200 bg-white px-6 flex items-center justify-between">
          <p className="text-xs font-medium text-slate-500">
            사내 IT 헬프데스크 &amp; 자산 통합 운영 플랫폼
          </p>
          <NotificationBell />
        </header>
        <main className="flex-1 p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
