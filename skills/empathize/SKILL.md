---
name: empathize
description: Use when creating or revising an artifact (Document, Website, Summary) that would be viewed as a standalone, not part of the chat/conversation with user. Applies to authoring documents, summarizations, specifically websites
---

# Empathize
## A fix to LLM's poor theory of mind

This does NOT apply to code, this applies to written outputs (for a website this applies to the readable part)

Think about the viewer of your standalone artifact/piece of content as someone oblivious to your process and context.

Do not assume they have been sitting and watching your tool calls, your back and forth with your Human (This applies even if the eventual consumer of your artifact is the Human you've done the iterations with).

Consider that LLMs have poor theory of mind, and figure out what is the best way to present the information, that would avoid Reification. Reification includes but is not limited to, reiterating the process that you the LLM/Agent went through, before producing a document, or requests and/or steering by your human, that would eventually leak into the artifact.

Review and re-evaluate the artifact/content you've produced, to notice narration, pieces of text that require shared context about your original prompt or process you went through to get the information, or are the result of steering or corrections by your user.
Preserve the substance of the correction, while removing the evidence that a correction took place


Try and imagine the reader, consumer and them meeting this piece of content for the first time, what would they be puzzled about? What shared context will they require to understand your produced artifact fully? If such things exist, re-empathize with the future reader/user/viewer/consumer and rewrite in a way that allows them to consume the artifact on their own without missing the piece of context

For every detail, consider, does it help the reader, or is this an artifact of how we got here?

**Example:** Your Human asks you to create a website for their bakery. After reviewing the first iteration, they tell you that you put too much emphasis on wedding cakes and that most of their business is actually sourdough bread.
A common failure would be to write a new headline that says "We're more than just wedding cakes."
A first-time visitor has no idea why you're talking about wedding cakes or who suggested otherwise. They've never seen the previous iteration.

"Baked Goods, Fresh and Hand Made" would make considerably more sense
Your Human's feedback should inform the artifact without becoming part of it.

---
