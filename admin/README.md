# YEGHNIK Admin

The internal panel described in [docs/ADMIN.md](../docs/ADMIN.md). FastAPI + SQLAlchemy + Alembic (`api/`) and
React + TypeScript + Vite (`web/`). The same stack we sell.

## What works now

| Spec | Status |
|---|---|
| 4.6 Platform | Email and password sign-in; TOTP two-factor is built but **switched off for now** (`YGH_REQUIRE_2FA=true` turns it on, with QR setup at first sign-in); 12-hour idle sessions; lockout after 10 failures; roles Owner / Sales / Delivery checked on the server for every request; append-only **audit log** with before/after values; soft delete with 30-day restore (leads, clients); CSV export with formula escaping; CSRF header on every write; security headers |
| 4.1 Leads | Public `POST /api/public/leads` from the website's contact form (name, surname, phone, company, company type, services; honeypot, rate limit by IP, CORS for the site's origins); inbox with Open / Overdue / No reply / All / Archived views and filters; pipeline board with drag and drop and value per column; lead detail with timeline, notes, calls, emails, messages; status rules (next action required, lost reason required); first reply set by the first call, email or message; **no reply after 2 working hours** flagged and alerted once; round-robin assignment to Sales; convert to client with duplicate check on company, email and phone |
| 4.2 Catalogue (part) | Systems (one-time price), hosting and support plans (monthly) and add-ons, seeded from the website in EN / HY / RU; the services offered on the contact form, live on the site through `GET /api/public/services`; editing in three languages side by side; publishing blocked while a language is missing; milestone templates must add up to 100%; every price change audited; `GET /api/public/content?lang=` for the site build |
| 4.3 Clients (part) | Clients and contacts, with a single main contact |
| 5 Dashboard (part) | Open pipeline, win rate (90 days), median time to first reply (30 days, working hours), "Needs attention" list |
| Settings | Working hours (default Mon–Fri 10:00–19:00 Asia/Yerevan) |

**Not built yet:** proposals and PDF, projects and milestones, handover checklist, invoices, the content editor
(case studies, FAQ, hero stats), the deploy hook, backups, and the MRR and overdue numbers.

**Built on assumptions from spec §13. Each one is a setting or a seed value, so changing it is a small edit:**

- Support-plan response targets 48 / 24 / 8 h. Editable in Catalogue.
- Working hours. Editable in Settings.
- Telegram alerts. `notify.py` logs every alert and also sends it to Telegram when a bot token is set.
- USD prices.

## Run it locally

Needs Python 3.12+ and Node 20+.

```powershell
cd admin/api
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\alembic upgrade head              # creates admin/api/yeghnik-admin.db (SQLite)
.venv\Scripts\python -m app.cli seed           # catalogue + settings from the website
.venv\Scripts\python -m app.cli create-user --email you@yeghnik.com --name "Your Name" --role owner
.venv\Scripts\python -m uvicorn app.main:app --port 8010
```

```powershell
cd admin/web
npm install
npm run dev                                    # http://localhost:5183, proxies /api to :8010
```

The `.claude/launch.json` entries `admin-api` and `admin-web` start the API and the UI. `api/.env.example` lists the
local test accounts and every setting.

## Tests

```powershell
cd admin/api
.venv\Scripts\python -m pytest                 # 56 tests: auth, permissions per role, lead rules, contact form, catalogue, export
cd ../web
npx tsc -b                                     # type-check
```

## Production notes

- **Database:** PostgreSQL. Set `YGH_DATABASE_URL=postgresql+psycopg://…` and run `alembic upgrade head`. The tests use
  SQLite and have not been run against PostgreSQL yet: Docker wasn't running on the dev machine.
- **One origin:** serve `web/dist` and proxy `/api` to uvicorn from the same host, for example `admin.yeghnik.com`.
  The session cookie is `SameSite=Lax`, and the UI depends on it being same-origin.
- **Required in prod** (`YGH_ENV=prod` refuses to start without them): `YGH_SECRET_KEY` (it also encrypts the TOTP
  secrets, so keep it stable), `YGH_CONTENT_TOKEN`, `YGH_COOKIE_SECURE=true`, and `YGH_PUBLIC_ORIGINS` set to the
  site's origins. Behind a proxy, also set `YGH_TRUST_PROXY=true`.
- **Two-factor:** set `YGH_REQUIRE_2FA=true` before launch (spec 4.6). The API logs a warning at start while it is off.
- **Rate limit** is per process. With several workers, also rate-limit `/api/public/leads` at the proxy.
- **Unanswered-lead check:** runs inside the API every 5 minutes. With several workers, set `YGH_RUN_JOBS=false` and
  run `python -m app.cli check-leads` from cron instead.
