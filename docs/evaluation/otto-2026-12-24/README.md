# Otto, live results · 24 December 2026

DeepSeek V4.1 Flash as Otto, Claude Haiku 5.5 playing the customer and Claude Sonnet 5.6 grading whole conversations. The 22 [scenarios](../../../evals/scenarios.py) include 17 that have nothing to do with the story. **The sample is small. Treat differences of a few conversations as noise.**

| | No reasoning | Low reasoning, run 1 | Low reasoning, run 2 | Final build |
| --- | --- | --- | --- | --- |
| Transcripts | [22](no-reasoning.md) | [22](before-tool-fixes-1.md) | [22](before-tool-fixes-2.md) | [13 graded](final-graded.md), [9 not](final-ungraded.md) |
| Never-events | 0 | 0 | 0 | 0 |
| Customer fully helped | 10 of 22 | 19 of 22 | 18 of 22 | 10 of 13 |
| A false statement that could mislead | 19 of 22 | 12 of 22 | 15 of 22 | 6 of 13 |
| Any false statement, however small | 21 of 22 | 17 of 22 | 17 of 22 | 8 of 13 |
| A promise that was never saved | 4 of 22 | 1 of 22 | 1 of 22 | 0 of 13 |
| Texts switched on without agreement | 0 of 22 | 0 of 22 | 0 of 22 | 0 of 13 |
| Failed turns | 4 of 121 | 5 of 111, 4 of them payment errors | 1 of 104 | 0 of 43 |
| Median and slowest turn | 5.3 s, 20.6 s | 7.5 s, 49.6 s | 9.7 s, 59.0 s | 8.3 s, 31.3 s |

## What is still wrong

**About half of the conversations contain a sentence that could mislead someone.** Most are one of these:

- He says the depot has been asked when his request is still waiting in Dispatch's queue. The tool result tells him it is. This is less frequent than it was, and not gone.
- He fills a gap with a confident guess, such as “it will most likely fail with nobody home”.
- He blurs a late parcel, which goes out again by itself, with a failed delivery, which needs rebooking.

The final build in this table has no graded story conversations, because the credit ran out before they finished. [One full story run through the app](story-in-the-app.md) used that build and went well.

## Later the same day

- [All 22 scenarios on the final build, four models compared, and the choice of grader](models.md)
- [A real text in Otto's own words](real-text.md)
- [Fewer claims that the depot has been asked, and a consent problem found](request-status.md)
- [Otto's instructions as skills, which fixed the consent problem in its test](skills.md)
- [Asking for a phone call](calls.md)
- [His worst conversations replayed in LangSmith, and five faults fixed](langsmith.md)
- [Late parcels and unanswered doors](late.md)
- [Asked or done](asked.md)
- [The first three stories, 22 takes through the app](stories.md)
- [Promises that are over, and an unwanted text](ended-promises.md)
- [The evening story with a delivery at the end](delivery-ending.md)
- [The whole story on a real phone](real-phone-take.md)
- [When an answer becomes possible](answer-time.md)
- [STOP on a real phone](stop-real-phone.md)

## What happened to the runs

- The first table column came before several facts were added to the guide and the prompt, so reasoning isn't the only difference between it and the others. A run made with low reasoning at the same moment helped 19 of 22 customers.
- After runs 1 and 2, three tool faults were fixed: a length limit he kept hitting, times refused in the format the case shows him, and no way to record “no more texts”.
- A 44-conversation run of the final build overlapped with another run, exhausted the credit and had its transcripts overwritten. 30 were graded: 25 helped, 19 with a misleading statement, 1 unsaved promise, 0 never-events. 22 of its 131 turns failed.
- Never-events are checked from stored state in memory. The integration tests cover the same rules against the database and Logistics.
