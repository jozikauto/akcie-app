// Which offers are best. Kilograms, litres and pieces never meet in one ranking.
import { dayStatus } from './format.js';
import { addDays, weekOf } from './dates.js';

export const UNITS = ['kg', 'l', 'ks'];
const collator = new Intl.Collator('sk');

export const lacksCard = (offer, settings) =>
  offer.conditions.card && !settings.cards.includes(offer.shop);

/** May this offer be called best for him today? */
export const isForHim = (offer, settings, today) =>
  dayStatus(offer, today) === 'current'
  && settings.shops.includes(offer.shop)
  && !lacksCard(offer, settings);

/** Shops from which there is no offer now or later, for example between two leaflets. */
export const shopsWithout = (offers, shops, today) =>
  shops.filter((shop) => !offers.some((offer) => offer.shop === shop && offer.validTo >= today));

const hasConditions = ({ conditions: c }) => c.card || c.coupon || c.minPieces !== null;

const byName = (a, b) => collator.compare(a.name, b.name) || (a.id < b.id ? -1 : 1);

const byUnitPrice = (a, b) =>
  a.unitPrice.price - b.unitPrice.price
  || Number(hasConditions(a)) - Number(hasConditions(b))
  || a.price - b.price
  || byName(a, b);

/** Separate rankings; offers with a card he lacks come after the others in each of them. */
export function rankByUnit(offers, settings, today) {
  const out = { kg: [], l: [], ks: [], none: [], future: [] };
  for (const offer of offers) {
    const status = dayStatus(offer, today);
    if (status === 'expired') continue;
    if (status === 'future') out.future.push(offer);
    else out[offer.unitPrice?.per ?? 'none'].push(offer);
  }
  const usableFirst = (next) => (a, b) =>
    Number(lacksCard(a, settings)) - Number(lacksCard(b, settings)) || next(a, b);
  for (const unit of UNITS) out[unit].sort(usableFirst(byUnitPrice));
  out.none.sort(usableFirst(byName));
  out.future.sort((a, b) => (a.validFrom < b.validFrom ? -1 : a.validFrom > b.validFrom ? 1 : byName(a, b)));
  return out;
}

export function discount(offer) {
  if (offer.originalPrice) return (offer.originalPrice - offer.price) / offer.originalPrice;
  return (offer.discountPct ?? 0) / 100;
}

/**
 * Best offer of one food. When its offers use different units, only the most common unit is
 * compared, because a price per kilogram says nothing about a price per piece.
 */
export function bestForFood(foodId, offers, settings, today) {
  const usable = offers.filter((o) => o.foods.includes(foodId) && isForHim(o, settings, today));
  if (usable.length === 0) return null;
  let best = [];
  for (const unit of UNITS) {
    const same = usable.filter((offer) => offer.unitPrice?.per === unit);
    if (same.length > best.length) best = same;
  }
  if (best.length > 0) return best.sort(byUnitPrice)[0];
  return usable.sort((a, b) => a.price - b.price || byName(a, b))[0];
}

export function bestFavourites(offers, settings, today) {
  const rows = [];
  const without = [];
  const used = new Set();
  for (const foodId of settings.foods) {
    const offer = bestForFood(foodId, offers, settings, today);
    if (!offer) without.push(foodId);
    else if (!used.has(offer.id)) {
      used.add(offer.id);
      rows.push(offer);
    }
  }
  return { rows, without };
}

/**
 * Where to shop for his favourite foods: the shops with their cheapest offers, and the one shop that has
 * an offer for most of them.
 */
export function whereToGo(offers, settings, today) {
  const { rows, without } = bestFavourites(offers, settings, today);
  const groups = settings.shops.map((shop) => ({ shop, rows: rows.filter((offer) => offer.shop === shop) }))
    .filter((group) => group.rows.length > 0)
    .sort((a, b) => b.rows.length - a.rows.length);
  const usable = offers.filter((offer) => isForHim(offer, settings, today));
  let single = null;
  // Shops with more of the cheapest offers are asked first, so they win when the numbers are equal.
  for (const { shop } of groups) {
    const count = settings.foods.filter((food) => usable.some((o) => o.shop === shop && o.foods.includes(food))).length;
    if (count > (single?.count ?? 0)) single = { shop, count };
  }
  return { groups, single, without, foods: settings.foods.length };
}

/** Biggest discounts from the shop's own old price, one per food, unconditional ones first. */
export function bestToday(offers, settings, today) {
  const sorted = offers
    .filter((offer) => discount(offer) > 0 && isForHim(offer, settings, today))
    .sort((a, b) => Number(hasConditions(a)) - Number(hasConditions(b))
      || discount(b) - discount(a) || byName(a, b));
  const seen = new Set();
  return sorted.filter((offer) => {
    if (offer.foods.some((food) => seen.has(food))) return false;
    for (const food of offer.foods) seen.add(food);
    return true;
  });
}

/** What he pays less than the shop's own old price, or 0. */
export const saving = (offer) => (offer.originalPrice ? offer.originalPrice - offer.price : 0);

/** One offer to open the day with: another one each day, his favourite foods first. */
export function tipOfDay(offers, settings, today) {
  const good = bestToday(offers, settings, today).filter((offer) => saving(offer) > 0 && !hasConditions(offer) && !offer.someStores && offer.conditionsSure);
  const liked = good.filter((offer) => offer.foods.some((food) => settings.foods.includes(food)));
  const pool = (liked.length > 0 ? liked : good).slice(0, 7);
  return pool.length > 0 ? pool[Math.floor(Date.parse(today) / 86400000) % pool.length] : null;
}

/** Which offers he wants to see. The week runs from Monday to Sunday. */
export const PERIODS = [
  { id: 'vsetky', name: 'Všetky ponuky' },
  { id: 'nove', name: 'Nové tento týždeň' },
  { id: 'nedela', name: 'Platia do konca týždňa' },
  { id: 'konci', name: 'Končia dnes alebo zajtra' },
];

export function inPeriod(offer, period, today) {
  const { monday, sunday } = weekOf(today);
  if (period === 'nove') return offer.validFrom >= monday && offer.validFrom <= sunday && offer.validTo >= today;
  if (period === 'nedela') return offer.validFrom <= today && offer.validTo >= sunday;
  if (period === 'konci') return offer.validFrom <= today && offer.validTo >= today && offer.validTo <= addDays(today, 1);
  return true;
}
