import test from 'node:test';
import assert from 'node:assert/strict';
import { conditions, foundText, history, itemsCount, offersCount, price, safeLink, unitPrice, validity }
  from '../../app/js/format.js';
import { offer, TODAY } from './helpers.mjs';

const plain = (text) => text.replaceAll('\u00a0', ' ');

test('prices the Slovak way', () => {
  assert.equal(price(1.05), '1,05\u00a0€');
  assert.equal(plain(price(4.2)), '4,20 €');
  assert.equal(plain(price(0.09)), '0,09 €');
  assert.equal(plain(price(12)), '12,00 €');
  assert.equal(plain(price(1.005)), '1,01 €');
  assert.equal(plain(unitPrice({ price: 4.2, per: 'kg' })), '4,20 € za kg');
  assert.equal(plain(unitPrice({ price: 0.79, per: 'l' })), '0,79 € za liter');
  assert.equal(plain(unitPrice({ price: 0.2, per: 'ks' })), '0,20 € za kus');
  assert.equal(unitPrice(null), null);
});

test('plural forms', () => {
  assert.deepEqual([0, 1, 2, 4, 5, 21, 22].map(offersCount).map(plain),
    ['0 ponúk', '1 ponuka', '2 ponuky', '4 ponuky', '5 ponúk', '21 ponúk', '22 ponúk']);
  assert.deepEqual([1, 3, 12].map(itemsCount).map(plain), ['1 položka', '3 položky', '12 položiek']);
  assert.deepEqual([1, 2, 5].map(foundText).map(plain),
    ['Nájdená 1 ponuka', 'Nájdené 2 ponuky', 'Nájdených 5 ponúk']);
});

test('validity in words', () => {
  const say = (validFrom, validTo) => plain(validity(offer({ validFrom, validTo }), TODAY));
  assert.equal(say('2026-12-20', '2026-12-24'), 'Platí už iba dnes');
  assert.equal(say('2026-12-20', '2026-12-25'), 'Platí do zajtra, do piatka 25. decembra');
  assert.equal(say('2026-12-24', '2026-12-30'), 'Platí do stredy 30. decembra');
  assert.equal(say('2026-12-28', '2027-01-03'), 'Platí od pondelka 28. decembra do nedele 3. januára');
  assert.equal(say('2026-12-10', '2026-12-20'), 'Už neplatí. Platilo do nedele 20. decembra');
});

test('conditions in words', () => {
  const card = offer({ shop: 'fresh', conditions: { card: true } });
  assert.deepEqual(conditions(card, [], 'Fresh').map((c) => [c.text, c.missing]),
    [['Potrebná karta, ktorú nemáte', true]]);
  assert.equal(conditions(card, ['lidl'], 'Fresh')[0].missing, true);
  assert.equal(conditions(card, ['fresh'], 'Fresh')[0].missing, false);
  assert.deepEqual(conditions(offer({ conditions: { coupon: true, minPieces: 2 } }), [], 'Lidl').map((c) => plain(c.text)),
    ['Potrebný kupón', 'Pri kúpe aspoň 2 kusov']);
  assert.deepEqual(conditions(offer(), [], 'Lidl'), []);
});

test('history only when it exists', () => {
  assert.equal(history(null), null);
  const lower = history({ direction: 'lower', previousPrice: 1.29, previousValidTo: '2026-12-06' });
  assert.equal(lower.title, 'Lacnejšie ako naposledy');
  assert.equal(plain(lower.detail), 'Naposledy 1,29 €, platilo do 6. decembra');
  assert.equal(history({ direction: 'higher', previousPrice: 1, previousValidTo: '2026-12-06' }).title,
    'Drahšie ako naposledy');
});

test('only safe leaflet addresses', () => {
  assert.equal(safeLink('https://kdejeakcia.sk/obchod/lidl').hostname, 'kdejeakcia.sk');
  for (const bad of ['http://kdejeakcia.sk', 'javascript:alert(1)', 'data:text/html,x', '//x.sk', 'https://a:b@x.sk', '', null, {}]) {
    assert.equal(safeLink(bad), null);
  }
});
