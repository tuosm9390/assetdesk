import type { UserSummary } from '@/features/auth/types';

export type TicketType =
  | 'INCIDENT'
  | 'SERVICE_REQUEST'
  | 'ACCESS_REQUEST'
  | 'ONBOARDING'
  | 'OFFBOARDING';

export type TicketCategory = 'HARDWARE' | 'SOFTWARE' | 'NETWORK' | 'ACCOUNT' | 'SECURITY';
export type TicketPriority = 'P1' | 'P2' | 'P3' | 'P4';
export type TicketStatus =
  | 'OPEN'
  | 'IN_PROGRESS'
  | 'WAITING_FOR_USER'
  | 'RESOLVED'
  | 'CLOSED'
  | 'CANCELLED';

export type SlaStatus = 'ON_TRACK' | 'WARNING' | 'BREACHED' | 'PAUSED' | 'COMPLETED';

export interface TicketHardwareSummary {
  id: number;
  asset_tag: string;
  name: string;
  category: string;
  status: string;
}

export interface TicketLicenseSummary {
  id: number;
  name: string;
  vendor: string;
  plan_name: string;
}

export interface TicketChecklist {
  id: number;
  ticket_id: number;
  title: string;
  item_type: string;
  ref_id: number | null;
  is_completed: boolean;
  completed_by: number | null;
  completed_at: string | null;
  sort_order: number;
}

export interface TicketComment {
  id: number;
  ticket_id: number;
  author_id: number;
  content: string;
  is_internal: boolean;
  created_at: string;
  author: UserSummary | null;
}

export interface TicketAttachment {
  id: number;
  ticket_id: number;
  uploader_id: number;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  created_at: string;
}

export interface Ticket {
  id: number;
  ticket_number: string;
  type: TicketType;
  category: TicketCategory;
  priority: TicketPriority;
  status: TicketStatus;
  title: string;
  description: string;
  requester_id: number;
  assignee_id: number | null;
  target_user_id: number | null;
  hardware_asset_id: number | null;
  software_license_id: number | null;
  first_responded_at: string | null;
  sla_response_due_at: string | null;
  sla_resolution_due_at: string | null;
  sla_paused_at: string | null;
  sla_paused_total_minutes: number;
  resolved_at: string | null;
  closed_at: string | null;
  csat_score: number | null;
  created_at: string;
  updated_at: string;
  requester: UserSummary | null;
  assignee: UserSummary | null;
  target_user: UserSummary | null;
  hardware_asset: TicketHardwareSummary | null;
  software_license: TicketLicenseSummary | null;
  sla_status: SlaStatus;
  sla_remaining_minutes: number | null;
  checklist_total: number;
  checklist_completed: number;
}

export interface TicketDetail extends Ticket {
  checklists: TicketChecklist[];
  comments: TicketComment[];
  attachments: TicketAttachment[];
}

export interface PaginatedTicketsResponse {
  items: Ticket[];
  total: number;
  page: number;
  page_size: number;
  status_counts: Record<TicketStatus, number>;
}

export interface SlaPolicy {
  id: number;
  priority: TicketPriority;
  first_response_minutes: number;
  resolution_minutes: number;
  business_hours_only: boolean;
}

export interface Holiday {
  holiday_date: string;
  name: string;
}

export const TICKET_TYPE_LABELS: Record<TicketType, string> = {
  INCIDENT: '장애 신고',
  SERVICE_REQUEST: '장비·SW 요청',
  ACCESS_REQUEST: '계정·권한 요청',
  ONBOARDING: '입사 온보딩',
  OFFBOARDING: '퇴사 오프보딩',
};

export const TICKET_CATEGORY_LABELS: Record<TicketCategory, string> = {
  HARDWARE: '하드웨어',
  SOFTWARE: '소프트웨어',
  NETWORK: '네트워크',
  ACCOUNT: '계정·권한',
  SECURITY: '보안',
};

export const TICKET_PRIORITY_META: Record<
  TicketPriority,
  { label: string; badge: string; hint: string }
> = {
  P1: { label: 'P1 긴급', badge: 'bg-rose-100 text-rose-800', hint: '24x7 · 4시간 목표' },
  P2: { label: 'P2 높음', badge: 'bg-orange-100 text-orange-800', hint: '영업시간 · 8시간 목표' },
  P3: { label: 'P3 보통', badge: 'bg-sky-100 text-sky-800', hint: '영업시간 · 24시간 목표' },
  P4: { label: 'P4 낮음', badge: 'bg-slate-100 text-slate-700', hint: '영업시간 · 40시간 목표' },
};

export const TICKET_STATUS_META: Record<TicketStatus, { label: string; badge: string }> = {
  OPEN: { label: '접수됨', badge: 'bg-slate-100 text-slate-800' },
  IN_PROGRESS: { label: '처리 중', badge: 'bg-indigo-100 text-indigo-800' },
  WAITING_FOR_USER: { label: '사용자 대기', badge: 'bg-amber-100 text-amber-800' },
  RESOLVED: { label: '해결 완료', badge: 'bg-emerald-100 text-emerald-800' },
  CLOSED: { label: '종료', badge: 'bg-slate-200 text-slate-600' },
  CANCELLED: { label: '취소됨', badge: 'bg-rose-50 text-rose-600' },
};

export const SLA_STATUS_META: Record<SlaStatus, { label: string; badge: string }> = {
  ON_TRACK: { label: '정상', badge: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  WARNING: { label: '임박', badge: 'bg-amber-50 text-amber-800 border-amber-200' },
  BREACHED: { label: 'SLA 초과', badge: 'bg-rose-50 text-rose-700 border-rose-200' },
  PAUSED: { label: '일시정지', badge: 'bg-slate-100 text-slate-600 border-slate-200' },
  COMPLETED: { label: '완료', badge: 'bg-slate-50 text-slate-500 border-slate-200' },
};

export function formatMinutes(mins: number | null): string {
  if (mins === null) return '';
  const abs = Math.abs(mins);
  const hours = Math.floor(abs / 60);
  const rem = abs % 60;
  const text = hours > 0 ? `${hours}시간 ${rem}분` : `${rem}분`;
  return mins < 0 ? `+${text} 초과` : `${text} 남음`;
}
