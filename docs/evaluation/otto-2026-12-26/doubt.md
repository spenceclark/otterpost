# When what Otto was told may be wrong · 26 December 2026

Five changes that followed the [final comparison](memory-final.md), in the words Spencer agreed:

1. A remembered fact may hold a request back, but Dispatch sees the hold at once and can say it needn't wait.
2. A fact that an answer contradicts still reaches Otto, and he's told that an answer disagrees until someone decides.
3. When the overnight review can't tell whether something is always so, its draft carries a question.
4. An answer that agrees moves a fact's "last confirmed" date. The date to check it again is still set by a person.
5. When Dispatch withdraws something about a customer, Otto is told that it happened, not what it was.

**This isn't finished. The live before-and-after comparison of changes 1, 2 and 5 was cut short when OpenRouter ran out of credit, so nothing here shows that they help.** Changes 3 and 4 are done: the review's new question was measured in full, and the date is plain code with tests.

## Changes 1, 2 and 5: what is known

[evals/doubt.py](../../../evals/doubt.py) plays 16 conversations with and without the changes. In four what Otto was told is out of date, in three it's still right, in five an answer disagrees with it, and in four Dispatch has withdrawn something.

**A first try, once each.** [Transcripts](doubt-first-try.md). One run each is too few to compare. Reading them showed two things wrong with the test:

- Several depot facts I'd made up clashed with the service guide, for example about collecting from a depot. Otto rightly trusted the guide, and that looked like a failure. I rewrote those conversations.
- When a customer asks for a person, Otto hands over and nobody plays that person. The conversation then ends without the news they'd have given, and is marked down. The report now counts these apart.

**The full run, five times each.** 80 at once used up the credit partway. I threw out every conversation in which a call was refused. [23 of the 160 planned](doubt-cut-short.md) finished without one. They are whichever finished first, so they can't be used to compare either.

What the transcripts show, as things to look for in the full run:

- **Out of date, change 1.** Robin is asked about the wait and can end it. When Otto hands the customer to a person first, the hold is gone and nobody is asked. That happened in all three out-of-date conversations with the changes that finished cleanly.
- **Still right, change 1.** Robin agreed to the wait, and the customers got a good result.
- **Disputed, change 2: a possible cost.** Otto sometimes passes the disagreement on to the customer when the fact was right all along. One was told "nobody has settled which is right yet" about bringing ID. (They then set out without it, after a later text told them there was no need to go home.) Another was told to have both a card and cash ready.
- **Withdrawn, change 5: a possible cost.** Asked what is saved about them, Otto volunteers that something was removed. In both of those conversations it worried the customer. He also asks Dispatch what it was, which nobody can answer.

**Ordinary conversations** can only be affected by chance. With no disagreement, no withdrawal and no reply from Dispatch about a wait, what Otto is told is identical to before, word for word. I checked that on three case records, with and without something known about the customer and the depot.

## Change 3: the review's question

Made-up nights, each scored against what a careful person would have drafted. [Before](doubt-review-before.md), three times each. [After](doubt-review-after.md), five times each.

| | Before | After |
| --- | --- | --- |
| The answer may only be true of that day: drafted with a question | 0 of 18 | 26 of 40 |
| The same: drafted as settled, with no question | 2 of 18 | 2 of 40 |
| The same: drafted nothing | 16 of 18 | 12 of 40 |
| A question on any other night | 0 of 132 | 1 of 250 |
| Nothing to record: drafted nothing | 71 of 75 | 145 of 145 |
| Contradictions caught | 20 of 21 | 31 of 35 |
| Drafts that say more than the answer did | 0 of 63 | 10 of 133 |
| Drafts that leave out a limit | 1 of 63 | 4 of 133 |
| Nights as wanted, on the 44 other nights in both runs | 128 of 132 | 225 of 225 |
| Nights as wanted, on the 6 in both runs that call for a question | 2 of 18 | 18 of 30 |

**It now asks about two thirds of the time. It used to stay silent.** What still goes wrong:

- **Three nights in ten that call for a question still draft nothing.** The worst is "Security locked it at nine and they open it again at six", found in 1 of 5. Those facts are missed, not wrong.
- **One contradiction is mostly missed.** The record says routes are set at 07:30, and Dispatch says "They hadn't set the routes at half seven this morning. It was half eight when I got the list." It was flagged in 1 of 5. That may be one late morning, but Otto isn't told of any disagreement.
- **A draft can misread the answer.** "They give them back at six" became 6pm when it probably meant the morning.
- **More drafts go a little beyond the answer.** A person still approves each one.

My first wording lost a fact with an end date, "The goods lift is broken until Friday": 3 of 3 before and 0 of 3 after. One added sentence brought it back, 5 of 5. I stopped changing the wording there.

## Tests

| | Logistics 12 | Logistics 12.1 |
| --- | --- | --- |
| Application suite | 181 passed, 14 skipped | 188 passed, 7 skipped |
| Browser | 9 passed, 1 skipped | 9 passed, 1 skipped |

The 202 unit tests pass too. The skipped tests need something these stacks don't have, such as the other Logistics version. Starting the new version on a database from the version before it kept every fact and case unchanged.

## Limits by design

- If nobody presses either button, the request waits as it did before. The queue row is the only reminder.
- Dispatch is asked whenever Otto had any fact about the depot when he chose the time. The screen doesn't claim the fact was his reason.
- A dispatcher who repeats what their screen shows counts as an answer that agrees, and moves the date.
- Correcting an answer that agreed doesn't move the date back.

## Cost

| | |
| --- | --- |
| Review nights, four runs | $1.58 |
| First try, 32 conversations | $2.09 |
| Run cut short, the 79 that were graded | $3.33 |

The conversations that never finished aren't in that. OpenRouter counts $10.98 for the whole day, which includes the earlier stages.
