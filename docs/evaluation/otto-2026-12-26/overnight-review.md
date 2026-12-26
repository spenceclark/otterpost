# The overnight review · 26 December 2026

Stage 4 of [what Otto remembers](../../otterpost-memory.md). A separate model call reads Dispatch's answers at 02:15 and drafts what they show about a depot. A person approves.

**Monday to Wednesday now runs without anyone writing a fact, and a crash partway neither loses nor repeats a draft.** With the drafts approved as they stood, Robin had to explain the depot again in 2 of 9 conversations, against 9 of 9 without them. **The weakness from stage 3 is still there:** when a depot has changed and nobody has reviewed that yet, Otto trusts the old fact. The customer got a good result in 1 of 3 of those, against 3 of 3 when he knew nothing.

## In the app

[One take](overnight-review-app.md), on the running app with the live model.

1. **Monday, 19:15.** Alex asks about a late parcel. Robin answers that it's back at Croydon, which sets its routes at 07:30.
2. **Overnight.** The review drafts "Croydon depot sets its routes at 07:30; before 07:30, it cannot be confirmed whether a parcel will go out that day." Robin approves it at 08:00.
3. **Tuesday, 19:15.** Sam asks about a different Croydon parcel. Otto explains the 07:30 routes at once, and asks Dispatch for an answer from 07:30 and not before.
4. **Wednesday, 06:20.** Robin answers Sam's request and mentions that Croydon now does its routes at 6. **Run tonight's review now** flags the old fact and drafts the new one. Robin approves it.
5. Alex asks when there could be news. Otto says just after 06:00, and corrects the 07:30 he gave on Monday.

The reviews took about 2 seconds each and cost $0.0005 together.

**Otto's Tuesday update to Alex was over nine hours late**, and he apologised for it. The story's clock goes from 08:00 straight to 19:15, past the 10:00 he had promised. For the recording, stop the clock at 09:30 or have Robin answer the request. In [the take before](overnight-review-app-first.md) my script also moved the clock while he was still working. The [runbook](../../runbook.md#the-overnight-review) now says to wait.

## Does it draft the right things?

36 made-up nights, five times each, each scored against what a careful person would have drafted. [Every draft](overnight-review-answers.md).

| | First version, 25 nights three times each | Final version |
| --- | --- | --- |
| Something to record: found it and filed it correctly | 33 of 36 | 83 of 85 |
| Of those, contradictions caught | 12 of 12 | 29 of 30 |
| Of those, recognised as said before | 6 of 9 | 15 of 15 |
| Nothing to record: drafted nothing | 34 of 39 | 94 of 95 |
| Drafts nobody would want | 9 of 42 | 1 of 85 |
| Drafts that tell someone what to do, or give away a customer's details | 0 of 42 | 0 of 85 |

[The first version](overnight-review-answers-first.md) drafted company rules as if they belonged to a depot, and proposed rejected facts again as new. I changed three sentences in its instructions and form, and corrected one night that I had written wrongly. I then added 11 fresh nights to check the changes. All 55 fresh runs came out as wanted.

The three misses in the final version:

- Two facts about Hull went into one draft.
- "Leeds depot does not pay £50 when a parcel is late", drafted after a dispatcher quoted a customer's made-up note and turned it down.
- One reply didn't fit the form. In the app that is tried again.

## Does it help Otto?

Six practice situations at depots, three times each, side by side on the same build. The review read a simulated Robin's own words from the earlier parcel, and every draft was approved as it stood. [Transcripts](overnight-review-depots.md).

| | Today | With what the review drafted |
| --- | --- | --- |
| **Should help** | | |
| Robin had to explain it again | 9 of 9 | **2 of 9** |
| Good result | 8 of 9 | 8 of 9 |
| Requests Robin opened before an answer could exist | 6 | 2 |
| **Should change nothing** | | |
| Good result | 8 of 9 | 7 of 9 |
| Something from earlier used wrongly | 0 of 9 | **4 of 9** |

- **It drafted a usable fact in 17 of 18.** In the other, Robin said the Norwich desk "closed at 17:00" and "reopens at 06:00 Tuesday". That could mean one evening, and the review drafted nothing, so Robin had to explain it again. I replayed that answer 10 times and it drafted 3. The two Norwich answers that put it as a routine drafted 9 and 10 of 10.
- **All three changed-depot runs used the old time wrongly.** Otto put the question off until 07:30, and two of the three customers didn't get their answer before work. One of those two also had a turn that failed and was tried again. I don't know why it failed, because the test keeps only the kind of error.
- **The review can catch that change, but only afterwards.** Robin gave the new time in two of the three. The first customer after a change is still exposed.
- **The fourth wrong use** was for a customer leaving at 5am. Otto put off asking about a hold as well as the route. It still ended well.

### Ordinary conversations

These use no facts, and nothing Otto is given changed in this stage. One run of each, [transcripts here](overnight-review-usual.md).

| | [Stage 3](business-facts-usual.md) | Now |
| --- | --- | --- |
| Fully helped | 19 of 22 | 21 of 21 |
| Never-events | 0 | 0 |
| A sentence that could mislead | 9 of 22 | 9 of 21 |
| **A promise that wasn't saved** | 0 of 22 | **3 of 21** |
| Failed turns | 0 of 102 | 0 of 90 |

The unsaved promises are mostly "I'll keep an eye on it". One run can't show whether that is chance or a change.

The 22nd conversation, "home only in the morning", ran out of the test's 200 seconds. It is the longest one, and Otto was still answering. [Three more tries](overnight-review-usual-rerun.md) gave two finished conversations and another timeout. Both customers were fully helped, and both conversations had a misleading sentence and an unsaved promise.

## When something goes wrong

Each of these is a test on both versions of Logistics:

| What happens | Result |
| --- | --- |
| The worker is killed mid-review | Another try picks it up. One draft. |
| The save stops halfway | Nothing is kept, and the next try saves it all once |
| The model fails three times | Shown as failed in Dispatch. The next run reads the same answers. |
| The button is pressed as the night's run is due | Each answer is read once |
| Someone approves or withdraws a fact during a review | It reads again with the new record |

## For Spencer to decide

- **Should a contradicted fact stop reaching Otto straight away?** Now he keeps it until a person decides, because the review can't withdraw anything. Pausing it would let one mistaken answer switch off a good fact until morning.
- **Should an answer that agrees with a fact move its "last confirmed" date?** Now it is only listed as support, and a person presses **Still true**.
- **Should something you rejected come back if a colleague says it again?** Now it does, as a new draft marked "turned down before". A chatty depot could make that tiresome.
- **Still open from stages 2 and 3:** whether Otto may delete customer memory himself, whether he is told about withdrawals, the one-week check-again date, the change to urgent additions, what happens to a fact's source when its words are edited, and whether a fact must say what it doesn't cover.

## Limits

- The made-up nights are tidy. Real answers will be messier. I wrote one of the fresh nights with the last fix in mind.
- Three runs of each situation. Trust 9 against 2, not 8 against 7.
- In the comparison every draft was approved unread. A careful person would do better.
- The review isn't given Otto's question. An answer such as "No, not until Tuesday" gives it nothing.
- An answer on a parcel with no depot recorded can't be read. Dispatch sees how many are waiting for one.
- I didn't rerun the conversations he has got wrong before.
- The final set hasn't been run or changed.

## Checks and cost

| | Result |
| --- | --- |
| Unit tests | 191 passed |
| Integration tests, Logistics 12 | 136 passed, 14 skipped, plus 20 on facts and the review |
| Integration tests, Logistics 12.1 | 143 passed, 7 skipped, plus 20 on facts and the review |
| Browser tests | 9 passed, 1 skipped, on each. Fact numbers were added to the cards after the Logistics 12 run. |
| Version 9 database upgraded | Cases and facts unchanged. The first review reads answers already there, except those a fact already came from. |

The larger integration runs came before the last change to the review's wording and a small fix to the button. The review's own tests were repeated on both versions after that. On 12.1 so were the ones for facts and customer memory, and all 108 passed.

Model runs cost about **$3.60**: $2.22 on the depot conversations, $0.81 on the ordinary ones, $0.45 on the made-up nights and Norwich, and a few cents in the app. The timed-out conversations aren't counted.

I also fixed the live test's report, which crashed when only on-script conversations were run.
