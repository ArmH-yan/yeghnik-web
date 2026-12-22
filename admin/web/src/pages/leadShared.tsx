import { useState, type FormEvent } from 'react';
import { get, patch, post, type LeadDetail, type LeadMeta, type UserOption } from '../api';
import { fromLocalInput, label, toLocalInput } from '../format';
import { Alert, Field, Modal, errorText, useLoad } from '../ui';

let metaCache: Promise<LeadMeta> | null = null;
export function useLeadMeta() {
  return useLoad(() => (metaCache ??= get<LeadMeta>('/api/leads/meta')), []).data;
}

/** Call after the service list changes, so lead screens pick up the new names. */
export const clearLeadMeta = () => {
  metaCache = null;
};

export const serviceName = (meta: LeadMeta, slug: string) => meta.services.find((s) => s.slug === slug)?.name ?? label(slug);

export function useUserOptions() {
  return useLoad(() => get<UserOption[]>('/api/users/options'), []).data ?? [];
}

/** Statuses that need a next action, or a lost reason, before the API accepts them. */
export function needsDetails(meta: LeadMeta, status: string) {
  return status === 'lost' || (meta.open_statuses.includes(status) && status !== 'new');
}

export function StatusDialog({
  lead,
  status,
  meta,
  onDone,
  onClose,
}: {
  lead: { id: number; next_action: string | null; next_action_due: string | null };
  status: string;
  meta: LeadMeta;
  onDone: (l: LeadDetail) => void;
  onClose: () => void;
}) {
  const [nextAction, setNextAction] = useState(lead.next_action ?? '');
  const [due, setDue] = useState(toLocalInput(lead.next_action_due) || toLocalInput(new Date(Date.now() + 86400000).toISOString()));
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');

  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      const body: Record<string, unknown> = { status };
      if (status === 'lost') body.lost_reason = reason;
      else if (meta.open_statuses.includes(status)) Object.assign(body, { next_action: nextAction, next_action_due: fromLocalInput(due) });
      onDone(await patch<LeadDetail>(`/api/leads/${lead.id}`, body));
    } catch (err) {
      setError(errorText(err));
    }
  }

  return (
    <Modal title={`Move to “${label(status)}”`} onClose={onClose}>
      <form onSubmit={submit} className="stack">
        <Alert>{error}</Alert>
        {status === 'lost' ? (
          <Field label="Why was it lost?">
            <select required value={reason} onChange={(e) => setReason(e.target.value)} autoFocus>
              <option value="">Choose…</option>
              {meta.lost_reasons.map((r) => (
                <option key={r} value={r}>
                  {label(r)}
                </option>
              ))}
            </select>
          </Field>
        ) : (
          <>
            <Field label="Next action">
              <input required value={nextAction} onChange={(e) => setNextAction(e.target.value)} placeholder="e.g. Send proposal" autoFocus />
            </Field>
            <Field label="Due">
              <input type="datetime-local" required value={due} onChange={(e) => setDue(e.target.value)} />
            </Field>
          </>
        )}
        <div className="row-end">
          <button type="button" className="btn btn--ghost" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--gold">Save</button>
        </div>
      </form>
    </Modal>
  );
}

export function NewLeadDialog({ onCreated, onClose }: { onCreated: (l: LeadDetail) => void; onClose: () => void }) {
  const meta = useLeadMeta();
  const users = useUserOptions();
  const [f, setF] = useState({
    name: '',
    company: '',
    company_type: '',
    email: '',
    phone: '',
    lang: 'hy',
    source: 'phone',
    budget_range: 'unknown',
    message: '',
    owner_id: '',
  });
  const [services, setServices] = useState<string[]>([]);
  const [error, setError] = useState('');
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      const body = {
        ...f,
        company: f.company || null,
        company_type: f.company_type || null,
        services,
        email: f.email || null,
        phone: f.phone || null,
        message: f.message || null,
        owner_id: f.owner_id ? Number(f.owner_id) : null,
      };
      onCreated(await post<LeadDetail>('/api/leads', body));
    } catch (err) {
      setError(errorText(err));
    }
  }

  return (
    <Modal title="New lead" onClose={onClose}>
      <form onSubmit={submit} className="stack">
        <Alert>{error}</Alert>
        <div className="grid2">
          <Field label="Name">
            <input required value={f.name} onChange={set('name')} autoFocus />
          </Field>
          <Field label="Company">
            <input value={f.company} onChange={set('company')} />
          </Field>
          <Field label="Company type">
            <select value={f.company_type} onChange={set('company_type')}>
              <option value="">Unknown</option>
              {meta?.company_types.map((t) => (
                <option key={t} value={t}>
                  {label(t)}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Email">
            <input type="email" value={f.email} onChange={set('email')} />
          </Field>
          <Field label="Phone">
            <input value={f.phone} onChange={set('phone')} />
          </Field>
          <Field label="Language">
            <select value={f.lang} onChange={set('lang')}>
              <option value="hy">Armenian</option>
              <option value="ru">Russian</option>
              <option value="en">English</option>
            </select>
          </Field>
          <Field label="Source">
            <select value={f.source} onChange={set('source')}>
              {meta?.sources.map((s) => (
                <option key={s} value={s}>
                  {label(s)}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Budget">
            <select value={f.budget_range} onChange={set('budget_range')}>
              {meta?.budget_ranges.map((s) => (
                <option key={s} value={s}>
                  {label(s)}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Owner">
            <select value={f.owner_id} onChange={set('owner_id')}>
              <option value="">Me</option>
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name} · {u.role}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <fieldset className="pick">
          <legend className="field__label">Services needed</legend>
          {meta?.services
            .filter((s) => s.active)
            .map((s) => (
              <label key={s.slug} className="check">
                <input
                  type="checkbox"
                  checked={services.includes(s.slug)}
                  onChange={(e) => setServices(e.target.checked ? [...services, s.slug] : services.filter((x) => x !== s.slug))}
                />{' '}
                {s.name}
              </label>
            ))}
        </fieldset>
        <Field label="Message or notes">
          <textarea rows={3} value={f.message} onChange={set('message')} />
        </Field>
        <p className="muted small">Email or phone is required.</p>
        <div className="row-end">
          <button type="button" className="btn btn--ghost" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--gold">Create lead</button>
        </div>
      </form>
    </Modal>
  );
}
