// Shopping list. Each item keeps its own copy of the offer, so new prices never change it.
import { SHOP_IDS, cleanOffer, shopName } from './data.js';
import { addDays, isDay } from './dates.js';
import { price } from './format.js';

const KEY = 'zoznam';
export const OWN_LENGTH = 80;
export const MOST_PIECES = 20;

/** How many pieces he wants. Only more than one is stored. */
export const pieces = (item) => item.count ?? 1;
const withCount = (item, count) => {
  const { count: old, ...rest } = item;
  return Number.isInteger(count) && count > 1 && count <= MOST_PIECES ? { ...rest, count } : rest;
};

const cleanText = (value) =>
  (typeof value === 'string' ? value.replace(/\s+/g, ' ').trim().slice(0, OWN_LENGTH) : '');

function cleanItem(raw) {
  if (!raw || typeof raw !== 'object' || typeof raw.key !== 'string' || !raw.key) return null;
  const done = raw.done === true;
  if (raw.offer) {
    const offer = cleanOffer(raw.offer);
    return offer && withCount({ key: raw.key, done, offer }, raw.count);
  }
  const own = cleanText(raw.own);
  return own ? withCount({ key: raw.key, done, own, added: isDay(raw.added) ? raw.added : null }, raw.count) : null;
}

export function normaliseList(raw) {
  const keys = new Set();
  const out = [];
  for (const entry of Array.isArray(raw) ? raw : []) {
    const item = cleanItem(entry);
    if (!item || keys.has(item.key)) continue;
    keys.add(item.key);
    out.push(item);
  }
  return out;
}

export const loadList = (storage) => normaliseList(storage.read(KEY));

export function saveList(storage, items) {
  storage.write(KEY, items);
  return items;
}

export const hasOffer = (items, offerId) => items.some((item) => item.offer?.id === offerId);

export function addOffer(items, offer) {
  if (hasOffer(items, offer.id)) return items;
  return [...items, { key: `p:${offer.id}`, done: false, offer: structuredClone(offer) }];
}

export function addOwn(items, value, today) {
  const own = cleanText(value);
  if (!own) return items;
  const used = items.map((item) => Number(/^v:(\d+)$/.exec(item.key)?.[1] ?? 0));
  return [...items, { key: `v:${Math.max(0, ...used) + 1}`, done: false, own, added: today }];
}

export const setDone = (items, key, done) =>
  items.map((item) => (item.key === key ? { ...item, done } : item));

export const setPieces = (items, key, count) =>
  items.map((item) => (item.key === key ? withCount(item, Math.min(MOST_PIECES, Math.max(1, count))) : item));

/** What he still has to buy and what ends today or tomorrow. */
export const endingSoon = (items, today) => items.filter(({ done, offer }) =>
  !done && offer && offer.validFrom <= today && offer.validTo >= today && offer.validTo <= addDays(today, 1));

/** Removes items and returns what is needed to put them back in the same places. */
export function removeItems(items, keys) {
  const removed = [];
  items.forEach((item, index) => {
    if (keys.includes(item.key)) removed.push({ index, item });
  });
  return { items: items.filter((item) => !keys.includes(item.key)), removed };
}

export function restoreItems(items, removed) {
  const out = [...items];
  for (const { index, item } of removed) {
    if (!out.some((other) => other.key === item.key)) out.splice(Math.min(index, out.length), 0, item);
  }
  return out;
}

/** Groups in the fixed order of shops, own typed items last. */
export function groupByShop(items) {
  const groups = SHOP_IDS.map((shop) => ({ shop, items: items.filter((i) => i.offer?.shop === shop) }));
  groups.push({ shop: null, items: items.filter((item) => !item.offer) });
  return groups.filter((group) => group.items.length > 0);
}

/** What is left to buy, with the number of pieces. `left` says how many items have no usable price. */
export function listTotal(items, today) {
  const open = items.filter((item) => !item.done);
  const priced = open.filter(({ offer }) => offer && offer.validTo >= today);
  return { sum: priced.reduce((sum, item) => sum + item.offer.price * pieces(item), 0), priced: priced.length, left: open.length - priced.length };
}

/** Saving against the shops' own old prices, for all pieces of every item that is still valid. */
export const listSaving = (items, today) => items.reduce((sum, item) => {
  const { offer } = item;
  return sum + (offer?.originalPrice && offer.validTo >= today ? (offer.originalPrice - offer.price) * pieces(item) : 0);
}, 0);

/** What is left to buy as plain text for a message. A price is given only while the offer is valid. */
export function listText(items, today) {
  const parts = groupByShop(items.filter((item) => !item.done)).map(({ shop, items: rows }) => [
    `${shop ? shopName(shop) : 'Ďalej kúpiť'}:`,
    ...rows.map((item) => ({ ...item, times: pieces(item) > 1 ? `${pieces(item)}× ` : '' })).map(({ own, offer, times }) => (own ? `- ${times}${own}`
      : `- ${times}${[offer.name, offer.size].filter(Boolean).join(', ')}${offer.validTo >= today ? ` (${price(offer.price)})` : ''}`)),
  ].join('\n'));
  return parts.length > 0 ? ['Nákupný zoznam', ...parts].join('\n\n') : '';
}
