import test from 'node:test';
import assert from 'node:assert/strict';
import { inPeriod, bestFavourites, bestForFood, bestToday, rankByUnit, shopsWithout } from '../../app/js/rank.js';
import { TODAY, offer, sample, settings } from './helpers.mjs';

const ids = (offers) => offers.map((o) => o.id);

test('kilograms, litres, pieces and unknown are never mixed', () => {
  const ranked = rankByUnit(sample().offers, settings(), TODAY);
  for (const unit of ['kg', 'l', 'ks']) {
    assert.ok(ranked[unit].length > 0);
    assert.ok(ranked[unit].every((o) => o.unitPrice.per === unit));
  }
  assert.deepEqual(ids(ranked.none), ['s006']);
  assert.deepEqual(ids(ranked.future), ['s007']);
  assert.ok(!Object.values(ranked).flat().some((o) => o.id === 's008'), 'expired offers are gone');
});

test('butter: by price per kilogram, unusable card offer last although cheapest', () => {
  const butter = sample().offers.filter((o) => o.foods.includes('maslo'));
  assert.deepEqual(ids(rankByUnit(butter, settings(), TODAY).kg), ['s001', 's002', 's004', 's003', 's005']);
  assert.deepEqual(ids(rankByUnit(butter, settings({ cards: ['fresh'] }), TODAY).kg),
    ['s005', 's001', 's002', 's004', 's003']);
  // The card of another shop does not help.
  assert.equal(ids(rankByUnit(butter, settings({ cards: ['lidl'] }), TODAY).kg).at(-1), 's005');
});

test('offer ending yesterday, today and starting tomorrow', () => {
  const offers = [
    offer({ id: 'old', validTo: '2026-12-23' }),
    offer({ id: 'last', validTo: '2026-12-24' }),
    offer({ id: 'next', validFrom: '2026-12-25' }),
  ];
  const ranked = rankByUnit(offers, settings(), TODAY);
  assert.deepEqual([ids(ranked.kg), ids(ranked.future)], [['last'], ['next']]);
  assert.deepEqual(ids(rankByUnit(offers, settings(), '2026-12-25').kg), ['next']);
});

test('best offer of a food respects shop, card and date', () => {
  const { offers } = sample();
  assert.equal(bestForFood('maslo', offers, settings(), TODAY).id, 's001');
  assert.equal(bestForFood('maslo', offers, settings({ shops: ['billa', 'coop'] }), TODAY).id, 's004');
  assert.equal(bestForFood('maslo', offers, settings({ cards: ['fresh'] }), TODAY).id, 's005');
  assert.equal(bestForFood('maslo', offers, settings({ shops: ['fresh'] }), TODAY), null);
  assert.equal(bestForFood('nothing', offers, settings(), TODAY), null);
});

test('one food in different units compares only the most common unit', () => {
  const offers = [
    offer({ id: 'a', unitPrice: { price: 0.1, per: 'ks' } }),
    offer({ id: 'b', unitPrice: { price: 3, per: 'kg' } }),
    offer({ id: 'c', unitPrice: { price: 2, per: 'kg' } }),
    offer({ id: 'd', unitPrice: null, price: 0.01 }),
  ];
  assert.equal(bestForFood('maslo', offers, settings(), TODAY).id, 'c');
});

test('favourites keep their order and name foods without an offer', () => {
  const result = bestFavourites(sample().offers, settings({ foods: ['jablka', 'maslo', 'nic'] }), TODAY);
  assert.deepEqual([ids(result.rows), result.without], [['s009', 's001'], ['nic']]);
});

test('best today: by discount, one per food, conditions last, never an unusable card', () => {
  const offers = [
    offer({ id: 'small', foods: ['a'], price: 9, originalPrice: 10 }),
    offer({ id: 'big', foods: ['b'], price: 5, originalPrice: 10 }),
    offer({ id: 'same-food', foods: ['b'], price: 6, originalPrice: 10 }),
    offer({ id: 'coupon', foods: ['c'], price: 1, originalPrice: 10, conditions: { coupon: true } }),
    offer({ id: 'card', foods: ['d'], price: 1, originalPrice: 10, conditions: { card: true } }),
    offer({ id: 'none', foods: ['e'] }),
  ];
  assert.deepEqual(ids(bestToday(offers, settings(), TODAY)), ['big', 'small', 'coupon']);
});

test('this week: Monday to Sunday', () => {
  const at = (validFrom, validTo) => offer({ validFrom, validTo });
  // 24 December 2026 is a Thursday, its week is 21 to 27 December
  const see = (o) => ['vsetky', undefined, 'nove', 'nedela'].map((period) => inPeriod(o, period, '2026-12-24'));
  assert.deepEqual(see(at('2026-12-17', '2026-12-24')), [true, true, false, false]);
  assert.deepEqual(see(at('2026-12-21', '2026-12-26')), [true, true, true, false]);
  assert.deepEqual(see(at('2026-12-17', '2026-12-27')), [true, true, false, true]);
  assert.deepEqual(see(at('2026-12-28', '2027-01-03')), [true, true, false, false]);
  assert.ok(inPeriod(at('2026-12-21', '2026-12-27'), 'nove', '2026-12-27') && inPeriod(at('2026-12-21', '2026-12-27'), 'nedela', '2026-12-21'));
});

test('shops without offers: expired ones do not count, future ones do', () => {
  const offers = [
    offer({ shop: 'lidl' }),
    offer({ shop: 'kaufland', validTo: '2026-12-23' }),
    offer({ shop: 'billa', validFrom: '2026-12-28' }),
    offer({ shop: 'coop', validTo: TODAY }),
  ];
  assert.deepEqual(shopsWithout(offers, ['lidl', 'kaufland', 'billa', 'coop', 'tesco'], TODAY), ['kaufland', 'tesco']);
  assert.deepEqual(shopsWithout(offers, [], TODAY), []);
});

test('ending today or tomorrow, but not expired, later or future', () => {
  const ends = (validTo, validFrom = '2026-12-20') => inPeriod(offer({ validFrom, validTo }), 'konci', TODAY);
  assert.deepEqual([ends('2026-12-23'), ends(TODAY), ends('2026-12-25'), ends('2026-12-26'), ends('2026-12-25', '2026-12-25')],
    [false, true, true, false, false]);
});
