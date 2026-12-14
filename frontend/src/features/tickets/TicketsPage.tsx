import { useState, type DragEvent, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  BookOpen,
  CheckSquare,
  Clock,
  Kanban,
  Laptop,
  List,
  PauseCircle,
  Plus,
  Search,
  X,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import type { HardwareAsset } from '@/features/assets/types';
import { useAuth } from '@/features/auth/AuthContext';
import type { UserSummary } from '@/features/auth/types';
import type { KbSuggestItem } from '@/features/kb/types';
import {
  formatMinutes,
  SLA_STATUS_META,
  TICKET_CATEGORY_LABELS,
  TICKET_PRIORITY_META,
  TICKET_STATUS_META,
  TICKET_TYPE_LABELS,
  type PaginatedTicketsResponse,
  type Ticket,
  type TicketCategory,
  type TicketPriority,
  type TicketStatus,
  type TicketType,
} from '@/features/tickets/types';
import { apiFetch, ApiError } from '@/lib/api';

const KANBAN_COLUMNS: TicketStatus[] = ['OPEN', 'IN_PROGRESS', 'WAITING_FOR_USER', 'RESOLVED'];

export function TicketsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isStaff = user?.role === 'AGENT' || user?.role === 'ADMIN';

  const [viewMode, setViewMode] = useState<'list' | 'kanban'>('list');
  const [statusFilter, setStatusFilter] = useState<TicketStatus | ''>('');
  const [priorityFilter, setPriorityFilter] = useState<TicketPriority | ''>('');
  const [typeFilter, setTypeFilter] = useState<TicketType | ''>('');
  const [unassignedOnly, setUnassignedOnly] = useState(false);
  const [keyword, setKeyword] = useState('');
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [boardError, setBoardError] = useState<string | null>(null);
  const [draggingId, setDraggingId] = useState<number | null>(null);

  const params = new URLSearchParams();
  if (viewMode === 'list' && statusFilter) params.set('status', statusFilter);
  if (priorityFilter) params.set('priority', priorityFilter);
  if (typeFilter) params.set('type', typeFilter);
  if (unassignedOnly) params.set('unassigned_only', 'true');
  if (keyword.trim()) params.set('keyword', keyword.trim());

  const ticketsQuery = useQuery({
    queryKey: ['tickets', viewMode, statusFilter, priorityFilter, typeFilter, unassignedOnly, keyword],
    queryFn: () => apiFetch<PaginatedTicketsResponse>(`/api/v1/tickets?${params.toString()}`),
  });

  const statusMoveMutation = useMutation({
    mutationFn: ({ ticketId, status }: { ticketId: number; status: TicketStatus }) =>
      apiFetch(`/api/v1/tickets/${ticketId}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      }),
    onSuccess: () => {
      setBoardError(null);
      queryClient.invalidateQueries({ queryKey: ['tickets'] });
      queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
    },
    onError: (err) => {
      setBoardError(err instanceof ApiError ? err.message : '티켓 상태 변경에 실패했습니다.');
    },
  });

  const counts = ticketsQuery.data?.status_counts;
  const totalAll = counts
    ? Object.values(counts).reduce((sum, n) => sum + n, 0)
    : (ticketsQuery.data?.total ?? 0);

  const handleDrop = (e: DragEvent, targetStatus: TicketStatus) => {
    e.preventDefault();
    const rawId = e.dataTransfer.getData('text/plain');
    const ticketId = Number(rawId) || draggingId;
    setDraggingId(null);
    if (!ticketId) return;
    const item = ticketsQuery.data?.items.find((t) => t.id === ticketId);
    if (!item || item.status === targetStatus) return;
    statusMoveMutation.mutate({ ticketId, status: targetStatus });
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            {isStaff ? 'IT 헬프데스크 티켓 콘솔' : '내 IT 헬프데스크 요청'}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            {isStaff
              ? '영업시간 기준 SLA 마감, 장애·요청 처리, 입·퇴사 온보딩/오프보딩 체크리스트를 관리합니다.'
              : '장비 장애 신고, 소프트웨어·권한 요청을 등록하고 처리 현황을 실시간으로 확인하세요.'}
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          {isStaff && (
            <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5">
              <button
                type="button"
                onClick={() => setViewMode('list')}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                  viewMode === 'list' ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <List className="h-3.5 w-3.5" />
                리스트
              </button>
              <button
                type="button"
                onClick={() => setViewMode('kanban')}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                  viewMode === 'kanban' ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <Kanban className="h-3.5 w-3.5" />
                칸반 보드
              </button>
            </div>
          )}

          <button
            type="button"
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            새 IT 요청 등록
          </button>
        </div>
      </div>

      {boardError && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 flex items-center justify-between gap-2">
          <span>{boardError}</span>
          <button type="button" onClick={() => setBoardError(null)} className="cursor-pointer">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Status Pills (List mode) */}
      {viewMode === 'list' && (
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
          {(Object.keys(TICKET_STATUS_META) as TicketStatus[]).map((st) => (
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
              {TICKET_STATUS_META[st].label} ({counts?.[st] ?? 0})
            </button>
          ))}
        </div>
      )}

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="티켓 번호, 제목, 내용 검색..."
            className="w-full rounded-lg border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <select
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value as TicketPriority | '')}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="">전체 우선순위</option>
          {(Object.keys(TICKET_PRIORITY_META) as TicketPriority[]).map((p) => (
            <option key={p} value={p}>
              {TICKET_PRIORITY_META[p].label}
            </option>
          ))}
        </select>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value as TicketType | '')}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="">전체 유형</option>
          {(Object.keys(TICKET_TYPE_LABELS) as TicketType[]).map((t) => (
            <option key={t} value={t}>
              {TICKET_TYPE_LABELS[t]}
            </option>
          ))}
        </select>
        {isStaff && (
          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 px-2 cursor-pointer">
            <input
              type="checkbox"
              checked={unassignedOnly}
              onChange={(e) => setUnassignedOnly(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            미배정만 보기
          </label>
        )}
      </div>

      {/* Content: List or Kanban */}
      {viewMode === 'list' ? (
        <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-200 text-left text-xs font-semibold text-slate-500">
              <tr>
                <th className="px-4 py-3">티켓 번호</th>
                <th className="px-4 py-3">우선순위</th>
                <th className="px-4 py-3">제목 / 연결 정보</th>
                <th className="px-4 py-3">상태</th>
                <th className="px-4 py-3">SLA 현황</th>
                <th className="px-4 py-3">요청자 / 담당자</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {ticketsQuery.isLoading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                    티켓 목록을 불러오는 중...
                  </td>
                </tr>
              ) : ticketsQuery.data?.items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                    조건에 맞는 티켓이 없습니다.
                  </td>
                </tr>
              ) : (
                ticketsQuery.data?.items.map((tkt) => {
                  const pMeta = TICKET_PRIORITY_META[tkt.priority];
                  const sMeta = TICKET_STATUS_META[tkt.status];
                  const slaMeta = SLA_STATUS_META[tkt.sla_status];
                  return (
                    <tr key={tkt.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <Link
                          to={`/tickets/${tkt.id}`}
                          className="font-mono text-xs font-semibold text-indigo-600 hover:underline"
                        >
                          {tkt.ticket_number}
                        </Link>
                        <p className="text-[11px] text-slate-400">{TICKET_TYPE_LABELS[tkt.type]}</p>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <span className={`rounded-md px-2 py-0.5 text-xs font-semibold ${pMeta.badge}`}>
                          {pMeta.label}
                        </span>
                      </td>
                      <td className="px-4 py-3.5 min-w-[260px]">
                        <Link
                          to={`/tickets/${tkt.id}`}
                          className="font-semibold text-slate-900 hover:text-indigo-600"
                        >
                          {tkt.title}
                        </Link>
                        <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                          <span>{TICKET_CATEGORY_LABELS[tkt.category]}</span>
                          {tkt.hardware_asset && (
                            <span className="inline-flex items-center gap-1 rounded bg-sky-50 px-1.5 py-0.5 text-sky-700 font-mono">
                              <Laptop className="h-3 w-3" />
                              {tkt.hardware_asset.asset_tag}
                            </span>
                          )}
                          {tkt.checklist_total > 0 && (
                            <span className="inline-flex items-center gap-1 rounded bg-indigo-50 px-1.5 py-0.5 text-indigo-700 font-medium">
                              <CheckSquare className="h-3 w-3" />
                              체크리스트 {tkt.checklist_completed}/{tkt.checklist_total}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${sMeta.badge}`}>
                          {sMeta.label}
                        </span>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <span
                          className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium ${slaMeta.badge}`}
                        >
                          {tkt.sla_status === 'PAUSED' ? (
                            <PauseCircle className="h-3 w-3" />
                          ) : (
                            <Clock className="h-3 w-3" />
                          )}
                          {slaMeta.label}
                          {tkt.sla_remaining_minutes !== null &&
                            ` · ${formatMinutes(tkt.sla_remaining_minutes)}`}
                        </span>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap text-xs">
                        <p className="font-medium text-slate-800">{tkt.requester?.name ?? '-'}</p>
                        <p className="text-slate-400">
                          담당: {tkt.assignee ? tkt.assignee.name : '미배정'}
                        </p>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {KANBAN_COLUMNS.map((colStatus) => {
            const colItems = (ticketsQuery.data?.items ?? []).filter((t) => t.status === colStatus);
            const meta = TICKET_STATUS_META[colStatus];
            return (
              <div
                key={colStatus}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => handleDrop(e, colStatus)}
                className="rounded-xl border border-slate-200 bg-slate-100/70 p-3 flex flex-col min-h-[420px]"
              >
                <div className="flex items-center justify-between px-1 pb-3">
                  <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${meta.badge}`}>
                    {meta.label}
                  </span>
                  <span className="text-xs font-semibold text-slate-500">{colItems.length}건</span>
                </div>

                <div className="space-y-2.5 flex-1">
                  {colItems.map((tkt) => (
                    <KanbanCard
                      key={tkt.id}
                      ticket={tkt}
                      onDragStart={() => setDraggingId(tkt.id)}
                    />
                  ))}
                  {colItems.length === 0 && (
                    <div className="rounded-lg border border-dashed border-slate-300 p-4 text-center text-xs text-slate-400">
                      여기로 티켓을 드래그해 상태 변경
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {showCreateModal && (
        <CreateTicketModal
          isStaff={isStaff}
          onClose={() => setShowCreateModal(false)}
          onSuccess={() => {
            setShowCreateModal(false);
            queryClient.invalidateQueries({ queryKey: ['tickets'] });
            queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
          }}
        />
      )}
    </div>
  );
}

function KanbanCard({ ticket, onDragStart }: { ticket: Ticket; onDragStart: () => void }) {
  const pMeta = TICKET_PRIORITY_META[ticket.priority];
  const slaMeta = SLA_STATUS_META[ticket.sla_status];

  return (
    <div
      draggable
      onDragStart={(e) => {
        e.dataTransfer.setData('text/plain', String(ticket.id));
        onDragStart();
      }}
      className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-2xs hover:border-indigo-300 cursor-grab active:cursor-grabbing space-y-2"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-mono text-[11px] font-semibold text-indigo-600">
          {ticket.ticket_number}
        </span>
        <span className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${pMeta.badge}`}>
          {ticket.priority}
        </span>
      </div>

      <Link
        to={`/tickets/${ticket.id}`}
        className="block text-sm font-semibold text-slate-900 hover:text-indigo-600 leading-snug"
      >
        {ticket.title}
      </Link>

      <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
        <span className={`rounded border px-1.5 py-0.5 font-medium ${slaMeta.badge}`}>
          {slaMeta.label}
          {ticket.sla_remaining_minutes !== null && ` · ${formatMinutes(ticket.sla_remaining_minutes)}`}
        </span>
        {ticket.checklist_total > 0 && (
          <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-indigo-700 font-medium">
            {ticket.checklist_completed}/{ticket.checklist_total}
          </span>
        )}
      </div>

      <div className="flex items-center justify-between text-[11px] text-slate-400 pt-1 border-t border-slate-100">
        <span>{ticket.requester?.name ?? '-'}</span>
        <span>{ticket.assignee ? ticket.assignee.name : '미배정'}</span>
      </div>
    </div>
  );
}

function CreateTicketModal({
  isStaff,
  onClose,
  onSuccess,
}: {
  isStaff: boolean;
  onClose: () => void;
  onSuccess: () => void;
}) {
  const [type, setType] = useState<TicketType>('INCIDENT');
  const [category, setCategory] = useState<TicketCategory>('HARDWARE');
  const [priority, setPriority] = useState<TicketPriority>('P3');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [hardwareAssetId, setHardwareAssetId] = useState('');
  const [targetUserId, setTargetUserId] = useState('');
  const [error, setError] = useState<string | null>(null);

  const myAssetsQuery = useQuery({
    queryKey: ['my-assets'],
    queryFn: () => apiFetch<HardwareAsset[]>('/api/v1/assets/my'),
  });

  const usersQuery = useQuery({
    queryKey: ['users'],
    queryFn: () => apiFetch<UserSummary[]>('/api/v1/users'),
    enabled: isStaff,
  });

  const trimmedTitle = title.trim();
  const kbSuggestQuery = useQuery({
    queryKey: ['kb-suggest', trimmedTitle],
    queryFn: () =>
      apiFetch<KbSuggestItem[]>(`/api/v1/kb/suggest?q=${encodeURIComponent(trimmedTitle)}&limit=3`),
    enabled: trimmedTitle.length >= 2,
  });

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch('/api/v1/tickets', {
        method: 'POST',
        body: JSON.stringify({
          type,
          category,
          priority,
          title,
          description,
          hardware_asset_id: hardwareAssetId ? Number(hardwareAssetId) : null,
          target_user_id: targetUserId ? Number(targetUserId) : null,
        }),
      }),
    onSuccess,
    onError: (err) => setError(err instanceof ApiError ? err.message : '티켓 등록에 실패했습니다.'),
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    mutation.mutate();
  };

  const isHrFlow = type === 'ONBOARDING' || type === 'OFFBOARDING';
  const availableTypes: TicketType[] = isStaff
    ? ['INCIDENT', 'SERVICE_REQUEST', 'ACCESS_REQUEST', 'ONBOARDING', 'OFFBOARDING']
    : ['INCIDENT', 'SERVICE_REQUEST', 'ACCESS_REQUEST'];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-lg rounded-2xl bg-white shadow-xl border border-slate-200 overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <h3 className="text-base font-bold text-slate-900">새 IT 헬프데스크 요청 등록</h3>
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

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700">요청 유형</label>
              <select
                value={type}
                onChange={(e) => setType(e.target.value as TicketType)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm"
              >
                {availableTypes.map((t) => (
                  <option key={t} value={t}>
                    {TICKET_TYPE_LABELS[t]}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">카테고리</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as TicketCategory)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm"
              >
                {(Object.keys(TICKET_CATEGORY_LABELS) as TicketCategory[]).map((c) => (
                  <option key={c} value={c}>
                    {TICKET_CATEGORY_LABELS[c]}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">우선순위</label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value as TicketPriority)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-sm"
              >
                {(Object.keys(TICKET_PRIORITY_META) as TicketPriority[]).map((p) => (
                  <option key={p} value={p}>
                    {TICKET_PRIORITY_META[p].label}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <p className="text-[11px] text-slate-500 -mt-2">
            선택한 우선순위 SLA 기준: <strong>{TICKET_PRIORITY_META[priority].hint}</strong>
          </p>

          <div>
            <label className="block text-xs font-semibold text-slate-700">제목 *</label>
            <input
              required
              minLength={2}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="예: MacBook Pro 외장 모니터 화면 출력 끊김"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            {kbSuggestQuery.data && kbSuggestQuery.data.length > 0 && (
              <div className="mt-2 rounded-lg border border-emerald-200 bg-emerald-50/70 p-3 space-y-2">
                <p className="text-[11px] font-bold text-emerald-900 flex items-center gap-1.5">
                  <BookOpen className="h-3.5 w-3.5 text-emerald-700" />
                  티켓 등록 전 해결해 보세요! 관련 지식베이스 추천
                </p>
                <ul className="space-y-1.5">
                  {kbSuggestQuery.data.map((item) => (
                    <li key={item.id} className="text-xs">
                      <Link
                        to="/kb"
                        onClick={onClose}
                        className="font-semibold text-emerald-800 hover:underline"
                      >
                        • {item.title}
                      </Link>
                      <p className="text-[11px] text-emerald-700/80 line-clamp-1 pl-2.5">
                        {item.snippet}
                      </p>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {!isHrFlow ? (
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                연결할 내 보유 장비 (선택)
              </label>
              <select
                value={hardwareAssetId}
                onChange={(e) => setHardwareAssetId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">연결 안 함</option>
                {myAssetsQuery.data?.map((a) => (
                  <option key={a.id} value={a.id}>
                    [{a.asset_tag}] {a.name} ({a.serial_number})
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div className="rounded-lg border border-indigo-200 bg-indigo-50/70 p-3 space-y-2">
              <label className="block text-xs font-semibold text-indigo-900">
                {type === 'ONBOARDING' ? '입사 대상 임직원 *' : '퇴사 대상 임직원 *'}
              </label>
              <select
                required
                value={targetUserId}
                onChange={(e) => setTargetUserId(e.target.value)}
                className="w-full rounded-lg border border-indigo-200 bg-white px-3 py-2 text-sm"
              >
                <option value="">대상 임직원 선택...</option>
                {usersQuery.data?.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name} ({u.department?.name ?? '미배정'} · {u.email})
                  </option>
                ))}
              </select>
              <p className="text-[11px] text-indigo-800">
                {type === 'OFFBOARDING'
                  ? '생성 시 해당 임직원이 현재 보유한 모든 하드웨어와 SaaS 라이선스가 회수 체크리스트로 자동 생성됩니다.'
                  : '생성 시 부서/직무에 맞는 계정·장비·라이선스 온보딩 체크리스트가 자동 생성됩니다.'}
              </p>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700">상세 내용</label>
            <textarea
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="증상, 발생 시점, 요청 사항을 자세히 입력해 주세요."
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
              {mutation.isPending ? '등록 중...' : '티켓 등록'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
