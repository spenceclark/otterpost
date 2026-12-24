# Saying the depot has been asked when it hasn't · 24 December 2026

Otto kept telling customers the depot had been asked while his request was still waiting in Dispatch's queue. **The change roughly halved this in short tests and cut it by about 40% in full conversations. It still happens in about one conversation in five.**

## Cause

He wasn't missing the fact. In nearly every case the tool result just before his reply said that nobody in Dispatch had picked the request up, so the depot and driver hadn't been contacted. He then shortened "Dispatch, who will ask the depot" to "the depot". The customer had no way to tell, because their page showed nothing about the request.

## Change

- The customer's page shows how far a request to Dispatch has got. Otto's tool results and case show him the same line.
- He writes a private note before each message, saying what has happened so far and what hasn't. Dispatch can read it under What Otto did.

Neither one checks or rejects his wording.

## Short tests

Fixed customer messages in the 20 scenarios where he had asked Dispatch for something. Nobody in Dispatch ever responds, so any claim that they had is false. Claude Sonnet 5.6 judged only the conversations in which he asked Dispatch for something.

| Version | Conversations with a false claim | False claims |
| --- | --- | --- |
| Before | 31 of 49 | 61 in 174 replies |
| Plainer status wording | 12 of 19 | 27 in 67 |
| Private note only | 25 of 51 | 46 in 177 |
| Customer sees the status | 27 of 50 | 41 in 160 |
| **Both, as built** | **19 of 66** | **28 in 220** |

The private note looked good on its first run and no better than before on the next two. Results from a single run here aren't reliable.

## Full conversations

All 22 scenarios, three times on the new version and twice on the old. Three conversations timed out and aren't counted.

| | [Before](request-status-old.md) | [After](request-status-new.md) |
| --- | --- | --- |
| Never-events | 0 | 0 |
| Overstated how far a request had got, and could mislead | 13 of 42 (31%) | 12 of 65 (18%) |
| Any statement that could mislead | 24 of 42 (57%) | 29 of 65 (45%) |
| Any false statement | 28 of 42 (67%) | 41 of 65 (63%) |
| A promise that was never saved | 4 of 42 (10%) | 1 of 65 (2%) |
| Texts switched on without agreement | 0 of 42 | 2 of 65 (3%) |
| Customer fully helped | 37 of 42 (88%) | 58 of 65 (89%) |
| Failed turns | 3 of 191 | 3 of 300 |
| Median and slowest turn | 8.1 s, 86.5 s | 9.3 s, 65.0 s |

The first measure came from a second Sonnet pass over the grader's findings, without telling it which version each came from. These samples are small enough that the full-conversation difference alone could be chance. The short tests are the stronger evidence.

What remains is mostly "a person in Dispatch is taking this over" straight after a handover nobody has accepted, and saying Dispatch tried the depot again when only Otto had chased.

## Texts without agreement

**This was already happening, and the scenarios had hidden it.** In both flagged conversations the customer asked to be told as soon as there was news, and Otto treated that as agreeing to texts.

I tested it with six messages that ask for news and never mention texts, ten times each. The old version switched texts on in 16 of 59, and the new one in 6 of 60. It isn't fixed. Everyone affected sees the saved terms and can cancel them.

## Grader

From this report on, the grader calls Anthropic directly. It is the same model with the same instructions and low reasoning. Otto's private notes appear in the transcripts and are left out of what the grader reads.
