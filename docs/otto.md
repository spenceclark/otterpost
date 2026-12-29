# Otto · agent contract

**This page decides what Otto is and how he is built and judged. Where any other document, test, eval or existing code disagrees with it, this page wins.** [The Logistics contract](contract.md) covers the supplier's side.

[Where the code stands](#where-the-code-stands) says what has been built and what is still weak.

## What Otto is

Otto is a support agent for a delivery company. A customer can bring him any problem with a parcel, in their own words, over several turns and days. He works out what they need, uses his tools to find out or get something done, and tells them where things stand. When he can't solve it, he brings in a person and passes on what he has learned.

He does the job a good dispatcher would do, with a dispatcher's judgement.

## How a turn works

1. Something wakes him: a message, a scan, a time he chose, an answer from a colleague.
2. One model gets the goal, the conversation so far, the current facts, his open promises and his tools.
3. It calls whichever tools it wants, in any order, sees each result and carries on until it is satisfied.
4. **The same model, in the same context, writes the reply** or decides to stay quiet.
5. The application commits the effects and the message together, along with what woke him and any text to send. See [the inbox and the outbox](runbook.md#inbox-and-outbox).

The [overnight review](otterpost-memory.md#the-overnight-review) isn't part of Otto. It is one model call with its own prompt and a form to fill in, and it has no tools.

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
- **Promises.** A follow-up has a future time and a usable channel, and is saved in the same transaction as the reply from that turn. At most three are open at once. The application tracks the deadline without the model. A promise that is due has to be kept, moved or cancelled before the turn ends, and the customer has to be told when one is dropped. A message on the website keeps one at once. A real text keeps it when the delivery receipt arrives, and it counts as late only if the text was written late. If the text fails or is stopped, the promise is open again with the same deadline, even if that makes four.
- **Real texts.** Only the one allow-listed phone, and only after this customer agreed to texts on that phone. Consent, STOP and the daily limit are read again just before sending. Each text is sent once at most, even when the outcome is unknown. He is told when one doesn't arrive, and when one he promised is stopped. If a promised text has no receipt by the deadline, or its outcome is unknown, Dispatch is shown that it may not have arrived until a receipt settles it or they write to the customer. After two failures in a row he has to use the website until the phone is heard from.
- **Requests to Dispatch.** When the answer can't be known yet, Otto can say from when, at most 14 days ahead. Dispatch's deadline runs from then, and the application still wakes him if it passes. Adding something urgent without a time, asking for a person, or anything on the request that isn't from him, brings it back to now. If he had facts about the depot when he chose the time, Dispatch is asked at once whether it has to wait. They can bring it back to now. He is told that they did and when, never that a fact is wrong, and he can't put that request off again. His own wait stands until somebody says otherwise.
- **What he knows about a customer.** It is read and saved only for the customer whose case this is. He cites a message of theirs on this parcel to save or delete something. Once the customer or Dispatch has removed an item, or he has deleted it for them, nothing more can be saved from the message it came from. He isn't told when Dispatch removes one. Each is at most 300 characters, and at most 20 are kept at once. It never counts as agreement to anything.
- **What he knows about a depot.** A fact reaches him only after a person approves it, only on parcels that depot handles, and never past the date it has to be checked again. Withdrawing it takes it out of his next turn. A decision on a version that has since changed is refused. While an answer that disagrees with a fact is undecided, he is told so and when it was given, never its words. If Dispatch calls off a wait he chose after being told a fact, he is told that beside the fact, on that case, until the fact is confirmed again, and never that the fact is wrong. He can't write, approve or change one.
- **What the overnight review can do.** It drafts facts from Dispatch's answers and notes which facts an answer supports or contradicts. When an answer leaves open whether something is always so, the draft carries a question for whoever decides. It can't approve, replace or withdraw one. Two things it finds reach Otto before a person decides: that an answer disagrees with a fact, and the later date when an answer agrees with one. When to check a fact again is always set by a person. It is given only active answers, the depot, who said it, when, and that depot's record. Private notes, Otto's words, customers' names and answers marked **Just this case** stay out. A draft has to rest on answers it was given, all about one depot, and is refused if it names a customer or parcel. Each answer is read once.
- **Bookings and money.** A booking needs an eligible slot and a courier receipt. Anything chargeable needs staff approval. One redelivery step is sent at a time, and none while Logistics can't be reached.
- **Integrity.** Version checks, idempotency, replay under lock, and limits on time, calls and spend. A reply isn't sent from a step in which another action was refused, because it was written before he saw the refusal. Actions he takes together run one at a time, with the reply last. A reply that is only the name of a channel is a garbled call and isn't sent. Something new on the case restarts a turn in progress. So does losing or regaining Logistics, Dispatch calling off a wait, or a change to what is known about the customer or the depot.
- **Privacy.** Staff-only notes and other customers' data never reach the model.

A new guardrail needs an effect it protects. Add it to this list in the same change.

## Otto's words

Otto writes every message he sends, and it is delivered as written. Templates, phrase lists, sentence assembly, keyword or pattern matching on customer text, and required topics are all rails.

Keep him honest through what he can see and do:

- He is an AI and says so. The prompt tells him, because without it he told angry customers he was a person.
- Tools return facts with their source and time, so he can say how sure he is.
- A reply can be as long as he likes. Texts, their fallbacks and headings have limits, stated in words in the tool description. Given as a schema `maxLength`, some model providers stop him mid-sentence when he reaches it.
- A promise exists because he called the tool. The customer sees the saved terms beside the message, and can change or cancel them.
- When Logistics can't be reached, he is told since when, that the tracking is the last he read, and what can't be done until it's back. What he says about it is up to him. See [when Logistics is out of reach](runbook.md#when-logistics-is-out-of-reach).
- When he has asked Dispatch for something, the customer's page shows how far the request has got. He is told what it says.
- With each reply he first records, for Dispatch, what has happened so far and what hasn't. Nothing checks or rejects what he writes there. A message he decides against already needs a reason in the same way.
- Evals [measure](#judging-otto) false claims and unkept promises. A second model does not approve or reject live replies.

If Otto fails to produce a turn, retry, then put the conversation in front of Dispatch. A notice sent by the system is labelled as the system's and never signed as Otto. For a deadline that arrives while the model is down, he can leave a note in advance when he makes the promise.

## Otto's instructions

They come in four layers. Put each thing in the lowest one that works.

| Layer | What it holds | When he sees it |
| --- | --- | --- |
| [Prompt](../backend/otterpost/agent/otto.py) | Who he is, his goal, his tone, how to treat untrusted text | Always |
| [Event skills](../backend/otterpost/agent/skills/) | How to do the part of the job this kind of event brings, such as sharing a colleague's answer or taking a conversation back | The application adds them when that kind of event wakes him |
| [Optional skills](../backend/otterpost/agent/skills/) | Craft he may want help with, such as wording a request to Dispatch | He sees one line on each and opens the ones he wants |
| [Service guide](../backend/otterpost/agent/guide.md) | Facts and policy | He looks a topic up |

A skill teaches a part of the job the way you'd teach a new dispatcher, and it has to make sense for any parcel and any customer. It never says what to do about a type of problem, gives wording to use or lists steps to follow in order.

**Only the kind of event chooses an event skill:** a message, a scan, an answer, a promise falling due, a handback. Choosing by what the customer wrote, the topic or the parcel's status is a rail. So is a skill for a type of problem, such as damage or a missed delivery. The first version had those, and they turned into scripts.

What is known about a customer or a depot is data in the case, like a colleague's answer. It isn't a fifth layer of instructions, and it never says what he should do.

A skill gives him no authority, and nothing checks that he followed it. Guardrails stay in code. The four layers use Deep Agents' own skills support. He can open the skill files and no others.

## What he can do

Give him a few general tools, with free text wherever the content is open-ended. Tool descriptions say what a tool does and what comes back. They leave when to use it to Otto.

| Capability | What it must allow |
| --- | --- |
| Read the case | Tracking, scans, estimate, history, promises and how past ones ended, requests, findings, what is known about the customer from any of their parcels, what Dispatch has approved about the depot, and how fresh each one is |
| Look things up | A short service guide covering what OtterPost can and can't do: safe places, neighbours, address changes, damage, missing parcels, refunds |
| Stop texts | Record that the customer no longer wants them, in whatever words they used |
| Remember | Anything the customer said that matters later, in Otto's words, linked to the message. Availability is one example. He chooses whether it stays with this parcel or comes with all of that customer's parcels. |
| Forget | Delete something known about the customer when they ask |
| Ask a colleague | **Otto's own description** of what is wrong and what he needs, with urgency and, when it depends on something still to happen, the earliest it could be known. Dispatch reads it as he wrote it. He can add to it. |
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
4. Add the customer's exact messages and what was wrong to [troublesome.json](../evals/troublesome.json), then [run it in LangSmith](runbook.md#langsmith) before and after the fix.
5. Rerun the whole set, including cases from unrelated topics. Report what got worse.
6. If the failures are spread across topics, try a stronger model or turn reasoning on before adding instructions.

Otto's system prompt covers who he is, his goal, his tone and how to treat untrusted text. It fits on one screen, around 300 words. If it needs to grow, something belongs in a tool, [a skill](#ottos-instructions) or the service guide.

## Before calling a change done

- [ ] One model call sequence both does the work and writes the reply, with the conversation in view.
- [ ] Every rejection Otto can receive maps to a guardrail listed above.
- [ ] No prompt, skill, tool description, tool result, service guide entry or code branch tells Otto what to do in a situation from the story or an eval, with or without names. The service guide holds facts and policy that a customer could be shown.
- [ ] You ran [the live evals](../evals/live.py), which are mostly off-script, and read the transcripts yourself. Include them in your report, along with the bad ones.
- [ ] The integration tests pass on frozen Logistics 12 and on 12.1.

## Where the code stands

Rebuilt on 24 December 2026. The pilot, the investigation pipeline and the tests that held their rails in place are gone. They are in Git at `95c876b`.

| Part | Where |
| --- | --- |
| Prompt, loop and limits | [agent/otto.py](../backend/otterpost/agent/otto.py) |
| Skills | [agent/skills/](../backend/otterpost/agent/skills/) |
| Service guide | [agent/guide.md](../backend/otterpost/agent/guide.md) |
| Tools and guardrails | [domain/case.py](../backend/otterpost/domain/case.py) |
| What wakes him, deadlines, what staff and customers can press | [domain/events.py](../backend/otterpost/domain/events.py) |
| Storage, turns, retries and Logistics | [api/cases.py](../backend/otterpost/api/cases.py) |
| What is known about a customer | [api/memory.py](../backend/otterpost/api/memory.py) |
| Facts about a depot: what people can do with them, and storage | [domain/knowledge.py](../backend/otterpost/domain/knowledge.py), [api/knowledge.py](../backend/otterpost/api/knowledge.py) |
| The overnight review: its prompt, rules and runs | [agent/review.py](../backend/otterpost/agent/review.py), [domain/review.py](../backend/otterpost/domain/review.py), [api/review.py](../backend/otterpost/api/review.py) |
| Inbox and outbox | [api/queues.py](../backend/otterpost/api/queues.py) |
| Real texts, receipts, replies and STOP | [api/texts.py](../backend/otterpost/api/texts.py), [adapters/twilio.py](../backend/otterpost/adapters/twilio.py) |
| Live conversations and their graders | [evals/scenarios.py](../evals/scenarios.py), [evals/live.py](../evals/live.py) |
| Conversations where what he was told may be wrong | [evals/doubt.py](../evals/doubt.py), [evals/doubt_scenarios.py](../evals/doubt_scenarios.py) |
| What the review drafts from an answer | [evals/nights.py](../evals/nights.py) |
| The article stories through the running app | [evals/stories.py](../evals/stories.py) |
| Conversations he got wrong, and LangSmith experiments | [evals/troublesome.json](../evals/troublesome.json), [evals/experiment.py](../evals/experiment.py) |

**In [live conversations](evaluation/otto-2026-12-24/README.md) he fully helped most customers and never broke a release gate. His weak point is accuracy:** about a third of the conversations in [the latest runs](evaluation/otto-2026-12-24/late.md#still-wrong) contain a sentence that could mislead. The most common say something has been done when it has only been asked for, or promise what someone else will find out. [Clearer wording didn't fix that](evaluation/otto-2026-12-24/asked.md). The optional skills haven't yet shown a benefit of their own. Follow [When Otto gets one wrong](#when-otto-gets-one-wrong).

[What he knows about a customer](evaluation/otto-2026-12-26/customer-memory.md) now follows them to their next parcel. They stopped having to repeat themselves, but he sometimes uses it where it doesn't belong.

[Facts about a depot](evaluation/otto-2026-12-26/business-facts.md) reach him once a dispatcher approves them. Dispatchers stopped having to explain a depot again. But he treats an approved fact as settled, so one that has gone out of date makes him worse than knowing nothing until somebody withdraws it.

[The overnight review](evaluation/otto-2026-12-26/overnight-review.md) now drafts those facts from Dispatch's answers, so nobody has to write one. It also flags a fact that a newer answer contradicts, but only after someone has given that answer.

[The final comparison](evaluation/otto-2026-12-26/memory-final.md) ran all of this on 16 conversations nobody had tried before. Customers and dispatchers mostly stopped repeating themselves. He used something from earlier where it didn't belong in up to a tenth of them, and an out-of-date fact misled him every time.

[Five changes](evaluation/otto-2026-12-26/doubt.md) followed. Dispatch is asked whether a request he put off has to wait, he is told when an answer disagrees with a fact, an answer that agrees updates a fact's date, and the review asks when it can't tell whether something is always so. [Compared live](evaluation/otto-2026-12-27/doubt.md), asking Dispatch about the wait helps when a fact is out of date. Telling him about a disagreement stops him giving a wrong fact as settled, but he passes the doubt on to customers. Telling him that Dispatch had withdrawn something made him bring it up whenever a customer asked what was saved, so that one was taken out.

[He is now told when Dispatch says a request needn't wait](evaluation/otto-2026-12-27/called-off.md). On its own that didn't help: with the approved fact still in front of him, he usually repeated the out-of-date rule until the answer came. [Saying it beside the fact too](evaluation/otto-2026-12-27/beside.md) made him give a wrong rule as settled less often. It also makes him doubt some rules that are right, until Dispatch answers.

A promised text now keeps its promise [when the delivery receipt arrives](evaluation/otto-2026-12-29/promise-receipts.md). If it fails, he is told what the customer is still owed and by when.

When Logistics is out of reach he [says so and still keeps his promises](evaluation/otto-2026-12-26/logistics-down.md).

A limit outside Otto:

- **After a delivery scan** Logistics refuses customer messages, so the application holds the conversation. Reopening a dispute stays with staff.

## Decisions

Work to these until Spencer changes them.

1. **Live replies are not gated by a second model.** Effects are gated in code, words are measured by evals. The cost is an occasional inaccurate sentence. The customer sees the terms of anything saved and can cancel.
2. **There is one Otto.** Spencer retired the pilot on 24 December 2026.
3. **DeepSeek runs with low reasoning.** On the same build it took fully helped customers from 10 of 22 to 19 of 22.
4. **The service guide is settled policy.** Spencer approved it on 24 December 2026, including the ten-day hold, seven days to report damage, one to two working days for a review and five working days for a complaint. He added phone calls the same day: Dispatch can call a customer when the conversation hasn't sorted things out, and it isn't a shortcut past Otto. He also approved a line on medicine: a pharmacist, GP or NHS 111 can advise on an emergency supply. And he approved [four additions on redeliveries and unanswered doors](evaluation/otto-2026-12-24/late.md#approved-by-spencer), and that a damage report or delivery review counts only once Dispatch confirms it. Changing a policy in it needs Spencer.
5. **The application sends every text.** As part of the switch-over, SMS sending was turned off in Logistics and OtterPost took it over. The application holds the Twilio credentials, and Otto's worker never does. Setup is in [SMS](sms.md).
6. **Sonnet 5.6 grades, called directly at Anthropic. DeepSeek V4.1 Flash is Otto, through OpenRouter.** Cheaper graders [missed a third or more of the clear errors](evaluation/otto-2026-12-24/models.md).
