// First setup and settings. Both use the same questions.
import { SHOPS, SHOP_IDS, shopName } from './data.js';
import { SETUP_STEPS, link } from './router.js';
import { plural, price } from './format.js';
import { NAME_LENGTH, TEXT_SIZES, toggled } from './settings.js';
import { button, choice, h, icon, linkButton, notice, section } from './ui.js';

function nameField(ctx) {
  return h('div', { class: 'field' },
    h('label', { for: 'name' }, 'Meno alebo oslovenie'),
    h('input', {
      id: 'name', type: 'text', maxlength: String(NAME_LENGTH), autocomplete: 'off', value: ctx.settings.name,
      oninput: (event) => ctx.changeSettings({ name: event.target.value }),
    }),
    h('p', null, 'Ukáže sa iba v pozdrave. Môžete ho nechať prázdne.'));
}

function shopChoices(ctx, onchange) {
  const hint = h('p', { role: 'status', class: 'hint' });
  return h('div', { class: 'choices' }, SHOPS.map((shop) => choice({
    label: shop.name,
    id: `s-${shop.id}`,
    checked: ctx.settings.shops.includes(shop.id),
    onchange: (event) => {
      const next = toggled(ctx.settings.shops, shop.id, event.target.checked);
      if (next.length === 0) {
        event.target.checked = true;
        hint.textContent = 'Aspoň jeden obchod musí zostať vybratý.';
        return;
      }
      hint.textContent = '';
      ctx.changeSettings({ shops: next });
      onchange?.();
    },
  })), hint);
}

const cardChoices = (ctx) => h('div', { class: 'choices' },
  SHOP_IDS.filter((id) => ctx.settings.shops.includes(id)).map((id) => choice({
    label: `Mám kartu ${shopName(id)}`,
    id: `c-${id}`,
    checked: ctx.settings.cards.includes(id),
    onchange: (event) => ctx.changeSettings({ cards: toggled(ctx.settings.cards, id, event.target.checked) }),
  })));

function foodChoices(ctx) {
  if (!ctx.data) return h('p', null, 'Potraviny sa ukážu, keď sa načítajú ceny.');
  return h('div', { class: 'food-groups' }, ctx.data.groups.map((group) => {
    const foods = ctx.data.foods.filter((food) => food.group === group.id)
      .sort((a, b) => a.name.localeCompare(b.name, 'sk'));
    if (foods.length === 0) return null;
    const count = h('span', { class: 'button-note' });
    const tell = () => {
      const n = foods.filter((food) => ctx.settings.foods.includes(food.id)).length;
      count.textContent = n === 0 ? 'Nič nie je vybraté'
        : `${plural(n, 'Vybratá', 'Vybraté', 'Vybratých')} ${n}\u00a0${plural(n, 'potravina', 'potraviny', 'potravín')}`;
    };
    tell();
    return h('details', null,
      h('summary', { class: 'button quiet wide' }, icon(group.id), h('span', null, group.name, count), icon('more')),
      h('div', { class: 'choices' }, foods.map((food) => choice({
        label: food.name,
        id: `p-${food.id}`,
        checked: ctx.settings.foods.includes(food.id),
        onchange: (event) => {
          ctx.changeSettings({ foods: toggled(ctx.settings.foods, food.id, event.target.checked) });
          tell();
        },
      }))));
  }));
}

const sizeChoices = (ctx) => h('div', null,
  h('div', { class: 'choices', role: 'radiogroup', 'aria-label': 'Veľkosť písma' }, TEXT_SIZES.map((size) => choice({
    type: 'radio', name: 'size', label: size.name, value: size.id, id: `v-${size.id}`,
    checked: ctx.settings.textSize === size.id,
    onchange: () => ctx.changeSettings({ textSize: size.id }),
  }))),
  h('p', null, 'Ukážka, ako bude vyzerať ponuka:'),
  h('div', { class: 'rows preview' }, h('div', { class: 'row' },
    h('span', { class: 'row-text' }, h('span', { class: 'row-name' }, 'Maslo'), h('span', null, '250 g')),
    h('span', { class: 'plate' }, price(1.05)))));

const STEPS = [
  {
    title: 'Ako vás máme oslovovať?',
    body: (ctx) => [h('p', null, 'Otázok je päť. Odpovede zostanú iba v tomto telefóne a neskôr sa dajú zmeniť.'), nameField(ctx)],
  },
  { title: 'Kde nakupujete?', body: (ctx) => [h('p', null, 'Vyberte svoje obchody.'), shopChoices(ctx)] },
  {
    title: 'Máte kartu obchodu?',
    body: (ctx) => [h('p', null, 'Niektoré ceny platia iba s kartou. Ak žiadnu nemáte, nechajte všetko prázdne.'), cardChoices(ctx)],
  },
  {
    title: 'Čo často kupujete?',
    body: (ctx) => [h('p', null, 'Stlačte skupinu a vyberte potraviny. Ich najlepšie ceny uvidíte hneď na začiatku.'), foodChoices(ctx)],
  },
  { title: 'Aké veľké má byť písmo?', body: (ctx) => [sizeChoices(ctx)] },
];

export function setup(ctx) {
  const { step } = ctx.route;
  const last = step === SETUP_STEPS;
  return {
    title: STEPS[step - 1].title,
    nav: step > 1 ? 'back' : false,
    content: [
      h('p', { class: 'step' }, `Otázka ${step} z ${SETUP_STEPS}`),
      STEPS[step - 1].body(ctx),
      last
        ? button('Hotovo', 'check', () => ctx.finishSetup(), { class: 'main wide' })
        : linkButton('Ďalej', 'next', link('uvod', step + 1), { class: 'main wide' }),
    ],
  };
}

function overview({ settings, data }) {
  const foods = settings.foods.map((id) => data?.foodById.get(id)?.name).filter(Boolean);
  const names = (ids) => (ids.length > 0 ? ids.map(shopName).join(', ') : 'žiadne');
  const pairs = [
    ['Meno', settings.name || 'nevyplnené'],
    ['Obchody', names(settings.shops)],
    ['Karty obchodov', names(settings.cards)],
    ['Obľúbené potraviny', foods.length > 0 ? foods.join(', ') : 'žiadne'],
    ['Veľkosť písma', TEXT_SIZES.find((size) => size.id === settings.textSize).name],
  ];
  return h('dl', { class: 'overview' }, pairs.map(([term, value]) => h('div', null, h('dt', null, term), h('dd', null, value))));
}

export function settingsPage(ctx) {
  return {
    title: 'Nastavenia',
    content: [
      h('p', null, 'Tu vidíte, ako je aplikácia nastavená. Kým nestlačíte „Zmeniť nastavenia“, nič sa nezmení.'),
      overview(ctx),
      linkButton('Zmeniť nastavenia', 'settings', link('zmena'), { class: 'main wide' }),
    ],
  };
}

function eraseBlock(ctx) {
  const box = h('div', { class: 'stack' });
  function ask() {
    const no = button('Nie, ponechať', 'back', start, { class: 'main wide' });
    box.replaceChildren(
      notice('warning', 'warn', h('p', null, h('strong', null, 'Naozaj vymazať všetky údaje?')),
        h('p', null, 'Vymaže sa meno, všetky nastavenia aj nákupný zoznam. Vrátiť sa to nedá.')),
      no,
      button('Áno, vymazať všetko', 'trash', () => {
        ctx.eraseAll();
        const done = h('p', { tabindex: '-1' }, 'Vaše údaje sú vymazané.');
        ctx.replaceContent('Údaje sú vymazané',
          [done, linkButton('Nastaviť znova', 'settings', link('uvod', 1), { class: 'main wide' })]);
      }, { class: 'quiet wide' }));
    no.focus({ preventScroll: true });
  }
  function start(event) {
    const first = button('Vymazať všetky moje údaje', 'trash', ask, { class: 'quiet wide' });
    box.replaceChildren(first);
    if (event) first.focus({ preventScroll: true });
  }
  start();
  return box;
}

export function changePage(ctx) {
  const cards = h('div', null, cardChoices(ctx));
  return {
    title: 'Zmeniť nastavenia',
    bottomNav: true,
    content: [
      h('p', null, 'Každá zmena sa uloží hneď. Zostane iba v tomto telefóne.'),
      section('Meno', nameField(ctx)),
      section('Obchody', h('p', null, 'Vyberte obchody, v ktorých nakupujete.'),
        shopChoices(ctx, () => cards.replaceChildren(cardChoices(ctx)))),
      section('Karty obchodov', h('p', null, 'Označte iba karty, ktoré naozaj máte.'), cards),
      section('Obľúbené potraviny', h('p', null, 'Stlačte skupinu a vyberte potraviny.'), foodChoices(ctx)),
      section('Veľkosť písma', sizeChoices(ctx)),
      section('Vymazanie údajov', eraseBlock(ctx)),
    ],
  };
}
