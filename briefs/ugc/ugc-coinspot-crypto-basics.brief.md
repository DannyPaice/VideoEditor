---
id: ugc-coinspot-crypto-basics
hook: Heard about crypto and want to try investing? I've partnered with CoinSpot to share the basics to know before you start.
cta: CoinSpot makes it easy to start.
status: idea
broll_tags:
- ugc
- coinspot
- crypto
- phone
- app-demo
- screen-recording
urls: []
---

> **Paid campaign application (CoinSpot, via therightfit), not a portfolio piece.** Up to 30 seconds, filmed in Australia, the CoinSpot app on your real phone. Delivered as 9:16, 4:5 and 1:1.
> **Check first:** only say "I've partnered with CoinSpot" once they've actually hired you. Confirm CoinSpot's minimum purchase, so "a small amount" matches what you show. No financial advice: never name a coin as a pick, and no prices, returns or other exchanges.

## Before you film

- [ ] Set up your CoinSpot account (they offer onboarding help) and check the app shows everything below.
- [ ] Record the screen clips below on your phone.
- [ ] Read the script aloud once and time it. It must stay under 30 seconds; cut words, not points.

## Talking points

- Hook: you've heard about crypto and want to try it; I've partnered with CoinSpot to share the basics first
- One: crypto runs on a blockchain, a shared public record, so no single bank is in charge
- Two: CoinSpot has 500+ coins, each with its own purpose and history; look into one before you buy
- Three: prices move a lot, so you can start with a small amount while you learn
- The ask: CoinSpot makes it easy to start

## Script

Heard about crypto and want to try investing? I've partnered with CoinSpot to share the basics to know before you start.

One: crypto runs on a blockchain, a shared public record of every transaction, so no single bank is in charge.

Two: CoinSpot has over 500 coins, and each one has its own purpose and history. Look into a coin before you buy it.

Three: prices can move a lot, so you can start with a small amount while you learn.

CoinSpot makes it easy to start.

## How to film

- **Frame for the centre square.** The video is also cropped to 4:5 and 1:1, so keep your face, the phone screen and anything important inside the middle of the frame, with headroom to spare.
- **Background:** check the whole frame, edges and shelves too, for anything you wouldn't publish.
- **Eyes:** look at the lens for a beat before you start and after you finish.
- **Slips:** pause, look back at the lens, then say the whole sentence again.
- **Ending:** after your last word, hold a relaxed smile at the lens for 2 seconds.
- **This video:** relaxed and friendly, like explaining it to a mate who's unsure about crypto. Slow down on "no single bank is in charge" and "prices can move a lot". Hold the phone up to the lens on "CoinSpot makes it easy to start".

## Screen recordings

**Set up once:** Do Not Disturb on. Hide your balance, email, name, ID and verification screens. Use a phone screen recording, not a camera pointed at the screen.
**Each clip:** 3 to 6 seconds. Hold still for 1 second, do one thing, then hold on the result for 1 second.
**When done:** put the files in `library/broll/` and run `uv run reel index`.

| ☐ | File | Record this | Shape | Plays on |
| --- | --- | --- | --- | --- |
| ☐ | `ugc-coinspot-open.mov` | Opening the CoinSpot app from the home screen | Tall | Cold open |
| ☐ | `ugc-coinspot-coin-list.mov` | Scrolling the list of coins | Tall | "CoinSpot has over 500 coins" |
| ☐ | `ugc-coinspot-coin-info.mov` | Tapping into one coin and scrolling its description. Don't stop on the price | Tall | "its own purpose and history" |
| ☐ | `ugc-coinspot-small-buy.mov` | The instant buy screen, typing a small dollar amount. Stop before confirming unless you really buy | Tall | "start with a small amount" |

---

## For the editor (skip this on filming day)

- Cold open: `ugc-coinspot-open.mov` (product on screen in the first second)
- Plain native UGC look (see `README.md`): plain captions, no progress bar, no notebook yellow. No UGC format exists yet, so finish in CapCut or build `ugc-native-v1` first.
- Keep every caption and pop-up inside the centre square so the 4:5 and 1:1 crops work. The pipeline only outputs 9:16, so the other two sizes are a crop at export.
- Small "In partnership with CoinSpot" label during the hook (only once hired).

| When you say | On screen |
| --- | --- |
| "blockchain, a shared public record" | Simple pop-up: blocks linking up, labelled "shared public record" |
| "CoinSpot has over 500 coins" | `ugc-coinspot-coin-list.mov`, full |
| "its own purpose and history" | `ugc-coinspot-coin-info.mov`, full |
| "start with a small amount" | `ugc-coinspot-small-buy.mov`, full, with a small "Since 2013" card |
| the ask | You holding up the phone with the app open |

- No coin names, prices or charts in captions or pop-ups.
- At most one soft click SFX per screen tap. No music unless CoinSpot asks for it.
