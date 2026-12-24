import { readFileSync } from 'node:fs';
import { parseData } from '../../app/js/data.js';
import { normalise } from '../../app/js/settings.js';

export const sampleRaw = () =>
  JSON.parse(readFileSync(new URL('../../contract/sample-offers.json', import.meta.url), 'utf8'));
export const sample = () => parseData(sampleRaw());
export const settings = (change = {}) => normalise({ done: true, ...change });
export const TODAY = '2026-12-24';

let number = 0;
export function offer(change = {}) {
  number += 1;
  const { conditions, ...rest } = change;
  return {
    id: `t${number}`, shop: 'lidl', name: 'Maslo', brand: null, size: '250 g', foods: ['maslo'],
    group: 'mliecne-vajcia', price: 1, originalPrice: null, discountPct: null,
    unitPrice: { price: 4, per: 'kg' }, validFrom: '2026-12-20', validTo: '2026-12-31',
    history: null, leafletUrl: null, picture: null, someStores: false, conditionsSure: true, source: null, about: null, ...rest,
    conditions: { card: false, coupon: false, minPieces: null, ...conditions },
  };
}

/** Like localStorage, with switches for what can go wrong. */
export function fakeStorage(start = {}) {
  const map = new Map(Object.entries(start));
  return {
    full: false,
    map,
    get length() { return map.size; },
    key: (i) => [...map.keys()][i] ?? null,
    getItem: (key) => map.get(key) ?? null,
    setItem(key, value) {
      if (this.full) throw new Error('QuotaExceededError');
      map.set(key, String(value));
    },
    removeItem: (key) => map.delete(key),
  };
}
