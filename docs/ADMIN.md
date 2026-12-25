# YEGHNIK Admin — product spec

Status: **draft v0.1** · Owner: YEGHNIK founders · Last updated: 2026-12-21

The internal panel that runs the studio: leads, proposals, clients, projects, billing, support and the website's
content. It lives at `admin.yeghnik.com`. Version 2 adds a client portal at `portal.yeghnik.com`, built on the same app.

> **Changed 2026-12-26: we sell systems for a one-time price, not subscriptions** (see "Business model" in
> [STRATEGY.md](../STRATEGY.md)). What that means here:
>
> - "Package" now means a **system**: website or portal, CRM, WMS or ERP, each with a one-time "from" price.
> - The only plan on the website is optional **hosting, from $10/month**. The Basic / Standard / Advanced support plans
>   stay unpublished in the catalogue, for private offers.
> - **Proposals, projects and invoices come first.** One-time sales depend on them.
> - **Support requests, response timers and the client portal move from v2 to later**, until support plans are sold.
> - The `care` project stage means "hosted by us". A project whose client hosts it goes from `handover` to `closed`.
> - New for v1: track the 60-day bug-fix warranty per project (its end date), and which clients we host.

---

## 1. Why this exists

| Problem today | What the admin fixes |
|---|---|
| Leads arrive by email, Telegram, phone and the site form, and some are answered late or never | One inbox, instant alerts, a visible "time to first reply" |
| Prices on the website and in proposals can drift apart | One package catalogue feeds both |
| The site promises Discovery → Pilot → Build → Handover → Hosting, but nothing tracks it | Projects follow exactly those stages |
| The site promises "full source, docs, admin access, tested backups" at handover | A handover checklist that has to be complete before a project can close |
| Nothing shows which systems we host or are still under warranty | Hosting and warranty end dates on each project |
| Payment is 30% / 40% / 30%, tracked by memory | Invoices created automatically from milestones |

**Second goal: proof.** The admin is built with the same stack and the same standards YEGHNIK sells (React, FastAPI,
PostgreSQL, roles, audit log, hy/ru/en). A cleaned-up demo copy is what we show prospects.

**Non-goals for v1:** full accounting or payroll, team chat, a general project-management tool (we don't rebuild
Jira), or marketing automation.

---

## 2. Users and roles

| Role | Who | Can do |
|---|---|---|
| **Owner** | Founders | Everything, including billing, settings, users, deleting records and exports |
| **Sales** | Whoever answers leads | Leads, clients, proposals, packages (read), content (edit, publish) |
| **Delivery** | Developers and project leads | Projects, milestones, handover, support; clients (read); no money figures except their own project's budget |
| **Finance** *(optional, v1.5)* | An accountant | Invoices, payments, reports; read-only elsewhere |
| **Client** *(v2, portal)* | A client's staff | Only their own company: projects, milestones, documents, invoices, support requests |

Access rules:

- Permissions are checked on the server for every request. Hiding a button in the interface is never the only guard.
- "Read" access to a client never includes proposals or invoices unless the role allows money figures.
- Every role can see the activity log of the records it can open; only the Owner sees the global audit log.

### Permission matrix (v1)

| Area | Owner | Sales | Delivery |
|---|---|---|---|
| Leads | full | full | read (if assigned to a project) |
| Clients & contacts | full | full | read |
| Proposals | full | full | — |
| Package catalogue | full | read | read |
| Projects & milestones | full | read | full |
| Handover checklist | full | read | full |
| Invoices & payments | full | read (own deals) | — |
| Support requests | full | read | full |
| Website content | full | edit + publish | edit (drafts only) |
| Users, roles, settings | full | — | — |
| Audit log, exports | full | — | — |

---

## 3. Scope by version

| | v1 — launch (critical) | v2 — first paying clients | v3 — later |
|---|---|---|---|
| Sales | Leads inbox, pipeline, alerts | Lead scoring, email templates | Proposal drafting from call notes (AI) |
| Offer | Package catalogue, proposals + PDF | Proposal view tracking, e-signature | — |
| Delivery | Clients, projects, milestones, handover checklist, warranty dates | File storage | Client portal, team workload planning |
| Money | Milestone invoices (manual "paid") | Overdue reminders, recurring hosting billing | Accounting integration |
| Support | — | — | Support requests with response targets, status page |
| Website | Content editor (3 languages), publish | Case study builder with images | A/B tests |
| Insight | Home dashboard (5 numbers) | Margin per project, time tracking | Forecasts |
| Platform | Login + 2FA, roles, audit log, backups, export | Notifications centre | Public API |

v1 is the six blocks in sections 4.1–4.6. Everything else waits until v1 is used daily.

---

## 4. Modules (v1)

### 4.1 Leads inbox

**Purpose:** never lose or answer a lead late.

**Where leads come from**
- The website's contact and booking forms post straight to `POST /api/public/leads`, with spam protection: a honeypot field plus a rate limit by IP.
- Manual entry for leads that arrive by phone, Telegram, referral or events.
- v2: forwarding a dedicated mailbox, such as `leads@`, creates a lead.

**Lead fields**

| Field | Notes |
|---|---|
| Name, company, email, phone | Email or phone is required |
| Language | `hy` / `ru` / `en`, taken from the page it came from |
| Source | website-form, booking, referral, phone, telegram, event, other |
| Campaign | UTM source, medium and campaign; the page URL |
| Message | As submitted |
| Interest | Package of interest (optional), services (multi-select from the catalogue) |
| Budget range | <$500, $500–2k, $2k–8k, $8k+, unknown |
| Status | `new → contacted → call_booked → proposal_sent → won / lost / not_a_fit` |
| Lost reason | Required when lost: price, timing, chose competitor, no reply, not a fit, other |
| Owner | User; leads are assigned round-robin or to the Owner by default |
| Next action + due date | Required for every open status except `new` |
| First reply at | Set automatically by the first logged call, email or message |

**Screens**
- **Inbox list:** filters by status, owner, source, language and overdue; sorted by "next action due". Badges show *New*, *Overdue* and *No reply after 2h*.
- **Pipeline board:** columns are the statuses, cards can be dragged, and each column shows a total by budget.
- **Lead detail:** contact info, timeline (status changes, notes, calls, emails, proposals), the next action, and "Convert to client".

**Rules**
- A new lead sends an instant alert: Telegram bot to the owner's chat, plus email.
- If there is no first reply within **2 working hours**, the lead is flagged and the Owner is alerted.
- "Convert to client" creates the Client and Contact (with duplicate check on email, phone and company name) and links the lead.
- Leads are never deleted by non-Owners; they are archived.

### 4.2 Package catalogue and proposals

**Purpose:** one source of truth for what we sell and at what price.

**Catalogue entities**
- **Package (a system sold for a one-time price):** website or portal, CRM, WMS, ERP.
  - Name, short description and feature list, in all three languages.
  - "From" price.
  - Default milestones.
  - Website flags: shown on site, highlighted ("Most chosen").
  - Sort order.
- **Monthly plan:** Hosting from $10 (on the website); Basic $75, Standard $150, Advanced $300 support (unpublished).
  - Name and what's included, in all three languages.
  - Monthly price.
  - **Response target** in working hours, for example 48 / 24 / 8 (to confirm).
  - Included development hours per month.
- **Add-on:** a line item with a unit price, for example extra integration, data migration or extra language.
- Prices are stored in USD. Proposals can be issued in USD, EUR or AMD at an exchange rate fixed on the proposal (entered manually in v1).

**Proposal**
- Built from one package plus add-ons and custom lines, an optional care plan, and discounts. A discount over 15% needs Owner approval.
- **Payment schedule**, defaulting to the site's terms: **30% at start · 40% at milestone · 30% at acceptance**. Editable per proposal.
- **Statuses:** `draft → sent → accepted / declined / expired`; valid for 30 days by default.
- **Output:** a branded PDF in the client's language, using the same type and colours as the business card, and a v2 web link.
- **Versioning:** editing a sent proposal creates v2; old versions stay readable.
- **When accepted:**
  - A Project is created from the package's default milestones.
  - The invoice schedule follows the payment terms.
  - The lead moves to `won`.

**Website link:** the site's Pricing section is built from published packages and care plans. Changing a price in the
admin and publishing triggers a site rebuild (see 4.5).

### 4.3 Clients and projects

**Client:** company name and legal name, tax ID (optional), country and city, preferred language, contacts
(name, role, email, phone, "main contact"), notes, tags, and status (`active`, `past`, `paused`).

**Project**

| Field | Notes |
|---|---|
| Client, name, code | Code like `YGH-2027-004` |
| Package, proposal | Linked |
| Stage | `discovery → pilot → build → handover → care → closed`, the same stages as the website |
| Lead and team | Users |
| Start, target date | Target date flags red when it has passed |
| Budget | From the proposal; visible only to roles with money access |
| Repository URL, environments | Links only, never secrets |

**Milestones** — title, description, due date, status (`planned → in_progress → demo_ready → accepted`), and whether
it triggers an invoice. A demo date and a client-accepted date are recorded.

**Screens**
- Projects list: stage, health, next milestone and overdue items.
- Project detail with tabs: Overview, Milestones, Handover, Invoices, Files (links in v1), Activity.
- Client detail: contacts, projects, proposals, invoices and lifetime value.

**Health** is calculated automatically:
- **Green:** on schedule.
- **Amber:** a milestone is more than 3 days late, or an invoice is overdue.
- **Red:** a milestone is more than 10 days late, or an invoice is more than 30 days overdue.

### 4.4 Handover checklist

**Purpose:** make "Many agencies keep the keys. We hand them over." provable.

Default checklist, editable per project:

1. Source code repository transferred to the client's organisation account
2. Documentation delivered: architecture, deploy, admin guide
3. Servers, databases, domains and accounts registered to the client
4. Backups automated **and a restore tested** (date and who tested it are recorded)
5. Team training done (date, attendees)
6. Client admin accounts created; client confirmed they can log in
7. Our access to production reduced to the level the care plan needs
8. Handover document signed or accepted

**Rules**
- A project cannot move to `care` or `closed` until all items are ticked or marked "not applicable" with a reason.
- Each tick records who and when.
- **Credentials are never stored in the admin.** The checklist links to a password-manager entry, such as a shared 1Password or Bitwarden vault.

### 4.5 Website content

**Purpose:** change what changes often without a developer, safely, in three languages.

**Editable in v1**

| Content | Fields |
|---|---|
| Packages, care plans | From 4.2; no separate editing |
| Case studies | Title, client (or "anonymised"), industry, problem, solution, results (numbers), stack, images, publish flag |
| FAQ | Question, answer, order |
| Hero stats | The 4 figures under the hero |
| Contact details | Email, phone, booking URL, social links (replaces `src/site.config.ts`) |

**Editing**
- Each item shows **EN / HY / RU tabs side by side** and a completeness badge, such as "HY missing".
- **Publishing a language with missing fields is blocked.** The Owner can override and is warned.
- Statuses are `draft` and `published`.
- **Preview** opens the staging site.
- **Publish** calls a deploy hook, so the static Astro site rebuilds and fetches content at build time.
- Rich text is limited to the site's own markup: `*accent*` for the gold italic word, and links. No arbitrary HTML.

**Why this approach:** the public site stays static, fast and safe, and the admin can be down without the website going down.

### 4.6 Platform: accounts, safety, data

- **Login**
  - Email + password, with **TOTP two-factor required** for all internal users. Optional "Sign in with Google" for the team domain.
  - Sessions expire after 12 hours of inactivity.
  - Lockout after 10 failed attempts.
- **Audit log:** who changed what, when and from which IP, with before and after values for money fields, statuses, permissions and publishing. It is append-only and kept for 2 years.
- **Backups:** nightly database backup with 30 days kept off-site, and a **monthly restore test** logged in the admin itself.
- **Export:** the Owner can export any list to CSV and the full database dump.
- **Soft delete** everywhere; the Owner can restore within 30 days.
- **Interface language:** EN to start; the strings are kept ready for HY and RU.
- **Notifications:** a Telegram bot and email (provider TBD). There is no in-app notification centre until v2.

---

## 5. Home dashboard (v1)

Five numbers, one screen, no chart junk:

1. **Open pipeline:** total value of open leads and sent proposals, with count
2. **Win rate:** won ÷ (won + lost), last 90 days
3. **Median time to first reply:** last 30 days, target < 2 working hours
4. **Monthly recurring revenue:** sum of active hosting and support plans
5. **Overdue:** invoices overdue (amount), milestones overdue (count)

Below the numbers: **"Needs attention"**, a single list of overdue next actions, late milestones, overdue invoices and
unanswered leads, each linking to the record.

---

## 6. Invoices (v1 minimal)

- Created from the proposal's payment schedule when a milestone is marked as invoiceable, or manually.
- **Fields:** number (`YGH-INV-2027-0001`), client, project, lines, currency, amount, issue date, due date (default +7 days), status (`draft → issued → paid / void`).
- **PDF in the client's language.** Payments are marked paid manually in v1, with date and method.
- Care plans: in v1 a monthly reminder lists the care invoices to issue. Automatic recurring invoices come in v2.
- Out of scope for v1: tax calculation, e-invoicing to a tax authority, and card payments. The invoice is a document we send; accounting happens in the existing system.

---

## 7. Version 2 summary

- **Client portal** *(moved to later)*: clients log in and see project stage, milestones (with "Accept" buttons), documents, invoices, and their handover checklist read-only. They can open support requests.
- **Support requests** *(moved to later)*
  - Fields: priority, category, channel, care plan.
  - **Response and resolution timers** use the care plan's targets, with working hours set in Settings.
  - A breach alerts the project lead.
  - Monthly report per client: requests, response times, development hours used against hours included.
- **Time tracking:** per project and milestone, to compare against the fixed price and see real margins.
- **Recurring hosting billing and reminders:** reminders at 3 days before due, 3 days late and 10 days late.
- **File storage:** contracts, designs and docs, per project, with client visibility on or off.

---

## 8. Data model (v1)

```
User(id, name, email, role, totp_secret, active, last_login_at)
Lead(id, name, company, email, phone, lang, source, utm_*, page_url, message,
     budget_range, status, lost_reason, owner_id→User, next_action, next_action_due,
     first_reply_at, client_id→Client?, created_at, archived_at)
LeadActivity(id, lead_id, user_id, type[note|call|email|message|status], body, created_at)

Client(id, name, legal_name, tax_id, country, city, lang, status, tags[], notes)
Contact(id, client_id, name, role, email, phone, is_main)

Package(id, slug, price_from_usd, is_published, is_highlighted, sort)
PackageI18n(package_id, lang, name, short, features[])
PackageMilestoneTemplate(id, package_id, title, pct_of_price, sort)
CarePlan(id, slug, price_month_usd, response_target_h, included_dev_h, is_published, sort)
CarePlanI18n(care_plan_id, lang, name, body)
AddOn(id, name, unit_price_usd, unit)

Proposal(id, lead_id?, client_id, version, currency, fx_rate, status, valid_until,
         discount_pct, care_plan_id?, total, created_by, sent_at, accepted_at)
ProposalLine(id, proposal_id, kind[package|addon|custom], ref_id?, title, qty, unit_price)
PaymentTerm(id, proposal_id, label, pct, trigger[start|milestone|acceptance], sort)

Project(id, code, client_id, proposal_id, name, stage, lead_user_id, start_date,
        target_date, budget, repo_url, health)
ProjectMember(project_id, user_id)
Milestone(id, project_id, title, description, due_date, status, demo_at,
          accepted_at, invoice_trigger, sort)
HandoverItem(id, project_id, title, status[open|done|na], na_reason, done_by, done_at, vault_link)

Invoice(id, number, client_id, project_id, currency, amount, issue_date, due_date,
        status, paid_at, paid_method, payment_term_id?)
InvoiceLine(id, invoice_id, title, qty, unit_price)

CaseStudy(id, slug, client_id?, anonymised, industry, stack[], is_published, sort)
CaseStudyI18n(case_study_id, lang, title, problem, solution, results)
Faq(id, sort, is_published) + FaqI18n(faq_id, lang, question, answer)
SiteSetting(key, value)            -- contacts, hero stats, booking URL
AuditLog(id, user_id, action, entity, entity_id, before, after, ip, at)
```

Conventions:
- All tables carry `created_at`, `updated_at` and `deleted_at` for soft delete.
- Money is stored as integer minor units with a currency code.
- Translatable content sits in `*I18n` tables keyed by `lang ∈ {en, hy, ru}`.

---

## 9. Website ↔ admin contract

| Direction | Endpoint | Notes |
|---|---|---|
| Site → admin | `POST /api/public/leads` | Fields from the form + `lang`, `page_url`, UTM; honeypot; rate-limited; returns 201 |
| Site build → admin | `GET /api/public/content?lang=` | Published packages, care plans, case studies, FAQ, settings; read-only token |
| Admin → host | Deploy hook on publish | Rebuilds the static site; the last build status is shown in the admin |

If the admin is unreachable at build time, the build uses the last cached content snapshot and does not fail.

---

## 10. Non-functional requirements

- **Stack:** React + TypeScript (frontend), FastAPI (API), PostgreSQL. The same stack we sell, so the admin doubles as a demo.
- **Hosting:** EU or nearby region. HTTPS only, plus security headers.
- **Performance:** lists under 1 s for 10k records; PDF generation under 3 s.
- **Accessibility:** keyboard-usable; WCAG AA contrast. The design uses the website's tokens (Ink, Graphite, Gold, Steel) in a denser layout.
- **Privacy**
  - Store only what is needed.
  - Lead data from people who never became clients is deleted or anonymised after 24 months.
  - A privacy notice on the site's forms.
- **Testing**
  - API tests for permissions on every endpoint.
  - End-to-end tests for: lead → proposal → accept → project → invoice → paid.

---

## 11. Delivery plan (suggested)

| Phase | Weeks | Delivers |
|---|---|---|
| 0. Foundations | 1 | Auth + 2FA, roles, audit log, database, deploy, backups |
| 1. Leads | 1–2 | Site form → inbox, pipeline, Telegram alerts, reply timer |
| 2. Catalogue + proposals | 2 | Packages, care plans, add-ons, proposal builder, PDF |
| 3. Clients + projects | 2 | Clients, projects, milestones, handover checklist, health |
| 4. Content + invoices | 2 | 3-language content editor, publish hook, invoices, dashboard |
| **v1 total** | **~8–9** | Used daily by the team before any v2 work starts |

Each phase ends with a working demo, the same promise the website makes to clients.

---

## 12. Acceptance criteria for v1

- [ ] A lead submitted on `/ru/` appears in the inbox within 10 s with `lang=ru` and the UTM data, and a Telegram alert arrives.
- [ ] A lead with no reply after 2 working hours is flagged and the Owner is alerted.
- [ ] Changing a package price and publishing updates the website's Pricing section in all three languages after the rebuild.
- [ ] Publishing content with the Armenian translation missing is blocked for Sales.
- [ ] Accepting a proposal creates a project with milestones and a 30/40/30 invoice schedule.
- [ ] A project cannot close while any handover item is open.
- [ ] A Delivery user cannot see any proposal, invoice or budget figure, even through the API directly.
- [ ] Every status, price or permission change appears in the audit log with before and after values.
- [ ] Last night's backup has been restored on a test database and the restore is logged.

---

## 13. Open questions

1. **Team:** how many people will use it at launch, and who answers leads?
2. **Support plan response targets** (only if these plans are sold): confirm 48 / 24 / 8 working hours for Basic / Standard / Advanced, and the working hours (for example Mon–Fri 10:00–19:00 Yerevan).
3. **Currencies:** do clients pay in AMD by bank transfer only, or also USD/EUR? Do invoices need a legal entity's bank details per currency?
4. **Accounting:** which system does the accountant use, and is a CSV export enough for v1?
5. **Alerts channel:** Telegram bot, WhatsApp or email? Telegram is assumed.
6. **Booking:** Cal.com or Calendly? Its webhook should create or update the lead with the booked time.
7. **Where the admin is hosted**, and which domain or email provider sends the PDFs and alerts.
8. **Demo copy:** should we maintain an anonymised demo instance of the admin for sales calls?
