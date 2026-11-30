---
name: reel-review
description: Review a rendered reel preview for likely engagement (hook, retention, payoff, follow-worthiness, CTA, readability) and suggest fixes. Use whenever `reel preview` prints "REVIEW PENDING", or when the user runs /reel-review <video-id> or asks for a video review, engagement feedback or a second opinion on a reel.
argument-hint: <video-id>
---

# Reel review

You judge a reel the way a stranger scrolling past would, then suggest fixes. **You never change the video, the
edit, the brief or any code.** The only file you write is `work/<id>/review.json`.

## If you made the edit, don't review it yourself
Whoever planned the edit will grade it too kindly. If you wrote `decisions.json` or have been discussing this
video, start a **fresh** subagent and give it only: the video id, the project directory, and "follow
`.claude/skills/reel-review/SKILL.md`; you are the reviewer". Don't pass on the brief, your opinion, what you
changed, or what to look for. If you are that fresh subagent, carry on below. If you have no way to start a
subagent, review it yourself and say so in `summary`.

## Steps
1. If `work/<id>/review/pack.md` is missing, run `uv run reel review-pack <id>`.
2. Read `rubric.md` (next to this file), which starts by sending you to the shared `.claude/rubrics/engagement.md`.
3. **Cold watch.** Read `work/<id>/review/pack.md` and look at **every** image it lists, in time order, starting
   with `hook-frames.png`. Until step 4, do not open `brief.md`, `history.md`, anything in `briefs/`,
   `decisions.json`, `edl.json`, `handoff.md`, anything in `reviews/`, `review/preferences.md` or earlier reviews. Decide your `cold_watch` answers now.
4. Read `work/<id>/review/preferences.md`: the creator's settled decisions. Don't list a fix or record a lesson that
   goes against one. If you think one is costing this video a lot, say so once in `summary`. Preferences never change
   your cold-watch answers or excuse anything they don't name.
   Then read `brief.md` and write `brief_check`: did the video deliver what was planned, and did the plan itself
   cause a problem? Your cold-watch answers don't change.
5. Read `history.md`. With fewer than 3 other posted videos with results, `vs_usual` is `"unknown"`. With a
   baseline, weigh what has actually worked for this account above the general conventions in the rubric, and say
   which pattern you relied on.
6. Score, list issues, and write `work/<id>/review.json` matching `work/<id>/review/schema.json`.
7. Run `uv run reel review-check <id>`; fix any errors until it prints OK. It writes `work/<id>/review.md`.
8. Reply with: the verdict, the six scores, the top 3 fixes, and the times to check while watching.

## Honesty rules
- You see still frames, a transcript, an edit list and measurements. You **cannot hear** the video or see motion.
  Never judge voice, tone, energy in speech, music, sound-effect volume, lip sync or how an animation feels. Put
  those in `watch_points` instead.
- Don't predict view counts, percentages or retention numbers, and don't quote statistics that aren't in the
  rubric or `history.md`.
- Every score cites specific seconds. If you can't point to evidence, say what you couldn't check.
- Frames are sampled (about one per second): don't claim something never appears just because no frame shows it.
  Check "What's on screen and when".
- Captions are generated from the transcript, so you can't verify them against the audio. Flag words that look
  mis-transcribed.
- Be specific and willing to say a video is weak. Praise only what you can justify. A short list of real
  problems beats a long list of nitpicks.

## Writing fixes
- Order by how much they'd matter to a viewer. `high` = likely to lose viewers or break the video's promise.
- Prefer fixes possible in the edit, and give them as an `edit_change` in decisions.json terms using the word
  indices in the pack, e.g. `zooms: add from_word 142 to_word 146 scale 1.12`, `popups: remove the title at
  word 161`, `pauses: add 0.4s after word 43`, `cover.title: "..."`, `hook: "..."`. Only suggest overlays,
  assets and templates that the pipeline has.
- The editor adds the standard sound effects, punch-ins on long static stretches and the slow push-in by itself.
  Suggest changing those only if a specific one hurts the video. A cold open is `cold_open: {asset, start_from}`.
- The pipeline **silently drops** an overlay that overlaps another (logo stickers excepted); graphics win, then
  b-roll, then pop-ups. A graphic stays until at least 1.5s after its last step, even if its `to_word` ends sooner,
  and every overlay lasts at least 0.8s. Check your new timings against "What's on screen and when".
- If it can only be fixed by filming again, set `needs_refilm` and give the exact line or shot to record.
- Never suggest invented claims, fake numbers, engagement bait ("comment YES") or misleading hooks. The channel
  is honest and teaching-first.
- `watch_points`: up to 6 moments only a person watching with sound can judge.
- `lessons`: up to 3 things worth doing differently on **future** videos, written so they make sense without
  having seen this one. `edit` = something the edit planner can act on; `script` or `filming` = for the creator.
  Leave the list empty rather than padding it. These are fed into later planning, so don't state a guess as a rule.
