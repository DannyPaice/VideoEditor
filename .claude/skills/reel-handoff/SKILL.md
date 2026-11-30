---
name: reel-handoff
description: Make the edit decisions for a reel in handoff mode (instead of the Claude API). Use when the user runs /reel-handoff <video-id>, or asks to answer a work/<id>/handoff.md or briefs/_ideas-request.md request.
argument-hint: <video-id> | ideas
---

# Reel handoff

The pipeline paused and wrote a request for you. Your job is to write the answer files exactly as the
API would have, so `reel plan <id> --handoff` (or `reel ideas --handoff`) can continue.

## Ideas (`/reel-handoff ideas`, or the user mentions `_ideas-request.md`)
1. Read `briefs/_ideas-request.md`.
2. Write `briefs/_ideas-response.json` matching its schema. Make the hooks specific and the scripts natural to say aloud.
3. Tell the user: `uv run reel ideas --handoff`.

## Edit decisions (`/reel-handoff <video-id>`)
1. Read `work/<id>/handoff.md` completely. It contains the editing rules, the word-indexed transcript,
   the asset library, the brief and the JSON schemas. Those rules are the spec; follow them as written.
2. **Visuals (Step 1 in the file):** if it offers needs.json and the reel clearly benefits from a logo,
   screenshot (only listed URLs) or generated image the library lacks, write `work/<id>/needs.json` and
   **stop**. Tell the user to run `uv run reel plan <id> --handoff`, approve the candidates, and run it again.
   They'll call you again with the new assets in the library.
3. **Decisions:** write `work/<id>/decisions.json`. Things to get right:
   - Every index (`from_word`, `to_word`, `at_word`, `emphasis`) refers to the `[n]` numbers in the transcript.
   - Put each graphic op on the word where the speaker says that step.
   - Use only asset paths that appear verbatim in the library list.
   - Nothing in the first 3 seconds of speech except captions, and overlays must not overlap.
   - If the brief names a cold open clip, set `cold_open` (watch the clip first: `start_from` is where the moment
     worth seeing begins). Otherwise leave it null.
   - Leave `sfx` empty unless you want a rare accent: the standard sounds are added for you.
   - Before using a b-roll clip, look at a few of its frames and check it shows what the line says and nothing
     private.
   - Fill every schema field. Use empty lists/strings or null where a field doesn't apply to the template.
   Then validate: `uv run python -c "from pipeline import handoff; handoff.check('<id>')"` and fix until OK.
4. **Custom graphics** (only if you used `"template": "custom"`): write the component at the path the
   request names, importing only from `react`, `remotion`, `../../graphics/primitives`, `../../edl.types`
   and `../index`, and driven purely by `useTime(offset)`. Run `uv run reel graphic-check <id> <index>`.
   It prints errors or PNG stills: **Read each PNG and judge it** (layout, overlap, legibility on a phone,
   does each beat visibly change?), fix, and re-check until it looks right. If you can't make it work,
   delete the file; the pipeline falls back to a text pop-up.
5. Tell the user: `uv run reel plan <id> --handoff`, then `uv run reel preview <id>`.

## Revisions
When the user asks for changes ("less b-roll", "add a code graphic for the loop"), edit
`work/<id>/decisions.json` (and re-validate). Don't regenerate it from scratch unless asked. Then they re-run
`uv run reel plan <id> --handoff` and preview.
