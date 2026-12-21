import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { get, post, qs, type Client, type ClientDetail } from '../api';
import { useAuth } from '../auth';
import { date, label } from '../format';
import { Alert, Empty, Field, Modal, PageHead, errorText, useLoad } from '../ui';

export default function Clients() {
  const { can } = useAuth();
  const nav = useNavigate();
  const [q, setQ] = useState('');
  const [creating, setCreating] = useState(false);
  const { data, error } = useLoad(() => get<Client[]>(`/api/clients${qs({ q })}`), [q]);

  return (
    <>
      <PageHead eyebrow="03 — Delivery" title="Clients">
        {can('clients:write') && (
          <button className="btn btn--gold" onClick={() => setCreating(true)}>
            New client
          </button>
        )}
      </PageHead>
      <div className="toolbar">
        <input className="search" type="search" placeholder="Search clients" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search clients" />
      </div>
      <Alert>{error}</Alert>
      {data && data.length === 0 && <Empty>No clients yet. Convert a won lead, or add one here.</Empty>}
      {data && data.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Client</th>
                <th>Main contact</th>
                <th>Location</th>
                <th>Status</th>
                <th>Since</th>
              </tr>
            </thead>
            <tbody>
              {data.map((c) => (
                <tr key={c.id} className="clickable" onClick={() => nav(`/clients/${c.id}`)}>
                  <td>
                    <Link className="strong" to={`/clients/${c.id}`} onClick={(e) => e.stopPropagation()}>
                      {c.name}
                    </Link>
                    <span className="lang">{c.lang}</span>
                  </td>
                  <td>{c.main_contact ? `${c.main_contact.name}${c.main_contact.email ? ` · ${c.main_contact.email}` : ''}` : '—'}</td>
                  <td>{[c.city, c.country].filter(Boolean).join(', ') || '—'}</td>
                  <td>
                    <span className={`pill pill--${c.status === 'active' ? 'won' : 'new'}`}>{label(c.status)}</span>
                  </td>
                  <td className="muted">{date(c.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {creating && <NewClient onClose={() => setCreating(false)} onDone={(c) => nav(`/clients/${c.id}`)} />}
    </>
  );
}

function NewClient({ onClose, onDone }: { onClose: () => void; onDone: (c: ClientDetail) => void }) {
  const [f, setF] = useState({ name: '', city: 'Yerevan', country: 'Armenia', lang: 'hy' });
  const [error, setError] = useState('');
  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      onDone(await post<ClientDetail>('/api/clients', f));
    } catch (err) {
      setError(errorText(err));
    }
  }
  return (
    <Modal title="New client" onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <Alert>{error}</Alert>
        <Field label="Company name">
          <input required autoFocus value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
        </Field>
        <div className="grid2">
          <Field label="City">
            <input value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} />
          </Field>
          <Field label="Country">
            <input value={f.country} onChange={(e) => setF({ ...f, country: e.target.value })} />
          </Field>
        </div>
        <Field label="Preferred language">
          <select value={f.lang} onChange={(e) => setF({ ...f, lang: e.target.value })}>
            <option value="hy">Armenian</option>
            <option value="ru">Russian</option>
            <option value="en">English</option>
          </select>
        </Field>
        <div className="row-end">
          <button type="button" className="btn btn--ghost" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--gold">Create</button>
        </div>
      </form>
    </Modal>
  );
}
