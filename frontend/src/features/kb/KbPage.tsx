import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BookOpen, Eye, Plus, Search, ThumbsUp, Trash2, X } from 'lucide-react';
import { useAuth } from '@/features/auth/AuthContext';
import type { KbArticle } from '@/features/kb/types';
import { TICKET_CATEGORY_LABELS, type TicketCategory } from '@/features/tickets/types';
import { apiFetch, ApiError } from '@/lib/api';

export function KbPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const isStaff = user?.role === 'AGENT' || user?.role === 'ADMIN';

  const [category, setCategory] = useState<TicketCategory | ''>('');
  const [keyword, setKeyword] = useState('');
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  const params = new URLSearchParams();
  if (category) params.set('category', category);
  if (keyword.trim()) params.set('keyword', keyword.trim());

  const listQuery = useQuery({
    queryKey: ['kb-articles', category, keyword],
    queryFn: () => apiFetch<KbArticle[]>(`/api/v1/kb/articles?${params.toString()}`),
  });

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">지식베이스 (IT 셀프서비스 FAQ)</h1>
          <p className="mt-1 text-sm text-slate-500">
            자주 발생하는 VPN·장비·라이선스 문제 해결 가이드를 검색해 티켓 등록 전에 빠르게 해결하세요.
          </p>
        </div>

        {isStaff && (
          <button
            type="button"
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            새 가이드 작성
          </button>
        )}
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="VPN, MacBook, 라이선스 등 키워드 검색..."
            className="w-full rounded-lg border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value as TicketCategory | '')}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
        >
          <option value="">전체 카테고리</option>
          {(Object.keys(TICKET_CATEGORY_LABELS) as TicketCategory[]).map((c) => (
            <option key={c} value={c}>
              {TICKET_CATEGORY_LABELS[c]}
            </option>
          ))}
        </select>
      </div>

      {/* Articles Grid */}
      {listQuery.isLoading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-400">
          가이드를 불러오는 중...
        </div>
      ) : listQuery.data?.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-400">
          검색 결과가 없습니다.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {listQuery.data?.map((art) => (
            <button
              key={art.id}
              type="button"
              onClick={() => setSelectedId(art.id)}
              className="rounded-xl border border-slate-200 bg-white p-5 text-left hover:border-indigo-300 transition flex flex-col justify-between gap-3 cursor-pointer"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                    {TICKET_CATEGORY_LABELS[art.category]}
                  </span>
                  <div className="flex items-center gap-3 text-xs text-slate-400">
                    <span className="inline-flex items-center gap-1">
                      <Eye className="h-3.5 w-3.5" />
                      {art.view_count}
                    </span>
                    <span className="inline-flex items-center gap-1 text-emerald-600 font-medium">
                      <ThumbsUp className="h-3.5 w-3.5" />
                      {art.helpful_count}
                    </span>
                  </div>
                </div>
                <h3 className="mt-2.5 text-base font-bold text-slate-900">{art.title}</h3>
                <p className="mt-1.5 text-xs text-slate-600 line-clamp-2 whitespace-pre-line">
                  {art.content.replace(/[#*_`]/g, '')}
                </p>
              </div>

              {art.tags && (
                <div className="flex flex-wrap gap-1.5 pt-2 border-t border-slate-100">
                  {art.tags.split(',').map((tag) => (
                    <span
                      key={tag}
                      className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600"
                    >
                      #{tag.trim()}
                    </span>
                  ))}
                </div>
              )}
            </button>
          ))}
        </div>
      )}

      {selectedId !== null && (
        <ArticleReaderModal
          articleId={selectedId}
          isStaff={isStaff}
          onClose={() => setSelectedId(null)}
          onChanged={() => {
            queryClient.invalidateQueries({ queryKey: ['kb-articles'] });
            queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
          }}
        />
      )}

      {showCreate && (
        <CreateKbModal
          onClose={() => setShowCreate(false)}
          onSuccess={() => {
            setShowCreate(false);
            queryClient.invalidateQueries({ queryKey: ['kb-articles'] });
            queryClient.invalidateQueries({ queryKey: ['workspace-overview'] });
          }}
        />
      )}
    </div>
  );
}

function ArticleReaderModal({
  articleId,
  isStaff,
  onClose,
  onChanged,
}: {
  articleId: number;
  isStaff: boolean;
  onClose: () => void;
  onChanged: () => void;
}) {
  const queryClient = useQueryClient();
  const [voted, setVoted] = useState(false);

  const detailQuery = useQuery({
    queryKey: ['kb-article-detail', articleId],
    queryFn: () => apiFetch<KbArticle>(`/api/v1/kb/articles/${articleId}`),
  });

  const helpfulMutation = useMutation({
    mutationFn: () => apiFetch(`/api/v1/kb/articles/${articleId}/helpful`, { method: 'POST' }),
    onSuccess: () => {
      setVoted(true);
      queryClient.invalidateQueries({ queryKey: ['kb-article-detail', articleId] });
      onChanged();
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => apiFetch(`/api/v1/kb/articles/${articleId}`, { method: 'DELETE' }),
    onSuccess: () => {
      onChanged();
      onClose();
    },
  });

  const art = detailQuery.data;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-2xl max-h-[85vh] flex flex-col rounded-2xl bg-white shadow-xl border border-slate-200 overflow-hidden">
        <div className="flex items-start justify-between gap-3 border-b border-slate-200 px-6 py-4">
          <div className="space-y-1">
            <span className="inline-flex items-center gap-1 rounded bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
              <BookOpen className="h-3 w-3" />
              {art ? TICKET_CATEGORY_LABELS[art.category] : '가이드'}
            </span>
            <h3 className="text-lg font-bold text-slate-900">{art?.title ?? '불러오는 중...'}</h3>
          </div>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-slate-600 cursor-pointer">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6 overflow-y-auto space-y-4">
          {art ? (
            <>
              <div className="text-xs text-slate-400 flex items-center gap-3">
                <span>작성자: {art.author?.name ?? '-'}</span>
                <span>조회 {art.view_count}회</span>
                <span>도움됨 {art.helpful_count}회</span>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-100 p-5 text-sm text-slate-800 whitespace-pre-wrap leading-relaxed">
                {art.content}
              </div>
            </>
          ) : (
            <p className="text-sm text-slate-400">문서 내용을 불러오는 중...</p>
          )}
        </div>

        <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-6 py-3.5">
          <div>
            {isStaff && (
              <button
                type="button"
                disabled={deleteMutation.isPending}
                onClick={() => deleteMutation.mutate()}
                className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer"
              >
                <Trash2 className="h-3.5 w-3.5" />
                삭제
              </button>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={voted || helpfulMutation.isPending}
              onClick={() => helpfulMutation.mutate()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-300 bg-emerald-50 px-3.5 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100 disabled:opacity-60 cursor-pointer"
            >
              <ThumbsUp className="h-3.5 w-3.5" />
              {voted ? '도움이 됐다고 표시함' : '이 가이드가 도움이 됐어요'}
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg bg-slate-900 px-4 py-1.5 text-xs font-semibold text-white cursor-pointer"
            >
              닫기
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function CreateKbModal({ onClose, onSuccess }: { onClose: () => void; onSuccess: () => void }) {
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState<TicketCategory>('HARDWARE');
  const [tags, setTags] = useState('');
  const [content, setContent] = useState('');
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      apiFetch('/api/v1/kb/articles', {
        method: 'POST',
        body: JSON.stringify({ title, category, tags, content, is_published: true }),
      }),
    onSuccess,
    onError: (err) => setError(err instanceof ApiError ? err.message : '문서 등록 실패'),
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
          <h3 className="text-base font-bold text-slate-900">새 지식베이스 가이드 작성</h3>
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
            <div className="col-span-2">
              <label className="block text-xs font-semibold text-slate-700">태그 (쉼표 구분)</label>
              <input
                value={tags}
                onChange={(e) => setTags(e.target.value)}
                placeholder="vpn,네트워크,macOS"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">제목 *</label>
            <input
              required
              minLength={2}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">본문 *</label>
            <textarea
              required
              minLength={5}
              rows={6}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="문제 해결 단계를 번호로 정리해 주세요..."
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
              {mutation.isPending ? '저장 중...' : '게시'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
