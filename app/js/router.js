// Addresses after "#". They hold only public ids, never anything personal.
const WITH_ID = new Set(['kategoria', 'ponuka', 'otazky']);
const SIMPLE = new Set(['otazky', 'kam', 'hladat', 'zoznam', 'nastavenia', 'uvod', 'oblubene', 'najlepsie']);
export const SETUP_STEPS = 5;

export const link = (page, id) => (page === 'zmena' ? '#/nastavenia/zmena' : address(page, id));

const address = (page, id) =>
  (page === 'domov' ? '#/' : `#/${page}${id === undefined ? '' : `/${encodeURIComponent(id)}`}`);

export function parseRoute(hash) {
  const parts = String(hash).replace(/^#?\/?/, '').split('/').filter(Boolean);
  if (parts.length === 0) return { page: 'domov' };
  const [page, rest] = parts;
  let id = null;
  try {
    id = rest === undefined ? null : decodeURIComponent(rest);
  } catch {
    return { page: 'nenajdene' };
  }
  if (parts.length > 2) return { page: 'nenajdene' };
  if (WITH_ID.has(page) && id !== null) return { page, id };
  if (page === 'uvod') {
    const step = id === null ? 1 : Number(id);
    return Number.isInteger(step) && step >= 1 && step <= SETUP_STEPS
      ? { page, step } : { page: 'nenajdene' };
  }
  if (page === 'nastavenia' && id === 'zmena') return { page: 'zmena' };
  if (SIMPLE.has(page) && id === null) return { page };
  return { page: 'nenajdene' };
}
