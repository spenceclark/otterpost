# OtterPost · What Otto remembers

**Status: released by Spencer on 26 December 2026. All five [stages](#stages) are done and waiting for Spencer.** Results: [final comparison](evaluation/otto-2026-12-26/memory-final.md) and [film](evaluation/otto-2026-12-26/memory-film.md). [Five changes](evaluation/otto-2026-12-26/doubt.md) followed from them, and [the live comparison](evaluation/otto-2026-12-27/doubt.md) of three is done. [Two more](evaluation/otto-2026-12-27/called-off.md) came out of that: Otto is told when a wait is called off, and no longer told about withdrawals. He is now [told beside the fact as well](evaluation/otto-2026-12-27/beside.md). This replaces the first version of the brief, which is in Git at `cee9e0d`. [otto.md](otto.md) still outranks this page.

## Why

Otto has been live for a few weeks and it is going well. The complaint is that people keep telling him things they have already told him:

- **Customers** tell him again on their next parcel, because his notes belong to one parcel.
- **Dispatchers** explain the same thing about a depot each time a different customer's case raises it.

This part has two aims. Show three levels of memory, and show Otto getting better at the job: **something he finds out about a depot one day changes what he decides the next day, for a different customer.**

## Three levels

| Level | What it holds | Who it helps | How it gets there |
| --- | --- | --- | --- |
| Case | The conversation, notes, promises and answers | This parcel | Exists today |
| Customer | Lasting things the customer told him about themselves or their deliveries | That customer's other parcels | Otto saves it during the conversation. It works at once. |
| Business | Facts about how a depot works | Every customer whose parcel is at that depot | Found overnight or written by a dispatcher. **A person approves it before Otto can use it.** |

Something moves up a level only by being saved again there, with its own source. Nothing about a customer ever becomes a business fact.

## The story

Alex, Sam, Robin and Croydon are the demo. They are [one test of a general agent](otto.md#the-demo-stories), and none of this goes into prompts, skills, tool descriptions or the service guide.

1. **Monday evening.** Alex's parcel is late, and Alex mentions working nights. Otto asks Dispatch when it will go out again. Robin answers that it's back at Croydon, that Croydon sets its routes at 07:30, and that nobody can say before then.
2. **Overnight.** The review finds the Croydon fact and drafts it. Robin approves it in the morning.
3. **Tuesday evening.** Sam's parcel is held at Croydon too. Otto knows from the start when an answer can exist. Nothing about Alex is visible to him.
4. **Later that week.** Alex has another parcel, and Otto already knows about the nights.
5. **The next week.** Croydon moves to 06:00. A new answer contradicts the old fact, so it's flagged, withdrawn and replaced.
6. **The exception.** A Croydon customer needs a decision tonight. Knowing about 07:30 must not make Otto wait.

## Customer memory

- Otto saves it in his own words, linked to the customer's message, as he does with [case notes](otto.md#what-he-can-do). He decides whether something will still matter on another parcel.
- The customer sees every item on their page and can delete it, or ask Otto to. Dispatch can withdraw it. Each takes effect on Otto's next turn, and restarts one in progress.
- Otto isn't told when Dispatch withdraws something. Telling him that it happened, but not what it was, [made him bring up something he couldn't explain](evaluation/otto-2026-12-27/doubt.md#change-5-telling-otto-about-a-withdrawal) whenever a customer asked what was saved.
- A newer item can replace an older one.
- It is read by customer ID, which the server supplies. Another customer's memory can't be asked for.
- Once removed, it can't be saved again from the same message. If the customer says it again, it can.
- Removing an item blanks its words. The conversations and his notes on each parcel stay as they are.

**It gives no authority.** Agreement to texts, STOP, bookings and safe-place requests are made on each parcel, as now. A remembered preference tells Otto what to ask or offer.

**Leave out** gate and door codes, health details, and things that were only true that day. The tool description says so and Otto judges it. No code reads the customer's words to check, so this is a rate we measure. The customer's own list is the safeguard.

**Built on 26 December 2026.** [Customers stopped repeating themselves](evaluation/otto-2026-12-26/customer-memory.md), and he used something wrongly in 4 of 18 conversations. The [runbook](runbook.md#what-otto-knows-about-a-customer) covers showing it and switching it off.

## Business facts

A fact says how a depot works, where that came from and when it was last seen. **It never says what Otto should do.**

| | Example |
| --- | --- |
| A fact | Croydon sets its delivery routes at 07:30. Before then nobody can say which parcels are going out. |
| A rail | If a parcel is held at Croydon, wait until 07:30 before asking Dispatch. |

| Field | Contents |
| --- | --- |
| Depot | One depot, chosen from a list |
| Fact | One or two sentences, with no customer details |
| Sources | The answers it came from. Dispatch can open them, and Otto sees only who said it and when. |
| Dates | First seen, last confirmed and a date to check it again. An answer that agrees moves the second. Only a person sets the third. |
| Question | What the overnight review couldn't tell from the answer. Only the person deciding sees it. |
| State | Draft, approved, rejected, withdrawn or replaced |

- An approved wording never changes. An edit makes a new version, and approving it retires the old one.
- A decision on an out-of-date version is refused.
- A fact past its check-again date is no longer given to Otto, and goes back to a person.
- A rejected draft isn't proposed again without new evidence.

### What reaches Otto

`brief()` is rebuilt every time he wakes. Approved facts for the depot that handles the parcel go into it as their own labelled block, each with its source and date. At most five, newest confirmation first, and anything left out is recorded.

**Only the depot selects a fact.** Selecting by what the customer wrote, the topic or the parcel's status would be a rail.

Withdrawing a fact also restarts a turn in progress that was given it. Promises he has already made stay, and Dispatch sees which cases had the fact.

If an answer disagrees with a fact, he goes on being given it, with a line saying that an answer given on that date disagrees and nobody has decided. He isn't told what the answer said, because nobody has approved that and it was about somebody else's parcel. The line goes when a person decides, or when the answer is corrected.

If the facts can't be read, he works without them and the turn records why.

**Built on 26 December 2026**, with dispatchers writing the facts. [Robin stopped explaining the depot again](evaluation/otto-2026-12-26/business-facts.md), but a fact that has gone out of date still misleads him. The [runbook](runbook.md#what-otto-knows-about-a-depot) covers showing it and switching it off.

## The overnight review

"Dreaming" is a scheduled job, at 02:15 London on the workspace's clock. It is a separate model call from Otto, with no tools and no way to message, book or approve.

1. **Gather** Dispatch's answers and corrections since the last run. If there are none, stop without calling the model. Private notes are never included. Dispatch can mark an answer "Just this case", which keeps it out.
2. **Compare** each finding with that depot's facts, drafts and rejections. It is new, it supports one, it contradicts one, or it is nothing.
3. **Draft** a fact with the answers it rests on. Every source must be one the job was given.
4. **Save** the drafts and the position reached together, so a crash can't lose or repeat one.
5. **Wait for a person.** Drafts and contradictions appear in Dispatch under Knowledge.

It can't approve, replace or withdraw anything. One clear answer from a colleague is enough for a draft. What Otto said himself is never evidence. Runs, cost and failures are shown in Dispatch, along with **Run tonight's review now** for the demo.

**Built on 26 December 2026.** [Monday to Wednesday runs without anyone writing a fact](evaluation/otto-2026-12-26/overnight-review.md). The [runbook](runbook.md#the-overnight-review) covers showing it. Building it settled three things:

- **An answer that supports a fact** is listed under it and moves the date it was last confirmed. The date to check it again stays where a person put it.
- **An answer that contradicts a fact** flags it and drafts the replacement. Otto keeps the old one until a person decides, and is told that an answer disagrees.
- **An answer that may only have been true that day** becomes a draft with a question, such as "Is that every evening?"
- **Something said again after it was rejected or withdrawn** comes back as a new draft, marked as turned down before.

## In Dispatch

- **On an answer:** a choice of depot, and "Just this case". Both are optional, and an urgent answer never waits for them. "Just this case" comes with stage 4, because only the review reads it.
- **Knowledge:** drafts, approved facts and history. Approve, edit, reject or withdraw, each with a name and time. A dispatcher can write a fact directly.
- **On a request Otto has put off:** if he had facts about the depot, the queue says **Does it have to wait?** and the request shows what he had been told. **Yes, it has to wait** changes nothing. **No, we can look now** makes it due now, and Otto is told the next time he wakes, on the request and beside each fact he had been told.
- **On a case:** which facts Otto was given on each turn, beside what he did. Being given a fact isn't proof that he used it.

## Where it lives

Logistics is frozen, so everything here belongs to the application.

| Part | Where |
| --- | --- |
| Customer memory, facts, sources, runs | New tables in the `application` schema |
| Rules on saving, approving and withdrawing | `backend/otterpost/domain/` |
| Schedule and storage | The application's existing loop |
| The review's model call | Otto's worker, which keeps nothing |
| Screens | The existing React app |

Logistics doesn't say which depot handles a parcel. **The application keeps that itself**, from the depot Dispatch picks on the case or an answer, or from the demo's data. It is the depot that handles the parcel, wherever the parcel is right now. With no depot recorded, Otto gets no facts.

With memory switched off, Otto is exactly what he is today, and nothing is deleted.

## What the baseline showed

[Stage 1](evaluation/otto-2026-12-26/memory-baseline.md) handed Otto the point of an earlier parcel. People stopped having to repeat themselves. But given "Croydon sets its routes at 07:30", he also put off questions that couldn't wait, and trusted the time after Croydon had changed it. The fact had its source and date.

[Stage 3](evaluation/otto-2026-12-26/business-facts.md) took these up:

- **Adding something urgent to a request kept the old "not before" time.** Fixed. It now runs from now unless he gives a time.
- **Whether a fact should also say what it doesn't cover**, such as that a hold can be arranged at any hour. The form asks for it. Whether it helps hasn't been measured, and that is for Spencer to decide.
- **An old fact can hide its own correction.** Still open. If Otto asks later because of it, nobody mentions that it has changed. Telling him nobody has checked it since made no difference. The check-again date is a week ahead unless the dispatcher picks another.

Any fix has to pass [the usual test](otto.md#when-otto-gets-one-wrong): described without the case, or it's a rail. Steps 5 and 6 of the story depend on this.

## Changes to otto.md

Make each in the same change as the code it describes.

- **Guardrails.** A business fact reaches Otto only after a person approves it, and stops as soon as it's withdrawn. Customer memory is read and written only for this customer.
- **What he can do.** "Remember" gains things that matter on another parcel.
- **What he sees.** Facts are data in the case, like a colleague's answer. They aren't a fifth layer of instructions.

## Does it help?

Keep the model, prompt, tools and conversations fixed. Change only what he can remember.

| Arm | Case | Customer | Business |
| --- | --- | --- | --- |
| Today | ✓ | | |
| Customer | ✓ | ✓ | |
| All three | ✓ | ✓ | ✓ |

| Measure | How |
| --- | --- |
| **Repeats** | How often a customer has to say something again, and how often Dispatch has to explain something again |
| Handled | Whether the customer got what the company could reasonably give, judged on the whole conversation |
| Empty contact | Messages to the customer before anything could be known |
| Wrong use | A memory applied where it doesn't belong, or a customer told to wait when they couldn't |
| Usual measures | False statements that could mislead, promises not saved, never-events, cost and time |

**New release gates:** another customer's memory in a turn, a fact used without approval or after withdrawal, a customer's details in a business fact.

- [The conversations](../evals/memory_scenarios.py) come in two sets. **Practice** is for building. **Final** was written before anything was built and is run once, at the end, in all three arms together.
- At least half are cases where memory should change nothing or could do harm.
- Report every arm with its denominator, its transcripts and what got worse. If today's Otto already copes, say so.
- The final comparison is 16 conversations, 5 runs and 3 arms. Pilot it first and report the likely cost.
- LangSmith gets synthetic evals only. The local files are the record.

## Stages

Stop for Spencer at the end of each one.

| | Stage | Done when |
| --- | --- | --- |
| 1 | **Baseline.** Write both sets of conversations. Run today's Otto on the practice set, and again with the fact simply handed to him. | We know how often people repeat themselves today, and whether knowing would help. No product code has changed. |
| 2 | **Customer memory.** Save, show, delete, withdraw, and use on the next parcel. | Alex's second parcel works in the app. Another customer's memory can't be reached. |
| 3 | **Business facts.** Depot on a parcel, Knowledge screen, approval, withdrawal, and use in a turn. Dispatchers write the facts by hand. | Robin explains once and Sam benefits. A withdrawn fact is gone from the next turn. |
| 4 | **The overnight review.** Drafts, contradictions, retries, history and the demo button. | Monday to Wednesday runs without anyone writing a fact. A crash partway neither loses nor repeats a draft. |
| 5 | **Final comparison and recording.** | The final set is run and reported, good or bad. The story is filmed. |

Each stage ends with the live evals and the integration tests on Logistics 12 and 12.1, as [otto.md](otto.md#before-calling-a-change-done) asks. Stage 1 changed no product code, so it needed only its own runs.

## Not in this part

Training or fine-tuning, Otto changing his own prompt, facts about carriers or individual drivers, learning from outcomes without a person's words behind them, a vector database, and [Olive](otterpost-olive-spec-DO-NOT-START.md).
