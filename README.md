# vstack

Agent skills by Alex Volkov.

## [Spare Me](skills/spare-me/SKILL.md)

Agents can work for 24 hours straight. They still assume you're sitting there reading every update.

You ask an agent to figure out why people stopped buying tickets to your event. Three hours later you come back to 17 variations of “I'm going to try something else.”

Somewhere in there is the one update you wanted to read.

> The agents are back. Two got to checkout from the homepage. The third followed the newsletter link and saw “sold out”. Turns out the link in our newsletter goes to last year's event.

Spare Me can kick in automatically on long tasks. It keeps the discoveries, the decisions and the results in your scrollback, and spares you the retries.

## [I'm Back](skills/im-back/SKILL.md)

You pop back into the ticket sales thread, type “check mobile too” and then realize you have no idea what the agent found in the last three hours.

Call `im-back` to catch up on those three hours, even if your last message was 30 seconds ago. Why did we go off on that tangent? What are the other agents doing? Which decisions would you have run by me had I been here?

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

## Install

Run this from the root of a local checkout.

```sh
npx skills add .
```

Choose the skills, agents, and installation scope when prompted.

### Try Empathize

Agents that support automatic skill selection can pick it up when writing standalone copy. You can also ask for it by name.

> Use empathize on our fellowship FAQ. Imagine a student lands here from a group chat and has never seen the homepage.

The skill applies to the words on the page. It leaves the implementation alone.
