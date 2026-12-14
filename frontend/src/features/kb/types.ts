import type { UserSummary } from '@/features/auth/types';
import type { TicketCategory } from '@/features/tickets/types';

export interface KbArticle {
  id: number;
  title: string;
  category: TicketCategory;
  tags: string;
  content: string;
  author_id: number;
  author: UserSummary | null;
  view_count: number;
  helpful_count: number;
  is_published: boolean;
  created_at: string;
  updated_at: string;
}

export interface KbSuggestItem {
  id: number;
  title: string;
  category: TicketCategory;
  tags: string;
  snippet: string;
  view_count: number;
  helpful_count: number;
}

export interface NotificationItem {
  id: number;
  user_id: number;
  type: string;
  title: string;
  message: string;
  link_url: string;
  is_read: boolean;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  unread_count: number;
}

export interface AuditLogItem {
  id: number;
  actor_id: number | null;
  actor: UserSummary | null;
  target_type: string;
  target_id: number;
  action: string;
  before_state: Record<string, unknown> | null;
  after_state: Record<string, unknown> | null;
  created_at: string;
}

export interface PaginatedAuditLogs {
  items: AuditLogItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface ChartBucket {
  key: string;
  name: string;
  value: number;
}

export interface DashboardSummary {
  open_tickets: number;
  urgent_open_tickets: number;
  sla_compliance_rate: number;
  avg_mttr_minutes: number | null;
  avg_csat_score: number | null;
  asset_utilization_rate: number;
  monthly_saas_cost: number;
  tickets_by_status: ChartBucket[];
  tickets_by_category: ChartBucket[];
  assets_by_status: ChartBucket[];
  expiring_warranties: {
    id: number;
    asset_tag: string;
    name: string;
    warranty_expires_at: string;
    days_left: number;
  }[];
  expiring_licenses: {
    id: number;
    name: string;
    vendor: string;
    renewal_date: string;
    days_left: number;
    used_seats: number;
    total_seats: number;
  }[];
}
