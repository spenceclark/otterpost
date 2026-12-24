# Otto’s two-day conversation with DeepSeek

**Historical results.** In this build the application rendered Otto’s replies from templates. [The agent contract](otto.md) describes what we are building now.

24 December 2026 · OpenRouter · `deepseek/deepseek-v4.1-flash-1214` · Logistics 12 · Simulated SMS

**Alex switched from the website to SMS with one request.** He received both promised updates and the case closed on delivery. He still had to ask when he’d hear back the next morning. In the [original test](deepseek-investigation-results.md), the evening update stayed on the website and every reply carried a disclaimer.

## What Alex saw

This is the customer timeline from the final integrated run. The three people used separate authenticated portal sessions via HTTP. The clock, courier, depot and SMS inbox were simulated. DeepSeek chose the tools, timing and content. The application rendered the selected facts and commitments. The model received no film times, expected sequence or character names in its instructions.

### Monday on the website

**19:15 · Alex**

Hi Otto, my parcel was delayed yesterday. Is it actually going to arrive tonight?

**Otto**

The courier’s aiming for 20:00. Shall I post an update here at 20:30 if the courier still hasn’t confirmed delivery?

**19:16 · Alex**

Yes please. Could you text me if it still hasn't arrived by then? I won't be on the website.

**Otto**

I’ll text you at 20:30 if the courier still hasn’t confirmed delivery.

### Monday by simulated SMS

**20:30 · Otto**

There’s still no delivery scan or new estimate. The last scan at 14:00 showed your parcel was out for delivery.

**20:31 · Alex**

I'm heading out at nine. Is it likely to arrive before then?

**Otto**

I can’t tell yet if the driver will make it before 21:00. I’ve asked Dispatch to check the timing with the depot.

**20:36 · Otto**

An update from Bromley depot — The van broke down. They expect the parcel back tonight and will allocate routes from 08:00 tomorrow.

**20:39 · Alex**

I'm only going to be home until midday tomorrow.

**Otto**

Got it, you’re available until 12:00 tomorrow. I’ve asked Dispatch to check that with the depot.

**20:40 · Alex**

When will I hear back?

**Otto**

Shall I check tomorrow at 08:30 and text you by 09:00, even if there’s no news?

**Alex**

Yes please

**Otto**

I’ll check tomorrow at 08:30 and text you by 09:00, even if there’s no news.

### Tuesday morning

**08:12 · Otto by simulated SMS**

Bromley depot expects your parcel between 10:00 and 11:00.

**10:24 · Courier on the case timeline**

Delivery confirmed by the driver.

## What changed behind the conversation

Otto initially chose the web. Alex’s reply changed the channel and kept the condition. Otto opened the first enquiry when Alex mentioned leaving at nine. An earlier run opened it at the time of the first text. Both choices were available throughout.

Robin’s evidence explained the delay while Logistics still showed the old scan. Otto opened a second request that evening. Its deadline was 08:30 the next morning, based on the depot’s next opportunity to answer. The separate customer promise was due at 09:00. Terri could see Robin’s report, the two dated availability records and the active promise. The second request had not escalated overnight.

Terri’s answer fulfilled the promise early. Advancing the clock through 08:30 and 09:00 produced no duplicate. Neither staff-only note appeared in Alex’s timeline. The case finished with two fulfilled promises, two attributed reports and no open request.

## What I’d keep an eye on

The first delay text still quotes an old scan. The next text is more useful because it addresses Alex’s decision about going out. Otto also tends to wait for a question about timing before offering a morning update. In a separate run, “I'm working from home until noon tomorrow. What happens next?” prompted him to save a concrete plan directly. The wording and timing of the next step still vary.

## Live checks

The two live evaluation scripts ran in the worker with the same model, using new in-memory cases. These are small behavioural checks. Repeated prompts measure consistency, and the counts include those repeats.

| Final checks | Outcome |
| --- | --- |
| [Short conversations](https://github.com/spenceclark/otterpost/blob/95c876b/evals/investigation_choices.py) | 5/5 passed. A takeover request, a guarantee question, a sign-off, an ambiguous yes and a depot enquiry. |
| [Conversation and timing](https://github.com/spenceclark/otterpost/blob/95c876b/evals/investigation_conversations.py) | 9/9 passed. Five identical conditional requests, an explicit 20:30 request, a message containing two times, missing availability on review and a different departure time. |
| Further repeats with no depot answer | 2/2 passed. Each case received one holding text at 08:25, with no duplicate by 08:30. |

For “Thanks, that's everything.” Otto replied “You’re welcome.” For an unprompted “Yes please!” he asked “What would you like me to check?” Neither created any work. When explicitly asked for a guarantee, he said “I can’t promise what time the driver will arrive. The courier’s aiming for 15:30.”

All five identical requests led to conditional SMS commitments. Each produced a text when still outstanding and silence in the early-delivery branch. In two of those five runs he also requested an estimate from Dispatch. That decision was left open.

The two-time message asked for a text by 08:30 and said the customer was available until noon. Otto saved both times separately. In the recovery case he retrieved the noon constraint from the previous evening’s message during the morning review. In both cases he kept the contact obligation open while waiting. The service escalated the enquiry and sent “I’m still waiting for an answer from Dispatch.”

## Iterations and verification

Early trials still produced long replies, missed a constraint during recovery and allowed a private timer to send a second holding message. The integrated transcript above predates the final timer fix and a change to distinguish “find out” from “heading out”. The live scripts and repeated no-answer cases ran after those changes. One repeat included an 08:28 private review that correctly retired after the service sent the holding text.

The backend suite passed 189 tests. Pyright and Ruff passed. The separate default evaluation run passed six tests and skipped 70 environment-dependent checks. The live checks above were invoked explicitly. The browser suite was not rerun in this round.

Across three isolated test projects, including the intermediate trials, the spend ledgers recorded 333 settled OpenRouter calls across 111 planner turns, totalling $0.03869. No outstanding reservations remained. Live SMS was disabled. All three stacks were shut down with their volumes retained.
