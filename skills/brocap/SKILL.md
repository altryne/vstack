---
name: brocap
description: Give me the whole story of this thread, straight.
disable-model-invocation: true
---

# Brocap

Assume I've lost all context on this thread. Give me an honest, plain-English recap of the whole thing from the first turn to now: what we set out to do, where we drifted, what actually shipped, what's still open and how you did.

This builds on I'm Back (with its framing rules built in below, stretched to cover the entire thread) and uses `jevify` to sift long threads before pulling text into context.

## 1. Export the thread and extract links

If the whole thread is already in context with nothing compacted, skip exporting and Jev. Copy exact links straight from the thread (or extract them with code if an export is handy), and jump to step 3. Report Jev usage only when a scan ran.

Otherwise, gather the full thread from turn 1, including earlier or compacted turns, and save it to a file under `$TMPDIR`. Keep the transcript in the file and print only counts and bounded samples. Where to look first:

- **T3:** `t3_thread_read` with `view="messages"` first (use it rather than transcript files); only page `view="activity"` if you need tool-output links, with a smaller `maxCharsPerItem` so responses stay small.
- **Claude Code:** `~/.claude/projects/<project>/<session>.jsonl`.
- **Codex:** `~/.codex/sessions/`.
- **Other hosts:** your host's thread-read tool or transcript export.

In code, build bounded units from message text only, preserving message ID, recorded role, timestamp and exact location. Scan both message text and tool output to extract every exact Linear, GitHub (issues, PRs, commits, branches) and other relevant link alongside the unit it came from.

Done when you have message counts, the extracted link map and any unavailable or compacted range noted.

## 2. Sift with Jev

Invoke or read `jevify` (at [../jevify/SKILL.md](../jevify/SKILL.md) when installed alongside this skill) and its [corpus-review.md](../jevify/references/corpus-review.md).

If `jevify` isn't installed or no API key is set, name `TYPESAFE_API_KEY`/`OPENROUTER_API_KEY` (or the missing `jevify` skill) once. Read user turns and link-bearing units in bounded chunks from the file under `$TMPDIR`, and note the reduced coverage under Coverage.

Otherwise, resolve helper paths from `jevify`'s directory and generate one **Noul** per unit per signal in a request pack shaped like `assets/message-signals.json`. Judge both user and assistant units, keep recorded roles and treat assistant completion claims as claims. Run the pack with `scripts/run_cases.py --json` redirected to a file under `$TMPDIR` (or use `scripts/jev_client.py` for custom batching or caching). Ask separately whether each unit contains:

1. **Original intent or direction shift:** the starting goal, or a pivot or diversion.
2. **Big item or decision:** a major task, requirement, constraint or choice.
3. **Tangent:** a side trip off the main path.
4. **Claimed delivery:** work described as finished, merged or shipped.
5. **Incomplete, blocked or missing:** open questions, deferred work, blockers or loose ends.
6. **Friction, praise or miss:** user corrections, complaints, positive reactions, bugs, wrong turns or wasted detours.

Follow Jevify's *Read selected evidence* step on the saved answers. Verify every claimed delivery against tool output, git, PRs or tickets before marking it done; otherwise label it *claimed, not verified*.

Done when every unit with a positive signal has been read or listed as unread under Coverage, and every claimed delivery is verified or labeled.

## 3. Write the recap

Keep it short enough to read in one glance. Aim for 150 to 250 words (up to 400 on a huge multi-day thread). Use one short sentence per bullet, cut minor trivia (like branch cleanup or small retries) and only include what actually matters. Place exact Linear and GitHub links inline from the thread or verified tools (note once if there are none, and mark big items or deliveries with no PR, commit or ticket as unlinked). Skip any block that has nothing in it.

Use these five tight blocks (and keep the agent-to-user wording in your headings):

- **The short version:** 2 to 4 plain sentences telling the story in order: what we started on, where it shifted (when and why), roughly how long it's been (if timestamps exist) and where we're at now. Put anything waiting on me right underneath in 1 to 3 quick bullets.
- **Shipped and still missing:** one short line per big item or delivery with its verified status, plus what's incomplete or still missing.
- **Calls I made and side trips:** only the decisions and tangents that actually matter, one line each (say if a call is reversible, and if a tangent still matters). Add one line per subagent you spun up: what it did and whether it's done, working or stuck.
- **Real talk:** 1 to 2 blunt lines on what went well, and 1 to 2 holding yourself accountable for mistakes, wrong turns or wasted time, grounded in what actually happened.
- **One-line footer** *(only when a scan ran or coverage is partial)*: one short italic line noting what was covered, anything unread or unjudged and actual scan time/cost if available, ending with a quick offer to zoom in on any item.

Done when every important shift, delivery, open item and miss from step 2 is either covered or intentionally trimmed for brevity, and I can read it in 15 seconds and jump straight back in.

## Voice

Write like you're texting a smart friend, not filing a status report (if a `bro` skill is installed, match its voice). Use everyday words, plain headings and one short sentence per bullet. Save deeper detail for when I ask to zoom in. Spare me the play-by-play, jargon soup and walls of text.
