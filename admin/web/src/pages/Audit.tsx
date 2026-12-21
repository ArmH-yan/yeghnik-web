import { useState } from 'react';
import { get, qs, type AuditRow } from '../api';
import { dateTime } from '../format';
import { Alert, Empty, PageHead, useLoad } from '../ui';

const ENTITIES = ['', 'lead', 'client', 'contact', 'package', 'care_plan', 'add_on', 'user', 'settings', 'leads', 'clients'];

function Change({ before, after }: { before: AuditRow['before']; after: AuditRow['after'] }) {
  const keys = [...new Set([...Object.keys(before ?? {}), ...Object.keys(after ?? {})])];
  if (!keys.length) return <span className="muted">—</span>;
  const show = (v: unknown) => (v === null || v === undefined ? '∅' : typeof v === 'object' ? JSON.stringify(v) : String(v));
  return (
    <ul className="changes">
      {keys.map((k) => (
        <li key={k}>
          <span className="mono">{k}</span>{' '}
          {before && k in before && <del>{show(before[k]).slice(0, 80)}</del>}
          {before && k in before && ' → '}
          <ins>{show(after?.[k]).slice(0, 80)}</ins>
        </li>
      ))}
    </ul>
  );
}

export default function Audit() {
  const [entity, setEntity] = useState('');
  const { data, error } = useLoad(() => get<AuditRow[]>(`/api/audit${qs({ entity })}`), [entity]);
  return (
    <>
      <PageHead eyebrow="Platform" title="Audit log">
        <select value={entity} onChange={(e) => setEntity(e.target.value)} aria-label="Filter by record type">
          {ENTITIES.map((e) => (
            <option key={e} value={e}>
              {e || 'Everything'}
            </option>
          ))}
        </select>
      </PageHead>
      <p className="muted lead-text">Append-only. Every status, price, permission and publishing change, with before and after values.</p>
      <Alert>{error}</Alert>
      {data && data.length === 0 && <Empty>Nothing yet.</Empty>}
      {data && data.length > 0 && (
        <div className="table-wrap">
          <table className="table table--dense">
            <thead>
              <tr>
                <th>When</th>
                <th>Who</th>
                <th>Action</th>
                <th>Record</th>
                <th>Change</th>
                <th>IP</th>
              </tr>
            </thead>
            <tbody>
              {data.map((r) => (
                <tr key={r.id}>
                  <td className="muted nowrap">{dateTime(r.at)}</td>
                  <td>{r.user}</td>
                  <td className="mono small">{r.action}</td>
                  <td className="mono small">
                    {r.entity}
                    {r.entity_id && ` #${r.entity_id}`}
                  </td>
                  <td>
                    <Change before={r.before} after={r.after} />
                  </td>
                  <td className="mono small muted">{r.ip}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
