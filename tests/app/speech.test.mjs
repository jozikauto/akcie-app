import test from 'node:test';
import assert from 'node:assert/strict';
import { amountWords, dayWords, numberWords, offerSentences, pickVoice, priceWords } from '../../app/js/speech-text.js';
import { TODAY, offer } from './helpers.mjs';

test('prices are spoken naturally', () => {
  const cases = {
    1.05: 'jedno euro a päť centov', 1: 'jedno euro', 2: 'dve eurá', 2.02: 'dve eurá a dva centy',
    4.01: 'štyri eurá a jeden cent', 5: 'päť eur', 0.09: 'deväť centov', 0.89: 'osemdesiatdeväť centov',
    12.5: 'dvanásť eur a päťdesiat centov', 22.22: 'dvadsaťdva eur a dvadsaťdva centov', 119: 'stodevätnásť eur',
    0.29: 'dvadsaťdeväť centov', 1.15: 'jedno euro a pätnásť centov',
  };
  for (const [value, words] of Object.entries(cases)) assert.equal(priceWords(Number(value)), words);
  assert.equal(numberWords(250), 'dvestopäťdesiat');
  assert.equal(numberWords(500), 'päťsto');
});

test('amounts and days', () => {
  assert.equal(amountWords('250 g'), 'dvestopäťdesiat gramov');
  assert.equal(amountWords('1 kg'), 'jeden kilogram');
  assert.equal(amountWords('6 × 1,5 l'), 'šesť krát 1,5 litra');
  assert.equal(amountWords('180 – 200 g'), 'stoosemdesiat až dvesto gramov');
  assert.equal(amountWords('10 ks'), 'desať kusov');
  assert.equal(amountWords('Maslo 82 %'), 'Maslo osemdesiatdva percent');
  assert.equal(amountWords('Mlieko 1,5 %'), 'Mlieko 1,5 percenta');
  assert.equal(amountWords('Múka T650 2 lyžice'), 'Múka T650 2 lyžice');
  assert.equal(dayWords('2026-12-24'), 'štvrtka dvadsiateho štvrtého decembra');
  assert.equal(dayWords('2026-12-20'), 'nedele dvadsiateho decembra');
  assert.equal(dayWords('2026-12-30'), 'stredy tridsiateho decembra');
  assert.equal(dayWords('2026-12-31'), 'štvrtka tridsiateho prvého decembra');
});

test('the whole offer', () => {
  const said = offerSentences(offer({
    shop: 'coop', price: 1.35, unitPrice: { price: 5.4, per: 'kg' },
    conditions: { card: true, minPieces: 2 },
    history: { direction: 'higher', previousPrice: 1.19, previousValidTo: '2026-12-06' },
  }), { today: TODAY, cards: [], shopName: 'COOP Jednota' });
  assert.deepEqual(said, [
    'Maslo, dvestopäťdesiat gramov.',
    'Obchod COOP Jednota.',
    'Cena jedno euro a tridsaťpäť centov.',
    'Cena za kilogram: päť eur a štyridsať centov.',
    'Platí do štvrtka tridsiateho prvého decembra.',
    'Potrebná karta, ktorú nemáte.',
    'Pri kúpe aspoň dvoch kusov.',
    'Drahšie ako naposledy. Naposledy to bolo jedno euro a devätnásť centov.',
    'Cena sa môže v rôznych regiónoch líšiť.',
  ]);
});

test('only a Slovak voice, the one in the phone first', () => {
  const voice = (lang, localService) => ({ lang, localService });
  assert.equal(pickVoice([]), null);
  assert.equal(pickVoice([voice('cs-CZ', true), voice('en-US', true)]), null);
  const local = voice('sk_SK', true);
  assert.equal(pickVoice([voice('sk-SK', false), local]), local);
  assert.equal(pickVoice([voice('sk-SK', false)]).lang, 'sk-SK');
});
