// Links and contacts in one place. Replace the TODOs before launch.
export const site = {
  email: 'contact@yeghnik.com', // TODO: confirm once the domain is registered
  // Admin panel API that receives the contact form. Set PUBLIC_ADMIN_API when building for production,
  // e.g. https://admin.yeghnik.com, and add the site's address to YGH_PUBLIC_ORIGINS there.
  adminApi: import.meta.env.PUBLIC_ADMIN_API ?? (import.meta.env.DEV ? 'http://127.0.0.1:8010' : ''),
  // TODO: replace with a Cal.com / Calendly link. Until then the call button opens an email.
  bookingUrl: 'mailto:contact@yeghnik.com?subject=Discovery%20call',
  // TODO: link to the hosted WMS demo (demo user, demo data). Until then it points to the contact block.
  demoUrl: '#start',
  // TODO: add real profiles
  social: [
    { label: 'LinkedIn', href: '#' },
    { label: 'GitHub', href: '#' },
  ],
};
