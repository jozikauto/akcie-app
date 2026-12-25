# Screen plan and look

Mode: operate. Reader: one older person, arm's length, daylight kitchen or bright shop. So: light theme only.

## Look: a phone app with real product pictures
The user asked for a modern phone app (like Bolt, Instagram, Airbnb) that is nice to open every day. It stays honest: something new each day, real savings, but no countdowns, streaks, pressure or hidden swipes. On a computer the same phone layout is shown in the middle.
**Signature: the price plate.** Every price sits in a solid yellow plate, always in the same position (right side of a row; full width on the offer page). Yellow is used for prices and nothing else.
- Ground `#F1F5F2`, surface `#FFFFFF`, ink `#12241C`, second text `#33463C`, line `#8AA195`.
- Shell and main button: bottle green `#0F4A38` with white text. Pressed `#0A3528`. Quiet button: white, 2 px green border, green text.
- Price plate `#FFD84A` with ink text. Warning: `#FFF0D6` ground, `#5A2E00` text and border, plus icon and word.
- Shop labels, white text: Lidl `#0B3F8F`, Kaufland `#9B1118`, Billa `#664A00`, COOP Jednota `#00525C`, Fresh `#1E5B2A`. Always with the shop's name.
- Font: Atkinson Hyperlegible Next, self-hosted woff2 with latin-ext, SIL OFL licence file beside it. Tabular figures if the font has them.
- Rem scale from the root size: Veľké 20 px, Väčšie 24 px, Najväčšie 28 px. No text below 1rem. Do not lock the root size in a way that ignores the browser's own font size: use percentages (125 %, 150 %, 175 %).
- Radius 14 px on controls and price plates, 18 px on cards. One offer is one card with one soft shadow, never cards in cards. The whole card opens the offer; `Pridať` puts it in the list and then says `V zozname`. No picture: the sign of the food group. No gradient, no glass, no side stripes, no small labels above headings.
- Icons: one set of authored inline SVG, 2.25 px stroke, round caps, always beside a word. No emoji.

## Every page
Top band: `Späť` (not on home) and the page title (h1). At the bottom a fixed bar: `Domov`, `Hľadať`, `Zoznam` (with the number of things still to buy), icon and word, at least 64 px high. After scrolling down, the button `Hore` goes back up. With very large letters or a very low window the bar is not fixed, so it never covers the text.
Bottom of every page, as normal text: last update, "Ceny sú informatívne. Platí cena v predajni.", the sources (links). Older than 2 days: clear warning at the TOP. Sample data: warning at the top.
Offline: a calm line at the top "Nie ste pripojený na internet. Zobrazujeme posledné uložené ceny." Avoid gendered forms where possible: prefer "Telefón nie je pripojený na internet."

## Screens (hash routes, browser Back works)
1. **Domov** `#/`: green top with the greeting, number of offers and the search bar; "Tip na dnes" (one offer without conditions, another each day, his favourite foods first); "Moje obľúbené" (4 cards, then `Všetky obľúbené`); 7 picture tiles of food groups; "Najlepšie akcie dnes" (4 cards, then more); at the very end `Nastavenia`.
2. **Kategória** `#/kategoria/<id>`: food filter if useful, after choosing a food also the filter `Aký druh` (milk 1,5 %, meat without bone; only kinds that are on offer, never guessed, the rest is `Iné a neuvedené`), then the 10 best offers by unit price. Separate headed rankings for kg, litre, piece, and last "Bez jednotkovej ceny". `Zobraziť viac`.
3. **Ponuka** `#/ponuka/<id>`: shop label, name, size, huge price plate, unit price, old price, valid until, conditions, history sentence, COOP region note, main button `Pridať do zoznamu`, then `Prečítať nahlas`, `Pozrieť leták`.
4. **Hľadať** `#/hladat`: one large field, results as he types plus a `Hľadať` button, no accents needed, shop filter as big toggle buttons with tick. When he typed the name of a food, also the filter `Aký druh`.
5. **Zoznam** `#/zoznam`: at the top how much is left to buy and the saving against the shops' own old prices (one piece of each item, only valid offers); grouped by shop, 56 px tick boxes, own typed item possible, `Odstrániť`, then `Vrátiť späť` stays on the page until the next deletion or until he leaves. Expired items say so in words.
6. **Nastavenia** `#/nastavenia`: first a page that explains and a button `Zmeniť nastavenia`; changes only after that. Also `Vymazať všetky moje údaje` with an on-page second step.
7. **Prvé nastavenie** `#/uvod`: name (optional), shops, cards, favourite foods, text size with live preview. One question per step.

8. **Otázky a odpovede** `#/otazky`, `#/otazky/<skupina>`: 50 short questions in 6 groups; an answer opens under its question, with today's offers where the app knows them, a button to the right page and `Prečítať nahlas`. What the app does not know, it says. Rules of the shops carry the day they were checked (`app/js/questions.js`).
9. **Kam na nákup** `#/kam`: the shop with offers for most of his favourite foods, then each food in the shop where it is cheapest.

On a day when shops must be closed by law, and the day before, Domov and `Kam na nákup` say so. The days are a checked list in `app/js/shop-days.js` (now to the end of 2027), never computed.

## "Best for him"
Category, search and best offers have a list "Ktoré ponuky": all, new this week (Monday to Sunday), valid until the end of the week. When `conditionsSure` is false, the offer says "Overte v letáku, či netreba kartu".

Leave out of best lists: expired, future, shops he does not use, and offers with a card he does not have. In category and search, card offers he cannot use come after the usable ones, with the words "Potrebná karta, ktorú nemáte". A coupon offer or several pieces is allowed but must say so; for "Najlepšie akcie dnes" prefer offers without conditions.
"Najlepšie akcie dnes" ranks by discount from the shop's own old price, at most one offer per food, never by comparing kg with litres.

## Personal data
Only in localStorage under keys starting `akcie.`. Never in a URL, request, log or cache. Hash routes may hold only public ids.

## Test date
On `localhost` / `127.0.0.1` only, `?dnes=YYYY-MM-DD` before the hash sets the date, and `?data=sample` loads `/contract/sample-offers.json` instead of `data/offers.json` (server started from project root, app at `/app/`).
