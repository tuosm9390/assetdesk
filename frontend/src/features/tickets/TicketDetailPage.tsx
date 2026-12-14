import { useState, type ChangeEvent, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  CheckSquare,
  Clock,
  Download,
  Laptop,
  Lock,
  MessageSquare,
  Paperclip,
  PauseCircle,
  Plus,
  Send,
  Star,
  Upload,
} from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { useAuth } from '@/features/auth/AuthContext';
import type { UserSummary } from '@/features/auth/types';
import {
  formatMinutes,
  SLA_STATUS_META,
  TICKET_CATEGORY_LABELS,
  TICKET_PRIORITY_META,
  TICKET_STATUS_META,
  TICKET_TYPE_LABELS,
  type TicketDetail,
  type TicketPriority,
  type TicketStatus,
} from '@/features/tickets/types';
import { apiDownload, apiFetch, ApiError } from '@/lib/api';

export function TicketDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isStaff = user?.role === 'AGENT' || user?.role === 'ADMIN';

  const [commentTab, setCommentTab] = useState<'public' | 'internal'>('public');
  const [commentText, setCommentText] = useState('');
  const [newChecklistTitle, setNewChecklistTitle] = useState('');
  const [actionError, setActionError] = useState<string | null>(null);

  const detailQuery = useQuery({
    queryKey: ['ticket-detail', id],
    queryFn: () => apiFetch<TicketDetail>(`/api/v1/tickets/${id}`),
    enabled: Boolean(id),
  });

  const staffUsersQuery = useQuery({
    queryKey: ['staff-users'],
    queryFn: () => apiFetch<UserSummary[]>('/api/v1/users'),
    enabled: isStaff,
  });

  const refresh = () => {
    setActionError(null);
    queryClient.invalidateQueries({ queryKey: ['ticket-detail', id] });
    queryClient.invalidateQueries({ queryKey: ['tickets'] });
    queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
  };

  const statusMutation = useMutation({
    mutationFn: (status: TicketStatus) =>
      apiFetch(`/api/v1/tickets/${id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      }),
    onSuccess: refresh,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : '상태 변경 실패'),
  });

  const assignMutation = useMutation({
    mutationFn: (assignee_id: number | null) =>
      apiFetch(`/api/v1/tickets/${id}/assign`, {
        method: 'PATCH',
        body: JSON.stringify({ assignee_id }),
      }),
    onSuccess: refresh,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : '담당자 배정 실패'),
  });

  const priorityMutation = useMutation({
    mutationFn: (priority: TicketPriority) =>
      apiFetch(`/api/v1/tickets/${id}/priority`, {
        method: 'PATCH',
        body: JSON.stringify({ priority }),
      }),
    onSuccess: refresh,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : '우선순위 변경 실패'),
  });

  const commentMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/api/v1/tickets/${id}/comments`, {
        method: 'POST',
        body: JSON.stringify({
          content: commentText,
          is_internal: isStaff && commentTab === 'internal',
        }),
      }),
    onSuccess: () => {
      setCommentText('');
      refresh();
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : '댓글 등록 실패'),
  });

  const checklistToggleMutation = useMutation({
    mutationFn: ({ itemId, is_completed }: { itemId: number; is_completed: boolean }) =>
      apiFetch(`/api/v1/tickets/${id}/checklists/${itemId}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_completed }),
      }),
    onSuccess: refresh,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : '체크리스트 변경 실패'),
  });

  const checklistAddMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/api/v1/tickets/${id}/checklists`, {
        method: 'POST',
        body: JSON.stringify({ title: newChecklistTitle }),
      }),
    onSuccess: () => {
      setNewChecklistTitle('');
      refresh();
    },
    onError: (err) => setActionError(err instanceof ApiError ? err.message : '항목 추가 실패'),
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) => {
      const formData = new FormData();
      formData.append('file', file);
      return apiFetch(`/api/v1/tickets/${id}/attachments`, {
        method: 'POST',
        body: formData,
      });
    },
    onSuccess: refresh,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : '파일 업로드 실패'),
  });

  const csatMutation = useMutation({
    mutationFn: (csat_score: number) =>
      apiFetch(`/api/v1/tickets/${id}/csat`, {
        method: 'POST',
        body: JSON.stringify({ csat_score }),
      }),
    onSuccess: refresh,
    onError: (err) => setActionError(err instanceof ApiError ? err.message : '만족도 평가 실패'),
  });

  if (detailQuery.isLoading) {
    return <div className="p-8 text-sm text-slate-500">티켓 상세를 불러오는 중...</div>;
  }

  if (detailQuery.isError || !detailQuery.data) {
    return (
      <div className="max-w-2xl mx-auto rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        티켓을 조회할 수 없습니다. 권한이 없거나 존재하지 않는 티켓입니다.
      </div>
    );
  }

  const ticket = detailQuery.data;
  const pMeta = TICKET_PRIORITY_META[ticket.priority];
  const sMeta = TICKET_STATUS_META[ticket.status];
  const slaMeta = SLA_STATUS_META[ticket.sla_status];
  const staffCandidates = (staffUsersQuery.data ?? []).filter(
    (u) => u.role === 'AGENT' || u.role === 'ADMIN',
  );
  const isRequester = user?.id === ticket.requester_id;

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      uploadMutation.mutate(file);
      e.target.value = '';
    }
  };

  const handleCommentSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!commentText.trim()) return;
    commentMutation.mutate();
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          <Link
            to="/tickets"
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-indigo-600"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            티켓 목록으로
          </Link>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs font-bold text-indigo-600">
              {ticket.ticket_number}
            </span>
            <span className={`rounded-md px-2 py-0.5 text-xs font-semibold ${pMeta.badge}`}>
              {pMeta.label}
            </span>
            <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${sMeta.badge}`}>
              {sMeta.label}
            </span>
            <span className="text-xs text-slate-500">
              {TICKET_TYPE_LABELS[ticket.type]} · {TICKET_CATEGORY_LABELS[ticket.category]}
            </span>
          </div>
          <h1 className="text-2xl font-bold text-slate-900">{ticket.title}</h1>
        </div>

        {/* Status Action Buttons */}
        <div className="flex flex-wrap items-center gap-2">
          {isStaff && ticket.status === 'OPEN' && (
            <button
              type="button"
              onClick={() => statusMutation.mutate('IN_PROGRESS')}
              className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 cursor-pointer"
            >
              처리 시작
            </button>
          )}
          {isStaff && ticket.status === 'IN_PROGRESS' && (
            <>
              <button
                type="button"
                onClick={() => statusMutation.mutate('WAITING_FOR_USER')}
                className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100 cursor-pointer"
              >
                사용자 응답 대기 (SLA 일시정지)
              </button>
              <button
                type="button"
                onClick={() => statusMutation.mutate('RESOLVED')}
                className="rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 cursor-pointer"
              >
                해결 완료
              </button>
            </>
          )}
          {ticket.status === 'WAITING_FOR_USER' && (
            <button
              type="button"
              onClick={() => statusMutation.mutate('IN_PROGRESS')}
              className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 cursor-pointer"
            >
              처리 재개 (SLA 재시작)
            </button>
          )}
          {ticket.status === 'RESOLVED' && (
            <>
              <button
                type="button"
                onClick={() => statusMutation.mutate('CLOSED')}
                className="rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 cursor-pointer"
              >
                최종 종료
              </button>
              <button
                type="button"
                onClick={() => statusMutation.mutate('IN_PROGRESS')}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
              >
                재오픈
              </button>
            </>
          )}
          {ticket.status === 'OPEN' && (isRequester || isStaff) && (
            <button
              type="button"
              onClick={() => statusMutation.mutate('CANCELLED')}
              className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer"
            >
              요청 취소
            </button>
          )}
        </div>
      </div>

      {actionError && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {actionError}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Left 2 Columns */}
        <div className="lg:col-span-2 space-y-6">
          {/* Description */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
            <h2 className="text-sm font-bold text-slate-900">요청 상세 내용</h2>
            <p className="text-sm text-slate-700 whitespace-pre-wrap leading-relaxed">
              {ticket.description || '추가 설명이 입력되지 않았습니다.'}
            </p>
          </div>

          {/* Checklist (Onboarding / Offboarding / Custom) */}
          {(ticket.checklists.length > 0 || isStaff) && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <CheckSquare className="h-4 w-4 text-indigo-600" />
                  작업 체크리스트 ({ticket.checklist_completed}/{ticket.checklist_total})
                </h2>
                {ticket.checklist_total > 0 && (
                  <span className="text-xs font-semibold text-indigo-600">
                    {Math.round((ticket.checklist_completed / ticket.checklist_total) * 100)}% 완료
                  </span>
                )}
              </div>

              {ticket.checklist_total > 0 && (
                <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className="h-full bg-indigo-600 transition-all"
                    style={{
                      width: `${Math.round((ticket.checklist_completed / ticket.checklist_total) * 100)}%`,
                    }}
                  />
                </div>
              )}

              <ul className="space-y-2">
                {ticket.checklists.map((item) => (
                  <li
                    key={item.id}
                    className="flex items-center justify-between gap-3 rounded-lg border border-slate-100 bg-slate-50/70 px-3.5 py-2.5 text-sm"
                  >
                    <label className="flex items-center gap-3 cursor-pointer flex-1">
                      <input
                        type="checkbox"
                        checked={item.is_completed}
                        disabled={!isStaff || checklistToggleMutation.isPending}
                        onChange={(e) =>
                          checklistToggleMutation.mutate({
                            itemId: item.id,
                            is_completed: e.target.checked,
                          })
                        }
                        className="h-4 w-4 rounded border-slate-300 text-indigo-600"
                      />
                      <span
                        className={
                          item.is_completed ? 'line-through text-slate-400' : 'text-slate-800'
                        }
                      >
                        {item.title}
                      </span>
                    </label>
                    {item.item_type === 'HARDWARE_RETURN' && item.ref_id && (
                      <Link
                        to={`/assets/${item.ref_id}`}
                        className="text-xs font-semibold text-indigo-600 hover:underline shrink-0"
                      >
                        장비 회수 →
                      </Link>
                    )}
                    {item.item_type === 'LICENSE_REVOKE' && (
                      <Link
                        to="/licenses"
                        className="text-xs font-semibold text-violet-600 hover:underline shrink-0"
                      >
                        시트 회수 →
                      </Link>
                    )}
                  </li>
                ))}
              </ul>

              {isStaff && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (!newChecklistTitle.trim()) return;
                    checklistAddMutation.mutate();
                  }}
                  className="flex gap-2 pt-1"
                >
                  <input
                    value={newChecklistTitle}
                    onChange={(e) => setNewChecklistTitle(e.target.value)}
                    placeholder="체크리스트 항목 추가..."
                    className="flex-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={!newChecklistTitle.trim() || checklistAddMutation.isPending}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    추가
                  </button>
                </form>
              )}
            </div>
          )}

          {/* Attachments */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Paperclip className="h-4 w-4 text-slate-500" />
                첨부파일 ({ticket.attachments.length})
              </h2>
              <label className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer">
                <Upload className="h-3.5 w-3.5" />
                {uploadMutation.isPending ? '업로드 중...' : '파일 첨부 (최대 5MB)'}
                <input type="file" className="hidden" onChange={handleFileChange} />
              </label>
            </div>

            {ticket.attachments.length === 0 ? (
              <p className="text-xs text-slate-400">첨부된 스크린샷이나 로그 파일이 없습니다.</p>
            ) : (
              <ul className="divide-y divide-slate-100 rounded-lg border border-slate-100">
                {ticket.attachments.map((att) => (
                  <li
                    key={att.id}
                    className="flex items-center justify-between gap-2 px-3 py-2 text-xs"
                  >
                    <div className="truncate">
                      <span className="font-medium text-slate-800">{att.original_filename}</span>
                      <span className="ml-2 text-slate-400">
                        ({Math.max(1, Math.round(att.size_bytes / 1024))} KB)
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        apiDownload(
                          `/api/v1/tickets/${ticket.id}/attachments/${att.id}/download`,
                          att.original_filename,
                        )
                      }
                      className="inline-flex items-center gap-1 text-indigo-600 font-semibold hover:underline cursor-pointer shrink-0"
                    >
                      <Download className="h-3.5 w-3.5" />
                      다운로드
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* Comments & Internal Notes */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-indigo-600" />
              대화 및 처리 기록 ({ticket.comments.length})
            </h2>

            <div className="space-y-3">
              {ticket.comments.length === 0 ? (
                <p className="text-xs text-slate-400">아직 등록된 댓글이 없습니다.</p>
              ) : (
                ticket.comments.map((c) => (
                  <div
                    key={c.id}
                    className={`rounded-xl p-3.5 text-sm border ${
                      c.is_internal
                        ? 'border-amber-200 bg-amber-50/70'
                        : 'border-slate-200 bg-slate-50/60'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-slate-900">{c.author?.name ?? '-'}</span>
                        {c.is_internal && (
                          <span className="inline-flex items-center gap-1 rounded bg-amber-200/80 px-1.5 py-0.5 text-[10px] font-bold text-amber-900">
                            <Lock className="h-2.5 w-2.5" />
                            IT 담당자 전용 내부 메모
                          </span>
                        )}
                      </div>
                      <span className="text-slate-400">
                        {new Date(c.created_at).toLocaleString('ko-KR')}
                      </span>
                    </div>
                    <p className="mt-2 text-slate-700 whitespace-pre-wrap">{c.content}</p>
                  </div>
                ))
              )}
            </div>

            <form onSubmit={handleCommentSubmit} className="space-y-3 border-t border-slate-100 pt-4">
              {isStaff && (
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setCommentTab('public')}
                    className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                      commentTab === 'public'
                        ? 'bg-indigo-600 text-white'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                  >
                    공개 댓글 (임직원 노출)
                  </button>
                  <button
                    type="button"
                    onClick={() => setCommentTab('internal')}
                    className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                      commentTab === 'internal'
                        ? 'bg-amber-600 text-white'
                        : 'bg-amber-50 text-amber-800 hover:bg-amber-100'
                    }`}
                  >
                    <Lock className="h-3 w-3" />
                    내부 메모 (임직원 비공개)
                  </button>
                </div>
              )}

              <textarea
                rows={3}
                value={commentText}
                onChange={(e) => setCommentText(e.target.value)}
                placeholder={
                  isStaff && commentTab === 'internal'
                    ? 'IT 운영팀 내부 공유용 메모를 입력하세요 (임직원 화면에 노출되지 않습니다)...'
                    : '댓글 내용을 입력하세요...'
                }
                className={`w-full rounded-lg border px-3.5 py-2.5 text-sm focus:outline-none ${
                  isStaff && commentTab === 'internal'
                    ? 'border-amber-300 bg-amber-50/40 focus:border-amber-500'
                    : 'border-slate-300 focus:border-indigo-500'
                }`}
              />
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={!commentText.trim() || commentMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 cursor-pointer"
                >
                  <Send className="h-3.5 w-3.5" />
                  {commentMutation.isPending ? '등록 중...' : '등록'}
                </button>
              </div>
            </form>
          </div>
        </div>

        {/* Right Sidebar */}
        <div className="space-y-5">
          {/* SLA Status Panel */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900">SLA 추적</h2>
              <span
                className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-semibold ${slaMeta.badge}`}
              >
                {ticket.sla_status === 'PAUSED' ? (
                  <PauseCircle className="h-3 w-3" />
                ) : (
                  <Clock className="h-3 w-3" />
                )}
                {slaMeta.label}
              </span>
            </div>
            <dl className="space-y-2 text-xs">
              <div className="flex justify-between">
                <dt className="text-slate-400">해결 마감 시각</dt>
                <dd className="font-medium text-slate-800">
                  {ticket.sla_resolution_due_at
                    ? new Date(ticket.sla_resolution_due_at).toLocaleString('ko-KR')
                    : '-'}
                </dd>
              </div>
              {ticket.sla_remaining_minutes !== null && (
                <div className="flex justify-between">
                  <dt className="text-slate-400">잔여 / 초과</dt>
                  <dd className="font-semibold text-indigo-700">
                    {formatMinutes(ticket.sla_remaining_minutes)}
                  </dd>
                </div>
              )}
              <div className="flex justify-between">
                <dt className="text-slate-400">최초 응답 시각</dt>
                <dd className="text-slate-700">
                  {ticket.first_responded_at
                    ? new Date(ticket.first_responded_at).toLocaleString('ko-KR')
                    : '미응답'}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-400">누적 일시정지</dt>
                <dd className="text-slate-700">{ticket.sla_paused_total_minutes}분</dd>
              </div>
            </dl>
          </div>

          {/* Assignment & Priority */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 text-xs">
            <h2 className="text-sm font-bold text-slate-900">티켓 속성</h2>
            <div>
              <p className="text-slate-400">요청자</p>
              <p className="mt-0.5 text-sm font-semibold text-slate-900">
                {ticket.requester?.name ?? '-'}
                <span className="ml-1.5 text-xs font-normal text-slate-500">
                  {ticket.requester?.department?.name ?? ''}
                </span>
              </p>
            </div>

            {ticket.target_user && (
              <div>
                <p className="text-slate-400">입·퇴사 대상 임직원</p>
                <p className="mt-0.5 text-sm font-semibold text-indigo-700">
                  {ticket.target_user.name} ({ticket.target_user.department?.name ?? '-'})
                </p>
              </div>
            )}

            <div>
              <label className="block text-slate-400">담당 IT 매니저</label>
              {isStaff ? (
                <select
                  value={ticket.assignee_id ?? ''}
                  onChange={(e) =>
                    assignMutation.mutate(e.target.value ? Number(e.target.value) : null)
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                >
                  <option value="">미배정</option>
                  {staffCandidates.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.job_title})
                    </option>
                  ))}
                </select>
              ) : (
                <p className="mt-0.5 text-sm font-medium text-slate-800">
                  {ticket.assignee ? ticket.assignee.name : '배정 대기 중'}
                </p>
              )}
            </div>

            {isStaff && (
              <div>
                <label className="block text-slate-400">우선순위 (변경 시 SLA 재계산)</label>
                <select
                  value={ticket.priority}
                  onChange={(e) => priorityMutation.mutate(e.target.value as TicketPriority)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                >
                  {(Object.keys(TICKET_PRIORITY_META) as TicketPriority[]).map((p) => (
                    <option key={p} value={p}>
                      {TICKET_PRIORITY_META[p].label} ({TICKET_PRIORITY_META[p].hint})
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          {/* Linked Hardware Asset */}
          {ticket.hardware_asset && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
              <h2 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                <Laptop className="h-4 w-4 text-sky-600" />
                연결된 하드웨어 장비
              </h2>
              <p className="font-mono text-xs font-semibold text-indigo-600">
                {ticket.hardware_asset.asset_tag}
              </p>
              <p className="text-sm font-bold text-slate-900">{ticket.hardware_asset.name}</p>
              <Link
                to={`/assets/${ticket.hardware_asset.id}`}
                className="inline-block text-xs font-semibold text-indigo-600 hover:underline pt-1"
              >
                자산 상세 및 수리 이력 보기 →
              </Link>
            </div>
          )}

          {/* CSAT Satisfaction Rating */}
          {isRequester && (ticket.status === 'RESOLVED' || ticket.status === 'CLOSED') && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-5 space-y-2.5">
              <h2 className="text-sm font-bold text-emerald-900">IT 지원 만족도 평가 (CSAT)</h2>
              <p className="text-xs text-emerald-800">
                {ticket.csat_score
                  ? `평가해 주셔서 감사합니다! (${ticket.csat_score} / 5점)`
                  : '이번 IT 지원 처리에 얼마나 만족하셨나요?'}
              </p>
              <div className="flex gap-1.5">
                {[1, 2, 3, 4, 5].map((score) => (
                  <button
                    key={score}
                    type="button"
                    onClick={() => csatMutation.mutate(score)}
                    className={`rounded-lg p-1.5 transition cursor-pointer ${
                      (ticket.csat_score ?? 0) >= score
                        ? 'text-amber-500'
                        : 'text-slate-300 hover:text-amber-400'
                    }`}
                  >
                    <Star className="h-5 w-5 fill-current" />
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
