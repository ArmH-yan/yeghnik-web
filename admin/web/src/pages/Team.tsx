import { useState, type FormEvent } from 'react';
import { get, patch, post, type TeamUser } from '../api';
import { useAuth } from '../auth';
import { dateTime, label } from '../format';
import { Alert, Field, Modal, PageHead, errorText, useLoad } from '../ui';

type Created = { user: TeamUser; temporary_password: string };

export default function Team() {
  const { me } = useAuth();
  const { data, error, reload } = useLoad(() => get<TeamUser[]>('/api/users'), []);
  const [msg, setMsg] = useState('');
  const [adding, setAdding] = useState(false);
  const [secret, setSecret] = useState<Created | null>(null);

  async function run(fn: () => Promise<unknown>) {
    setMsg('');
    try {
      const r = await fn();
      if (r && typeof r === 'object' && 'temporary_password' in r) setSecret(r as Created);
      reload();
    } catch (e) {
      setMsg(errorText(e));
    }
  }

  return (
    <>
      <PageHead eyebrow="Platform" title="Team">
        <button className="btn btn--gold" onClick={() => setAdding(true)}>
          Add person
        </button>
      </PageHead>
      <p className="muted lead-text">Owner: everything. Sales: leads, clients, proposals. Delivery: projects and handover, no money figures. Two-factor is required for everyone.</p>
      <Alert>{error || msg}</Alert>
      {data && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Person</th>
                <th>Role</th>
                <th>Two-factor</th>
                <th>Last sign-in</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data.map((u) => (
                <tr key={u.id} className={u.active ? '' : 'is-off'}>
                  <td>
                    <span className="strong">{u.name}</span>
                    <span className="muted small"> · {u.email}</span>
                    {!u.active && <span className="badge badge--amber">Deactivated</span>}
                    {u.locked && <span className="badge badge--red">Locked</span>}
                  </td>
                  <td>
                    <select aria-label={`Role of ${u.name}`} value={u.role} onChange={(e) => run(() => patch(`/api/users/${u.id}`, { role: e.target.value }))}>
                      {['owner', 'sales', 'delivery'].map((r) => (
                        <option key={r} value={r}>
                          {label(r)}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>{u.two_factor ? 'On' : <span className="text-amber">At next sign-in</span>}</td>
                  <td className="muted">{dateTime(u.last_login_at)}</td>
                  <td className="num actions">
                    {u.locked && (
                      <button className="link-btn" onClick={() => run(() => post(`/api/users/${u.id}/unlock`))}>
                        Unlock
                      </button>
                    )}
                    {u.id !== me?.id && (
                      <>
                        <button className="link-btn" onClick={() => confirm(`Reset ${u.name}'s password? Their sessions end.`) && run(() => post(`/api/users/${u.id}/reset-password`))}>
                          Reset password
                        </button>
                        <button className="link-btn" onClick={() => confirm(`Reset two-factor for ${u.name}? They set it up again at next sign-in.`) && run(() => post(`/api/users/${u.id}/reset-2fa`))}>
                          Reset 2FA
                        </button>
                        <button className="link-btn" onClick={() => run(() => patch(`/api/users/${u.id}`, { active: !u.active }))}>
                          {u.active ? 'Deactivate' : 'Reactivate'}
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {adding && (
        <AddPerson
          onClose={() => setAdding(false)}
          onDone={(c) => {
            setAdding(false);
            setSecret(c);
            reload();
          }}
        />
      )}
      {secret && (
        <Modal title="Temporary password" onClose={() => setSecret(null)}>
          <div className="stack">
            <p>
              Give this to <span className="strong">{secret.user.name}</span> in person or through your password manager. It is shown only once.
            </p>
            <p className="mono secret select-all">{secret.temporary_password}</p>
            <p className="muted small">They set up two-factor at first sign-in, then can change the password.</p>
            <div className="row-end">
              <button className="btn btn--gold" onClick={() => setSecret(null)}>
                Done
              </button>
            </div>
          </div>
        </Modal>
      )}
    </>
  );
}

function AddPerson({ onClose, onDone }: { onClose: () => void; onDone: (c: Created) => void }) {
  const [f, setF] = useState({ name: '', email: '', role: 'sales' });
  const [error, setError] = useState('');
  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      onDone(await post<Created>('/api/users', f));
    } catch (err) {
      setError(errorText(err));
    }
  }
  return (
    <Modal title="Add person" onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <Alert>{error}</Alert>
        <Field label="Name">
          <input required autoFocus value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
        </Field>
        <Field label="Email">
          <input type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
        </Field>
        <Field label="Role">
          <select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>
            <option value="sales">Sales</option>
            <option value="delivery">Delivery</option>
            <option value="owner">Owner</option>
          </select>
        </Field>
        <div className="row-end">
          <button type="button" className="btn btn--ghost" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--gold">Create account</button>
        </div>
      </form>
    </Modal>
  );
}
