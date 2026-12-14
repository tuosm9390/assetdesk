import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ChevronDown, ChevronRight, ShieldAlert } from 'lucide-react';
import type { AuditLogItem, PaginatedAuditLogs } from '@/features/kb/types';
import { apiFetch } from '@/lib/api';

const TARGET_TYPES = ['HARDWARE_ASSET', 'SOFTWARE_LICENSE', 'TICKET', 'SLA', 'KB_ARTICLE'];
const ACTIONS = ['CREATE', 'UPDATE', 'STATUS_CHANGE', 'ASSIGN', 'RETURN', 'REVOKE', 'DELETE'];

export function AuditLogsPage() {
  const [targetType, setTargetType] = useState('');
  const [action, setAction] = useState('');
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const params = new URLSearchParams();
  if (targetType) params.set('target_type', targetType);
  if (action) params.set('action', action);

  const logsQuery = useQuery({
    queryKey: ['audit-logs', targetType, action],
    queryFn: () => apiFetch<PaginatedAuditLogs>(`/api/v1/audit-logs?${params.toString()}`),
  });

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <ShieldAlert className="h-6 w-6 text-indigo-600" />
          감사 로그 (Audit Log · Diff 추적)
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          자산 지급·회수, 라이선스 할당, 티켓 상태 전이, SLA 정책 변경의 전/후 스냅샷(JSON Diff)을
          추적합니다.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <select
          value={targetType}
          onChange={(e) => setTargetType(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="">전체 대상 리소스</option>
          {TARGET_TYPES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <select
          value={action}
          onChange={(e) => setAction(e.target.value)}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="">전체 액션</option>
          {ACTIONS.map((a) => (
            <option key={a} value={a}>
              {a}
            </option>
          ))}
        </select>
        <span className="ml-auto text-xs font-medium text-slate-500">
          총 {logsQuery.data?.total ?? 0}건
        </span>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
        {logsQuery.isLoading ? (
          <p className="p-8 text-center text-sm text-slate-400">감사 로그를 불러오는 중...</p>
        ) : logsQuery.data?.items.length === 0 ? (
          <p className="p-8 text-center text-sm text-slate-400">기록된 감사 로그가 없습니다.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {logsQuery.data?.items.map((log) => (
              <AuditLogRow
                key={log.id}
                log={log}
                isExpanded={expandedId === log.id}
                onToggle={() => setExpandedId(expandedId === log.id ? null : log.id)}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function AuditLogRow({
  log,
  isExpanded,
  onToggle,
}: {
  log: AuditLogItem;
  isExpanded: boolean;
  onToggle: () => void;
}) {
  const allKeys = Array.from(
    new Set([...Object.keys(log.before_state ?? {}), ...Object.keys(log.after_state ?? {})]),
  );

  return (
    <div>
      <button
        type="button"
        onClick={onToggle}
        className="w-full flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-left text-sm hover:bg-slate-50 transition cursor-pointer"
      >
        <div className="flex items-center gap-3">
          {isExpanded ? (
            <ChevronDown className="h-4 w-4 text-slate-400" />
          ) : (
            <ChevronRight className="h-4 w-4 text-slate-400" />
          )}
          <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-700">
            {log.target_type} #{log.target_id}
          </span>
          <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-bold text-indigo-700">
            {log.action}
          </span>
          <span className="text-xs text-slate-600">
            수행자: <strong>{log.actor?.name ?? 'System'}</strong>
          </span>
        </div>
        <span className="text-xs font-mono text-slate-400">
          {new Date(log.created_at).toLocaleString('ko-KR')}
        </span>
      </button>

      {isExpanded && (
        <div className="bg-slate-50 px-6 py-4 border-t border-slate-100">
          <div className="grid gap-4 md:grid-cols-2 text-xs">
            <div className="rounded-lg border border-slate-200 bg-white p-3">
              <p className="font-bold text-slate-500 uppercase mb-2">Before (변경 전)</p>
              {log.before_state ? (
                <div className="space-y-1 font-mono">
                  {allKeys.map((k) => {
                    const beforeVal = log.before_state?.[k];
                    const afterVal = log.after_state?.[k];
                    const changed = JSON.stringify(beforeVal) !== JSON.stringify(afterVal);
                    return (
                      <div
                        key={k}
                        className={`px-1.5 py-0.5 rounded ${changed ? 'bg-rose-50 text-rose-800' : 'text-slate-600'}`}
                      >
                        <span className="font-semibold">{k}:</span> {JSON.stringify(beforeVal ?? null)}
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="text-slate-400 italic">신규 생성 (이전 상태 없음)</p>
              )}
            </div>

            <div className="rounded-lg border border-slate-200 bg-white p-3">
              <p className="font-bold text-slate-500 uppercase mb-2">After (변경 후)</p>
              {log.after_state ? (
                <div className="space-y-1 font-mono">
                  {allKeys.map((k) => {
                    const beforeVal = log.before_state?.[k];
                    const afterVal = log.after_state?.[k];
                    const changed = JSON.stringify(beforeVal) !== JSON.stringify(afterVal);
                    return (
                      <div
                        key={k}
                        className={`px-1.5 py-0.5 rounded ${changed ? 'bg-emerald-50 text-emerald-800' : 'text-slate-600'}`}
                      >
                        <span className="font-semibold">{k}:</span> {JSON.stringify(afterVal ?? null)}
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="text-slate-400 italic">삭제됨 (이후 상태 없음)</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
