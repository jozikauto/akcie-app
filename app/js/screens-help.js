// Questions with answers, and where to go shopping.
import { shopName } from './data.js';
import { dayAfterPreposition, momentText, shortDay } from './dates.js';
import { dishesToday } from './dishes.js';
import { plural, price, safeLink } from './format.js';
import { kindsOf } from './kinds.js';
import { addOffer } from './list.js';
import { CHECKED, QUESTIONS, QUESTION_GROUPS } from './questions.js';
import { bestForFood, bestToday, isForHim, whereToGo } from './rank.js';
import { link } from './router.js';
import { closedNotice, notFound } from './screens-offers.js';
import { plain } from './search.js';
import { KNOWN_TO, comingDays } from './shop-days.js';
import { amountWords, offerSentences } from './speech-text.js';
import { speechButton, stopSpeaking } from './speech.js';
import { h, icon, linkButton, longRows, offerRows, section, shopLabel } from './ui.js';

const rowOptions = (ctx) => ({
  today: ctx.today,
  cards: ctx.settings.cards,
  list: ctx.list,
  add: (offer) => ctx.changeList((items) => addOffer(items, offer)),
});

const outside = (label, url) => h('a', { class: 'button quiet wide', href: url.href, target: '_blank', rel: 'noopener noreferrer' },
  icon('leaflet'), h('span', null, label, h('span', { class: 'button-note' }, `Otvorí sa stránka ${url.hostname}`)));

const mostCommon = (values) => {
  const counts = new Map();
  for (const value of values) counts.set(value, (counts.get(value) ?? 0) + 1);
  return [...counts].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
};

// ---------- today's part of an answer: { nodes, say } ----------
function offersPart(ctx, offers, none) {
  if (offers.length === 0) return { nodes: [h('p', { class: 'strong' }, none)], say: [none] };
  return {
    nodes: [offerRows(offers, rowOptions(ctx))],
    say: offers.flatMap((offer) => offerSentences(offer, { today: ctx.today, cards: ctx.settings.cards, shopName: shopName(offer.shop) })),
  };
}

const words = (offer) => plain(`${offer.name} ${offer.about ?? ''}`);
const saying = (ctx, pattern) => ctx.data.offers.filter((offer) => isForHim(offer, ctx.settings, ctx.today) && pattern.test(words(offer)))
  .sort((a, b) => a.name.localeCompare(b.name, 'sk'));

function wordPart(ctx, pattern, none, key) {
  const offers = saying(ctx, pattern);
  const part = offersPart(ctx, offers.slice(0, 5), none);
  return offers.length > 0 ? { ...part, nodes: [longRows(offers, rowOptions(ctx), ctx.memory, key, { first: 5 })] } : part;
}

const NONE = 'Dnes sme takú ponuku vo vašich obchodoch nenašli.';
const LIVE = {
  butter: (ctx) => offersPart(ctx, [bestForFood('maslo', ctx.data.offers, ctx.settings, ctx.today)].filter(Boolean), NONE),
  milk: (ctx) => {
    const half = ctx.data.offers.filter((offer) => kindsOf(offer, 'mlieko').includes(plain('Polotučné 1,5 %')));
    return offersPart(ctx, [bestForFood('mlieko', half, ctx.settings, ctx.today)].filter(Boolean), NONE);
  },
  best: (ctx) => offersPart(ctx, bestToday(ctx.data.offers, ctx.settings, ctx.today).slice(0, 3), NONE),
  lactose: (ctx) => wordPart(ctx, /bez laktoz|bezlaktoz/, NONE, 'lactose'),
  sugar: (ctx) => wordPart(ctx, /bez (?:pridaneho )?cukru/, NONE, 'sugar'),
  frozen: (ctx) => wordPart(ctx, /mrazen/, NONE, 'frozen'),
  ends: (ctx) => {
    const lines = ctx.settings.shops.map((shop) => {
      const end = mostCommon(ctx.data.offers.filter((offer) => offer.shop === shop && offer.validTo >= ctx.today).map((offer) => offer.validTo));
      return [shop, end ? `do ${dayAfterPreposition(end)}` : 'teraz tu nemáme platnú ponuku'];
    });
    return {
      nodes: [h('ul', { class: 'facts' }, lines.map(([shop, text]) => h('li', { class: 'line' }, shopLabel(shop), h('span', null, text))))],
      say: lines.map(([shop, text]) => `${shopName(shop)}: ${text}.`),
    };
  },
  leaflets: (ctx) => {
    const found = ctx.settings.shops.map((shop) => {
      const url = safeLink(mostCommon(ctx.data.offers.filter((offer) => offer.shop === shop && offer.validTo >= ctx.today && offer.leafletUrl)
        .map((offer) => offer.leafletUrl.split('#')[0])));
      return { shop, url };
    });
    const missing = found.filter(({ url }) => !url).map(({ shop }) => shopName(shop));
    const note = missing.length > 0 ? `Platný leták teraz nemáme pre: ${missing.join(', ')}.` : null;
    return {
      nodes: [h('div', { class: 'stack' }, found.filter(({ url }) => url).map(({ shop, url }) => outside(`Leták ${shopName(shop)}`, url))),
        note && h('p', null, note)],
      say: [note].filter(Boolean),
    };
  },
  closed: ({ today }) => {
    const lines = comingDays(today).map(({ day, kind }) =>
      `${shortDay(day)} ${day.slice(0, 4)}: ${kind === 'half' ? 'otvorené najviac do 12:00' : 'zatvorené celý deň'}`);
    if (lines.length === 0) lines.push(`Dni po roku ${KNOWN_TO.slice(0, 4)} ešte nepoznáme. Opýtajte sa v predajni.`);
    return { nodes: [h('ul', { class: 'facts' }, lines.map((text) => h('li', { class: 'strong' }, text)))], say: lines.map((text) => `${text}.`) };
  },
  dishes: (ctx) => {
    const dishes = dishesToday(ctx.data.offers, ctx.settings, ctx.today);
    if (dishes.length === 0) return offersPart(ctx, [], 'Dnes nemáme všetky suroviny na žiadne z našich jedál v akcii.');
    const name = (food) => ctx.data.foodById.get(food)?.name ?? '';
    return {
      nodes: dishes.map((dish) => h('div', { class: 'stack dish' }, h('h3', null, dish.name),
        dish.parts.map(({ food, offer }) => linkButton([name(food),
          h('span', { class: 'button-note' }, `${price(offer.price)}, ${shopName(offer.shop)}`)], offer.group ?? 'ostatne', link('ponuka', offer.id), { class: 'quiet wide' })))),
      say: dishes.map((dish) => `${dish.name}. Suroviny v akcii: ${dish.parts.map(({ food }) => name(food)).join(', ')}.`),
    };
  },
  updated: (ctx) => {
    const when = momentText(ctx.data.lastUpdate);
    const text = when ? `Teraz vidíte ceny obnovené ${when}.` : 'Kedy boli ceny obnovené, teraz nevieme.';
    return { nodes: [h('p', { class: 'strong' }, text)], say: [text] };
  },
};

function answer(ctx, question) {
  const live = question.live && (ctx.data || question.live === 'closed' ? LIVE[question.live](ctx)
    : { nodes: [h('p', null, 'Dnešné ponuky sa ukážu, keď sa načítajú ceny.')], say: [] });
  const [label, sign, page, id] = question.go ?? [];
  const sentences = [...question.text, ...(live ? live.say : []), ...(question.checked ? [CHECKED] : [])].map(amountWords);
  return h('div', { class: 'answer' },
    question.text.map((text) => h('p', null, text)),
    live && live.nodes,
    question.checked && h('p', { class: 'note' }, CHECKED),
    question.go && linkButton(label, sign, link(page, id), { class: 'main wide' }),
    speechButton(() => sentences));
}

/** One question; its answer is made when it is opened and stays open on the way back. */
function questionBlock(ctx, question) {
  ctx.memory.open ??= {};
  const { open } = ctx.memory;
  const box = h('div', null);
  const fill = () => { if (!box.firstChild) box.append(answer(ctx, question)); };
  if (open[question.id]) fill();
  return h('details', {
    open: Boolean(open[question.id]),
    ontoggle: (event) => {
      if (event.target.open === Boolean(open[question.id])) return;
      open[question.id] = event.target.open;
      if (event.target.open) fill();
      else if (box.querySelector('[data-reading]')) stopSpeaking();
    },
  }, h('summary', { class: 'button quiet wide', id: `q-${question.id}` }, h('span', null, question.title), icon('more')), box);
}

export function helpPage(ctx) {
  const { id } = ctx.route;
  if (!id) {
    return {
      title: 'Otázky a odpovede',
      content: [
        h('p', null, 'Vyberte, čoho sa otázka týka.'),
        h('nav', { class: 'stack', 'aria-label': 'Druhy otázok' }, QUESTION_GROUPS.map((group) => {
          const count = QUESTIONS.filter((question) => question.group === group.id).length;
          return linkButton([group.name, h('span', { class: 'button-note' }, `${count}\u00a0${plural(count, 'otázka', 'otázky', 'otázok')}`)],
            group.icon, link('otazky', group.id), { class: 'quiet wide' });
        })),
      ],
    };
  }
  const group = QUESTION_GROUPS.find((entry) => entry.id === id);
  if (!group) return notFound();
  return {
    title: group.name,
    content: [
      h('p', null, 'Stlačte otázku a ukáže sa odpoveď.'),
      h('div', { class: 'stack' }, QUESTIONS.filter((question) => question.group === id).map((question) => questionBlock(ctx, question))),
    ],
  };
}

export function whereToGoPage(ctx) {
  const { data, settings, today } = ctx;
  const title = 'Kam na nákup';
  const choose = linkButton('Zmeniť obľúbené', 'heart', link('zmena'), { class: 'quiet wide' });
  if (settings.foods.length === 0) {
    return { title, content: [closedNotice(today), h('p', null, 'Najprv si vyberte potraviny, ktoré často kupujete. Potom ukážeme, kde sú najlacnejšie.'),
      linkButton('Vybrať obľúbené', 'heart', link('zmena'), { class: 'main wide' })] };
  }
  const { groups, single, without, foods } = whereToGo(data.offers, settings, today);
  if (groups.length === 0) {
    return { title, content: [closedNotice(today), h('p', null, 'Na vaše obľúbené potraviny dnes nie je vo vašich obchodoch žiadna ponuka.'), choose] };
  }
  const missing = without.map((food) => data.foodById.get(food)?.name).filter(Boolean);
  return {
    title,
    content: [
      closedNotice(today),
      h('div', { class: 'total' }, icon('shop'), h('div', null,
        h('p', { class: 'lead' }, 'Ak chcete ísť iba do jedného obchodu'),
        h('p', { class: 'line' }, shopLabel(single.shop)),
        h('p', null, `V akcii má ${single.count} z ${foods} vašich obľúbených potravín.`))),
      h('p', null, 'Nižšie je každá potravina v obchode, kde je najlacnejšia. Ceny s kartou, ktorú nemáte, nepočítame.'),
      groups.map(({ shop, rows }) => section(shopLabel(shop), longRows(rows, rowOptions(ctx), ctx.memory, `go-${shop}`, { first: 20 }))),
      missing.length > 0 && h('p', null, `Dnes bez ponuky vo vašich obchodoch: ${missing.join(', ')}.`),
      choose,
    ],
  };
}
