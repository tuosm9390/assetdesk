import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Calendar, Plus, Save, SlidersHorizontal, Trash2 } from 'lucide-react';
import {
  TICKET_PRIORITY_META,
  type Holiday,
  type SlaPolicy,
} from '@/features/tickets/types';
import { apiFetch, ApiError } from '@/lib/api';

export function SlaAdminPage() {
  const queryClient = useQueryClient();
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [newHolidayDate, setNewHolidayDate] = useState('');
  const [newHolidayName, setNewHolidayName] = useState('');

  const policiesQuery = useQuery({
    queryKey: ['sla-policies'],
    queryFn: () => apiFetch<SlaPolicy[]>('/api/v1/admin/sla-policies'),
  });

  const holidaysQuery = useQuery({
    queryKey: ['holidays'],
    queryFn: () => apiFetch<Holiday[]>('/api/v1/admin/holidays'),
  });

  const addHolidayMutation = useMutation({
    mutationFn: () =>
      apiFetch('/api/v1/admin/holidays', {
        method: 'POST',
        body: JSON.stringify({ holiday_date: newHolidayDate, name: newHolidayName }),
      }),
    onSuccess: () => {
      setNewHolidayDate('');
      setNewHolidayName('');
      setError(null);
      setMessage('공휴일이 등록되었습니다.');
      queryClient.invalidateQueries({ queryKey: ['holidays'] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : '공휴일 등록 실패'),
  });

  const deleteHolidayMutation = useMutation({
    mutationFn: (dateStr: string) =>
      apiFetch(`/api/v1/admin/holidays/${dateStr}`, { method: 'DELETE' }),
    onSuccess: () => {
      setError(null);
      setMessage('공휴일이 삭제되었습니다.');
      queryClient.invalidateQueries({ queryKey: ['holidays'] });
    },
    onError: (err) => setError(err instanceof ApiError ? err.message : '공휴일 삭제 실패'),
  });

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">SLA 정책 및 공휴일 관리</h1>
        <p className="mt-1 text-sm text-slate-500">
          우선순위(P1~P4)별 최초 응답·해결 목표 시간과 KST 영업시간(월~금 09:00~18:00) 제외
          공휴일을 설정합니다.
        </p>
      </div>

      {message && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {message}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* SLA Policies */}
      <section className="rounded-xl border border-slate-200 bg-white overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-4 flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-indigo-600" />
          <h2 className="text-sm font-bold text-slate-900">우선순위별 SLA 목표 시간</h2>
        </div>

        <div className="divide-y divide-slate-100">
          {policiesQuery.data?.map((policy) => (
            <SlaPolicyRow
              key={policy.id}
              policy={policy}
              onSaved={(msg) => {
                setError(null);
                setMessage(msg);
                queryClient.invalidateQueries({ queryKey: ['sla-policies'] });
              }}
              onError={(errMsg) => {
                setMessage(null);
                setError(errMsg);
              }}
            />
          ))}
        </div>
      </section>

      {/* Public Holidays */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
        <div className="flex items-center gap-2">
          <Calendar className="h-4 w-4 text-indigo-600" />
          <h2 className="text-sm font-bold text-slate-900">
            영업시간 제외 공휴일 ({holidaysQuery.data?.length ?? 0}일)
          </h2>
        </div>

        <form
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            if (!newHolidayDate || !newHolidayName.trim()) return;
            addHolidayMutation.mutate();
          }}
          className="flex flex-wrap items-center gap-2.5"
        >
          <input
            type="date"
            required
            value={newHolidayDate}
            onChange={(e) => setNewHolidayDate(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="text"
            required
            value={newHolidayName}
            onChange={(e) => setNewHolidayName(e.target.value)}
            placeholder="공휴일명 (예: 임시공휴일)"
            className="flex-1 min-w-[200px] rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={addHolidayMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            공휴일 추가
          </button>
        </form>

        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3 pt-2">
          {holidaysQuery.data?.map((h) => (
            <div
              key={h.holiday_date}
              className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
            >
              <div>
                <p className="font-semibold text-slate-800">{h.name}</p>
                <p className="text-xs font-mono text-slate-500">{h.holiday_date}</p>
              </div>
              <button
                type="button"
                onClick={() => deleteHolidayMutation.mutate(h.holiday_date)}
                className="rounded-md p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 cursor-pointer"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

function SlaPolicyRow({
  policy,
  onSaved,
  onError,
}: {
  policy: SlaPolicy;
  onSaved: (msg: string) => void;
  onError: (err: string) => void;
}) {
  const [firstResp, setFirstResp] = useState(String(policy.first_response_minutes));
  const [resolution, setResolution] = useState(String(policy.resolution_minutes));
  const [bizOnly, setBizOnly] = useState(policy.business_hours_only);

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch(`/api/v1/admin/sla-policies/${policy.priority}`, {
        method: 'PATCH',
        body: JSON.stringify({
          first_response_minutes: Number(firstResp),
          resolution_minutes: Number(resolution),
          business_hours_only: bizOnly,
        }),
      }),
    onSuccess: () => onSaved(`${policy.priority} SLA 정책이 저장되었습니다.`),
    onError: (err) => onError(err instanceof ApiError ? err.message : 'SLA 저장 실패'),
  });

  const meta = TICKET_PRIORITY_META[policy.priority];

  return (
    <div className="p-4 flex flex-wrap items-center justify-between gap-4">
      <div className="min-w-[110px]">
        <span className={`rounded-md px-2.5 py-1 text-xs font-bold ${meta.badge}`}>
          {meta.label}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-4 text-xs">
        <label className="flex items-center gap-2">
          <span className="text-slate-500">최초 응답(분)</span>
          <input
            type="number"
            min={5}
            value={firstResp}
            onChange={(e) => setFirstResp(e.target.value)}
            className="w-20 rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm font-mono"
          />
        </label>
        <label className="flex items-center gap-2">
          <span className="text-slate-500">해결 목표(분)</span>
          <input
            type="number"
            min={15}
            value={resolution}
            onChange={(e) => setResolution(e.target.value)}
            className="w-24 rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm font-mono"
          />
        </label>
        <label className="inline-flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={bizOnly}
            onChange={(e) => setBizOnly(e.target.checked)}
            className="rounded border-slate-300 text-indigo-600"
          />
          <span className="text-slate-700 font-medium">영업시간만 산정</span>
        </label>
      </div>

      <button
        type="button"
        disabled={mutation.isPending}
        onClick={() => mutation.mutate()}
        className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 cursor-pointer"
      >
        <Save className="h-3.5 w-3.5" />
        저장
      </button>
    </div>
  );
}
