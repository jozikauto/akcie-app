// Ordinary Slovak dishes and their main ingredients (food ids). Only an idea for cooking, not a recipe.
import { bestForFood } from './rank.js';

const DISHES = [
  ['Zemiaková polievka', ['zemiaky', 'mrkva', 'zeler', 'cibula']],
  ['Bryndzové halušky', ['zemiaky', 'polohruba-muka', 'bryndza', 'slanina']],
  ['Kapustnica', ['kysla-kapusta', 'klobasa', 'udene-maso', 'cibula']],
  ['Bravčový rezeň so zemiakmi', ['bravcove-stehno', 'vajcia', 'struhanka', 'zemiaky']],
  ['Kurací vývar s rezancami', ['kura', 'mrkva', 'zeler', 'cestoviny']],
  ['Šošovicová polievka s párkom', ['sosovica', 'mrkva', 'cibula', 'parky']],
  ['Palacinky s džemom', ['hladka-muka', 'vajcia', 'mlieko', 'dzem']],
  ['Praženica s cibuľou', ['vajcia', 'cibula', 'slanina', 'chlieb']],
  ['Kuracie stehná s ryžou', ['kuracie-stehna', 'ryza', 'cibula']],
  ['Fazuľová polievka s klobásou', ['fazula', 'klobasa', 'mrkva', 'cibula']],
  ['Cestoviny s tvarohom a slaninou', ['cestoviny', 'tvaroh', 'slanina', 'kysla-smotana']],
];
export const DISH_FOODS = [...new Set(DISHES.flatMap(([, foods]) => foods))];

/** Dishes whose ingredients are all on offer for him, other ones each day. */
export function dishesToday(offers, settings, today, count = 3) {
  const best = new Map(DISH_FOODS.map((food) => [food, bestForFood(food, offers, settings, today)]));
  const ready = DISHES.filter(([, foods]) => foods.every((food) => best.get(food)))
    .map(([name, foods]) => ({ name, parts: foods.map((food) => ({ food, offer: best.get(food) })) }));
  const start = ready.length > 0 ? Math.floor(Date.parse(today) / 86400000) % ready.length : 0;
  return [...ready.slice(start), ...ready.slice(0, start)].slice(0, count);
}
