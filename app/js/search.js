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
  const key = (text) => plain(text).split(' ').map(stem).join(' ');
  const wanted = key(query);
  return wanted ? foods.find((food) => key(food.name) === wanted) ?? null : null;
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
