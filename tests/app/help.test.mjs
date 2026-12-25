import test from 'node:test';
import assert from 'node:assert/strict';
import { dishesToday, DISH_FOODS } from '../../app/js/dishes.js';
import { listTotal } from '../../app/js/list.js';
import { QUESTIONS, QUESTION_GROUPS } from '../../app/js/questions.js';
import { whereToGo } from '../../app/js/rank.js';
import { link, parseRoute } from '../../app/js/router.js';
import { closedText, comingDays, nextOpen, shopDay } from '../../app/js/shop-days.js';
import { TODAY, offer, sample, settings } from './helpers.mjs';

test('50 questions, each once, in a known group, with an answer and a working button', () => {
  assert.equal(QUESTIONS.length, 50);
  assert.equal(new Set(QUESTIONS.map((q) => q.id)).size, 50);
  const data = sample();
  for (const q of QUESTIONS) {
    assert.ok(QUESTION_GROUPS.some((group) => group.id === q.group), q.id);
    assert.ok(q.title.endsWith('?') && q.text.length > 0 && q.text.every((t) => /[.:!?“]$/.test(t)), q.id);
    if (!q.go) continue;
    const route = parseRoute(link(q.go[2], q.go[3]));
    assert.notEqual(route.page, 'nenajdene', q.id);
    if (route.page === 'kategoria') assert.ok(data.groups.some((group) => group.id === route.id), q.id);
  }
  assert.deepEqual(parseRoute('#/otazky'), { page: 'otazky' });
  assert.deepEqual(parseRoute('#/otazky/ceny'), { page: 'otazky', id: 'ceny' });
  assert.deepEqual(parseRoute('#/kam/x'), { page: 'nenajdene' });
});

test('closed days: today, tomorrow, the next open day, nothing guessed after the checked years', () => {
  assert.equal(shopDay('2026-12-25'), 'closed');
  assert.equal(nextOpen('2026-12-25'), '2026-12-27');
  assert.match(closedText('2026-12-25').detail, /nedele 27\.\s?decembra/);
  assert.match(closedText('2026-12-24').title, /do 12:00/);
  assert.match(closedText('2026-12-31').title, /^Zajtra/);
  assert.match(closedText('2026-12-23').title, /^Zajtra.*12:00/);
  assert.equal(closedText('2027-01-06'), null);
  assert.deepEqual(comingDays('2028-01-01'), []);
});

test('where to go: cheapest per food, one shop for most foods, never with a missing card', () => {
  const lidl = offer({ shop: 'lidl', unitPrice: { price: 4, per: 'kg' } });
  const billa = offer({ shop: 'billa', unitPrice: { price: 5, per: 'kg' } });
  const bread = offer({ shop: 'billa', foods: ['chlieb'] });
  const card = offer({ shop: 'tesco', unitPrice: { price: 1, per: 'kg' }, conditions: { card: true } });
  const out = whereToGo([lidl, billa, bread, card], settings({ foods: ['maslo', 'chlieb', 'med'] }), TODAY);
  assert.deepEqual(out.groups.map((g) => [g.shop, g.rows.map((o) => o.id)]).sort(), [['billa', [bread.id]], ['lidl', [lidl.id]]]);
  assert.deepEqual(out.single, { shop: 'billa', count: 2 });
  assert.deepEqual(out.without, ['med']);
  assert.equal(whereToGo([], settings({ foods: ['maslo'] }), TODAY).single, null);
});

test('list total: only what is left to buy and still valid', () => {
  const item = (key, o, done = false) => ({ key, done, offer: o });
  const items = [item('a', offer({ price: 1.5 })), item('b', offer({ price: 2 }), true),
    item('c', offer({ price: 9, validTo: '2026-12-23' })), { key: 'v:1', done: false, own: 'noviny' }];
  assert.deepEqual(listTotal(items, TODAY), { sum: 1.5, priced: 1, left: 2 });
});

test('dishes: only with all ingredients on offer', () => {
  const all = DISH_FOODS.map((food) => offer({ foods: [food] }));
  assert.equal(dishesToday(all, settings(), TODAY).length, 3);
  const noPotatoes = dishesToday(all.filter((o) => !o.foods.includes('zemiaky')), settings(), TODAY, 99);
  assert.ok(noPotatoes.length > 0 && noPotatoes.every((dish) => dish.parts.every((part) => part.food !== 'zemiaky')));
  assert.deepEqual(dishesToday([], settings(), TODAY), []);
});
