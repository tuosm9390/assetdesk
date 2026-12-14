import { useState, type FormEvent } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Laptop, ShieldCheck, Ticket, UserCheck } from 'lucide-react';
import { useAuth } from '@/features/auth/AuthContext';
import type { DemoAccountsResponse, UserRole } from '@/features/auth/types';
import { apiFetch, ApiError } from '@/lib/api';

const ROLE_STYLES: Record<UserRole, { badge: string; accent: string }> = {
  EMPLOYEE: {
    badge: 'bg-sky-100 text-sky-800',
    accent: 'hover:border-sky-400 hover:bg-sky-50/60',
  },
  AGENT: {
    badge: 'bg-indigo-100 text-indigo-800',
    accent: 'hover:border-indigo-400 hover:bg-indigo-50/60',
  },
  ADMIN: {
    badge: 'bg-emerald-100 text-emerald-800',
    accent: 'hover:border-emerald-400 hover:bg-emerald-50/60',
  },
};

export function LoginPage() {
  const { login, demoLogin } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [pendingRole, setPendingRole] = useState<UserRole | 'FORM' | null>(null);

  const demoQuery = useQuery({
    queryKey: ['demo-accounts'],
    queryFn: () => apiFetch<DemoAccountsResponse>('/api/v1/auth/demo-accounts', { skipAuthRetry: true }),
  });

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setPendingRole('FORM');
    try {
      await login(email, password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '로그인에 실패했습니다.');
    } finally {
      setPendingRole(null);
    }
  };

  const handleDemoLogin = async (role: UserRole) => {
    setError(null);
    setPendingRole(role);
    try {
      await demoLogin(role);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '데모 로그인에 실패했습니다.');
    } finally {
      setPendingRole(null);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 grid lg:grid-cols-2">
      {/* Left Hero */}
      <div className="hidden lg:flex flex-col justify-between bg-slate-900 text-white p-12">
        <div>
          <div className="inline-flex items-center gap-2.5 text-lg font-semibold tracking-tight">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500 text-white">
              <Laptop className="h-5 w-5" />
            </span>
            AssetDesk
          </div>
          <h1 className="mt-12 text-4xl font-bold leading-tight tracking-tight">
            사내 IT 헬프데스크와
            <br />
            자산 관리를 한 곳에서.
          </h1>
          <p className="mt-4 max-w-md text-slate-300 leading-relaxed">
            장애 티켓 처리, 영업시간 기준 SLA 추적, 하드웨어 지급·회수, SaaS 라이선스 시트 관리,
            입·퇴사 체크리스트 자동화까지 하나의 통합 워크플로우로 운영하세요.
          </p>
        </div>

        <div className="grid grid-cols-3 gap-4 border-t border-slate-800 pt-8 text-sm">
          <div className="space-y-1">
            <Ticket className="h-4 w-4 text-indigo-400" />
            <p className="font-medium text-white">ITSM + SLA</p>
            <p className="text-xs text-slate-400">영업시간 기준 SLA &amp; 일시정지</p>
          </div>
          <div className="space-y-1">
            <Laptop className="h-4 w-4 text-sky-400" />
            <p className="font-medium text-white">ITAM 통합</p>
            <p className="text-xs text-slate-400">하드웨어 + SaaS 시트 추적</p>
          </div>
          <div className="space-y-1">
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
            <p className="font-medium text-white">RBAC &amp; Audit</p>
            <p className="text-xs text-slate-400">역할 스코핑 &amp; 변경 이력</p>
          </div>
        </div>
      </div>

      {/* Right Auth Panel */}
      <div className="flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md space-y-8">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
              Internal IT Operations Platform
            </p>
            <h2 className="mt-1 text-2xl font-bold text-slate-900">AssetDesk 로그인</h2>
            <p className="mt-1 text-sm text-slate-500">
              데모 역할 버튼으로 가입 없이 모든 권한 화면을 바로 체험할 수 있습니다.
            </p>
          </div>

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </div>
          )}

          {demoQuery.data?.demo_mode && (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <UserCheck className="h-4 w-4 text-indigo-600" />
                원클릭 데모 역할 체험
              </div>
              <div className="grid gap-2.5">
                {demoQuery.data.accounts.map((acc) => {
                  const style = ROLE_STYLES[acc.role];
                  const isBusy = pendingRole === acc.role;
                  return (
                    <button
                      key={acc.role}
                      type="button"
                      disabled={pendingRole !== null}
                      onClick={() => handleDemoLogin(acc.role)}
                      className={`w-full rounded-xl border border-slate-200 bg-white p-3.5 text-left transition ${style.accent} disabled:opacity-60 cursor-pointer`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className={`rounded-md px-2 py-0.5 text-xs font-semibold ${style.badge}`}>
                            {acc.label}
                          </span>
                          <span className="text-sm font-semibold text-slate-900">
                            {acc.name}
                          </span>
                          <span className="text-xs text-slate-500">· {acc.department}</span>
                        </div>
                        <span className="text-xs font-medium text-indigo-600">
                          {isBusy ? '로그인 중...' : '체험 →'}
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs text-slate-600">{acc.description}</p>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          <div className="relative">
            <div className="absolute inset-0 flex items-center">
              <span className="w-full border-t border-slate-200" />
            </div>
            <div className="relative flex justify-center text-xs uppercase">
              <span className="bg-slate-50 px-2 text-slate-400">또는 이메일 로그인</span>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700" htmlFor="email">
                사내 이메일
              </label>
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="employee@assetdesk.demo"
                className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm shadow-xs focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700" htmlFor="password">
                비밀번호
              </label>
              <input
                id="password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="demo1234!"
                className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm shadow-xs focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>

            <button
              type="submit"
              disabled={pendingRole !== null}
              className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60 transition cursor-pointer"
            >
              {pendingRole === 'FORM' ? '로그인 중...' : '이메일로 로그인'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
