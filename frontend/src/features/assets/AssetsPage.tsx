import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertCircle,
  Download,
  KeyRound,
  Laptop,
  Plus,
  QrCode,
  Search,
  UserMinus,
  UserPlus,
  X,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from '@/features/auth/AuthContext';
import type { UserSummary } from '@/features/auth/types';
import { QrLabelModal } from '@/features/assets/QrLabelModal';
import {
  ASSET_CATEGORY_LABELS,
  ASSET_STATUS_META,
  formatKrw,
  isWarrantyExpiringSoon,
  type AssetCategory,
  type AssetStatus,
  type HardwareAsset,
  type PaginatedAssetsResponse,
  type ReturnCondition,
} from '@/features/assets/types';
import type { MyLicense } from '@/features/licenses/types';
import { apiDownload, apiFetch, ApiError } from '@/lib/api';

export function AssetsPage() {
  const { user } = useAuth();
  if (user?.role === 'EMPLOYEE') {
    return <EmployeeMyAssetsView />;
  }
  return <StaffAssetsConsole />;
}

function EmployeeMyAssetsView() {
  const [qrAsset, setQrAsset] = useState<HardwareAsset | null>(null);

  const hardwareQuery = useQuery({
    queryKey: ['my-assets'],
    queryFn: () => apiFetch<HardwareAsset[]>('/api/v1/assets/my'),
  });

  const licenseQuery = useQuery({
    queryKey: ['my-licenses'],
    queryFn: () => apiFetch<MyLicense[]>('/api/v1/licenses/my'),
  });

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">내 보유 자산 및 SaaS 라이선스</h1>
        <p className="mt-1 text-sm text-slate-500">
          현재 본인에게 지급된 사내 장비와 할당된 소프트웨어 라이선스 현황입니다.
        </p>
      </div>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-700 flex items-center gap-2">
          <Laptop className="h-4 w-4 text-sky-600" />
          하드웨어 장비 ({hardwareQuery.data?.length ?? 0}대)
        </h2>

        {hardwareQuery.isLoading ? (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
            장비 목록을 불러오는 중...
          </div>
        ) : hardwareQuery.data?.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
            현재 지급된 하드웨어 장비가 없습니다.
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {hardwareQuery.data?.map((asset) => {
              const meta = ASSET_STATUS_META[asset.status];
              return (
                <div
                  key={asset.id}
                  className="rounded-xl border border-slate-200 bg-white p-5 flex flex-col justify-between gap-4"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-indigo-600">
                        {asset.asset_tag}
                      </span>
                      <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${meta.badge}`}>
                        {meta.label}
                      </span>
                    </div>
                    <h3 className="mt-2 text-base font-bold text-slate-900">{asset.name}</h3>
                    <p className="mt-1 text-xs text-slate-500">
                      {ASSET_CATEGORY_LABELS[asset.category]} · {asset.manufacturer} {asset.model_name}
                    </p>
                    <dl className="mt-3 grid grid-cols-2 gap-2 text-xs text-slate-600 border-t border-slate-100 pt-3">
                      <div>
                        <dt className="text-slate-400">시리얼 번호</dt>
                        <dd className="font-mono mt-0.5">{asset.serial_number}</dd>
                      </div>
                      <div>
                        <dt className="text-slate-400">보증 만료일</dt>
                        <dd className="mt-0.5">{asset.warranty_expires_at ?? '정보 없음'}</dd>
                      </div>
                    </dl>
                  </div>

                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-100">
                    <button
                      type="button"
                      onClick={() => setQrAsset(asset)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
                    >
                      <QrCode className="h-3.5 w-3.5" />
                      QR 라벨
                    </button>
                    <Link
                      to={`/assets/${asset.id}`}
                      className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
                    >
                      상세 이력 보기 →
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-700 flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-violet-600" />
          할당된 SaaS 라이선스 ({licenseQuery.data?.length ?? 0}개)
        </h2>

        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          {licenseQuery.data?.length === 0 ? (
            <p className="p-6 text-center text-sm text-slate-500">할당된 SaaS 라이선스가 없습니다.</p>
          ) : (
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200 text-left text-xs font-semibold text-slate-500">
                <tr>
                  <th className="px-4 py-3">소프트웨어</th>
                  <th className="px-4 py-3">플랜</th>
                  <th className="px-4 py-3">할당일</th>
                  <th className="px-4 py-3">비고</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {licenseQuery.data?.map((lic) => (
                  <tr key={lic.assignment_id}>
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      {lic.name}
                      <span className="ml-2 text-xs font-normal text-slate-400">{lic.vendor}</span>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{lic.plan_name || '-'}</td>
                    <td className="px-4 py-3 text-slate-500">
                      {new Date(lic.assigned_at).toLocaleDateString('ko-KR')}
                    </td>
                    <td className="px-4 py-3 text-slate-500">{lic.note || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>

      {qrAsset && <QrLabelModal asset={qrAsset} onClose={() => setQrAsset(null)} />}
    </div>
  );
}

function StaffAssetsConsole() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState<AssetStatus | ''>('');
  const [categoryFilter, setCategoryFilter] = useState<AssetCategory | ''>('');
  const [keyword, setKeyword] = useState('');

  const [showCreateModal, setShowCreateModal] = useState(false);
  const [assignTarget, setAssignTarget] = useState<HardwareAsset | null>(null);
  const [returnTarget, setReturnTarget] = useState<HardwareAsset | null>(null);
  const [qrAsset, setQrAsset] = useState<HardwareAsset | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const queryParams = new URLSearchParams();
  if (statusFilter) queryParams.set('status', statusFilter);
  if (categoryFilter) queryParams.set('category', categoryFilter);
  if (keyword.trim()) queryParams.set('keyword', keyword.trim());

  const assetsQuery = useQuery({
    queryKey: ['assets', statusFilter, categoryFilter, keyword],
    queryFn: () => apiFetch<PaginatedAssetsResponse>(`/api/v1/assets?${queryParams.toString()}`),
  });

  const usersQuery = useQuery({
    queryKey: ['users'],
    queryFn: () => apiFetch<UserSummary[]>('/api/v1/users'),
  });

  const handleExportCsv = async () => {
    setActionError(null);
    try {
      await apiDownload(
        `/api/v1/assets/export/csv?${queryParams.toString()}`,
        'assetdesk_hardware_assets.csv',
      );
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : 'CSV 다운로드에 실패했습니다.');
    }
  };

  const counts = assetsQuery.data?.status_counts;
  const totalAll = counts
    ? Object.values(counts).reduce((sum, n) => sum + n, 0)
    : (assetsQuery.data?.total ?? 0);

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">하드웨어 자산 관리</h1>
          <p className="mt-1 text-sm text-slate-500">
            사내 노트북·모니터·주변기기의 입고, 지급, 회수, 수리 이력과 QR 라벨을 관리합니다.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            <Download className="h-4 w-4" />
            CSV 대장 내보내기
          </button>
          <button
            type="button"
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            신규 자산 입고
          </button>
        </div>
      </div>

      {actionError && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {actionError}
        </div>
      )}

      {/* Status Filter Pills */}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setStatusFilter('')}
          className={`rounded-full px-3.5 py-1.5 text-xs font-semibold border transition cursor-pointer ${
            statusFilter === ''
              ? 'border-indigo-600 bg-indigo-600 text-white'
              : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
          }`}
        >
          전체 ({totalAll})
        </button>
        {(Object.keys(ASSET_STATUS_META) as AssetStatus[]).map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`rounded-full px-3.5 py-1.5 text-xs font-semibold border transition cursor-pointer ${
              statusFilter === st
                ? 'border-indigo-600 bg-indigo-600 text-white'
                : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            {ASSET_STATUS_META[st].label} ({counts?.[st] ?? 0})
          </button>
        ))}
      </div>

      {/* Search & Category Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="자산 태그, 시리얼 번호, 모델명 검색..."
            className="w-full rounded-lg border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value as AssetCategory | '')}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="">전체 카테고리</option>
          {(Object.keys(ASSET_CATEGORY_LABELS) as AssetCategory[]).map((cat) => (
            <option key={cat} value={cat}>
              {ASSET_CATEGORY_LABELS[cat]}
            </option>
          ))}
        </select>
      </div>

      {/* Assets Table */}
      <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-left text-xs font-semibold text-slate-500">
            <tr>
              <th className="px-4 py-3">자산 태그</th>
              <th className="px-4 py-3">장비 / 모델</th>
              <th className="px-4 py-3">상태</th>
              <th className="px-4 py-3">현재 사용자</th>
              <th className="px-4 py-3">보증 만료일</th>
              <th className="px-4 py-3">구매가</th>
              <th className="px-4 py-3 text-right">작업</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {assetsQuery.isLoading ? (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-slate-400">
                  자산 목록을 불러오는 중...
                </td>
              </tr>
            ) : assetsQuery.data?.items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-slate-400">
                  조건에 맞는 자산이 없습니다.
                </td>
              </tr>
            ) : (
              assetsQuery.data?.items.map((asset) => {
                const meta = ASSET_STATUS_META[asset.status];
                const expiring = isWarrantyExpiringSoon(asset.warranty_expires_at);
                return (
                  <tr key={asset.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3.5">
                      <Link
                        to={`/assets/${asset.id}`}
                        className="font-mono text-xs font-semibold text-indigo-600 hover:underline"
                      >
                        {asset.asset_tag}
                      </Link>
                      <p className="text-[11px] text-slate-400 font-mono">{asset.serial_number}</p>
                    </td>
                    <td className="px-4 py-3.5">
                      <Link
                        to={`/assets/${asset.id}`}
                        className="font-semibold text-slate-900 hover:text-indigo-600"
                      >
                        {asset.name}
                      </Link>
                      <p className="text-xs text-slate-500">
                        {ASSET_CATEGORY_LABELS[asset.category]} · {asset.manufacturer || '-'}{' '}
                        {asset.model_name}
                      </p>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${meta.badge}`}>
                        {meta.label}
                      </span>
                    </td>
                    <td className="px-4 py-3.5">
                      {asset.current_user ? (
                        <div>
                          <p className="font-medium text-slate-800">{asset.current_user.name}</p>
                          <p className="text-xs text-slate-400">
                            {asset.current_user.department?.name ?? '-'}
                          </p>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-400">{asset.location}</span>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-xs">
                      {asset.warranty_expires_at ? (
                        <span className={`inline-flex items-center gap-1 ${expiring ? 'text-amber-700 font-semibold' : 'text-slate-600'}`}>
                          {expiring && <AlertCircle className="h-3.5 w-3.5 text-amber-500" />}
                          {asset.warranty_expires_at}
                        </span>
                      ) : (
                        <span className="text-slate-400">-</span>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-xs font-medium text-slate-700">
                      {formatKrw(asset.purchase_price)}
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {asset.status === 'IN_STOCK' && (
                          <button
                            type="button"
                            onClick={() => setAssignTarget(asset)}
                            className="inline-flex items-center gap-1 rounded-md bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 cursor-pointer"
                          >
                            <UserPlus className="h-3.5 w-3.5" />
                            지급
                          </button>
                        )}
                        {asset.status === 'ASSIGNED' && (
                          <button
                            type="button"
                            onClick={() => setReturnTarget(asset)}
                            className="inline-flex items-center gap-1 rounded-md bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-700 hover:bg-amber-100 cursor-pointer"
                          >
                            <UserMinus className="h-3.5 w-3.5" />
                            회수
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => setQrAsset(asset)}
                          title="QR 라벨"
                          className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 cursor-pointer"
                        >
                          <QrCode className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {showCreateModal && (
        <CreateAssetModal
          onClose={() => setShowCreateModal(false)}
          onSuccess={() => {
            setShowCreateModal(false);
            queryClient.invalidateQueries({ queryKey: ['assets'] });
            queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
          }}
        />
      )}

      {assignTarget && (
        <AssignAssetModal
          asset={assignTarget}
          users={usersQuery.data ?? []}
          onClose={() => setAssignTarget(null)}
          onSuccess={() => {
            setAssignTarget(null);
            queryClient.invalidateQueries({ queryKey: ['assets'] });
            queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
          }}
        />
      )}

      {returnTarget && (
        <ReturnAssetModal
          asset={returnTarget}
          onClose={() => setReturnTarget(null)}
          onSuccess={() => {
            setReturnTarget(null);
            queryClient.invalidateQueries({ queryKey: ['assets'] });
            queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
          }}
        />
      )}

      {qrAsset && <QrLabelModal asset={qrAsset} onClose={() => setQrAsset(null)} />}
    </div>
  );
}

function CreateAssetModal({
  onClose,
  onSuccess,
}: {
  onClose: () => void;
  onSuccess: () => void;
}) {
  const [form, setForm] = useState({
    asset_tag: '',
    serial_number: '',
    category: 'LAPTOP' as AssetCategory,
    name: '',
    manufacturer: '',
    model_name: '',
    purchased_at: '',
    warranty_expires_at: '',
    purchase_price: '0',
    location: '본사 3층 IT 창고',
  });
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch<HardwareAsset>('/api/v1/assets', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          purchase_price: Number(form.purchase_price) || 0,
          purchased_at: form.purchased_at || null,
          warranty_expires_at: form.warranty_expires_at || null,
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
          <h3 className="text-base font-bold text-slate-900">신규 하드웨어 자산 입고</h3>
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
              <label className="block text-xs font-semibold text-slate-700">자산 태그 *</label>
              <input
                required
                value={form.asset_tag}
                onChange={(e) => setForm({ ...form, asset_tag: e.target.value })}
                placeholder="AST-NB-0010"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">시리얼 번호 *</label>
              <input
                required
                value={form.serial_number}
                onChange={(e) => setForm({ ...form, serial_number: e.target.value })}
                placeholder="C02NEW12345"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono"
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">카테고리 *</label>
              <select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value as AssetCategory })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                {(Object.keys(ASSET_CATEGORY_LABELS) as AssetCategory[]).map((cat) => (
                  <option key={cat} value={cat}>
                    {ASSET_CATEGORY_LABELS[cat]}
                  </option>
                ))}
              </select>
            </div>
            <div className="col-span-2">
              <label className="block text-xs font-semibold text-slate-700">장비명 *</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="MacBook Pro 14 (M4 Pro)"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">제조사</label>
              <input
                value={form.manufacturer}
                onChange={(e) => setForm({ ...form, manufacturer: e.target.value })}
                placeholder="Apple"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">모델명</label>
              <input
                value={form.model_name}
                onChange={(e) => setForm({ ...form, model_name: e.target.value })}
                placeholder="A3112"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">구매일</label>
              <input
                type="date"
                value={form.purchased_at}
                onChange={(e) => setForm({ ...form, purchased_at: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">보증 만료일</label>
              <input
                type="date"
                value={form.warranty_expires_at}
                onChange={(e) => setForm({ ...form, warranty_expires_at: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">구매가(원)</label>
              <input
                type="number"
                min={0}
                value={form.purchase_price}
                onChange={(e) => setForm({ ...form, purchase_price: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">보관 위치</label>
            <input
              value={form.location}
              onChange={(e) => setForm({ ...form, location: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
            >
              취소
            </button>
            <button
              type="submit"
              disabled={mutation.isPending}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
            >
              {mutation.isPending ? '등록 중...' : '입고 등록'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function AssignAssetModal({
  asset,
  users,
  onClose,
  onSuccess,
}: {
  asset: HardwareAsset;
  users: UserSummary[];
  onClose: () => void;
  onSuccess: () => void;
}) {
  const [userId, setUserId] = useState<string>(users[0]?.id ? String(users[0].id) : '');
  const [location, setLocation] = useState('');
  const [note, setNote] = useState('');
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch<HardwareAsset>(`/api/v1/assets/${asset.id}/assign`, {
        method: 'POST',
        body: JSON.stringify({
          user_id: Number(userId),
          location: location.trim() || null,
          note,
        }),
      }),
    onSuccess,
    onError: (err) => setError(err instanceof ApiError ? err.message : '지급에 실패했습니다.'),
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-md rounded-2xl bg-white shadow-xl border border-slate-200 overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h3 className="text-base font-bold text-slate-900">하드웨어 자산 지급</h3>
            <p className="text-xs text-slate-500">
              {asset.asset_tag} · {asset.name}
            </p>
          </div>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-slate-600 cursor-pointer">
            <X className="h-4 w-4" />
          </button>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            setError(null);
            mutation.mutate();
          }}
          className="p-5 space-y-4"
        >
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700">지급 대상 임직원 *</label>
            <select
              required
              value={userId}
              onChange={(e) => setUserId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="" disabled>
                임직원 선택
              </option>
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name} ({u.department?.name ?? '미배정'} · {u.email})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">사용 위치 (선택)</label>
            <input
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="예: 본사 7층 개발존"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">지급 사유 / 메모</label>
            <textarea
              rows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="예: 신규 입사 표준 장비 지급"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
            >
              취소
            </button>
            <button
              type="submit"
              disabled={!userId || mutation.isPending}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
            >
              {mutation.isPending ? '지급 중...' : '지급 확정'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function ReturnAssetModal({
  asset,
  onClose,
  onSuccess,
}: {
  asset: HardwareAsset;
  onClose: () => void;
  onSuccess: () => void;
}) {
  const [returnCondition, setReturnCondition] = useState<ReturnCondition>('GOOD');
  const [nextStatus, setNextStatus] = useState<'IN_STOCK' | 'IN_REPAIR'>('IN_STOCK');
  const [location, setLocation] = useState('본사 3층 IT 창고');
  const [note, setNote] = useState('');
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch<HardwareAsset>(`/api/v1/assets/${asset.id}/return`, {
        method: 'POST',
        body: JSON.stringify({
          return_condition: returnCondition,
          next_status: nextStatus,
          location,
          note,
        }),
      }),
    onSuccess,
    onError: (err) => setError(err instanceof ApiError ? err.message : '회수에 실패했습니다.'),
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-md rounded-2xl bg-white shadow-xl border border-slate-200 overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h3 className="text-base font-bold text-slate-900">하드웨어 자산 회수</h3>
            <p className="text-xs text-slate-500">
              {asset.asset_tag} · 현재 사용자: {asset.current_user?.name ?? '-'}
            </p>
          </div>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-slate-600 cursor-pointer">
            <X className="h-4 w-4" />
          </button>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            setError(null);
            mutation.mutate();
          }}
          className="p-5 space-y-4"
        >
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">반납 장비 상태</label>
              <select
                value={returnCondition}
                onChange={(e) => setReturnCondition(e.target.value as ReturnCondition)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="GOOD">정상 (GOOD)</option>
                <option value="DAMAGED">파손/점검필요 (DAMAGED)</option>
                <option value="LOST">분실 (LOST)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">회수 후 상태</label>
              <select
                value={nextStatus}
                onChange={(e) => setNextStatus(e.target.value as 'IN_STOCK' | 'IN_REPAIR')}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="IN_STOCK">재고 복귀 (IN_STOCK)</option>
                <option value="IN_REPAIR">수리 입고 (IN_REPAIR)</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">보관 위치</label>
            <input
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700">회수 메모</label>
            <textarea
              rows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="예: 퇴사 반납, 충전기 포함 정상 확인"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
            >
              취소
            </button>
            <button
              type="submit"
              disabled={mutation.isPending}
              className="rounded-lg bg-amber-600 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-700 disabled:opacity-60 cursor-pointer"
            >
              {mutation.isPending ? '처리 중...' : '회수 완료'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
