# YEGHNIK — Website Strategy & UX Architecture

*v1 · 2026-12-08 · source: founder brief + ChatGPT business plan + logo kit (Mark B · Node · P1 Flush)*

---

## 0. The brief, condensed

| | |
|---|---|
| **What Yeghnik is** | A custom business software studio, based in Armenia. It builds operations systems (WMS/inventory, CRM, ERP modules), automation and integrations, dashboards, and web portals. |
| **Who buys** | Mostly B2B: SMEs that have outgrown Excel, WhatsApp and paper. First targets are wholesale/distribution and construction, then manufacturing, retail and logistics. Some B2C and smaller clients (websites, e-commerce). |
| **Promise** | Budget-friendly, fast, and able to build whatever the business problem needs. Sold as clear packages. |
| **Feel** | Technical and serious, with a little luxury. |
| **Markets** | Armenia first, then Georgia/UAE, then the EU/UK. The site is English-first with Armenian and Russian versions. |
| **Brand assets** | Antler-Y mark. Graphite `#12161C`, Paper `#EDEBE6`, Signal Gold `#E8B84A`, Dark Gold `#B8860B`. Space Grotesk 600 and JetBrains Mono. |

### Two tensions to resolve on purpose

1. **"Budget-friendly" vs "a little luxury".** Luxury brands hide prices. SME owners leave when they can't find one. **Resolution: luxury in the craft, openness in the commerce.** Show "from" prices and make the page itself feel expensive. Precision is the luxury here, not gold foil.
2. **"Yeghnik" doesn't sound like IT.** The ChatGPT conversation reached the same conclusion. A first-time visitor sees a deer/antler mark and could guess design studio, architecture or outdoor brand. **Resolution: the descriptor carries the meaning every time the name appears.** Use **YEGHNIK — Business Software & Systems** in the hero, the meta title and the footer. "Works / Systems" in the lockup is fine for the logo, but on its own it doesn't say *software*.

### One primary action

You said "everything, let's discuss later". The site still needs **one** main button, or every button becomes noise.

- **Primary CTA:** `Book a 30-min discovery call` (call-first B2B selling, as in the business plan)
- **Secondary CTA:** `See packages & prices`
- **Tertiary, low commitment:** `Try the live demo` (the WMS demo)

Everything else, such as WhatsApp/Telegram, email and the brief form, is a contact *method*, not a competing CTA.

---

## 1. Exact page structure

### Sitemap (launch version: 7 pages)

```
/                     Home
/solutions            Solutions (one page, anchored sections)
   #operations        Operations systems — WMS, inventory, CRM, ERP modules
   #automation        Automation & integrations — APIs, payments, accounting, docs
   #data              Data & dashboards — BI, reporting, migration
   #web               Websites, e-commerce & portals
/work                 Case studies (index)
/work/[slug]          Case study detail — WMS, Construction Ops, CRM
/pricing              Packages + Care plans
/process              How we work
/about                Studio, people, the name
/start                Start a project (brief form + call booking)

Later (month 4+):  /industries/[construction|distribution|...]  ·  /insights
Global:            EN / HY / RU switch · /privacy · /terms
```

**Navigation:** `Solutions · Work · Pricing · Process · About` + gold button `Book a call` + language switch `EN ▾`.
Keep it to five words. Don't use dropdown mega-menus for a seven-page site.

### Home: section order

| # | Section | Job | Content |
|---|---|---|---|
| 01 | **Hero** | Say what we do in 5 seconds | See §3 |
| 02 | **Proof strip** | Instant credibility | Mono-caps facts: `REACT · FASTAPI · POSTGRESQL` · `EN / HY / RU` · `YEREVAN, ARMENIA` · `YOU OWN THE CODE`. Use client logos only once they are real. |
| 03 | **"Sound familiar?"** | The visitor recognises their own problem | 4–6 symptoms: *"Stock in Excel doesn't match the shelf." "Orders arrive on WhatsApp and get lost." "You find out about problems at month-end."* |
| 04 | **What we build** | Services as outcomes | 4 tiles (Operations · Automation · Data · Web). Each has a one-line outcome, 3 examples and a link. |
| 05 | **Featured work** | Show real software | 1 large case (WMS) + 2 smaller ones. Real screenshots, labelled `DEMO PROJECT` until real clients exist. |
| 06 | **How we work** | Remove fear of the unknown | 5 steps: Discovery → Pilot → Build → Handover → Care, with duration and deliverable per step. |
| 07 | **Packages preview** | Price anchor | 3 packages with "from" prices → `/pricing` |
| 08 | **What you get at handover** | Trust, and what other agencies hide | Code ownership, documentation, admin access, backups, training. |
| 09 | **Live demo** | Low-commitment conversion | "Click around a real warehouse system." Demo login button. |
| 10 | **FAQ** | Handle objections | Cost, timeline, ownership, "what if you disappear", support, language |
| 11 | **Final CTA** | Close | "Tell us how your business runs. We'll show you what to automate first." + call booking |
| — | **Footer** | | Lockup, descriptor, contacts, languages, small *Եղնիկ* name story line |

### Pricing page: structure

```
01  Business Digitization     from $500     — website/portal, basic database, forms, simple reports
02  Business Automation       from $2,000   — custom management app, workflows, integrations,
    ★ most chosen                              permissions, dashboards
03  Enterprise Systems        from $8,000   — multi-module ERP, multi-location, migration,
                                               advanced integrations
──────────────────────────────────────────────
Care plans (after launch)     Basic $75/mo · Standard $150/mo · Advanced $300/mo
Discovery (complex projects)  fixed fee, credited against the build if you proceed
Payment terms                 30% start · 40% milestone · 30% acceptance
```

> These prices come from the business plan and are placeholders. Set the final numbers yourself before launch.

### Case study page: template

`Scenario → The problem (before) → Constraints → What we built → Architecture (diagram) → Screens / 60-sec video → Result → Stack → CTA "Need something similar?"`
Demo projects say **Demo project** at the top. Never invent clients or results.

---

## 2. Sections template sites skip (and Yeghnik should have)

1. **"Sound familiar?" problem mirror.** Templates open with services. Buyers think in symptoms ("stock doesn't match"), not categories ("WMS").
2. **Visible prices.** Templates say "Contact us for a quote." For a budget-friendly brand, a public "from $X" is the strongest trust signal you have, and it filters out bad-fit leads.
3. **Process with time and deliverables.** Not "1. Plan 2. Build 3. Launch". Show *"Pilot — 2–4 weeks — one working module in your hands."* This is where "fast" becomes believable. (Use durations you can actually hit.)
4. **"What you get at handover."** Source code, documentation, admin credentials, backup policy, training session. Most agencies hide ownership terms. Showing them signals confidence.
5. **A live, clickable demo.** Most agencies show screenshots. A working WMS demo with a "log in as demo user" button proves you build real systems.
6. **"When we're not the right fit."** For example: *"If you need a 3-page site by Friday, a template builder is cheaper."* Honest disqualification reads as senior and premium.
7. **Architecture diagrams in case studies.** Simple box-and-line diagrams drawn in the brand's 45° style. B2B technical buyers trust this more than mockups.
8. **Care plans as a product.** Templates end at "launch". Showing post-launch support answers the SME's biggest fear: *"What happens when it breaks?"*
9. **The name story, kept small.** One line in the footer and a short block on About: *Եղնիկ (yeghnik) — Armenian for "doe". Antlers branch like systems: many processes, one structure.* It makes the name memorable without taking over the brand.
10. **An "If we disappear" FAQ.** Answer: you own the code, it's documented, and it runs on standard open technology any developer can maintain. Nobody else answers this, and every SME owner wonders it.

---

## 3. Above the fold

Desktop 1440×900 and mobile 390×844. Everything below must be visible **without scrolling**.

```
┌───────────────────────────────────────────────────────────────────────────┐
│ [Y] YEGHNIK      Solutions  Work  Pricing  Process  About   EN▾ [Book a call]│
├───────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  BUSINESS SOFTWARE & SYSTEMS  ← mono, gold, tracked                       │
│                                                                           │
│  Software built around                         ┌───────────────────────┐  │
│  how your business                              │  real WMS screenshot  │  │
│  actually works.                                │  (stock movements     │──┼─ bleeds off
│                                                 │   table + chart)      │  │  right edge
│  Custom systems, automation and integrations    └───────────────────────┘  │
│  for growing companies. Fixed packages,                                    │
│  first working module in weeks.                                            │
│                                                                           │
│  [ Book a 30-min call → ]   See packages & prices                          │
│                                                                           │
│  ─────────────────────────────────────────────────────────────────────    │
│  REACT · FASTAPI · POSTGRESQL   │   YOU OWN THE CODE   │   EN / HY / RU     │
└───────────────────────────────────────────────────────────────────────────┘
```

**Must be above the fold:**
- The descriptor *Business Software & Systems*. It solves the "Yeghnik doesn't sound like IT" problem.
- An outcome headline of 8 words or fewer, written about *their* business, not about you.
- A sub-line that carries the three promises: **custom** ("anything"), **packages** ("budget"), **weeks** ("fast").
- One primary button and one text link.
- **Real product UI.** Not an illustration, not a stock photo, not a 3D blob.
- The proof strip.

**Must NOT be above the fold:** a slider or carousel, autoplay video, a deer illustration, "Welcome to Yeghnik", a cookie banner covering the CTA, or a chat widget popping up in the first 10 seconds.

**Mobile:** headline → sub → button → screenshot. The screenshot moves below the button. Keep the sticky header slim: logo mark + `Book a call`.

---

## 4. Layout decisions that feel premium

All of these come from the existing logo spec, so the site and the mark feel like one system.

**Colour discipline**
- Graphite `#12161C` for the hero, footer and "dark" sections. Paper `#EDEBE6` for reading sections. Alternate them to give the page rhythm.
- **Gold is for interaction and emphasis only:** buttons, the active nav item, key numbers, the eyebrow. Keep it to about 5% of the screen. Gold everywhere looks cheap. Gold as a signal looks expensive.
- Use Dark Gold `#B8860B` for gold text and accents on Paper backgrounds (contrast).
- No gradients, no glow, no blue. ChatGPT made the same point: avoid circuit boards, robots and neon AI aesthetics.

**Typography**
- **Space Grotesk 600** for headlines, large and tight (tracking −1% to −2% at display sizes; the +16% tracking is for the logo only).
- **JetBrains Mono** for eyebrows, labels, numbers, prices, step counters and the proof strip, uppercase with wide tracking like the logo descriptor. This one choice does most of the "technical" work.
- Body text: Space Grotesk 400, or **Inter** if longer paragraphs feel quirky. **Two families maximum, three only if body needs Inter.**
- Fixed type scale, e.g. 14 / 16 / 20 / 28 / 40 / 64 / 88px. No in-between sizes.

**Grid and space**
- 12-column grid, 1200–1280px max content width, 24px gutters.
- **Spacing scale on 8px:** 8 / 16 / 24 / 40 / 64 / 96 / 144. Section padding 144px desktop, 80px mobile. Generous space is the cheapest form of luxury.
- **Asymmetry:** headlines take 7 columns, visuals 5 and bleed off the edge. Avoid centred-everything layouts.

**One graphic language: the 45° branch from the mark**
- The logo is built on 45° diagonals and a diamond node. Use **only** that as decoration:
  - process steps connected by a branching 45° line with diamond nodes
  - architecture diagrams drawn in the same stroke style
  - the diamond node as the bullet point and list marker
  - one subtle hero animation: the antler-Y draws itself once on load (≤1.2s), then stays still.
- **No icon packs.** Generic line icons are the fastest way to look templated.

**Section labelling**
- Every section starts with a mono index: `01 — WHAT WE BUILD`, `02 — WORK`. It reads like documentation, which suits a systems company.

**Surfaces**
- 1px hairline borders (`rgba(237,235,230,.12)` on dark) instead of drop-shadow cards. Corners 0–4px, sharp like the logo, not bubbly 16px.
- Screenshots sit in a thin 1px frame on graphite. No fake laptop or phone mockups.

**Motion**
- 150–250ms ease-out on hover; content fades up 8px on scroll, once. No parallax, no scroll-jacking, no particle backgrounds.

**Performance is part of "premium"**
- Aim for LCP under 1.5s. Self-host the two fonts (subset Latin + Armenian + Cyrillic). Use SVG for the mark and AVIF/WebP for screenshots. A slow site makes the "fast delivery" promise unbelievable.

**Multilingual**
- Check that Space Grotesk covers your Armenian glyphs. It may not. If it doesn't, pair it with **Noto Sans Armenian** at matching weight for the HY version. Test Russian line lengths, which run about 15–25% longer than English, so headlines need room.

---

## 5. The one mistake that makes DIY sites look cheap

> **Filling space with generic visuals instead of real proof.**

Stock photos of people pointing at laptops, icon grids from a free pack, 3D blobs, fake "dashboard" illustrations, gradient hero art. Each piece looks fine alone. Together they tell the visitor that *this company has nothing real to show*. It is the template look, and visitors notice it instantly, even if they can't say why.

For Yeghnik the risk is doubled: a **software** company that shows illustrations *of* software is undermining its own claim.

**The rule:** every image on the site must be either **(a)** a real screenshot, video or diagram of something you built, **(b)** a real photo of the real team or workplace, or **(c)** the brand's own 45° graphic system. If it can't be one of those three, use empty space. Empty space looks intentional. Stock looks templated.

*(Close runner-up: no spacing or type system, so every section is "about right" but nothing lines up. The 8px scale and fixed type scale in §4 fix that.)*

---

## 6. Content you need before building

| Asset | Status | Owner |
|---|---|---|
| WMS demo: clean screenshots ×6, 60-sec workflow video, demo login | polish existing app | founder |
| Construction Ops: screenshots + architecture diagram | document existing work | founder |
| CRM demo: screenshots | build/polish | team |
| Final package prices and real delivery durations | decide | founder |
| Team photos (real, same light, same background) | shoot | — |
| Copy in EN, then HY + RU translation | write EN first | — |
| Domain, business email, call booking tool (Cal.com / Calendly) | set up | — |

---

## 7. Open decisions

1. **Primary CTA:** confirm *Book a 30-min discovery call*. The alternative is a *Project brief form*, which suits international, async clients better.
2. **Prices:** publish "from" prices (recommended), or show package contents without prices?
3. **Build stack for the site itself:** a static site (Astro/Next.js) is recommended for speed and i18n. A CMS only if non-developers will edit content.
4. **Domain:** yeghnik.com / yeghnik.am / yeghnik.works.
