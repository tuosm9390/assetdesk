import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  Download,
  KeyRound,
  Plus,
  Search,
  UserMinus,
  UserPlus,
  Users,
  Wallet,
  X,
} from 'lucide-react';
import { formatKrw } from '@/features/assets/types';
import type { UserSummary } from '@/features/auth/types';
import {
  LICENSE_STATUS_META,
  type BillingCycle,
  type LicenseListSummary,
  type LicenseStatus,
  type LicenseType,
  type SoftwareLicense,
  type SoftwareLicenseDetail,
} from '@/features/licenses/types';
import { apiDownload, apiFetch, ApiError } from '@/lib/api';

export function LicensesPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState<LicenseStatus | ''>('');
  const [keyword, setKeyword] = useState('');
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const params = new URLSearchParams();
  if (statusFilter) params.set('status', statusFilter);
  if (keyword.trim()) params.set('keyword', keyword.trim());

  const listQuery = useQuery({
    queryKey: ['licenses', statusFilter, keyword],
    queryFn: () => apiFetch<LicenseListSummary>(`/api/v1/licenses?${params.toString()}`),
  });

  const usersQuery = useQuery({
    queryKey: ['users'],
    queryFn: () => apiFetch<UserSummary[]>('/api/v1/users'),
  });

  const handleExportCsv = async () => {
    setError(null);
    try {
      await apiDownload(
        `/api/v1/licenses/export/csv?${params.toString()}`,
        'assetdesk_software_licenses.csv',
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'CSV 다운로드에 실패했습니다.');
    }
  };

  const summary = listQuery.data;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">SaaS · 소프트웨어 라이선스 관리</h1>
          <p className="mt-1 text-sm text-slate-500">
            시트 풀 점유율, 월간 구독 비용, 갱신일 임박 라이선스와 임직원 시트 할당/회수를 관리합니다.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            <Download className="h-4 w-4" />
            CSV 내보내기
          </button>
          <button
            type="button"
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            신규 라이선스 등록
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* KPI Summary */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <SummaryCard
          label="관리 중인 SaaS 상품"
          value={`${summary?.total_licenses ?? 0}종`}
          icon={KeyRound}
          accent="bg-indigo-50 text-indigo-600"
        />
        <SummaryCard
          label="전체 시트 점유율"
          value={`${summary?.used_seats ?? 0} / ${summary?.total_seats ?? 0}석`}
          icon={Users}
          accent="bg-sky-50 text-sky-600"
        />
        <SummaryCard
          label="30일 이내 갱신 임박"
          value={`${summary?.expiring_soon_count ?? 0}건`}
          icon={AlertTriangle}
          accent="bg-amber-50 text-amber-600"
        />
        <SummaryCard
          label="월간 추정 구독 비용"
          value={formatKrw(summary?.monthly_total_cost ?? 0)}
          icon={Wallet}
          accent="bg-emerald-50 text-emerald-600"
        />
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="소프트웨어명, 벤더, 플랜 검색..."
            className="w-full rounded-lg border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value as LicenseStatus | '')}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="">전체 상태</option>
          {(Object.keys(LICENSE_STATUS_META) as LicenseStatus[]).map((st) => (
            <option key={st} value={st}>
              {LICENSE_STATUS_META[st].label}
            </option>
          ))}
        </select>
      </div>

      {/* License Cards Grid */}
      {listQuery.isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-400">
          라이선스 목록을 불러오는 중...
        </div>
      ) : summary?.items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-400">
          조건에 맞는 라이선스가 없습니다.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {summary?.items.map((lic) => {
            const meta = LICENSE_STATUS_META[lic.status];
            const ratio = lic.total_seats > 0 ? Math.min((lic.used_seats / lic.total_seats) * 100, 100) : 0;
            return (
              <div
                key={lic.id}
                className="rounded-xl border border-slate-200 bg-white p-5 flex flex-col justify-between gap-4 hover:border-indigo-300 transition"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="text-base font-bold text-slate-900">{lic.name}</h3>
                      <p className="text-xs text-slate-500">
                        {lic.vendor || '벤더 미상'} · {lic.plan_name || '기본 플랜'}
                      </p>
                    </div>
                    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${meta.badge}`}>
                      {meta.label}
                    </span>
                  </div>

                  {/* Seat Usage Bar */}
                  <div className="mt-4 space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-slate-600">
                        시트 사용: <strong className="text-slate-900">{lic.used_seats}</strong> /{' '}
                        {lic.total_seats}석
                      </span>
                      <span className="text-slate-500">잔여 {lic.available_seats}석</span>
                    </div>
                    <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          ratio >= 90 ? 'bg-rose-500' : ratio >= 70 ? 'bg-amber-500' : 'bg-indigo-600'
                        }`}
                        style={{ width: `${ratio}%` }}
                      />
                    </div>
                  </div>

                  <dl className="mt-4 grid grid-cols-2 gap-3 text-xs border-t border-slate-100 pt-3">
                    <div>
                      <dt className="text-slate-400">월 추정 비용</dt>
                      <dd className="mt-0.5 font-semibold text-slate-800">
                        {formatKrw(lic.monthly_cost_estimate)}
                        <span className="ml-1 font-normal text-slate-400">
                          ({lic.billing_cycle === 'ANNUAL' ? '연 결제' : '월 결제'})
                        </span>
                      </dd>
                    </div>
                    <div>
                      <dt className="text-slate-400">다음 갱신일</dt>
                      <dd className="mt-0.5 font-semibold text-slate-800">
                        {lic.renewal_date ?? '미설정'}
                        {lic.days_until_renewal !== null && (
                          <span
                            className={`ml-1.5 ${
                              lic.days_until_renewal <= 30 ? 'text-amber-700' : 'text-slate-400'
                            }`}
                          >
                            (D{lic.days_until_renewal >= 0 ? `-${lic.days_until_renewal}` : `+${Math.abs(lic.days_until_renewal)}`})
                          </span>
                        )}
                      </dd>
                    </div>
                  </dl>
                </div>

                <div className="flex items-center justify-between border-t border-slate-100 pt-3">
                  <p className="text-xs text-slate-500 truncate max-w-[65%]">{lic.notes || '메모 없음'}</p>
                  <button
                    type="button"
                    onClick={() => setSelectedId(lic.id)}
                    className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 cursor-pointer"
                  >
                    시트 할당 / 관리
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {showCreateModal && (
        <CreateLicenseModal
          onClose={() => setShowCreateModal(false)}
          onSuccess={() => {
            setShowCreateModal(false);
            queryClient.invalidateQueries({ queryKey: ['licenses'] });
            queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
          }}
        />
      )}

      {selectedId !== null && (
        <LicenseDetailModal
          licenseId={selectedId}
          users={usersQuery.data ?? []}
          onClose={() => setSelectedId(null)}
          onMutated={() => {
            queryClient.invalidateQueries({ queryKey: ['licenses'] });
            queryClient.invalidateQueries({ queryKey: ['license-detail', selectedId] });
            queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
          }}
        />
      )}
    </div>
  );
}

function SummaryCard({
  label,
  value,
  icon: Icon,
  accent,
}: {
  label: string;
  value: string;
  icon: typeof KeyRound;
  accent: string;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-slate-500">{label}</p>
        <span className={`rounded-lg p-2 ${accent}`}>
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <p className="mt-2.5 text-xl font-bold text-slate-900">{value}</p>
    </div>
  );
}

function CreateLicenseModal({
  onClose,
  onSuccess,
}: {
  onClose: () => void;
  onSuccess: () => void;
}) {
  const [form, setForm] = useState({
    name: '',
    vendor: '',
    plan_name: '',
    license_type: 'SEAT_BASED' as LicenseType,
    total_seats: '10',
    cost_per_seat: '20000',
    billing_cycle: 'ANNUAL' as BillingCycle,
    renewal_date: '',
    notes: '',
  });
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch<SoftwareLicense>('/api/v1/licenses', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          total_seats: Number(form.total_seats) || 1,
          cost_per_seat: Number(form.cost_per_seat) || 0,
          renewal_date: form.renewal_date || null,
        }),
      }),
    onSuccess,
    onError: (err) => setError(err instanceof ApiError ? err.message : '등록에 실패했습니다.'),
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    mutation.mutate();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-lg rounded-2xl bg-white shadow-xl border border-slate-200 overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <h3 className="text-base font-bold text-slate-900">신규 SaaS 라이선스 등록</h3>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-slate-600 cursor-pointer">
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">소프트웨어명 *</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="Slack Business+"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">벤더</label>
              <input
                value={form.vendor}
                onChange={(e) => setForm({ ...form, vendor: e.target.value })}
                placeholder="Salesforce / Slack"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">플랜명</label>
              <input
                value={form.plan_name}
                onChange={(e) => setForm({ ...form, plan_name: e.target.value })}
                placeholder="Business+"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">총 시트 수 *</label>
              <input
                type="number"
                min={1}
                required
                value={form.total_seats}
                onChange={(e) => setForm({ ...form, total_seats: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">결제 주기</label>
              <select
                value={form.billing_cycle}
                onChange={(e) => setForm({ ...form, billing_cycle: e.target.value as BillingCycle })}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="MONTHLY">월 결제</option>
                <option value="ANNUAL">연 결제</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">시트당 단가 (원)</label>
              <input
                type="number"
                min={0}
                value={form.cost_per_seat}
                onChange={(e) => setForm({ ...form, cost_per_seat: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">다음 갱신일</label>
              <input
                type="date"
                value={form.renewal_date}
                onChange={(e) => setForm({ ...form, renewal_date: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">메모</label>
            <textarea
              rows={2}
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-3.5 py-2 text-sm font-medium text-slate-700 cursor-pointer"
            >
              취소
            </button>
            <button
              type="submit"
              disabled={mutation.isPending}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
            >
              {mutation.isPending ? '등록 중...' : '등록'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function LicenseDetailModal({
  licenseId,
  users,
  onClose,
  onMutated,
}: {
  licenseId: number;
  users: UserSummary[];
  onClose: () => void;
  onMutated: () => void;
}) {
  const [selectedUserId, setSelectedUserId] = useState('');
  const [note, setNote] = useState('');
  const [error, setError] = useState<string | null>(null);

  const detailQuery = useQuery({
    queryKey: ['license-detail', licenseId],
    queryFn: () => apiFetch<SoftwareLicenseDetail>(`/api/v1/licenses/${licenseId}`),
  });

  const assignMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/api/v1/licenses/${licenseId}/assign`, {
        method: 'POST',
        body: JSON.stringify({ user_id: Number(selectedUserId), note }),
      }),
    onSuccess: () => {
      setError(null);
      setSelectedUserId('');
      setNote('');
      onMutated();
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : '시트 할당에 실패했습니다.'),
  });

  const revokeMutation = useMutation({
    mutationFn: (userId: number) =>
      apiFetch(`/api/v1/licenses/${licenseId}/revoke`, {
        method: 'POST',
        body: JSON.stringify({ user_id: userId, note: '관리 콘솔에서 시트 회수' }),
      }),
    onSuccess: () => {
      setError(null);
      onMutated();
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : '시트 회수에 실패했습니다.'),
  });

  const lic = detailQuery.data;
  const activeAssignments = lic?.assignments.filter((a) => !a.revoked_at) ?? [];
  const activeUserIds = new Set(activeAssignments.map((a) => a.user_id));
  const assignableUsers = users.filter((u) => !activeUserIds.has(u.id));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-2xl max-h-[85vh] flex flex-col rounded-2xl bg-white shadow-xl border border-slate-200 overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h3 className="text-base font-bold text-slate-900">
              {lic?.name ?? '라이선스 시트 관리'}
            </h3>
            {lic && (
              <p className="text-xs text-slate-500">
                사용 중 {lic.used_seats} / 총 {lic.total_seats}석 (잔여 {lic.available_seats}석)
              </p>
            )}
          </div>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-slate-600 cursor-pointer">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-5 space-y-5 overflow-y-auto">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          {/* Quick Seat Assign Form */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!selectedUserId) return;
              assignMutation.mutate();
            }}
            className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3"
          >
            <p className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
              <UserPlus className="h-3.5 w-3.5 text-indigo-600" />
              신규 시트 할당
            </p>
            <div className="grid sm:grid-cols-2 gap-2.5">
              <select
                value={selectedUserId}
                onChange={(e) => setSelectedUserId(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">할당할 임직원 선택...</option>
                {assignableUsers.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name} ({u.department?.name ?? '미배정'})
                  </option>
                ))}
              </select>
              <input
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="할당 사유 (선택)"
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={!selectedUserId || assignMutation.isPending || (lic?.available_seats ?? 0) <= 0}
                className="rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50 cursor-pointer"
              >
                {assignMutation.isPending ? '할당 중...' : '시트 할당'}
              </button>
            </div>
          </form>

          {/* Active Seat Holders */}
          <div className="space-y-2.5">
            <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
              현재 시트 보유자 ({activeAssignments.length}명)
            </h4>
            {activeAssignments.length === 0 ? (
              <p className="text-sm text-slate-400">할당된 사용자가 없습니다.</p>
            ) : (
              <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                {activeAssignments.map((a) => (
                  <li key={a.id} className="flex items-center justify-between gap-3 px-4 py-3 text-sm">
                    <div>
                      <p className="font-semibold text-slate-900">
                        {a.user?.name ?? `User #${a.user_id}`}
                        <span className="ml-2 text-xs font-normal text-slate-500">
                          {a.user?.department?.name ?? ''}
                        </span>
                      </p>
                      <p className="text-xs text-slate-400">
                        할당일: {new Date(a.assigned_at).toLocaleDateString('ko-KR')}
                        {a.note ? ` · ${a.note}` : ''}
                      </p>
                    </div>
                    <button
                      type="button"
                      disabled={revokeMutation.isPending}
                      onClick={() => revokeMutation.mutate(a.user_id)}
                      className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer"
                    >
                      <UserMinus className="h-3.5 w-3.5" />
                      시트 회수
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
