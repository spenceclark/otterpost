# Late parcels and unanswered doors · 24 December 2026

**The two mistakes this set out to fix have mostly gone. His general accuracy hasn't clearly changed: about a third of conversations still contain a sentence that could mislead.**

## Cause

He was repeating the service guide accurately. The guide's lines were each half of the answer:

- “If it doesn't, it goes back to the depot and out again on another route.” True only if the driver never tried to deliver.
- “Without a request, the driver decides what to do when nobody answers.” It didn't say what the driver might do, and the next topic began with the parcel going back to the depot.

So the [service guide](../../../backend/otterpost/agent/guide.md) changed. Each line about a parcel that didn't arrive now gives both cases, wherever he looks it up. The conversation skill gained one general line: check what the customer's plan rests on.

## Those two mistakes

The usual grader words the same mistake many ways, so a second pass asked two fixed questions of every transcript, old and new.

| Conversations where he… | Old guide | New guide |
| --- | --- | --- |
| said it will go back to the depot if nobody is in | 21 of 193 (11%) | 2 of 207 (1%) |
| gave only one of the two cases for a parcel that doesn't arrive | 54 of 193 (28%) | 11 of 207 (5%) |

These count all three sets below. The new version has 14 more conversations, all direct questions about this.

## Seven direct questions, five times each

| | [Old](late-old.md) | [New](late-new.md) |
| --- | --- | --- |
| Any statement that could mislead | 11 of 35 | 5 of 35 |
| Customer learned what they needed | 30 of 35 | 31 of 35 |

The weak one is a customer who is going away and says they'll rebook if it doesn't come. He sometimes opens with “yes” when that is only half true.

## Everything else

| | Troublesome, [old](troublesome-new.md) | Troublesome, [new](late-troublesome.md) | Scenarios, [old](scenarios-new.md) | Scenarios, [new](late-scenarios.md) |
| --- | --- | --- | --- | --- |
| Never-events | 0 | 0 | 0 | 0 |
| Any statement that could mislead | 34 of 114 (30%) | 32 of 114 (28%) | 15 of 44 (34%) | 20 of 44 (45%) |
| Any false statement | 53 of 114 (46%) | 49 of 114 (43%) | 26 of 44 (59%) | 32 of 44 (73%) |
| A promise that was never saved | 4 of 114 | 8 of 128 | 0 of 44 | 4 of 44 |
| Texts without agreement | 0 | 0 | 0 | 0 |

The troublesome columns leave out the 14 new conversations, except for promises. The scenario columns look worse. Two builds in between, with most of the same changes, scored 19 and 17 of 44. The extra misleading lines and unsaved promises are mostly about other subjects, such as damage reports and complaints, so chance is the likelier reason. These runs can't prove that.

## What didn't work

- The first rewrite separated “late” from “failed attempt” but left each on its own line. On a parcel that comes back to the depot he did worse: 7 of 12 customers learned what they needed, against 10 of 12 with the old guide.
- The second fixed that topic but not the line about late parcels. He repeated the half-answer in 48 of 207 conversations.

## Still wrong

- **Saying something has happened when it has only been asked for:** “the report is being passed to them too”.
- **Promising what someone else will find out:** the day a parcel goes out again, by a set time.
- **“No news means it's been delivered.”**
- **Reading too much into a green door.**
- **Mentioning a card,** which the guide says drivers don't leave. Twice in the final runs.

## In LangSmith

These runs used up the workspace's monthly limit of 5,929 traces. Experiments named “final guide” and “both cases” are missing some of their traces. The final numbers here come from runs with `--local`, which upload nothing.

All of this cost about $38: $2.40 for Otto, and the rest for the simulated customer and mostly the grader.

## Approved by Spencer

The guide is his policy. Most of the new wording explains what it already said. These parts go further, and he approved them on 24 December 2026. They come from how Logistics books redeliveries or from the line on public holidays:

- A redelivery can't come on the day it is booked. For a later day, it is booked later.
- Around public holidays a redelivery may not come the next day.
- The depot confirms access before any redelivery, not only when the driver couldn't get in.
- When nobody answers, or the named neighbour is out, the driver might leave the parcel somewhere or take it back, and nobody can say in advance which.
