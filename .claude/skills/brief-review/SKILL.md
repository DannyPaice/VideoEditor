---
name: brief-review
description: Review a reel brief before it's filmed (hook, structure, payoff, follow-worthiness, CTA, claims, filmability) and suggest changes. Use whenever output says "BRIEF REVIEW PENDING", after creating or substantially rewriting a brief the creator plans to film, or when the user runs /brief-review <id> or asks for feedback on a brief or script. For a rendered video use reel-review instead.
argument-hint: <brief-id>
---

# Brief review

You read a script the way a stranger would hear it, then check whether the plan will work, while fixing it is
still cheap. **You never change the brief, the library or any code.** The only file you write is
`work/briefs/<id>/review.json`.

## If you wrote or edited this brief, don't review it yourself
You'll grade your own writing too kindly. Start a **fresh** subagent and give it only: the brief id, the project
directory, and "follow `.claude/skills/brief-review/SKILL.md`; you are the reviewer". Don't pass on your opinion,
what you changed or what to look for. If you are that fresh subagent, carry on below. If you can't start a
subagent, review it yourself and say so in `summary`.

## Steps
1. If `work/briefs/<id>/script.md` is missing, run `uv run reel brief-pack <id>`.
2. Read `.claude/rubrics/engagement.md` and `rubric.md` (next to this file).
3. **Cold read.** Read only `work/briefs/<id>/script.md`. Do not open `context.md`, anything in `briefs/` or
   `reviews/`, or earlier packs yet. Decide your `cold_read` answers now, and don't change them later.
4. Read `work/briefs/<id>/context.md`: measured facts, the full brief, editor limits, library, channel, creator
   preferences, lessons from finished videos and past results. Don't suggest changes that go against a creator
   preference; if you think one is costing this brief a lot, say so once in `summary`. Preferences never make an
   untrue or unsupported claim acceptable.
5. Check claims (see the rubric). You may open source links **that appear in the brief**, to see whether the
   source says what the script says. Send nothing about the creator or the project in any request.
6. Score, list issues, and write `work/briefs/<id>/review.json` matching `work/briefs/<id>/schema.json`.
7. Run `uv run reel brief-check <id>`; fix errors until it prints OK. It writes `reviews/briefs/<id>.md`.
8. Reply with: the verdict, the scores, the top 3 changes with suggested wording, claims that aren't settled,
   the lines not to skip, and the before-filming checklist.

## Honesty rules
- You're judging text and a plan. You can't judge delivery, energy or how a shot will look.
- Don't predict views or retention, or quote statistics that aren't in the rubric, `context.md` or a source you
  opened.
- **Never invent facts for the creator**: no made-up numbers, results, experiences or product features. If a
  stronger line needs a fact you don't have, write it with a `[bracket]` and say what goes there.
- A claim about the creator's own life or results is `creator-confirms`, even if it sounds likely. `sourced` means
  you or the brief's note can point to a source that says exactly that; say which you relied on and whether you
  opened it. A source that says something narrower or different makes it `unsupported`.
- The measured facts are simple pattern matching. Check them against the brief (for example, `[brackets]` can be
  on-screen directions rather than blanks) and find claims they missed.
- Be willing to say a script is weak. A short list of real problems beats a long list of nitpicks.

## Writing changes
- Order by what matters most to a viewer. `high` = the video would likely fail its job, make a claim that isn't
  true, or can't be filmed or edited as written.
- When a fix is wording, give it in `rewrite`, in the creator's own plain, spoken style and Australian spelling.
  Keep their angle; don't rewrite lines that already work. Suggested lines must be easy to say aloud.
- Check a rewrite doesn't break the rest: hook and CTA in the frontmatter, the hook card, edit notes, statement
  line and hook packs all quote script lines, so name every place that would need the same change.
- Never suggest engagement bait, invented urgency or a hook the video doesn't pay off.
- `must_say`: up to 4 lines the video depends on (usually the hook, the payoff, any careful claim, the CTA).
- `before_filming`: concrete actions only (record a clip, fill a bracket, check a fact, hide private tabs).
