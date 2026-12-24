// Personal settings: always complete and valid, whatever the storage contained.
import { SHOP_IDS } from './data.js';

export const NAME_LENGTH = 40;
export const TEXT_SIZES = [
  { id: 'velke', name: 'Veľké' },
  { id: 'vacsie', name: 'Väčšie' },
  { id: 'najvacsie', name: 'Najväčšie' },
];
const KEY = 'nastavenia';
const FOOD_ID = /^[a-z0-9][a-z0-9_-]{0,79}$/i;

const list = (value) => (Array.isArray(value) ? value : []);
const cleanName = (value) =>
  (typeof value === 'string' ? value.replace(/\s+/g, ' ').trim().slice(0, NAME_LENGTH) : '');

export function normalise(raw) {
  const source = raw && typeof raw === 'object' ? raw : {};
  const shops = SHOP_IDS.filter((id) => list(source.shops).includes(id));
  return {
    done: source.done === true,
    name: cleanName(source.name),
    shops: shops.length > 0 ? shops : [...SHOP_IDS],
    cards: SHOP_IDS.filter((id) => list(source.cards).includes(id)),
    foods: [...new Set(list(source.foods).filter((id) => typeof id === 'string' && FOOD_ID.test(id)))],
    textSize: TEXT_SIZES.some((size) => size.id === source.textSize) ? source.textSize : 'velke',
  };
}

export const loadSettings = (storage) => normalise(storage.read(KEY));

export function changeSettings(storage, change) {
  const next = normalise({ ...loadSettings(storage), ...change });
  storage.write(KEY, next);
  return next;
}

export const toggled = (values, id, on) =>
  (on ? [...values.filter((value) => value !== id), id] : values.filter((value) => value !== id));
