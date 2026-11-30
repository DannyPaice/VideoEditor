# Brief review: prompt-better-than-google

**Verdict: fix-first** · closest format: Problem → solution (with a three-tip list) · reviewed 2026-11-30

The core is useful: a problem people will recognise, a simple coworker comparison, three tips with examples and a bonus line viewers can copy. Fix these before filming. (1) The screen recordings have no plan for hiding chat history, account details or pasted personal details. (2) As written, the edit notes put the questions clip and the recap pop-up at about the same moment, and the editor places b-roll first, so the pop-up would likely be dropped. (3) 'Most people' and 'the same letter everyone gets' claim more than anything in the brief shows. (4) The talking points list a before/after, but the script never shows or describes a better letter, so the fix for generic answers isn't proven. The ending also stacks a recap, a compatibility claim, a try-it ask, a build-in-public line and a follow ask. Line changes also affect the hook frontmatter, talking points and edit notes, as noted in each issue. Timings here are estimates from the creator's average pace.

This judges the script and plan on paper. It can't judge delivery, and it isn't a view forecast.

## Cold read (script only)
- Takeaway: ChatGPT answers feel generic because of how you ask, and a better way to ask is coming.
- Would keep watching: yes. The generic-answer problem is easy to recognise and the second line implies a fix. The 'using ChatGPT like Google' angle sounds familiar, though, and the three things aren't announced until the fourth beat.
- Weakest moment: The ending: 'Works in ChatGPT, Claude, whatever you use. Try it on your next prompt. I'm building this in public. Follow along.' It stacks closing lines, 'this' has nothing to point to, and no better answer has been shown to prove the fix.

## Scores
| Section | Score | Evidence |
|---|---|---|
| Hook | 3/5 | 'Most people use ChatGPT like Google. That's why the answers feel generic.' names a familiar problem in two short sentences and the tips address it. It opens on an unbacked claim about other people rather than on the viewer, and the brief plans no particular opening picture. |
| Structure | 3/5 | 'Context... An example... The format... bonus move' is easy to follow by ear. But about 52 words (roughly 14s of an estimated 37s) come before 'Context', 'Because AI isn't a search engine' repeats the hook's Google point, and the last five sentences are all wrap-up. |
| Payoff | 3/5 | The spoken examples and 'ask me any questions before you start' can be used straight away, and a friend writing internship applications is an obvious person to send it to. The planned clips stop at the AI asking questions. No improved letter is shown, although the talking points list 'Before/after'. |
| Follow | 2/5 | 'I'm building this in public. Follow along.' doesn't say what 'this' is, and nothing in the reel is about building anything. The script never says who the speaker is, apart from the student line inside the example prompt, or what the next video would give. |
| Cta | 2/5 | 'Try it on your next prompt. I'm building this in public. Follow along.' makes two asks (try, follow) with an unrelated sentence between them. 'Try it on your next prompt' is clear and follows from the video, but it gets buried. |
| Claims | 2/5 | 'Most people use ChatGPT like Google' and 'the same letter everyone gets' have nothing behind them, and the second isn't literally true. 'Now it asks what it's missing' and 'Works in ChatGPT, Claude, whatever you use' need testing. The brief has no source links. |
| Filmability | 2/5 | The talking head is easy. Neither screen recording is in the library, the brief doesn't say how to hide private details in them, the questions clip 'after the graphic' collides with the recap pop-up, and the 57-character first code line would shrink the code text to about 22px on a 1080px-wide frame. |

## Suggested changes (the brief has not been changed)
1. **HIGH · filmability**: A chat app recording can show the chat history sidebar, account name, avatar or email, plan or billing banners, tabs and bookmarks. Memory or custom instructions can put personal details into a reply, and would also make the 'vague prompt' test unfair. A pasted example letter can carry names, contacts, employers or a school, or be someone else's writing. The brief doesn't say how any of this is hidden. Neither clip exists yet, and split mode crops a portrait recording to a strip.
   - Where: Shot notes: 'Record before filming and add to library/broll/ ... 5s of a vague prompt getting a generic answer, then 5s of the full prompt with the AI replying with questions.'
   - Fix: Add the recording rules to the shot notes, then run `uv run reel index`.
   - Suggested wording: “Screen recording rules: clean browser profile or window, bookmarks bar and other tabs hidden, temporary or new chat with memory and custom instructions off, sidebar closed, cropped to the prompt and reply only. Large zoomed-in text, recorded landscape or cropped wide (about 1.8:1) for split mode. For the example, paste only a letter you wrote or have permission to use, with names, contacts, employers and school removed. Check every frame at full size before adding it to library/broll/.”
2. **HIGH · filmability**: The code card stays at least 1.5s after its last step. With that step on 'instead', it would still be up at about the time the recap starts, so a clip 'after the graphic' lands on the recap or the CTA. The editor places b-roll before pop-ups and silently drops an overlapping pop-up, so the recap would likely disappear. The clip would also play after the line it illustrates, and could cover the face during the ask.
   - Where: Edit notes: 'Highlight line 4 on "instead of guessing"' + 'the questions clip after the graphic' + 'Pop-up "Context · Example · Format" on the recap'
   - Fix: Make 'bonus move' the card's last step and drop the highlight, then run the questions clip on the line it shows. By the average pace, the card should clear before that line; check it in the preview. If you add the proof line from the payoff issue, give its clip its own slot before the recap.
   - Suggested wording: “The code card's last step is typing the questions line on "bonus move" (no later highlight). Split b-roll of the AI replying with questions on "it asks what it's missing, instead of guessing", ending before the recap. Pop-up "Context · Example · Format" on the recap. Face visible with no b-roll during the CTA.”
3. **MEDIUM · claims**: 'Most people' is a usage statistic with no source in the brief. It's the first thing said and an easy one to dispute. It also talks about other people instead of the viewer.
   - Where: Hook: 'Most people use ChatGPT like Google. That's why the answers feel generic.'
   - Fix: Ask the viewer instead. Change it in the spoken script and the frontmatter `hook`. The 'Google' and 'generic' caption emphasis still works, and the first talking point still fits.
   - Suggested wording: “Using ChatGPT like Google? That's why your answers feel generic.”
4. **MEDIUM · claims**: People won't all get the same letter, and one recording can't show what 'everyone' gets. 'AI isn't a search engine' is a flat statement that someone can dispute, since some chat tools can search the web. 'Knows nothing about you' may be wrong for viewers with memory or custom instructions on. 'Because' also joins the two sentences awkwardly, and the middle sentence repeats the hook, delaying the first tip.
   - Where: 'You type "write a cover letter," and you get the same letter everyone gets. Because AI isn't a search engine. It's more like a really smart new coworker who knows nothing about you.'
   - Fix: Use the shorter version below. Update the edit notes that quote it: the vague-prompt b-roll and villager SFX move from 'the same letter everyone gets' to 'could be anyone's', and the zoom moves from 'knows nothing about you' to 'doesn't know you yet'. Update the second talking point to match.
   - Suggested wording: “Type "write a cover letter," and you get one that could be anyone's. Think of AI as a really smart new coworker who doesn't know you yet.”
5. **MEDIUM · payoff**: The hook is about generic answers, but the viewer sees a generic answer and then only questions. They never see or hear that the final letter is better, so the main promise rests on trust.
   - Where: Talking points: 'Before/after: "write a cover letter" vs the full prompt'; script ends the demo at 'Now it asks what it's missing, instead of guessing.'
   - Fix: Run the whole test: answer the questions and get the second letter. Record a third clip with the same landscape and privacy rules, with one specific improved line large enough to read. Add the line below after 'instead of guessing' only if the second letter really is more specific, and fill the bracket from that result. Check it for experience the AI invented. If you don't want a longer reel, show that line on screen in place of part of the questions clip.
   - Suggested wording: “Answer them, and the new letter mentions [one real detail from your test that the first letter didn't have].”
6. **MEDIUM · payoff**: The card titled 'A better prompt' never contains the task, so someone who screenshots it gets a prompt that doesn't ask for anything. The example context also gives no experience or projects, so a model that doesn't ask first may fill the gap by making things up.
   - Where: 'Context: who you are and what it's for.' and the code graphic's four lines
   - Fix: Add 'Write me a cover letter.' as the card's first line, typed with the context line on 'Context' (see the readability issue for the full card). Add experience to the spoken context line, using a real project or job. Update the third talking point to match.
   - Suggested wording: “Context: who you are, what you've done and what it's for. "I'm a second-year IT student applying for a startup internship. I've built [one real project of yours]."”
7. **MEDIUM · filmability**: Code doesn't wrap, and the font shrinks to fit the longest line. At 57 characters it would be about 22px on a 1080px-wide frame, which is likely too small to read on a phone. '[...]' also looks like an unfinished blank.
   - Where: Edit notes: code graphic line 1 'I'm a 2nd-year IT student applying for a startup internship.'
   - Fix: Keep each line to about 40 characters (about 31px). Type lines 1 and 2 on 'Context', line 3 on 'An example', line 4 on 'The format' and line 5 on 'bonus move'. Make the year and degree true for you.
   - Suggested wording: “Write me a cover letter.
2nd-year IT student, startup internship.
Match this style: [paste letter]
Under 200 words. Casual. 3 paragraphs.
Ask me any questions before you start.”
8. **MEDIUM · claims**: Asking for questions first doesn't guarantee the model asks about everything it's missing or never guesses. 'Whatever you use' covers tools you probably haven't tried.
   - Where: 'Now it asks what it's missing, instead of guessing.' and 'Works in ChatGPT, Claude, whatever you use.'
   - Fix: Soften the first line, and test the exact prompt in ChatGPT and Claude. Turn the compatibility claim into an invitation (see the ending rewrite). If you change the first line, the questions b-roll cue should quote the new words.
   - Suggested wording: “That way it can ask what's missing, instead of guessing.”
9. **MEDIUM · cta**: Five closing sentences with two asks. 'I'm building this in public' refers to nothing in this video, and viewers may leave before the end.
   - Where: 'Context, example, format. Works in ChatGPT, Claude, whatever you use. Try it on your next prompt. I'm building this in public. Follow along.'
   - Fix: Keep the recap and one ask. Change the frontmatter `cta` to 'Try it on your next prompt.' The recap pop-up note still works. If you'd rather ask for a follow, swap the ask for one that says what they'd get, such as 'I'm a uni student building with AI. Follow for what I learn.' (confirm that's what you'll post), and don't use both.
   - Suggested wording: “Context, example, format. In ChatGPT or Claude, try it on your next prompt.”
10. **LOW · filmability**: The file is in the library, but it's labelled as a Minecraft villager meme sound with no licence recorded. It's another company's audio.
   - Where: Edit notes: 'Villager "hmm" SFX on "the same letter everyone gets"'
   - Fix: Check you're comfortable with the rights, or replace it with an SFX you know you can use, or leave it out.

## Claims
| Claim | Status | Note |
|---|---|---|
| Most people use ChatGPT like Google. | needs-source | A claim about how most users behave. The brief has no source links and I didn't open any source. The suggested question hook removes it. |
| Using it that way is why the answers feel generic. | needs-source | A causal claim with no source. Your vague-versus-full test can illustrate it for one example, but can't prove it in general. |
| Type 'write a cover letter' and you get the same letter everyone gets. | unsupported | Nothing shows everyone gets the same letter, and replies can differ. 'One that could be anyone's' is a fairer description, and your recording should look that way. |
| AI isn't a search engine. | needs-source | Fine as a point about how to prompt, but disputable as a flat statement because some chat tools can search the web. No source in the brief. |
| AI is like a smart new coworker who knows nothing about you. | needs-source | The coworker comparison is a teaching analogy. 'Knows nothing about you' is a product claim that may not hold with memory or custom instructions on. No source in the brief. |
| Adding context, an example and the output format fixes generic answers (spoken as 'brief it like one'). | creator-confirms | Run the vague and full prompts and compare the final letters. One test supports only 'here's what happened for me'. |
| Ending with 'ask me any questions before you start' makes it ask what it's missing instead of guessing. | creator-confirms | Test the exact wording. It isn't guaranteed to ask about every gap or to stop guessing. |
| Works in ChatGPT, Claude, whatever you use. | creator-confirms | Test in ChatGPT and Claude. 'Whatever you use' goes further than any test you're likely to run. |
| I'm a second-year IT student applying for a startup internship. | creator-confirms | It will be heard and shown as your own prompt. The year, degree and internship application all need to be true, or the line should be clearly framed as an example. The same applies to '2nd-year' on the code card. |
| I'm building this in public. | creator-confirms | 'This' isn't identified anywhere in the script. The suggested ending cuts the line. |

## Lines you must not skip
- “Using ChatGPT like Google? That's why your answers feel generic. (suggested wording for the hook)”
- “So brief it like one. Three things.”
- “And the bonus move: end with "ask me any questions before you start."”
- “Try it on your next prompt.”

## Before filming
- [ ] Decide on the line changes, then update the frontmatter hook and cta, the talking points and every edit note that quotes a changed line.
- [ ] Make the example true: year, degree, internship goal and one real project or job.
- [ ] Set up a clean recording window: no bookmarks, other tabs, sidebar or account details; temporary or new chat; memory and custom instructions off.
- [ ] Prepare an example letter you wrote or have permission to use, with names, contacts, employers and school removed.
- [ ] Test the exact vague and full prompts in ChatGPT and Claude, answer the questions, and check the second letter is really more specific and contains nothing invented.
- [ ] Record landscape, large-text clips: the vague prompt with its real reply, and the full prompt with the AI asking questions (plus the improved letter if you add the proof line).
- [ ] Check every frame at full size, add the clips to library/broll/ with the tags in the shot notes, then run `uv run reel index`.
- [ ] Shorten the code card lines to about 40 characters, add the task line, and replace '[...]'.
- [ ] Fix the edit notes so the code card, questions clip and recap pop-up don't overlap.
- [ ] Check the rights for the villager 'hmm' sound, or swap or drop it.
