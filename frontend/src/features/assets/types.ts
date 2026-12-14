import type { UserSummary } from '@/features/auth/types';

export type AssetCategory = 'LAPTOP' | 'MONITOR' | 'PERIPHERAL' | 'MOBILE';
export type AssetStatus = 'IN_STOCK' | 'ASSIGNED' | 'IN_REPAIR' | 'LOST' | 'RETIRED';
export type ReturnCondition = 'GOOD' | 'DAMAGED' | 'LOST';

export interface HardwareAsset {
  id: number;
  asset_tag: string;
  serial_number: string;
  category: AssetCategory;
  name: string;
  manufacturer: string;
  model_name: string;
  status: AssetStatus;
  current_user_id: number | null;
  current_user: UserSummary | null;
  purchased_at: string | null;
  warranty_expires_at: string | null;
  purchase_price: number;
  location: string;
  created_at: string;
  updated_at: string;
}

export interface AssetAssignment {
  id: number;
  asset_id: number;
  user_id: number;
  assigned_by: number;
  assigned_at: string;
  returned_at: string | null;
  return_condition: ReturnCondition | null;
  note: string;
  user: UserSummary | null;
  assigner: UserSummary | null;
}

export interface LinkedTicketSummary {
  id: number;
  ticket_number: string;
  type: string;
  priority: string;
  status: string;
  title: string;
  created_at: string;
}

export interface HardwareAssetDetail extends HardwareAsset {
  assignments: AssetAssignment[];
  linked_tickets: LinkedTicketSummary[];
}

export interface PaginatedAssetsResponse {
  items: HardwareAsset[];
  total: number;
  page: number;
  page_size: number;
  status_counts: Record<AssetStatus, number>;
}

export const ASSET_CATEGORY_LABELS: Record<AssetCategory, string> = {
  LAPTOP: '노트북',
  MONITOR: '모니터',
  PERIPHERAL: '주변기기',
  MOBILE: '모바일',
};

export const ASSET_STATUS_META: Record<AssetStatus, { label: string; badge: string }> = {
  IN_STOCK: { label: '재고', badge: 'bg-emerald-100 text-emerald-800' },
  ASSIGNED: { label: '지급됨', badge: 'bg-sky-100 text-sky-800' },
  IN_REPAIR: { label: '수리중', badge: 'bg-amber-100 text-amber-800' },
  LOST: { label: '분실', badge: 'bg-rose-100 text-rose-800' },
  RETIRED: { label: '폐기', badge: 'bg-slate-200 text-slate-600' },
};

export function formatKrw(amount: number): string {
  return `${amount.toLocaleString('ko-KR')}원`;
}

export function isWarrantyExpiringSoon(dateStr: string | null): boolean {
  if (!dateStr) return false;
  const diffDays = (new Date(dateStr).getTime() - Date.now()) / (1000 * 60 * 60 * 24);
  return diffDays >= 0 && diffDays <= 30;
}
