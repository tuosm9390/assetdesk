import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, CheckCheck } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/features/auth/AuthContext';
import type { NotificationListResponse } from '@/features/kb/types';
import { apiFetch, getAccessToken } from '@/lib/api';

export function NotificationBell() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);

  const notifQuery = useQuery({
    queryKey: ['notifications', user?.id],
    queryFn: () => apiFetch<NotificationListResponse>('/api/v1/notifications'),
    enabled: Boolean(user),
  });

  useEffect(() => {
    if (!user) return;
    const token = getAccessToken();
    if (!token) return;

    const es = new EventSource(`/api/v1/notifications/stream?token=${encodeURIComponent(token)}`);
    const handleEvent = () => {
      queryClient.invalidateQueries({ queryKey: ['notifications', user.id] });
    };
    es.addEventListener('notification', handleEvent);

    return () => {
      es.removeEventListener('notification', handleEvent);
      es.close();
    };
  }, [user, queryClient]);

  const markReadMutation = useMutation({
    mutationFn: (id: number) => apiFetch(`/api/v1/notifications/${id}/read`, { method: 'PATCH' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications', user?.id] }),
  });

  const markAllMutation = useMutation({
    mutationFn: () => apiFetch('/api/v1/notifications/read-all', { method: 'POST' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications', user?.id] }),
  });

  const unread = notifQuery.data?.unread_count ?? 0;

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="relative rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50 cursor-pointer"
        aria-label="실시간 알림"
      >
        <Bell className="h-4 w-4" />
        {unread > 0 && (
          <span className="absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white">
            {unread > 9 ? '9+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-xl border border-slate-200 bg-white shadow-lg z-40 overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <span className="text-xs font-bold text-slate-900">
              실시간 알림 ({unread}건 미읽음)
            </span>
            {unread > 0 && (
              <button
                type="button"
                onClick={() => markAllMutation.mutate()}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 hover:underline cursor-pointer"
              >
                <CheckCheck className="h-3.5 w-3.5" />
                모두 읽음
              </button>
            )}
          </div>

          <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
            {notifQuery.data?.items.length === 0 ? (
              <p className="p-6 text-center text-xs text-slate-400">새로운 알림이 없습니다.</p>
            ) : (
              notifQuery.data?.items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    if (!item.is_read) markReadMutation.mutate(item.id);
                    setOpen(false);
                    if (item.link_url) navigate(item.link_url);
                  }}
                  className={`w-full px-4 py-3 text-left transition hover:bg-slate-50 cursor-pointer ${
                    item.is_read ? 'bg-white' : 'bg-indigo-50/40'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-bold text-slate-900">{item.title}</p>
                    {!item.is_read && <span className="h-2 w-2 rounded-full bg-indigo-600 shrink-0" />}
                  </div>
                  <p className="mt-1 text-xs text-slate-600 line-clamp-2">{item.message}</p>
                  <p className="mt-1 text-[10px] text-slate-400">
                    {new Date(item.created_at).toLocaleString('ko-KR')}
                  </p>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
