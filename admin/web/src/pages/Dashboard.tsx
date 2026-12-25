import { Link } from 'react-router-dom';
import { get, type Dashboard as D } from '../api';
import { useAuth } from '../auth';
import { dateTime, money } from '../format';
import { Alert, Empty, PageHead, useLoad } from '../ui';

export default function Dashboard() {
  const { me } = useAuth();
  const { data, error } = useLoad(() => get<D>('/api/dashboard'), []);
  const hours = data?.median_first_reply_h;
  const target = data?.first_reply_target_h ?? 2;

  return (
    <>
      <PageHead eyebrow="01 — Overview" title={`Good to see you, ${me?.name.split(' ')[0]}.`} />
      <Alert>{error}</Alert>
      {data && !data.open_pipeline && <Empty>Your role has no sales numbers. Projects and support arrive in the next phases.</Empty>}
      {data?.open_pipeline && (
        <>
          <section className="tiles" aria-label="Key numbers">
            <Tile label="Open pipeline" value={money(data.open_pipeline.value_cents)} sub={`${data.open_pipeline.count} open leads`} />
            <Tile
              label="Win rate · 90 days"
              value={data.win_rate?.rate == null ? '—' : `${Math.round(data.win_rate.rate * 100)}%`}
              sub={`${data.win_rate?.won ?? 0} won of ${data.win_rate?.closed ?? 0} closed`}
            />
            <Tile
              label="First reply · median 30 d"
              value={hours == null ? '—' : `${hours.toFixed(1)} h`}
              sub={`target < ${target} working h`}
              tone={hours == null ? undefined : hours <= target ? 'good' : 'bad'}
            />
            <Tile label="Monthly recurring" value="—" sub="with hosting subscriptions (not built yet)" muted />
            <Tile label="Overdue" value="—" sub="with invoices and milestones (phases 3–4)" muted />
          </section>

          <section className="panel">
            <h2 className="panel__title">Needs attention</h2>
            {data.attention.length === 0 ? (
              <Empty>Nothing overdue. Every lead has a reply.</Empty>
            ) : (
              <ul className="attention">
                {data.attention.map((a) => (
                  <li key={`${a.kind}-${a.id}`}>
                    <Link to={`/leads/${a.id}`}>{a.title}</Link>
                    <span className="flags">
                      {a.reasons.map((r) => (
                        <span key={r} className={`badge ${r === 'No reply' ? 'badge--red' : 'badge--amber'}`}>
                          {r}
                        </span>
                      ))}
                    </span>
                    <span className="muted small">
                      {a.owner ?? 'Unassigned'}
                      {a.due && ` · due ${dateTime(a.due)}`}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </>
  );
}

function Tile({ label, value, sub, tone, muted }: { label: string; value: string; sub: string; tone?: 'good' | 'bad'; muted?: boolean }) {
  return (
    <div className={`tile${muted ? ' tile--muted' : ''}`}>
      <span className="tile__label">{label}</span>
      <span className={`tile__value${tone ? ` tile__value--${tone}` : ''}`}>{value}</span>
      <span className="tile__sub">{sub}</span>
    </div>
  );
}
