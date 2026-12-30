# vstack

Agent skills by Alex Volkov.

## Install

Run this in your terminal and choose the skills and agents you want.

```sh
npx skills add altryne/vstack -g
```

For a single project, run the command in that project and leave off `-g`.

## How to use

In T3 with Codex, type `$` in the chat box and pick a skill. You can add a request in the same message.

| Skill | When to use it | How it starts |
| --- | --- | --- |
| [`$my-cracked-friend`](skills/my-cracked-friend/SKILL.md) | Find a big improvement in what you're working on | You ask |
| [`$spare-me`](skills/spare-me/SKILL.md) | Keep long tasks worth scrolling through | Automatically or on request |
| [`$im-back`](skills/im-back/SKILL.md) | Catch up after time away | You ask |
| [`$empathize`](skills/empathize/SKILL.md) | Make a piece of writing stand on its own | Automatically or on request |
| [`$jevify`](skills/jevify/SKILL.md) | Hand bulk reading to a fast, cheap decision model | Automatically or on request |

## [My Cracked Friend](skills/my-cracked-friend/SKILL.md)

When you've been going back and forth with an agent and it's squeezing another 2% out of the same approach, try `$my-cracked-friend`.

> Hey, my really cracked engineer friend had a look at what we're doing here and told me there's a 10x improvement hiding in here somewhere and I just can't find it. Can you help?
>
> He usually talks about performance, but if I mentioned something specific when asking you this, that's what he was talking about this time.

I adapted this from a prompt **Tobi Lütke** shared on [David Senra’s podcast with DHH](https://youtu.be/AabK-NTWK5s). Tobi was looking for a 10x speedup. I added the second paragraph so you can point your agent at other problems too. [Tobi shared the clip on X](https://x.com/tobi/status/2132691646261133534).

Try it in a thread where the agent already knows what you're working on.

| Type this in chat | What you're asking for |
| --- | --- |
| `$my-cracked-friend` | Find a performance win anywhere in the current work. |
| `$my-cracked-friend in the renderer` | Focus the performance search on the renderer. |
| `$my-cracked-friend cut our infrastructure bill` | Look for savings. |
| `$my-cracked-friend make onboarding easier` | Find a simpler way for new users to get started. |

To install just this skill, run

```sh
npx skills add altryne/vstack -g --skill my-cracked-friend
```

## [Spare Me](skills/spare-me/SKILL.md)

Agents can work for 24 hours straight. They still assume you're sitting there reading every update.

You ask an agent to figure out why people stopped buying tickets to your event. Three hours later you come back to 17 variations of “I'm going to try something else.”

Somewhere in there is the one update you wanted to read.

> The agents are back. Two got to checkout from the homepage. The third followed the newsletter link and saw “sold out”. Turns out the link in our newsletter goes to last year's event.

Spare Me can kick in automatically on long tasks. It keeps the discoveries, the decisions and the results in your scrollback, and spares you the retries.

## [I'm Back](skills/im-back/SKILL.md)

You pop back into the ticket sales thread, type “check mobile too” and then realize you have no idea what the agent found in the last three hours.

Call `$im-back` to catch up on those three hours, even if your last message was 30 seconds ago. What are we working toward now? Why did we go off on that tangent? What are the other agents doing? Which decisions would you have run by me had I been here?

You decide when to ask for this recap.

## [Empathize](skills/empathize/SKILL.md)

You spend an hour with an agent getting a page just right. Then you send someone the link. They have one question. When do applications close?

**Empathize** gives the draft one last read through the eyes of someone who missed the conversation. It cuts the editing history and puts back the facts the reader needs.

> **Before**
>
> As requested, we’ve moved the deadline up a week.
>
> **After**
>
> Fellowship applications close May 8 at 5 p.m. Pacific.

That rewrite assumes the date and time were in the brief. If they’re missing, the agent should ask.

Try it on a page someone might open directly.

> `$empathize` Review our fellowship FAQ. Imagine a student lands here from a group chat and has never seen the homepage.

## [Jevify](skills/jevify/SKILL.md)

You ask an agent which of your 2,000 support tickets mention a refund. It reads all 2,000 with the most expensive model you pay for.

Jevify hands that first pass to [Jev](https://docs.typesafe.ai), a decision model from TypeSafe that answers yes or no, picks an option or gives a score. It costs $0.042 per million input tokens. A script scores every ticket, the agent reads the few that matter, and you get your answer.

Jevify can kick in on its own when a task means sifting a big file or a huge tool result. You can also ask for it.

| Type this in chat | What you're asking for |
| --- | --- |
| `$jevify find the refund complaints in tickets.jsonl` | Scan the file with Jev, then read only what matched. |
| `$jevify this codebase` | Find where your product could use fast, cheap judgments. |

Live runs need a `TYPESAFE_API_KEY` or an `OPENROUTER_API_KEY`. Jev is the default. With an OpenRouter key you can swap in another decision model, or name fallbacks for when Jev doesn't answer.

```sh
export JEVIFY_FALLBACK_MODELS=liquid/d1.3
```

The [Jevify readme](skills/jevify/README.md) covers setup, question design and examples.

To install just this skill, run

```sh
npx skills add altryne/vstack -g --skill jevify
```
