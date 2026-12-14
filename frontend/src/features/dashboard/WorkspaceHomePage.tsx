import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  BookOpen,
  KeyRound,
  Laptop,
  RefreshCcw,
  Ticket,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from '@/features/auth/AuthContext';
import type { WorkspaceOverviewResponse } from '@/features/auth/types';
import { apiFetch } from '@/lib/api';

export function WorkspaceHomePage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const overviewQuery = useQuery({
    queryKey: ['workspace-overview', user?.id],
    queryFn: () => apiFetch<WorkspaceOverviewResponse>('/api/v1/workspace/overview'),
  });

  const resetMutation = useMutation({
    mutationFn: () => apiFetch('/api/v1/admin/demo-reset', { method: 'POST' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
    },
  });

  const data = overviewQuery.data;
  const isStaff = user?.role === 'AGENT' || user?.role === 'ADMIN';

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            안녕하세요, {user?.name}님
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            {isStaff
              ? '사내 IT 헬프데스크 운영 현황과 자산·라이선스 요약을 확인하세요.'
              : '내게 지급된 장비와 진행 중인 IT 요청 현황을 한눈에 확인할 수 있습니다.'}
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
          데모 시드 데이터가 초기 상태로 복구되었습니다.
        </div>
      )}

      {/* Personal Cards */}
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

      {/* Operations Cards (AGENT / ADMIN only) */}
      {isStaff && (
        <div className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            IT 운영팀 전체 현황 (RBAC: {user?.role})
          </h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              title="전체 미처리 티켓"
              value={data?.open_tickets_count ?? '-'}
              unit="건"
              icon={Ticket}
              accent="text-indigo-600 bg-indigo-50"
              to="/tickets"
            />
            <MetricCard
              title="긴급/높음(P1·P2) 티켓"
              value={data?.urgent_tickets_count ?? '-'}
              unit="건"
              icon={AlertTriangle}
              accent="text-rose-600 bg-rose-50"
              to="/tickets"
            />
            <MetricCard
              title="전체 하드웨어 (재고)"
              value={
                data?.total_assets_count !== null && data?.total_assets_count !== undefined
                  ? `${data.total_assets_count} (${data.in_stock_assets_count ?? 0})`
                  : '-'
              }
              unit="대"
              icon={Laptop}
              accent="text-sky-600 bg-sky-50"
              to="/assets"
            />
            <MetricCard
              title="관리 중인 SaaS 상품"
              value={data?.total_licenses_count ?? '-'}
              unit="종"
              icon={KeyRound}
              accent="text-amber-600 bg-amber-50"
              to="/licenses"
            />
          </div>
        </div>
      )}

      {/* Phase 0 Status Banner */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-900">Phase 0 기반 세팅 완료</h3>
          <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
            Ready for Phase 1
          </span>
        </div>
        <p className="mt-2 text-sm text-slate-600 leading-relaxed">
          PostgreSQL 전체 도메인 스키마(16개 테이블), Alembic 초기 마이그레이션, JWT Access/Refresh
          인증, 역할별 RBAC 스코핑, 3역할 원클릭 데모 로그인 및 시드 초기화가 활성화되어 있습니다.
          좌측 하단의 <strong>데모 역할 빠른 전환</strong> 버튼으로 임직원·IT담당자·관리자 간 권한
          차이를 바로 확인할 수 있습니다.
        </p>
      </div>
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
