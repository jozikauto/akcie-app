import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { CATEGORIES, buildIndex, foodsMeant, namedCategory, namedFood, plain, search, similarNames } from '../../app/js/search.js';
import { offer, sample } from './helpers.mjs';

const ids = (query, index = sample().index) => search(index, query).map((o) => o.id);

test('accents and letter case do not matter', () => {
  assert.equal(plain('  Ľščťžýáíéúäôňďĺŕ ÓČ '), 'lsctzyaieuaondlr oc');
  assert.deepEqual(ids('CUKOR kryštáľový'), ['s035']);
  assert.deepEqual(ids('kava'), ['s037']);
  assert.deepEqual(ids('KÁVA'), ids('kava'));
});

test('finds by brand and by food name', () => {
  assert.deepEqual(ids('ukazka'), ['s001']);
  assert.ok(ids('kuracie prsia').includes('s025'), 'named "Kuracie prsné rezne"');
  assert.ok(ids('rozky').includes('s032'), 'named "Rožok štandard"');
});

test('one apple also finds apples', () => {
  assert.equal(ids('jablko').length, 5);
  assert.equal(ids('vajce').length, 2);
});

test('part of a word helps only when nothing starts with it', () => {
  const foods = new Map();
  const index = buildIndex([offer({ id: 'a', name: 'Syr' }), offer({ id: 'b', name: 'Plesnivec nesyrový' })], foods);
  assert.deepEqual(ids('syr', index), ['a']);
  assert.deepEqual(ids('snivec', index), ['b']);
});

test('typing the whole name of a food', () => {
  const { foods } = sample();
  assert.equal(namedFood(foods, ' MASLO ').id, 'maslo');
  assert.equal(namedFood(foods, 'jablko').id, 'jablka');
  assert.equal(namedFood(foods, 'kuracie prsia').id, 'kuracie-prsia');
  for (const query of ['mas', '', 'maslo 82']) assert.equal(namedFood(foods, query), null);
});

test('empty and strange queries', () => {
  for (const query of ['', '   ', '!!!', '.*', 'neexistuje']) assert.deepEqual(ids(query), []);
});

test('ordinary word forms find the same offers', () => {
  const names = ['Syr', 'Káva', 'Čaj', 'Ryža', 'Voda', 'Kura', 'Vajcia', 'Chlieb', 'Rožky', 'Minerálna voda', 'Paradajky', 'Banány', 'Mäso', 'Maslo'];
  const index = buildIndex(names.map((name) => offer({ id: name, name })), new Map());
  for (const [typed, found] of [['syry', 'Syr'], ['kávy', 'Káva'], ['kávu', 'Káva'], ['čaje', 'Čaj'], ['ryže', 'Ryža'], ['kure', 'Kura'],
    ['vajíčka', 'Vajcia'], ['chleba', 'Chlieb'], ['rohlík', 'Rožky'], ['minerálka', 'Minerálna voda'], ['paradajok', 'Paradajky'],
    ['banánov', 'Banány'], ['mäso', 'Mäso'], ['maslo', 'Maslo']]) assert.deepEqual(ids(typed, index), [found], typed);
});

test('general words: fruit means all fruit, and no fruit or vegetable is forgotten', () => {
  const real = JSON.parse(readFileSync(new URL('../../app/data/offers.json', import.meta.url), 'utf8'));
  const known = new Set(real.foods.map((food) => food.id));
  for (const { words, foods } of CATEGORIES) for (const id of foods) assert.ok(known.has(id), `${words[0]}: ${id}`);
  for (const query of ['ovocie', 'OVOCIE ', 'ovocia', 'ovoc', 'fruit']) assert.ok(namedCategory(query)?.includes('jablka'), query);
  assert.ok(!namedCategory('ovocie').includes('zemiaky'));
  assert.ok(namedCategory('zelenina').includes('mrkva') && namedCategory('ryby').includes('losos') && namedCategory('ryba'));
  for (const query of ['', 'jablko', 'maslo', 'ovocný jogurt']) assert.equal(namedCategory(query), null, query);
  const group = (id) => real.foods.filter((food) => food.group === id).map((food) => food.id).sort();
  assert.deepEqual([...namedCategory('ovocie a zelenina')].sort(), group('ovocie-zelenina'));
  assert.deepEqual([...namedCategory('pečivo')].sort(), group('pecivo'));
  assert.deepEqual([...namedCategory('nápoje')].sort(), group('napoje'));
});

test('cheese means every cheese, another food only itself', () => {
  for (const id of ['syr', 'bryndza', 'parenica', 'eidam']) assert.ok(foodsMeant({ id: 'syr' }).includes(id), id);
  assert.deepEqual(foodsMeant({ id: 'maslo' }), ['maslo']);
});

test('a mistyped word gets a suggestion, nonsense gets none', () => {
  const { foods } = JSON.parse(readFileSync(new URL('../../app/data/offers.json', import.meta.url), 'utf8'));
  for (const [typed, meant] of [['mliko', 'Mlieko'], ['jogurd', 'Jogurt'], ['zelenia', 'Zelenina'], ['ovoice', 'Ovocie'], ['chleib', 'Chlieb'],
    ['šmpiňóny', 'Šampiňóny'], ['parayajky', 'Paradajky']]) assert.ok(similarNames(foods, typed).includes(meant), typed);
  for (const typed of ['', 'xy', 'xyzxyz', 'televizor']) assert.deepEqual(similarNames(foods, typed), [], typed);
  assert.ok(similarNames(foods, 'mek').length <= 3);
});
