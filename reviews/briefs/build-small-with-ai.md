# Brief review: build-small-with-ai

**Verdict: fix-first** · closest format: Numbered tips · reviewed 2026-12-01

A clear, tight numbered-tips script (about 42s) with a good hook, a concrete copyable prompt in tip 1, and a screen plan that follows the brief template. Three things to fix before filming: tip 3 says 'your tool reads it at the start of every chat' for any tool, but the only source covers Claude Code (sessions, CLAUDE.md); the rehook line 'The last one means you stop repeating yourself' is awkward to say and to hear; and tip 2 and tip 3 give nothing as concrete to type as tip 1 does. Personal claims (hackathon, slower, most bad code from guessing) need the creator to confirm. I did not write or edit this brief.

This judges the script and plan on paper. It can't judge delivery, and it isn't a view forecast.

## Cold read (script only)
- Takeaway: Someone who used to ask AI to build whole apps found it slow and is about to give three ways to build with AI in smaller steps.
- Would keep watching: yes. The opening names a habit many AI builders have and a surprising cost ('slowest'), then promises a count of three fixes straight away.
- Weakest moment: 'The last one means you stop repeating yourself.' It is said before tip three, so 'the last one' has nothing to point at yet, and it reads like a line from a script rather than speech.

## Scores
| Section | Score | Evidence |
|---|---|---|
| Hook | 4/5 | 'I stopped asking AI to build the whole app at once. It was the slowest way to build it.' Names a recognisable habit and a counter-intuitive cost in under 4 seconds; hook card and cold open of a real working build support it. Not a 5: 'slowest' is asserted, and the messy clip only helps if a real messy result exists. |
| Structure | 4/5 | Hook, short bridge ('learned this the hard way at a hackathon. Three things fixed it.'), three tips, recap. Fits the format and the ~42s estimate. The rehook 'The last one means you stop repeating yourself' is clunky and could be folded into tip 3. |
| Payoff | 3/5 | Tip 1 gives an exact prompt to copy. Tip 2 ('Build it, test it, save it') and tip 3 ('Your stack, folder structure, and rules') are sound but generic; no proof that the method was faster is planned beyond the creator's word. Shareable to a friend starting a hackathon or first AI-built app. |
| Follow | 3/5 | 'I learned this the hard way at a hackathon' hints at a builder who ships, matching the channel, but nothing points to a next video or running story. |
| Cta | 4/5 | 'Save this for your next project — which one are you skipping?' Save + comment per creator preference; follows the recap card; comment is answerable in one word (1, 2 or 3). |
| Claims | 3/5 | Claude Code reading CLAUDE.md 'at the start of every session' is sourced (opened the overview page), but the script says 'Your tool reads it at the start of every chat' for any tool. Personal claims ('slowest', hackathon, 'Most of my bad code came from AI guessing') are creator-confirms. |
| Filmability | 4/5 | Five named clips with shape and line, cold open named, privacy setup line covers bookmarks, account names, keys and old chats. The messy clip says 'its real messy result if you have one', so it may not exist; the small-feature diff could show file paths or names. |

## Suggested changes (the brief has not been changed)
1. **MEDIUM · claims**: The source only says Claude Code reads CLAUDE.md at the start of every session. Other tools differ in file name and when they load rules, so 'your tool' overstates it, and the brief's own check-first note admits it may not apply.
   - Where: 'Your tool reads it at the start of every chat, so you don't have to explain your project twice.'
   - Fix: Name the tool you actually use, or make it conditional.
   - Suggested wording: “Tools like Claude Code read it at the start of every session, so you don't explain your project twice.”
2. **MEDIUM · structure**: 'The last one' points forward to a tip not yet named; heard once, it is confusing and stiff to say aloud.
   - Where: 'The last one means you stop repeating yourself.'
   - Fix: Make the rehook a plain promise about tip three. Update the talking point and the edit-notes row 'The last one means' to match.
   - Suggested wording: “And the last one means you never explain your project twice.”
3. **MEDIUM · payoff**: Tip 1 gives a line to copy; tip 3 doesn't say what to name the file or how to start it, so a viewer can't act on it from the audio alone (lesson: say out loud what to type).
   - Where: 'Your stack, folder structure, and rules — like use TypeScript, don't add new libraries.'
   - Fix: Say the file name and one starter line you really use.
   - Suggested wording: “Tip three, give it a rules file. Make a file called [CLAUDE.md or your tool's rules file] with your stack, your folders, and rules like 'use TypeScript, no new libraries'.”
4. **LOW · filmability**: If there is no real messy result, the clip plays on 'the slowest way to build it' with nothing proving it.
   - Where: `build-small-with-ai-messy.mov` — 'then its real messy result if you have one'
   - Fix: Record a real whole-app prompt and its real result, or swap this slot for the hackathon timelapse already in the library (portrait, so full mode).
5. **LOW · hook**: Fine and honest; just make sure the cover and hook card keep 'AI' so a muted viewer knows the subject.
   - Where: Cover: 'Stop asking AI for the *whole app*'
   - Fix: No wording change needed; keep 'AI' on both.

## Claims
| Claim | Status | Note |
|---|---|---|
| Asking AI for the whole app at once was the slowest way to build it (for the creator) | creator-confirms | Creator's own experience; keep it framed as 'for me'. |
| Learned this at a hackathon | creator-confirms | Creator's own experience. |
| Most of my bad code came from AI guessing what I meant | creator-confirms | Creator's own experience. |
| A mistake in one feature is easy to find; in a whole app it isn't | creator-confirms | General reasoning, low dispute risk; stated as opinion. |
| Your tool reads the rules file at the start of every chat | unsupported | Opened https://code.claude.com/docs/en/overview: says CLAUDE.md is read 'at the start of every session' by Claude Code only. Narrower than 'your tool'. Name the tool or qualify. |

## Lines you must not skip
- “I stopped asking AI to build the whole app at once. It was the slowest way to build it.”
- “Give me a step-by-step plan, and ask me questions first.”
- “Plan first. Build small. Give it rules.”
- “Save this for your next project — which one are you skipping?”

## Before filming
- [ ] Confirm the hackathon story and that whole-app prompting really was slower for you.
- [ ] Decide which tool you name in tip 3 and check it loads your rules file every session; update the line.
- [ ] Fill the [rules file name] if you use the tip 3 rewrite.
- [ ] Record a real whole-app prompt and its messy result, or plan the hackathon timelapse instead.
- [ ] Record the 5 clips with demo data; check every frame for paths, names, commit authors and old chats.
- [ ] Update the rehook line in the script, talking points and edit-notes table together if you change it.
