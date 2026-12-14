export type UserRole = 'EMPLOYEE' | 'AGENT' | 'ADMIN';

export interface DepartmentSummary {
  id: number;
  name: string;
  code: string;
}

export interface UserSummary {
  id: number;
  email: string;
  name: string;
  job_title: string;
  role: UserRole;
  status: string;
  department: DepartmentSummary | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserSummary;
}

export interface DemoAccountInfo {
  role: UserRole;
  label: string;
  description: string;
  email: string;
  name: string;
  department: string;
}

export interface DemoAccountsResponse {
  demo_mode: boolean;
  accounts: DemoAccountInfo[];
}

export interface WorkspaceOverviewResponse {
  role: UserRole;
  my_assets_count: number;
  my_licenses_count: number;
  my_open_tickets_count: number;
  total_assets_count: number | null;
  in_stock_assets_count: number | null;
  open_tickets_count: number | null;
  urgent_tickets_count: number | null;
  total_licenses_count: number | null;
  kb_articles_count: number;
}
