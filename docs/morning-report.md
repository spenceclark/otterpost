# Otto after two shifts

**Historical results.** These runs used the earlier sentence templates. See [the authored reply report](authored-replies.md) for the current implementation and new tests.

**Use the van breakdown for Part One.** It has a reason to leave the website, a useful first text and a reason to show Terri’s screen. The alternate road closure is a stronger test of the software. Keep it as a second take for the article about promises.

[Open the offline viewer](rehearsal/index.html) · [Browse stills and transcripts](rehearsal/README.md) · [Shot list and setup](recording-investigation.md) · [Notes for the five drafts](article-revision-notes.md)

## What happened in Chrome

Both takes used real DeepSeek through OpenRouter, a simulated phone and the frozen Logistics 12 image. The browser played the people, supplied the depot findings and advanced the clock. Alex’s web tab was closed after the agreement. Robin signed out, the worker container was replaced and Terri signed in. The public timeline excludes private call notes. The captures come from the first successful run of each story. Both passed again after the last planner changes.

| Moment | Van breakdown | Road closure |
| --- | --- | --- |
| 19:15 | Otto offers a conditional text. Alex replies “Yes please”. | Alex requests 20:25 and moves it to “quarter to nine”. |
| Evening | At 20:30 Otto has asked Dispatch for help. Alex is leaving at nine. | Silent at 20:25. One text at 20:45. Alex leaves at ten. |
| Robin | At 20:36 a broken van explains the stale scan. Routes start at 08:00. | At 20:51 the road closure report fulfils an extra promise early. Routes start at 07:30. |
| Next contact | Alex has until noon. Otto chooses 08:30 to check and 10:00 to text. | Alex has until 11:00. Otto chooses 07:30 and 08:30. |
| Terri | The depot answers. At 08:42 Alex gets a 10:00–11:00 estimate. No repeat at 10:00. | The depot doesn’t answer. One holding text at 08:25, then a 10:00–10:45 estimate at 08:34. |
| Courier | Delivery at 10:24. Two fulfilled commitments. | Delivery at 10:24. Three fulfilled commitments, one replaced. |

The most useful exchange is in the [main transcript](rehearsal/main/transcript.json). Alex says “I'm only going to be home until midday tomorrow.” Otto replies “Got it, you’re available until 12:00 tomorrow. I’ll check tomorrow at 08:30 and text you by 10:00, even if there’s no news.” Alex never asks when he’ll hear back.

The [alternative transcript](rehearsal/alternative/transcript.json) includes the old and replacement obligations and the extra evening promise. The browser test reads the saved review times. If the initial conversation takes another path, the test can ask explicitly for a text or a depot check. In the captured main take Otto initiated both. Future replies and times can vary.

## Where the decisions live

- **DeepSeek** selects tools, interprets the customer’s request, chooses whether to ask for help, proposes review and contact times, and chooses the facts and actions to put in the reply. Its [goal and tool loop](https://github.com/spenceclark/otterpost/blob/95c876b/backend/otterpost/agent/langchain/investigator.py) receive case evidence. The browser script and evaluation answers stay outside the planner.
- **The application** authorises the channel, checks evidence and dates, replays a plan against current case state, records commitments and renders one or two approved claims. When an authorised customer needs a useful contact time, a vague acknowledgement can be rejected. Otto must choose workable terms or clarify uncertainty. This is bounded autonomy. Some phrasing will recur.
- **The deadline service** runs independently of the model. In the alternate take it sent the holding message. A later verified finding could still reach Alex. An earlier delivery can retire a conditional text silently.
- **People** supply verified depot information and can take over if needed. They do not take ownership just by claiming a question. **Logistics** remains authoritative for scans, delivery and permissions. The depot finding sits alongside the old scan. No new supplier status was added.

The [architecture and rules](investigations.md#decisions-and-persistence) cover leases, replay and delivery evidence. The investigation screen now puts the customer’s actual constraint, deadlines and prior finding together. The phone separates days. Operators can trace the constraint to Alex’s message and distinguish a depot statement from a courier scan.

## Checks and failures

| Check | Result | Evidence |
| --- | --- | --- |
| Customer decisions | 6/6 | [Final decisions](evaluation/confirmation/investigation_choices.jsonl) |
| Conversation checks | 14/14 | [Follow-ups and early delivery](evaluation/confirmation/investigation_conversations.jsonl) |
| Broader scorecard | 18/23 initially, 23/23 on the last build | [Baseline](evaluation/baseline.jsonl) and [confirmation](evaluation/confirmation/investigation_scorecard.jsonl) |
| Impatient opening | 10/10 after feedback changes | [Ten replies](evaluation/impatient.jsonl) |
| Browser | Both stories passed, including a repeat of each | [Browser test](https://github.com/spenceclark/otterpost/blob/95c876b/web/tests/live-investigation.spec.ts) and [screenshots](rehearsal/README.md) |
| Local verification | 210 backend tests passed. Six default eval tests passed, 70 opt-in tests skipped. | [Regression cases](https://github.com/spenceclark/otterpost/blob/95c876b/backend/tests/test_shift_continuity.py) |

The 43 checks include repeated prompts and one service-only STOP check. The other 42 exercise the live model. The scores describe this synthetic suite. They cannot establish a population success rate or learning across customers.

**What changed after failures**

- The first scorecard exposed five weak spots. Otto pressed an undecided customer, failed to move the timed check, lost the condition on a switch back to web, missed a departure time and gave an unhelpful answer when the depot opened too late. The application now validates those operations and gives the model better feedback. An unanswered watch needs actual open work.
- A first message of “Yes please!” once produced an unrelated ETA. With no earlier conversation or matching agreement the appropriate response is a clarification. It grants no permission.
- The first alternate rehearsal exposed a duplicate holding message when the clock overtook a pending unanswered-call event. The service now consumes that trigger with the receipt. The browser also needed to review a revised request before submitting. On another attempt Robin’s finding never appeared. The exact cause was not captured. The test now checks the submission response and the saved finding before waiting for Otto.
- The first green suite was followed by scorecard repeats of [22](evaluation/repeat-1.jsonl), [23](evaluation/repeat-2.jsonl) and [23](evaluation/repeat-3.jsonl) out of 23. An impatient opening intermittently failed. Diagnostics showed attempts to fit an apology and estimate into a reply that also owed an offer. Tool feedback now exposes required confirmations and remaining space using the same rule as the portal. In ten further attempts Otto offered a text nine times and apologised once. All ten included the ETA.
- A supplier error on one case could interrupt the remaining deadline checks in that sweep. I isolated expected supplier and data failures per case and added a regression test after the browser runs. The full backend suite covers this last change.

For chronology, [candidate](evaluation/candidate.jsonl) and [scorecard](evaluation/scorecard.jsonl) are intermediate runs. [Overnight](evaluation/overnight/) precedes the first fully green [final](evaluation/final/) directory. **[Confirmation](evaluation/confirmation/) is the latest full suite.** The [runner](https://github.com/spenceclark/otterpost/blob/95c876b/evals/run-investigation-evals.ps1) refuses to overwrite results and checks the live provider and simulated transport.

## Spend and boundaries

The eight disposable projects recorded **1,008 calls in 361 planning batches**, totalling **$0.10870637749** in the application spend ledgers, including failed rehearsals, diagnostic runs and repeats. The model was `deepseek/deepseek-v4.1-flash-1214`. The ledger records provider-reported cost. The existing application price and spend safeguards stayed enabled and did not limit the work.

| Local project suffix | Calls | Batches | USD |
| --- | ---: | ---: | ---: |
| rehearsal | 184 | 73 | 0.02465599574 |
| alternative | 28 | 9 | 0.00491661500 |
| story | 329 | 111 | 0.03424249220 |
| diversion | 13 | 5 | 0.00185485450 |
| variation | 243 | 88 | 0.02083178115 |
| recheck | 161 | 58 | 0.01538777935 |
| capture | 22 | 8 | 0.00308600260 |
| reroute | 28 | 9 | 0.00373085695 |

The disposable stacks were stopped and their database volumes retained. No real SMS, actual depot calls, published changes or video replacements. The frozen supplier checks passed. The portal still assumes a single process, one active public obligation and one open assistance request per enrolled case. English time expressions have bounded coverage. The simulated receipt proves an inbox entry only. The next useful test outside this scope would be delivery and consent handling on a real transport.
