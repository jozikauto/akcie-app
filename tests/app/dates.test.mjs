import test from 'node:test';
import assert from 'node:assert/strict';
import { addDays, dayAfterPreposition, isDay, isStale, momentText, testOptions, todayInBratislava }
  from '../../app/js/dates.js';

const at = (iso) => todayInBratislava(new Date(iso));

test('day changes at Bratislava midnight, winter and summer', () => {
  assert.equal(at('2026-12-24T22:59:59Z'), '2026-12-24');
  assert.equal(at('2026-12-24T23:00:00Z'), '2026-12-25');
  assert.equal(at('2026-07-01T21:59:59Z'), '2026-07-01');
  assert.equal(at('2026-07-01T22:00:00Z'), '2026-07-02');
  assert.equal(at('2026-12-31T23:00:00Z'), '2027-01-01');
});

test('days when the clock changes', () => {
  // 2026-03-29 starts in winter time and ends in summer time, 2026-10-25 the other way round.
  assert.equal(at('2026-03-28T23:00:00Z'), '2026-03-29');
  assert.equal(at('2026-03-29T21:59:59Z'), '2026-03-29');
  assert.equal(at('2026-03-29T22:00:00Z'), '2026-03-30');
  assert.equal(at('2026-10-24T22:00:00Z'), '2026-10-25');
  assert.equal(at('2026-10-25T22:59:59Z'), '2026-10-25');
  assert.equal(at('2026-10-25T23:00:00Z'), '2026-10-26');
  assert.equal(addDays('2026-03-28', 2), '2026-03-30');
  assert.equal(addDays('2026-10-24', 2), '2026-10-26');
  assert.equal(addDays('2026-12-31', 1), '2027-01-01');
});

test('only real days are accepted', () => {
  assert.ok(isDay('2028-02-29'));
  for (const bad of ['2026-02-29', '2026-13-01', '24.12.2026', '', null, 20261224]) assert.equal(isDay(bad), false);
});

test('days in words', () => {
  const plain = (text) => text.replaceAll('\u00a0', ' ');
  assert.equal(plain(dayAfterPreposition('2026-12-23')), 'stredy 23. decembra');
  assert.equal(plain(dayAfterPreposition('2027-01-03')), 'nedele 3. januára');
  assert.equal(plain(momentText('2026-12-24T06:05:00Z')), 'vo štvrtok 24. decembra o 7:05');
  assert.equal(plain(momentText('2026-07-01T22:30:00Z')), 'vo štvrtok 2. júla o 0:30');
  assert.equal(momentText('nonsense'), null);
});

test('warning after two days without an update', () => {
  const now = new Date('2026-12-24T12:00:00Z');
  assert.equal(isStale('2026-12-22T12:00:00Z', now), false);
  assert.equal(isStale('2026-12-22T11:59:59Z', now), true);
  assert.equal(isStale('2026-12-24T13:00:00Z', now), false);
  assert.equal(isStale(null, now), true);
  assert.equal(isStale('nonsense', now), true);
});

test('test date works on a local computer only', () => {
  const search = '?dnes=2026-12-24&data=sample';
  assert.equal(testOptions({ hostname: '127.0.0.1', search }).day, '2026-12-24');
  assert.equal(testOptions({ hostname: 'localhost', search }).sample, true);
  assert.deepEqual(testOptions({ hostname: 'example.github.io', search }),
    { day: null, sample: false, worker: false, local: false });
  assert.equal(testOptions({ hostname: 'localhost', search: '?dnes=2026-99-99' }).day, null);
});
