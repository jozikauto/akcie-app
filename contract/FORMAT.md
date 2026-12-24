# Shared format, version 1

Only the lead changes this file. The collector writes it, the app and the check page read it.

## Files
| Path | Writer | Meaning |
|---|---|---|
| `app/data/offers.json` | collector | what the app shows (UTF-8, format below) |
| `collector/data/history.sql` | collector | text dump of the database, committed to git, stable row order |
| `collector/data/offers.db` | collector | SQLite, not in git, rebuilt from `history.sql` when missing |
| `collector/data/rejected.json` | collector | hidden doubtful offers of the last run, in git |
| `app/data/pictures/` | collector | offer pictures, not in git on `main`; kept on the separate branch `pictures`, which always has exactly one commit |
| `contract/sample-offers.json` | lead | sample in the same format, `"sample": true` |

## Command line
`python -m collector run` from the project root: restore the database if needed, fetch, store, export, dump.
`python -m collector export`: rebuild `offers.json` from the database without network.
Exit codes: `0` new data saved. `2` update refused, last good data kept, `offers.json` unchanged. `history.sql` still records the refused run. `1` unexpected error, `offers.json` unchanged.
Optional environment: `GEMINI_API_KEY`, `GROQ_API_KEY` (also read from `.env`).

## offers.json
```
{
  "schemaVersion": 1,
  "sample": false,
  "lastUpdate": "2026-12-24T18:00:00Z",      // UTC, time of the last SUCCESSFUL update
  "source": {"name": "kdejeakcia.sk", "url": "https://kdejeakcia.sk"},      // the main source
  "sources": [{"name": "kdejeakcia.sk", "url": "https://kdejeakcia.sk"}, {"name": "cenyslovensko.sk", "url": "https://www.cenyslovensko.sk"}],   // all sources with offers in this file
  "shops":  [{"id": "lidl", "name": "Lidl", "offerCount": 12}],   // always all 7, fixed order
  "groups": [{"id": "ovocie-zelenina", "name": "Ovocie a zelenina"}],   // always all 7, fixed order
  "foods":  [{"id": "maslo", "name": "Maslo", "group": "mliecne-vajcia"}],   // id = source slug
  "offers": [Offer]
}
```
Shop ids, in this order: `lidl`, `kaufland`, `billa`, `coop`, `fresh`, `tesco`, `milk-agro`. Only the first five are watched by the failure guard; the others may be empty.
Group ids: `ovocie-zelenina`, `maso-udeniny`, `mliecne-vajcia`, `pecivo`, `trvanlive`, `napoje`, `ostatne`.

## Offer
| Field | Type | Rule |
|---|---|---|
| `id` | string | stable for the same offer across runs |
| `shop` | shop id | |
| `name` | string | never empty |
| `brand` | string or null | |
| `size` | string or null | display text such as `250 g`, `6 × 1,5 l`, `10 ks` |
| `foods` | array of food ids | at least one; one offer found under several slugs appears once |
| `group` | group id | group of the first food |
| `price` | number | euros, exactly as the source gave it |
| `originalPrice` | number or null | only if greater than `price` |
| `discountPct` | integer or null | |
| `unitPrice` | `{ "price": number, "per": "kg" or "l" or "ks" }` or null | null when unsure |
| `unitPriceSource` | `"source"`, `"calculated"` or null | |
| `validFrom`, `validTo` | `YYYY-MM-DD` | both inclusive, Europe/Bratislava; required |
| `conditions` | object, always present | `{ "card": bool, "coupon": bool, "minPieces": integer>=2 or null }` |
| `history` | object or null | `{ "direction": "lower" or "higher" or "same", "previousPrice": number, "previousValidTo": "YYYY-MM-DD" }`; null if no real earlier offer |
| `leafletUrl` | https URL or null | |
| `source` | string | name of the source this offer comes from, one of `sources` |
| `someStores` | bool | true when the price holds only in a smaller part of the shops of the chain |
| `conditionsSure` | bool | true when the text names a card or coupon, or the leaflet picture was checked for one. When false, the app asks the reader to check the leaflet |
| `about` | string or null | words of the source about the kind (`plnotučné 3,5 %`), without prices and sizes. Never shown; the app uses it only for the filter `Aký druh` and the search. May be missing in older files |
| `picture` | object or null | `{ "full": "data/pictures/<name>.webp", "thumb": "data/pictures/<name>-t.webp", "w": int, "h": int }`. Paths are relative to `app/`. `full` is the offer cut out of the leaflet page (longest side at most 720 px, `w` and `h` are its size). `thumb` is a square of 240 px that shows mainly the product itself, with as little leaflet text as possible. Null when there is no reliable cut-out. The app also works when a file is missing. |

The export contains offers whose `validTo` is today or later, including future ones. The app checks dates again on the phone, because the phone may be offline for days.
A card always means the loyalty card of that offer's own shop.

## rejected.json
`{ "generatedAt": "...Z", "rejected": [{ "shop", "name", "brand", "size", "price", "foods", "reason", "leafletUrl" }] }`
`reason` is a short English code such as `not-food`, `wrong-category`, `price-outlier`, `bad-date`, `bad-price`.
