import { useState, type FormEvent } from 'react';
import { del, get, patch, post, put, type AddOn, type CarePlan, type Lang, type Package, type Service } from '../api';
import { useAuth } from '../auth';
import { money } from '../format';
import { Alert, Field, PageHead, errorText, useLoad } from '../ui';
import { clearLeadMeta } from './leadShared';

const LANGS: [Lang, string][] = [
  ['en', 'EN'],
  ['hy', 'HY'],
  ['ru', 'RU'],
];

const toCents = (usd: string) => Math.round(Number(usd) * 100);

export default function Catalogue() {
  const { can } = useAuth();
  const editable = can('catalogue:write');
  const pkgs = useLoad(() => get<Package[]>('/api/catalogue/packages'), []);
  const plans = useLoad(() => get<CarePlan[]>('/api/catalogue/care-plans'), []);
  const services = useLoad(() => get<Service[]>('/api/catalogue/services'), []);
  const addOns = useLoad(() => get<AddOn[]>('/api/catalogue/add-ons'), []);

  return (
    <>
      <PageHead eyebrow="04 — Offer" title="Catalogue" />
      <p className="muted lead-text">
        One price list for the website and proposals. Prices are in USD. Systems are sold for a one-time price; hosting is optional and monthly. A system or plan can only be published when every language is filled in.
        {!editable && ' Only the Owner can change it.'}
      </p>
      <Alert>{pkgs.error || plans.error || services.error || addOns.error}</Alert>

      <h2 className="section-title">Systems (one-time price)</h2>
      <div className="stack">
        {pkgs.data?.map((p) => (
          <PackageEditor key={p.id} pkg={p} editable={editable} onSaved={(np) => pkgs.setData(pkgs.data!.map((x) => (x.id === np.id ? np : x)))} />
        ))}
      </div>

      <h2 className="section-title">Hosting and support (monthly)</h2>
      <div className="stack">
        {plans.data?.map((p) => (
          <CarePlanEditor key={p.id} plan={p} editable={editable} onSaved={(np) => plans.setData(plans.data!.map((x) => (x.id === np.id ? np : x)))} />
        ))}
      </div>

      <h2 className="section-title">Contact form services</h2>
      {services.data && (
        <Services
          rows={services.data}
          editable={editable}
          reload={() => {
            clearLeadMeta();
            services.reload();
          }}
        />
      )}

      <h2 className="section-title">Add-ons</h2>
      <AddOns rows={addOns.data ?? []} editable={editable} reload={addOns.reload} />
    </>
  );
}

function LangHeader({ missing }: { missing: Lang[] }) {
  return (
    <div className="i18n__head">
      {LANGS.map(([l, t]) => (
        <span key={l}>
          {t} {missing.includes(l) ? <span className="badge badge--amber">{t} missing</span> : <span className="badge badge--ok">Complete</span>}
        </span>
      ))}
    </div>
  );
}

function PackageEditor({ pkg, editable, onSaved }: { pkg: Package; editable: boolean; onSaved: (p: Package) => void }) {
  const [price, setPrice] = useState(String(pkg.price_from_cents / 100));
  const [published, setPublished] = useState(pkg.is_published);
  const [highlighted, setHighlighted] = useState(pkg.is_highlighted);
  const [text, setText] = useState(() =>
    Object.fromEntries(LANGS.map(([l]) => [l, { name: '', short: '', ...pkg.text[l], features: (pkg.text[l]?.features ?? []).join('\n') }])),
  );
  const [milestones, setMilestones] = useState(pkg.milestones);
  const [msg, setMsg] = useState<{ kind: 'error' | 'info'; text: string } | null>(null);
  const pct = milestones.reduce((s, m) => s + Number(m.pct_of_price || 0), 0);

  async function save(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      const body = {
        price_from_cents: toCents(price),
        is_published: published,
        is_highlighted: highlighted,
        text: Object.fromEntries(Object.entries(text).map(([l, t]) => [l, { ...t, features: t.features.split('\n').map((s) => s.trim()).filter(Boolean) }])),
        milestones: milestones.map((m) => ({ title: m.title, pct_of_price: Number(m.pct_of_price) })),
      };
      onSaved(await patch<Package>(`/api/catalogue/packages/${pkg.id}`, body));
      setMsg({ kind: 'info', text: 'Saved. The website picks this up at its next build.' });
    } catch (err) {
      setMsg({ kind: 'error', text: errorText(err) });
    }
  }

  return (
    <form className="panel catalogue-item" onSubmit={save}>
      <header className="catalogue-item__head">
        <h3>{pkg.text.en?.name ?? pkg.slug}</h3>
        <span className="mono muted small">{pkg.slug}</span>
        <span className="catalogue-item__price">from {money(pkg.price_from_cents)}</span>
      </header>
      {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}
      <fieldset disabled={!editable} className="stack">
        <div className="row">
          <Field label="From price, USD">
            <input type="number" min={0} step={50} value={price} onChange={(e) => setPrice(e.target.value)} className="w-num" />
          </Field>
          <label className="check">
            <input type="checkbox" checked={published} onChange={(e) => setPublished(e.target.checked)} /> Shown on website
          </label>
          <label className="check">
            <input type="checkbox" checked={highlighted} onChange={(e) => setHighlighted(e.target.checked)} /> “Most chosen”
          </label>
        </div>
        <LangHeader missing={pkg.missing} />
        <div className="i18n">
          {LANGS.map(([l, t]) => (
            <div key={l} className="stack" lang={l}>
              <Field label={`Name · ${t}`}>
                <input value={text[l].name} onChange={(e) => setText({ ...text, [l]: { ...text[l], name: e.target.value } })} />
              </Field>
              <Field label={`Who it’s for · ${t}`}>
                <textarea rows={2} value={text[l].short} onChange={(e) => setText({ ...text, [l]: { ...text[l], short: e.target.value } })} />
              </Field>
              <Field label={`Features, one per line · ${t}`}>
                <textarea rows={5} value={text[l].features} onChange={(e) => setText({ ...text, [l]: { ...text[l], features: e.target.value } })} />
              </Field>
            </div>
          ))}
        </div>
        <div>
          <p className="field__label">
            Default milestones <span className={pct === 100 ? 'muted' : 'text-amber'}>· {pct}% of price</span>
          </p>
          {milestones.map((m, i) => (
            <div key={i} className="row milestone-row">
              <input aria-label="Milestone title" value={m.title} onChange={(e) => setMilestones(milestones.map((x, j) => (j === i ? { ...x, title: e.target.value } : x)))} />
              <input
                aria-label="Percent of price"
                type="number"
                min={0}
                max={100}
                className="w-pct"
                value={m.pct_of_price}
                onChange={(e) => setMilestones(milestones.map((x, j) => (j === i ? { ...x, pct_of_price: Number(e.target.value) } : x)))}
              />
              <span className="muted">%</span>
              {editable && (
                <button type="button" className="link-btn" onClick={() => setMilestones(milestones.filter((_, j) => j !== i))}>
                  Remove
                </button>
              )}
            </div>
          ))}
          {editable && (
            <button type="button" className="link-btn" onClick={() => setMilestones([...milestones, { title: '', pct_of_price: 0 }])}>
              + Add milestone
            </button>
          )}
        </div>
        {editable && (
          <div className="row-end">
            <button className="btn btn--gold">Save system</button>
          </div>
        )}
      </fieldset>
    </form>
  );
}

function CarePlanEditor({ plan, editable, onSaved }: { plan: CarePlan; editable: boolean; onSaved: (p: CarePlan) => void }) {
  const [f, setF] = useState({
    price: String(plan.price_month_cents / 100),
    target: String(plan.response_target_h),
    dev: String(plan.included_dev_h),
    published: plan.is_published,
  });
  const [text, setText] = useState(() => Object.fromEntries(LANGS.map(([l]) => [l, { name: '', body: '', ...plan.text[l] }])));
  const [msg, setMsg] = useState<{ kind: 'error' | 'info'; text: string } | null>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      onSaved(
        await patch<CarePlan>(`/api/catalogue/care-plans/${plan.id}`, {
          price_month_cents: toCents(f.price),
          response_target_h: Number(f.target),
          included_dev_h: Number(f.dev),
          is_published: f.published,
          text,
        }),
      );
      setMsg({ kind: 'info', text: 'Saved.' });
    } catch (err) {
      setMsg({ kind: 'error', text: errorText(err) });
    }
  }

  return (
    <form className="panel catalogue-item" onSubmit={save}>
      <header className="catalogue-item__head">
        <h3>{plan.text.en?.name ?? plan.slug}</h3>
        <span className="catalogue-item__price">{money(plan.price_month_cents)}/mo</span>
      </header>
      {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}
      <fieldset disabled={!editable} className="stack">
        <div className="row">
          <Field label="Price per month, USD">
            <input type="number" min={0} value={f.price} onChange={(e) => setF({ ...f, price: e.target.value })} className="w-num" />
          </Field>
          <Field label="Response target, working h" hint="To confirm (spec §13, question 2)">
            <input type="number" min={1} value={f.target} onChange={(e) => setF({ ...f, target: e.target.value })} className="w-num" />
          </Field>
          <Field label="Included dev hours / month">
            <input type="number" min={0} value={f.dev} onChange={(e) => setF({ ...f, dev: e.target.value })} className="w-num" />
          </Field>
          <label className="check">
            <input type="checkbox" checked={f.published} onChange={(e) => setF({ ...f, published: e.target.checked })} /> Shown on website
          </label>
        </div>
        <LangHeader missing={plan.missing} />
        <div className="i18n">
          {LANGS.map(([l, t]) => (
            <div key={l} className="stack" lang={l}>
              <Field label={`Name · ${t}`}>
                <input value={text[l].name} onChange={(e) => setText({ ...text, [l]: { ...text[l], name: e.target.value } })} />
              </Field>
              <Field label={`What’s included · ${t}`}>
                <textarea rows={2} value={text[l].body} onChange={(e) => setText({ ...text, [l]: { ...text[l], body: e.target.value } })} />
              </Field>
            </div>
          ))}
        </div>
        {editable && (
          <div className="row-end">
            <button className="btn btn--gold">Save plan</button>
          </div>
        )}
      </fieldset>
    </form>
  );
}

function AddOns({ rows, editable, reload }: { rows: AddOn[]; editable: boolean; reload: () => void }) {
  const [draft, setDraft] = useState({ name: '', price: '', unit: 'item' });
  const [error, setError] = useState('');

  async function run(fn: () => Promise<unknown>) {
    setError('');
    try {
      await fn();
      reload();
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section className="panel">
      <Alert>{error}</Alert>
      <table className="table">
        <thead>
          <tr>
            <th>Add-on</th>
            <th className="num">Unit price</th>
            <th>Unit</th>
            {editable && <th />}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && (
            <tr>
              <td colSpan={4} className="muted">
                No add-ons yet. Examples from the spec: extra integration, data migration, extra language.
              </td>
            </tr>
          )}
          {rows.map((a) => (
            <tr key={a.id}>
              <td>{a.name}</td>
              <td className="num">{money(a.unit_price_cents)}</td>
              <td>{a.unit}</td>
              {editable && (
                <td className="num">
                  <button
                    className="link-btn"
                    onClick={() => {
                      const p = prompt(`New unit price for “${a.name}”, USD`, String(a.unit_price_cents / 100));
                      if (p !== null) run(() => put(`/api/catalogue/add-ons/${a.id}`, { ...a, unit_price_cents: toCents(p) }));
                    }}
                  >
                    Edit price
                  </button>{' '}
                  <button className="link-btn" onClick={() => confirm(`Remove “${a.name}”?`) && run(() => del(`/api/catalogue/add-ons/${a.id}`))}>
                    Remove
                  </button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {editable && (
        <form
          className="row add-row"
          onSubmit={(e) => {
            e.preventDefault();
            run(async () => {
              await post('/api/catalogue/add-ons', { name: draft.name, unit_price_cents: toCents(draft.price), unit: draft.unit });
              setDraft({ name: '', price: '', unit: 'item' });
            });
          }}
        >
          <input required placeholder="Name" aria-label="Add-on name" value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
          <input required type="number" min={0} placeholder="USD" aria-label="Unit price, USD" className="w-num" value={draft.price} onChange={(e) => setDraft({ ...draft, price: e.target.value })} />
          <input placeholder="Unit" aria-label="Unit" className="w-num" value={draft.unit} onChange={(e) => setDraft({ ...draft, unit: e.target.value })} />
          <button className="btn btn--ghost btn--sm">Add</button>
        </form>
      )}
    </section>
  );
}

const NO_NAME: Record<Lang, string> = { en: '', hy: '', ru: '' };

function Services({ rows, editable, reload }: { rows: Service[]; editable: boolean; reload: () => void }) {
  return (
    <section className="panel stack">
      <p className="muted small">What visitors can pick under “What do you need?” on the website. Changes show on the site straight away. Leads that already picked a removed service keep it.</p>
      {rows.map((s) => (
        <ServiceRow key={s.id} service={s} editable={editable} reload={reload} />
      ))}
      {rows.length === 0 && <p className="muted">No services yet, so the form hides this question.</p>}
      {editable && <ServiceRow editable reload={reload} />}
    </section>
  );
}

/** One service. Without `service`, the row adds a new one. */
function ServiceRow({ service, editable, reload }: { service?: Service; editable: boolean; reload: () => void }) {
  const [name, setName] = useState(service?.name ?? NO_NAME);
  const [shown, setShown] = useState(service?.is_published ?? true);
  const [error, setError] = useState('');
  const dirty = !service || shown !== service.is_published || LANGS.some(([l]) => name[l] !== service.name[l]);

  async function run(fn: () => Promise<unknown>) {
    setError('');
    try {
      await fn();
      if (!service) setName(NO_NAME);
      reload();
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <form
      className="service-row"
      onSubmit={(e) => {
        e.preventDefault();
        const body = { name, is_published: shown };
        run(() => (service ? put(`/api/catalogue/services/${service.id}`, body) : post('/api/catalogue/services', body)));
      }}
    >
      <Alert>{error}</Alert>
      <fieldset disabled={!editable}>
        {LANGS.map(([l, t]) => (
          <input
            key={l}
            lang={l}
            required={l === 'en' || shown}
            maxLength={80}
            placeholder={service ? t : `New service · ${t}`}
            aria-label={`${service?.name.en ?? 'New service'} · ${t}`}
            value={name[l]}
            onChange={(e) => setName({ ...name, [l]: e.target.value })}
          />
        ))}
        <label className="check">
          <input type="checkbox" checked={shown} onChange={(e) => setShown(e.target.checked)} /> Shown
        </label>
        {editable && (
          <span className="service-row__act">
            <button className="btn btn--ghost btn--sm" disabled={!dirty}>
              {service ? 'Save' : 'Add'}
            </button>
            {service && (
              <button type="button" className="link-btn" onClick={() => confirm(`Remove “${service.name.en}”?`) && run(() => del(`/api/catalogue/services/${service.id}`))}>
                Remove
              </button>
            )}
          </span>
        )}
      </fieldset>
    </form>
  );
}
