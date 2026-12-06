# UGC portfolio videos

Practice videos for the UGC portfolio (see "UGC Launch Plan (Australia)" in Notion). These are **ads for a product**, not main-channel Reels.

| # | Video | Format brands ask for | Brief |
| --- | --- | --- | --- |
| 1 | Notion as my uni dashboard | Problem → solution | `ugc-notion-dashboard.brief.md` |
| 2 | 3 reasons I pay for Claude at uni | Testimonial list | `ugc-claude-uni-reasons.brief.md` |
| 3 | How I use Claude for uni | Educational | **Already being made:** [`../ai-study-setup.brief.md`](../ai-study-setup.brief.md) |
| 4 | Honest testimonial | Testimonial / review | `ugc-testimonial.brief.md` |
| 5 | My three Grok Bot study bots | Product demo | `ugc-grok-bot-study-team.brief.md` |

Suggested filming order: 3, 1, 2, 4. Numbers 1–3 cover the Week 1 checklist. #2 and #3 are both about Claude at uni, so don't reuse a screen recording between them.

**Later:** `ugc-claude-code-build.brief.md` ("Nobody's ever going to download this app") is an app-demo story. It needs the exam countdown app built first, so it's parked until after the Week 1 videos.

## Rules for every video

- **20–45 seconds.** Hook in the first 2 seconds, product on screen by second 5.
- **Sell the product.** The CTA is about the app, never "follow me" or "comment".
- **Only true claims.** Fill every [bracket] with what actually happened. If a scripted line isn't true for you, change it.
- **Label it** "Portfolio piece, not sponsored" in the portfolio, and in the caption if posted anywhere. Never suggest the brand hired you.
- **Look native.** Plain platform-style captions, no progress bar, no hook banner, minimal graphics, none of the notebook yellow.
- **Protect private info.** Turn on Do Not Disturb. Hide emails, grades, other people's names, API keys and browser tabs.
- **Keep the raw files** (takes and screen recordings), since raw footage is an add-on on the rate card.

## Editing: no UGC format yet

`ugc-native-v1` (from the Notion plan's pipeline upgrades) doesn't exist. `notebook-v1` is the personal brand look, and `clean-bold-v2` has a progress bar, hook banner and yellow accents. Filming can start now, but build `ugc-native-v1` before the final portfolio renders (or finish these in CapCut). The edit notes in each brief are written for the plain look.

## Hook packs

A hook pack is one body with several openings. It shows brands the "extra hook variation" add-on.

**How to film:** film the body once. Then film each hook as its own short take with the same framing, light and mic position. Leave a one-second pause before and after each line. Filming them back to back keeps them matched.

**How to build each version:** the pipeline can't do hook variations automatically yet.

1. Join hook + body into one file per version. The main version is `inbox/<id>.mp4`; the others are `inbox/<id>-hook-b.mp4` and `-hook-c.mp4`.
2. For clips from the same phone with the same settings, this joins them without re-encoding. `list.txt` has one `file '/full/path/clip.mov'` line per clip, hook first:

   ```bash
   ffmpeg -f concat -safe 0 -i list.txt -c copy inbox/<id>-hook-b.mp4
   ```

3. The `-hook-b` and `-hook-c` files don't pair with a brief, so pass the key edit notes with `reel plan <id>-hook-b --notes "..."`.

In the portfolio, show one full video, then the other openings as short clips. Build at least one full pack (start with #1). The others can be filmed during the same shoot and cut when needed.

### Hook pack for #3 (study video)

The existing brief is the main-channel cut. For the portfolio cut, film one of these hooks and an extra product CTA in the same shoot. The body starts at "After every lecture" and ends after the "One rule" line. This leaves out the stat, the "keep scrolling" challenge, the recap and the main-channel CTA. The full body may run past 45 seconds; if so, trim the explanation after "Struggling to remember".

| Version | Type | Hook | First visual |
| --- | --- | --- | --- |
| A | Outcome | "Three ways I use Claude so I actually learn the content." | You, then slides going into Claude |
| B | Call-out | "Stop just rereading your lecture slides. Try this." | Scrolling through slides |
| C | Show the feature | "I get Claude to quiz me, and it waits for my answer." | The quiz chat. Only use if the recording shows this |

Product CTA: "Try it with your next lecture."
