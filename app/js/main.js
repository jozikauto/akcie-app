// Start, page changes, loading of prices and the parts common to all pages.
import { parseData } from './data.js';
import { isStale, momentText, testOptions, todayInBratislava } from './dates.js';
import { itemsCount } from './format.js';
import { loadList, saveList } from './list.js';
import { link, parseRoute } from './router.js';
import { best, category, favourites, home, notFound, offerPage, searching } from './screens-offers.js';
import { shoppingList } from './screens-list.js';
import { helpPage, whereToGoPage } from './screens-help.js';
import { changePage, settingsPage, setup } from './screens-settings.js';
import { changeSettings, loadSettings } from './settings.js';
import { stopSpeaking } from './speech.js';
import { createStorage } from './storage.js';
import { button, h, icon, linkButton, notice } from './ui.js';

const APP_NAME = 'Akcie na potraviny';
const REFRESH_AFTER = 30 * 60 * 1000;
const LOAD_LIMIT = 20 * 1000;
const ASK_AGAIN = 20 * 1000;
const SCREENS = {
  domov: home, kategoria: category, ponuka: offerPage, hladat: searching, zoznam: shoppingList,
  nastavenia: settingsPage, zmena: changePage, uvod: setup, oblubene: favourites, najlepsie: best,
  otazky: helpPage, kam: whereToGoPage, nenajdene: notFound,
};
const WITHOUT_PRICES = new Set(['otazky', 'zoznam', 'nastavenia', 'zmena', 'uvod', 'nenajdene']);

const test = testOptions(window.location);
const storage = createStorage(() => window.localStorage);
const root = document.getElementById('app');
const notices = h('div', { class: 'notices', role: 'status' });

const state = {
  data: null,
  waiting: null, // newer prices, shown from the next page on
  fromCache: false,
  loadedAt: 0,
  loading: false,
  settings: loadSettings(storage),
  list: loadList(storage),
  today: test.day ?? todayInBratislava(),
};

// ---------- pages in the browser history: scroll position and opened rows ----------
const visits = new Map();
let visit = null;
let leavingSetup = false;
let replacing = false;

function newVisit(depth) {
  const key = `${Date.now()}-${visits.size}`;
  window.history.replaceState({ key, depth }, '');
  visits.set(key, { key, depth, scroll: 0, memory: {} });
  return visits.get(key);
}

function currentVisit() {
  const saved = window.history.state;
  if (saved?.key && visits.has(saved.key)) return visits.get(saved.key);
  if (saved?.key) return newVisit(saved.depth);
  if (!visit) return newVisit(0);
  return newVisit(replacing ? visit.depth : visit.depth + 1);
}

/** Goes to another page without leaving this one in the history. */
function replacePlace(address) {
  replacing = true;
  window.location.replace(address);
}

function goBack() {
  if (visit.depth > 0) window.history.back();
  else replacePlace(link('domov'));
}

// ---------- what the screens may use ----------
const context = (route) => ({
  route,
  memory: visit.memory,
  get data() { return state.data; },
  get today() { return state.today; },
  get settings() { return state.settings; },
  get list() { return state.list; },
  changeSettings(change) {
    state.settings = changeSettings(storage, change);
    applyTextSize();
    showNotices();
  },
  changeList(change) {
    state.list = saveList(storage, change(loadList(storage)));
    showTabs();
    showNotices();
  },
  finishSetup() {
    state.settings = changeSettings(storage, { done: true });
    if (visit.depth === 0) replacePlace(link('domov'));
    else {
      leavingSetup = true;
      window.history.go(-visit.depth);
    }
  },
  eraseAll() {
    storage.clear();
    state.settings = loadSettings(storage);
    state.list = loadList(storage);
    applyTextSize();
    showNotices();
  },
  replaceContent(title, content) {
    draw({ title, content });
    arrive(true);
  },
});

function applyTextSize() {
  document.documentElement.dataset.text = state.settings.textSize;
}

const nowForPrices = () => (test.day ? new Date(`${test.day}T12:00:00Z`) : new Date());

function showNotices() {
  const { data } = state;
  const out = [];
  if (data?.sample) {
    out.push(notice('warning', 'warn', h('p', null, h('strong', null, 'Toto je iba ukážka.'), ' Ceny nie sú skutočné.')));
  }
  if (data && isStale(data.lastUpdate, nowForPrices())) {
    const when = momentText(data.lastUpdate);
    out.push(notice('warning', 'warn',
      h('p', null, h('strong', null, 'Pozor, ceny sú staršie.')),
      h('p', null, `${when ? `Naposledy boli obnovené ${when}.` : 'Nevieme, kedy boli naposledy obnovené.'} V predajni môžu byť iné.`)));
  }
  if (navigator.onLine === false) {
    out.push(notice('offline', 'calm', h('p', null,
      `Telefón nie je pripojený na internet.${data ? ' Zobrazujeme posledné uložené ceny.' : ''}`)));
  } else if (data && (state.waiting ?? state).fromCache) {
    out.push(notice('offline', 'calm', h('p', null, 'Nové ceny sa teraz nepodarilo načítať. Zobrazujeme posledné uložené ceny.')));
  }
  if (storage.failed || !storage.readable) {
    out.push(notice('warning', 'warn', h('p', null, h('strong', null, 'Telefón nedovolil uložiť vaše údaje.'),
      ' Zoznam a nastavenia budú fungovať, iba kým aplikáciu nezatvoríte.')));
  }
  const text = out.map((node) => node.textContent).join('|');
  if (notices.dataset.text === text) return;
  notices.dataset.text = text;
  notices.replaceChildren(...out);
}

function footer() {
  const { data } = state;
  const when = data && momentText(data.lastUpdate);
  const sources = data?.sources.length > 0 ? data.sources : [{ name: 'kdejeakcia.sk', url: 'https://kdejeakcia.sk' }];
  return h('footer', { class: 'foot' },
    when && h('p', null, `Ceny boli obnovené ${when}.`),
    h('p', null, 'Ceny sú informatívne. Platí cena v predajni.'),
    h('p', null, sources.length > 1 ? 'Zdroje: ' : 'Zdroj: ', sources.map(({ name, url }) => [' ', url
      ? h('a', { href: url, target: '_blank', rel: 'noopener noreferrer' }, name) : name])));
}

// ---------- the bar at the bottom: always there, always the same three places ----------
const TABS = [['domov', 'Domov', 'home'], ['hladat', 'Hľadať', 'search'], ['zoznam', 'Zoznam', 'list']];
const count = h('span', { class: 'count' });
const tabs = h('nav', { class: 'tabs', 'aria-label': 'Hlavná ponuka' }, TABS.map(([page, label, sign]) =>
  h('a', { href: link(page), 'data-page': page }, h('span', { class: 'tab-icon' }, icon(sign), page === 'zoznam' && count),
    h('span', null, label))));
const toTop = button('Hore', 'top', () => {
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  window.scrollTo({ top: 0, behavior: calm ? 'auto' : 'smooth' });
  root.querySelector('h1').focus({ preventScroll: true });
}, { class: 'to-top main', hidden: true });

function showTabs(page) {
  const left = state.list.filter((item) => !item.done).length;
  const before = count.textContent;
  count.textContent = left > 0 ? String(left) : '';
  count.hidden = left === 0;
  if (left > Number(before) && root.contains(tabs)) {
    count.classList.remove('grew');
    void count.offsetWidth; // restarts the short growth
    count.classList.add('grew');
  }
  tabs.lastChild.setAttribute('aria-label', left > 0 ? `Zoznam, ešte kúpiť: ${itemsCount(left)}` : 'Zoznam');
  if (!page) return;
  for (const tab of tabs.children) {
    if (tab.dataset.page === page) tab.setAttribute('aria-current', 'page');
    else tab.removeAttribute('aria-current');
  }
}
const showToTop = () => { toTop.hidden = window.scrollY < window.innerHeight * 1.5; };

function draw(screen) {
  const heading = screen.heading ?? screen.title;
  const nav = screen.nav ?? true;
  document.title = screen.title ? `${screen.title} – ${APP_NAME}` : APP_NAME;
  const home = Boolean(screen.heading) && state.settings.done;
  const { page } = parseRoute(window.location.hash);
  const withTabs = page !== 'uvod' && state.settings.done;
  root.classList.toggle('with-tabs', withTabs);
  root.replaceChildren(
    h('header', { class: home ? 'band home' : 'band' },
      nav && button('Späť', 'back', goBack, { class: 'back' }),
      h('h1', { tabindex: '-1' }, heading),
      screen.greeting && h('p', null, screen.greeting),
      home && state.data && h('a', { class: 'search-link', href: link('hladat') }, icon('search'), h('span', null, 'Hľadať potraviny'))),
    notices,
    h('main', { class: 'page' }, screen.content.flat(Infinity).filter(Boolean)),
    footer(),
    ...(withTabs ? [toTop, tabs] : []),
  );
  showTabs(page);
  showToTop();
}

function arrive(isNew) {
  window.scrollTo(0, isNew ? 0 : visit.scroll);
  root.querySelector('h1').focus({ preventScroll: true });
}

const loadingScreen = () => ({
  title: null, heading: APP_NAME, nav: false,
  content: [h('p', { class: 'lead', role: 'status' }, 'Načítavame ceny…')],
});

const failedScreen = () => ({
  title: 'Ceny sa nepodarilo načítať',
  nav: false,
  content: [
    h('p', null, 'Skontrolujte, či má telefón zapnuté Wi-Fi alebo mobilné dáta. Potom stlačte tlačidlo Skúsiť znova.'),
    h('div', { class: 'stack' },
      button('Skúsiť znova', 'retry', async () => {
        draw(loadingScreen());
        await load();
        show();
        arrive(true);
      }, { class: 'main wide' }),
      linkButton('Môj nákupný zoznam', 'list', link('zoznam'), { class: 'quiet wide' })),
  ],
});

/** Draws the current address. */
function show() {
  const route = parseRoute(window.location.hash);
  if (state.waiting) {
    Object.assign(state, state.waiting);
    state.waiting = null;
  }
  state.today = test.day ?? todayInBratislava();
  showNotices();
  try {
    const needsPrices = !WITHOUT_PRICES.has(route.page);
    if (needsPrices && !state.data) draw(state.loading ? loadingScreen() : failedScreen());
    else draw(SCREENS[route.page](context(route)));
  } catch (error) {
    if (test.local) console.error(error);
    draw({
      title: 'Niečo sa nepodarilo',
      content: [h('p', null, 'Táto stránka sa nedá zobraziť. Stlačte Domov. Ak to nepomôže, aplikáciu zatvorte a otvorte znova.')],
    });
  }
}

/** Redraws the same page without moving him anywhere. */
function redraw() {
  const { id } = document.activeElement ?? {};
  const top = window.scrollY;
  const typed = document.activeElement?.value;
  show();
  const same = id && document.getElementById(id);
  if (same) {
    if (typeof typed === 'string' && same.type === 'text') same.value = typed;
    same.focus({ preventScroll: true });
  }
  window.scrollTo(0, top);
}

function changePlace() {
  stopSpeaking();
  if (leavingSetup) {
    leavingSetup = false;
    visit = currentVisit();
    if (parseRoute(window.location.hash).page !== 'domov') {
      replacePlace(link('domov'));
      return;
    }
  }
  const known = visits.has(window.history.state?.key);
  visit = currentVisit();
  replacing = false;
  if (needsSetup()) {
    replacePlace(link('uvod', 1));
    return;
  }
  show();
  root.classList.remove('arriving');
  void root.offsetWidth; // restarts the short fade
  root.classList.add('arriving');
  arrive(!known);
}

const needsSetup = () =>
  !state.settings.done && storage.readable && parseRoute(window.location.hash).page === 'domov';

// ---------- prices ----------
async function load() {
  if (state.loading) return;
  state.loading = true;
  const stop = new AbortController();
  const limit = setTimeout(() => stop.abort(), LOAD_LIMIT);
  try {
    const url = test.sample ? '/contract/sample-offers.json' : 'data/offers.json';
    const response = await fetch(url, { cache: 'no-cache', signal: stop.signal });
    if (!response.ok) throw new Error('no prices');
    const data = parseData(await response.json());
    const fresh = {
      data,
      fromCache: response.headers.get('x-akcie-ulozene') === '1',
      loadedAt: Date.now(),
    };
    if (!state.data) Object.assign(state, fresh);
    else if (data.lastUpdate !== state.data.lastUpdate || fresh.fromCache !== state.fromCache) state.waiting = fresh;
    else state.loadedAt = fresh.loadedAt;
  } catch {
    if (state.data) state.fromCache = true;
  } finally {
    clearTimeout(limit);
    state.loading = false;
  }
}

function checkDay() {
  const today = test.day ?? todayInBratislava();
  if (today !== state.today) redraw();
}

document.addEventListener('visibilitychange', async () => {
  if (document.visibilityState !== 'visible') {
    stopSpeaking();
    return;
  }
  checkDay();
  if (Date.now() - state.loadedAt < REFRESH_AFTER) return;
  const had = Boolean(state.data);
  await load();
  if (had) showNotices();
  else if (state.data) redraw();
});
setInterval(checkDay, 30 * 1000);

window.addEventListener('online', async () => {
  showNotices();
  const had = Boolean(state.data);
  if (had && !state.fromCache) return;
  await load();
  if (!had && state.data) redraw();
  else showNotices();
});
window.addEventListener('offline', showNotices);
window.addEventListener('pagehide', stopSpeaking);
window.addEventListener('scroll', () => {
  if (visit) visit.scroll = window.scrollY;
  showToTop();
}, { passive: true });
window.addEventListener('hashchange', changePlace);
window.addEventListener('storage', (event) => {
  if (event.key !== null && !event.key.startsWith('akcie.')) return;
  state.settings = loadSettings(storage);
  state.list = loadList(storage);
  applyTextSize();
});

// ---------- start ----------
async function start() {
  window.history.scrollRestoration = 'manual';
  applyTextSize();
  visit = currentVisit();
  if (needsSetup()) window.history.replaceState(window.history.state, '', link('uvod', 1));
  const loading = load();
  show();
  await loading;
  redraw();
  if (state.fromCache && navigator.onLine !== false) {
    // The network was slow, but the new prices have probably arrived since. The open page stays as it is.
    setTimeout(async () => { await load(); showNotices(); }, ASK_AGAIN);
  }

  navigator.storage?.persisted?.()
    .then((kept) => kept || navigator.storage.persist())
    .catch(() => {});
  // On a local computer the offline copy is off (unless ?sw=1), so edited files show at once.
  if ('serviceWorker' in navigator && (!test.local || test.worker)) {
    if (!navigator.serviceWorker.controller) {
      // The first visit: pictures already on the page are asked for once more, so they stay for offline too.
      navigator.serviceWorker.addEventListener('controllerchange', () => {
        for (const { src } of document.images) if (src.includes('/data/pictures/')) fetch(src).catch(() => {});
      }, { once: true });
    }
    navigator.serviceWorker.register('sw.js').catch(() => {});
  }
}

start();
