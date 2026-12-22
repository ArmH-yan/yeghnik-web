export const money = (cents: number | null | undefined, currency = 'USD') =>
  cents == null ? '—' : new Intl.NumberFormat('en-US', { style: 'currency', currency, maximumFractionDigits: 0 }).format(cents / 100);

export const dateTime = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—';

export const date = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) : '—';

export function ago(iso: string): string {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}

const LABELS: Record<string, string> = {
  new: 'New',
  contacted: 'Contacted',
  call_booked: 'Call booked',
  proposal_sent: 'Proposal sent',
  won: 'Won',
  lost: 'Lost',
  not_a_fit: 'Not a fit',
  lt_500: '< $500',
  '500_2k': '$500–2k',
  '2k_8k': '$2k–8k',
  '8k_plus': '$8k+',
  unknown: 'Unknown',
  chose_competitor: 'Chose competitor',
  no_reply: 'No reply',
  'website-form': 'Website form',
  booking: 'Booking',
  wholesale: 'Wholesale & distribution',
  logistics: 'Logistics & transport',
  hospitality: 'Restaurants & hotels',
};

export const label = (key: string | null | undefined) =>
  key == null ? '—' : (LABELS[key] ?? key.charAt(0).toUpperCase() + key.slice(1).replace(/[_-]/g, ' '));

// <input type="datetime-local"> works in local time without a zone.
export function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
export const fromLocalInput = (v: string) => (v ? new Date(v).toISOString() : null);
