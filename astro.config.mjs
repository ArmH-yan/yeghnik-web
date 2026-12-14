// @ts-check
import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://yeghnik.com',
  i18n: {
    defaultLocale: 'en',
    locales: ['en', 'hy', 'ru'],
    routing: { prefixDefaultLocale: false },
  },
});
