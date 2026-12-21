import { useState, type FormEvent } from 'react';
import { get, put, type WorkingHours } from '../api';
import { Alert, Field, PageHead, errorText, useLoad } from '../ui';

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export default function Settings() {
  const { data } = useLoad(() => get<WorkingHours>('/api/settings/working-hours'), []);
  return (
    <>
      <PageHead eyebrow="Platform" title="Settings" />
      {data && <Hours initial={data} />}
      <section className="panel">
        <h2 className="panel__title">Export</h2>
        <p className="muted small">CSV with a BOM, so Excel opens Armenian and Russian correctly. Every export is written to the audit log.</p>
        <div className="row">
          {['leads', 'clients', 'contacts', 'audit'].map((n) => (
            <a key={n} className="btn btn--ghost btn--sm" href={`/api/export/${n}.csv`}>
              {n}.csv
            </a>
          ))}
        </div>
      </section>
    </>
  );
}

function Hours({ initial }: { initial: WorkingHours }) {
  const [f, setF] = useState(initial);
  const [msg, setMsg] = useState<{ kind: 'error' | 'info'; text: string } | null>(null);
  async function save(e: FormEvent) {
    e.preventDefault();
    try {
      setF(await put<WorkingHours>('/api/settings/working-hours', f));
      setMsg({ kind: 'info', text: 'Saved.' });
    } catch (err) {
      setMsg({ kind: 'error', text: errorText(err) });
    }
  }
  return (
    <form className="panel stack" onSubmit={save}>
      <h2 className="panel__title">Working hours</h2>
      <p className="muted small">Reply and response targets count only these hours. To confirm: spec §13, question 2.</p>
      {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}
      <div className="seg" role="group" aria-label="Working days">
        {DAYS.map((d, i) => (
          <button
            type="button"
            key={d}
            aria-pressed={f.days.includes(i)}
            className={f.days.includes(i) ? 'is-on' : ''}
            onClick={() => setF({ ...f, days: f.days.includes(i) ? f.days.filter((x) => x !== i) : [...f.days, i].sort() })}
          >
            {d}
          </button>
        ))}
      </div>
      <div className="row">
        <Field label="From">
          <input type="time" value={f.start} onChange={(e) => setF({ ...f, start: e.target.value })} />
        </Field>
        <Field label="To">
          <input type="time" value={f.end} onChange={(e) => setF({ ...f, end: e.target.value })} />
        </Field>
        <Field label="Time zone">
          <input value={f.timezone} onChange={(e) => setF({ ...f, timezone: e.target.value })} />
        </Field>
      </div>
      <div className="row-end">
        <button className="btn btn--gold">Save</button>
      </div>
    </form>
  );
}
