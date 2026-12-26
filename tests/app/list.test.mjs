import test from 'node:test';
import assert from 'node:assert/strict';
import { addOffer, addOwn, endingSoon, groupByShop, hasOffer, listSaving, listText, listTotal, MOST_PIECES, loadList, normaliseList, removeItems, restoreItems, saveList, setDone, setPieces }
  from '../../app/js/list.js';
import { createStorage } from '../../app/js/storage.js';
import { TODAY, fakeStorage, offer, sample } from './helpers.mjs';

const keys = (items) => items.map((item) => item.key);

test('an item keeps its own name, price and date', () => {
  const source = offer({ id: 'x', price: 1.05 });
  const items = addOffer([], source);
  source.price = 9;
  source.conditions.card = true;
  assert.equal(items[0].offer.price, 1.05);
  assert.equal(items[0].offer.conditions.card, false);
  assert.equal(items[0].offer.validTo, '2026-12-31');
  assert.ok(hasOffer(items, 'x'));
  assert.equal(addOffer(items, source).length, 1, 'never twice');
});

test('own items', () => {
  let items = addOwn([], '  prací   prášok ', TODAY);
  items = addOwn(items, '   ', TODAY);
  items = addOwn(items, 'prací prášok', TODAY);
  assert.deepEqual(items.map((i) => [i.key, i.own]), [['v:1', 'prací prášok'], ['v:2', 'prací prášok']]);
  items = addOwn(removeItems(items, ['v:1']).items, 'soľ', TODAY);
  assert.deepEqual(keys(items), ['v:2', 'v:3']);
});

test('ticking and undo put everything back in place', () => {
  const { offers } = sample();
  let items = offers.slice(0, 5).reduce(addOffer, []);
  items = setDone(items, 'p:s002', true);
  const one = removeItems(items, ['p:s003']);
  assert.equal(one.items.length, 4);
  assert.deepEqual(restoreItems(one.items, one.removed), items);
  const more = removeItems(items, ['p:s001', 'p:s002', 'p:s005']);
  assert.deepEqual(keys(more.items), ['p:s003', 'p:s004']);
  assert.deepEqual(restoreItems(more.items, more.removed), items);
  // Added meanwhile: nothing is lost or doubled.
  const meanwhile = addOffer(more.items, offers[0]);
  assert.equal(restoreItems(meanwhile, more.removed).length, 5);
});

test('groups in the fixed order, own items last', () => {
  let items = addOwn([], 'soľ', TODAY);
  for (const shop of ['fresh', 'lidl', 'fresh']) items = addOffer(items, offer({ shop }));
  assert.deepEqual(groupByShop(items).map((g) => [g.shop, g.items.length]), [['lidl', 1], ['fresh', 2], [null, 1]]);
});

test('damaged list keeps what is still readable', () => {
  const good = { key: 'p:a', done: true, offer: offer({ id: 'a' }) };
  const raw = [null, 5, {}, { key: 'x' }, { key: 'y', own: 7 }, { key: 'p:b', offer: { id: 'b' } }, good, good,
    { key: 'v:1', own: 'soľ', added: 'zle' }];
  assert.deepEqual(normaliseList(raw), [good, { key: 'v:1', done: false, own: 'soľ', added: null }]);
  const real = fakeStorage({ 'akcie.zoznam': '{"a":' });
  const storage = createStorage(() => real);
  assert.deepEqual(loadList(storage), []);
  saveList(storage, [good]);
  assert.deepEqual(loadList(storage), [good]);
});

test('saving counts only valid offers with an old price', () => {
  const items = [
    ...addOffer([], offer({ id: 'a', price: 1, originalPrice: 1.5, validTo: TODAY })),
    ...addOffer([], offer({ id: 'b', price: 1, originalPrice: 3, validTo: '2000-01-01' })),
    ...addOffer([], offer({ id: 'c', price: 1, originalPrice: null })),
    ...addOwn([], 'soľ', TODAY),
  ];
  assert.equal(listSaving(items, TODAY), 0.5);
});

test('list as a message: only what is left, by shop, no price of an ended offer', () => {
  let items = addOffer([], offer({ id: 'a', name: 'Maslo', price: 1.05 }));
  items = addOffer(items, offer({ id: 'b', name: 'Syr', size: null, shop: 'billa', validTo: '2026-12-23' }));
  items = addOffer(items, offer({ id: 'c', name: 'Chlieb' }));
  items = setDone(addOwn(items, 'noviny', TODAY), 'p:c', true);
  assert.equal(listText(items, TODAY).replaceAll('\u00a0', ' '),
    'Nákupný zoznam\n\nLidl:\n- Maslo, 250 g (1,05 €)\n\nBilla:\n- Syr\n\nĎalej kúpiť:\n- noviny');
  assert.equal(listText([], TODAY), '');
});

test('number of pieces: total, saving, message, saved and read again', () => {
  let items = addOffer([], offer({ id: 'a', name: 'Maslo', price: 1.05, originalPrice: 1.55 }));
  items = addOwn(items, 'noviny', TODAY);
  const once = items;
  items = setPieces(setPieces(items, 'p:a', 3), 'v:1', 2);
  assert.equal(listTotal(items, TODAY).sum.toFixed(2), '3.15');
  assert.equal(listSaving(items, TODAY).toFixed(2), '1.50');
  assert.match(listText(items, TODAY), /- 3× Maslo[\s\S]*- 2× noviny/);
  assert.deepEqual(normaliseList(JSON.parse(JSON.stringify(items))), items);
  assert.deepEqual(setPieces(setPieces(items, 'p:a', 1), 'v:1', 0), once);
  assert.equal(setPieces(items, 'p:a', 99)[0].count, MOST_PIECES);
  for (const count of [-1, 0, 1, 1.5, '3', 21]) assert.ok(!('count' in normaliseList([{ ...once[0], count }])[0]), String(count));
});

test('what ends today or tomorrow: not bought, not expired, not future', () => {
  let items = [['a', TODAY], ['b', '2026-12-25'], ['c', '2026-12-26'], ['d', '2026-12-23'], ['e', TODAY]]
    .reduce((list, [id, validTo]) => addOffer(list, offer({ id, validTo })), addOwn([], 'soľ', TODAY));
  items = setDone(items, 'p:e', true);
  assert.deepEqual(keys(endingSoon(items, TODAY)), ['p:a', 'p:b']);
});
