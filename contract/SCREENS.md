# Screen plan and look

Mode: operate. Reader: one older person, arm's length, daylight kitchen or bright shop. So: light theme only.

## Look: "station sign"
Taken from Slovak railway station signs: one message per line, big numbers always in the same place, calm deep colour, no decoration.
Only type, palette, density and one signature come from there. Layout and controls stay completely ordinary.
**Signature: the price plate.** Every price sits in a solid yellow plate, always in the same position (right side of a row; full width on the offer page). Yellow is used for prices and nothing else.
- Ground `#EEF4EF`, surface `#FFFFFF`, ink `#12241C`, second text `#33463C`, line `#8AA195`.
- Shell and main button: bottle green `#0F4A38` with white text. Pressed `#0A3528`. Quiet button: white, 2 px green border, green text.
- Price plate `#FFD84A` with ink text. Warning: `#FFF0D6` ground, `#5A2E00` text and border, plus icon and word.
- Shop labels, white text: Lidl `#0B3F8F`, Kaufland `#9B1118`, Billa `#664A00`, COOP Jednota `#00525C`, Fresh `#1E5B2A`. Always with the shop's name.
- Font: Atkinson Hyperlegible Next, self-hosted woff2 with latin-ext, SIL OFL licence file beside it. Tabular figures if the font has them.
- Rem scale from the root size: Veľké 20 px, Väčšie 24 px, Najväčšie 28 px. No text below 1rem. Do not lock the root size in a way that ignores the browser's own font size: use percentages (125 %, 150 %, 175 %).
- Radius 10 px on controls, 6 px on price plates. Offers are rows separated by lines on one surface, never cards in cards. No gradient, no glass, no side stripes, no small labels above headings.
- Icons: one set of authored inline SVG, 2.25 px stroke, round caps, always beside a word. No emoji.

## Every page
Top band: page title (h1). Under it on every page except home: `Späť` and `Domov`, both at least 56 px high. The first setup has `Späť` between steps.
Bottom of every page, as normal text: last update, "Ceny sú informatívne. Platí cena v predajni.", "Zdroj: kdejeakcia.sk" (link). Older than 2 days: clear warning at the TOP. Sample data: warning at the top.
Offline: a calm line at the top "Nie ste pripojený na internet. Zobrazujeme posledné uložené ceny." Avoid gendered forms where possible: prefer "Telefón nie je pripojený na internet."

## Screens (hash routes, browser Back works)
1. **Domov** `#/`: greeting with the name; `Hľadať potraviny` button; `Môj nákupný zoznam` button with count in words; "Moje obľúbené" (best valid offer per favourite food, max 5 rows, then `Všetky obľúbené`); "Najlepšie akcie dnes" (5 rows, then more); 7 category buttons; at the very end quiet link-style button `Nastavenia`.
2. **Kategória** `#/kategoria/<id>`: food filter if useful, then the 10 best offers by unit price. Separate headed rankings for kg, litre, piece, and last "Bez jednotkovej ceny". `Zobraziť viac`.
3. **Ponuka** `#/ponuka/<id>`: shop label, name, size, huge price plate, unit price, old price, valid until, conditions, history sentence, COOP region note, main button `Pridať do zoznamu`, then `Prečítať nahlas`, `Pozrieť leták`.
4. **Hľadať** `#/hladat`: one large field, results as he types plus a `Hľadať` button, no accents needed, shop filter as big toggle buttons with tick.
5. **Zoznam** `#/zoznam`: grouped by shop, 56 px tick boxes, own typed item possible, `Odstrániť`, then `Vrátiť späť` stays on the page until the next deletion or until he leaves. Expired items say so in words.
6. **Nastavenia** `#/nastavenia`: first a page that explains and a button `Zmeniť nastavenia`; changes only after that. Also `Vymazať všetky moje údaje` with an on-page second step.
7. **Prvé nastavenie** `#/uvod`: name (optional), shops, cards, favourite foods, text size with live preview. One question per step.

## "Best for him"
Leave out of best lists: expired, future, shops he does not use, and offers with a card he does not have. In category and search, card offers he cannot use come after the usable ones, with the words "Potrebná karta, ktorú nemáte". A coupon offer or several pieces is allowed but must say so; for "Najlepšie akcie dnes" prefer offers without conditions.
"Najlepšie akcie dnes" ranks by discount from the shop's own old price, at most one offer per food, never by comparing kg with litres.

## Personal data
Only in localStorage under keys starting `akcie.`. Never in a URL, request, log or cache. Hash routes may hold only public ids.

## Test date
On `localhost` / `127.0.0.1` only, `?dnes=YYYY-MM-DD` before the hash sets the date, and `?data=sample` loads `/contract/sample-offers.json` instead of `data/offers.json` (server started from project root, app at `/app/`).
