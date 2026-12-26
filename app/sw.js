// Keeps the app usable without internet.
//
// FILES lists every file of the app with its fingerprint. After any change in app/ run
//   node tests/app/update-sw.mjs
// which rewrites the block below. A new version is stored only as a whole and only when every
// fingerprint fits. It then takes over at once: an open page has all its files already and stays as it is,
// and the next opening shows the new version, even if another tab with the app was never closed.
const FILES = {
  // <files>
  'css/app.css': 'sha256-Pl/fSEv/aKke7stpRvtMJI2g0VKiafA9XbCkmLsg4JQ=',
  'fonts/CHANGES.txt': 'sha256-uEc0tyNkp7hW9+tlRbIiJYtgFKBhf7c0vC1DKbwD+SE=',
  'fonts/atkinson-next-latin-ext.woff2': 'sha256-fa4MbGavGuyC4JYYausfDm+jargGHtZUIvK32vTdk/M=',
  'fonts/atkinson-next-latin.woff2': 'sha256-mHIdlyPuBJi4iZOrdZVYwpMXEDftZe49/lzY00P+zEc=',
  'icons/icon-192.png': 'sha256-Bj0KcH02d2YgkfBEypLhHPkP8ylQ/qqlMnE2gpbZ3Pg=',
  'icons/icon-512.png': 'sha256-dpjUR0eTQomGyxPDp/1fPgPNLodtSUuOkJfRV2Ltdf0=',
  'icons/maskable-192.png': 'sha256-uC5jRg6vs1IqY4LMAKrTnoc7kP41d4MMgm9DBhjISOo=',
  'icons/maskable-512.png': 'sha256-JId+nBtNhpbbw+4SX2A0EugB3AMd7m/8tQmFjY4ZJHk=',
  'index.html': 'sha256-ttHke5f2emtxxjaWPoJZFMSkk63aBaSn2Lrxag7a27Q=',
  'js/data.js': 'sha256-avtOClyPYFoGfq7MXV/IdjlZzciSpiqT3v0zjC7Bojc=',
  'js/dates.js': 'sha256-Mqg3ARHpzPxY/ix+c+q/Gw/EROqW46PaKpYJABgTYjA=',
  'js/dishes.js': 'sha256-zNX8vm7StdKGBST1++GhV42KSHC73Mjs9BgIFqfRpss=',
  'js/format.js': 'sha256-fX09Fj0ZaWXbivTzA34I91F+iS1pSMecF2MteFjHGl8=',
  'js/kinds.js': 'sha256-BeucbWRK7FWn2VezlpK5zmcZgnfhjeqEDk1SRViDOek=',
  'js/list.js': 'sha256-tqvUpLdHEZ3KVmGrE0QiLsDAyHGHiSECsHjBS9T+Uqs=',
  'js/main.js': 'sha256-irX8h2KcNRLe1iKi7uh4cFMD+3rr4OWPi0s2qk4PVnw=',
  'js/questions.js': 'sha256-4OS1XCiAiapOIb76mhUHDh3AHigZMT0qcSRmNNpEWSo=',
  'js/rank.js': 'sha256-oAYZdFySLUYMfRW9ZqvSCAI58ajNn+bDUe3vwRSXkjQ=',
  'js/router.js': 'sha256-ipsja7Fmf5YBaQvw/FvyTHiAfLEaMRoqExj9rKtVAmY=',
  'js/screens-help.js': 'sha256-n3D/iac6pXV8c6HFLCa9j9l//JiUr83nmOeQsAM5v9c=',
  'js/screens-list.js': 'sha256-DsjzLtrjj0ldlV6+X0AQ8AwhFj71scgxE+lEmxy7OlQ=',
  'js/screens-offers.js': 'sha256-NoVXTFZxyCSIwSTd5SPPevlDdLv8zL6/ZF7fgwjZVBA=',
  'js/screens-settings.js': 'sha256-5Pcq9Y4Qvb9gy3hgscRoF1qhDXQqay2vEDEUn8g+AAE=',
  'js/search.js': 'sha256-sPf02+wxuYu2ufYfK9lomMsMNEFKaSyk77uCmsCOn4Q=',
  'js/settings.js': 'sha256-nloHZ+OdFyByHe5N+/vZQ3A8cukOFBnMKI/d0zlyZXk=',
  'js/shop-days.js': 'sha256-5HsmLHRp4EinM4FMUsMMty/U64sGooCzHWkkx8XPLAQ=',
  'js/speech-text.js': 'sha256-VAhAuHrTbPqAjrj+wiEf2yAxOA4M+P6+S0lUFrLL6To=',
  'js/speech.js': 'sha256-tlOZLiFCA/sReFV7l7pXfdAAqhrhtdxRk9qeHg2kivM=',
  'js/storage.js': 'sha256-kuJC3NbORbG/UPhps6umqMw09UgXbYIoxpY7HJ686D4=',
  'js/ui.js': 'sha256-+EPqbXOISRIs1RQDHpMojL00y2cXpdB091Lb4X89gXk=',
  'manifest.webmanifest': 'sha256-8mbtQ0ln56GkfM8glwHTpzfHX/ne2szTCRkxcj1O+LU=',
  // </files>
};

const SCOPE = self.registration.scope;
const SHELL_PREFIX = `akcie-app:${SCOPE}:`;
const SHELL = SHELL_PREFIX + versionOf(FILES);
const DATA = `akcie-ceny:${SCOPE}`;
const PICTURES = `akcie-obrazky:${SCOPE}`;
const PICTURES_URL = new URL('data/pictures/', SCOPE).href;
const PICTURES_KEPT = 800; // the oldest ones go first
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
    await self.skipWaiting();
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

/** A picture never changes under the same name, so a saved one is used without asking again. */
async function picture(event, url) {
  const cache = await caches.open(PICTURES);
  const saved = await cache.match(url);
  if (saved) return saved;
  const response = await fetch(url);
  if (response.ok && response.headers.get('content-type')?.startsWith('image/')) {
    event.waitUntil(keepPicture(cache, url, response.clone()).catch(() => {}));
  }
  return response;
}

async function keepPicture(cache, url, response) {
  await cache.put(url, response);
  const keys = await cache.keys();
  await Promise.all(keys.slice(0, Math.max(0, keys.length - PICTURES_KEPT)).map((key) => cache.delete(key)));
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
  else if (url.href.startsWith(PICTURES_URL)) event.respondWith(picture(event, url.href));
  else if (SHELL_URLS.has(url.href)) event.respondWith(shell(request, url.href));
});
