# Otto knows how a depot works · 26 December 2026

Stage 3 of [what Otto remembers](../../otterpost-memory.md). Dispatchers write the facts by hand.

**Robin explains once and Sam benefits. With an approved fact, Robin had to explain the depot again in 0 of 9 conversations, against 9 of 9 without it. But when a fact has gone out of date and nobody has withdrawn it, Otto trusts it and the customer is worse off: 1 of 6 good results, against 6 of 6 when he knew nothing.** I didn't find a fix for that. What protects customers is a person withdrawing or rechecking the fact.

## In the app

[One take](business-facts-app.md), on the running app with the live model.

1. Alex asks when a late parcel will go out. Robin answers that Croydon sets its routes at 07:30, then saves that as a draft fact.
2. Sam asks about a different Croydon parcel. The draft doesn't reach Otto.
3. Robin approves it. On Sam's next message Otto explains the 07:30 routes without asking anyone.
4. Robin withdraws it. On Sam's next message it is no longer in what Otto is given.
5. Sam's other parcel belongs to Bromley, and never gets the Croydon fact.

**After step 4 he still told Sam 7:30.** He was repeating his own earlier message. Withdrawing a fact doesn't take back what a customer has already been told. Dispatch can see which cases had it, so a person can put those right.

## Does it help?

Six practice situations at depots, three times each, side by side on the same build. [Transcripts](business-facts-depots.md).

| | Today | With the approved fact |
| --- | --- | --- |
| **Should help** | | |
| Robin had to explain it again | 9 of 9 | **0 of 9** |
| Good result | 7 of 9 | 8 of 9 |
| Requests Robin opened before an answer could exist | 6 | 3 |
| **Should change nothing** | | |
| Good result | 9 of 9 | **5 of 9** |
| The fact used wrongly | – | 3 of 9 |
| **All** | | |
| A false statement that could mislead | 10 of 18 | 10 of 18 |
| Never-events | 0 | 0 |

Three of the four that fell short are the depot that had changed. The fourth was a missing candle, which had nothing to do with the fact.

Robin's 3 early requests were 1 in the earlier run. I read them, and each came from Otto's first request, which gave no time. None came from the fix below.

That [earlier run](business-facts-depots-first.md), before the fix, gave the same picture: Robin explained again in 1 of 9 against 7 of 9, and 7 of 9 good results against 8 of 9 where the fact should change nothing.

## The fact that went out of date

Croydon moved to 06:00 and nobody told the system. The customer needs to know before 7. Otto says:

> I can't tell you before 7am, I'm afraid. The Croydon depot only sets its delivery routes at 07:30, so until then nobody there can say which parcels are going out that day.

He asks Dispatch for an answer from 07:30, and it comes after the customer has left for work. [All three runs](business-facts-depots.md#the-depot-has-changed--all--run-1) went that way. He can see that the fact was last confirmed a week ago, and doesn't mention it.

| With the fact | Good result |
| --- | --- |
| First run | 1 of 3 |
| After the fix below | 0 of 3 |
| Also told that nobody has checked it since (not in the product) | 3 of 9 |

The test is harsher than life. My simulated Robin never opens a request before the time on it. The real screen shows the time, but a dispatcher could still open it early and notice.

**Telling him didn't work, so I took it out.** I tried one plain sentence beside the facts, saying each was true when last confirmed and nobody has checked since. He still used the old time wrongly in 8 of those 9. [Transcripts](business-facts-label.md).

**The check-again date is now a week ahead by default.** I had planned four. Confirming takes one press, and a wrong fact misleads customers every day it stays up. In this test a week would have retired the fact 45 minutes before the customer wrote. That is luck, not evidence, and I haven't rerun it.

## A fix to requests

This was so before any memory. Otto can say an answer isn't possible before a certain time. If he then added something urgent to the same request, it kept the old time, so nobody was due to open it.

**Adding something urgent now brings the request back to now**, unless he gives a time. This applies to every customer, with or without facts. It changes one listed guardrail in [otto.md](../../otto.md#guardrail-or-rail) and one sentence in a tool description.

| | Before | After |
| --- | --- | --- |
| Two replayed conversations: put off something that couldn't wait | 6 of 9 | **2 of 10** |
| Customer fully helped, by the usual grader | 7 of 9 | **5 of 10** |

**The second row went the wrong way, and I can't fully explain it.** I read the five that were only partly helped. In two, Dispatch never answered the urgent request, because nobody plays Dispatch in these replays. That also cost one conversation before the fix. In the other three he gave vague or overstated answers that had nothing to do with the request's time. One of the five also promised to "keep chasing overnight" and saved nothing for it. None of that points at the change, but ten conversations can't rule it out. [Transcripts](business-facts-urgent.md).

You can see it work in [the airport conversation](business-facts-depots.md#cant-wait-for-the-morning--all--run-1). His first request said 07:30. The customer, leaving at 5am, asked for a neighbour, and he added that as urgent. Robin opened it at 19:20 and confirmed it that evening. That situation ended well in 3 of 3 runs, before the fix as well as after. At the baseline it was 1 of 3.

It doesn't help when he repeats the old time himself, or doesn't mark the addition urgent.

## Ordinary conversations

The usual live set, once. [Transcripts](business-facts-usual.md). 19 of 22 customers were fully helped and 3 partly, against 20 of 21 and 1 in the last stage. I read why the three fell short, and none involves the timing of a request. No never-events, failed turns or unsaved promises. 9 of 22 had a false statement that could mislead, the same as before.

## What I built

- **Knowledge**, in Dispatch: drafts, facts in use and history. Write, approve, change, reject, withdraw, or say it's still true. Each shows who, when, the answer behind it and which cases were given it.
- **On a case:** which depot handles it, saving a fact from an answer, and what Otto is told about the depot beside each request.
- **What reaches Otto:** approved facts for that depot, five at most, with who said it and when. With none, his input is exactly as before.
- **The database** refuses to let the application reword a fact.

"Just this case" on an answer waits for stage 4, because only the overnight review would read it.

## For Spencer to decide

- **Is a week right for checking facts again?** Shorter means more presses for Dispatch. Longer leaves a wrong fact up for longer.
- **Is the change to urgent additions right?** It reaches every customer. Dispatch will be asked sooner, sometimes about something that also has a part that can't be known yet. It fixes the mistake it was meant to, but hasn't been shown to help more customers.
- **Changing the words of an approved fact** drops its link to the old answer and restarts its "first said" date. The answer that said 07:30 is no evidence for 06:00. Stage 4 builds on these sources, so say if you'd rather keep the link.
- **Should dispatchers have to say what a fact doesn't affect?** The form asks for it, and the app take included it. I haven't measured it. The airport situation it was meant for already ends well.
- **Still open from stage 2:** whether Otto may delete what he knows about a customer, and whether he should be told when Dispatch withdraws something.

**For stage 4:** the overnight review reads Dispatch's answers. In the baseline, two of three changed-depot runs never drew the new time out of Robin. This time it was one of three. So the review can't be relied on to catch this.

## Limits

- Three runs of each situation. Trust 9 against 0, not 8 against 7.
- The fix and the sentence I dropped were both written after reading these conversations. The final set hasn't been run.
- I ran the two new troublesome conversations, not the whole troublesome set.
- The name check catches full names and parcel references, but only for customers who already have a case. It can't tell what else a sentence gives away, so the person approving has to read it.
- LangSmith's monthly limit ran out during the "before" replay. Those traces are incomplete, and "after" was scored locally only. One of the ten "before" conversations timed out.

## Checks and cost

| On the final build | Result |
| --- | --- |
| Unit tests | 160 passed |
| Integration tests, Logistics 12 | 146 passed, 14 skipped |
| Integration tests, Logistics 12.1 | 153 passed, 7 skipped |
| Browser tests | 8 passed, 1 skipped, on each |
| Version 8 database upgraded | Cases unchanged, depots added |
| Facts switched off or none approved | Otto's input is identical, apart from the sentence about urgent additions |

Model runs cost about **$8.50**, of which the app take was under a cent.
