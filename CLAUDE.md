# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

An automatic Reels editor for a tech/coding talking-head channel: raw vertical footage + a reusable asset library → finished 1080×1920 posts with deadspace removed, animated captions, b-roll, pop-ups and SFX in one consistent, versioned visual format. Workflow is review-first: plan → preview → (optional hand edits) → final render.

## Commands

Setup: `brew install ffmpeg uv` · `uv sync` · `uv run playwright install chromium` · `cd render && npm i` · put `ANTHROPIC_API_KEY` (and optionally `OPENROUTER_API_KEY` for AI images) in `.env` (see `.env.example`).

```bash
uv run reel ideas --count 5 [--topic "..."]   # Claude writes briefs/<id>.brief.md to film
uv run reel briefs                            # list briefs + status; prints BRIEF REVIEW PENDING for changed to-film briefs
uv run reel film <id> [--off]                 # mark a brief as planned to film (gets automatic brief reviews)
uv run reel brief-pack <id>                   # manual: (re)build a brief review pack, any brief
uv run reel brief-check <id>                  # validate the brief reviewer's JSON → reviews/briefs/<id>.md
uv run reel index [--no-vision]               # (re)index library/ → library/index.json (+ library/moments.json for clips ≥ 12 s)
uv run reel plan <id-or-file> [--notes "..."] [--no-claude] [--format notebook-v1]   # → work/<id>/edl.json (may pause for approval)
uv run reel candidates <id>                   # contact sheet of fetched visuals awaiting approval
uv run reel approve <id> 1 3 | --all | --none # approved → library/*/fetched/, rest deleted; then re-run plan
uv run reel promote <id>/<Name>               # copy an agent-written graphic to render/src/graphics/candidates/
uv run reel preview <id>                      # half-res render → work/<id>/preview.mp4, then a review pack (--no-review to skip)
uv run reel review-pack <id>                  # manual: (re)build the review pack, previewing first if needed
uv run reel review-check <id>                 # validate the reviewer's review.json → review.md, log, lessons
uv run reel results <id> --views N --avg-watch S [--saves N --shares N ...]  # real Insights after posting
uv run reel render <id>                       # final → out/<id>.mp4 (loudness-normalised) + out/<id>.cover.jpg
uv run reel cover <id> [--title "..."] [--time 12.3 | --raw-time 47.1] [--card-bottom 270]  # re-render the cover → work/<id>/cover.jpg
uv run reel run                               # plan + preview everything new in inbox/
uv run reel plan <id> --handoff               # Claude Code decides instead of the API (see below)
uv run reel graphic-check <id> <n>            # handoff: sandbox + tsc + stills for a custom graphic

uv run pytest                                 # all tests
uv run pytest tests/test_deadspace.py::test_short_gap_is_kept   # single test
cd render && npm run typecheck                # TS check
cd render && npx vitest run                   # graphics logic tests (layouts, op replay)
cd render && npm run studio                   # Remotion Studio for live scrubbing
```

After changing `pipeline/edl.py`: `uv run reel schema && (cd render && npm run types)` to regenerate `render/src/edl.types.ts`.

## Architecture

Two halves joined by one JSON contract, the **EDL** (`pipeline/edl.py`, Pydantic). Python decides; Remotion renders. Neither crosses that line.

`steps.plan`: `ingest` (CFR 30fps 9:16 master + 16 kHz wav, cached by mtime) → `transcribe` (mlx-whisper word timestamps, cached in `work/<id>/transcript.json`) → `deadspace.keep_ranges` (cuts are derived from **word timings**: gaps > `min_gap_ms`, filler words, stutter repeats) → `timeline.remap_words` (source time → output time) → `planner` → `edl.json`.

- **Planner contract**: Claude (`planner.claude_decisions`, structured output via `claude.ask`) returns decisions referencing **word indices**, never seconds. `planner.to_edl` converts indices to times and silently drops anything invalid (unknown asset paths, overlapping overlays, out-of-range indices). If Claude is unavailable (`ClaudeUnavailable`), `rule_decisions` is the keyword-matching fallback, so the pipeline never hard-fails on the API.
- **Time bases**: everything in the EDL is output-timeline seconds except `Segment.src_start/src_end` and `BRoll.src_start` (seconds into the b-roll file, so a clip can start partway into a long recording; `planner.broll_src_start` pulls it back so the clip never runs out, and stills ignore it; a brief names a moment as `` `file.mov@4:12` ``). `Speaker.segmentFrames` rounds the running total, not each segment, to avoid A/V drift.
- **Briefs** pair with footage by filename: `briefs/<id>.brief.md` ↔ `inbox/<id>.mp4`. They may sit one subfolder down (`briefs/ugc/` holds the UGC portfolio set), so ids must be unique across folders. Brief is guidance; the transcript is the source of truth.
- **Moments** (`pipeline/moments.py`, `config.yaml` `moments`): `reel index` splits each b-roll video of `min_seconds` or longer (a 20-minute screen recording) at scene changes (ffmpeg), reads the text on screen with Apple Vision (pyobjc, macOS only; elsewhere it's skipped) and has Claude describe one frame per moment (needs the API: with `--no-vision` or no key you get the on-screen text only, and incomplete results are retried next index). They're saved in `library/moments.json`, **not** the tracked `index.json`, because screen text can be personal; `Asset.moments` is `exclude=True` so it can't leak into the index. `compact_for_prompt` lists them under the clip as `#n m:ss-m:ss description | on screen: text`; the planner sets `BRollPick.moment` and `to_edl` turns it into `BRoll.src_start` (an explicit `src_start` from the brief wins; bad numbers are ignored). Apple Vision's `initWithURL_options_` must get `None`, not `{}`.
- **Media for Remotion** must live under `render/public/` (`staticFile`). `ingest.publish_to_render` hardlinks masters to `render/public/media/` and library assets to `render/public/library/`; EDL paths are relative to those.
- **Formats** (`render/src/formats/<name>/`, registered in `formats/index.ts`) are versioned. All visual constants live in the format's `theme.ts`. Don't restyle an existing format in place; copy to a new version so old EDLs re-render identically. `config.yaml` `format:` selects the one used for new plans; `reel plan --format <name>` overrides it per video (and tells the planner which look it is editing for).
- **Zooms and pauses**: decisions may include `zooms` (instant face-anchored punch-ins → `EDL.zooms`, rendered by `Speaker`) and `pauses` (restore cut silence after a word; `deadspace.add_pauses` extends a segment but never reaches the next raw word, so word indices are unchanged; applied in `steps.apply_pauses` before any overlay is timed). `edit.alternate_cut_zoom` toggles the old punch-in on every other cut. `planner.snap_zoom` moves a zoom edge within `edit.zoom_snap_s` of a cut onto that cut's frame (a zoom just after a cut looks like a second cut). `add_pauses` only restores detected silence, so it can't bring back speech removed from the transcript.
- **Format motion/geometry**: shared components read `theme.motion.transitions` and `theme.layout` (card height, face anchor, flow geometry). Graphics get the active format's theme through the `FormatTheme` context (provided by `GraphicsLayer`); `theme` exported from `primitives` is only the shared palette. `clean-bold-v2` = hard cuts, top-third card. `notebook-v1` = bold Inter type, still white one-word captions with a soft shadow (emphasised words switch to a larger Libre Bodoni italic instead of changing colour), playful overlays (paper title cards with yellow/red marker highlights, chips, toggles, stickers, phones) that pop in fast with a small bounce and tilt, no progress bar; it uses its own hook/pop-up components (`components/notebook/`). `notebook-v2` = the same look with instant b-roll cuts (`broll.cut`) and compact 4-row chips (`notebook.compactChips`). `notebook-v3` (current default) adds: 2-3 word captions with the spoken word in yellow just below the chin (`captions.maxChars|highlightCurrent`); top cards between `layout.safeTop` and `layout.cardBottom` (below the app's top bar, above the head); code cards sized to their text with coloured `# ` section labels and no line numbers (`codeCard`); graphics that pick out what's being said and relight afterwards (`focus`, logic in `graphics/logic.ts` `codeFocus`/`chipsFocus`); and a slow push-in on long takes (`motion.drift`, logic in `components/motion.ts`). After changing shared render code, render stills of an older format before and after and compare pixels. The `Theme` type allows optional extras (`captions.shadow|emphasisColors|playful|still|emphasisFont|emphasisScale`, `notebook` block in `formats/extras.ts`); shared components must keep the old look when they're absent.
- **Landscape**: a brief with `orientation: landscape` is ingested at 16:9 (`config.yaml` `output.landscape`, 1920x1080) and planned in `landscape-v1` (notebook-v3's look retuned for a short, wide frame); `to_edl` gets `size` and forces all b-roll to `full`. Shared components that need the frame height must use `useVideoConfig().height`, not 1920. `landscape-cinematic-v1` adds `captions.byShot`: captions shrink and drop low over full b-roll and grow during punch-ins (the shot is read at each chunk's first word; `Captions` gets `broll`/`zooms`). Select it with `--format landscape-cinematic-v1`.
- **Road to $1k** (`road-to-1k-v1`, `--format road-to-1k-v1`): the series' 16:9 look, copied from the hand-edited pilot: dimmed footage with a vignette, 1-2 word white captions with Playfair Display italic emphasis, and `title` pop-ups and the hook drawn as kinetic titles (`components/kinetic/`: words appear as spoken, `*phrase*` is a red serif accent, gold for numbers; captions hide meanwhile). a title with `\n` lines and no `*` is a white stack in growing sizes; `sound.formats` swaps its b-roll sound to a click and keeps red titles silent; `edit.formats` turns punch-ins off. Its cover is 9:16 (`theme.cover.portrait|kinetic|focusX`) set in the series' italic: white, centred on a darkened frame (`centred|textColor|scrim`). Series rule: captions and cover are rooted in "baby steps"; the cover's only text is "baby steps" (brief frontmatter `cover: "*baby*\n*steps*"`).
- **Cover images**: `EDL.cover` (`title` with `*highlight*`, `time` in output seconds) is rendered by the `Cover` composition (`components/cover/`) as a separate JPEG, never part of the video: a clean speaker frame (no captions/overlays) plus the format's title card, anchored inside the profile grid's centred 3:4 crop (`work/<id>/cover.grid.jpg` shows that crop). The planner suggests it (`Decisions.cover`); a brief's `cover:` frontmatter line overrides the title. `reel preview`/`render` write it when the EDL has one. `reel cover --title/--time/--raw-time/--card-bottom` edits `edl.json` only, so re-planning replaces those. `--raw-time` (`cover.source_time`) takes any frame of the raw recording, e.g. a closed-mouth moment in a cut pause; the planner only picks spoken words. `--card-bottom` (`cover.card_bottom`, min 270 = still inside the grid crop) lowers the card when it covers the face. Style lives in `theme.cover` (default `DEFAULT_COVER`).
- **Retention edits** (all in Python, so they're in `edl.json` and hand-editable; settings under `config.yaml` `edit`): `jumps.py` finds splices already in the raw footage (a one-frame change far above its neighbours) and trims them off a section edge if only silence is lost, else splits the section so it counts as a cut (word indices never change; the plan log says what it did). `retention.fill_static` adds cut-to-cut punch-ins where nothing new appears for `max_static_s`. **Cold open** (`EDL.cold_open`): a silent clip before the first word, only when the brief says ``Cold open: `file` ``; `retention.add_cold_open` shifts every output time after it, so the first segment starts at `cold_open.duration` (renderer, `Cover` and review pack all offset by it). `to_edl` also keeps a graphic that ends near the video's end up until the end, and forces portrait b-roll to `full` (the library index records `width`/`height`).
- **Sound** (`sound.py`, `config.yaml` `sound`): the same sound per event type (section, pop-up, graphic step) is added automatically; the planner's sfx are only kept as accents outside that palette. `audio.normalise` reaches the loudness target with gain into a limiter (ffmpeg's `loudnorm` stops short on quiet speech).
- **Writing briefs:** follow `briefs/_TEMPLATE.md` for every new or substantially rewritten brief (`ideas.render_body` produces the same layout; `ideas.FILMING_RULES`/`RECORDING_RULES` and the template must match). What the creator needs on filming day comes first and stays short; editor notes go last. Plan 3-6 short screen recordings, one of them the cold open, with proof for every claim of a result.
- Tunables (deadspace thresholds, Whisper model, Claude model, overlay limits, loudness, image-gen model/style) are in `config.yaml`, not code.

### Planning modes (`config.yaml` `planning_mode`, overridden by `--api`/`--handoff`/`--rules`)
- `api`: `claude.ask` / `graphics_agent.build` / `needs.plan_needs` call the Anthropic API. This is the original path and must keep working unchanged.
- `handoff` (`pipeline/handoff.py`): `reel plan` writes `work/<id>/handoff.md` (the same `planner.build_prompt` + `planner.SYSTEM` + schemas) and raises `AwaitingHandoff`. The `/reel-handoff` project skill (`.claude/skills/reel-handoff/`) has Claude Code write `needs.json` and/or `decisions.json` (and custom components, checked with `reel graphic-check`). Decisions are tied to a hash of the transcript words, so stale ones are moved aside, never silently misapplied. No Anthropic API calls happen in this mode.
- `rules`: `planner.rule_decisions`, no AI.
- Shared prompt builders (`planner.build_prompt`, `ideas.build_prompt`) keep API and handoff requests identical. Change prompts there, not in one mode only.

### Explainer graphics (`render/src/graphics/`)
- Catalog templates `bst`, `array`, `code`, `flow` (`direction` lr|tb), `stack` (`boxes`|`cars` driveway, optional input-token row), `chips` (rows of icon pills/logo tiles linked by hand-drawn arrows, drawn on the footage, no card) and `toggles` (settings panel with switches over dimmed footage) are a typed discriminated union (`GraphicSpec` in `edl.py`). Each is a **pure function of (spec, absolute time)**: state machines live in `graphics/logic.ts` (vitest-tested), components only draw. Op `at` times and `CustomSpec.beats` are absolute output seconds; components get `offset` (graphic start) because frames inside a `Sequence` are relative.
- Pop-up kinds: `text`, `emoji`, `image`/`video` (overlays/ assets), plus `title` (paper card, `*word*` = marker highlight), `statement` (big lines over dimmed footage, `\n` breaks, `*word*` accents; the planner only uses one where the brief explicitly names the line, as `Statement: "<line>"` in the shot notes, and briefs must say where), `logo` (`si:<simple-icons slug>` sticker; stickers don't claim time, so they may overlap other overlays) and `phone` (a broll/ or overlays/ asset in a tilted phone frame). clean-bold formats degrade these gracefully and strip the `*` marks. Icons: Lucide names (kebab-case, `lucide-react`) or `si:<slug>`; `planner._icon` resolves brand names and blanks unknown ones.
- Planner emits a flat `GraphicPick` (structured-output friendly; chips/toggles use `items` + `joiner`); `planner.graphic_from_pick` builds and validates the typed spec, and invalid picks are silently dropped. Overlay priority in `to_edl`: graphics > b-roll > pop-ups.
- Adding a template: Pydantic spec in `edl.py` → regenerate types → state fn in `logic.ts` + component → case in `GraphicsLayer.tsx` → describe it in `planner.SYSTEM` and map it in `graphic_from_pick`.
- `custom` picks go to `pipeline/graphics_agent.py`: a Claude tool-runner loop (write → `tsc` → render stills via `render/scripts/stills.mjs` + `GeneratedPreview` composition → look → fix → finish). Output is sandboxed to `render/src/generated/<video>/` with a static import/API allow-list; `generated/index.ts` is rewritten by the agent, so don't hand-edit it. If the agent fails, the graphic becomes a text pop-up.

### Sourced visuals (`pipeline/sources/`), approve-first
- `steps.gather_visuals` (Claude only) asks for needs: `logo` (Simple Icons, offline from `render/node_modules/simple-icons`, rasterised with Playwright), `screenshot` (**only** URLs listed in the brief's `urls:`; captured with a mobile viewport at the split card's aspect, filed as b-roll, and always shown in split mode, because anything smaller is unreadable), `generated` (Gemini "Nano Banana" image model through OpenRouter's Image API; `image_gen.provider: google` calls Google directly instead; every returned image is saved as a real PNG). Fetched files sit in `work/<id>/candidates/` and `reel plan` raises `AwaitingApproval` until each one is approved or rejected.
- Approved assets record `source/licence/origin` in `library/provenance.json`, merged into the index. No general web image search, by design (copyright).

## Brief review (before the creator films)

Covers only briefs the creator plans to film (`film: true`, status `idea`), never every `reel ideas` result.

- When the creator asks for a brief for a video they've chosen, or says they'll film one, run `uv run reel film <id>`.
- **Run a brief review** whenever output says `BRIEF REVIEW PENDING for <id>`, and after you create or substantially rewrite a to-film brief (run `uv run reel brief-pack <id>`, then review). Typo fixes don't need one. If you're changing several things, review once at the end.
- Launch a **fresh** general subagent with only: the brief id, the project directory, and "Read and follow `.claude/skills/brief-review/SKILL.md`; you are the reviewer." Don't pass your opinion or what you changed.
- Summarise: verdict, scores, top 3 changes with their suggested wording, unsettled claims, lines not to skip, the before-filming checklist; link `reviews/briefs/<id>.md`. Say where you disagree.
- **Suggestions only.** Don't edit the brief unless the creator asks. Applying suggestions changes the brief, so it becomes pending again: re-review once, then stop and let the creator decide.

The creator can run it any time with `/brief-review <id>`, on any brief. `config.yaml` `review.briefs_auto` turns off the automatic prompts. `pipeline/brief_review.py` measures what code can (length at the creator's real pace, blanks, numbers to verify, clip existence and orientation, statement lines, named formats, UGC length and banned phrases). It reads `reviews/lessons.md` but never writes it: lessons come only from finished videos. Reports live in `reviews/briefs/`, never in `briefs/`. Standards shared by both reviewers are in `.claude/rubrics/engagement.md`. `reviews/preferences.md` holds the creator's settled decisions, which both reviewers read after their first impression and don't argue against. When the creator rejects a review suggestion for good, or approves something a reviewer would keep flagging, add it there (their decisions only, never your own opinion), and remove any lesson in `lessons.md` that contradicts it.

## Video review (before the creator watches)

**Whenever `reel preview` or `reel run` output says `REVIEW PENDING for <id>`** (whether you ran it or the creator did and you can see the output), run the review before presenting the preview:

1. Launch a **fresh** general subagent. Prompt it with only: the video id, the project directory, and "Read and follow `.claude/skills/reel-review/SKILL.md`; you are the reviewer." Don't pass the brief, your opinion, what you changed or what to check: you made the edit, so the reviewer must judge it cold.
2. When it finishes, give the creator a short summary: verdict, six scores, top 3 fixes, times to check. Link `work/<id>/review.md`. Say where you disagree, but don't quietly drop findings.
3. **The review only suggests.** Never apply a fix to the edit, brief or code unless the creator asks.

The creator can run it any time with `/reel-review <id>`. `config.yaml` `review.auto` turns the automatic pack off. `pipeline/review.py` builds the pack (frames, timed transcript, overlays, pacing measurements; the brief is a separate file so the first impression is cold), validates the answer, and keeps `reviews/` (`log.jsonl`: reviews and real post results; `lessons.md`: reviewers' reusable lessons, which `planner.build_prompt` (`[edit]`) and `ideas.build_prompt` (`[script]`/`[filming]`) include; the creator may delete lines). A comparison with "your usual" stays `unknown` until 3 posted videos have results. Its rubric is `.claude/skills/reel-review/rubric.md`; the shared standards and sources are in `.claude/rubrics/engagement.md`.

## Parallel Interactive Subagents

When asked to delegate independent tasks to parallel subagents that require user supervision or tool approvals:

1. Run `~/Documents/interactive-subagents.sh --no-attach "Prompt 1" "Prompt 2" ...` via the bash tool.
2. Make each prompt self-contained with explicit file paths and clear completion criteria so subagents do not edit the same files simultaneously.
3. Immediately tell the user: "Subagents are running. Open a new Warp tab and run `tmux -CC attach -t interactive-subagents` to watch and approve their changes."
