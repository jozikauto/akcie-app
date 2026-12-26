// Shopping list.
import { shopName } from './data.js';
import { conditions, dayStatus, itemsCount, price, unitPrice, validity } from './format.js';
import { MOST_PIECES, OWN_LENGTH, addOwn, groupByShop, listSaving, listText, listTotal, pieces, removeItems, restoreItems, setDone, setPieces } from './list.js';
import { bestForFood } from './rank.js';
import { link } from './router.js';
import { namedFood } from './search.js';
import { button, choice, fact, h, icon, linkButton, nameDetail, picture, shopLabel } from './ui.js';

const itemName = (item) => item.own ?? item.offer.name;

export function shoppingList(ctx) {
  const box = h('div', null);
  const status = h('p', { class: 'sr', role: 'status' });
  let removed = []; // the last removal, for "Vrátiť späť"

  function remove(keys) {
    const result = removeItems(ctx.list, keys);
    ctx.changeList((items) => removeItems(items, keys).items);
    removed = result.removed;
    show();
    box.querySelector('.undo button')?.focus({ preventScroll: keys.length === 1 });
  }

  function undoRow() {
    const text = removed.length === 1
      ? `Odstránené: ${itemName(removed[0].item)}`
      : `Odstránené: ${itemsCount(removed.length)}`;
    return h('li', { class: 'undo' }, h('p', null, text),
      button('Vrátiť späť', 'undo', () => {
        const back = removed;
        removed = [];
        ctx.changeList((items) => restoreItems(items, back));
        show();
        box.querySelector(`[id="${CSS.escape(`t-${back[0].item.key}`)}"]`)?.focus({ preventScroll: true });
      }, { class: 'main wide' }));
  }

  /** "maslo" written by hand: where it is cheapest today. */
  function tipFor(item) {
    const food = item.own && ctx.data && namedFood(ctx.data.foods, item.own);
    const offer = food && bestForFood(food.id, ctx.data.offers, ctx.settings, ctx.today);
    return offer && linkButton(`V akcii: ${shopName(offer.shop)}, ${price(offer.price)}`, 'tag', link('ponuka', offer.id), { class: 'quiet wide' });
  }

  /** Fewer, the number, more. The row stays where it is, so he can press again. */
  function counter(item) {
    let count = pieces(item);
    const number = h('span', { class: 'pieces-number', role: 'status' });
    const change = (by) => () => {
      count = Math.min(MOST_PIECES, Math.max(1, count + by));
      ctx.changeList((items) => setPieces(items, item.key, count));
      tell();
      summary();
    };
    const less = button('Menej', 'minus', change(-1), { 'aria-label': `Menej kusov: ${itemName(item)}` });
    const more = button('Viac', 'plus', change(1), { 'aria-label': `Viac kusov: ${itemName(item)}` });
    function tell() {
      number.textContent = `${count}×`;
      less.setAttribute('aria-disabled', String(count === 1));
      more.setAttribute('aria-disabled', String(count === MOST_PIECES));
    }
    tell();
    return h('div', { class: 'pieces' }, less, number, more);
  }

  const sent = h('p', { role: 'status' });
  async function send() {
    const text = listText(ctx.list, ctx.today);
    sent.textContent = '';
    try {
      if (navigator.share) await navigator.share({ text });
      else {
        await navigator.clipboard.writeText(text);
        sent.textContent = 'Zoznam je skopírovaný. Teraz ho môžete vložiť do správy.';
      }
    } catch (error) {
      if (error?.name !== 'AbortError') sent.textContent = 'Zoznam sa nepodarilo poslať. Skúste to znova.';
    }
  }

  function row(item) {
    const { offer } = item;
    const old = offer && dayStatus(offer, ctx.today) !== 'current';
    const detail = offer && nameDetail(offer);
    const tick = choice({
      id: `t-${item.key}`,
      checked: item.done,
      label: [h('span', { class: 'row-name' }, itemName(item)), detail && h('span', { class: 'block' }, detail)],
      onchange: (event) => {
        ctx.changeList((items) => setDone(items, item.key, event.target.checked));
        line.classList.toggle('done', event.target.checked);
        summary();
      },
    });
    const line = h('li', { class: item.done ? 'item done' : 'item' },
      h('div', { class: 'item-top' }, tick, offer && picture(offer)),
      offer && h('div', { class: 'item-price' },
        offer.unitPrice && h('span', null, unitPrice(offer.unitPrice)),
        h('span', { class: 'plate' }, price(offer.price))),
      offer && h('div', { class: 'item-facts' },
        old ? fact('warning', validity(offer, ctx.today), true) : h('span', null, validity(offer, ctx.today)),
        conditions(offer, ctx.settings.cards, shopName(offer.shop)).map((c) => fact(c.icon, c.text, c.missing))),
      tipFor(item),
      counter(item),
      button('Odstrániť', 'trash', () => remove([item.key]), {
        class: 'quiet', 'aria-label': `Odstrániť: ${itemName(item)}`,
      }));
    return line;
  }

  const top = h('div', null);
  const bulk = h('div', null);
  const sending = h('div', { class: 'stack' });
  function summary() {
    const done = ctx.list.filter((item) => item.done);
    const left = ctx.list.length - done.length;
    status.textContent = ctx.list.length === 0 ? '' : left === 0 ? 'Všetko je kúpené.' : `Ešte kúpiť: ${itemsCount(left)}.`;
    const less = listSaving(ctx.list, ctx.today);
    const total = listTotal(ctx.list, ctx.today);
    top.replaceChildren(...(ctx.list.length === 0 ? [] : [h('div', { class: left === 0 ? 'total all' : 'total' },
      icon(left === 0 ? 'check' : 'list'),
      h('div', null,
        h('p', { class: 'lead' }, left === 0 ? 'Výborne, všetko je kúpené' : `Ešte kúpiť: ${itemsCount(left)}`),
        total.priced > 0 && h('p', null, h('strong', null, `Spolu asi ${price(total.sum)}`),
          total.left > 0 ? `, bez položiek, pri ktorých nevieme platnú cenu (${total.left}).` : '.'),
        less >= 0.01 && h('p', null, `Ušetríte ${price(less)} oproti pôvodným cenám.`),
        (total.priced > 0 || less >= 0.01) && h('p', null, 'Počítame toľko kusov, koľko ste nastavili.')))]));
    sent.textContent = '';
    sending.replaceChildren(...(left > 0 && (navigator.share || navigator.clipboard)
      ? [button('Poslať zoznam rodine', 'send', send, { class: 'quiet wide' }), sent] : []));
    bulk.replaceChildren(...(done.length > 0
      ? [button('Odstrániť všetko kúpené', 'trash', () => remove(done.map((item) => item.key)), { class: 'quiet wide' })]
      : []));
  }

  function show() {
    // Removed items keep their place, so "Vrátiť späť" appears where he just pressed.
    const gone = new Set(removed.map(({ item }) => item.key));
    let undo = removed.length > 0 ? undoRow() : null;
    const groups = groupByShop(restoreItems(ctx.list, removed)).map(({ shop, items }) => {
      const rows = items.map((item) => {
        if (!gone.has(item.key)) return row(item);
        const place = undo;
        undo = null;
        return place;
      }).filter(Boolean);
      return rows.length > 0 && h('section', null,
        h('h2', null, shop ? shopLabel(shop) : 'Vlastné položky'),
        h('ul', { class: 'items' }, rows));
    }).filter(Boolean);
    box.replaceChildren(...(ctx.list.length === 0
      ? [h('p', null, 'Zoznam je prázdny. Pri ponuke stlačte „Pridať do zoznamu“ alebo sem napíšte vlastnú položku.')]
      : []), ...groups);
    summary();
  }

  const input = h('input', { id: 'own', type: 'text', maxlength: String(OWN_LENGTH), autocomplete: 'off', enterkeyhint: 'done' });
  const form = h('form', {
    class: 'field',
    onsubmit: (event) => {
      event.preventDefault();
      const text = input.value.trim();
      if (!text) {
        input.focus();
        return;
      }
      ctx.changeList((items) => addOwn(items, text, ctx.today));
      input.value = '';
      show();
      status.textContent = `Pridané: ${text}. ${status.textContent}`;
      input.focus({ preventScroll: true });
    },
  },
  h('label', { for: 'own' }, 'Pripísať vlastnú položku'),
  input,
  h('button', { type: 'submit', class: 'button quiet wide' }, icon('plus'), h('span', null, 'Pripísať')));

  show();
  return {
    title: 'Môj nákupný zoznam',
    content: [
      status, top, box, bulk, form, sending,
      ctx.data && linkButton('Hľadať potraviny', 'search', link('hladat'), { class: 'quiet wide' }),
    ],
  };
}
