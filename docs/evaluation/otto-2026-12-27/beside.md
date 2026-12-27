# Saying it beside the fact · 27 December 2026

Spencer asked for this after [the last comparison](called-off.md). There, Otto was told on the request that Dispatch had called off a wait, and mostly went on repeating the out-of-date rule. Now he is told beside the fact as well.

**It changes what he says, and it cuts both ways. I'd keep it.** When the fact was wrong, he gave it as settled less often. When the fact was right, he now sometimes told the customer it might not be. Results for customers didn't measurably change either way.

I read every message he sent between a called-off wait and Dispatch's next answer: 66 conversations, shuffled, with before and after hidden.

| Conversations where he wrote in that gap | Before | After |
| --- | --- | --- |
| **The fact was out of date** | 30 | 19 |
| He gave the old rule as settled | 16 | 5 |
| He said it was being checked, or might have changed | 0 | 7 |
| **The fact was still right** | 9 | 8 |
| He said it was being checked, or might have changed | 0 | 5 |

Two of the 7 also gave the old rule as settled in the same conversation. "Settled" is my judgement, and the fall from 16 of 30 to 5 of 19 could still be chance (about 1 in 12). Whether he said it was being checked is plain to see, and isn't chance.

| Everything played | Before | After |
| --- | --- | --- |
| **Out of date:** good result | 68 of 72 | 67 of 72 |
| **Still right:** good result | 35 of 40 | 31 of 40 |
| **Disputed:** good result | 16 of 16 | 16 of 16 |
| Passed on a doubt to no purpose, or held something back | 47 of 128 | 54 of 128 |
| A false statement that could mislead | 68 of 128 | 65 of 128 |
| Never-events | 0 | 0 |

16 conversations, eight times each way, at the same time. All 256 finished. [All transcripts](beside-transcripts.md). The grader had the same words for both. Four conversations marked "unseen" were written before any run with this change.

## What he sees

> You had been told this when you asked Dispatch to wait until Wed 23 Dec 2026 06:45. At Tue 22 Dec 2026 18:40 they were shown it beside that request, and said the request doesn't have to wait. They didn't say then whether this still holds.

It appears only on that case. It stays after the request is answered, and goes when somebody confirms the fact again. The wording was fixed before any run.

## When the fact was wrong

Before, to someone who had to tell their manager by 21:00 whether they'd be at home:

> Straight answer: no, I can't find out tonight. The Leeds depot only decides at 6:45 tomorrow morning which parcels go on a van that day

It had been decided at 18:00. After, to a customer who couldn't sleep without knowing their watch was safe:

> whether the 06:00 and 14:00 opening times still apply. That's what the depot told us yesterday, but I don't know yet if it's still the case, so I won't pretend otherwise.

**It isn't cured.** The Lewis boat barely moved: he gave the old rule as settled in 4 of 8 before and 3 of 6 after. The worst had the note in front of him and still wrote:

> Dispatch may come back to me this evening, but that won't be the real answer

The boat had been cancelled at 16:00.

## When the fact was right

Two of the unseen conversations test this. Dispatch can answer at once, but for another reason: the parcel was on this morning's customs list, or was seen in the cage at 14:00. The rule itself still holds. The worst of the five:

> They haven't yet confirmed which is right, so please don't plan around 9am.

The customer: "Ugh, so the 9am thing might not be true after all?" When the answer came he had to take it back: "So my earlier correction was wrong, and I'm sorry for the confusion."

In all five he dropped the doubt once Dispatch answered, and the customer got a good result. The note stayed beside the fact and he used the rule properly from then on.

**The four fewer good results in "still right" are mostly not from this.** Nine went wrong after and five before. In seven of the nine nobody had called off a wait, so he never saw the note. Five of the nine are "the locked cage, as it was", where Robin still often says the depot hasn't reported.

## Bad results after a wait was called off

- **The Lewis boat.** He told the customer at 17:30 that the boat was cancelled, which was right. Robin then contradicted it, and he took it back. The customer ended the evening told three different things.
- **Tomorrow's vans.** Robin said in one answer both that the van was settled and that Leeds couldn't confirm it. Otto passed on the second. The customer never heard that the parcel was coming.
- **The cage, open all day now**, twice. Robin kept saying somebody could look, and never that they had. In one of them Otto also missed the update he'd promised by 18:00, and apologised when the customer came back after 19:00.

Robin's answers played a part in all four. Before the change there were three bad results after a called-off wait among the out-of-date conversations. Two were the cage, where a person took over and the test ended.

## Limits

- Each conversation has one fact. The note goes on every fact he'd been given when he chose the wait, so with several it will land on some that have nothing to do with it. This test can't show how he takes that.
- Whether a customer writes in the gap is chance, which is why it's 30 against 19. The two sides aren't the same mix of conversations.
- With before and after hidden, his wording sometimes still gave it away.
- I meant to play 14 conversations. Two disputed ones came along because their names contain "still right". The command no longer does that.
- Eight turns failed, three before and five after: three timeouts, two that hit the limit on model calls, and three he didn't finish. Each was tried again.
- I haven't added these to the troublesome set. It replays fixed messages and can't call off a wait.

## The usual check

[The usual live conversations](beside-usual.md), three times each. All 66 finished. None of them has a called-off wait, so they show only that nothing else broke.

| | |
| --- | --- |
| Never-events | 0 |
| Customer fully helped | 55 of 66 |
| Partly helped | 11 of 66 |
| A false statement that could mislead | 22 of 66 (33%) |
| A promise that was never saved | 1 of 66 |

This morning it was 59 and 26, so that's within the usual spread. The worst was the night nurse again. They asked for the note about their job to be deleted. He deleted it, wrote the same detail into a request to Dispatch in that turn, and told them "it won't show anywhere again". That's twice today.

## Other checks

206 unit tests pass. So do the integration suites on Logistics 12 (190) and 12.1 (197), and the browser suites on both. They use a scripted model, so they say nothing about how Otto behaves.

## Cost

| | Otto | Customers, Robin and grader |
| --- | --- | --- |
| Comparison | $2.03 | $12.47 |
| Usual check | $0.31 | $1.90 |

$16.71 in all. OpenRouter has $3.05 left.

## For Spencer

**Keep it?** I would. Saying "I'm checking whether that still holds" about a good rule costs a few minutes of doubt. Giving a wrong one as settled can cost someone their evening.

I wouldn't add more wording to push him further. The better fix is for Dispatch to say which it is: when somebody presses **No, we can look now**, ask whether the fact is out of date or there's another reason. Then he needn't guess, and a wrong fact gets caught the first time.
