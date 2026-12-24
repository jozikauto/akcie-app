import test from 'node:test';
import assert from 'node:assert/strict';
import { SHOP_IDS } from '../../app/js/data.js';
import { changeSettings, loadSettings, normalise } from '../../app/js/settings.js';
import { createStorage } from '../../app/js/storage.js';
import { addOwn, loadList, saveList } from '../../app/js/list.js';
import { TODAY, fakeStorage } from './helpers.mjs';

test('settings survive saving and use only keys starting with "akcie."', () => {
  const real = fakeStorage();
  changeSettings(createStorage(() => real), { name: '  Ján  ', shops: ['billa', 'lidl'], cards: ['billa'], foods: ['maslo'], textSize: 'vacsie', done: true });
  assert.deepEqual(loadSettings(createStorage(() => real)),
    { done: true, name: 'Ján', shops: ['lidl', 'billa'], cards: ['billa'], foods: ['maslo'], textSize: 'vacsie' });
  assert.ok([...real.map.keys()].every((key) => key.startsWith('akcie.')));
});

test('damaged settings become usable ones', () => {
  const clean = normalise(null);
  assert.deepEqual(clean, { done: false, name: '', shops: SHOP_IDS, cards: [], foods: [], textSize: 'velke' });
  for (const raw of ['{', 'null', '5', '"x"', '[]', '']) {
    assert.deepEqual(loadSettings(createStorage(() => fakeStorage({ 'akcie.nastavenia': raw }))), clean);
  }
  assert.deepEqual(
    normalise({ done: 'yes', name: 7, shops: ['neznamy'], cards: 'fresh', foods: [1, '<b>', 'maslo', 'maslo'], textSize: 'x' }),
    { ...clean, foods: ['maslo'] },
  );
  assert.equal(normalise({ name: 'x'.repeat(200) }).name.length, 40);
});

test('full storage: works until closed and says so', () => {
  const real = fakeStorage();
  const storage = createStorage(() => real);
  saveList(storage, addOwn([], 'mlieko', TODAY));
  real.full = true;
  saveList(storage, addOwn(loadList(storage), 'chlieb', TODAY));
  assert.equal(storage.failed, true);
  assert.equal(loadList(storage).length, 2);
  real.full = false;
  saveList(storage, loadList(storage));
  assert.equal(storage.failed, false);
  assert.equal(loadList(createStorage(() => real)).length, 2);
});

test('forbidden or missing storage', () => {
  for (const get of [() => { throw new Error('SecurityError'); }, () => null]) {
    const storage = createStorage(get);
    assert.equal(loadSettings(storage).name, '');
    assert.equal(storage.readable, false);
    changeSettings(storage, { name: 'Eva' });
    assert.equal(loadSettings(storage).name, 'Eva');
    assert.equal(storage.failed, true);
    storage.clear();
    assert.equal(loadSettings(storage).name, '');
  }
});

test('erasing removes all own keys and nothing else', () => {
  const real = fakeStorage({ 'akcie.nastavenia': '{}', 'akcie.zoznam': '[]', 'akcie.stare': '1', ine: '1' });
  createStorage(() => real).clear();
  assert.deepEqual([...real.map.keys()], ['ine']);
});
