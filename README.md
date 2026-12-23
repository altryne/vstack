# vstack

Agent skills by Alex Volkov.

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

### Try it

Run this from the root of a local checkout.

```sh
npx skills add . --skill empathize
```

Choose your agent and installation scope when prompted. Agents that support automatic skill selection can pick it up when writing standalone copy. You can also ask for it by name.

> Use empathize on our fellowship FAQ. Imagine a student lands here from a group chat and has never seen the homepage.

The skill applies to the words on the page. It leaves the implementation alone.
