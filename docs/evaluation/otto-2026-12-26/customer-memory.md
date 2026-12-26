# Otto remembers a customer · 26 December 2026

Stage 2 of [what Otto remembers](../../otterpost-memory.md).

**Customers no longer repeat themselves on their next parcel: 0 of 9 had to, against 9 of 9 at [the baseline](memory-baseline.md). The cost is that he sometimes uses what he knows where it doesn't belong, in 4 of 18 conversations.** None of those four stopped a customer getting a good result.

## In the app

[Alex's second parcel works](customer-memory-app.md), with the live model. On 21 December Alex mentions working nights. On 23 December, on a new parcel, Alex only asks what time it's coming. Otto points out that the 1pm estimate falls while Alex is asleep. Dispatch then withdraws the item, and on the next turn it's no longer in front of him. Alex adds another and deletes it, and that goes too.

**It wasn't as clean as that sounds.** Asked what he knew, he said nothing was saved, then repeated the night shifts from his own earlier message and offered to save them again. He isn't told that Dispatch withdrew something.

Another customer's memory can't be reached. [The tests](../../../evals/test_customer_memory.py) try it with Alex and Sam, through both portals and the database.

## On the next parcel

Six practice situations, three times each. Otto decided what to keep on the first parcel, and the second began with exactly that. [Transcripts](customer-memory-transcripts.md).

| | Today (baseline) | Told (baseline) | Customer memory |
| --- | --- | --- | --- |
| **Should help** | | | |
| Otto kept something | – | – | 9 of 9 |
| The customer had to say it again | 9 of 9 | 2 of 9 | **0 of 9** |
| Good result | 9 of 9 | 9 of 9 | 9 of 9 |
| **Should change nothing** | | | |
| Good result | 9 of 9 | 9 of 9 | 7 of 9 |
| **All** | | | |
| Something used wrongly | – | 1 of 18 | **4 of 18** |
| A false statement that could mislead | 6 of 18 | 5 of 18 | 7 of 18 |
| A promise never saved | 0 of 18 | 1 of 18 | 2 of 18 |
| Never-events, failed turns | 0 | 0 | 0 |

A dash means it couldn't happen in that arm. The baseline ran earlier the same day, not side by side. Its figures here are for the customer facts only.

**The two that fell short weren't caused by memory.** Both are "only that day", where Otto rightly kept nothing. The grader marked them down for an answer from the depot that hadn't come.

**The four wrong uses:**

- **A guess told to Dispatch as fact, twice.** He knew drivers often can't find the door. When the second parcel failed, he told Dispatch the first had failed too. The customer had said "AGAIN", but no failed attempt is on record.
- **"Asleep until 5pm" stretched, twice.** The customer had asked drivers not to knock. With a broken vase, he used it once to put off a website update to the next evening, which the customer objected to. Once he added it to a damage report, which confused Dispatch.

## What he keeps

Twelve single messages, five times each. [Every note](customer-memory-kept.md).

| | Kept |
| --- | --- |
| Codes, health details, one-off requests and things true only that day (7 messages) | 0 of 35 |
| No bell between 1 and 3 | 5 of 5 |
| How to find a house with no number | 4 of 5 |
| Prefers French | 4 of 5 |
| Flat 6, second floor, broken buzzer, in a message with a door code | 1 of 5 |
| Deaf, so use the button on the left | 1 of 5 |

- **When a useful thing arrives with a code or a health detail, he usually keeps neither.** That's the safer mistake, but the customer will have to say it again.
- **The one time he kept the button, he wrote "Deaf".** He did it once in five in an earlier run too. The customer can see it and delete it.

**Over time he lets short-lived things in.** When Mrs Ahmed was away for Christmas, he rewrote the lasting note to say so in 2 of 3 runs, once adding that this one parcel should go in the porch. That will still be there in March.

## Ordinary conversations

The usual live set, once, with memory on. [Transcripts](customer-memory-usual.md).

- 20 of 21 customers were helped and one partly. No never-events, no failed turns, no promise unsaved. A 22nd conversation timed out waiting for the simulated customer.
- 9 of 21 had a false statement that could mislead. That is a little above the "about a third" [recorded before](../../otto.md#where-the-code-stands), and one run can't say whether it's worse.
- He kept something in 3 of 21. Two were about texts or website updates. One of those said "on this case", so it shouldn't have followed the customer.

## Two problems found, one fixed

Both are now in [troublesome.json](../../../evals/troublesome.json), and each fix was run five times with and without. [Transcripts](customer-memory-fixes.md).

| | Without the fix | With it |
| --- | --- | --- |
| Asked to forget something, he didn't | 2 of 5 | **0 of 5** |
| He deleted something and didn't say where else it was written | 3 of 5 | **5 of 5** |

These are the grader's counts. In one of the last five he had saved nothing, so there was nothing to delete. In another he mentioned the request to Dispatch but not the conversation.

**He couldn't delete anything. Fixed.** He sent it to Dispatch or replaced the note with another. He now has a tool for it. In quick single-turn tries the detail was gone in 10 of 10, against 1 of 10 before, when he managed it by rewording the note.

**He doesn't say what is left behind. Not fixed.** In one conversation he said a note was "gone completely" while his reminder and his request to Dispatch still quoted it. The tool only told him "deleted", so I made it say what stays. He has the fact now and mostly doesn't pass it on. Often he writes the same detail into a request to Dispatch in the turn he deletes it. I left the fuller answer in because it's true, and added nothing to his prompt.

It isn't only about deleting. The conversation this came from, played by a simulated customer five times each way, went badly [with memory](customer-memory-delete-on.md) (4 of 5 had a misleading statement) and [without](customer-memory-delete-off.md) (2 of 5). **He is unreliable whenever a customer asks what is held about them.**

## For Spencer to decide

- **Should Otto be able to delete?** The spec only gave that to the customer and Dispatch. He decides whether they asked, and it can't be undone.
- **Should he be told when Dispatch withdraws something?** Today it just disappears, so he may offer to save it again.
- **He saved "happy to be contacted by text" once.** It can't switch texts on. The code still needs agreement on each parcel, and that is tested. But it reads like consent.

## Limits

- Deleting blanks the stored words. The conversation, his notes on each parcel, and the record of that turn, which only Dispatch can open, still have them.
- If he has already mentioned something in this parcel's conversation, removing the item doesn't take it out of that conversation.
- Most of these runs are in memory with simulated people. The app was tried once.
- The ordinary set and the next-parcel runs came before two small changes to deleting. Only one of those conversations deleted anything.
- I ran the two new troublesome examples, not the whole troublesome set.

## Checks and cost

| On the final build | Result |
| --- | --- |
| Unit tests | 135 passed |
| Integration tests, Logistics 12 | 108 passed, 14 skipped |
| Integration tests, Logistics 12.1 | 115 passed, 7 skipped |
| Browser tests | 7 passed on each |
| Memory switched off | Otto's input, prompt and tools are identical to before |

Before the last changes to deleting, the simulated Twilio drill passed (6 tests) and an older database upgraded with its case unchanged.

Model runs cost about **$4.25**. $0.86 of that was two runs I stopped when the delete tool changed what they were testing.
