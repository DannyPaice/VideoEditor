---
id: ugc-claude-code-build
hook: Nobody's ever going to download this app. That's the point.
cta: What's the small annoying thing in your week? Describe it to Claude Code.
status: idea
broll_tags:
  - ugc
  - claude
  - claude-code
  - terminal
  - app-demo
  - screen-recording
  - phone
  - exams
urls: []
---

> UGC PORTFOLIO PIECE (app demo, told as a story), not sponsored. Shared rules and hook pack instructions are in `README.md`. BUILD THE APP FIRST, then fill in the [brackets] with what really happened. If the first version was broken, say so and show the fix.

## The angle

Most AI build videos sell speed ("it took me x minutes"). This one sells the reason to build at all. Every app on your phone was made for millions of people; with Claude Code you can make one for exactly one person. The build time is mentioned in passing, not as the hook.

## The build

The app: an exam countdown. It's small, visual and makes sense to anyone. The prompt:

> "Build me a web page that counts down the days to each of my exams, with the closest one at the top in red."

Start in an empty folder and record the whole run. Use your real exam dates (the countdown has to be true) with made-up course names.

## Talking points

- Hook: nobody will ever download this app, and that's the point
- Every app on my phone was built for millions of people; my problem was tiny
- The problem: [four] exams coming up, and I kept losing track of which one was next
- The exact sentence I typed into Claude Code, on screen
- It builds while I watch; the result, being used
- One honest follow-up change, asked for in plain English
- Payoff: software that does one thing for one person, and doesn't need to be on the App Store
- CTA: what's your small annoying problem? Describe it to Claude Code

## Script

Nobody's ever going to download this app. That's the point.

[scroll phone broll] Every app on my phone was built for millions of people. But my problem was tiny: [walking around campus + library broll] I've got four exams coming up, and I kept losing track of which one was next [mouse click sound affects for transitions ].

So I opened Claude Code, [zoom into face] and this is all I typed [spin around transition into laptop]: a countdown to each of my exams, with the closest one at the top in red.

Claude Code [claude mascot pop up animation] does all the work while I watch. [claude working on laptop] About [x] minutes later, there it was [show the app].

I wasn't totally happy, so I just told it: [typing overlay] "The dates look cramped, can we space them out a bit?" And there we go.

It does one thing, for one person. It's not on the App Store, and it doesn't need to be.

[zoom into face] What's the small annoying thing in your week? [claude mascot animation overlay] Describe it to Claude Code.

## Hook pack

The body starts at "Every app on my phone". Version A is the main cut. The ending ("It's not on the App Store…") answers hook A, but it still closes the story for B and C.

| Version | Angle                      | Hook                                                                       | First visual                              |
| ------- | -------------------------- | -------------------------------------------------------------------------- | ----------------------------------------- |
| A       | Personal software          | "Nobody's ever going to download this app. That's the point."              | Shot 1: the red countdown on the laptop   |
| B       | The problem as a character | "My calendar knows exactly when my exams are. It just doesn't care."       | Shot 3: your real calendar with the exams |
| C       | The viewer's own problem   | "Everyone has one small, annoying problem that no app fixes. Here's mine." | You, straight to camera, then shot 1      |

If a real moment fits better (for example, studying for the wrong exam first), use it as a hook D. Only if it really happened.

## Shot notes

Face to camera at your desk with the laptop in frame. Tell it like a story to a friend: a little dry on the hook (you know it sounds odd), relatable on the problem, quietly pleased on "there it was". Keep reactions small; overacting reads as an ad. Pause one second after the hook, so B and C can be swapped in cleanly. Say "It does one thing, for one person." slower; it's the line the video is built on. Leave a beat after it.

If the cut runs past 45 seconds, trim "Claude Code does all the work while I watch" and let the timelapse carry that moment. Don't cut the ending; it's the payoff of the hook.

### Shot list

A-roll is the talking head; the b-roll shots below are recorded separately and added to `library/broll/` (tags: ugc, claude-code, app-demo, screen-recording).

| #   | Script line                                         | What to show                                                                   | How to capture                                                                                                            | File in `library/broll/`       | Mode  | Status          |
| --- | --------------------------------------------------- | ------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------- | ------------------------------ | ----- | --------------- |
| 1   | "Nobody's ever going to download this app."         | The finished countdown on your laptop, closest exam in red                     | Phone over your shoulder, slow push in toward the screen (more native than a screen recording). Film after the build      | `ugc-build-hook-countdown.mov` | full  | ⏳ After build  |
| 2   | "Every app on my phone was built for millions"      | Your thumb scrolling through your phone's home screen and App Library          | Film the phone from above with a second device, or screen-record it. Turn off notifications; no badges or private apps    | `ugc-build-phone-apps.mov`     | full  | ⏳ To record    |
| 3   | "I kept losing track of which one was next"         | Where your exam dates really live now (calendar, Blackboard, notes), scrolling | Screen recording. Only the real setup, not a staged mess. Hide other events, names and grades. Also hook B's first visual | `ugc-build-problem.mov`        | split | ⏳ To record    |
| 4   | "this is all I typed" through "at the top in red"   | Typing the prompt into Claude Code and pressing enter                          | Screen recording, text zoomed until it's readable on a phone                                                              | `ugc-build-prompt.mov`         | split | ⏳ During build |
| 5   | "Claude Code does all the work while I watch"       | Claude Code writing the files                                                  | Screen recording of the whole run, sped up 4–8× in the edit                                                               | `ugc-build-working.mov`        | split | ⏳ During build |
| 6   | "there it was"                                      | Opening the app for the first time and scrolling it                            | Screen recording, browser window resized to tall (9:16)                                                                   | `ugc-build-result.mov`         | full  | ⏳ During build |
| 7   | "so I just told it" through "space them out a bit?" | You asking for the change, with a zoom on the input                            | Screen recording. Use whatever input you really used: if it's macOS dictation, don't present it as a Claude Code feature  | `ugc-build-fix-ask.mov`        | split | ⏳ During build |
| 8   | "And there we go."                                  | The cramped dates, then the spaced-out version                                 | Screen recording of the page reloading after the fix, or two short clips cut together                                     | `ugc-build-fix-result.mov`     | full  | ⏳ During build |
| —   | "It does one thing, for one person." to the CTA     | Stays on you                                                                   | A-roll                                                                                                                    | —                              | —     | —               |

Mode: split shots show in a wide card (about 2:1), so record them wide. Full-screen shots should be tall (9:16).

Recording tips:

- Cmd + Shift + 5 → "Record Selected Portion". Record wide for split shots and tall for full-screen ones.
- Before recording: check that no `.env` file, API key, account email, usage or billing details, or private folder path is on screen. Close other tabs and turn on Do Not Disturb.
- Keep the full, unsped build recording: it's raw footage you can offer brands.

Order of work: (1) record shots 2 and 3; (2) do the build, recording shots 4–8; (3) fill in the [brackets]; (4) film shot 1 with the finished app; (5) film the A-roll, then hooks B and C as separate takes; (6) save the main version as `inbox/ugc-claude-code-build.mp4` and run `uv run reel index`.

### Edit notes (plain UGC look)

- Product on screen from the first second: shot 1 full screen under the hook, then cut to you on "That's the point."
- Shot 2 full screen on "Every app on my phone" through "millions of people", then back to you for "But my problem was tiny".
- Shot 3 split on "I kept losing track".
- Shot 4 split on "this is all I typed" through "in red"; shot 5 split (sped up) on "does all the work while I watch".
- Shot 6 full screen on "there it was". This is the first payoff, so let it hold for a beat.
- Shot 7 split with a zoom on the input on "so I just told it"; shot 8 full screen on "And there we go."
- "It does one thing, for one person." to the CTA stays on you, with a small punch-in on "for one person".
- A small "sped up" text note while shot 5 is on screen. No explainer graphics, logo stickers or music. At most one soft click SFX on the enter key in shot 4.
