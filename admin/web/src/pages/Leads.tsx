import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { get, qs, type Lead } from '../api';
import { useAuth } from '../auth';
import { ago, dateTime, label, money } from '../format';
import { Alert, Empty, Flags, PageHead, StatusPill, useLoad } from '../ui';
import { NewLeadDialog, useLeadMeta, useUserOptions } from './leadShared';

const VIEWS = [
  ['open', 'Open'],
  ['overdue', 'Overdue'],
  ['no_reply', 'No reply'],
  ['all', 'All'],
  ['archived', 'Archived'],
] as const;

export default function Leads() {
  const { can, me } = useAuth();
  const nav = useNavigate();
  const meta = useLeadMeta();
  const users = useUserOptions();
  const [params, setParams] = useSearchParams();
  const [creating, setCreating] = useState(false);
  const view = params.get('view') ?? 'open';
  const filters = {
    view,
    q: params.get('q') ?? '',
    owner_id: params.get('owner_id') ?? '',
    source: params.get('source') ?? '',
    lang: params.get('lang') ?? '',
  };
  const { data, error } = useLoad(() => get<{ items: Lead[]; total: number }>(`/api/leads${qs(filters)}`), [JSON.stringify(filters)]);

  const setParam = (k: string, v: string) => {
    const next = new URLSearchParams(params);
    if (v) next.set(k, v);
    else next.delete(k);
    setParams(next, { replace: true });
  };
  const views = me?.role === 'owner' ? [...VIEWS, ['deleted', 'Deleted'] as const] : VIEWS;

  return (
    <>
      <PageHead eyebrow="02 — Sales" title="Leads">
        {can('leads:write') && (
          <button className="btn btn--gold" onClick={() => setCreating(true)}>
            New lead
          </button>
        )}
      </PageHead>

      <div className="toolbar">
        <div className="tabs" role="tablist" aria-label="Lead views">
          {views.map(([v, text]) => (
            <button key={v} role="tab" aria-selected={view === v} className={view === v ? 'is-on' : ''} onClick={() => setParam('view', v === 'open' ? '' : v)}>
              {text}
            </button>
          ))}
        </div>
        <input className="search" type="search" placeholder="Search name, company, email, phone" defaultValue={filters.q} onChange={(e) => setParam('q', e.target.value)} aria-label="Search leads" />
        <select value={filters.owner_id} onChange={(e) => setParam('owner_id', e.target.value)} aria-label="Owner">
          <option value="">All owners</option>
          {users.map((u) => (
            <option key={u.id} value={u.id}>
              {u.name}
            </option>
          ))}
        </select>
        <select value={filters.source} onChange={(e) => setParam('source', e.target.value)} aria-label="Source">
          <option value="">All sources</option>
          {meta?.sources.map((s) => (
            <option key={s} value={s}>
              {label(s)}
            </option>
          ))}
        </select>
        <select value={filters.lang} onChange={(e) => setParam('lang', e.target.value)} aria-label="Language">
          <option value="">All languages</option>
          <option value="hy">HY</option>
          <option value="ru">RU</option>
          <option value="en">EN</option>
        </select>
      </div>

      <Alert>{error}</Alert>
      {data && data.items.length === 0 && <Empty>No leads here.</Empty>}
      {data && data.items.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Lead</th>
                <th>Status</th>
                <th>Next action</th>
                <th>Owner</th>
                <th>Source</th>
                <th className="num">Value</th>
                <th>Received</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((l) => (
                <tr key={l.id} onClick={() => nav(`/leads/${l.id}`)} className="clickable">
                  <td>
                    <Link to={`/leads/${l.id}`} className="strong" onClick={(e) => e.stopPropagation()}>
                      {l.company || l.name}
                    </Link>
                    {l.company && <span className="muted small"> · {l.name}</span>}
                    <span className="lang">{l.lang}</span>
                    <Flags flags={l.flags} />
                  </td>
                  <td>
                    <StatusPill status={l.status} />
                  </td>
                  <td className={l.flags.overdue ? 'text-amber' : ''}>
                    {l.next_action ? (
                      <>
                        {l.next_action}
                        <span className="muted small"> · {dateTime(l.next_action_due)}</span>
                      </>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td>{l.owner?.name ?? <span className="muted">Unassigned</span>}</td>
                  <td>{label(l.source)}</td>
                  <td className="num">{money(l.value_cents)}</td>
                  <td className="muted">{ago(l.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small table-foot">{data.total} leads</p>
        </div>
      )}
      {creating && <NewLeadDialog onClose={() => setCreating(false)} onCreated={(l) => nav(`/leads/${l.id}`)} />}
    </>
  );
}
