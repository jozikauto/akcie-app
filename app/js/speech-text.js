// Turns an offer into sentences that a Slovak voice reads naturally.
import { MONTHS, dayParts, genitiveWeekday } from './dates.js';
import { CARD_MINIMUM, CARD_UNKNOWN, COOP_NOTE, STATE_SOURCE, brandAndSize, conditions, dayStatus, plural } from './format.js';

const SMALL = ['nula', 'jeden', 'dva', 'tri', 'štyri', 'päť', 'šesť', 'sedem', 'osem', 'deväť', 'desať',
  'jedenásť', 'dvanásť', 'trinásť', 'štrnásť', 'pätnásť', 'šestnásť', 'sedemnásť', 'osemnásť', 'devätnásť'];
const TENS = ['', '', 'dvadsať', 'tridsať', 'štyridsať', 'päťdesiat', 'šesťdesiat', 'sedemdesiat',
  'osemdesiat', 'deväťdesiat'];
const ORDINALS = ['', 'prvého', 'druhého', 'tretieho', 'štvrtého', 'piateho', 'šiesteho', 'siedmeho',
  'ôsmeho', 'deviateho', 'desiateho', 'jedenásteho', 'dvanásteho', 'trinásteho', 'štrnásteho',
  'pätnásteho', 'šestnásteho', 'sedemnásteho', 'osemnásteho', 'devätnásteho', 'dvadsiateho'];

/** gender: "m" jeden/dva, "n" jedno/dve, "f" jedna/dve */
export function numberWords(n, gender = 'm') {
  if (n === 1) return { m: 'jeden', n: 'jedno', f: 'jedna' }[gender];
  if (n === 2) return gender === 'm' ? 'dva' : 'dve';
  if (n < 20) return SMALL[n];
  if (n < 100) return TENS[Math.floor(n / 10)] + (n % 10 ? SMALL[n % 10] : '');
  if (n < 1000) {
    const hundreds = Math.floor(n / 100);
    const head = hundreds === 1 ? '' : hundreds === 2 ? 'dve' : SMALL[hundreds];
    return `${head}sto${n % 100 ? numberWords(n % 100) : ''}`;
  }
  return String(n);
}

export function priceWords(value) {
  const total = Math.round(value * 100 + 1e-7);
  const euros = Math.floor(total / 100);
  const cents = total % 100;
  const euroText = `${numberWords(euros, 'n')} ${plural(euros, 'euro', 'eurá', 'eur')}`;
  const centText = `${numberWords(cents)} ${plural(cents, 'cent', 'centy', 'centov')}`;
  if (euros === 0) return centText;
  return cents === 0 ? euroText : `${euroText} a ${centText}`;
}

export function dayWords(day) {
  const { date, month } = dayParts(day);
  const ordinal = date <= 20 ? ORDINALS[date]
    : date === 30 ? 'tridsiateho'
      : `${date > 30 ? 'tridsiateho' : 'dvadsiateho'} ${ORDINALS[date % 10]}`;
  return `${genitiveWeekday(day)} ${ordinal} ${MONTHS[month - 1]}`;
}

// one, few, many, after a decimal number, gender
const UNITS = {
  kg: ['kilogram', 'kilogramy', 'kilogramov', 'kilogramu', 'm'],
  g: ['gram', 'gramy', 'gramov', 'gramu', 'm'],
  l: ['liter', 'litre', 'litrov', 'litra', 'm'],
  ml: ['mililiter', 'mililitre', 'mililitrov', 'mililitra', 'm'],
  ks: ['kus', 'kusy', 'kusov', 'kusa', 'm'],
  '%': ['percento', 'percentá', 'percent', 'percenta', 'n'],
};

/** "6 × 1,5 l" -> "šesť krát 1,5 litra" */
export function amountWords(text) {
  return text
    .replace(/(\d+)\s*[–-]\s*(?=\d+\s*(?:kg|ml|ks|g|l)(?![\p{L}\d]))/giu, (_, n) => `${numberWords(Number(n))} až `)
    .replace(/(\d+)\s*[×x]\s*(?=\d)/gi, (_, n) => `${numberWords(Number(n))} krát `)
    .replace(/(\d+)(?:[.,](\d+))?\s*(kg|ml|ks|g|l|%)(?![\p{L}\d])/giu, (_, whole, part, unit) => {
      const [one, few, many, decimal, gender] = UNITS[unit.toLowerCase()];
      if (part && Number(part) !== 0) return `${whole},${part} ${decimal}`;
      const n = Number(whole);
      return `${numberWords(n, gender)} ${plural(n, one, few, many)}`;
    });
}

const PER = { kg: 'kilogram', l: 'liter', ks: 'kus' };

/** Short sentences, spoken one after another. */
export function offerSentences(offer, { today, cards, shopName }) {
  const out = [];
  const say = (text) => out.push(/[.!?]$/.test(text) ? text : `${text}.`);
  say([offer.name, ...brandAndSize(offer)].map(amountWords).join(', '));
  say(`Obchod ${shopName}`);
  say(`Cena ${priceWords(offer.price)}`);
  if (offer.unitPrice) say(`Cena za ${PER[offer.unitPrice.per]}: ${priceWords(offer.unitPrice.price)}`);
  if (offer.originalPrice) say(`Pôvodná cena ${priceWords(offer.originalPrice)}`);

  const status = dayStatus(offer, today);
  if (status === 'expired') say(`Táto ponuka už neplatí. Platila do ${dayWords(offer.validTo)}`);
  else if (status === 'future') say(`Platí od ${dayWords(offer.validFrom)} do ${dayWords(offer.validTo)}`);
  else if (offer.validTo === today) say('Platí už iba dnes');
  else say(`Platí do ${dayWords(offer.validTo)}`);

  for (const { text } of conditions(offer, cards, shopName)) {
    say(text.replace(/(\d+)\s*kusov/, (_, n) => `${GENITIVE[n] ?? n} kusov`));
  }
  if (offer.history) {
    const title = { lower: 'Lacnejšie ako naposledy', higher: 'Drahšie ako naposledy' }[offer.history.direction]
      ?? 'Rovnaká cena ako naposledy';
    say(`${title}. Naposledy to bolo ${priceWords(offer.history.previousPrice)}`);
  }
  if (offer.conditions.card && CARD_MINIMUM[offer.shop]) say(CARD_MINIMUM[offer.shop].replace('20\u00a0€', 'dvadsať eur'));
  if (offer.source === STATE_SOURCE) say(CARD_UNKNOWN);
  if (offer.shop === 'coop') say(COOP_NOTE);
  return out;
}

const GENITIVE = {
  2: 'dvoch', 3: 'troch', 4: 'štyroch', 5: 'piatich', 6: 'šiestich', 7: 'siedmich', 8: 'ôsmich',
  9: 'deviatich', 10: 'desiatich', 12: 'dvanástich',
};

/** A Slovak voice, one stored in the phone first; null when there is none. */
export function pickVoice(voices) {
  const slovak = voices.filter((voice) => /^sk([-_]|$)/i.test(voice.lang ?? ''));
  return slovak.find((voice) => voice.localService) ?? slovak[0] ?? null;
}
