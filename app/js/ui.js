// Building blocks of the screens. Text only ever enters the page as text, never as HTML.
import { shopName } from './data.js';
import { brandAndSize, conditions, dayStatus, price, unitPrice, validity } from './format.js';
import { hasOffer } from './list.js';
import { link } from './router.js';

const SVG = 'http://www.w3.org/2000/svg';
const ICONS = {
  search: 'M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 0 0 0-13M15.5 15.5L20.5 20.5',
  list: 'M4 6l1.5 1.5L8 5M4 12l1.5 1.5L8 11M4 18l1.5 1.5L8 17M12 6.5h8M12 12.5h8M12 18.5h8',
  back: 'M20 12H4.5M11 5l-7 7l7 7',
  next: 'M4 12h15.5M13 5l7 7l-7 7',
  home: 'M4 11.5L12 4.5l8 7M6 10v9.5h12V10M10 19.5v-5h4v5',
  settings: 'M4 7h9M18 7h2M4 17h2M11 17h9M15.5 4.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 0 0 0-5M8.5 14.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 0 0 0-5',
  plus: 'M12 5v14M5 12h14',
  minus: 'M5 12h14',
  check: 'M4.5 12.5l5 5L19.5 7',
  trash: 'M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 12.5h9l1-12.5M10.5 11v5M13.5 11v5',
  undo: 'M8.5 5L4.5 9l4 4M4.5 9H14a5 5 0 0 1 0 10H9',
  speaker: 'M4 9.5v5h3.5l4.5 4v-13l-4.5 4zM15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a7.8 7.8 0 0 1 0 11',
  stop: 'M6.5 6.5h11v11h-11z',
  leaflet: 'M12 6.5v13M12 6.5C10 5 7 4.5 4 4.5v13c3 0 6 .5 8 2c2-1.5 5-2 8-2v-13c-3 0-6 .5-8 2',
  card: 'M3.5 6h17v12h-17zM3.5 10h17M7 14.5h4',
  coupon: 'M3.5 7h17v3.2a1.8 1.8 0 0 0 0 3.6V17h-17v-3.2a1.8 1.8 0 0 0 0-3.6zM14 9.5v1M14 13.5v1',
  pieces: 'M4 12h7v7.5H4zM13 12h7v7.5h-7zM8.5 4.5h7V12h-7z',
  calendar: 'M4.5 6.5h15v13h-15zM4.5 10.5h15M8.5 4v4M15.5 4v4',
  warning: 'M12 4.5L3.5 19.5h17zM12 10v4.5M12 17v.1',
  info: 'M12 4a8 8 0 1 0 0 16a8 8 0 0 0 0-16M12 11v5M12 8v.1',
  offline: 'M4 4l16 16M12 18.5v.1M8.5 15a5 5 0 0 1 6.5-.4M5.5 11.7a9.5 9.5 0 0 1 3.8-2.3M13.2 9a9.5 9.5 0 0 1 5.3 2.7M2.8 8.5a14 14 0 0 1 3-2M10.5 5.1a14 14 0 0 1 10.7 3.4',
  down: 'M12 4.5v15M5.5 13l6.5 6.5l6.5-6.5',
  up: 'M12 19.5v-15M5.5 11l6.5-6.5l6.5 6.5',
  same: 'M5 9.5h14M5 14.5h14',
  more: 'M5.5 9l6.5 6.5l6.5-6.5',
  top: 'M12 19.5V8M6 13l6-6l6 6M5 4h14',
  tag: 'M4 4.5h7.5l8.5 8.5l-7 7L4.5 11.5zM8.3 8.4v.1',
  spark: 'M12 3.5l2.3 6.2l6.2 2.3l-6.2 2.3L12 20.5l-2.3-6.2L3.5 12l6.2-2.3z',
  question: 'M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 0 0 0-17M9.5 9.7a2.5 2.5 0 1 1 3.6 2.2c-.7.4-1.1.9-1.1 1.8M12 16.6v.1',
  heart: 'M12 19.5C6 15.5 3.5 12.5 3.5 9.3A4.3 4.3 0 0 1 12 7.8a4.3 4.3 0 0 1 8.5 1.5c0 3.2-2.5 6.2-8.5 10.2',
  shop: 'M4.5 10.5V19.5h15v-9M3.5 9.5L5.5 4.5h13l2 5zM10 19.5v-5h4v5',
  text: 'M3.5 18.5L9 5.5l5.5 13M5.3 14.5h7.4M15.5 18.5l2.7-7l2.8 7M16.3 16.3h3.8',
  send: 'M4 11.5L20 4.5l-6 15.5l-3.2-6.3zM10.8 13.7L20 4.5',
  retry: 'M19.5 12a7.5 7.5 0 1 1-2.4-5.5M19.5 4v4.5H15',
  'ovocie-zelenina': 'M12 8c-2-1.7-7-1.5-7 4.2c0 4.3 3 7.8 5 7.8c1 0 1.3-.5 2-.5s1 .5 2 .5c2 0 5-3.5 5-7.8c0-5.7-5-5.9-7-4.2M12 8c0-2 1-3.7 3-4.5',
  'maso-udeniny': 'M14.5 4.5c-4 0-7 3-7 6.3c0 1.2.3 2 .8 2.9L5 17a1.6 1.6 0 1 0 1 1.9a1.6 1.6 0 1 0 1.9-1l3-3.2c3.5 1.8 8.6-1.2 8.6-5.7a4.7 4.7 0 0 0-5-4.5',
  'mliecne-vajcia': 'M8 9.5L10 6V3.5h4V6l2 3.5v11H8zM8 13h8',
  pecivo: 'M6 19.5v-8a3.5 3.5 0 0 1 1-7h10a3.5 3.5 0 0 1 1 7v8zM10 9v3M14 9v3',
  trvanlive: 'M7 7.5h10v12.5H7zM8 4h8v3.5H8zM7 11.5h10M7 16h10',
  napoje: 'M6 4h12l-1.5 16h-9zM6.6 10h10.8M12 10l3-7.5',
  ostatne: 'M3.5 9.5h17l-2 10h-13zM8 9.5l3-5.5M16 9.5l-3-5.5M10 13v3M14 13v3',
};

export function icon(name) {
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('class', 'icon');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(SVG, 'path');
  path.setAttribute('d', ICONS[name] ?? ICONS.info);
  svg.append(path);
  return svg;
}

/** Keeps "82 %", "250 g" and one-letter words with what follows them on one line. */
const tied = (text) => text
  .replace(/(\d) (?=(?:%|€|kg|ml|ks|g|l)(?![\p{L}\d]))/gu, '$1\u00a0')
  .replace(/(^|[\s\u00a0])([aikosuvz]) (?=\S)/giu, '$1$2\u00a0')
  .replace(/(\p{L}{4})\/(?=\p{L}{4})/gu, '$1/\u200b'); // may break after the slash

/** h('p', { class: 'x', onclick: fn }, 'text', node, null) */
export function h(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props ?? {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key === 'checked' || key === 'value' || key === 'selected' || key === 'open') node[key] = value;
    else node.setAttribute(key, value === true ? '' : value);
  }
  node.append(...children.flat(Infinity).filter((child) => child !== null && child !== undefined && child !== false)
    .map((child) => (typeof child === 'string' ? tied(child) : child)));
  return node;
}

export const button = (label, iconName, onclick, props = {}) =>
  h('button', { type: 'button', onclick, ...props, class: `button ${props.class ?? 'quiet'}` },
    icon(iconName), h('span', null, label));

export const linkButton = (label, iconName, href, props = {}) =>
  h('a', { href, ...props, class: `button ${props.class ?? 'quiet'}` },
    icon(iconName), h('span', null, label));

export const notice = (iconName, kind, ...content) =>
  h('div', { class: `notice ${kind}` }, icon(iconName), h('div', null, ...content));

export const shopLabel = (id) => h('span', { class: 'shop', 'data-shop': id, translate: 'no' }, shopName(id));

export const fact = (iconName, text, strong) =>
  h('span', { class: strong ? 'fact strong' : 'fact' }, icon(iconName), h('span', null, text));

/** The line under the name: brand and size as the shop gives them. */
export const nameDetail = (offer) => brandAndSize(offer).join(', ');

/** The product as printed in the leaflet. Without a picture: the sign of its kind of food. */
export function picture(offer, kind = 'thumb') {
  const box = h('span', { class: `photo ${kind}` });
  const sign = () => {
    box.classList.add('empty');
    box.replaceChildren(icon(offer.group in ICONS ? offer.group : 'ostatne'));
  };
  if (!offer.picture) sign();
  else {
    const full = kind === 'full';
    box.append(h('img', {
      src: offer.picture[kind], alt: full ? `Obrázok z letáka: ${offer.name}` : '',
      width: full ? offer.picture.w : 240, height: full ? offer.picture.h : 240,
      loading: full ? null : 'lazy', decoding: 'async', onerror: sign,
    }));
  }
  return box;
}

export const plate = (value, kind = '') => h('span', { class: `plate ${kind}` }, price(value));

/** Puts the offer in the shopping list; afterwards it says so and stays. */
export function addButton(offer, { list, add }, kind = 'main') {
  const inList = () => h('span', { class: 'in-list', tabindex: '-1' }, icon('check'), h('span', null, 'V zozname'));
  if (hasOffer(list, offer.id)) return inList();
  const press = button('Pridať', 'plus', () => {
    add(offer);
    const done = inList();
    done.classList.add('fresh');
    press.replaceWith(done);
    done.focus({ preventScroll: true });
  }, { class: `add ${kind}`, 'aria-label': `Pridať do zoznamu: ${offer.name}` });
  return press;
}

export function offerRow(offer, options) {
  const { today, cards, showOld = false } = options;
  const status = dayStatus(offer, today);
  const detail = nameDetail(offer);
  return h('li', { class: 'card' },
    h('div', { class: 'card-top' },
      picture(offer),
      h('div', { class: 'card-text' },
        h('p', { class: 'labels' }, shopLabel(offer.shop),
          status === 'current' && offer.validFrom === today && h('span', { class: 'new' }, 'Nové dnes')),
        h('h3', null, h('a', { class: 'cover', href: link('ponuka', offer.id) }, offer.name)),
        detail && h('p', null, detail),
        offer.unitPrice && h('p', { class: 'unit' }, unitPrice(offer.unitPrice)))),
    h('div', { class: 'card-facts' },
      showOld && offer.originalPrice
        ? h('p', null, `Pôvodná cena ${price(offer.originalPrice)}`) : null,
      status === 'current'
        ? h('p', null, validity(offer, today))
        : fact(status === 'future' ? 'calendar' : 'warning', validity(offer, today), true),
      conditions(offer, cards, shopName(offer.shop)).map((c) => fact(c.icon, c.text, c.missing))),
    h('div', { class: 'card-buy' }, addButton(offer, options, 'quiet'), plate(offer.price)));
}

export const offerRows = (offers, options) =>
  h('ul', { class: 'rows' }, offers.map((offer) => offerRow(offer, options)));

/** Rows with "Zobraziť viac". `memory` keeps how many were open for the way back. */
export function longRows(offers, options, memory, key, { first = 10, step = 20 } = {}) {
  let shown = memory[key] ?? first;
  const rows = offerRows(offers.slice(0, shown), options);
  const box = h('div', null, rows);
  const more = button('Zobraziť viac', 'more', () => {
    const next = offers.slice(shown, shown + step);
    const from = rows.children.length;
    rows.append(...next.map((offer) => offerRow(offer, options)));
    shown += step;
    memory[key] = shown;
    if (shown >= offers.length) more.remove();
    rows.children[from]?.querySelector('a').focus({ preventScroll: true });
  }, { class: 'quiet wide' });
  if (offers.length > shown) box.append(more);
  return box;
}

/** A big row with a real checkbox or radio inside. */
export function choice({ type = 'checkbox', name, label, checked, onchange, value, id }) {
  const input = h('input', { type, name, id, value, checked: Boolean(checked), onchange });
  return h('label', { class: 'choice' },
    input, h('span', { class: `box ${type}` }, icon('check')), h('span', null, label));
}

export const section = (title, ...content) =>
  h('section', null, h('h2', { tabindex: '-1' }, title), ...content);
