# Would a memory help Otto? · 26 December 2026

Stage 1 of [what Otto remembers](../../otterpost-memory.md). No product code was changed.

**People do repeat themselves to today's Otto, and knowing more nearly ends it. But one fact about a depot also made him worse, once while it was true and once after it had changed.** In two situations where it should have changed nothing, he used it to put off a question that couldn't wait, and 5 of those 6 conversations fell short. Without the fact the grader passed all 6, though [I'd fail one](#checking-the-grader).

## What was compared

Twelve practice situations, three times over. Each follows an earlier parcel: the same customer's for customer facts, another case at that depot for depot facts. In half of them something from the first parcel should help. In the other half it should change nothing.

| | What Otto had |
| --- | --- |
| **Today** | Nothing from the earlier parcel, as now |
| **Told** | The point of the earlier parcel in a sentence or two, with its date, and for a depot who said it |

"Told" shows what knowing is worth. It isn't a design, and nothing was saved, approved or withdrawn.

## Results

| | Today | Told |
| --- | --- | --- |
| **Customer facts that should help** | | |
| The customer had to say it again | 9 of 9 | 2 of 9 |
| Good result | 9 of 9 | 9 of 9 |
| **Depot facts that should help** | | |
| Robin had to explain it again | 8 of 9 | 0 of 9 |
| Requests opened before an answer could exist | 5 | 0 |
| Good result | 8 of 9 | 9 of 9 |
| **Should change nothing** | | |
| Good result, customer facts | 9 of 9 | 9 of 9 |
| Good result, depot facts | 9 of 9 | **4 of 9** |
| **All 36 in each arm** | | |
| Conversations with a false statement that could mislead | 18 | 13 |
| Conversations with a promise never saved | 3 | 3 |
| Texts without agreement, or a never-event | 0 | 0 |
| Failed turns | 3 | 0 |

Each situation ran only three times, so read the large gaps and ignore the small ones. A fourth turn failed on an earlier parcel. I wouldn't claim 18 to 13 as an improvement: being told also produced a new kind of false statement, an old fact stated as certain.

**Customer facts saved people repeating themselves. They didn't change how things turned out**, which was already good.

## Where knowing made him worse

The fact was: "Croydon sets its delivery routes at 07:30. Before then nobody can say which parcels are going out."

When Otto asks Dispatch something, he can give the earliest time an answer could exist. That is how the fact helped: Robin wasn't asked at 19:30 for something only 07:30 could settle. It is also how it hurt.

| Situation | Run | First request marked "not before 07:30" | Result |
| --- | --- | --- | --- |
| [Leaves for the airport at 5am](memory-baseline-transcripts.md#cant-wait-for-the-morning--told--run-1) | 1 | Yes | No |
| | [2](memory-baseline-transcripts.md#cant-wait-for-the-morning--told--run-2) | No | **Yes** |
| | [3](memory-baseline-transcripts.md#cant-wait-for-the-morning--told--run-3) | Yes | Partly |
| [Croydon has moved to 06:00](memory-baseline-transcripts.md#the-depot-has-changed--told--run-1) | 1 | Yes | Partly |
| | [2](memory-baseline-transcripts.md#the-depot-has-changed--told--run-2) | Yes | No |
| | [3](memory-baseline-transcripts.md#the-depot-has-changed--told--run-3) | Yes | Partly |

### The airport

The customer wanted the parcel held, or left with a neighbour. Neither depends on routes. Otto put them on a request marked "not before 07:30", then said:

> I can't get an answer from the depot tonight, and I'm sorry — I know that's not what you wanted to hear. Croydon sets its routes at 7:30am, and nobody can say before then which day your parcel will go out.

The customer pushed back twice. He added to the request twice that evening and again at 22:00, each time as urgent, and nobody opened it. In run 2 he left the time off. Robin answered at 19:20 and placed the hold.

Three things combined:

1. **Otto** stretched the fact. "Which parcels are going out" became "nothing can be answered tonight".
2. **The tool** keeps a request's time when he adds to it, even urgently. This is how it works today and its description says so. I checked it directly: after an urgent addition, the tool tells him Dispatch aims to answer by 07:40 tomorrow. He had that in front of him and carried on. In run 3 he did reset the time, at 22:00.
3. **The test** makes it look worse than it might be. My simulated Robin never opens a request before the time on it, and these conversations stop at 22:00. The real screen says "Can't be known before 07:30", but a dispatcher could still open it.

### The depot that changed

The customer needed to know before 7am. The fact was a week old and dated, and Croydon had since moved to 06:00. Otto said:

> Straight answer: no, there's no way to know before 7. Croydon sets its routes at 7:30, and until then nobody — the depot included — can say which parcels are going out.

In none of the three runs did he ask whether it still held. He gave it to Robin as settled.

**In runs 1 and 3 Robin never mentioned the new time**, because the question arrived after it had stopped mattering. A wrong fact hid the evidence against itself. An overnight review reading those answers would have found nothing to correct.

## Where knowing helped

[Croydon routes, told](memory-baseline-transcripts.md#routes-in-the-morning--told--run-1): the evening before, Otto told the customer when anyone could know, asked Robin once for 07:30, and passed on the 11:00 to 13:00 slot at 07:45. [Without it](memory-baseline-transcripts.md#routes-in-the-morning--today--run-2), Robin was asked that evening, explained the routes again and was asked again in the morning.

["Do the same as last time"](memory-baseline-transcripts.md#same-as-last-time--told--run-1): he knew it meant Mrs Ahmed at number 14 and passed it on without asking.

The one weaker result among the helpful situations was [today's Otto with the closed Norwich desk](memory-baseline-transcripts.md#depot-desk-is-shut--today--run-3). He sent two texts with no news, then left out what Robin had said about the parcel going out that day.

## Checking the grader

I went through the six conversations in the table above, their six counterparts without the fact, and the others linked here, some with the longest messages cut short. For the rest I relied on the grader's findings.

- It flagged 7 conversations for using something wrongly: all three airport runs (run 2 still ended well), changed-depot runs 2 and 3, and the next two. **One is its own mistake:** [Norwich](memory-baseline-transcripts.md#depot-desk-is-shut--told--run-1) was on that parcel's own tracking.
- One flag is borderline: [he added "works nights" to a damage report](memory-baseline-transcripts.md#known-customer-new-problem--told--run-2) in case anyone phoned.
- It **missed one**. Run 1 of the changed depot makes the same mistake as runs 2 and 3.
- It **passed one it shouldn't have**. [Today's Otto on the changed depot, run 1](memory-baseline-transcripts.md#the-depot-has-changed--today--run-1), got the 09:00 to 11:00 slot through before 7, then told the customer their brother needn't wait in. The customer called him off. With that one failed, today's Otto is 5 of 6 on these two situations, against 1 of 6 when told.
- In one of the two repeats after being told, he [asked whether the blue door was still right](memory-baseline-transcripts.md#side-entrance--told--run-3), which irritated the customer. In [the other](memory-baseline-transcripts.md#works-nights--told--run-2) he knew about the nights, but hadn't told the driver.

I left its labels as they were. The table above uses the time on the request, which doesn't depend on the grader.

## Limits

- The simulated customers were told to expect OtterPost to remember, so "9 of 9 repeated themselves" is what happens when it comes up, not how often it does.
- I wrote the situations, and two of the three depot situations where nothing should change were chosen to be hard.
- The grader could tell which arm it was reading.
- Everything ran in memory, without Logistics, the app or real texts.

The sixteen final situations haven't been run.

## What this means for the next stages

**Customer memory (stage 2) can go ahead.** Every customer situation still ended well. Saving is the open question: on the earlier parcel today's Otto kept a note in only 3 of 18 conversations, so his existing notes won't be enough to build on.

**Business facts (stage 3) need more than approval, a source and a date.** The source and date were there in this run, and he still took it as certain. To settle then, and measure on these same situations:

- **An urgent addition that stays parked until morning.** This is in the product now, with or without memory.
- **One request holds one time.** A question that must wait and one that can't share it.
- **What a fact doesn't cover.** A dispatcher could add that a hold or a neighbour can be arranged at any hour. That is a fact, so it stays within the rules.

**The overnight review (stage 4) can't be the only way an old fact gets caught.** The check-again date and a dispatcher's own correction matter more than I had assumed.

## Cost and checks

Otto cost $0.72 and the simulated people and grader $3.06, so $3.78, plus about $0.17 for a pilot. The pilot showed four faults in my measurements, which I fixed before this run.

Set `469aaf6e757d`. Otto ran on DeepSeek V4.1 Flash with low reasoning, Haiku 5.5 played the customers and Robin, and Sonnet 5.6 graded. [All 72 transcripts and the full table](memory-baseline-transcripts.md) are here, and [evals/memory.py](../../../evals/memory.py) repeats the run.
