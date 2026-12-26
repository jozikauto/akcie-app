// Home, category, best offers, favourites, search and one offer.
import { SHOPS, shopName } from './data.js';
import {
  CARD_MINIMUM, COOP_NOTE, conditions, dayStatus, foundText, history, offersCount, price, safeLink, unitPrice, validity,
} from './format.js';
import { kindChoices, kindsOf } from './kinds.js';
import { addOffer, endingSoon, hasOffer } from './list.js';
import { bestFavourites, bestToday, discount, isForHim, rankByUnit, saving, shopsWithout, tipOfDay, PERIODS, inPeriod } from './rank.js';
import { link } from './router.js';
import { foodsMeant, namedCategory, namedFood, search, similarNames } from './search.js';
import { closedText } from './shop-days.js';
import { offerSentences } from './speech-text.js';
import { speechButton } from './speech.js';
import {
  addButton, button, choice, fact, h, icon, linkButton, longRows, notice, nameDetail, offerRows, picture, plate, section, shopLabel,
} from './ui.js';

const HOME_ROWS = 4;
const percent = (offer) => Math.floor(discount(offer) * 100 + 1e-6); // rounded down, as leaflets do
const rowOptions = (ctx) => ({
  today: ctx.today,
  cards: ctx.settings.cards,
  list: ctx.list,
  add: (offer) => ctx.changeList((items) => addOffer(items, offer)),
});

/** The first thing he sees: one good offer, another one every day. */
function tip(ctx) {
  const offer = tipOfDay(ctx.data.offers, ctx.settings, ctx.today);
  if (!offer) return null;
  const detail = nameDetail(offer);
  return h('section', { class: 'tip' },
    h('h2', null, icon('spark'), h('span', null, 'Tip na dnes')),
    h('div', { class: 'card big' },
      picture(offer, 'full'),
      h('p', { class: 'labels' }, shopLabel(offer.shop),
        h('span', { class: 'cut' }, `Zľava ${percent(offer)}\u00a0%`)),
      h('h3', null, h('a', { class: 'cover', href: link('ponuka', offer.id) }, offer.name)),
      h('p', null, [detail, offer.unitPrice && unitPrice(offer.unitPrice)].filter(Boolean).join(', ')),
      h('p', { class: 'saving' }, `O ${price(saving(offer))} lacnejšie ako pôvodne`),
      h('p', { class: 'card-facts' }, validity(offer, ctx.today)),
      h('div', { class: 'card-buy' }, addButton(offer, rowOptions(ctx)), plate(offer.price, 'large'))));
}

/** Kinds of food as pictures; the picture is today's best discount of that kind. */
function groupTiles(ctx) {
  const { data, settings, today } = ctx;
  const best = bestToday(data.offers, settings, today).filter((offer) => offer.picture);
  return h('nav', { class: 'tiles', 'aria-label': 'Druhy potravín' }, data.groups.map((group) =>
    h('a', { class: 'tile', href: link('kategoria', group.id) },
      picture(best.find((offer) => offer.group === group.id) ?? { group: group.id }),
      h('span', { class: 'tile-name' }, icon(group.id), h('span', null, group.name)))));
}

function missingFoods(ctx, ids) {
  const names = ids.map((id) => ctx.data.foodById.get(id)?.name).filter(Boolean);
  if (names.length === 0) return null;
  return h('p', null, `Dnes bez ponuky vo vašich obchodoch: ${names.join(', ')}.`);
}

function favouriteBlock(ctx) {
  const { settings, data, today } = ctx;
  if (settings.foods.length === 0) {
    return [
      h('p', null, 'Zatiaľ tu nič nie je. Vyberte si potraviny, ktoré často kupujete. Ukážeme vám ich najlepšie ceny.'),
      linkButton('Vybrať obľúbené', 'heart', link('zmena'), { class: 'quiet wide' }),
    ];
  }
  const { rows, without } = bestFavourites(data.offers, settings, today);
  const more = rows.length > HOME_ROWS || without.length > 0;
  return [
    rows.length > 0
      ? offerRows(rows.slice(0, HOME_ROWS), rowOptions(ctx))
      : h('p', null, 'Na vaše obľúbené potraviny dnes nie je vo vašich obchodoch žiadna ponuka.'),
    more && linkButton('Všetky obľúbené', 'heart', link('oblubene'), { class: 'quiet wide' }),
  ];
}

/** Before he leaves for a shop that is closed. */
export function closedNotice(today) {
  const text = closedText(today);
  return text && notice('calendar', 'calm', h('p', null, h('strong', null, text.title)), h('p', null, text.detail));
}

/** An empty shop is said aloud, so that he does not think he did something wrong. */
const emptyShopsText = (shops) => `Teraz nemáme ponuky pre: ${shops.map(shopName).join(', ')}.`;

function emptyShopsNotice({ data, settings, today }) {
  const empty = shopsWithout(data.offers, settings.shops, today);
  return empty.length > 0 && notice('info', 'calm', h('p', null, h('strong', null, emptyShopsText(empty))),
    h('p', null, 'Ukážeme ich, keď budeme mať nový leták.'));
}

/** So that he does not come for a price that has just ended. */
function endingNotice({ list, today }) {
  const items = endingSoon(list, today);
  if (items.length === 0) return null;
  const names = items.slice(0, 3).map(({ offer }) => offer.name).join(', ');
  const more = items.length > 3 ? ` a ďalšie (${items.length - 3})` : '';
  return h('div', { class: 'stack' },
    notice('calendar', 'calm', h('p', null, h('strong', null, 'Z vášho zoznamu končí dnes alebo zajtra:')), h('p', null, `${names}${more}.`)),
    linkButton('Otvoriť nákupný zoznam', 'list', link('zoznam'), { class: 'quiet wide' }));
}

export function home(ctx) {
  const { data, settings, today } = ctx;
  const best = bestToday(data.offers, settings, today);
  return {
    title: null,
    heading: settings.name ? `Dobrý deň, ${settings.name}` : 'Dobrý deň',
    nav: false,
    greeting: best.length > 0
      ? `Vo vašich obchodoch dnes: ${offersCount(data.offers.filter((o) => isForHim(o, settings, today)).length)}.` : null,
    content: [
      closedNotice(today),
      endingNotice(ctx),
      emptyShopsNotice(ctx),
      tip(ctx),
      section('Moje obľúbené', favouriteBlock(ctx),
        settings.foods.length > 0 && linkButton('Kam na nákup', 'shop', link('kam'), { class: 'quiet wide' })),
      section('Druhy potravín', groupTiles(ctx)),
      section('Najlepšie akcie dnes',
        best.length > 0
          ? offerRows(best.slice(0, HOME_ROWS), { ...rowOptions(ctx), showOld: true })
          : h('p', null, 'Dnes sme vo vašich obchodoch nenašli žiadnu zľavu z pôvodnej ceny.'),
        best.length > HOME_ROWS
          && linkButton('Ďalšie najlepšie akcie', 'next', link('najlepsie'), { class: 'quiet wide' })),
      h('div', { class: 'last-link' },
        linkButton('Otázky a odpovede', 'question', link('otazky'), { class: 'plain' }),
        linkButton('Nastavenia', 'settings', link('nastavenia'), { class: 'plain' })),
    ],
  };
}

export function favourites(ctx) {
  const { rows, without } = bestFavourites(ctx.data.offers, ctx.settings, ctx.today);
  return {
    title: 'Všetky obľúbené',
    content: [
      h('p', null, rows.length > 0
        ? 'Ku každej potravine ukazujeme najvýhodnejšiu ponuku z vašich obchodov.'
        : 'Na vaše obľúbené potraviny dnes nie je vo vašich obchodoch žiadna ponuka.'),
      rows.length > 0 && longRows(rows, rowOptions(ctx), ctx.memory, 'fav', { first: 20 }),
      missingFoods(ctx, without),
      linkButton('Zmeniť obľúbené', 'heart', link('zmena'), { class: 'quiet wide' }),
    ],
  };
}

export function best(ctx) {
  const { data, memory, settings, today } = ctx;
  const results = h('div', null);
  function show() {
    const offers = bestToday(data.offers.filter((offer) => inPeriod(offer, memory.period, today)), settings, today);
    results.replaceChildren(offers.length > 0
      ? longRows(offers, { ...rowOptions(ctx), showOld: true }, memory, 'best')
      : h('p', { role: 'status' }, NOTHING_IN_PERIOD));
  }
  show();
  return {
    title: 'Najlepšie akcie dnes',
    content: [
      h('p', null, 'Najväčšie zľavy z pôvodnej ceny vo vašich obchodoch. Z každej potraviny jedna ponuka.'),
      periodField(memory, show),
      results,
    ],
  };
}

const RANKINGS = [
  ['kg', 'Cena za kilogram'], ['l', 'Cena za liter'], ['ks', 'Cena za kus'],
  ['none', 'Bez jednotkovej ceny'], ['future', 'Začne platiť neskôr'],
];

function forgetRows(memory) {
  for (const [key] of RANKINGS) {
    delete memory[key];
    delete memory[`x-${key}`];
  }
  delete memory.best;
}

/** A labelled list of choices, the same everywhere. */
const selectField = (id, label, options, chosen, onchange) => h('div', { class: 'field' },
  h('label', { for: id }, label),
  h('div', { class: 'select' },
    h('select', { id, onchange: (event) => onchange(event.target.value) },
      options.map((option) => h('option', { value: option.id, selected: option.id === chosen }, option.name))),
    icon('more')));

const periodField = (memory, show) => selectField('period', 'Ktoré ponuky', PERIODS, memory.period ?? 'vsetky', (value) => {
  forgetRows(memory);
  memory.period = value;
  show();
});
/**
 * The second choice after the food: milk 1,5 % or 3,5 %, meat without bone. Nothing when all its offers are alike.
 * Another food forgets the kind.
 */
function kindField(offers, foodId, memory, show) {
  if (memory.kindOf !== foodId) {
    memory.kindOf = foodId;
    memory.kind = '';
  }
  const kinds = kindChoices(offers, foodId);
  if (!kinds.some((kind) => kind.id === memory.kind)) memory.kind = '';
  return kinds.length > 0 && selectField('kind', 'Aký druh',
    [{ id: '', name: 'Všetky druhy' }, ...kinds], memory.kind, (value) => {
      forgetRows(memory);
      memory.kind = value;
      show();
    });
}
const ofKind = (offers, foodId, kind) => (kind ? offers.filter((offer) => kindsOf(offer, foodId).includes(kind)) : offers);
const fill = (box, node) => box.replaceChildren(...(node ? [node] : []));

const NOTHING_IN_PERIOD = 'Takéto ponuky tu teraz nie sú. Vyberte „Všetky ponuky“.';

/** Separate headed rankings used by the category and the search. */
function rankings(offers, ctx, others = false) {
  const ranked = rankByUnit(offers, ctx.settings, ctx.today);
  const blocks = RANKINGS.filter(([key]) => ranked[key].length > 0).map(([key, title]) => {
    const note = key === 'none' ? h('p', null, 'Pri týchto ponukách nevieme cenu za kilogram, liter ani kus.')
      : key !== 'future' && ranked[key].length > 1 ? h('p', null, 'Od najlacnejšej.') : null;
    return section(others ? `Ďalšie nájdené: ${title.toLowerCase()}` : title, note,
      longRows(ranked[key], rowOptions(ctx), ctx.memory, others ? `x-${key}` : key));
  });
  const count = RANKINGS.reduce((sum, [key]) => sum + ranked[key].length, 0);
  return { blocks, count };
}

export function category(ctx) {
  const { data, settings, memory, route } = ctx;
  const group = data.groups.find((entry) => entry.id === route.id);
  if (!group) return notFound();
  const mine = data.offers.filter((offer) => offer.validTo >= ctx.today && settings.shops.includes(offer.shop)
    && (offer.group === group.id || offer.foods.some((id) => data.foodById.get(id)?.group === group.id)));
  const present = new Set(mine.flatMap((offer) => offer.foods));
  const foods = data.foods.filter((food) => food.group === group.id && present.has(food.id))
    .sort((a, b) => a.name.localeCompare(b.name, 'sk'));
  const results = h('div', null);
  const kinds = h('div', { class: 'kinds' });
  // A group with one food needs no choice of food, but its kinds are still useful.
  const wantedFood = () => (foods.length === 1 ? foods[0].id : foods.find((food) => food.id === memory.food)?.id ?? null);
  const ofFood = () => {
    const wanted = wantedFood();
    return wanted ? mine.filter((offer) => offer.foods.includes(wanted)) : mine;
  };
  const showKinds = () => fill(kinds, wantedFood() && kindField(ofFood(), wantedFood(), memory, show));

  function show() {
    const { blocks } = rankings(ofKind(ofFood(), wantedFood(), memory.kind)
      .filter((offer) => inPeriod(offer, memory.period, ctx.today)), ctx);
    results.replaceChildren(...(blocks.length > 0 ? blocks : [h('p', { role: 'status' }, NOTHING_IN_PERIOD)]));
  }
  const select = foods.length > 1 && selectField('food', 'Ktorá potravina',
    [{ id: '', name: 'Všetky potraviny' }, ...foods], memory.food ?? '', (value) => {
      forgetRows(memory);
      memory.food = value;
      memory.kind = '';
      showKinds();
      show();
    });
  showKinds();
  show();
  return {
    title: group.name,
    content: mine.length === 0
      ? [h('p', null, 'V tejto skupine teraz nie je vo vašich obchodoch žiadna ponuka. Skúste inú skupinu potravín.')]
      : [
        settings.shops.length < SHOPS.length
          && h('p', null, `Vaše obchody: ${settings.shops.map(shopName).join(', ')}.`),
        select, kinds, periodField(memory, show), results],
  };
}

/** General words offered as buttons; search.js knows which foods they mean. */
const SEARCH_GROUPS = [['Ovocie', 'ovocie-zelenina'], ['Zelenina', 'ovocie-zelenina'], ['Mäso', 'maso-udeniny'], ['Ryby', 'maso-udeniny'],
  ['Údeniny', 'maso-udeniny'], ['Mliečne výrobky', 'mliecne-vajcia'], ['Pečivo', 'pecivo'], ['Nápoje', 'napoje'], ['Sladkosti', 'ostatne']];

export function searching(ctx) {
  const { data, memory, settings } = ctx;
  memory.shops ??= [...settings.shops];
  const results = h('div', null);
  const kinds = h('div', { class: 'kinds' });
  const status = h('p', { class: 'found', role: 'status', id: 'found', tabindex: '-1' });

  function show() {
    const query = memory.query ?? '';
    const food = namedFood(data.foods, query);
    if (!query.trim()) {
      status.textContent = 'Napíšte názov potraviny alebo stlačte jednu z týchto:';
      delete kinds.dataset.key;
      fill(kinds, null);
      results.replaceChildren(suggestions());
      return;
    }
    if (memory.shops.length === 0) {
      delete kinds.dataset.key;
      fill(kinds, null);
      status.textContent = 'Vyberte aspoň jeden obchod.';
      results.replaceChildren();
      return;
    }
    const empty = shopsWithout(data.offers, memory.shops, ctx.today);
    if (empty.length === memory.shops.length) {
      delete kinds.dataset.key;
      fill(kinds, null);
      status.textContent = `${emptyShopsText(empty)} Vyberte aj iný obchod.`;
      results.replaceChildren();
      return;
    }
    const usable = (offer) => offer.validTo >= ctx.today && memory.shops.includes(offer.shop);
    const found = search(data.index, query).filter(usable);
    const category = food ? null : namedCategory(query);
    const meant = food ? foodsMeant(food) : category ?? [];
    const all = data.offers.filter((offer) => usable(offer) && offer.foods.some((id) => meant.includes(id)));
    // The open list of kinds stays as it is while he only changes the kind or the week.
    const key = `${query} ${memory.shops}`;
    if (kinds.dataset.key !== key) {
      kinds.dataset.key = key;
      fill(kinds, food && kindField(all, food.id, memory, show));
    }
    const now = (offers) => offers.filter((offer) => inPeriod(offer, memory.period, ctx.today));
    const chosen = Boolean(food && memory.kind);
    const wanted = now(ofKind(all, food?.id, chosen ? memory.kind : ''));
    const hits = now(found);
    const { blocks, count } = wanted.length > 0 || chosen ? rankings(wanted, ctx) : rankings(hits, ctx);
    // After choosing a kind he wants only that kind, so nothing else is added below.
    // The same for a general word: "ovocie" shows fruit, not fruit tea.
    const others = wanted.length > 0 && !chosen && !category
      ? rankings(hits.filter((offer) => !wanted.includes(offer)), ctx, true) : { blocks: [], count: 0 };
    const total = count + others.count;
    status.textContent = total > 0
      ? `${foundText(total)}.`
      : (memory.period ?? 'vsetky') === 'vsetky' ? 'Nenašla sa žiadna ponuka. Skúste iné alebo kratšie slovo.' : NOTHING_IN_PERIOD;
    const similar = total === 0 && found.length === 0 ? similarNames(data.foods, query) : [];
    const guess = similar.length > 0 ? [h('p', null, h('strong', null, 'Mysleli ste toto?')),
      h('div', { class: 'suggest' }, similar.map((name) => pick(name, 'search')))] : [];
    results.replaceChildren(...guess, ...(empty.length > 0 ? [h('p', null, emptyShopsText(empty))] : []), ...blocks, ...others.blocks);
  }
  /** His favourite foods, or the most usual ones, so the page is never empty. */
  const pick = (name, iconName) => button(name, iconName, () => {
    input.value = name;
    memory.query = name;
    restart();
    window.scrollTo(0, 0);
    status.focus({ preventScroll: true });
  });
  function suggestions() {
    const ids = settings.foods.length > 0 ? settings.foods : ['maslo', 'chlieb', 'mlieko', 'vajcia', 'kava', 'jablka'];
    return h('div', { class: 'stack' },
      h('div', { class: 'suggest' }, ids.map((id) => data.foodById.get(id)).filter(Boolean).slice(0, 8)
        .map((food) => pick(food.name, food.group))),
      section('Celé skupiny', h('div', { class: 'suggest' }, SEARCH_GROUPS.map(([name, iconName]) => pick(name, iconName)))));
  }
  function restart() {
    forgetRows(memory);
    show();
  }
  const input = h('input', {
    id: 'query', type: 'text', inputmode: 'search', enterkeyhint: 'search', autocomplete: 'off', autocapitalize: 'none',
    spellcheck: 'false', maxlength: '60', value: memory.query ?? '',
    oninput: () => { memory.query = input.value; restart(); },
  });
  const form = h('form', {
    class: 'field',
    role: 'search',
    onsubmit: (event) => {
      event.preventDefault();
      memory.query = input.value;
      show();
      status.focus({ preventScroll: true });
      status.scrollIntoView({ block: 'start' });
    },
  },
  h('label', { for: 'query' }, 'Čo hľadáte?'),
  input,
  h('button', { type: 'submit', class: 'button main wide' }, icon('search'), h('span', null, 'Hľadať')));

  const chosen = h('span', { class: 'button-note' });
  const tell = () => {
    const n = memory.shops.length;
    chosen.textContent = n === SHOPS.length ? 'Hľadá sa vo všetkých'
      : n === 0 ? 'Nie je vybratý žiadny' : memory.shops.map(shopName).join(', ');
  };
  tell();
  const filter = h('details', { open: Boolean(memory.filterOpen), ontoggle: (event) => { memory.filterOpen = event.target.open; } },
    h('summary', { class: 'button quiet wide' }, icon('shop'), h('span', null, 'Vybrať obchody', chosen), icon('more')),
    h('fieldset', { class: 'shops-filter' },
    h('legend', { class: 'sr' }, 'V ktorých obchodoch'),
    SHOPS.map((shop) => choice({
      label: shop.name,
      id: `f-${shop.id}`,
      checked: memory.shops.includes(shop.id),
      onchange: (event) => {
        memory.shops = SHOPS.map((s) => s.id)
          .filter((id) => (id === shop.id ? event.target.checked : memory.shops.includes(id)));
        tell();
        restart();
      },
    }))));
  show();
  return { title: 'Hľadať', content: [form, filter, kinds, periodField(memory, show), status, results] };
}

function addBlock(offer, ctx) {
  const box = h('div', { class: 'stack' });
  const open = () => linkButton('Otvoriť nákupný zoznam', 'list', link('zoznam'), { class: 'quiet wide' });
  const added = () => h('p', { class: 'added', tabindex: '-1' }, icon('check'), h('span', null, 'Je v nákupnom zozname'));
  if (hasOffer(ctx.list, offer.id)) {
    box.append(added(), open());
  } else {
    box.append(button('Pridať do zoznamu', 'plus', () => {
      ctx.changeList((items) => addOffer(items, offer));
      const line = added();
      line.classList.add('fresh');
      box.replaceChildren(line, open());
      line.focus({ preventScroll: true });
    }, { class: 'main wide' }));
  }
  return box;
}

export function offerPage(ctx) {
  const offer = ctx.data.offerById.get(ctx.route.id);
  if (!offer) {
    return {
      title: 'Ponuka skončila',
      content: [h('p', null, 'Táto ponuka už nie je medzi aktuálnymi cenami. Skúste potravinu vyhľadať znova.'),
        linkButton('Hľadať potraviny', 'search', link('hladat'), { class: 'main wide' })],
    };
  }
  const { today, settings } = ctx;
  const status = dayStatus(offer, today);
  const detail = nameDetail(offer);
  const past = history(offer.history);
  const cut = percent(offer);
  const leaflet = safeLink(offer.leafletUrl);
  const shop = shopName(offer.shop);
  return {
    title: offer.name,
    content: [
      offer.picture && picture(offer, 'full'),
      h('p', { class: 'offer-head' }, shopLabel(offer.shop), detail && h('span', null, detail)),
      h('p', { class: 'plate huge' },
        h('span', { class: 'sr' }, 'Cena '), price(offer.price)),
      h('ul', { class: 'facts' },
        offer.unitPrice
          ? h('li', { class: 'unit-line' }, unitPrice(offer.unitPrice))
          : h('li', null, fact('info', 'Cenu za kilogram, liter ani kus nevieme')),
        offer.originalPrice && h('li', null,
          `Pôvodná cena ${price(offer.originalPrice)}${cut > 0 ? `, zľava ${cut}\u00a0%` : ''}`),
        saving(offer) > 0 && h('li', null, h('span', { class: 'saving' }, `O ${price(saving(offer))} lacnejšie ako pôvodne`)),
        h('li', null, fact(status === 'expired' ? 'warning' : 'calendar', validity(offer, today), status !== 'current')),
        conditions(offer, settings.cards, shop).map((c) => h('li', null, fact(c.icon, c.text, true))),
        past && h('li', null, fact(past.icon, [h('strong', null, past.title), h('br'), past.detail])),
        offer.conditions.card && CARD_MINIMUM[offer.shop] && h('li', null, fact('info', CARD_MINIMUM[offer.shop])),
        offer.shop === 'coop' && h('li', null, fact('info', COOP_NOTE))),
      status !== 'expired' && addBlock(offer, ctx),
      h('div', { class: 'stack' },
        speechButton(() => offerSentences(offer, { today: ctx.today, cards: settings.cards, shopName: shop })),
        leaflet && h('a', {
          class: 'button quiet wide', href: leaflet.href, target: '_blank', rel: 'noopener noreferrer',
        }, icon('leaflet'), h('span', null, 'Pozrieť leták',
          h('span', { class: 'button-note' }, `Otvorí sa stránka s letákom na ${leaflet.hostname}`)))),
    ],
  };
}

export function notFound() {
  return {
    title: 'Táto stránka tu nie je',
    content: [h('p', null, 'Nič sa nepokazilo. Stlačte Domov a pokračujte odtiaľ.')],
  };
}

