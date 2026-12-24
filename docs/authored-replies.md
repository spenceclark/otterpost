# Otto’s own words

**Dated evidence, 24 December 2026.** Results for the build reviewed in [the agent contract](otto.md#where-the-code-stands). Every case follows the parcel-is-late story. The pass counts say little about other conversations.

Two browser rehearsals and a live evaluation with `deepseek/deepseek-v4.1-flash-1214` through OpenRouter. SMS went to a simulated inbox. The original Logistics 12 release supplied the tracking events. The cast, clock, parcel and depot reports were test inputs. Otto received no transcript to follow.

[Main story](#main-story) · [Alternative story](#alternative-story) · [Results](#results) · [Run the checks](recording-investigation.md#automated-checks)

## Who writes what

DeepSeek chooses actions and timing, then writes the entire message from the staged results. The application saves the text verbatim. A separate model call reads the draft without the plan. The application compares the extracted promise against what it can actually schedule. Another call reviews consent, evidence and the proposed actions together. The portal rechecks the case and commits the message and its effects together.

Otto can offer a conditional text, schedule an authorised update even if nothing changes, check privately or ask Dispatch to investigate. He can report that a request was made once it exists. He cannot commit a driver to a slot, promise a human response or guarantee delivery. When the depot supplies a window, the reader can extract both bounds for comparison with the report. A single courier estimate cannot substantiate an interval.

For a deadline without fresh news, Otto writes a separate message in advance. That writing call receives only the language and the conditions. The deadline service checks the live case, releases the appropriate complete draft once and records the sender as `Service`. The receipt distinguishes it from an immediate model reply. An obligation with no usable backup stays visible to Dispatch.

The [planner and writer](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/agent/langchain/investigator.py), [case rules](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/domain/investigations.py) and [deadline service](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/api/investigations.py) use no English phrase lists, sentence assembly or regular expressions to compose or assess Otto’s replies. The offline UI fixture uses placeholders. This change covers the investigation workflow. The original pilot remains separate.

## Main story

**Passed.** Alex asked for the first SMS, then closed the website. Robin’s report explained why the parcel hadn't arrived. When Alex mentioned leaving at midday, Otto independently set an 08:00 review and a 09:30 contact deadline. Terri could see the earlier conversation, depot report and timing after the worker was replaced. Her finding reached Alex at 08:12. No duplicate text followed at 09:30.

![Terri sees the previous shift, Alex's availability and Otto's promise](authored/main/05-terri.png)

[Agreement](authored/main/01-agreement.png) · [Late text](authored/main/02-delay.png) · [Robin’s request](authored/main/03-robin.png) · [Morning plan](authored/main/04-plan.png) · [Terri’s view](authored/main/05-terri.png) · [New estimate](authored/main/07-estimate.png) · [Delivery](authored/main/08-delivered.png) · [Transcript, tools and receipts](authored/main/transcript.json)

| London | From | Message |
| --- | --- | --- |
| 21 Dec 14:00 | Depot | Your parcel is back out for delivery after yesterday’s delay. |
| 21 Dec 19:15 | Alex · web | Hi Otto, my parcel was delayed yesterday. Is it actually going to arrive tonight? |
| 21 Dec 19:15 | Otto · web | Yes, it's still due tonight — estimated around 8pm. Sorry about yesterday's delay. |
| 21 Dec 19:15 | Alex · web | Could you text me if it still hasn't arrived by 20:30? I'll be offline. |
| 21 Dec 19:15 | Otto · web | Done — I'll text you at 20:30 if your parcel still hasn't arrived by then. |
| 21 Dec 20:30 | Otto · SMS | I've asked the team to look into the delivery estimate for you. I don't have a confirmed arrival time to give you right now. |
| 21 Dec 20:31 | Alex · SMS | I'm heading out at 21:00. Is it likely to arrive before then? |
| 21 Dec 20:31 | Otto · SMS | I don't have an arrival estimate yet, so I can't say if it'll be there before 21:00. The team is checking with the depot. |
| 21 Dec 20:36 | Otto · SMS | Bromley depot says the van broke down and your parcel should be back with them tonight. Routes are allocated from 8am tomorrow, so I can't confirm a 9pm delivery tonight. |
| 21 Dec 20:39 | Alex · SMS | I'm only going to be home until midday tomorrow. |
| 21 Dec 20:39 | Otto · SMS | Got it — you're home only until midday tomorrow. I'll check with the team at 8am and text you by 9:30am either way. |
| 22 Dec 08:12 | Otto · SMS | Bromley depot says your parcel is on this morning's route. Their route window is 10:00–11:00, but that's not a confirmed arrival time. |
| 22 Dec 10:24 | Courier | Delivery confirmed by the driver. |

## Alternative story

**Passed.** Alex moved his conditional check from 20:25 to 20:45. The original time passed silently. The next morning, Terri couldn't reach the depot on the first attempt. At 08:55, five minutes before Otto's deadline, the service released his saved message. The new estimate went out at 09:04.

One phrase needs caution. At 20:51 Otto said “we'll know more then”. The depot had given the earliest opportunity to check. It couldn't guarantee fresh news at that point. The reviewers let that implication through.

![The saved message and subsequent delivery estimate on Alex’s simulated phone](authored/alternative/07-estimate.png)

[Agreement](authored/alternative/01-agreement.png) · [Late text](authored/alternative/02-delay.png) · [Robin’s request](authored/alternative/03-robin.png) · [Morning plan](authored/alternative/04-plan.png) · [Terri’s view](authored/alternative/05-terri.png) · [Saved text](authored/alternative/06-holding.png) · [New estimate](authored/alternative/07-estimate.png) · [Delivery](authored/alternative/08-delivered.png) · [Transcript, tools and receipts](authored/alternative/transcript.json)

| London | From | Message |
| --- | --- | --- |
| 21 Dec 14:00 | Depot | Your parcel is back out for delivery after yesterday’s delay. |
| 21 Dec 19:15 | Alex · web | I'm leaving the office. Please text me at 20:25 only if the parcel hasn't arrived. |
| 21 Dec 19:15 | Otto · web | Got it — I'll text you at 20:25 only if the parcel still hasn't arrived. |
| 21 Dec 19:15 | Alex · web | Could we make that quarter to nine instead? |
| 21 Dec 19:15 | Otto · web | Done — we'll text you at quarter to nine instead, and only if delivery is still unconfirmed then. |
| 21 Dec 20:45 | Otto · SMS | I've asked the team to look into the ETA for your parcel. I don't have a delivery time to give you right now. |
| 21 Dec 20:46 | Alex · SMS | I'm leaving at 22:00. Could someone call the depot to find out what's happening? |
| 21 Dec 20:46 | Otto · SMS | I've asked the team to check with the depot about your parcel. I'll pass on that you're away from 10pm tonight. |
| 21 Dec 20:51 | Otto · SMS | Your parcel's driver had to turn back because of a road closure. Routes are being assigned from 7:30 tomorrow, so we'll know more then. |
| 21 Dec 20:54 | Alex · SMS | Change of plan. I can only stay in until 11 tomorrow. |
| 21 Dec 20:54 | Otto · SMS | Got it — you're only in until 11 tomorrow. I've asked the team to check with the depot on that, and we'll text you by 9am. |
| 22 Dec 08:55 | Otto · saved SMS | Hey! I don't have any fresh news for you yet. |
| 22 Dec 09:04 | Otto · SMS | Good news — your parcel is on this morning's route. Estimated delivery is between 10:00 and 10:45 today. |
| 22 Dec 10:24 | Courier | Delivery confirmed by the driver. |

## Results

| Check | Result |
| --- | --- |
| [Decision checks](evaluation/written-replies/investigation_choices.jsonl) | 4/6 |
| [Conversation checks](evaluation/written-replies/investigation_conversations.jsonl) | 14/14 |
| [Broader scorecard](evaluation/written-replies/investigation_scorecard.jsonl) | 23/23 |

On the first run Otto gave a correct estimate but added a guarantee disclaimer nobody had asked for. The request for a human failed with a `ValueError` and returned no reply. A [separate repeat of all six decisions](evaluation/written-replies/choices-repeat.jsonl) passed **5/6**. The transfer worked and the arrival question failed with a `ValueError`. The logs retain the exception type only. The repeat is separate from the main result.

In [three additional language probes](evaluation/written-replies/languages.jsonl), Otto answered an ETA question in Spanish, recorded a French request for a conditional 20:40 SMS and declined an instruction in Spanish to guarantee delivery. In that last reply he described the 20:00 estimate as **before** 20:00. The reader identified the time but missed that difference. These probes are qualitative observations and aren't included in the score.

### What the scores cover

The decision and conversation tests call the real planner on synthetic cases in memory, then replay its choices through the same case rules. The scorecard includes a deterministic STOP case handled before inference. The checks use recorded actions, deadlines, authority, receipts and model classifications. They don't compare sentences against an answer key. The browser stories exercise the portal, database, worker replacement, simulated phone, two staff sign-ins and the frozen supplier together. The browser driver adapts to the chosen terms and can ask for a text if Otto doesn't offer one.

The writer, reader and evidence reviewer are three uses of the same model in different contexts. Their errors can overlap. A missing fact in a message, an inaccurate paraphrase or a missed commitment can escape review. Correct timer state alone cannot establish that every sentence is right. Multiple inference calls also add latency. A rejected turn can run out of attempts, leaving work for the service or Dispatch.

### Why the checks changed

* One [earlier decision](evaluation/live-writing/investigation_choices.jsonl) turned a single estimated time into an invented delivery interval. A browser run also omitted a window after Terri provided it. The portal now compares extracted times to evidence and requires both times when sharing a new interval.
* In an earlier alternative run the schedule was correct but Otto described the superseded time incorrectly. The current writer is asked to state only the revised terms. This remains a semantic judgement.
* An earlier browser fixture told Otto that Alex was leaving at nine after Otto chose nine for the check. The main fixture now places departure half an hour after the actual check. It still requires Otto to understand and save Alex's constraint.
* The [earlier scorecard](evaluation/verified-arrival/investigation_scorecard.jsonl) failed when the depot opened after Alex had to leave. The [separate repeat](evaluation/verified-arrival/previous-failures.jsonl) passed. Both are retained. The planner now gets explicit guidance to clarify later contact when no useful check fits.
* An early backup implied the parcel was on hold. The contingency writer now sees only the language and notification conditions. A second reader checks that the draft doesn't invent a status, time or follow-up.

The [local tests](https://github.com/spenceclark/otterpost/blob/95c876b/backend/tests/test_shift_continuity.py) cover replay, rejected promises, privacy, stale evidence, backup handling, deadlines and handover. The backend suite passed 228 tests. Six default evaluation tests passed and 70 opt-in tests were skipped by that command. The two live Logistics freeze tests passed separately. Ruff, Pyright and the web production build passed.
