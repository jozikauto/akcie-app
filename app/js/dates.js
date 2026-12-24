// Dates. All days are plain "YYYY-MM-DD" text in the Europe/Bratislava calendar.

const ZONE = 'Europe/Bratislava';
const DAY = 86400000;
const PATTERN = /^\d{4}-\d{2}-\d{2}$/;

const GENITIVE_DAYS = ['nedele', 'pondelka', 'utorka', 'stredy', 'štvrtka', 'piatka', 'soboty'];
const ON_DAYS = ['v nedeľu', 'v pondelok', 'v utorok', 'v stredu', 'vo štvrtok', 'v piatok', 'v sobotu'];
export const MONTHS = ['januára', 'februára', 'marca', 'apríla', 'mája', 'júna',
  'júla', 'augusta', 'septembra', 'októbra', 'novembra', 'decembra'];

const clock = new Intl.DateTimeFormat('en-GB', {
  timeZone: ZONE, year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});

function localParts(date) {
  const out = {};
  for (const { type, value } of clock.formatToParts(date)) out[type] = value;
  return out;
}

export function isDay(text) {
  if (typeof text !== 'string' || !PATTERN.test(text)) return false;
  const ms = Date.parse(`${text}T00:00:00Z`);
  return Number.isFinite(ms) && new Date(ms).toISOString().slice(0, 10) === text;
}

export function todayInBratislava(now = new Date()) {
  const p = localParts(now);
  return `${p.year}-${p.month}-${p.day}`;
}

export function addDays(day, count) {
  return new Date(Date.parse(`${day}T00:00:00Z`) + count * DAY).toISOString().slice(0, 10);
}

export function dayParts(day) {
  const [year, month, date] = day.split('-').map(Number);
  return { year, month, date, weekday: new Date(`${day}T00:00:00Z`).getUTCDay() };
}

export const genitiveWeekday = (day) => GENITIVE_DAYS[dayParts(day).weekday];

/** "stredy 23. decembra", to be used after "do" and "od". */
export function dayAfterPreposition(day) {
  const { date, month } = dayParts(day);
  return `${genitiveWeekday(day)} ${date}.\u00a0${MONTHS[month - 1]}`;
}

/** "6. decembra" */
export function shortDay(day) {
  const { date, month } = dayParts(day);
  return `${date}.\u00a0${MONTHS[month - 1]}`;
}

/** "v stredu 23. decembra o 7:05" from a UTC time stamp; null when it is not a time. */
export function momentText(iso) {
  const ms = Date.parse(iso);
  if (!Number.isFinite(ms)) return null;
  const p = localParts(new Date(ms));
  const day = `${p.year}-${p.month}-${p.day}`;
  return `${ON_DAYS[dayParts(day).weekday]} ${shortDay(day)} o\u00a0${Number(p.hour)}:${p.minute}`;
}

/** Prices are old when the last update is more than two days ago or unknown. */
export function isStale(lastUpdate, now = new Date()) {
  const ms = Date.parse(lastUpdate);
  if (!Number.isFinite(ms)) return true;
  return now.getTime() - ms > 2 * DAY;
}

const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1']);

/** Test switches from the address, honoured on a local computer only. */
export function testOptions({ hostname, search }) {
  const none = { day: null, sample: false, worker: false, local: false };
  if (!LOCAL_HOSTS.has(hostname)) return none;
  const params = new URLSearchParams(search);
  const day = params.get('dnes');
  return {
    day: isDay(day) ? day : null,
    sample: params.get('data') === 'sample',
    worker: params.get('sw') === '1',
    local: true,
  };
}

/** Monday and Sunday of the week that holds this day. */
export function weekOf(day) {
  const sinceMonday = (new Date(`${day}T00:00:00Z`).getUTCDay() + 6) % 7;
  return { monday: addDays(day, -sinceMonday), sunday: addDays(day, 6 - sinceMonday) };
}
