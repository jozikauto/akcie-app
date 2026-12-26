// Search without accents and letter case, in the name, brand and food names.

export function plain(text) {
  return String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ').trim();
}

/** `more` gives further words of an offer, such as its kind. */
export function buildIndex(offers, foodById, more = () => '') {
  return offers.map((offer) => {
    const foods = offer.foods.map((id) => foodById.get(id)?.name ?? '').join(' ');
    return { offer, text: ` ${plain(`${offer.name} ${offer.brand ?? ''} ${foods} ${more(offer)}`)}` };
  });
}

/** Forms that the endings below cannot join. */
const SAME = {
  vajicka: 'vajcia', vajicko: 'vajcia', vajec: 'vajcia', vajce: 'vajcia', chleba: 'chlieb', chleby: 'chlieb',
  rohlik: 'rozky', rohliky: 'rozky', rozok: 'rozky', mineralka: 'mineralna', mineralky: 'mineralna',
  cukru: 'cukor', syrov: 'syr', masla: 'maslo', masa: 'maso', kurca: 'kura', kurciatko: 'kura', kuriatko: 'kura',
  zemiak: 'zemiaky', brambory: 'zemiaky', krumple: 'zemiaky', krumpli: 'zemiaky', salama: 'salam', oleja: 'olej', caju: 'caj',
};

/** "jablko" should also find "jablká", so a longer word is matched without its ending. */
function stem(typed) {
  const word = SAME[typed] ?? typed;
  const short = word.replace(/(?:ov|ok|[aeiouy]+)$/, '');
  return short.length >= 4 || (short.length === 3 && /[yeui]$/.test(word)) ? short : word;
}

/** The food whose whole name was typed: "maslo" means butter, not every buttery cake. */
export function namedFood(foods, query) {
  const wanted = wordsKey(query);
  return wanted ? foods.find((food) => wordsKey(food.name) === wanted) ?? null : null;
}

const FRUIT = ['jablka', 'banany', 'pomarance', 'mandarinky', 'citrony', 'hrozno', 'hrusky', 'slivky', 'jahody', 'broskyne', 'melon', 'kiwi'];
const VEGETABLES = ['zemiaky', 'mrkva', 'cibula', 'cesnak', 'paprika', 'paradajky', 'uhorka', 'kysla-kapusta', 'kapusta', 'karfiol',
  'brokolica', 'salat', 'sampinony', 'zeler', 'mrazena-zelenina'];
const POULTRY = ['kuracie-prsia', 'kuracie-stehna', 'kuracie-kridla', 'kura', 'morcacie-maso'];
const PORK = ['bravcove-plece', 'bravcove-stehno', 'bravcove-kare', 'krkovicka', 'bravcovy-bocik'];
const SMOKED = ['udene-maso', 'sunka', 'salama', 'klobasa', 'parky', 'slanina', 'pasteta'];
const FISH = ['kapor', 'losos', 'treska', 'tuniak', 'sardinky', 'rybie-prsty', 'treska-v-majoneze'];

/** General words and the foods they mean: "ovocie" finds apples although no offer says so. */
export const CATEGORIES = [
  { words: ['ovocie', 'fruit'], foods: FRUIT },
  { words: ['zelenina', 'vegetables'], foods: VEGETABLES },
  { words: ['ovocie a zelenina', 'ovocie zelenina'], foods: [...FRUIT, ...VEGETABLES] },
  { words: ['citrusy', 'citrusové ovocie'], foods: ['pomarance', 'mandarinky', 'citrony'] },
  { words: ['mäso', 'meat'], foods: [...POULTRY, ...PORK, 'hovadzie-maso', 'mlete-maso', 'udene-maso'] },
  { words: ['hydina', 'hydinové mäso'], foods: POULTRY },
  { words: ['bravčové mäso'], foods: PORK },
  { words: ['údeniny', 'údenina'], foods: SMOKED },
  { words: ['ryby', 'ryba', 'rýb', 'fish'], foods: FISH },
  { words: ['mliečne výrobky'], foods: ['trvanlive-mlieko', 'mlieko', 'maslo', 'eidam', 'gouda', 'mozzarella', 'bryndza', 'parenica',
    'syr', 'tvaroh', 'zakysane-mlieko', 'kefir', 'jogurt', 'kysla-smotana', 'smotana-na-slahanie', 'smotana-na-varenie'] },
  { words: ['pečivo'], foods: ['toastovy-chlieb', 'chlieb', 'rozky', 'zemla', 'bageta', 'vianocka', 'kolace'] },
  { words: ['nápoje', 'nápoj', 'pitie'], foods: ['mineralna-voda', 'dzus', 'sirup', 'caj', 'zrnkova-kava', 'instantna-kava', 'kava', 'kakao'] },
  { words: ['sladkosti'], foods: ['cokolada', 'oblatky', 'piskoty', 'kolace', 'zmrzlina'] },
];

const CHEESE = ['syr', 'eidam', 'gouda', 'mozzarella', 'bryndza', 'parenica'];

/** The foods meant by one food name. The source does not call every bryndza a cheese. */
export const foodsMeant = (food) => (food.id === 'syr' ? CHEESE : [food.id]);

const wordsKey = (text) => plain(text).split(' ').map(stem).join(' ');

/** The food ids of a general word such as "ovocie", or null. */
export function namedCategory(query) {
  const wanted = wordsKey(query);
  return wanted ? CATEGORIES.find(({ words }) => words.some((word) => wordsKey(word) === wanted))?.foods ?? null : null;
}

export function search(index, query) {
  const words = plain(query).split(' ').filter(Boolean);
  if (words.length === 0) return [];
  const starts = words.map((word) => ` ${stem(word)}`);
  let hits = index.filter((entry) => starts.every((word) => entry.text.includes(word)));
  if (hits.length === 0) {
    hits = index.filter((entry) => words.every((word) => entry.text.includes(word)));
  }
  return hits.map((entry) => entry.offer);
}

/** How many letters must be changed, added, left out or swapped with the next one. */
function mistakes(a, b) {
  let before = [];
  let row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i += 1) {
    const next = [i];
    for (let j = 1; j <= b.length; j += 1) {
      next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) next[j] = Math.min(next[j], before[j - 2] + 1);
    }
    before = row;
    row = next;
  }
  return row[b.length];
}

/** Food names and general words closest to a mistyped one, at most three. Only offered, never searched by themselves. */
export function similarNames(foods, query) {
  const typed = plain(query);
  if (typed.length < 3) return [];
  const allowed = typed.length >= 7 ? 2 : 1;
  const names = [...foods.map((food) => food.name), ...CATEGORIES.map(({ words }) => words[0][0].toUpperCase() + words[0].slice(1))];
  return names.map((name) => ({ name, far: mistakes(typed, plain(name)) })).filter(({ far }) => far > 0 && far <= allowed)
    .sort((a, b) => a.far - b.far).slice(0, 3).map(({ name }) => name);
}
