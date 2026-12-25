# yeghnik-web

Marketing site for **YEGHNIK — Business Software & Systems**.
Static [Astro](https://astro.build) site, English-first with Armenian (`/hy/`) and Russian (`/ru/`) versions.
Strategy and reasoning: [STRATEGY.md](STRATEGY.md).

## Run

```bash
npm install
npm run dev      # http://localhost:4321
npm run build    # static output in dist/
npm run preview  # serve the build
```

## Where things live

| Path | What |
|---|---|
| `src/i18n/en.ts` | **All copy** (source of truth). `hy.ts` / `ru.ts` mirror its shape, so TypeScript flags missing keys. |
| `src/site.config.ts` | Email, call-booking link, demo link, social links |
| `src/styles/global.css` | Design tokens (colours, type scale, 8px spacing), buttons, node bullets |
| `src/components/Home.astro` | Homepage sections + their styles |
| `src/components/ContactForm.astro` | Contact form. Sends leads to the admin panel (see [admin/README.md](admin/README.md)) |
| `src/components/ProductUI.astro` | HTML stand-in for the WMS screenshot |
| `src/components/Mark.astro` | Inline antler-Y mark (with one-time draw animation) |
| `public/` | Favicons, OG image, mark SVGs (copied from `F:\yeghnik-logo`) |

## Before launch (TODO)

- [ ] **Replace `ProductUI` with a real WMS screenshot** (AVIF/WebP). The site's rule is that every visual is real work.
- [ ] Real screenshots for the Construction Ops and CRM cases (currently simple coded placeholders).
- [ ] Set `bookingUrl` (Cal.com / Calendly) and `demoUrl` in `src/site.config.ts`. Until then they fall back to email and the contact block.
- [ ] Host the admin API and build the site with `PUBLIC_ADMIN_API=https://…`. Without it the contact form has nowhere to send requests. Add the site's address to `YGH_PUBLIC_ORIGINS` on the API.
- [ ] Confirm the domain and email (`contact@yeghnik.com` is a placeholder).
- [ ] Confirm system prices, the $10 hosting price and what it covers, the 60-day bug-fix warranty and process durations (all placeholders).
- [ ] Native-speaker review of `hy.ts` and `ru.ts`.
- [ ] Real LinkedIn / GitHub links.

## Fonts

Self-hosted via Fontsource.
- **Headings:** Literata Light + Italic (Latin + Cyrillic), Armenian falls back to Noto Serif Armenian. Wrap a word in `*stars*` in the copy to render it as a gold italic accent.
- **Body/UI:** Space Grotesk (Latin only), Cyrillic → Inter, Armenian → Noto Sans Armenian.
- **Labels and numbers:** JetBrains Mono.
