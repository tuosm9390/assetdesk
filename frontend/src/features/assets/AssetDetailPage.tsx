import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  Clock,
  QrCode,
  Ticket,
  Trash2,
  UserMinus,
  UserPlus,
  Wrench,
} from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { AssignAssetModal, ReturnAssetModal } from '@/features/assets/AssetsPage';
import { QrLabelModal } from '@/features/assets/QrLabelModal';
import {
  ASSET_CATEGORY_LABELS,
  ASSET_STATUS_META,
  formatKrw,
  type AssetStatus,
  type HardwareAssetDetail,
} from '@/features/assets/types';
import { useAuth } from '@/features/auth/AuthContext';
import type { UserSummary } from '@/features/auth/types';
import { apiFetch, ApiError } from '@/lib/api';

export function AssetDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [showQr, setShowQr] = useState(false);
  const [showAssign, setShowAssign] = useState(false);
  const [showReturn, setShowReturn] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isStaff = user?.role === 'AGENT' || user?.role === 'ADMIN';

  const detailQuery = useQuery({
    queryKey: ['asset-detail', id],
    queryFn: () => apiFetch<HardwareAssetDetail>(`/api/v1/assets/${id}`),
    enabled: Boolean(id),
  });

  const usersQuery = useQuery({
    queryKey: ['users'],
    queryFn: () => apiFetch<UserSummary[]>('/api/v1/users'),
    enabled: isStaff,
  });

  const statusMutation = useMutation({
    mutationFn: (nextStatus: AssetStatus) =>
      apiFetch(`/api/v1/assets/${id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: nextStatus }),
      }),
    onSuccess: () => {
      setError(null);
      queryClient.invalidateQueries({ queryKey: ['asset-detail', id] });
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : '상태 변경에 실패했습니다.'),
  });

  if (detailQuery.isLoading) {
    return <div className="p-8 text-sm text-slate-500">자산 상세 정보를 불러오는 중...</div>;
  }

  if (detailQuery.isError || !detailQuery.data) {
    return (
      <div className="max-w-2xl mx-auto rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        자산 정보를 조회할 수 없습니다. 권한이 없거나 존재하지 않는 자산입니다.
      </div>
    );
  }

  const asset = detailQuery.data;
  const meta = ASSET_STATUS_META[asset.status];

  const refreshAll = () => {
    queryClient.invalidateQueries({ queryKey: ['asset-detail', id] });
    queryClient.invalidateQueries({ queryKey: ['assets'] });
    queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
  };

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <Link
            to="/assets"
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-indigo-600"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            자산 목록으로
          </Link>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900">{asset.name}</h1>
            <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${meta.badge}`}>
              {meta.label}
            </span>
          </div>
          <p className="text-xs font-mono text-slate-500">
            {asset.asset_tag} · S/N {asset.serial_number}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowQr(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            <QrCode className="h-4 w-4" />
            QR 라벨
          </button>

          {isStaff && asset.status === 'IN_STOCK' && (
            <>
              <button
                type="button"
                onClick={() => setShowAssign(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 cursor-pointer"
              >
                <UserPlus className="h-4 w-4" />
                임직원 지급
              </button>
              <button
                type="button"
                onClick={() => statusMutation.mutate('IN_REPAIR')}
                className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100 cursor-pointer"
              >
                <Wrench className="h-4 w-4" />
                수리 입고
              </button>
            </>
          )}

          {isStaff && asset.status === 'ASSIGNED' && (
            <button
              type="button"
              onClick={() => setShowReturn(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-amber-700 cursor-pointer"
            >
              <UserMinus className="h-4 w-4" />
              자산 회수
            </button>
          )}

          {isStaff && asset.status === 'IN_REPAIR' && (
            <button
              type="button"
              onClick={() => statusMutation.mutate('IN_STOCK')}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 cursor-pointer"
            >
              수리 완료 (재고 복귀)
            </button>
          )}

          {user?.role === 'ADMIN' &&
            (asset.status === 'IN_STOCK' ||
              asset.status === 'IN_REPAIR' ||
              asset.status === 'LOST') && (
              <button
                type="button"
                onClick={() => statusMutation.mutate('RETIRED')}
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer"
              >
                <Trash2 className="h-4 w-4" />
                폐기 처리
              </button>
            )}
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Left 2 cols: Specs + History */}
        <div className="lg:col-span-2 space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-bold text-slate-900">장비 기본 스펙</h2>
            <dl className="mt-4 grid grid-cols-2 sm:grid-cols-3 gap-4 text-sm">
              <div>
                <dt className="text-xs text-slate-400">카테고리</dt>
                <dd className="mt-1 font-medium text-slate-800">
                  {ASSET_CATEGORY_LABELS[asset.category]}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-400">제조사 / 모델</dt>
                <dd className="mt-1 font-medium text-slate-800">
                  {asset.manufacturer || '-'} {asset.model_name}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-400">위치</dt>
                <dd className="mt-1 font-medium text-slate-800">{asset.location}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-400">구매일</dt>
                <dd className="mt-1 font-medium text-slate-800">{asset.purchased_at ?? '-'}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-400">보증 만료일</dt>
                <dd className="mt-1 font-medium text-slate-800">
                  {asset.warranty_expires_at ?? '-'}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-400">구매가</dt>
                <dd className="mt-1 font-medium text-slate-800">{formatKrw(asset.purchase_price)}</dd>
              </div>
            </dl>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Clock className="h-4 w-4 text-indigo-600" />
              지급 · 회수 히스토리 ({asset.assignments.length}건)
            </h2>

            {asset.assignments.length === 0 ? (
              <p className="mt-4 text-sm text-slate-400">아직 배정 이력이 없습니다.</p>
            ) : (
              <ol className="mt-4 space-y-4 border-l-2 border-slate-200 pl-4">
                {asset.assignments.map((item) => (
                  <li key={item.id} className="relative">
                    <span
                      className={`absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full ${
                        item.returned_at ? 'bg-slate-400' : 'bg-indigo-600'
                      }`}
                    />
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-slate-900">
                        {item.user?.name ?? `User #${item.user_id}`}
                        <span className="ml-1.5 text-xs font-normal text-slate-500">
                          {item.user?.department?.name ?? ''}
                        </span>
                      </p>
                      <span className="text-xs text-slate-500">
                        {new Date(item.assigned_at).toLocaleDateString('ko-KR')} ~{' '}
                        {item.returned_at
                          ? `${new Date(item.returned_at).toLocaleDateString('ko-KR')} (${item.return_condition ?? '반납'})`
                          : '현재 사용 중'}
                      </span>
                    </div>
                    {item.note && <p className="mt-1 text-xs text-slate-600">{item.note}</p>}
                  </li>
                ))}
              </ol>
            )}
          </div>
        </div>

        {/* Right col: Holder + Linked Tickets */}
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-bold text-slate-900">현재 보유자</h2>
            {asset.current_user ? (
              <div className="mt-3 space-y-1">
                <p className="text-base font-bold text-slate-900">{asset.current_user.name}</p>
                <p className="text-xs text-slate-500">
                  {asset.current_user.department?.name ?? '-'} · {asset.current_user.job_title}
                </p>
                <p className="text-xs text-slate-400">{asset.current_user.email}</p>
              </div>
            ) : (
              <p className="mt-3 text-sm text-slate-400">현재 할당된 사용자가 없습니다.</p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Ticket className="h-4 w-4 text-indigo-600" />
              연결된 IT 티켓 ({asset.linked_tickets.length}건)
            </h2>
            {asset.linked_tickets.length === 0 ? (
              <p className="mt-3 text-xs text-slate-400">이 장비에 연결된 장애/수리 티켓이 없습니다.</p>
            ) : (
              <ul className="mt-3 space-y-2.5">
                {asset.linked_tickets.map((tkt) => (
                  <li key={tkt.id}>
                    <Link
                      to={`/tickets/${tkt.id}`}
                      className="block rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs hover:border-indigo-300 transition"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono font-semibold text-indigo-600">
                          {tkt.ticket_number}
                        </span>
                        <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">
                          {tkt.priority} · {tkt.status}
                        </span>
                      </div>
                      <p className="mt-1 font-medium text-slate-800">{tkt.title}</p>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>

      {showQr && <QrLabelModal asset={asset} onClose={() => setShowQr(false)} />}
      {showAssign && (
        <AssignAssetModal
          asset={asset}
          users={usersQuery.data ?? []}
          onClose={() => setShowAssign(false)}
          onSuccess={() => {
            setShowAssign(false);
            refreshAll();
          }}
        />
      )}
      {showReturn && (
        <ReturnAssetModal
          asset={asset}
          onClose={() => setShowReturn(false)}
          onSuccess={() => {
            setShowReturn(false);
            refreshAll();
          }}
        />
      )}
    </div>
  );
}
