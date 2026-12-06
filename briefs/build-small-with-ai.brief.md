---
id: build-small-with-ai
hook: I stopped asking AI to build the whole app at once. It was the slowest way to build it.
cta: Save this for your next project — which one are you skipping?
status: idea
broll_tags:
  - screen-recording
  - coding
  - ai
  - hackathon
urls: []
film: true
---

> **Check first:** these have to be true before you film.
>
> - **About you:** you really did stop asking for whole apps, it really was slower for you, and you learned this at a hackathon.
> - **Your tool reads the rules file at the start of every chat:** check where it loads it from (Claude Code reads `CLAUDE.md`; link at the bottom). If yours doesn't, change tip 3.

## Before you film

- [ ] Use all three tips on one small real feature, so every result you show is one you saw.
- [ ] Write the rules file you'll show: your real stack, folder structure and rules.
- [ ] Try tip 1's prompt word for word.
- [ ] Record the screen clips below. Use demo data, so no real user details show.
- [ ] Read the script aloud once and change anything that doesn't sound like you.

## Talking points

- Hook: asking AI for the whole app at once was the slowest way to build
- Credibility: learned the hard way at a hackathon; three things fixed it
- Tip 1: plan first (say the prompt)
- Tip 2: one piece at a time (build, test, save, move on)
- Rehook: the last one means you stop repeating yourself
- Tip 3: a rules file your tool reads every chat
- The ask: recap, save + comment which one you're skipping

## Script

"Just get chat to one-shot the whole thing." That's what I'd say if I was a noob. Here's how to actually build with AI so you don't waste time.

I learned this the hard way in projects and hackathons. And here are three things that fixed it.

Tip one, plan first. Before any code, ask: "Give me a step-by-step plan, and ask me questions first." Most of my bad code came from AI guessing what I meant.

Tip two, one block at a time. Build it, test it, save it, then move on. A mistake in one feature is easy to find. In a whole app, it isn't.

But small pieces don't help if it forgets your setup in every new chat.

Tip three, give it a rules file. Your stack, folder structure, and rules — like use TypeScript, don't add new libraries. Your tool reads it at the start of every chat, so you don't have to explain your project twice.

Plan first. Build small. Give it rules. Save this for your next project.

## How to film

- **Frame:** top of your head about 40% down the screen and your chin above 60%. Cards go above your head; captions sit just under your chin.
- **Background:** check the whole frame, edges and shelves too, for anything you wouldn't publish.
- **Eyes:** look at the lens for a beat before you start and after you finish.
- **Slips:** pause, look back at the lens, then say the whole sentence again. Don't look at notes in the middle of a line.
- **Ending:** after your last word, hold a relaxed smile at the lens for 2 seconds (this can be your cover).
- **This video:**
  - Target about 45 seconds: hook 0–3s, credibility 3–5s, tip 1 to 15s, tip 2 to 25s, rehook to 27s, tip 3 to 38s, recap to 45s.
  - Change your tone for tip 1's prompt and say it slowly; it's what people will copy.
  - Hold up 1, 2 and 3 fingers for the tips. Say the hook and rehook straight to the lens.

## Screen recordings

**Set up once:** Do Not Disturb on. A clean window: no bookmarks bar, other tabs, account name, email, home-folder path, usage or billing details, API keys or old chats. Zoom in until the text is easy to read on your phone.
**Each clip:** 3 to 6 seconds. Hold still for 1 second, do one thing, then hold on the result for 1 second.
**Shape:** _Wide_ (about 1.8:1) shows above your head. _Tall_ (about 9:16) fills the screen.
**When done:** check every frame at full size, put the files in `library/broll/` and run `uv run reel index`.

| ☐   | File                             | Record this                                                                            | Shape | Plays on                       |
| --- | -------------------------------- | -------------------------------------------------------------------------------------- | ----- | ------------------------------ |
| ☐   | `build-small-with-ai-result.mov` | Something you really built, working: one action and its result, with demo data         | Tall  | Cold open                      |
| ☐   | `build-small-with-ai-messy.mov`  | A messy "build the whole app" prompt, then its real messy result if you have one       | Wide  | "the slowest way to build it"  |
| ☐   | `build-small-with-ai-plan.mov`   | Tip 1's prompt, word for word, then the real plan and questions it returns             | Wide  | "Before any code"              |
| ☐   | `build-small-with-ai-small.mov`  | One small working feature or its diff, not the whole codebase (no commit author shown) | Wide  | "Build it, test it, save it"   |
| ☐   | `build-small-with-ai-rules.mov`  | Your real rules file, one rule highlighted                                             | Wide  | "Your stack, folder structure" |

---

## For the editor (skip this on filming day)

- Cold open: `build-small-with-ai-result.mov`
- Hook card: "I stopped asking AI to build the _whole app_ at once"
- Cover: "Stop asking AI for the _whole app_"

Something new on screen about every 3 seconds. Graphics, b-roll and pop-ups can't overlap.

| When you say                                                   | On screen                                                                        |
| -------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| "I stopped asking AI"                                          | Speaker, with the hook card                                                      |
| "the slowest way to build it"                                  | `build-small-with-ai-messy.mov`, split                                           |
| "Tip one, plan first"                                          | Title pop-up "1. _Plan_ first"                                                   |
| "Before any code" to "guessing what I meant"                   | `build-small-with-ai-plan.mov`, split                                            |
| "Tip two, one piece at a time"                                 | Title pop-up "2. Build _small_"                                                  |
| "Build it, test it, save it" to "it isn't"                     | `build-small-with-ai-small.mov`, split                                           |
| "The last one means"                                           | Speaker, to camera                                                               |
| "Tip three, give it a rules file"                              | Title pop-up "3. Give it _rules_"                                                |
| "Your stack, folder structure" to "explain your project twice" | `build-small-with-ai-rules.mov`, split                                           |
| "Plan first. Build small." to the last word                    | Recap code card (below), fully lit, held at least 3 seconds and to the last word |

```
1. Plan first
2. Build small
3. Give it rules
```

- Emphasise in captions: "whole app", "slowest", "plan first", "one piece", "rules file"

## Sources (checked 1 December 2026; not for filming day)

- Claude Code reads a rules file (`CLAUDE.md`) at the start of every session, and also builds memory that saves learnings across sessions: https://code.claude.com/docs/en/overview
