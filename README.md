# Akcie: grocery offers for one person

This app shows the best current grocery offers from 5 shops in Slovakia: Lidl, Kaufland, Billa, COOP Jednota and Fresh. It is made for an older person with an Android phone. The app is in Slovak, with big text and big prices.

The app has no login, no ads and no tracking.

## What is in each folder

| Folder | What it is |
|---|---|
| `app/` | The app itself. Only this folder goes online. |
| `app/data/offers.json` | The offers that the app shows. |
| `app/data/pictures/` | Pictures of the offers, cut out of the leaflets. Not in the main branch (see below). |
| `collector/` | The program that gets new offers three times a day. |
| `collector/data/` | Price history and the list of hidden doubtful offers. |
| `contract/` | The exact data format, the screen plan and invented sample offers. |
| `tools/` | Helpers for your PC: start the app, check the quality. |
| `tests/` | Automatic tests. |
| `.github/` | Instructions for GitHub: daily update and publishing. |

## Use it on your PC

You need Python 3.12. For the app tests you also need Node.js.
Open a terminal in the project folder. Then type a command from below.

**Start the app**

```
python tools/serve.py
```

The command prints an address. Open this address in Chrome. To stop, press `Ctrl+C`.

**Check the quality of the offers**

```
python tools/check.py
```

1. Open the printed address.
2. You see up to 10 random offers from each shop.
3. Compare the offer with its picture from the leaflet. If the picture is missing or not clear, open the leaflet.
4. Choose `Correct` or `Wrong`.

Every answer is saved at once in `tools/results/` on your PC. This folder does not go to GitHub.
Only 10 offers per shop is a small number. The error rate is a rough estimate.
The page `Hidden offers` shows what the collector did not trust. Look there if a good offer is missing.
The check page works only on your PC. Never put it online.

**Get new offers**

```
python -m collector run
```

First run this once: `python -m pip install -r collector/requirements.txt`
It installs Pillow, a package for pictures. Without it you still get new prices, but no new pictures.

The command also makes a picture for every new offer. It downloads only leaflet pages that it needs.
To make only the missing pictures, without asking for new prices:

```
python -m collector pictures
```

Rules for the collector:

- Run it at most **three times a day**, with some hours between.
- It must send at most **1 request per second**. Do not change this.
- If GitHub already does the daily update, you do not need to run it on your PC.

**Check the offers file**

```
python tools/validate_offers.py
```

It says `Good` or it lists the problems.

**Run the tests**

```
python -m unittest discover -s tests/collector -t .
node --test "tests/app/*.test.mjs"
```

## Put it online (GitHub Pages)

You do this once. Names of buttons on GitHub can change a little.

1. Run the collector once on your PC, so that real offers exist. Sample offers are never published.
2. On GitHub, create a new **public** repository. Free GitHub accounts need a public repository for Pages.
3. Upload (push) the project. The main branch must be called `main`.
4. Open `Settings` > `Pages`. Under `Source` choose `GitHub Actions`.
5. Open `Actions` > `App changes` > `Run workflow`. (A first run from before step 4 can be red. That is normal.)
6. When the run is green, the address of the app is shown in the run and in `Settings` > `Pages`.

**The repository is public.** Everybody can see the code, the prices, your GitHub account name and the name and email address in your commits. GitHub can hide your email address: see `Settings` > `Emails` in your account. Never write private data into the project.

### Optional keys

The app works without any key. If you want to use them:

1. Open `Settings` > `Secrets and variables` > `Actions`.
2. Choose `New repository secret`.
3. Use exactly these names: `GEMINI_API_KEY` and `GROQ_API_KEY`. You can add one, both or none.

Never put a key in a chat, an email or a project file. The only exception is the file `.env` on your own PC, because it does not go to GitHub.

### What GitHub does

- **Daily offers**: runs three times a day, at about 5:23, 11:23 and 17:23 in winter (one hour later in summer). It runs the tests, gets new offers, saves them and publishes the app. If there was a good update in the last 3 hours, it does not contact the source again.
- **App changes**: runs when you upload a change. It runs the tests and publishes the app. It never contacts the source.

Only the folder `app/` goes to the website.

### The branch `pictures`

The pictures change every week. In the main branch they would make the project bigger and bigger. So GitHub keeps them on a separate branch called `pictures`. This branch always has only one commit, the newest one. The daily run replaces it. Do not work on this branch.

The first daily run makes the branch and downloads all leaflet pages, about 6 minutes. If you already have the pictures on your PC, you can send them once, in Git Bash:

```
bash .github/scripts/save-pictures.sh
```

If pictures are missing, the app still works and shows the offers without them.

## When an update fails

The website keeps the last good offers. When they are older than 2 days, the app shows a warning.

You see a red mark in `Actions` on GitHub. GitHub normally also sends an email. You can check this in your account under `Settings` > `Notifications` > `Actions`.

- **Update refused**: the new data looked wrong. The last good offers stay online. The next planned update tries again.
- **Other error**: nothing new is saved or published. Open the red run and read the message.

After a failed update, wait for the next planned update. This protects the source. If it fails for several days, somebody must look at the collector.

Good to know:

- The daily run can start late, sometimes by hours. GitHub can also skip a run when it is very busy.
- GitHub can switch off daily runs when a public repository has no activity for 60 days. Then open `Actions` > `Daily offers` and switch the workflow on again.

## Install it on the Galaxy phone

Do this with a good internet connection.

1. Open the address of the app in **Chrome**.
2. Open the Chrome menu (three dots).
3. Choose `Add to Home screen` or `Install app`. In Slovak it can be `Pridať na plochu` or `Inštalovať aplikáciu`.
4. Open the app from the new icon.
5. Do the first setup together: name (you can leave it empty), shops, loyalty cards, favourite foods, text size.
6. Turn on airplane mode and open the app again. The last offers should still be there. Turn airplane mode off.

Do the setup in the installed app, and do not delete Chrome data after that.

### Slovak voice for reading aloud

The button `Prečítať nahlas` needs a Slovak voice on the phone. Menu names can be different on your phone.

1. Open the phone `Settings` (`Nastavenia`).
2. Search for `text-to-speech` (`prevod textu na reč`). It is often under `General management` (`Všeobecná správa`) or `Accessibility` (`Zjednodušenie ovládania`).
3. Look at the preferred engine. It can be from Samsung or from Google.
4. Open the settings of the engine (gear icon) and find `Install voice data`.
5. Download Slovak (`slovenčina`). If it is not in the list, try the other engine. You may need `Speech Recognition & Synthesis` from Google in the Play Store.
6. Choose Slovak as the language, play the example, then close the app and open it again.

## Privacy

- The name, shops, cards, favourite foods and shopping list stay only on the phone. The app does not send them anywhere.
- If somebody deletes the browser data of Chrome, these settings are gone. There is no copy.
- GitHub hosts the website. Like every web host, it sees ordinary visit data, such as the IP address.
- Links to the leaflet and to the source open other websites. They have their own rules.

## Where the data comes from

The offers come from [kdejeakcia.sk](https://kdejeakcia.sk). The website gave permission by email. The pictures are cut out of the leaflets on the same website, also with its permission. Ask the website before you use the data for something else.

## Limits

- Prices are informative. The price in the shop is the valid one.
- The source shows only offers that are valid today. Future offers may be missing.
- Offers are read from leaflets by computer. Mistakes are possible.
- Pictures are cut out by computer. Some show also a price or text, a few show the wrong product.
- Not every shop branch has every offer.
- There is no guarantee that the data is complete or correct.

## Font licence

The app uses the font Atkinson Hyperlegible Next. Its licence is the SIL Open Font License (OFL) 1.1. The licence text is in `app/fonts/OFL.txt`.
