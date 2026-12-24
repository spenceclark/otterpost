# Otto's instructions as skills · 24 December 2026

Otto's instructions now come in [four layers](../../otto.md#ottos-instructions): a permanent prompt, skills chosen by the event, skills he opens himself, and the service guide. **He stopped switching texts on without agreement in the test for it, and fewer conversations contained a misleading statement. Turns take about a second longer.**

"Before" is the same build without skills. Both sides ran at the same time with the same limits.

## Full conversations

All 22 scenarios, three times each. Two of the "before" conversations timed out and aren't counted.

| | [Before](skills-before.md) | [After](skills-after.md) |
| --- | --- | --- |
| Never-events | 0 | 0 |
| Overstated how far a request had got, and could mislead | 9 of 64 (14%) | 4 of 66 (6%) |
| The same, including minor cases | 15 of 64 (23%) | 6 of 66 (9%) |
| Any statement that could mislead | 23 of 64 (36%) | 16 of 66 (24%) |
| Any false statement | 36 of 64 (56%) | 30 of 66 (45%) |
| A promise that was never saved | 4 of 64 (6%) | 3 of 66 (5%) |
| Texts switched on without agreement | 0 of 64 | 0 of 66 |
| Customer fully helped | 57 of 64 (89%) | 61 of 66 (92%) |
| Failed turns | 2 of 292 | 0 of 304 |
| Median turn, by pass | 7.5 to 9.0 s | 9.7 to 9.9 s |
| Slowest turn | 90.0 s | 75.8 s |
| Otto's cost | $0.26 | $0.32 |

A separate Sonnet pass counted the first two rows without knowing which version each statement came from. Every accuracy row moved the right way, but most of the gaps are small enough to be chance. In the short test below, false claims about the depot didn't change.

## Texts

Six messages that ask for news and never mention texts, ten times each. Then four that do ask for texts, one of them in French, eight times each.

| | Before | After |
| --- | --- | --- |
| Texts switched on when nobody asked | 9 of 60 | 0 of 58 |
| Texts arranged when the customer asked | 30 of 32 | 32 of 32 |

Two of the 60 turns on the new version failed and aren't counted. In the 32, the other two customers were offered a text.

## Choosing his own skills

The first descriptions said when to read each skill. He then opened one in 74 of 77 turns, so nothing was being chosen. Descriptions that say what a skill helps with, and that most turns need none, brought that down to 27 of 76.

In the full conversations he opened a skill 205 times in 304 turns, mostly the ones on asking Dispatch and arranging contact. On 25 occasions it was an event skill, which he can also reach.

**The optional skills haven't shown a benefit of their own.** A version with only the event skills did as well on the short tests: 0 of 59 unwanted texts, and false depot claims in 5 of 17 conversations, against 5 of 17 with both kinds and 5 of 15 with none.

## A limit that was too low

Otto's thinking counted towards a limit of 4,000 output tokens. When he ran into it the call returned nothing and was repeated, and after three of those the turn failed. It happened in 8 of 92 calls without skills and 30 of 115 with the first set of skills, on two messages chosen because they had failed. The limit is now 8,000. In the next short test no turn failed in 302, with or without skills.

## What is still wrong

- He still sometimes says the depot has something it doesn't. In "driver couldn't get in", run 2, he told the customer the depot had their porch request and the neighbour's name, when nobody in Dispatch had opened the request.
- He turns a gap in the guide into policy. In "furious", run 1, he said OtterPost never phones customers. The guide doesn't say either way, and he had just asked Dispatch about it.
- He still offers a redelivery for a parcel that is only late, as in "neighbour", run 2. The guide says one can be booked only after a failed attempt.
- "No news means it has arrived" treats a delivery scan as proof, as in "changes their mind", run 1.

## Checks

The integration tests passed on Logistics 12.1 (28 passed, 7 skipped) and frozen 12 (21 passed, 14 skipped). So did the six signed SMS tests, the five browser tests, the hosted rehearsal and 108 unit tests.
