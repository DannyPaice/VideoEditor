# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

An automatic Reels editor for a tech/coding talking-head channel: raw vertical footage + a reusable asset library → finished 1080×1920 posts with deadspace removed, animated captions, b-roll, pop-ups and SFX in one consistent, versioned visual format. Workflow is review-first: plan → preview → (optional hand edits) → final render.

## Commands

Setup: `brew install ffmpeg uv` · `uv sync` · `uv run playwright install chromium` · `cd render && npm i` · put `ANTHROPIC_API_KEY` (and optionally `GEMINI_API_KEY` for AI images) in `.env` (see `.env.example`).

```bash
uv run reel ideas --count 5 [--topic "..."]   # Claude writes briefs/<id>.brief.md to film
uv run reel briefs                            # list briefs + status (idea/filmed/planned/rendered)
uv run reel index [--no-vision]               # (re)index library/ → library/index.json
uv run reel plan <id-or-file> [--notes "..."] [--no-claude] [--format notebook-v1]   # → work/<id>/edl.json (may pause for approval)
uv run reel candidates <id>                   # contact sheet of fetched visuals awaiting approval
uv run reel approve <id> 1 3 | --all | --none # approved → library/*/fetched/, rest deleted; then re-run plan
uv run reel promote <id>/<Name>               # copy an agent-written graphic to render/src/graphics/candidates/
uv run reel preview <id>                      # half-res render → work/<id>/preview.mp4
uv run reel render <id>                       # final → out/<id>.mp4 (loudness-normalised)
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
- **Time bases**: everything in the EDL is output-timeline seconds except `Segment.src_start/src_end`. `Speaker.segmentFrames` rounds the running total, not each segment, to avoid A/V drift.
- **Briefs** pair with footage by filename: `briefs/<id>.brief.md` ↔ `inbox/<id>.mp4`. Brief is guidance; the transcript is the source of truth.
- **Media for Remotion** must live under `render/public/` (`staticFile`). `ingest.publish_to_render` hardlinks masters to `render/public/media/` and library assets to `render/public/library/`; EDL paths are relative to those.
- **Formats** (`render/src/formats/<name>/`, registered in `formats/index.ts`) are versioned. All visual constants live in the format's `theme.ts`. Don't restyle an existing format in place; copy to a new version so old EDLs re-render identically. `config.yaml` `format:` selects the one used for new plans; `reel plan --format <name>` overrides it per video (and tells the planner which look it is editing for).
- **Zooms and pauses**: decisions may include `zooms` (instant face-anchored punch-ins → `EDL.zooms`, rendered by `Speaker`) and `pauses` (restore cut silence after a word; `deadspace.add_pauses` extends a segment but never reaches the next raw word, so word indices are unchanged; applied in `steps.apply_pauses` before any overlay is timed). `edit.alternate_cut_zoom` toggles the old punch-in on every other cut.
- **Format motion/geometry**: shared components read `theme.motion.transitions` and `theme.layout` (card height, face anchor, flow geometry). Graphics get the active format's theme through the `FormatTheme` context (provided by `GraphicsLayer`); `theme` exported from `primitives` is only the shared palette. `clean-bold-v2` = hard cuts, top-third card. `notebook-v1` = bold Inter type, still white one-word captions with a soft shadow (emphasised words switch to a larger Libre Bodoni italic instead of changing colour), playful overlays (paper title cards with yellow/red marker highlights, chips, toggles, stickers, phones) that pop in fast with a small bounce and tilt, no progress bar; it uses its own hook/pop-up components (`components/notebook/`). The `Theme` type allows optional extras (`captions.shadow|emphasisColors|playful|still|emphasisFont|emphasisScale`, `notebook` block in `formats/extras.ts`); shared components must keep the old look when they're absent.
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
- `steps.gather_visuals` (Claude only) asks for needs: `logo` (Simple Icons, offline from `render/node_modules/simple-icons`, rasterised with Playwright), `screenshot` (**only** URLs listed in the brief's `urls:`; captured with a mobile viewport at the split card's aspect, filed as b-roll, and always shown in split mode, because anything smaller is unreadable), `generated` (Gemini "Nano Banana" image model via `client.interactions.create`; Imagen was shut down 2026-08). Fetched files sit in `work/<id>/candidates/` and `reel plan` raises `AwaitingApproval` until each one is approved or rejected.
- Approved assets record `source/licence/origin` in `library/provenance.json`, merged into the index. No general web image search, by design (copyright).

## Parallel Interactive Subagents

When asked to delegate independent tasks to parallel subagents that require user supervision or tool approvals:

1. Run `~/Documents/interactive-subagents.sh --no-attach "Prompt 1" "Prompt 2" ...` via the bash tool.
2. Make each prompt self-contained with explicit file paths and clear completion criteria so subagents do not edit the same files simultaneously.
3. Immediately tell the user: "Subagents are running. Open a new Warp tab and run `tmux -CC attach -t interactive-subagents` to watch and approve their changes."
