import { useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { del, get, patch, post, type ClientDetail, type Contact } from '../api';
import { useAuth } from '../auth';
import { date, label } from '../format';
import { Alert, Empty, Field, Modal, PageHead, StatusPill, errorText, useLoad } from '../ui';

const FIELDS: [keyof ClientDetail, string][] = [
  ['name', 'Company name'],
  ['legal_name', 'Legal name'],
  ['tax_id', 'Tax ID'],
  ['city', 'City'],
  ['country', 'Country'],
];

export default function ClientPage() {
  const { id } = useParams();
  const { can } = useAuth();
  const editable = can('clients:write');
  const { data: c, setData, error } = useLoad(() => get<ClientDetail>(`/api/clients/${id}`), [id]);
  const [msg, setMsg] = useState('');
  const [contact, setContact] = useState<Partial<Contact> | null>(null);

  async function run(fn: () => Promise<ClientDetail>) {
    setMsg('');
    try {
      setData(await fn());
    } catch (e) {
      setMsg(errorText(e));
    }
  }

  if (error) return <Alert>{error}</Alert>;
  if (!c) return <div aria-busy="true" />;

  return (
    <>
      <PageHead eyebrow={`Client #${c.id} · since ${date(c.created_at)}`} title={c.name} />
      <Alert>{msg}</Alert>
      <div className="detail">
        <div className="stack">
          <section className="panel">
            <h2 className="panel__title">Contacts</h2>
            {c.contacts.length === 0 && <Empty>No contacts yet.</Empty>}
            <ul className="contacts">
              {c.contacts.map((x) => (
                <li key={x.id}>
                  <div>
                    <span className="strong">{x.name}</span>
                    {x.is_main && <span className="badge badge--gold">Main</span>}
                    {x.role && <span className="muted small"> · {x.role}</span>}
                  </div>
                  <div className="small">
                    {x.email && <a href={`mailto:${x.email}`}>{x.email}</a>}
                    {x.email && x.phone && ' · '}
                    {x.phone && <a href={`tel:${x.phone}`}>{x.phone}</a>}
                  </div>
                  {editable && (
                    <div className="row">
                      <button className="link-btn" onClick={() => setContact(x)}>
                        Edit
                      </button>
                      <button
                        className="link-btn"
                        onClick={() => confirm(`Remove ${x.name}?`) && run(() => del<ClientDetail>(`/api/clients/${c.id}/contacts/${x.id}`))}
                      >
                        Remove
                      </button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
            {editable && (
              <button className="btn btn--ghost btn--sm" onClick={() => setContact({ name: '', is_main: c.contacts.length === 0 })}>
                Add contact
              </button>
            )}
          </section>
          <section className="panel">
            <h2 className="panel__title">Leads</h2>
            {c.leads.length === 0 ? (
              <Empty>None.</Empty>
            ) : (
              <ul className="plain">
                {c.leads.map((l) => (
                  <li key={l.id}>
                    <Link to={`/leads/${l.id}`}>
                      #{l.id} {l.name}
                    </Link>{' '}
                    <StatusPill status={l.status} /> <span className="muted small">{date(l.created_at)}</span>
                  </li>
                ))}
              </ul>
            )}
            <p className="muted small">Projects, proposals and invoices appear here from phases 2–4.</p>
          </section>
        </div>
        <aside className="stack">
          <section className="panel">
            <h2 className="panel__title">Company</h2>
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault();
                const fd = new FormData(e.currentTarget);
                const body = Object.fromEntries([...fd.entries()].map(([k, v]) => [k, String(v) || null]));
                run(() => patch<ClientDetail>(`/api/clients/${c.id}`, body));
              }}
            >
              {FIELDS.map(([k, text]) => (
                <Field key={k} label={text}>
                  <input name={k} defaultValue={(c[k] as string) ?? ''} disabled={!editable} required={k === 'name'} />
                </Field>
              ))}
              <Field label="Language">
                <select name="lang" defaultValue={c.lang} disabled={!editable}>
                  <option value="hy">Armenian</option>
                  <option value="ru">Russian</option>
                  <option value="en">English</option>
                </select>
              </Field>
              <Field label="Status">
                <select name="status" defaultValue={c.status} disabled={!editable}>
                  {['active', 'paused', 'past'].map((s) => (
                    <option key={s} value={s}>
                      {label(s)}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Notes">
                <textarea name="notes" rows={3} defaultValue={c.notes ?? ''} disabled={!editable} />
              </Field>
              {editable && <button className="btn btn--ghost">Save</button>}
            </form>
          </section>
        </aside>
      </div>
      {contact && (
        <ContactDialog
          contact={contact}
          onClose={() => setContact(null)}
          onSave={async (body) => {
            const path = contact.id ? `/api/clients/${c.id}/contacts/${contact.id}` : `/api/clients/${c.id}/contacts`;
            const r = contact.id ? await patch<ClientDetail>(path, body) : await post<ClientDetail>(path, body);
            setData(r);
            setContact(null);
          }}
        />
      )}
    </>
  );
}

function ContactDialog({ contact, onClose, onSave }: { contact: Partial<Contact>; onClose: () => void; onSave: (b: object) => Promise<void> }) {
  const [f, setF] = useState({ name: contact.name ?? '', role: contact.role ?? '', email: contact.email ?? '', phone: contact.phone ?? '', is_main: !!contact.is_main });
  const [error, setError] = useState('');
  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      await onSave({ ...f, role: f.role || null, email: f.email || null, phone: f.phone || null });
    } catch (err) {
      setError(errorText(err));
    }
  }
  return (
    <Modal title={contact.id ? 'Edit contact' : 'Add contact'} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <Alert>{error}</Alert>
        <div className="grid2">
          <Field label="Name">
            <input required autoFocus value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
          </Field>
          <Field label="Role">
            <input value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })} />
          </Field>
          <Field label="Email">
            <input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
          </Field>
          <Field label="Phone">
            <input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} />
          </Field>
        </div>
        <label className="check">
          <input type="checkbox" checked={f.is_main} onChange={(e) => setF({ ...f, is_main: e.target.checked })} /> Main contact
        </label>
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
