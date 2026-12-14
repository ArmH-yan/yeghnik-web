import en from './en';
import hy from './hy';
import ru from './ru';
import type { Dict } from './en';

export type Lang = 'en' | 'hy' | 'ru';

export const dicts: Record<Lang, Dict> = { en, hy, ru };

export const languages: { code: Lang; short: string; name: string; href: string }[] = [
  { code: 'en', short: 'EN', name: 'English', href: '/' },
  { code: 'hy', short: 'HY', name: 'Հայերեն', href: '/hy/' },
  { code: 'ru', short: 'RU', name: 'Русский', href: '/ru/' },
];

export function t(lang: Lang): Dict {
  return dicts[lang];
}
