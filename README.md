# Reel Editor

Turns raw vertical talking-head footage into finished 1080×1920 Reels: dead air and filler words cut, animated captions, b-roll, pop-ups, sound effects, explainer graphics (trees, arrays, code, flow diagrams) and one consistent visual format. Every video gets a preview you review before the final render.

## Setup (once)

```bash
brew install ffmpeg uv
uv sync && uv run playwright install chromium
cd render && npm i && cd ..
cp .env.example .env        # add ANTHROPIC_API_KEY (OPENROUTER_API_KEY optional, for AI images)
```

Set your channel's niche, audience, tone and CTA in `config.yaml` → `channel:`.

## Walkthrough: one reel, start to finish

**1. Stock your library.** Drop files into `library/broll/`, `sfx/`, `music/` and `overlays/`. Descriptive filenames help (`server-room-lights.mp4`, `whoosh.wav`).
```bash
uv run reel index
```

**2. Get an idea.**
```bash
uv run reel ideas --count 3 --topic "data structures"
#   ▶ bst-search-explained
#     hook: Why binary search trees find anything in 20 steps
#     film as: inbox/bst-search-explained.mp4
```
Open `briefs/bst-search-explained.brief.md` and edit it if you like. To allow a docs screenshot, add the page under `urls:`.

**3. Film it.** Read the script, then save the video as `inbox/bst-search-explained.mp4`. The filename pairs it with its brief.

**4. Plan the edit.**
```bash
uv run reel plan bst-search-explained
```
If the plan fetched logos, screenshots or AI images, it pauses so you can approve them:
```bash
uv run reel candidates bst-search-explained       # numbered contact sheet opens
uv run reel approve bst-search-explained 1 3      # keep 1 and 3, discard the rest
uv run reel plan bst-search-explained             # continue
```

**5. Review.**
```bash
uv run reel preview bst-search-explained          # half-res preview opens
```
Not right? Choose one:
- `uv run reel plan bst-search-explained --notes "punchier hook, less b-roll"`
- Edit `work/bst-search-explained/edl.json` directly, then preview again
- `cd render && npm run studio` to scrub frame by frame

**6. Render.**
```bash
uv run reel render bst-search-explained           # → out/bst-search-explained.mp4
```

Have a backlog? `uv run reel run` plans and previews everything new in `inbox/`.

## Planning modes: API vs Claude Code handoff

The edit decisions (hook, emphasis, b-roll, pop-ups, graphics, which visuals to fetch) can come from three places. Everything else (cutting, captions, fetching, rendering) is identical.

| Mode | Who decides | Cost | Flag |
|---|---|---|---|
| `api` (default) | Claude API, fully automatic | ~$0.20–0.40 per reel | `--api` |
| `handoff` | Claude Code, in a chat | No Anthropic API credits; uses your Claude subscription (AI-generated images are still billed by the image provider) | `--handoff` |
| `rules` | Keyword rules, no AI | Free | `--rules` (or `--no-claude`) |

Set the default with `planning_mode:` in `config.yaml`; a flag overrides it for one command. Flags work on `reel plan`, `reel run` and `reel ideas`.

### Walkthrough: the same reel in handoff mode

```bash
uv run reel plan bst-search-explained --handoff
#   ⏸  Request written to work/bst-search-explained/handoff.md.
#      In Claude Code run `/reel-handoff bst-search-explained`, then re-run `reel plan … --handoff`.
```

**1. In Claude Code**, type `/reel-handoff bst-search-explained`. Claude reads the request (transcript, library, rules) and either:
- asks for visuals first: it writes `needs.json` (e.g. the Python logo) and tells you to re-plan, **or**
- writes the edit straight away: `decisions.json`, validated against the schema.

**2. If it asked for visuals**, fetch and approve them, then go back to Claude Code:
```bash
uv run reel plan bst-search-explained --handoff      # fetches the logo, pauses for approval
uv run reel candidates bst-search-explained
uv run reel approve bst-search-explained 1
uv run reel plan bst-search-explained --handoff      # new request, now with the logo in the library
```
Run `/reel-handoff bst-search-explained` again, and Claude writes the decisions.

**3. Build the plan and preview:**
```bash
uv run reel plan bst-search-explained --handoff      # → work/bst-search-explained/edl.json
uv run reel preview bst-search-explained
```

**4. Revise by chatting.** Tell Claude Code "start the tree earlier and drop the logo". It edits `decisions.json`; then re-run `plan --handoff` and preview.

**5. Render:** `uv run reel render bst-search-explained`.

Custom graphics work too. Claude Code writes the component itself and checks it with `uv run reel graphic-check <id> <graphic index>`, which type-checks it and renders stills for Claude to look at. Ideas: `uv run reel ideas --handoff`, then ask Claude Code to answer `briefs/_ideas-request.md`, then run `reel ideas --handoff` again.

### What you touch in each mode

| Step | API mode | Handoff mode |
|---|---|---|
| Ideas | `reel ideas` | `reel ideas --handoff` → Claude Code → `reel ideas --handoff` |
| Plan | `reel plan <id>` | `reel plan <id> --handoff` → `/reel-handoff <id>` → `reel plan <id> --handoff` |
| Fetched visuals | Claude picks; you `candidates` / `approve` | Claude Code picks; you `candidates` / `approve` |
| Custom graphics | Built automatically | Claude Code builds them during `/reel-handoff` |
| Revisions | `reel plan <id> --notes "…"` | Ask Claude Code, then `reel plan <id> --handoff` |
| Preview / render | `reel preview` / `reel render` | Same |

## Commands

| Command | Does |
|---|---|
| `reel ideas` | Generates briefs to film |
| `reel briefs` | Lists briefs and their status |
| `reel index` | Indexes `library/` |
| `reel plan <id>` | Cuts, transcribes and plans the edit; `--notes` to steer; `--api` / `--handoff` / `--rules` to choose who decides |
| `reel graphic-check <id> <n>` | Handoff mode: checks Claude Code's custom graphic and renders stills |
| `reel candidates` / `reel approve` | Reviews fetched visuals |
| `reel preview <id>` / `reel render <id>` | Renders a preview / the final video |
| `reel promote <video>/<Name>` | Keeps a good AI-written graphic as a template candidate |

## Customising

| Change | Where |
|---|---|
| Colours, fonts, caption style | `render/src/formats/clean-bold-v1/theme.ts` (for a new look, copy it to a new versioned folder and set `format:` in `config.yaml`) |
| Cut aggressiveness, filler words | `config.yaml` → `deadspace:` |
| B-roll / pop-up / graphic limits, Claude model | `config.yaml` → `claude:` |
| AI image style | `config.yaml` → `image_gen:` |

Don't hand-edit generated files: `library/index.json`, `library/provenance.json`, `render/src/generated/index.ts`, `render/src/edl.types.ts`. In `work/`, edit only `edl.json`.

## Development

```bash
uv run pytest                     # Python tests
cd render && npx vitest run       # graphics logic tests
cd render && npm run typecheck
```

The same checks run in GitHub Actions (`.github/workflows/ci.yml`) when pipeline or render logic changes.

See `CLAUDE.md` for the architecture.
