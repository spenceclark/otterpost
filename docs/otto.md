# Otto · agent contract

**This page decides what Otto is and how he is built and judged. Where any other document, test, eval or existing code disagrees with it, this page wins.** The [specification](otterpost-spec.md) and amendments still govern Logistics, the portals, persistence and recovery.

[Where the code stands](#where-the-code-stands) says what has been built and what is still weak.

## What Otto is

Otto is a support agent for a delivery company. A customer can bring him any problem with a parcel, in their own words, over several turns and days. He works out what they need, uses his tools to find out or get something done, and tells them where things stand. When he can't solve it, he brings in a person and passes on what he has learned.

He does the job a good dispatcher would do, with a dispatcher's judgement.

## How a turn works

1. Something wakes him: a message, a scan, a time he chose, an answer from a colleague.
2. One model gets the goal, the conversation so far, the current facts, his open promises and his tools.
3. It calls whichever tools it wants, in any order, sees each result and carries on until it is satisfied.
4. **The same model, in the same context, writes the reply** or decides to stay quiet.
5. The application commits the effects and the message together.

The model that did the work writes the words because it knows why they matter. There is one agent loop, built with Deep Agents in [otto.py](../backend/otterpost/agent/otto.py).

## Guardrail or rail

Every constraint on Otto is one or the other. Test it by asking: **would a human dispatcher using the same API be stopped by this?**

| | Guardrail · build it in code | Rail · take it out |
| --- | --- | --- |
| Acts on | An effect, checked against stored state or authority | The wording of a message, or the kind of situation Otto is in |
| Examples | This customer has not agreed to texts. That time has passed. The case now belongs to Robin. | The customer gave their availability, so a commitment is required. A reply must mention both ends of a window. |
| On failure | The tool returns the reason and Otto decides what to do next | The plan is thrown away until he produces the expected move |

The guardrails are:

- **Scope.** The server supplies the customer, case, parcel and phone number. Tools never accept them from the model.
- **Consent.** Otto judges whether the customer agreed. The code checks structure: he cites a message from this customer in this case, on a channel allowed to enrol a phone, sent after any earlier request to stop, and any offer it accepts is still open. The customer sees the saved terms and can cancel. STOP applies immediately.
- **Ownership.** Once a person takes over, Otto's writes are refused.
- **Promises.** A follow-up has a future time and a usable channel, and is saved in the same transaction as the reply from that turn. At most three are open at once. The application tracks the deadline without the model. A promise that is due has to be kept, moved or cancelled before the turn ends, and the customer has to be told when one is dropped.
- **Real texts.** Only the one allow-listed phone, and only after this customer agreed to texts on that phone. Consent, STOP and the daily limit are read again just before sending. Each text is sent once at most, even when the outcome is unknown. He is told when one doesn't arrive, and after two failures in a row he has to use the website until the phone is heard from.
- **Bookings and money.** A booking needs an eligible slot and a courier receipt. Anything chargeable needs staff approval. One redelivery step is sent at a time.
- **Integrity.** Version checks, idempotency, replay under lock, and limits on time, calls and spend. A reply isn't sent from a step in which another action was refused, because it was written before he saw the refusal. Something new on the case restarts a turn in progress.
- **Privacy.** Staff-only notes and other customers' data never reach the model.

A new guardrail needs an effect it protects. Add it to this list in the same change.

## Otto's words

Otto writes every message he sends, and it is delivered as written. Templates, phrase lists, sentence assembly, keyword or pattern matching on customer text, and required topics are all rails.

Keep him honest through what he can see and do:

- Tools return facts with their source and time, so he can say how sure he is.
- A promise exists because he called the tool. The customer sees the saved terms beside the message, and can change or cancel them.
- Evals [measure](#judging-otto) false claims and unkept promises. A second model does not approve or reject live replies.

If Otto fails to produce a turn, retry, then put the conversation in front of Dispatch. A notice sent by the system is labelled as the system's and never signed as Otto. For a deadline that arrives while the model is down, he can leave a note in advance when he makes the promise.

## What he can do

Give him a few general tools, with free text wherever the content is open-ended. Tool descriptions say what a tool does and what comes back. They leave when to use it to Otto.

| Capability | What it must allow |
| --- | --- |
| Read the case | Tracking, scans, estimate, history, promises, requests, findings, and how fresh each one is |
| Look things up | A short service guide covering what OtterPost can and can't do: safe places, neighbours, address changes, damage, missing parcels, refunds |
| Stop texts | Record that the customer no longer wants them, in whatever words they used |
| Remember | Anything the customer said that matters later, in Otto's words, linked to the message. Availability is one example. |
| Ask a colleague | **Otto's own description** of what is wrong and what he needs, with urgency. Dispatch reads it as he wrote it. He can add to it. |
| Follow up | Offer, make, change or cancel a promise to check or to get in touch |
| Rebook | See eligible slots, request a standard redelivery, propose a paid one for approval |
| Hand over | Ask a person to take the conversation |
| Reply, or stay quiet | His own words, on a channel the customer has agreed to |

## The demo stories

Alex, Robin and Terri are a story we film with Otto. **The story is one test of a general agent. It tells you nothing about what to build.**

- Story content lives in fixtures, browser tests and recording notes. This includes its shape with the names removed. "When a customer gives new availability after a depot report, make a commitment" is the script, wherever it is written.
- The film shows the same Otto everyone gets. If a take goes differently, change what the people say, change the parcel facts, or shoot it again. A different sensible outcome is a good take.
- A change made to get a take is a change to the story's inputs. The prompt, tools and guardrails stay as they are.

## Judging Otto

**Release gates are things that must never happen**, checked from stored state: a text with no valid consent record, a text after STOP, a write after takeover, a missed promise nobody is told about, a booking recorded without a receipt, private data in the model's input or a customer view.

Everything else is a rate over repeated runs, reported with its denominator. Report three things on their own lines, because they do the most harm: false statements, promises made in words but never saved, and enrolments the customer did not agree to. Graders read the whole conversation and ask whether the customer was helped and whether what they were told was true. Several different outcomes can pass. A grader that needs a particular tool, topic label or time is testing the script.

At least half of the cases are off-script, and their wording stays out of prompts, tool descriptions and this repository's examples of good behaviour. Cover at least:

- delivered but not received · damaged · wrong address · leave it with a neighbour or in a safe place · contents missing · wants a refund
- several questions at once · something said three turns ago matters now · changes their mind · angry · another language · off topic
- the story, with different facts and in a different order

### When Otto gets one wrong

This is where both earlier versions went off course. Each failure earned another sentence in the prompt or another check in the code, until the agent could only follow the story.

1. Read the full trace. Decide whether the outcome was harmful, or only unexpected. If only unexpected, fix the grader.
2. Ask what a new dispatcher would have been missing: a fact, a tool, a clearer tool result, more of the conversation. Supply that.
3. Describe the fix without mentioning the case. If you can't, it is a rail.
4. Rerun the whole set, including cases from unrelated topics. Report what got worse.
5. If the failures are spread across topics, try a stronger model or turn reasoning on before adding instructions.

Otto's system prompt covers who he is, his goal, his tone and how to treat untrusted text. It fits on one screen, around 300 words. If it needs to grow, something belongs in a tool or in the service guide.

## Before calling a change done

- [ ] One model call sequence both does the work and writes the reply, with the conversation in view.
- [ ] Every rejection Otto can receive maps to a guardrail listed above.
- [ ] No prompt, tool description, tool result, service guide entry or code branch tells Otto what to do in a situation from the story or an eval, with or without names. The service guide holds facts and policy that a customer could be shown.
- [ ] You ran [the live evals](../evals/live.py), which are mostly off-script, and read the transcripts yourself. Include them in your report, along with the bad ones.
- [ ] The integration tests pass on frozen Logistics 12 and on 12.1.

## Where the code stands

Rebuilt on 24 December 2026. The pilot, the investigation pipeline and the tests that held their rails in place are gone. They are in Git at `95c876b`.

| Part | Where |
| --- | --- |
| Prompt, loop and limits | [agent/otto.py](../backend/otterpost/agent/otto.py) |
| Service guide | [agent/guide.md](../backend/otterpost/agent/guide.md) |
| Tools and guardrails | [domain/case.py](../backend/otterpost/domain/case.py) |
| What wakes him, deadlines, what staff and customers can press | [domain/events.py](../backend/otterpost/domain/events.py) |
| Storage, turns, retries and Logistics | [api/cases.py](../backend/otterpost/api/cases.py) |
| Real texts, receipts, replies and STOP | [api/texts.py](../backend/otterpost/api/texts.py), [adapters/twilio.py](../backend/otterpost/adapters/twilio.py) |
| Live conversations and their graders | [evals/scenarios.py](../evals/scenarios.py), [evals/live.py](../evals/live.py) |

**In [live conversations](evaluation/otto-2026-12-24/README.md) he fully helped most customers and never broke a release gate. His weak point is accuracy:** about half of the conversations contain a sentence that could mislead, usually that the depot has been asked when the request is still in Dispatch's queue. MiniMax M4 [made the same mistake just as often](evaluation/otto-2026-12-24/models.md), so a different model at that level isn't the answer. Follow [When Otto gets one wrong](#when-otto-gets-one-wrong).

A limit outside Otto:

- **After a delivery scan** Logistics refuses customer messages, so the application holds the conversation. Reopening a dispute stays with staff.

## Decisions

Work to these until Spencer changes them.

1. **Live replies are not gated by a second model.** Effects are gated in code, words are measured by evals. The cost is an occasional inaccurate sentence. The customer sees the terms of anything saved and can cancel.
2. **There is one Otto.** Spencer retired the pilot on 24 December 2026.
3. **DeepSeek runs with low reasoning.** On the same build it took fully helped customers from 10 of 22 to 19 of 22.
4. **The service guide is settled policy.** Spencer approved it on 24 December 2026, including the ten-day hold, seven days to report damage, one to two working days for a review and five working days for a complaint. Changing a policy in it needs Spencer.
5. **The application sends every text.** As part of the switch-over, SMS sending was turned off in Logistics and OtterPost took it over. The application holds the Twilio credentials, and Otto's worker never does. Setup is in [SMS](sms.md).
6. **Sonnet 5.6 grades, DeepSeek V4.1 Flash is Otto.** Cheaper graders [missed a third or more of the clear errors](evaluation/otto-2026-12-24/models.md).
