import test from 'node:test';
import assert from 'node:assert/strict';
import { cleanOffer } from '../../app/js/data.js';
import { tipOfDay } from '../../app/js/rank.js';
import { offerSentences } from '../../app/js/speech-text.js';
import { TODAY, offer } from './helpers.mjs';

const good = { full: 'data/pictures/a-1.webp', thumb: 'data/pictures/a-1-t.webp', w: 300, h: 200 };

test('only pictures from our own folder are used', () => {
  assert.deepEqual(cleanOffer(offer({ picture: good })).picture, good);
  for (const full of ['https://x.sk/a.webp', 'data/pictures/../a.webp', 'data/pictures/a.svg', '//x/a.webp', null]) {
    assert.equal(cleanOffer(offer({ picture: { ...good, full } })).picture, null);
  }
});

test('tip of the day: no conditions, a real old price, favourites first', () => {
  const settings = { shops: ['lidl', 'kaufland', 'billa', 'coop', 'fresh', 'tesco'], cards: [], foods: ['maslo'] };
  const plain = offer({ id: 'a', price: 1, originalPrice: 4, foods: ['chlieb'] });
  const liked = offer({ id: 'b', price: 1, originalPrice: 2, foods: ['maslo'] });
  const card = offer({ id: 'c', price: 1, originalPrice: 9, foods: ['maslo'], conditions: { card: true } });
  assert.equal(tipOfDay([plain, liked, card], settings, TODAY).id, 'b');
  assert.equal(tipOfDay([plain, card], settings, TODAY).id, 'a');
  assert.equal(tipOfDay([offer({ originalPrice: null })], settings, TODAY), null);
  assert.equal(tipOfDay([offer({ price: 1, originalPrice: 4, conditionsSure: false })], settings, TODAY), null);
});

test('hidden conditions are said aloud too', () => {
  const said = (change) => offerSentences(offer(change), { today: TODAY, cards: [], shopName: 'Kaufland' }).join(' ');
  assert.match(said({ shop: 'kaufland', conditions: { card: true } }), /nad dvadsať eur/);
  assert.doesNotMatch(said({ shop: 'kaufland' }), /dvadsať eur/);
  assert.match(said({ conditionsSure: false }), /Overte v letáku, či netreba kartu/);
  assert.doesNotMatch(said({}), /Overte/);
});
