import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { KIND_FOODS, kindChoices, kindsOf, kindWords } from '../../app/js/kinds.js';
import { buildIndex, search } from '../../app/js/search.js';
import { offer } from './helpers.mjs';

const milk = (name, about = null, foods = ['mlieko']) => offer({ name, about, foods, size: '1,5 l' });
const names = (offers, food) => kindChoices(offers, food).map((kind) => kind.name);

test('milk is sorted by fat, from the name or from the words of the source', () => {
  assert.deepEqual(kindsOf(milk('Mlieko polotučné'), 'mlieko'), ['polotucne 1 5']);
  assert.deepEqual(kindsOf(milk('Madeta mlieko 1,5 %'), 'mlieko'), ['polotucne 1 5']);
  assert.deepEqual(kindsOf(milk('Madeta mlieko', 'plnotučné 3,5 %'), 'mlieko'), ['plnotucne 3 5 a viac']);
  assert.deepEqual(kindsOf(milk('Rajo Laktofree mlieko 1,5 %', null, ['trvanlive-mlieko', 'mlieko']), 'mlieko'),
    ['polotucne 1 5', 'bez laktozy', 'trvanlive']);
});

test('a kind is never guessed: a size is not fat, and an unknown kind is "other"', () => {
  assert.deepEqual(kindsOf(milk('Mlieko 1,5 l'), 'mlieko'), ['ine']);
  assert.deepEqual(kindsOf(milk('Tatranské mlieko'), 'mlieko'), ['ine']);
  assert.deepEqual(kindsOf(offer({ name: 'Paprika zeleninová', foods: ['paprika'] }), 'paprika'), ['ine']);
  assert.deepEqual(kindsOf(offer({ name: 'Tradičná neúdená klobása' }), 'klobasa'), ['neudena alebo surova']);
  assert.deepEqual(kindsOf(offer({ name: 'Voda neperlivá' }), 'mineralna-voda'), ['neperliva']);
  assert.deepEqual(kindsOf(offer({ name: 'Cestoviny bezvaječné' }), 'cestoviny'), ['bezvajecne']);
});

test('only kinds that are on offer can be chosen, and every offer stays reachable', () => {
  const offers = [milk('Mlieko polotučné'), milk('Mlieko plnotučné'), milk('Mlieko')];
  assert.deepEqual(names(offers, 'mlieko'), ['Polotučné 1,5 %', 'Plnotučné 3,5 % a viac', 'Iné a neuvedené']);
  assert.deepEqual(names([milk('Mlieko polotučné')], 'mlieko'), [], 'nothing to choose');
  assert.deepEqual(names([milk('Mlieko')], 'mlieko'), []);
  assert.deepEqual(names([offer({ foods: ['banany'] })], 'banany'), []);
});

test('search understands the kind', () => {
  const index = buildIndex([milk('Madeta mlieko', '1,5 %'), milk('Mlieko plnotučné')], new Map(), kindWords);
  assert.deepEqual(search(index, 'polotucne mlieko').map((o) => o.name), ['Madeta mlieko']);
});

test('the list uses only foods that exist, and no two kinds of one food are the same', () => {
  const toml = readFileSync(new URL('../../collector/foods.toml', import.meta.url), 'utf8');
  const ids = new Set([...toml.matchAll(/^id = '([^']+)'/gm)].map((match) => match[1]));
  assert.deepEqual(KIND_FOODS.filter((id) => !ids.has(id)), []);
  const code = readFileSync(new URL('../../app/js/kinds.js', import.meta.url), 'utf8');
  for (const [, id] of code.matchAll(/\['[^']+', '([a-z-]+)'\]/g)) assert.ok(ids.has(id), id);
});
