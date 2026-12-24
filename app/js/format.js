// Slovak texts for prices, amounts, dates and conditions.
import { addDays, dayAfterPreposition, shortDay } from './dates.js';

const NBSP = '\u00a0';

export function plural(count, one, few, many) {
  if (count === 1) return one;
  if (count >= 2 && count <= 4) return few;
  return many;
}

export const offersCount = (n) => `${n}${NBSP}${plural(n, 'ponuka', 'ponuky', 'ponúk')}`;
export const itemsCount = (n) => `${n}${NBSP}${plural(n, 'položka', 'položky', 'položiek')}`;
export const foundText = (n) => `${plural(n, 'Nájdená', 'Nájdené', 'Nájdených')} ${offersCount(n)}`;

export function price(value) {
  return `${(Math.round(value * 100 + 1e-7) / 100).toFixed(2).replace('.', ',')}${NBSP}€`;
}

const PER = { kg: 'kg', l: 'liter', ks: 'kus' };

export function unitPrice(unit) {
  return unit ? `${price(unit.price)} za${NBSP}${PER[unit.per]}` : null;
}

export function dayStatus(offer, today) {
  if (offer.validTo < today) return 'expired';
  if (offer.validFrom > today) return 'future';
  return 'current';
}

export function validity(offer, today) {
  const end = dayAfterPreposition(offer.validTo);
  switch (dayStatus(offer, today)) {
    case 'expired': return `Už neplatí. Platilo do ${end}`;
    case 'future':
      return offer.validFrom === offer.validTo
        ? `Platí iba jeden deň, ${shortDay(offer.validFrom)}`
        : `Platí od ${dayAfterPreposition(offer.validFrom)} do ${end}`;
    default:
      if (offer.validTo === today) return 'Platí už iba dnes';
      if (offer.validTo === addDays(today, 1)) return `Platí do zajtra, do ${end}`;
      return `Platí do ${end}`;
  }
}

/** Conditions in words. `missing` marks a card he does not have. */
export function conditions(offer, cards, shopName) {
  const { card, coupon, minPieces } = offer.conditions;
  const out = [];
  if (card) {
    out.push(cards.includes(offer.shop)
      ? { icon: 'card', text: `Platí s kartou ${shopName}, ktorú máte`, missing: false }
      : { icon: 'card', text: 'Potrebná karta, ktorú nemáte', missing: true });
  }
  if (coupon) out.push({ icon: 'coupon', text: 'Potrebný kupón', missing: false });
  if (minPieces) {
    out.push({ icon: 'pieces', text: `Pri kúpe aspoň ${minPieces}${NBSP}kusov`, missing: false });
  }
  if (offer.someStores) out.push({ icon: 'shop', text: 'Iba v niektorých predajniach', missing: false });
  return out;
}

/** Printed in the leaflet beside some of these prices; the source does not say beside which. */
export const CARD_MINIMUM = { kaufland: 'Niektoré ceny s kartou Kaufland platia iba pri nákupe nad 20\u00a0€. Pozrite si obrázok alebo leták.' };

/** The state source says nothing about loyalty cards, and he should know that. */
export const CARD_UNKNOWN = 'Zdroj ceny neuvádza, či treba kartu obchodu';
export const STATE_SOURCE = 'cenyslovensko.sk';

export function history(entry) {
  if (!entry) return null;
  const before = `${price(entry.previousPrice)}, platilo do ${shortDay(entry.previousValidTo)}`;
  switch (entry.direction) {
    case 'lower': return { icon: 'down', title: 'Lacnejšie ako naposledy', detail: `Naposledy ${before}` };
    case 'higher': return { icon: 'up', title: 'Drahšie ako naposledy', detail: `Naposledy ${before}` };
    default: return { icon: 'same', title: 'Rovnaká cena ako naposledy', detail: `Naposledy ${before}` };
  }
}

/** Brand and size; the brand only when the name does not say it already. */
export function brandAndSize({ name, brand, size }) {
  const repeated = brand && name.toLowerCase().includes(brand.toLowerCase());
  return [repeated ? null : brand, size].filter(Boolean);
}

export const COOP_NOTE = 'Cena sa môže v rôznych regiónoch líšiť.';

export function safeLink(value) {
  if (typeof value !== 'string') return null;
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && !url.username && !url.password ? url : null;
  } catch {
    return null;
  }
}
