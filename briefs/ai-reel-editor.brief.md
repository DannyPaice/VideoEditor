---
id: ai-reel-editor
hook: I built an AI that edits my Reels for me. Including this one.
cta: Save this workflow for your next project, and comment one thing you'd want automated.
status: idea
broll_tags:
  - terminal
  - code
  - laptop
  - screen-recording
  - editing
  - working
urls: []
---

## Talking points

- Hook: this Reel was edited by an AI pipeline I built
- Proof: editing by hand took about two hours; the first edit now takes ten minutes
- The trick works for any boring task: break it into small steps, then hand each step to a tool that can do that one job
- Editing is really four steps: transcribing, cutting, planning, rendering
- Example: AI writes the transcript, then the silences get trimmed out
- Why it works: AI is bad at doing a whole job in one go, but great at one small, clear step
- Honest limitation: the edits aren't as polished as by hand; I picked speed over perfection, so I still watch every edit
- CTA: save the workflow, and comment one thing you'd want automated

## Script

I built an AI that edits my Reels for me. Including this one.

I used to edit every video by hand, and it took me about two hours. Now the first edit takes ten minutes. Here's how you can use the same trick on any boring task.

First, break the job into small steps. Editing is really just four.
Transcribing what I say.
Cutting out the gaps.
Planning the edits.
Rendering the overlays.

Then hand each step to a tool that can do that one job. For me, that was using AI to write the transcript, and then trimming out the silences.

Here's why it works: AI is pretty bad at doing a whole job in one go. But give it one small, clear step, and it's great.

Is it perfect? No. The edits aren't as polished as when I did them by hand. But I picked speed over perfection, and I still watch every edit before it goes out.

Save this workflow for your next project, and comment one thing you'd want automated.

## Shot notes

Talking head, quiet room, good light, calm and a bit proud: you're showing a friend something cool you made. Leave a beat after "Including this one." Count four fingers through the steps, one on each of "Transcribing", "Cutting", "Planning" and "Rendering", with a short pause after each step. Say the limitation ("Is it perfect? No.") a little slower and plainer: it's an honest moment, not a joke. Leave a beat after "No."

### Shot list (b-roll)

Film the outputs, not the commands. Running commands is boring to watch; what each step produces is the interesting part.

| #   | Script line                                     | What to show                                                           | How to capture                                                                            | File in `library/broll/`                     | Mode  | Status                         |
| --- | ----------------------------------------------- | ---------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- | -------------------------------------------- | ----- | ------------------------------ |
| 1   | "Including this one."                           | The raw take of that same line, with the pause or "um" left in         | No extra filming: after filming, cut 3–4s from `inbox/ai-reel-editor.mp4`                 | `raw-take-including-this-one.mp4`            | split | ⏳ Cut after filming           |
| 2   | "using AI to write the transcript"              | `work/<id>/transcript.json` scrolling, words and timestamps readable   | Screen recording, editor zoomed ~200%                                                     | `transcript-json-scroll.mov`                 | full  | ✅ Recorded (portrait, 3.7s)   |
| 3   | "and then trimming out the silences"            | Same moment before (raw, with "um… so") then after (clean)             | Two clips from an already-processed reel, e.g. `hackathon-idea-tips` inbox file vs `out/` | `before-after-comparison.mov`                | split | ✅ Recorded (landscape, 6.8s)  |
| 4   | "But give it one small, clear step"             | Claude Code writing the edit decisions in handoff mode, text streaming | Screen recording of a real `/reel-handoff` run, sped up 4–8×                              | `claude-handoff-interaction-sideon-view.mov` | split | ✅ Recorded (landscape, 7.5s)  |
| 5   | "Here's how you can use the same trick"         | Remotion Studio, scrubbing so captions, zooms and graphics play out    | `cd render && npm run studio -- --props=../work/hackathon-idea-tips/props.json`, then record the preview + timeline while dragging the playhead | `remotion-studio-scrub.mov` | full  | ✅ Recorded (portrait, 6.4s)   |
| 6   | "I still watch every edit before it goes out"   | Pressing play on `preview.mp4` and watching                            | Screen recording, or phone over the shoulder                                              | `preview-playback.mov`                       | —     | Skipped (optional)             |

Mode: split b-roll shows in a wide card (about 1.8:1) and crops to fill, so portrait clips lose most of their height there. Portrait clips (2, 5) go full screen; landscape clips (1, 3, 4) go split.

Recording tips:

- Cmd + Shift + 5 → "Record Selected Portion". Record wide (about 2:1) for split shots, or tall (9:16) for full-screen shots.
- Zoom the terminal and editor so text is readable on a phone. Dark themes, to match the charcoal format.
- Never show `.env` or anything with API keys. Close that tab before recording.
- Speed up anything that's just waiting. Real-time terminal footage reads as slow.
- Tags when indexing: screen-recording, editing, terminal, ai, before-after. Then run `uv run reel index`.

Order of work: (1) film the talking head and save it as `inbox/ai-reel-editor.mp4`; (2) record the screen captures, using a pipeline run on an existing reel for the Claude Code clip; (3) cut shot 1 from the new footage; (4) `uv run reel index`; (5) plan the reel.

### Edit notes

Graphics and b-roll share the top card and can't overlap, so they alternate:

- Hook ("I built an AI that edits my Reels for me.") stays on the speaker. Shot 1 as split b-roll on "Including this one.", then back to the speaker.
- Pop-up "2 hrs → 10 min" on "Now the first edit takes ten minutes", with a whoosh.
- Shot 5 (Remotion Studio), full screen, on "Here's how you can use the same trick on any boring task", to show the result early.
- Flow graphic, titled "How it edits": "Transcribe" → "Cut" → "Plan" → "Render" (kind plain, server for "Plan"). Starts on "break the job into small steps"; reveal each node on its step word ("Transcribing", "Cutting", "Planning", "Rendering"), then traverse the whole path, and end before "Then hand each step to a tool".
- Shot 2 (full screen) on "using AI to write the transcript", shot 3 (split) on "trimming out the silences".
- Shot 4 (split) on "But give it one small, clear step", showing AI doing one step well.
- The limitation stays on the speaker: no b-roll or graphics from "Is it perfect?" to "as when I did them by hand". Zoom on "Is it perfect? No." Pop-up "Speed > perfection" on "I picked speed over perfection".
- CTA on the speaker. (Shot 6 is skipped, so "I still watch every edit" stays on the speaker too.)

Emphasise "two hours", "ten minutes", "four", "transcribing", "cutting", "planning", "rendering", "one small, clear step", "not perfect", "speed over perfection", "save" and "comment" in the captions. Whoosh on each node reveal; pop SFX on the "Speed > perfection" pop-up.
