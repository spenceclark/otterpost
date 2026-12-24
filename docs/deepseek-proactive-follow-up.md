# Can Alex close the laptop and leave the rest to Otto?

**Historical results.** In this build the application rendered Otto’s replies from templates. [The agent contract](otto.md) describes what we are building now.

24 December 2026 · OpenRouter · `deepseek/deepseek-v4.1-flash-1214` · Logistics 12 · Simulated SMS

**Alex didn’t have to chase Otto.** In the final two-day run, he told Otto when he would be home. Otto chose an 08:00 review and a 09:00 SMS deadline in the same reply. Terri’s estimate reached Alex at 08:12. The old 14:00 scan stayed in the case record and never appeared in this customer conversation.

## Final customer transcript

These are the messages from the authenticated HTTP journey with separate Alex, Robin and Terri sessions. The depot, clock, courier and SMS were simulated. The model was live.

| London time | Speaker | Website |
| --- | --- | --- |
| 19:15 | Alex | Hi Otto, my parcel was delayed yesterday. Is it actually going to arrive tonight? |
| 19:15 | Otto | The courier’s aiming for 20:00. Shall I post an update here at 20:30 if the courier still hasn’t confirmed delivery? |
| 19:16 | Alex | Yes please. Could you text me if it still hasn't arrived by then? I won't be on the website. |
| 19:16 | Otto | I’ll text you at 20:30 if the courier still hasn’t confirmed delivery. |

| London time | Speaker | Simulated SMS |
| --- | --- | --- |
| Mon 20:30 | Otto | There’s still no delivery scan or new estimate. |
| Mon 20:31 | Alex | I'm heading out at nine. Is it likely to arrive before then? |
| Mon 20:31 | Otto | I can’t tell yet if the driver will make it before 21:00. I’ve asked Dispatch to check the timing with the depot. |
| Mon 20:36 | Otto | An update from Bromley depot — The van broke down. They expect the parcel back tonight and will allocate routes from 08:00 tomorrow. I’m sorry you’ve been kept waiting. |
| Mon 20:39 | Alex | I'm only going to be home until midday tomorrow. |
| Mon 20:39 | Otto | Got it, you’re available until 12:00 tomorrow. I’ll check tomorrow at 08:00 and text you by 09:00, even if there’s no news. |
| Tue 08:12 | Otto | Bromley depot expects your parcel between 10:00 and 11:00. |

Otto opened the first Dispatch request when Alex asked about leaving at nine. He waited until the depot could advise on the route to raise the second enquiry. At 08:00 Terri could see Robin’s finding, both dated availability records and the 09:00 deadline. Her answer retired Otto’s private 08:30 reminder. The clock passed both 08:30 and 09:00 without a duplicate. The courier confirmed delivery at 10:24. Both promises were fulfilled and the case closed with no open task.

## How we evaluated the conversation

In the [previous run](deepseek-conversation-retest.md), Alex needed to ask “When will I hear back?” We removed that question. The new test stops at Otto’s first reply to Alex’s availability. It checks the actual SMS receipt and the work saved alongside it. A polite acknowledgement, a pending offer, a private reminder or an internal task alone fails the check.

Otto chooses when to start investigating, when to contact Alex and whether to request help now or at review. The model sees the evidence and available actions. The application can reject an unworkable deadline or an incomplete response and let Otto revise it. The evaluator checks the result after replay. No expected tool sequence goes into the model request.

For proactive updates in an authorised text conversation, the depot’s next useful check sets the earliest review. The usual Dispatch response target is guidance. The deadline must leave time for investigation and come before the customer leaves. If the customer asks for a specific time, their request takes precedence. With no usable window, Otto can ask for clarification. These checks do not authorise an SMS channel or override an opt-out.

The chat tools keep old out-for-delivery scans out of routine messages. They retain the underlying evidence for decisions, staff and direct tracking questions. A fresh scan, a failed attempt, unclear evidence or delivery confirmation can still be relevant.

## What the tests caught

- In the first run a depot opened at 10:15 and the customer was home until 14:00. Otto chose 14:00 for the update. The new evaluation failed because that left the customer no time to act. The application now rejects that choice for a proactive deadline.
- A later trial avoided the old scan in the delay text but quoted it on the website in place of an estimate. The first-turn test now checks that a question about arrival gets the current estimate. A separate test asks for the last scan explicitly.
- One acknowledgement mentioned the same departure time twice. When Otto chooses both an answer about timing and an acknowledgement, the renderer now states the time once.

## Live evaluation results

| Final suite | Passed | Outcome |
| --- | --- | --- |
| [Short conversations](https://github.com/spenceclark/otterpost/blob/95c876b/evals/investigation_choices.py) | 6/6 | Arrival estimate, human takeover, guarantee, sign-off, ambiguous acceptance and a depot ETA request |
| [Conversation and timing](https://github.com/spenceclark/otterpost/blob/95c876b/evals/investigation_conversations.py) | 14/14 | Six conditional checks including early delivery, two no-answer cases, five proactive responses and one direct scan question |

For the three identical noon messages, the contact deadlines were 09:30, 09:30 and 09:00. For an 11:00 departure, Otto chose 09:00. For a depot opening at 10:15 and a 14:00 departure, he chose an 11:00 update. All five cases saved the commitment on the first reply. The six conditional texts omitted the old scan. When specifically asked for the last scan, Otto gave its actual time of 14:00. Each silent-depot case produced one holding message at 08:25.

A short-conversation trial exposed a weakness in the original grader. A generic request to verify tracking counted as a request to ask the depot for a delivery estimate. The grader now checks the type of work created. The rerun selected an ETA enquiry. This variation is still worth monitoring.

The scores include repeated inputs. They are small samples, and the choice of timing and actions can vary. The [run instructions](investigations.md) separate paid live model checks from the ordinary test suite. The backend passed 198 tests. The default evaluation suite passed six checks and skipped 70 environment-dependent checks. Ruff and Pyright passed. The integrated test used the portal APIs. The browser suite was not run this round.

The three isolated projects recorded 314 settled OpenRouter calls across 111 planner turns, including intermediate trials, for $0.03491. All three stacks were stopped with their database volumes retained. Live SMS remained disabled.
