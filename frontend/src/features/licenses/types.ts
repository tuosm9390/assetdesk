import type { UserSummary } from '@/features/auth/types';

export type LicenseType = 'SEAT_BASED' | 'SITE_WIDE';
export type BillingCycle = 'MONTHLY' | 'ANNUAL';
export type LicenseStatus = 'ACTIVE' | 'EXPIRING' | 'EXPIRED' | 'CANCELLED';

export interface SoftwareLicense {
  id: number;
  name: string;
  vendor: string;
  plan_name: string;
  license_type: LicenseType;
  total_seats: number;
  used_seats: number;
  available_seats: number;
  cost_per_seat: number;
  billing_cycle: BillingCycle;
  monthly_cost_estimate: number;
  renewal_date: string | null;
  days_until_renewal: number | null;
  status: LicenseStatus;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface LicenseAssignment {
  id: number;
  license_id: number;
  user_id: number;
  assigned_by: number;
  assigned_at: string;
  revoked_at: string | null;
  note: string;
  user: UserSummary | null;
  assigner: UserSummary | null;
}

export interface SoftwareLicenseDetail extends SoftwareLicense {
  assignments: LicenseAssignment[];
}

export interface MyLicense {
  assignment_id: number;
  license_id: number;
  name: string;
  vendor: string;
  plan_name: string;
  assigned_at: string;
  renewal_date: string | null;
  note: string;
}

export interface LicenseListSummary {
  items: SoftwareLicense[];
  total_licenses: number;
  total_seats: number;
  used_seats: number;
  expiring_soon_count: number;
  monthly_total_cost: number;
}

export const LICENSE_STATUS_META: Record<LicenseStatus, { label: string; badge: string }> = {
  ACTIVE: { label: '정상', badge: 'bg-emerald-100 text-emerald-800' },
  EXPIRING: { label: '갱신 임박', badge: 'bg-amber-100 text-amber-800' },
  EXPIRED: { label: '만료됨', badge: 'bg-rose-100 text-rose-800' },
  CANCELLED: { label: '해지됨', badge: 'bg-slate-200 text-slate-600' },
};
