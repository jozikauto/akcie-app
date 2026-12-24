// Keeps the app usable without internet.
//
// FILES lists every file of the app with its fingerprint. After any change in app/ run
//   node tests/app/update-sw.mjs
// which rewrites the block below. A new version is stored only as a whole and only when every
// fingerprint fits, and it takes over after the app was closed, never while it is being used.
const FILES = {
  // <files>
  'css/app.css': 'sha256-E013EQcYzqbcKGVwX9dJs4bU3bz4Xylpe3gkkMpP2ww=',
  'fonts/CHANGES.txt': 'sha256-uEc0tyNkp7hW9+tlRbIiJYtgFKBhf7c0vC1DKbwD+SE=',
  'fonts/atkinson-next-latin-ext.woff2': 'sha256-fa4MbGavGuyC4JYYausfDm+jargGHtZUIvK32vTdk/M=',
  'fonts/atkinson-next-latin.woff2': 'sha256-mHIdlyPuBJi4iZOrdZVYwpMXEDftZe49/lzY00P+zEc=',
  'icons/icon-192.png': 'sha256-Bj0KcH02d2YgkfBEypLhHPkP8ylQ/qqlMnE2gpbZ3Pg=',
  'icons/icon-512.png': 'sha256-dpjUR0eTQomGyxPDp/1fPgPNLodtSUuOkJfRV2Ltdf0=',
  'icons/maskable-192.png': 'sha256-uC5jRg6vs1IqY4LMAKrTnoc7kP41d4MMgm9DBhjISOo=',
  'icons/maskable-512.png': 'sha256-JId+nBtNhpbbw+4SX2A0EugB3AMd7m/8tQmFjY4ZJHk=',
  'index.html': 'sha256-4SKx6lhwfGhIs3Zp2hbS/kSuQ1C4TBCZ6gTqbMJzZM4=',
  'js/data.js': 'sha256-rBoX6Eo+ZEhtSGEJylpbMSRc3gZFi1qqMRFsg1Zt9I0=',
  'js/dates.js': 'sha256-OLh3zX/YAdI2uhkux892bgoLGefwSAWcbJsoY+qEqhY=',
  'js/format.js': 'sha256-ObRt5f8sJpGxiH/W4OHcJFZze5jO/Tac0exCKLZUkFA=',
  'js/list.js': 'sha256-y/IRt3OqMq4SKO8/m2WCwGjgFn/1YXyetZo+uJjk7g0=',
  'js/main.js': 'sha256-Bj44JGWWDJjv46pH9/JP/Q+MI/++Igbih3r3u8amzow=',
  'js/rank.js': 'sha256-N4y6oodeJzS3DHxRho/XIJKpnf16M4fM6Po0aIVDP28=',
  'js/router.js': 'sha256-FcKuTkt1Nr5Bu0lQro/Xis25GwvTPEjtbDbDiv3ncSw=',
  'js/screens-list.js': 'sha256-dqL3AyAz/6RvnbdN99haI+UadisjnT4MbIHn5iwhJU8=',
  'js/screens-offers.js': 'sha256-rl652SngBUy8qPmJ/tohAUiUQhzroPRU6g++nxcd6og=',
  'js/screens-settings.js': 'sha256-c+eA5FGfl56xluO0ljkcQBgJLw3fjs1o9hO6LClHnZk=',
  'js/search.js': 'sha256-FAyDuf/95a6OmjVOHO84q1Iw9OpjzfEUkYx9zwI9OvU=',
  'js/settings.js': 'sha256-nloHZ+OdFyByHe5N+/vZQ3A8cukOFBnMKI/d0zlyZXk=',
  'js/speech-text.js': 'sha256-dRRHP0HPwlUukJPSM2UYy0dFlgQAOSJYYhKj7SyyEmw=',
  'js/speech.js': 'sha256-KaYxrPYvrU2id92YOf/x0JzWeIg4VMMRGa/CybULFxs=',
  'js/storage.js': 'sha256-kuJC3NbORbG/UPhps6umqMw09UgXbYIoxpY7HJ686D4=',
  'js/ui.js': 'sha256-oDSrHavwk1NSw63Wee+asY+14IJaoZdJgLFICNWG3sE=',
  'manifest.webmanifest': 'sha256-8mbtQ0ln56GkfM8glwHTpzfHX/ne2szTCRkxcj1O+LU=',
  // </files>
};

const SCOPE = self.registration.scope;
const SHELL_PREFIX = `akcie-app:${SCOPE}:`;
const SHELL = SHELL_PREFIX + versionOf(FILES);
const DATA = `akcie-ceny:${SCOPE}`;
const DATA_URL = new URL('data/offers.json', SCOPE).href;
const INDEX_URL = new URL('index.html', SCOPE).href;
const SHELL_URLS = new Set(Object.keys(FILES).map((path) => new URL(path, SCOPE).href));
const WAIT = 3000; // then the saved prices are shown
const GIVE_UP = 20000;

function versionOf(files) {
  let hash = 5381;
  for (const char of JSON.stringify(files)) hash = (Math.imul(hash, 33) ^ char.charCodeAt(0)) >>> 0;
  return hash.toString(36);
}

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const responses = await Promise.all(Object.entries(FILES).map(async ([path, integrity]) => {
      const url = new URL(path, SCOPE).href;
      const response = await fetch(url, { cache: 'reload', integrity });
      if (!response.ok) throw new Error(`missing ${path}`);
      return [url, response];
    }));
    const cache = await caches.open(SHELL);
    await Promise.all(responses.map(([url, response]) => cache.put(url, response)));
    await freshPrices().catch(() => {});
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith(SHELL_PREFIX) && name !== SHELL) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

/**
 * Downloads prices and stores them only when the file is whole and understandable.
 * Unchanged prices are not downloaded again (the server answers 304).
 */
async function freshPrices() {
  const cache = await caches.open(DATA);
  const saved = await cache.match(DATA_URL);
  const etag = saved?.headers.get('etag');
  const response = await fetch(DATA_URL, {
    cache: 'no-store',
    headers: etag ? { 'If-None-Match': etag } : {},
    signal: AbortSignal.timeout(GIVE_UP),
  });
  if (response.status === 304 && saved) return saved;
  if (!response.ok) throw new Error('no prices');
  const content = await response.clone().json();
  if (content?.schemaVersion !== 1 || !Array.isArray(content.offers)) throw new Error('unknown prices');
  try {
    await cache.put(DATA_URL, response.clone());
  } catch {
    // No room left in the phone: the fresh prices can still be shown.
  }
  return response;
}

async function savedPrices() {
  const saved = await (await caches.open(DATA)).match(DATA_URL);
  if (!saved) return null;
  const headers = new Headers(saved.headers);
  headers.set('x-akcie-ulozene', '1');
  return new Response(saved.body, { headers });
}

async function prices(event) {
  const network = freshPrices();
  event.waitUntil(network.catch(() => {}));
  const late = new Promise((resolve) => { setTimeout(resolve, WAIT, null); });
  const quick = await Promise.race([network.catch(() => null), late]);
  if (quick) return quick;
  return (await savedPrices()) ?? network.catch(() => Response.error());
}

async function shell(request, url) {
  const cache = await caches.open(SHELL);
  return (await cache.match(url)) ?? fetch(request);
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  url.search = '';
  url.hash = '';
  if (url.href === DATA_URL) event.respondWith(prices(event));
  else if (url.href === SCOPE || url.href === INDEX_URL) event.respondWith(shell(request, INDEX_URL));
  else if (SHELL_URLS.has(url.href)) event.respondWith(shell(request, url.href));
});
