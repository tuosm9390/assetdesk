import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  KeyRound,
  Laptop,
  RefreshCcw,
  Ticket,
  Wallet,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { formatKrw } from '@/features/assets/types';
import { useAuth } from '@/features/auth/AuthContext';
import type { WorkspaceOverviewResponse } from '@/features/auth/types';
import type { DashboardSummary } from '@/features/kb/types';
import { apiFetch } from '@/lib/api';

const PIE_COLORS = ['#10b981', '#0ea5e9', '#f59e0b', '#f43f5e', '#94a3b8'];

export function WorkspaceHomePage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isStaff = user?.role === 'AGENT' || user?.role === 'ADMIN';

  const overviewQuery = useQuery({
    queryKey: ['workspace-overview', user?.id],
    queryFn: () => apiFetch<WorkspaceOverviewResponse>('/api/v1/workspace/overview'),
  });

  const dashboardQuery = useQuery({
    queryKey: ['dashboard-summary', user?.id],
    queryFn: () => apiFetch<DashboardSummary>('/api/v1/dashboard/summary'),
    enabled: isStaff,
  });

  const resetMutation = useMutation({
    mutationFn: () => apiFetch('/api/v1/admin/demo-reset', { method: 'POST' }),
    onSuccess: () => {
      queryClient.invalidateQueries();
    },
  });

  const data = overviewQuery.data;
  const dash = dashboardQuery.data;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">안녕하세요, {user?.name}님</h1>
          <p className="mt-1 text-sm text-slate-500">
            {isStaff
              ? '사내 IT 헬프데스크 SLA 성과, 자산 가동률 및 만료 임박 리스크를 실시간으로 모니터링하세요.'
              : '내게 지급된 장비와 진행 중인 IT 요청, 셀프서비스 가이드를 한눈에 확인하세요.'}
          </p>
        </div>

        {user?.role === 'ADMIN' && (
          <button
            type="button"
            disabled={resetMutation.isPending}
            onClick={() => resetMutation.mutate()}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60 transition cursor-pointer"
          >
            <RefreshCcw className={`h-4 w-4 ${resetMutation.isPending ? 'animate-spin' : ''}`} />
            {resetMutation.isPending ? '초기화 중...' : '데모 데이터 초기화'}
          </button>
        )}
      </div>

      {resetMutation.isSuccess && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          데모 시드 데이터가 초기 시나리오로 복구되었습니다.
        </div>
      )}

      {/* Employee Personal Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          title="내 보유 하드웨어"
          value={data?.my_assets_count ?? '-'}
          unit="대"
          icon={Laptop}
          accent="text-sky-600 bg-sky-50"
          to="/assets"
        />
        <MetricCard
          title="내 할당 SaaS 라이선스"
          value={data?.my_licenses_count ?? '-'}
          unit="개"
          icon={KeyRound}
          accent="text-violet-600 bg-violet-50"
          to={isStaff ? '/licenses' : '/assets'}
        />
        <MetricCard
          title="내 진행 중 IT 요청"
          value={data?.my_open_tickets_count ?? '-'}
          unit="건"
          icon={Ticket}
          accent="text-indigo-600 bg-indigo-50"
          to="/tickets"
        />
        <MetricCard
          title="지식베이스 가이드"
          value={data?.kb_articles_count ?? '-'}
          unit="건"
          icon={BookOpen}
          accent="text-emerald-600 bg-emerald-50"
          to="/kb"
        />
      </div>

      {/* Staff Operations Analytics Dashboard */}
      {isStaff && dash && (
        <div className="space-y-6">
          <div className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              IT 운영 핵심 성과 지표 (KPI)
            </h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <MetricCard
                title="미처리 티켓 (긴급 P1·P2)"
                value={`${dash.open_tickets} (${dash.urgent_open_tickets})`}
                unit="건"
                icon={Ticket}
                accent="text-indigo-600 bg-indigo-50"
                to="/tickets"
              />
              <MetricCard
                title="SLA 준수율"
                value={dash.sla_compliance_rate}
                unit="%"
                icon={CheckCircle2}
                accent="text-emerald-600 bg-emerald-50"
                to="/tickets"
              />
              <MetricCard
                title="하드웨어 자산 가동률"
                value={dash.asset_utilization_rate}
                unit="%"
                icon={Laptop}
                accent="text-sky-600 bg-sky-50"
                to="/assets"
              />
              <MetricCard
                title="월간 SaaS 구독 비용"
                value={formatKrw(dash.monthly_saas_cost).replace('원', '')}
                unit="원"
                icon={Wallet}
                accent="text-amber-600 bg-amber-50"
                to="/licenses"
              />
            </div>
          </div>

          {/* Recharts Charts */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="text-sm font-bold text-slate-900 mb-4">카테고리별 IT 문의 분포</h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dash.tickets_by_category}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="value" name="티켓 수" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <h3 className="text-sm font-bold text-slate-900 mb-4">하드웨어 자산 상태 분포</h3>
              <div className="h-60 flex items-center">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={dash.assets_by_status.filter((a) => a.value > 0)}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={52}
                      outerRadius={84}
                      paddingAngle={3}
                    >
                      {dash.assets_by_status
                        .filter((a) => a.value > 0)
                        .map((entry, idx) => (
                          <Cell key={entry.key} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                        ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
                <div className="space-y-2 text-xs pr-4 shrink-0">
                  {dash.assets_by_status.map((item, idx) => (
                    <div key={item.key} className="flex items-center gap-2">
                      <span
                        className="h-2.5 w-2.5 rounded-full"
                        style={{ backgroundColor: PIE_COLORS[idx % PIE_COLORS.length] }}
                      />
                      <span className="text-slate-600">{item.name}</span>
                      <span className="font-bold text-slate-900">{item.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* Expiring Alerts */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-500" />
                30일 이내 보증 만료 하드웨어 ({dash.expiring_warranties.length}건)
              </h3>
              {dash.expiring_warranties.length === 0 ? (
                <p className="text-xs text-slate-400">30일 이내 보증 만료 예정 장비가 없습니다.</p>
              ) : (
                <ul className="divide-y divide-slate-100 text-xs">
                  {dash.expiring_warranties.map((a) => (
                    <li key={a.id} className="py-2.5 flex items-center justify-between gap-2">
                      <Link to={`/assets/${a.id}`} className="font-semibold text-slate-800 hover:text-indigo-600">
                        <span className="font-mono text-indigo-600 mr-2">{a.asset_tag}</span>
                        {a.name}
                      </Link>
                      <span className="rounded bg-amber-100 px-2 py-0.5 font-semibold text-amber-800">
                        D-{a.days_left} ({a.warranty_expires_at})
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-rose-500" />
                30일 이내 갱신 임박 SaaS 라이선스 ({dash.expiring_licenses.length}건)
              </h3>
              {dash.expiring_licenses.length === 0 ? (
                <p className="text-xs text-slate-400">30일 이내 갱신 임박 라이선스가 없습니다.</p>
              ) : (
                <ul className="divide-y divide-slate-100 text-xs">
                  {dash.expiring_licenses.map((l) => (
                    <li key={l.id} className="py-2.5 flex items-center justify-between gap-2">
                      <Link to="/licenses" className="font-semibold text-slate-800 hover:text-indigo-600">
                        {l.name}
                        <span className="ml-2 font-normal text-slate-400">
                          ({l.used_seats}/{l.total_seats}석)
                        </span>
                      </Link>
                      <span className="rounded bg-rose-100 px-2 py-0.5 font-semibold text-rose-800">
                        D-{l.days_left} ({l.renewal_date})
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function MetricCard({
  title,
  value,
  unit,
  icon: Icon,
  accent,
  to,
}: {
  title: string;
  value: number | string;
  unit: string;
  icon: typeof Laptop;
  accent: string;
  to: string;
}) {
  return (
    <Link
      to={to}
      className="rounded-xl border border-slate-200 bg-white p-5 hover:border-indigo-300 transition block"
    >
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-slate-500">{title}</p>
        <span className={`rounded-lg p-2 ${accent}`}>
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <p className="mt-3 text-2xl font-bold text-slate-900">
        {value}
        <span className="ml-1 text-sm font-normal text-slate-500">{unit}</span>
      </p>
    </Link>
  );
}
