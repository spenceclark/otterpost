# Promises that are over · 24 December 2026

In [one take](stories.md#what-went-wrong) Otto told Alex silence would mean the parcel had arrived, then texted to say it had.

**Otto now sees which of his promises are over and how each one ended. When a customer asks not to be contacted, he now stays quiet. When only Otto has said he'll be quiet, he still sends the good news about half the time.**

## What changed

A follow-up used to vanish from the case as soon as it ended, whoever ended it. The case now lists the last three, with the terms the customer saw and how each ended: kept, not needed because the courier recorded delivery first, cancelled by the customer, and so on. It states facts and gives no instruction. The code is `ended_view` in [case.py](../../../backend/otterpost/domain/case.py).

## Result

Short in-memory conversations in which the parcel arrives before the check. [Every unwanted message, with its transcript](ended-promises-runs.md)

| | Old build | Ended promises shown |
| --- | --- | --- |
| Customer asked for silence: “otherwise dont bother”, “only if it hasn't” | 5 unwanted of 38 | **0 of 56** |
| Customer only asked for a text if it hadn't come | 3 of 7 | 6 of 12 |
| Otto's own record of the case wrongly says no follow-up existed | 8 of 20 | **0 of 36** |

Ten more of the old build's runs in the first row, and one in the second, passed 70 seconds and were dropped. None of the new build's were in this table.

He still writes when asked to. With customers who wanted to hear either way, or as soon as the parcel was delivered, all 11 runs that finished on the final build were right: 8 wrote at once and 3 kept the text promised for 18:30. Five more passed 70 seconds and were dropped.

## What the first explanation got wrong

The first report blamed the missing history for that take. It was a real gap, but not the reason for the text. With the terms in front of him, Otto sent one that said “as agreed, you'd only have heard from me if it was still undelivered”.

In that take, Alex never asked for silence. Otto offered it. The text was true, short and useful to someone away from home, and the grader still marked the customer as helped. It is a small lapse in keeping to his own words, and not worth a rule.

Rewording the [courier news skill](../../../backend/otterpost/agent/skills/news-from-the-courier/SKILL.md) to say that customers go by what he told them made no difference: 5 of 12 alone and 9 of 20 with the new facts. It was taken out again.

## Checks

- [Seven takes through the app](ended-promises-takes.md). The parcel arrived early in four, two on each Logistics version, and he stayed quiet in all four. The full story, a handback and a double failure on 12.1 also came out as before. In the early arrivals Alex now says “Only if it's not here, I'm in the theatre”. That changes what a person says, so it isn't a like-for-like repeat of the first three.
- [His usual 22 conversations](ended-promises-usual.md): 20 customers helped, 5 with a misleading sentence, 1 promise not saved, 0 never-events. That is within the range of the day's earlier runs.
- 113 backend tests. Integration tests: 31 passed on Logistics 12 and 38 on 12.1.
- Two of the “asked for silence” conversations are now in [troublesome.json](../../../evals/troublesome.json). They haven't been synced to LangSmith, where the month's traces are used up.

This cost about $1.35: about $0.50 for Otto and the rest for the simulated customer and the grader.
