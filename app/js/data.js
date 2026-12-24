// Checks the downloaded file (contract/FORMAT.md, version 1) and prepares it for the screens.
import { isDay } from './dates.js';
import { safeLink } from './format.js';
import { kindWords } from './kinds.js';
import { buildIndex } from './search.js';

export const SHOPS = [
  { id: 'lidl', name: 'Lidl' },
  { id: 'kaufland', name: 'Kaufland' },
  { id: 'billa', name: 'Billa' },
  { id: 'coop', name: 'COOP Jednota' },
  { id: 'fresh', name: 'Fresh' },
  { id: 'tesco', name: 'Tesco' },
  { id: 'milk-agro', name: 'Milk-Agro' },
];
export const SHOP_IDS = SHOPS.map((shop) => shop.id);
export const shopName = (id) => SHOPS.find((shop) => shop.id === id)?.name ?? '';

const text = (value) => (typeof value === 'string' && value.trim() ? value.trim() : null);
const money = (value) => (Number.isFinite(value) && value > 0 ? value : null);

function cleanUnit(unit) {
  if (!unit || !money(unit.price) || !['kg', 'l', 'ks'].includes(unit.per)) return null;
  return { price: unit.price, per: unit.per };
}

function cleanHistory(entry) {
  if (!entry || !['lower', 'higher', 'same'].includes(entry.direction)) return null;
  if (!money(entry.previousPrice) || !isDay(entry.previousValidTo)) return null;
  return {
    direction: entry.direction,
    previousPrice: entry.previousPrice,
    previousValidTo: entry.previousValidTo,
  };
}

const PICTURE = /^data\/pictures\/[A-Za-z0-9_-]{1,120}\.webp$/;

function cleanPicture(picture) {
  if (!picture || !PICTURE.test(picture.full) || !PICTURE.test(picture.thumb)) return null;
  const size = (value) => (Number.isInteger(value) && value > 0 && value <= 2000 ? value : null);
  return { full: picture.full, thumb: picture.thumb, w: size(picture.w), h: size(picture.h) };
}

/** Returns a safe copy of one offer, or null when something essential is missing. */
export function cleanOffer(raw) {
  if (!raw || !text(raw.id) || !text(raw.name) || !SHOP_IDS.includes(raw.shop)) return null;
  if (!money(raw.price) || !isDay(raw.validFrom) || !isDay(raw.validTo)) return null;
  // Unclear conditions could make a price look better than it is, so such an offer is left out.
  const c = raw.conditions;
  if (!c || typeof c.card !== 'boolean' || typeof c.coupon !== 'boolean') return null;
  const original = money(raw.originalPrice);
  return {
    id: raw.id,
    shop: raw.shop,
    name: text(raw.name),
    brand: text(raw.brand),
    size: text(raw.size),
    foods: Array.isArray(raw.foods) ? raw.foods.filter((id) => typeof id === 'string') : [],
    group: text(raw.group),
    price: raw.price,
    originalPrice: original && original > raw.price ? original : null,
    discountPct: Number.isInteger(raw.discountPct) && raw.discountPct > 0 ? raw.discountPct : null,
    unitPrice: cleanUnit(raw.unitPrice),
    validFrom: raw.validFrom,
    validTo: raw.validTo,
    conditions: {
      card: c.card,
      coupon: c.coupon,
      minPieces: Number.isInteger(c.minPieces) && c.minPieces >= 2 ? c.minPieces : null,
    },
    history: cleanHistory(raw.history),
    leafletUrl: safeLink(raw.leafletUrl)?.href ?? null,
    picture: cleanPicture(raw.picture),
    someStores: raw.someStores === true,
    conditionsSure: raw.conditionsSure === true,
    source: text(raw.source),
    about: text(raw.about),
  };
}

const named = (list) => (Array.isArray(list) ? list : [])
  .filter((entry) => entry && text(entry.id) && text(entry.name));

export function parseData(raw) {
  if (!raw || raw.schemaVersion !== 1 || !Array.isArray(raw.offers)) {
    throw new Error('unsupported data');
  }
  const offers = [];
  const offerById = new Map();
  for (const entry of raw.offers) {
    const offer = cleanOffer(entry);
    if (!offer || offerById.has(offer.id)) continue;
    offers.push(offer);
    offerById.set(offer.id, offer);
  }
  const groups = named(raw.groups).map(({ id, name }) => ({ id, name }));
  const foods = named(raw.foods).map(({ id, name, group }) => ({ id, name, group }));
  const foodById = new Map(foods.map((food) => [food.id, food]));
  return {
    sample: raw.sample === true,
    lastUpdate: text(raw.lastUpdate),
    sources: (Array.isArray(raw.sources) ? raw.sources : [raw.source])
      .filter((entry) => text(entry?.name))
      .map((entry) => ({ name: text(entry.name), url: safeLink(entry.url)?.href ?? null })),
    groups,
    foods,
    offers,
    offerById,
    foodById,
    index: buildIndex(offers, foodById, kindWords),
  };
}
