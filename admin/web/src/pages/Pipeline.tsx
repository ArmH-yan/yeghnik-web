import { useState, type DragEvent } from 'react';
import { Link } from 'react-router-dom';
import { get, patch, qs, type BoardColumn, type Lead } from '../api';
import { useAuth } from '../auth';
import { dateTime, label, money } from '../format';
import { Alert, Flags, PageHead, errorText, useLoad } from '../ui';
import { StatusDialog, needsDetails, useLeadMeta, useUserOptions } from './leadShared';

export default function Pipeline() {
  const { can } = useAuth();
  const meta = useLeadMeta();
  const users = useUserOptions();
  const [owner, setOwner] = useState('');
  const { data, error, reload } = useLoad(() => get<BoardColumn[]>(`/api/leads/board${qs({ owner_id: owner })}`), [owner]);
  const [pending, setPending] = useState<{ lead: Lead; status: string } | null>(null);
  const [dropError, setDropError] = useState('');
  const [over, setOver] = useState<string | null>(null);
  const editable = can('leads:write');

  async function move(lead: Lead, status: string) {
    if (!meta || status === lead.status) return;
    setDropError('');
    if (needsDetails(meta, status)) {
      setPending({ lead, status });
      return;
    }
    try {
      await patch(`/api/leads/${lead.id}`, { status });
      reload();
    } catch (e) {
      setDropError(errorText(e));
    }
  }

  function onDrop(e: DragEvent, status: string) {
    e.preventDefault();
    setOver(null);
    const id = Number(e.dataTransfer.getData('text/lead-id'));
    const lead = data?.flatMap((c) => c.items).find((l) => l.id === id);
    if (lead) move(lead, status);
  }

  return (
    <>
      <PageHead eyebrow="02 — Sales" title="Pipeline">
        <select value={owner} onChange={(e) => setOwner(e.target.value)} aria-label="Owner">
          <option value="">All owners</option>
          {users.map((u) => (
            <option key={u.id} value={u.id}>
              {u.name}
            </option>
          ))}
        </select>
      </PageHead>
      <Alert>{error || dropError}</Alert>
      {editable && <p className="muted small">Drag a card to change its status. Won, lost and not-a-fit show the last 90 days.</p>}
      <div className="board">
        {data?.map((col) => (
          <section
            key={col.status}
            className={`board__col${over === col.status ? ' is-over' : ''}${meta?.open_statuses.includes(col.status) ? '' : ' board__col--closed'}`}
            onDragOver={(e) => {
              if (!editable) return;
              e.preventDefault();
              setOver(col.status);
            }}
            onDragLeave={() => setOver(null)}
            onDrop={(e) => onDrop(e, col.status)}
            aria-label={`${label(col.status)}: ${col.count} leads`}
          >
            <header className="board__head">
              <span>{label(col.status)}</span>
              <span className="muted">{col.count}</span>
              <span className="board__value">{money(col.value_cents)}</span>
            </header>
            {col.items.map((l) => (
              <article
                key={l.id}
                className="card"
                draggable={editable}
                onDragStart={(e) => e.dataTransfer.setData('text/lead-id', String(l.id))}
              >
                <Link to={`/leads/${l.id}`} className="strong">
                  {l.company || l.name}
                </Link>
                <span className="lang">{l.lang}</span>
                <Flags flags={l.flags} />
                {l.next_action && (
                  <p className={`small ${l.flags.overdue ? 'text-amber' : 'muted'}`}>
                    {l.next_action} · {dateTime(l.next_action_due)}
                  </p>
                )}
                <p className="small muted">
                  {l.owner?.name ?? 'Unassigned'} · {money(l.value_cents)}
                </p>
                {editable && meta && (
                  <select
                    className="card__move"
                    aria-label={`Move ${l.company || l.name}`}
                    value=""
                    onChange={(e) => e.target.value && move(l, e.target.value)}
                  >
                    <option value="">Move to…</option>
                    {meta.statuses
                      .filter((s) => s !== l.status)
                      .map((s) => (
                        <option key={s} value={s}>
                          {label(s)}
                        </option>
                      ))}
                  </select>
                )}
              </article>
            ))}
          </section>
        ))}
      </div>
      {pending && meta && (
        <StatusDialog
          lead={pending.lead}
          status={pending.status}
          meta={meta}
          onClose={() => setPending(null)}
          onDone={() => {
            setPending(null);
            reload();
          }}
        />
      )}
    </>
  );
}
