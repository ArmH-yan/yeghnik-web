import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ApiError, del, get, patch, post, type LeadDetail } from '../api';
import { useAuth } from '../auth';
import { dateTime, fromLocalInput, label, money, toLocalInput } from '../format';
import { Alert, Field, Flags, Modal, PageHead, StatusPill, errorText, useLoad } from '../ui';
import { StatusDialog, needsDetails, serviceName, useLeadMeta, useUserOptions } from './leadShared';

export default function LeadPage() {
  const { id } = useParams();
  const nav = useNavigate();
  const { can, me } = useAuth();
  const meta = useLeadMeta();
  const users = useUserOptions();
  const { data: lead, setData, error } = useLoad(() => get<LeadDetail>(`/api/leads/${id}`), [id]);
  const [msg, setMsg] = useState('');
  const [pendingStatus, setPendingStatus] = useState<string | null>(null);
  const [converting, setConverting] = useState(false);
  const editable = can('leads:write') && !lead?.deleted_at;

  async function run(fn: () => Promise<LeadDetail | void>) {
    setMsg('');
    try {
      const r = await fn();
      if (r) setData(r);
    } catch (e) {
      setMsg(errorText(e));
    }
  }

  if (error) return <Alert>{error}</Alert>;
  if (!lead || !meta) return <div aria-busy="true" />;

  const changeStatus = (s: string) => (needsDetails(meta, s) ? setPendingStatus(s) : run(() => patch<LeadDetail>(`/api/leads/${lead.id}`, { status: s })));

  return (
    <>
      <PageHead eyebrow={`Lead #${lead.id} · ${label(lead.source)}`} title={lead.company || lead.name}>
        {editable && !lead.client_id && can('clients:write') && (
          <button className="btn btn--ghost" onClick={() => setConverting(true)}>
            Convert to client
          </button>
        )}
        {lead.client_id && (
          <Link className="btn btn--ghost" to={`/clients/${lead.client_id}`}>
            Open client →
          </Link>
        )}
        {editable &&
          (lead.archived_at ? (
            <button className="btn btn--ghost" onClick={() => run(() => post(`/api/leads/${lead.id}/unarchive`))}>
              Unarchive
            </button>
          ) : (
            <button className="btn btn--ghost" onClick={() => run(() => post(`/api/leads/${lead.id}/archive`))}>
              Archive
            </button>
          ))}
        {me?.role === 'owner' &&
          (lead.deleted_at ? (
            <button className="btn btn--ghost" onClick={() => run(() => post(`/api/leads/${lead.id}/restore`))}>
              Restore
            </button>
          ) : (
            <button
              className="btn btn--danger"
              onClick={() => confirm('Delete this lead? It can be restored for 30 days.') && run(async () => (await del(`/api/leads/${lead.id}`), nav('/leads')))}
            >
              Delete
            </button>
          ))}
      </PageHead>
      <Alert>{msg}</Alert>
      {lead.archived_at && <Alert kind="info">Archived {dateTime(lead.archived_at)}.</Alert>}
      {lead.deleted_at && <Alert kind="info">Deleted {dateTime(lead.deleted_at)}. Restorable for 30 days.</Alert>}

      <div className="detail">
        <div className="stack">
          <section className="panel">
            <div className="status-row">
              <StatusPill status={lead.status} />
              <Flags flags={lead.flags} />
              {editable && (
                <select aria-label="Change status" value="" onChange={(e) => e.target.value && changeStatus(e.target.value)}>
                  <option value="">Change status…</option>
                  {meta.statuses
                    .filter((s) => s !== lead.status)
                    .map((s) => (
                      <option key={s} value={s}>
                        {label(s)}
                      </option>
                    ))}
                </select>
              )}
            </div>
            {lead.status === 'lost' && <p className="small">Lost reason: {label(lead.lost_reason)}</p>}
            <NextAction key={`${lead.next_action}|${lead.next_action_due}`} lead={lead} editable={editable} onSave={(body) => run(() => patch<LeadDetail>(`/api/leads/${lead.id}`, body))} />
          </section>

          <section className="panel">
            <h2 className="panel__title">Timeline</h2>
            {editable && <ActivityForm onAdd={(type, body) => run(() => post<LeadDetail>(`/api/leads/${lead.id}/activities`, { type, body }))} />}
            <ol className="timeline">
              {lead.activities.map((a) => (
                <li key={a.id} className={`timeline__item timeline__item--${a.type}`}>
                  <span className="timeline__type">{label(a.type)}</span>
                  <p>{a.type === 'status' ? a.body.split(' → ').map(label).join(' → ') : a.body}</p>
                  <span className="muted small">
                    {a.user?.name ?? 'System'} · {dateTime(a.created_at)}
                  </span>
                </li>
              ))}
              <li className="timeline__item timeline__item--status">
                <span className="timeline__type">Received</span>
                <p>{lead.message || 'No message.'}</p>
                <span className="muted small">{dateTime(lead.created_at)}</span>
              </li>
            </ol>
          </section>
        </div>

        <aside className="stack">
          <section className="panel">
            <h2 className="panel__title">Contact</h2>
            <dl className="kv">
              <dt>Name</dt>
              <dd>{lead.name}</dd>
              <dt>Email</dt>
              <dd>{lead.email ? <a href={`mailto:${lead.email}`}>{lead.email}</a> : '—'}</dd>
              <dt>Phone</dt>
              <dd>{lead.phone ? <a href={`tel:${lead.phone}`}>{lead.phone}</a> : '—'}</dd>
              <dt>Company</dt>
              <dd>{lead.company ?? '—'}</dd>
              <dt>Company type</dt>
              <dd>{label(lead.company_type)}</dd>
              <dt>Language</dt>
              <dd className="mono">{lead.lang.toUpperCase()}</dd>
              <dt>First reply</dt>
              <dd>{lead.first_reply_at ? dateTime(lead.first_reply_at) : <span className="text-amber">Not yet</span>}</dd>
            </dl>
          </section>
          <section className="panel">
            <h2 className="panel__title">Services needed</h2>
            {lead.services.length ? (
              <ul className="service-tags">
                {lead.services.map((s) => (
                  <li key={s}>{serviceName(meta, s)}</li>
                ))}
              </ul>
            ) : (
              <p className="muted small">None chosen.</p>
            )}
          </section>
          <section className="panel">
            <h2 className="panel__title">Deal</h2>
            <dl className="kv">
              <dt>Owner</dt>
              <dd>
                {editable ? (
                  <select
                    aria-label="Owner"
                    value={lead.owner?.id ?? ''}
                    onChange={(e) => run(() => patch<LeadDetail>(`/api/leads/${lead.id}`, { owner_id: e.target.value ? Number(e.target.value) : null }))}
                  >
                    <option value="">Unassigned</option>
                    {users.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name}
                      </option>
                    ))}
                  </select>
                ) : (
                  (lead.owner?.name ?? 'Unassigned')
                )}
              </dd>
              <dt>Budget</dt>
              <dd>
                {editable ? (
                  <select aria-label="Budget" value={lead.budget_range} onChange={(e) => run(() => patch<LeadDetail>(`/api/leads/${lead.id}`, { budget_range: e.target.value }))}>
                    {meta.budget_ranges.map((b) => (
                      <option key={b} value={b}>
                        {label(b)}
                      </option>
                    ))}
                  </select>
                ) : (
                  label(lead.budget_range)
                )}
              </dd>
              <dt>Value</dt>
              <dd>
                {money(lead.value_cents)}
                {lead.estimated_value_cents == null && <span className="muted small"> (from budget)</span>}
              </dd>
              <dt>Package</dt>
              <dd>{label(lead.package_slug)}</dd>
            </dl>
          </section>
          <section className="panel">
            <h2 className="panel__title">Campaign</h2>
            <dl className="kv">
              <dt>UTM</dt>
              <dd className="mono small">{[lead.utm_source, lead.utm_medium, lead.utm_campaign].filter(Boolean).join(' / ') || '—'}</dd>
              <dt>Page</dt>
              <dd className="small break">{lead.page_url ?? '—'}</dd>
            </dl>
          </section>
        </aside>
      </div>

      {pendingStatus && (
        <StatusDialog
          lead={lead}
          status={pendingStatus}
          meta={meta}
          onClose={() => setPendingStatus(null)}
          onDone={(l) => {
            setData(l);
            setPendingStatus(null);
          }}
        />
      )}
      {converting && (
        <ConvertDialog
          leadId={lead.id}
          onClose={() => setConverting(false)}
          onDone={(clientId) => {
            setConverting(false);
            nav(`/clients/${clientId}`);
          }}
        />
      )}
    </>
  );
}

function NextAction({ lead, editable, onSave }: { lead: LeadDetail; editable: boolean; onSave: (b: object) => void }) {
  const [text, setText] = useState(lead.next_action ?? '');
  const [due, setDue] = useState(toLocalInput(lead.next_action_due));
  const dirty = text !== (lead.next_action ?? '') || due !== toLocalInput(lead.next_action_due);
  if (!editable)
    return (
      <p>
        Next: {lead.next_action ?? '—'} <span className="muted">{dateTime(lead.next_action_due)}</span>
      </p>
    );
  return (
    <form
      className="next-action"
      onSubmit={(e) => {
        e.preventDefault();
        onSave({ next_action: text || null, next_action_due: fromLocalInput(due) });
      }}
    >
      <Field label="Next action">
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="What happens next?" />
      </Field>
      <Field label="Due">
        <input type="datetime-local" value={due} onChange={(e) => setDue(e.target.value)} className={lead.flags.overdue ? 'is-overdue' : ''} />
      </Field>
      <button className="btn btn--ghost" disabled={!dirty}>
        Save
      </button>
    </form>
  );
}

function ActivityForm({ onAdd }: { onAdd: (type: string, body: string) => Promise<void> }) {
  const [type, setType] = useState('note');
  const [body, setBody] = useState('');
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!body.trim()) return;
    await onAdd(type, body);
    setBody('');
  }
  return (
    <form className="activity-form" onSubmit={submit}>
      <div className="seg" role="radiogroup" aria-label="Activity type">
        {['note', 'call', 'email', 'message'].map((t) => (
          <button type="button" key={t} role="radio" aria-checked={type === t} className={type === t ? 'is-on' : ''} onClick={() => setType(t)}>
            {label(t)}
          </button>
        ))}
      </div>
      <textarea rows={2} value={body} onChange={(e) => setBody(e.target.value)} placeholder={type === 'note' ? 'Internal note…' : `What was said in the ${type}?`} aria-label="Activity text" />
      <button className="btn btn--ghost" disabled={!body.trim()}>
        Log {type}
      </button>
    </form>
  );
}

type Dupe = { id: number; name: string; match: string[] };

function ConvertDialog({ leadId, onClose, onDone }: { leadId: number; onClose: () => void; onDone: (clientId: number) => void }) {
  const [dupes, setDupes] = useState<Dupe[] | null>(null);
  const [error, setError] = useState('');

  async function go(body: object) {
    setError('');
    try {
      const r = await post<{ client_id: number }>(`/api/leads/${leadId}/convert`, body);
      onDone(r.client_id);
    } catch (e) {
      const d = e instanceof ApiError ? (e.detail as { duplicates?: Dupe[] }) : null;
      if (d?.duplicates) setDupes(d.duplicates);
      else setError(errorText(e));
    }
  }

  return (
    <Modal title="Convert to client" onClose={onClose}>
      <div className="stack">
        <Alert>{error}</Alert>
        {!dupes ? (
          <>
            <p>Creates a client and a contact from this lead. We check for an existing client with the same company, email or phone first.</p>
            <div className="row-end">
              <button className="btn btn--ghost" onClick={onClose}>
                Cancel
              </button>
              <button className="btn btn--gold" onClick={() => go({})}>
                Convert
              </button>
            </div>
          </>
        ) : (
          <>
            <p>These clients look like the same company. Link the lead to one of them, or create a new client anyway.</p>
            <ul className="dupes">
              {dupes.map((d) => (
                <li key={d.id}>
                  <span className="strong">{d.name}</span>
                  <span className="muted small"> · same {d.match.join(', ')}</span>
                  <button className="btn btn--ghost btn--sm" onClick={() => go({ client_id: d.id })}>
                    Link
                  </button>
                </li>
              ))}
            </ul>
            <div className="row-end">
              <button className="btn btn--ghost" onClick={() => go({ force_new: true })}>
                Create new anyway
              </button>
            </div>
          </>
        )}
      </div>
    </Modal>
  );
}
