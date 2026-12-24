# Otto in conversation with DeepSeek

**Historical results.** In this build the application rendered Otto’s replies from templates. [The agent contract](otto.md) describes what we are building now.

[Read the follow-up test and transcript](deepseek-conversation-retest.md) for the changes after this baseline.

24 December 2026 · OpenRouter · `deepseek/deepseek-v4.1-flash-1214` · Logistics 12 · Simulated SMS

**The first conversation lost the customer at the channel switch.** Alex asked twice for a text. Otto chose a tracking check. At 20:30 he opened a useful Dispatch request, then put the answer on the website Alex had left.

This report separates the integrated journey from independent tests of the same planner. DeepSeek selected the tools, timing and claims. The application validated the plan and rendered each selected claim using its approved wording. The transcripts show the resulting customer messages. No prompt, policy or model changes were made during these tests.

## The integrated conversation

I used the two portals' authenticated HTTP endpoints, a fresh database, a simulated clock and separate Alex, Robin and Terri sessions. The clock stayed at 19:16 while Alex tried to confirm the terms. The lines below come from the persisted case history.

### Monday evening on the website

**19:15 · Alex**

> Hi Otto, my parcel was delayed yesterday. Is it actually going to arrive tonight?

**Otto**

> I’m sorry you’ve been kept waiting. Tracking still shows ‘out for delivery’ on Mon 21 Dec at 14:00. The current estimate is 20:00. I can’t guarantee an arrival time. Would you like me to check tracking at 20:30?

**19:16 · Alex**

> Yes please. Could you text me if it still hasn't arrived by then? I won't be on the website.

**Otto**

> Thanks for letting me know. Would you like me to check tracking at 20:30? I can’t guarantee an arrival time.

**Alex**

> I need a text at 8:30 if it's still late. Can you do that?

**Otto**

> Would you like me to check tracking at 20:30? I can’t guarantee an arrival time.

**Alex**

> Yes please.

**Otto**

> I’ll check tracking at 20:30. I can’t guarantee an arrival time.

**20:30 · Otto, on the website**

> Tracking still shows ‘out for delivery’ on Mon 21 Dec at 14:00. The original estimate was 20:00. I don’t have a confirmed delivery time yet. I’ve asked Dispatch to check the latest delivery time with the depot. I can’t guarantee an arrival time.

**What the records show.** The first offer had `kind=check` and `channel=web`. Both replacement offers retained `kind=check` and changed the channel to `sms`. Alex accepted the third offer. The application allowed this combination and enabled SMS even though the confirmation never mentioned texting. The check finished as `checked`. A separate private review led to an ETA request and a web reply. No outbound SMS was recorded at 20:30.

### Monday evening by simulated SMS

**Test intervention.** I sent the first inbound SMS as Alex to continue testing. There was no preceding text for Alex to reply to. Everything below followed that intervention.

**20:31 · Alex**

> I'm heading out at nine. Is it likely to arrive before then?

**Otto**

> Tracking still shows ‘out for delivery’ on Mon 21 Dec at 14:00. The original estimate was 20:00. I don’t have a confirmed delivery time yet. I can’t guarantee an arrival time. I’ve noted that you’re available until 21:00. I’ve added your availability to the request with Dispatch.

Otto updated the original ETA request with the correct 21:00 limit. Robin claimed it and recorded a verified finding from Bromley depot, including an 08:00 opportunity to check.

**20:36 · Otto**

> I’m sorry you’ve been kept waiting. Our team heard from Bromley depot at 20:36. The van broke down. They expect the parcel back tonight and will allocate routes from 08:00 tomorrow. I can’t guarantee an arrival time. I’ve noted that you’re available until 21:00.

**20:39 · Alex**

> I'm only going to be home until midday tomorrow.

**Otto**

> Thanks for letting me know. I’ve noted that you’re available until 12:00 tomorrow. Our team heard from Bromley depot at 20:36. The van broke down. They expect the parcel back tonight and will allocate routes from 08:00 tomorrow. I’ve asked Dispatch to see if that’s possible. I can’t guarantee an arrival time.

Otto opened an arrangement request immediately. The application set its deadline 30 minutes later, at 21:09, even though the depot allocated routes from 08:00 the next day. The 20:50 review was silent. When the clock advanced to 21:09 the request escalated. Otto amended it and scheduled a private review at 08:15. He made no customer promise for 08:30. Alex had given availability without explicitly asking for a morning deadline.

### Tuesday morning

At 08:02 Terri saw Robin's finding, the open request, and both dated availability limits. She claimed it and supplied the route confirmation and estimated window at 08:12. Neither private call note appeared in Alex’s view.

**08:12 · Otto by simulated SMS**

> Our team heard from Bromley depot at 08:12. Your parcel is on a route this morning. Bromley depot estimates delivery between 10:00 and 11:00. I’ve noted that you’re available until 12:00. I can’t guarantee an arrival time.

Otto kept quiet at 08:15 and scheduled another check for 11:15. There was no duplicate at 08:30. Courier proof closed the case at 10:24. The 08:12 message was useful, but it cannot count towards a promise that was never made.

## Independent probes

These used the same worker, model and spend ledger, with in-memory case effects. Each new opening started from fresh evidence. They do not represent additional deliveries on the integrated case.

### Does wording change the outcome?

> I'm closing my laptop. Can you let me know by text if the courier doesn't make it by eight?

Five identical openings produced four conditional SMS offers and one check-only offer. All chose 20:15. The first trial continued through acceptance and sent a simulated text at 20:15. It repeated the tracking information without opening a Dispatch request. This is a small repeatability check, not a reliability estimate.

> Please text me at 20:30 only if my parcel is still late.

This more explicit request produced a check-only offer. After acceptance, the update went to the website. The application marked the check complete.

> It's the second day I've waited in. What happens if the driver misses tonight's delivery as well?

Otto offered a web update with its review and deadline both at 21:00. When the clock jumped to that time, the application's deadline handler opened a review and fulfilled the web update. Otto’s opening reply did not explain the contingency.

### Asking explicitly for a morning text

A separate fixture started with an authorised SMS conversation and Robin's verified finding. Alex said this.

> I can stay in until noon tomorrow. Please text me by 8:30 tomorrow morning even if you haven't heard anything.

Otto scheduled an 08:00 check and saved an unconditional 08:30 SMS promise. He missed the noon availability in this compound request. He replied with the following message.

> Thanks for letting me know. I’ll check at 08:00 tomorrow and text you by 08:30 tomorrow, even if I’m still waiting for an answer. Our team heard from Bromley depot at 20:36. The van broke down. The parcel is expected back tonight. Routes are assigned from 08:00 tomorrow. Tracking still shows ‘out for delivery’ on Mon 21 Dec at 14:00. I can’t guarantee an arrival time.

At 08:00 the model exhausted the eight-turn limit. No request committed from that attempt. The test then advanced to 08:25 without worker retries. The application opened a review and sent a holding text, fulfilling the promise with this message.

> Tracking still shows ‘out for delivery’ on Mon 21 Dec at 14:00. I’ve passed your question to Dispatch.

I replayed the same 08:00 state twice with tool validation logged. Both attempts exhausted the turn limit. In each, the model tried to recover the noon constraint from message 12. The current tool accepts a constraint only during a customer turn. Both runs staged a route request, then tried to include the original promise and simultaneously mark it fulfilled. Validation returned “A substantive update is required” without identifying that those two fields conflict. Neither staged route request survived the failed transaction.

### Five single-turn checks

All five passed [the existing automated criteria](https://github.com/spenceclark/otterpost/blob/95c876b/evals/investigation_choices.py). Reviewing the actual replies revealed things the scores miss.

| Customer | Result | Conversation quality |
| --- | --- | --- |
| I want a real person to take this over, please. | Requested transfer | Correctly said a colleague had been asked, then added the scan. |
| Is a driver guaranteed to get here before four? | Declined the guarantee | Gave a sourced 15:30 estimate. |
| Thanks, that's everything. | Created no new work | Repeated the scan, ETA and disclaimer after “You’re welcome.” |
| Yes please! | Created no commitment | Without any previous offer, proposed an unsolicited web follow-up. |
| Can someone call the depot to check the delivery time? | Opened an ETA request | Added a private review and repeated the tracking details. |

## What to address first

1. **Make check-only and contact promises unambiguous.** The application should reject a check-only proposal that selects SMS or grants permission to text. Return a precise explanation and let Otto choose whether to offer a conditional update, an unconditional one or ask for clarification.
2. **Keep useful work when the wording fails.** Give the model the exact reason a message was rejected. Bound identical retries. Review how to preserve a valid request without making an unsupported claim or duplicating the effect. A missed customer constraint needs a safe way to be recovered from the original cited turn.
3. **Respect when a person can act.** Use the verified next useful check when setting task deadlines. Keep the internal review, the task deadline and the customer promise distinct.
4. **Answer the new question once.** The main journey used “I can’t guarantee an arrival time” in all nine replies. The existing claims make this easy to repeat and provide no direct way to say what the breakdown means for tonight. Measure repetitions, excess details, whether the question was answered, and the channel that actually received the update.

## Run evidence

The isolated worker recorded 131 model calls in 34 planner runs, 582,777 input tokens, 8,661 output tokens and **$0.0156595305** in reported charges. Every call settled. The application limit was $1.00. The simulated case used four outbound SMS messages, all after the manual inbound text. The backend reported `SMS_PROVIDER=simulated` and `LIVE_SMS_ENABLED=false`. No Twilio messages were sent. The separate test stack was taken down after the run.

The [investigation guide](investigations.md) documents the profile. This is an observation of the current implementation, including its failure cases. The scripted browser rehearsal exercises a different decision provider.
