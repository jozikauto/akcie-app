import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseData } from '../../app/js/data.js';
import { link, parseRoute } from '../../app/js/router.js';
import { current, fileList, updated } from './update-sw.mjs';
import { sampleRaw } from './helpers.mjs';

const read = (path) => readFileSync(new URL(`../../app/${path}`, import.meta.url), 'utf8');

test('the offline list matches the files (else run: node tests/app/update-sw.mjs)', () => {
  assert.ok(current() === updated(), 'app/ was changed: run  node tests/app/update-sw.mjs');
  assert.ok(fileList().includes('index.html') && !fileList().some((path) => path.startsWith('data/')));
});

test('strict page: no inline code, only relative addresses', () => {
  const html = read('index.html');
  assert.match(html, /default-src 'none'; script-src 'self'/);
  assert.doesNotMatch(html, /unsafe|<style|style=|\son\w+=|<script(?![^>]*\ssrc=)/);
  for (const [, url] of html.matchAll(/(?:href|src)="([^"]+)"/g)) assert.doesNotMatch(url, /^(\/|https?:)/);
  const manifest = JSON.parse(read('manifest.webmanifest'));
  for (const url of [manifest.start_url, manifest.scope, ...manifest.icons.map((i) => i.src)]) assert.doesNotMatch(url, /^(\/|https?:)/);
  for (const path of fileList().filter((name) => name.endsWith('.js'))) {
    assert.doesNotMatch(read(path), /innerHTML|insertAdjacentHTML|document\.write|\beval\(/, path);
  }
});

test('data: unusable offers are left out, unknown versions refused', () => {
  const raw = sampleRaw();
  const count = raw.offers.length;
  raw.offers.push({ ...raw.offers[0] }, { ...raw.offers[0], id: 'n1', price: '1' }, { ...raw.offers[0], id: 'n2', validTo: 'soon' },
    { ...raw.offers[0], id: 'n3', shop: 'neznamy' }, { ...raw.offers[0], id: 'n4', conditions: null }, null);
  assert.equal(parseData(raw).offers.length, count);
  raw.offers[0].leafletUrl = 'javascript:alert(1)';
  raw.offers[0].unitPrice = { price: 3, per: 'm' };
  assert.equal(parseData(raw).offers[0].leafletUrl, null);
  assert.equal(parseData(raw).offers[0].unitPrice, null);
  for (const bad of [null, {}, { ...raw, schemaVersion: 2 }, { ...raw, offers: {} }]) assert.throws(() => parseData(bad));
});

test('addresses', () => {
  assert.deepEqual(parseRoute(''), { page: 'domov' });
  assert.deepEqual(parseRoute('#/'), { page: 'domov' });
  assert.deepEqual(parseRoute(link('ponuka', 'a/b č')), { page: 'ponuka', id: 'a/b č' });
  assert.deepEqual(parseRoute(link('uvod', 3)), { page: 'uvod', step: 3 });
  assert.deepEqual(parseRoute(link('zmena')), { page: 'zmena' });
  for (const bad of ['#/uvod/9', '#/x', '#/ponuka', '#/ponuka/%', '#/zoznam/1', '#/a/b/c', '#/constructor']) {
    assert.deepEqual(parseRoute(bad), { page: 'nenajdene' });
  }
});

test('a new version does not wait until every tab is closed, and takes over only when it is stored whole', () => {
  const worker = readFileSync(new URL('../../app/sw.js', import.meta.url), 'utf8');
  const install = worker.slice(worker.indexOf("addEventListener('install'"), worker.indexOf("addEventListener('activate'"));
  assert.ok(install.indexOf('self.skipWaiting()') > install.indexOf('cache.put('));
  assert.ok(install.indexOf('cache.put(') > 0);
});
