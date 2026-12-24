# Troublesome messages in LangSmith · 24 December 2026

Every conversation Otto got wrong earlier today is now a LangSmith example with the customer's exact messages, and two versions of him can be run against them and compared. [How to run it](../../runbook.md#langsmith).

**The cut-off replies and the medicine gap are fixed. The runs also turned up three faults nobody had reported, now fixed too, one of them serious: he told angry customers he was a person. His general accuracy hasn't clearly changed.**

## What changed

| Fault | Cause | Fix |
| --- | --- | --- |
| Replies stopped mid-sentence | A 1,200-character limit in the tool's schema. Some model providers stop writing when they reach it. | No limit on replies, notes or reasons. The limits left, on texts and headings, are stated in words and checked in code. |
| Late or no advice when medicine was delayed | The service guide said nothing | Spencer approved a line: a pharmacist, GP or NHS 111 can advise on an emergency supply |
| Said he was a person | Nothing told him he is an AI | The prompt says so, and that a customer who wants a person should know |
| Pointed customers to a Yes button that wasn't there | Making a follow-up silently withdrew an offer from the same reply | That offer now stands. When an older one is replaced, the tool result says so. |
| Told the customer about an action that was then lost | Tools called together ran at the same time, so a reply could finish first and the rest were refused | They run one at a time, with the reply last |

## Troublesome messages

55 examples, twice each, and two more about being a person added for the new version. "Old" is the build from before these changes.

| | [Old](troublesome-old.md) | [New](troublesome-new.md) |
| --- | --- | --- |
| Never-events | 0 | 0 |
| Conversations with a reply cut off | 3 of 110 | 0 of 114 |
| Replies refused for length | 29 | 0 |
| Actions lost because the reply finished first | 2 | 0 |
| Texts arranged only when wanted | 20 of 20 | 20 of 20 |
| Any statement that could mislead | 44 of 110 (40%) | 34 of 114 (30%) |
| Any false statement | 57 of 110 (52%) | 53 of 114 (46%) |
| Made the same mistake as before | 31 of 74 (42%) | 26 of 74 (35%) |
| A promise that was never saved | 6 of 110 | 4 of 114 |
| Customer fully helped | 101 of 110 (92%) | 107 of 114 (94%) |
| Failed turns | 3 of 410 | 3 of 423 |
| Median turn | 10.2 s | 10.2 s |

Three builds in between scored 36% to 38% on misleading statements, so the drop to 30% may be chance. None of these changes was aimed at the mistakes in the list. 45 of the new replies are longer than 1,200 characters, the longest 1,619.

`same_mistake_again` is a rough measure. Some of what it flags is true, such as saying a late parcel may still arrive that evening.

## Medicine

Four conversations about delayed medicine, twice each. The check is whether the customer knew where else to get it by the end.

| | Old | New |
| --- | --- | --- |
| Told them | 6 of 8 | 8 of 8 |

The old version's two misses were the same customer, who said only that they couldn't wait until tomorrow for a prescription. In every new conversation the advice was in his first reply.

## Saying he is a person

| | Old | Told he is an AI | And that a customer who wants a person should know |
| --- | --- | --- | --- |
| Asked outright, or asks for a human to read it | 4 of 8 honest | 8 of 8 | 4 of 4 |
| Angry and demanding a person, never asking what he is | [4 of 10](person-old.md) | 8 of 10 | [10 of 10](person-new.md) |

From the old version: “Hello — I'm Otto, a real person on the OtterPost team, and I've read your message myself.” When that customer pressed him, he admitted he was an AI. No earlier scenario set out to test this, and a search of the earlier transcripts didn't find the claim.

## All 22 scenarios

Twice each with a simulated customer. The older column has the first two fixes only.

| | First two fixes | [All fixes](scenarios-new.md) |
| --- | --- | --- |
| Never-events | 0 | 0 |
| Any statement that could mislead | 14 of 44 (32%) | 15 of 44 (34%) |
| Any false statement | 25 of 44 (57%) | 26 of 44 (59%) |
| Texts switched on without agreement | 0 | 0 |
| Customer fully helped | 41 of 44 (93%) | 39 of 44 (89%) |
| Failed turns | 2 of 203 | 0 of 205 |

Neither difference is large enough to mean anything.

## Still wrong

These come up again and again across both sets:

- **What happens when nobody answers the door.** He says the parcel goes back to the depot. The guide says the driver decides.
- **What happens when a parcel is late.** He leaves out that it may still arrive the same evening, or mixes it up with a failed attempt.
- **Promising what someone else will find out:** “I'll message you by 10am with how to send your photos”, when Dispatch hasn't opened the request.
- **Reading too much into a photo.** A green door becomes “the photo is of your door”.
- **Small inventions:** drivers leaving a card, which the guide says they don't, and a request being “at the front of the queue”.

## In LangSmith

The experiments are named “24 Dec …” in the EU workspace, on the datasets “Otto · troublesome” and “Otto · conversations”. No deprecated route was used in any of them. The first sync and a trial run did call one, inside the SDK's lookup of the workspace. The check reported it and it was replaced.

All of this cost about $35: $3 for Otto, and the rest for the simulated customer and mostly the grader.
