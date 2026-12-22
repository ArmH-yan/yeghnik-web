// Thin fetch wrapper. Every unsafe request carries the CSRF header the API requires.

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, detail: unknown) {
    super(typeof detail === 'string' ? detail : messageFrom(detail));
    this.status = status;
    this.detail = detail;
  }
}

function messageFrom(detail: unknown): string {
  if (Array.isArray(detail)) {
    // FastAPI validation errors
    return detail.map((d: { loc?: string[]; msg?: string }) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`).join('; ');
  }
  if (detail && typeof detail === 'object' && 'message' in detail) return String((detail as { message: unknown }).message);
  return 'Request failed';
}

let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}

export async function api<T = unknown>(path: string, init: { method?: string; body?: unknown; quiet401?: boolean } = {}): Promise<T> {
  const method = init.method ?? 'GET';
  const res = await fetch(path, {
    method,
    credentials: 'same-origin',
    headers: {
      ...(init.body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      ...(method !== 'GET' ? { 'X-Requested-With': 'yeghnik-admin' } : {}),
    },
    body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
  });
  if (res.status === 204) return undefined as T;
  const data = res.headers.get('content-type')?.includes('json') ? await res.json() : await res.text();
  if (!res.ok) {
    if (res.status === 401 && !init.quiet401) onUnauthorized?.();
    throw new ApiError(res.status, (data as { detail?: unknown })?.detail ?? data);
  }
  return data as T;
}

export const get = <T>(path: string) => api<T>(path);
export const post = <T>(path: string, body?: unknown) => api<T>(path, { method: 'POST', body: body ?? {} });
export const patch = <T>(path: string, body: unknown) => api<T>(path, { method: 'PATCH', body });
export const put = <T>(path: string, body: unknown) => api<T>(path, { method: 'PUT', body });
export const del = <T>(path: string) => api<T>(path, { method: 'DELETE' });

export function qs(params: Record<string, string | number | undefined | null | string[]>): string {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === '') continue;
    if (Array.isArray(v)) v.forEach((x) => u.append(k, x));
    else u.set(k, String(v));
  }
  const s = u.toString();
  return s ? `?${s}` : '';
}

// --- Types (mirror the API's response models) -------------------------------------------------------------------

export type Me = { id: number; name: string; email: string; role: 'owner' | 'sales' | 'delivery'; permissions: string[] };
export type UserRef = { id: number; name: string };
export type UserOption = { id: number; name: string; role: string };

export type Lead = {
  id: number;
  name: string;
  company: string | null;
  company_type: string | null;
  email: string | null;
  phone: string | null;
  lang: 'en' | 'hy' | 'ru';
  source: string;
  utm_source: string | null;
  utm_medium: string | null;
  utm_campaign: string | null;
  page_url: string | null;
  message: string | null;
  package_slug: string | null;
  services: string[];
  budget_range: string;
  estimated_value_cents: number | null;
  value_cents: number;
  status: string;
  lost_reason: string | null;
  owner: UserRef | null;
  next_action: string | null;
  next_action_due: string | null;
  first_reply_at: string | null;
  client_id: number | null;
  archived_at: string | null;
  deleted_at: string | null;
  created_at: string;
  flags: { is_new: boolean; overdue: boolean; no_reply: boolean };
};
export type Activity = { id: number; type: string; body: string; created_at: string; user: UserRef | null };
export type LeadDetail = Lead & { activities: Activity[] };
export type LeadMeta = {
  statuses: string[];
  open_statuses: string[];
  sources: string[];
  lost_reasons: string[];
  budget_ranges: string[];
  activity_types: string[];
  langs: string[];
  company_types: string[];
  services: { slug: string; name: string; active: boolean }[];
};
export type BoardColumn = { status: string; count: number; value_cents: number; items: Lead[] };

export type Contact = { id: number; name: string; role: string | null; email: string | null; phone: string | null; is_main: boolean };
export type Client = {
  id: number;
  name: string;
  legal_name: string | null;
  tax_id: string | null;
  country: string | null;
  city: string | null;
  lang: 'en' | 'hy' | 'ru';
  status: string;
  tags: string[];
  notes: string | null;
  created_at: string;
  main_contact: Contact | null;
};
export type ClientDetail = Client & { contacts: Contact[]; leads: { id: number; name: string; status: string; created_at: string }[] };

export type Lang = 'en' | 'hy' | 'ru';
export type PackageText = { name: string; short: string; features: string[] };
export type Package = {
  id: number;
  slug: string;
  price_from_cents: number;
  is_published: boolean;
  is_highlighted: boolean;
  sort: number;
  text: Partial<Record<Lang, PackageText>>;
  milestones: { title: string; pct_of_price: number }[];
  missing: Lang[];
};
export type CarePlan = {
  id: number;
  slug: string;
  price_month_cents: number;
  response_target_h: number;
  included_dev_h: number;
  is_published: boolean;
  sort: number;
  text: Partial<Record<Lang, { name: string; body: string }>>;
  missing: Lang[];
};
export type Service = { id: number; slug: string; name: Record<Lang, string>; is_published: boolean };
export type AddOn = { id: number; name: string; unit_price_cents: number; unit: string };

export type TeamUser = {
  id: number;
  name: string;
  email: string;
  role: string;
  active: boolean;
  two_factor: boolean;
  locked: boolean;
  last_login_at: string | null;
};
export type AuditRow = {
  id: number;
  at: string;
  user: string | null;
  action: string;
  entity: string;
  entity_id: string | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  ip: string | null;
};
export type Dashboard = {
  open_pipeline: { count: number; value_cents: number } | null;
  win_rate: { won: number; closed: number; rate: number | null } | null;
  median_first_reply_h: number | null;
  first_reply_target_h?: number;
  mrr_cents: number | null;
  overdue: unknown;
  attention: { kind: string; id: number; title: string; reasons: string[]; owner: string | null; due: string | null }[];
};
export type WorkingHours = { timezone: string; days: number[]; start: string; end: string };
