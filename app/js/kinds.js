// Kinds of one food: milk 1,5 % or 3,5 %, meat with or without bone.
// They are read only from the words of the source. A kind is never guessed: without it the offer is "other".
import { plain } from './search.js';

export const OTHER = 'ine';

const LACTOSE = ['Bez laktózy', /bezlaktoz|laktofree|lakto free|bez laktozy|delaktoz|delakto/];
const BONELESS = ['Bez kosti', /bez kost/];
const BONE = ['S kosťou', /s kostou/];
const COFFEE_DECAF = ['Bez kofeínu', /bezkofein|bez kofein|decaf/];
const CREAM = [
  ['Do 12 %', /\b1[0-2] pct/], ['Okolo 14 – 16 %', /\b1[4-6] pct/], ['20 % a viac', /\b2\d pct/], LACTOSE,
];
const MILK = [
  ['Nízkotučné 0,5 %', /\b0 5 pct|nizkotuc|odtucn/],
  ['Polotučné 1,5 %', /\b1 5 pct|polotuc/],
  ['Plnotučné 3,5 % a viac', /\b3 [5-9] pct|plnotuc/],
  LACTOSE,
];
const HARD_CHEESE = [
  ['Plátky', /platky/], ['Strúhaný', /struhan/], ['Tehla alebo blok', /tehla|blok\b/], ['Údený', /\buden/],
  ['30 % tuku', /\b30 pct/], ['45 % tuku', /\b45 pct/], ['48 – 50 % tuku', /\b(?:48|50) pct/], LACTOSE,
];

/**
 * Patterns are for text without accents and commas: "1,5 %" is "1 5 pct".
 * A string is the id of a narrower food: every sunflower oil is also a kind of oil.
 */
const KINDS = {
  jablka: [['Gala', /gala/], ['Evelina', /evelina/], ['Jonaprince', /jonaprince/], ['Smeralda', /smeralda/],
    ['Golden', /golden/], ['Červené', /cerven/], ['Zelené', /zelen/], ['Žlté', /zlt/]],
  pomarance: [['Červená dužina', /cerven/], ['Voľné', /voln/]],
  mandarinky: [['S listami', /list/], ['Voľné', /voln/], ['Klementínky', /klementin/]],
  hrozno: [['Biele', /biel/], ['Červené', /cerven/], ['Tmavé', /tmav/], ['Bez jadierok', /bezjadier|bez jadier/]],
  hrusky: [['Zelené', /zelen/], ['Žlté', /zlt/], ['Červené', /cerven/]],
  kiwi: [['Zelené', /zelen/], ['Zlaté', /gold|zlt|zlat/]],
  zemiaky: [['Žlté', /zlt/], ['Červené', /cerven/], ['Prané', /\bprane/], ['Neprané', /neprane/]],
  mrkva: [['Baby karotka', /baby|karotk/]],
  cibula: [['Žltá', /zlta/], ['Červená', /cerven/], ['Biela', /biela/], ['Lahôdková', /lahodk|jarn/]],
  cesnak: [['Biely', /biely/], ['Balený', /balen/]],
  paprika: [['Kápia', /kapia/], ['Biela', /biela/], ['Červená', /cerven/], ['Žltá', /zlta/], ['Zelená', /zelena/],
    ['Špicatá', /spicat/]],
  paradajky: [['Cherry', /cherry/], ['Kokteilové', /kokt/], ['Strapcové', /strapc|stonk/], ['Podlhovasté', /roma\b|podlhovast|oval/]],
  uhorka: [['Šalátová', /salat/], ['Mini', /mini/]],
  'kysla-kapusta': [['Biela', /biel/], ['Červená', /cerven/], ['Bez konzervantov', /bez konzerv/]],
  kapusta: [['Biela', /biela/], ['Červená', /cerven/], ['Pekinská', /pekin/], ['Kel', /\bkel/]],
  salat: [['Ľadový', /ladov/], ['Rímsky', /rimsk/], ['S korienkami', /korienk/]],
  zeler: [['Stopkatý', /stopk/], ['Buľvový', /bulv/]],
  'mrazena-zelenina': [['Hrášok', /hrasok/], ['Kukurica', /kukuric/], ['Špenát', /spenat/]],
  'kuracie-prsia': [['Rezne', /rezn/], ['Prsia', /prsia/]],
  'kuracie-stehna': [['Horné', /horn/], ['Dolné', /doln/], ['Celé', /cele/], ['Štvrte', /stvrt/], BONELESS],
  kura: [['Celé kurča', /kurca/], ['Bez drobkov', /bez drob/], ['Diely', /diely|stvrt/], ['Pečené', /pecen/]],
  'morcacie-maso': [['Prsia', /prsia/], ['Stehná', /stehn/], ['Morka', /\bmorka/], BONELESS],
  'bravcove-plece': [BONELESS, BONE],
  'bravcove-stehno': [BONELESS, BONE],
  'bravcove-kare': [BONELESS, BONE, ['Sušené', /susen/]],
  krkovicka: [BONELESS, BONE],
  'bravcovy-bocik': [BONELESS, BONE],
  'hovadzie-maso': [['Steaky', /steak/], ['Sviečková', /(?<!falosna )svieckov/], ['Falošná sviečková', /falosna/], ['Nožina', /nozina/],
    ['Zadné a stehno', /zadne|stehno/], ['Krk', /\bkrk/], ['Na guláš', /gulas/]],
  'mlete-maso': [['Bravčové', /bravcov/], ['Hovädzie', /hovadz/], ['Miešané', /miesan/], ['Kuracie a morčacie', /kurac|morcac/]],
  'udene-maso': [['Krkovička', /krkovick/], ['Karé', /\bkare/], ['Plece', /plece/], ['Koleno', /koleno/], ['Bok', /\bbok/], BONELESS],
  sunka: [['Bravčová', /bravcov/], ['Kuracia', /kurac/], ['Morčacia', /morcac/], ['Hovädzia', /hovadz/],
    ['Sušená', /susen/], ['Údená', /\buden/], ['Dusená', /dusen/], ['Od kosti', /od kosti/], ['Krájaná', /kraja/],
    ['Najvyššia kvalita', /najvyssej kvality/]],
  salama: [['Vysočina', /vysocin/], ['Malokarpatská', /malokarpat/], ['Lovecká', /loveck/], ['Šunková', /sunkov/],
    ['Jemná', /jemna/], ['Suchá', /sucha/], ['Chorizo', /chorizo/], ['Paprikáš', /paprikas/], ['Kuracia', /kurac/]],
  klobasa: [['Domáca', /domac/], ['Gazdovská', /gazdov/], ['Čabajská', /cabaj|csabai|caporsk/], ['Suchá', /sucha/],
    ['Údená', /\buden/], ['Neúdená alebo surová', /neuden|surova/], ['Do kapustnice', /kapustnic/], ['Sviatočná', /sviatocn|vianocn/],
    ['Z diviny', /divin|jelen/], ['Mangalica', /mangalic/]],
  parky: [['Bravčové', /bravcov/], ['Hydinové', /hydin|kurac|morcac/], ['Spišské', /spissk/], ['Viedenské', /viedensk/]],
  slanina: [['Anglická a bacon', /anglick|bacon/], ['Údená', /\buden/], ['Domáca a gazdovská', /domac|gazdov|sedliack|farmar/]],
  pasteta: [['Paštéta', /pastet/], ['Nátierka', /natierk/], ['Rastlinná', /rastlin/]],
  kapor: [['Podkovy', /podkov/], ['Polky', /polky/], ['Trup', /trup/], ['Porciovaný', /porcio/], ['Pitvaný', /pitvan/]],
  losos: [['Údený', /\buden/], ['Filety', /filet|file\b/], ['Podkovy', /podkov/]],
  'treska-v-majoneze': [['Exclusiv', /exklusiv|exclusiv/], ['Koktail', /kokt/]],
  treska: [['Filety', /filet|file\b/], ['Aljašská', /aljas/], ['Tmavá', /tmav/]],
  tuniak: [['V oleji', /oleji/], ['Vo vlastnej šťave', /vlastnej stave/], ['Steak', /steak/]],
  mlieko: [...MILK, ['Čerstvé', /cerstv/], ['Trvanlivé', 'trvanlive-mlieko'], ['Farmárske', /farmar/], ['Bio', /\bbio\b/]],
  'trvanlive-mlieko': MILK,
  maslo: [['82 % tuku', /\b82 pct/], ['83 % a viac', /\b8[3-9] pct/], ['Tradičné', /tradicn/], LACTOSE],
  vajcia: [['Veľkosť M', /\bm\b/], ['Veľkosť L', /\bl\b/], ['Podstielkové', /podstiel/], ['Z voľného výbehu', /volneho vybeh/]],
  eidam: HARD_CHEESE,
  gouda: HARD_CHEESE,
  mozzarella: [['Strúhaná', /struhan/], ['Mini guľôčky', /mini|perline/], ['Byvolia', /bufala|byvol/], ['Proteínová', /protein/], LACTOSE],
  bryndza: [['Ovčia', /ovcia/], ['Plnotučná', /plnotuc/], LACTOSE],
  parenica: [['Údená', /\buden/], ['Neúdená', /neuden/]],
  syr: [['Eidam', 'eidam'], ['Gouda', 'gouda'], ['Mozzarella', 'mozzarella'], ['Nite a korbáče', /\bnite|korbac/], ['Tavený a syrokrém', /taven|syrokrem/],
    ['Plesňový, hermelín', /plesn|hermelin|camembert/], ['Balkánsky', /balkan/], ['Cottage', /cottage/],
    ['Čerstvý a smotanový', /cerstvy syr|smotanovy syr/], ['Kozí a ovčí', /\bkozi|\bovci|goat|pecorino/],
    ['Obaľovaný a na panvicu', /obalovan|na panvicu/], ['Údený', /\buden/], ['Plátky', /platky/], ['Strúhaný', /struhan/],
    ['Parený', /\bpareny|ostiepok/], ['Salámový', /salamov/], LACTOSE],
  tvaroh: [['Hrudkovitý', /hrudkovit/], ['Jemný', /jemny/], ['Roztierateľný', /roztieratel/], ['Tučný', /\btucny/], ['Odtučnený', /odtucn/],
    ['Ochutený', /ochuten|prichut/], LACTOSE],
  'zakysane-mlieko': [['Biele', /biele/], ['Plnotučné', /plnotuc|3 6 pct/], ['Acidofilné', /acidofil/]],
  kefir: [['Smotanový', /smotan/], ['Ochutený', /ochuten/]],
  jogurt: [['Biely', /biel/], ['Smotanový', /smotan/], ['Grécky', /greck/], ['Ovocný a ochutený', /ovocn|ochuten|jahod|cokolad|cucoried|malin|vanil|visn|marhul/],
    ['Proteínový a skyr', /protein|skyr/], ['Nízkotučný', /nizkotuc/], LACTOSE],
  'kysla-smotana': CREAM,
  'smotana-na-slahanie': [['30 – 31 %', /\b3[01] pct/], ['33 %', /\b33 pct/], ['40 %', /\b40 pct/], ['V spreji', /sprej/], ['Trvanlivá', /trvanliv|uht/], LACTOSE],
  'smotana-na-varenie': [['10 %', /\b10 pct/], ['12 %', /\b12 pct/], ['Trvanlivá', /trvanliv|uht/], LACTOSE],
  'toastovy-chlieb': [['Svetlý', /svetl|psenicn/], ['Celozrnný', /celozrn/], ['Tmavý', /tmav/]],
  chlieb: [['Toastový', 'toastovy-chlieb'], ['Kváskový', /kvask/], ['Zemiakový', /zemiak/], ['Ražný a pšenično-ražný', /razn/], ['Celozrnný', /celozrn/],
    ['Tmavý', /tmav/], ['Konzumný', /konzumn/], ['Bez lepku', /bezlepk|bez lepku/], ['Krájaný', /krajan/]],
  bageta: [['Na dopečenie', /dopec/], ['Cesnaková', /cesnak/]],
  vianocka: [['S hrozienkami', /hrozien/], ['Škoricová', /skoric/]],
  kolace: [['Donuty a šišky', /donut|\bsisk/], ['Makové', /mak(?:ov|\b)/], ['Tvarohové', /tvaroh/], ['Ovocné', /jablk|jahod|malin|visn|marhul|pomaranc/],
    ['Čokoládové', /cokolad/], ['Škoricové', /skoric/]],
  'hladka-muka': [['Špeciál 00 extra', /\b00\b/]],
  cukor: [['Kryštálový', 'krystalovy-cukor'], ['Práškový', 'praskovy-cukor'], ['Trstinový', /trstin/], ['Kockový', /kockov/]],
  ryza: [['Guľatozrnná', /gulatozrn/], ['Strednozrnná', /strednozrn/], ['Dlhozrnná', /dlhozrn/], ['Vo varných vreckách', /vreck/],
    ['Lúpaná', /lupan/], ['Čierna', /cierna/]],
  cestoviny: [['Špagety', /spaget/], ['Kolienka', /kolienk/], ['Niťovky a rezance', /nitovk|rezanc/], ['Slimáky', /slimak/],
    ['Tarhoňa, ryža, kuskus', /tarhon|slovenska ryza|ryza slovensk|kuskus/], ['Bezvaječné', /bezvajec/], ['Vaječné', /\d vajec|\bvajecn/],
    ['Semolinové', /semolin/], ['Bez lepku', /bezgluten|bezlepk/]],
  'olivovy-olej': [['Extra panenský', /extra virgin|extra panensk|panensky.*extra/], ['Na vyprážanie', /vypraz/]],
  olej: [['Slnečnicový', 'slnecnicovy-olej'], ['Olivový', 'olivovy-olej'], ['Repkový', /repk/], ['Rastlinný', /rastlin/]],
  fazula: [['Biela', /biela/], ['Farebná a strakatá', /farebn|strakat/], ['Heinz', /heinz/]],
  sosovica: [['Červená', /cerven/], ['Zelená', /zelen/], ['Veľkozrnná', /velkozrn/]],
  struhanka: [['Panko', /panko/], ['Do teplovzdušnej fritézy', /air fryer/]],
  kecup: [['Jemný', /jemny/], ['Ostrý', /ostry|paliv/]],
  horcica: [['Plnotučná', /plnotuc/], ['Kremžská', /kremz/], ['Francúzska', /francuz/]],
  majoneza: [['Majonéza', /majonez/], ['Tatárska omáčka', /tatarsk/], ['Ľahšia', /majolenk|light/]],
  kompot: [['Broskyne', /broskyn/], ['Ananás', /ananas/], ['Mandarínky', /mandarin/], ['Marhule', /marhul/], ['Jahody', /jahod/],
    ['Čerešne a višne', /ceresn|visn/]],
  dzem: [['Slivkový', /slivk/], ['Malinový', /malin/], ['Jahodový', /jahod/], ['Marhuľový', /marhul/], ['Extra', /extra/]],
  polievky: [['Instantná', /instant/], ['Rodinná', /rodinn/]],
  'mineralna-voda': [['Neperlivá', /neperliv/], ['Jemne perlivá', /jemne perliv/], ['Perlivá', /(?<!jemne )\bperliv/],
    ['Ochutená', /ochuten|botanic|esence|pomaranc|citron|materina|pupava/], ['Pramenitá', /pramenit/], ['Dojčenská', /dojcen/]],
  dzus: [['100 % šťava', /\b100 pct/], ['Pomarančový', /pomaranc/], ['Jablkový', /jablk/], ['Multivitamín', /multivit/]],
  sirup: [['Lesná zmes', /lesna/], ['Pomarančový', /pomaranc/], ['Malinový', /malin/], ['S vitamínmi', /vitamin/]],
  caj: [['Ovocný', /ovocn|jablk|pomaranc|rakytnik/], ['Bylinný', /bylin/], ['Čierny', /cierny/], ['Zelený', /zeleny/], ['Vianočný', /vianoc/],
    ['Funkčný', /funkcn|zaludok/]],
  'zrnkova-kava': [['Crema', /crema/], ['Espresso', /espresso/], COFFEE_DECAF],
  'instantna-kava': [['3 v 1', /3 v 1/], COFFEE_DECAF],
  kava: [['Zrnková', 'zrnkova-kava'], ['Mletá', /mleta/], ['Instantná', 'instantna-kava'], ['Kapsuly', /kapsul|dolce gusto/], ['3 v 1', /3 v 1/], COFFEE_DECAF],
  kakao: [['Holandské', /holandsk/], ['Na pečenie', /pecenie/]],
  cokolada: [['Mliečna', /mliecna/], ['Horká', /horka|\b[789]\d pct/], ['Biela', /biela/], ['Na varenie a pečenie', /varenie|pecenie/],
    ['S orechmi', /orech|oriesk/], ['Študentská pečať', /studentska/]],
  oblatky: [['Horalky a tatranky', /horalk|tatrank/], ['Vianočné', /vianoc/], ['Tortové', /tortov/], ['Kúpeľné', /kolonad|kupeln/],
    ['Čokoládové', /cokolad/]],
  piskoty: [['Dlhé', /dlhe/], ['Čokoládové', /\bcoko/], ['Bez lepku', /bezlepk/]],
  'vlasske-orechy': [['Bio', /\bbio\b/]],
  mak: [['Mletý', /mlet/], ['Modrý', /modry/]],
  'zemiakovy-salat': [['S vajíčkami', /vajic/], ['S majonézou', /majonez/]],
  'bravcova-mast': [['Škvarená', /skvaren/]],
  margarin: [['Na pečenie', /pecenie/], ['Hera', /\bhera/], ['Nátierka', /natierk/]],
  zmrzlina: [['Nanuky', /nanuk/], ['Ben & Jerry\u2019s', /ben jerry/], ['Carte d\u2019Or', /carte d/], ['Häagen-Dazs', /haagen/]],
};

/** Kinds of this offer as the given food; ["ine"] when the name does not say any, [] when the food has none. */
export function kindsOf(offer, foodId) {
  const kinds = KINDS[foodId];
  if (!kinds) return [];
  const text = plain(`${offer.brand ?? ''} ${offer.name} ${offer.about ?? ''}`.replaceAll('%', ' pct '));
  const found = kinds.filter(([, kind]) => (typeof kind === 'string' ? offer.foods.includes(kind) : kind.test(text))).map(([name]) => plain(name));
  return found.length > 0 ? found : [OTHER];
}

/** What he can choose from: only kinds that some of these offers have. Empty when there is nothing to choose. */
export function kindChoices(offers, foodId) {
  const present = new Set(offers.flatMap((offer) => kindsOf(offer, foodId)));
  const options = (KINDS[foodId] ?? []).map(([name]) => ({ id: plain(name), name })).filter(({ id }) => present.has(id));
  if (options.length === 0) return [];
  // One kind that every offer has would change nothing.
  if (options.length === 1 && offers.every((offer) => kindsOf(offer, foodId).includes(options[0].id))) return [];
  return present.has(OTHER) ? [...options, { id: OTHER, name: 'Iné a neuvedené' }] : options;
}

/** Words for the search, so that "polotučné mlieko" also finds "Mlieko 1,5 %". */
export const kindWords = (offer) => offer.foods.flatMap((food) =>
  (KINDS[food] ?? []).filter(([name]) => kindsOf(offer, food).includes(plain(name))).map(([name]) => name)).join(' ');

export const KIND_FOODS = Object.keys(KINDS);
