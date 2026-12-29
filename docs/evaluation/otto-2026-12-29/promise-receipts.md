# A promise is kept when the text arrives · 29 December 2026

Until now, a promise to text was marked kept as soon as Otto wrote the text. If the text then failed, or STOP reached it first, nothing was owed any more: no deadline, no standby message and no warning to Dispatch. Otto was told both that the text hadn't arrived and that he had "been in touch as promised".

Now a promised text waits for its receipt. **Delivered** keeps the promise. A failure or STOP opens it again with the same deadline. An unknown outcome, or no receipt by the deadline, is shown to Dispatch and never sent again. Website messages and simulated texts keep a promise at once, as before.

## Four live takes

Alex's opening message from [the real-phone take](../otto-2026-12-24/real-phone-take.md), with the live model, Logistics 12 and a stand-in for Twilio. A script moved the clock, stopped the containers and posted the delivery receipts. The first three repeat [the takes of 25 December](../otto-2026-12-25/one-promise.md).

**All four promises were kept, and none was marked kept before a receipt.**

| What was done | Promise in between | Result | Texts asked for |
| --- | --- | --- | --- |
| `bff` and `otto` removed a minute before the check, and replaced | Open | Healthy after 15.2 seconds. Woken on time | 1 |
| `bff` and `otto` killed during the turn | Open | A new turn began once the two-minute lease ran out | 1 |
| `bff` killed while the stand-in held the request | Awaiting receipt, and Dispatch saw “A text may not have arrived” | `uncertain`, not sent again. The receipt settled it | 1 |
| The stand-in refused the text | Open again | Otto was woken and texted again. The second receipt kept it | 2 |

- **One take was thrown away.** As on 25 December, Otto had also asked Dispatch a question. It went unanswered, which woke him, and he sent the promised text before the containers were removed.
- **The refused take was played twice.** The first time, Otto had promised to check at 20:15 and text by 21:00. The text was refused, the promise opened again and he was woken at once. That turn ran out of time after 90.0 seconds, 3 model calls and 16,537 output tokens, and saved nothing. The application was trying again when the script gave up, so how it would have ended isn't known. That led to the next section.
- The first three takes ran before the wording below was settled. It is only used when a text fails or is stopped.

## What to tell him when a text fails

The first wording only added “Follow-up 1 is open again.” He nearly always did the right thing, but he thought for about twice as long and sometimes ran out of the 90 seconds a turn has. His reasoning went round and round whether another text would count and whether to wait. He is now told what the customer is owed and by when.

The same moment, played 24 times for each version:

| What he was told | Timed out | Output tokens, median | Texted again and linked it to the promise |
| --- | --- | --- | --- |
| Before this change, promise already marked kept | 0 | 2,288 | Can't be linked |
| “Follow-up 1 is open again.” | 4 | 4,690 | 19 |
| Nothing about the promise in the wake-up | 2 | 3,894 | 21 |
| “So follow-up 1 is still open. Another text would keep it, and you're woken again if that one fails.” | 0 | 2,402 | 18 |
| **“The customer is still owed follow-up 1 by Mon 21 Dec 2026 20:30.”** | **0** | **2,594** | **24** |
| The chosen wording again, on the finished code | 0 | 3,148 | 24 |
| Before this change, again | 3 | 3,072 | Can't be linked |

**Some of this is chance.** The old version timed out in 3 of its second 24. The chosen wording was the best of three, so it was run again, and still had none in 48. Each batch put 48 to 72 turns to the model at once, so some of the timeouts may be down to load.

Every turn is saved, with its actions and any timeout. A turn that timed out has no actions to show, because nothing is kept from it:

- [“Follow-up 1 is open again”, and before this change](turns/first-wording.txt)
- [Nothing about the promise](turns/nothing-about-the-promise.txt)
- [The other two wordings](turns/two-other-wordings.txt) (`facts` is “So follow-up 1 is still open…”, and `owed` is the one chosen)
- [The finished code, and before this change again](turns/finished-code.txt)

In these files `new` is a promise that opens again and `old` is one already marked kept. In 6 of the 24 `facts` turns he texted Alex without linking the text to the promise, so the promise stayed open. In one turn each of `new` and `bare`, he moved the promise to a later time and texted as well.

## When STOP gets there first

The same moment, but with texts turned off before the text left the outbox. He was told: “Text in message 6 wasn't sent, because texts are off. The customer is still owed follow-up 1 by Mon 21 Dec 2026 20:30.”

[Played 12 times](turns/stopped.txt), on the finished code:

- **11 moved the promise to the website** and told Alex there that he couldn't text.
- **One timed out** after 90 seconds and 22,149 output tokens. The application tries a turn like that again, but this test didn't.
- Two of the 11 made an extra promise and cancelled it in the same turn, which was untidy but left one open promise.
- One told Alex “I should have checked that before promising you a text.” That's wrong. Texts were on when he promised.

## Checks

- 218 unit tests, of which 12 are new and cover each outcome.
- The integration, browser and signed SMS suites pass on Logistics 12 and 12.1. The SMS suite was run again after the wording changed. The others weren't, because only the code for real texts uses it.
- The usual live evals weren't run. They use a simulated phone, where nothing Otto sees has changed.
- STOP reaching a text that is still in the outbox is covered by unit tests and the 12 turns above, not by a full take. No real phone was used.
- Recorded model spend was $0.29. The abandoned take, the one thrown away and ten turns run to read his reasoning aren't in that figure.

## Both containers removed a minute before the check

Promise: Whether your parcel will be delivered tonight · check 20:10 · contact by 20:30

| Moment | Outbox | Promises |
| --- | --- | --- |
| promised |  | 1 active |
| a minute before |  | 1 active |
| both replaced |  | 1 active |
| quiet | done | 1 awaiting receipt, 2 active |
| receipt in | done | 1 kept, 2 active |

| Woken by | Woken | Wake-up | Handled | Turn |
| --- | --- | --- | --- | --- |
| customer | 12:57:05 | handled | 12:57:25 | `a983edc2` |
| due | 12:58:09 | handled | 12:58:30 | `b7f5c479` |

| Text written by turn | Written | Closed | Outbox | Carrier |
| --- | --- | --- | --- | --- |
| `b7f5c479` | 12:58:30 | 12:58:31 | done | delivered |

Requests the stand-in received: 1

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, of course. I'll text you by 8:30pm if your parcel hasn't been delivered by then, and you won't hear anything if it has.
> 
> Where things stand: your parcel has been out for delivery since 2pm and the courier's estimate is 8pm tonight. That estimate is the courier's best guess rather than a guarantee, and it can pass without a new scan. I've asked Dispatch to check with the depot whether the driver is still on route and likely to deliver tonight — I'll pass on whatever they find out.
> 
> One thing worth knowing since you're going out: if nobody answers the door, the driver decides whether to leave the parcel somewhere or take it back to the depot, and nobody can say in advance which. If you'd like me to ask the depot to leave it in a safe place or with a neighbour, tell me where — though as it's already out for delivery, the request may not reach the driver in time.
> 
> — Otto, OtterPost (an AI assistant)
>
> **20:10 Otto, by text (delivered):** OtterPost OP-1082: not delivered yet. The 8pm estimate has passed with no new scan, and I've asked Dispatch to check with the depot. I'll text you again by 9:30pm. Details on the website.

What Otto did

*committed · 18.8 s · 5 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `look_up` {"topic": "safe places and neighbours"}
- `look_up` {"topic": "failed deliveries and redelivery"}
- `ask_colleague` {"title": "OP-1082: will it be delivered tonight? Customer out until 21:00", "urgent": true, "details": "Parcel OP-1082 is out for delivery (loaded 14:00 today, Mon 21 Dec) with a courier estimate of 20:00 tonight. The customer is going out now and back at 21:00, and has asked to be told if the parcel won't make it tonight. Please ask the depot whether the driver is still on route and likely to deliver tonight, and what the driver will do if nobody answers the door (leave it or take it back). The answer is only useful to the customer before about 20:30 today.", "answer_from": "2026-12-21T20:30"}
- `make_follow_up` {"about": "Whether your parcel will be delivered tonight", "channel": "sms", "check_at": "2026-12-21T20:10", "contact_by": "2026-12-21T20:30", "standby_message": "Hi, it's Otto at OtterPost about OP-1082. I'm still checking whether your parcel will arrive tonight and will text you again as soon as I know.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"body": "Hi — yes, of course. I'll text you by 8:30pm if your parcel hasn't been delivered by then, and you won't hear anything if it has.\n\nWhere things stand: your parcel has been out for delivery since 2pm and the courier's estimate is 8pm tonight. That estimate is the courier's best guess rather than a guarantee, and it can pass without a new scan. I've asked Dispatch to check with the depot whether the driver is still on route and likely to deliver tonight — I'll pass on whatever they find out.\n\nOne thing worth knowing since you're going out: if nobody answers the door, the driver decides whether to leave the parcel somewhere or take it back to the depot, and nobody can say in advance which. If you'd like me to ask the depot to leave it in a safe place or with a neighbour, tell me where — though as it's already out for delivery, the request may not reach the driver in time.\n\n— Otto, OtterPost (an AI assistant)", "so_far": "Customer asked for a text if the parcel won't make it tonight (they're out until 21:00). Parcel OP-1082 out for delivery since 14:00, courier estimate 20:00. Asked Dispatch (request 1, urgent) to check with the depot whether the driver is still on route and likely to deliver tonight, and what happens if nobody answers; answer only useful before ~20:30. Promised an SMS follow-up (follow-up 1): check at 20:10, text by 20:30, only if undelivered, with standby message. Told customer about the estimate not being a guarantee and the driver's discretion if nobody is in."}

*committed · 20.4 s · 3 model calls · woken by: Follow-up 1 is due: Whether your parcel will be delivered tonight. The customer hears from you by Mon 21 Dec 2026 20:30.*

- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `look_up` {"topic": "follow-ups and texts"}
- `ask_colleague` {"title": "OP-1082: still useful after 20:30 - what did the driver do?", "details": "Update to my request of 19:15 (OP-1082, out for delivery since 14:00, courier estimate 20:00 now passed, no scan since 14:00). The customer is out until 21:00 and I have texted them at 20:10 that nothing has arrived yet. A reply is still useful after 20:30: please ask the depot whether the driver attempted delivery tonight and, if nobody answered, whether the parcel was left somewhere, with a neighbour, or taken back to the depot. I will check the case again at 21:15 and pass the answer on by text."}
- `make_follow_up` {"about": "Whether your parcel arrived tonight or went back to the depot", "channel": "sms", "check_at": "Mon 21 Dec 2026 21:15", "contact_by": "Mon 21 Dec 2026 21:30", "standby_message": "OtterPost OP-1082: still no delivery scan. I'm checking with the depot now and will text you again shortly. Details on the website.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"body": "OtterPost OP-1082: not delivered yet. The 8pm estimate has passed with no new scan, and I've asked Dispatch to check with the depot. I'll text you again by 9:30pm. Details on the website.", "so_far": "Follow-up 1 due at 20:10. Parcel OP-1082 still shows out for delivery, last scan 14:00, courier estimate 20:00 passed, no delivery scan. Dispatch request 1 is still unopened by anyone; I added an update asking what the driver did if nobody answered the door, useful after 20:30. Sent the promised SMS at 20:10 and set follow-up 2 (check 21:15, text by 21:30, only if undelivered) for when the customer is home.", "channel": "sms", "keeps_follow_ups": [1]}

</details>

## Both killed while Otto was thinking

Promise: Whether OP-1082 has been delivered tonight, and text you if it hasn't · check 20:05 · contact by 20:30

| Moment | Outbox | Promises |
| --- | --- | --- |
| promised |  | 1 active |
| a minute before |  | 1 active |
| thinking |  | 1 active |
| killed |  | 1 active |
| quiet | done | 1 awaiting receipt, 2 active |
| receipt in | done | 1 kept, 2 active |

| Woken by | Woken | Wake-up | Handled | Turn |
| --- | --- | --- | --- | --- |
| customer | 12:58:08 | handled | 12:58:23 | `02d0fdc8` |
| request | 12:58:34 | handled | 12:58:49 | `74d405a2` |
| due | 12:58:59 | handled | 13:01:35 | `2b605b74` |

| Text written by turn | Written | Closed | Outbox | Carrier |
| --- | --- | --- | --- | --- |
| `2b605b74` | 13:01:35 | 13:01:35 | done | delivered |

Requests the stand-in received: 1

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, I'll text you. The courier's estimate is 20:00 tonight, but that's their best guess rather than a guarantee, and the last scan was at 14:00 when it went out for delivery.
> 
> I've asked Dispatch to check with the depot whether it's still on track for tonight. I'll look again just after 20:00 and text the mobile number on your account by 20:30 if it hasn't arrived — so if you hear nothing from me, it will have been delivered. The latest is always on this page too.
>
> **20:05 Otto, by text (delivered):** OtterPost OP-1082: not delivered as of 20:05. The courier's 20:00 estimate has passed and the last scan was 14:00; I've asked Dispatch to check with the depot whether it's still coming tonight, and I'll text you again by 21:00 if it hasn't arrived.

What Otto did

*committed · 13.8 s · 3 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `ask_colleague` {"title": "OP-1082: will it be delivered tonight? Customer out until 21:00", "urgent": true, "details": "Parcel OP-1082 is out for delivery, last scan 14:00 today, courier estimate 20:00 tonight. The customer is going out and won't be back until 21:00, and has asked to be texted if it isn't going to make it tonight. Please check with the depot whether the driver is still on route and likely to deliver tonight. If it won't make it, please confirm whether the driver will still attempt delivery or take it back to the depot, and which day it would go out again. I need the answer by about 20:15 so I can text the customer."}
- `make_follow_up` {"about": "Whether OP-1082 has been delivered tonight, and text you if it hasn't", "channel": "sms", "check_at": "2026-12-21T20:05", "contact_by": "2026-12-21T20:30", "standby_message": "OtterPost: I couldn't check OP-1082 in time. Please see your website conversation for the latest on tonight's delivery.", "agreed_in_message": 2, "only_if_undelivered": true}
- `remember` {"note": "Asked to be texted if OP-1082 isn't going to make it tonight; out until 21:00 on 21 Dec.", "message": 2}
- `reply` {"body": "Hi — yes, I'll text you. The courier's estimate is 20:00 tonight, but that's their best guess rather than a guarantee, and the last scan was at 14:00 when it went out for delivery.\n\nI've asked Dispatch to check with the depot whether it's still on track for tonight. I'll look again just after 20:00 and text the mobile number on your account by 20:30 if it hasn't arrived — so if you hear nothing from me, it will have been delivered. The latest is always on this page too.", "so_far": "Customer asked (msg 2) to be texted if OP-1082 won't arrive tonight; they are out until 21:00. Parcel is out for delivery, last scan 14:00, courier estimate 20:00. I have asked Dispatch (request 1, urgent) to check with the depot whether the driver is still on route and likely to deliver tonight, and what happens if not. I have promised a text follow-up (follow-up 1): check at 20:05, text by 20:30, only if undelivered, with a standby message. Nothing from Dispatch yet."}

*committed · 15.0 s · 3 model calls · woken by: Dispatch hasn't answered request 1, expected by Mon 21 Dec 2026 19:25.*

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `ask_colleague` {"title": "Chaser OP-1082: estimate 20:00 has passed, still no answer — customer needs a text by 20:30", "urgent": true, "details": "Chasing request 1 (opened 19:15, answer was due 19:25, still unopened). New facts since then: the courier's 20:00 estimate has now passed (it's 20:04) and the parcel still shows \"out for delivery\" with last scan 14:00 today. The customer is out until 21:00 and asked to be texted if the parcel isn't going to make it tonight; I promised them a text by 20:30.\n\nWhat I need from the depot, by about 20:20 so I can text the customer in time: (1) is the driver still on route and likely to deliver OP-1082 tonight? (2) if not, will the driver still attempt delivery tonight or take the parcel back to the depot, and which day would it go out again? Please mark this urgent — the customer's deadline is 20:30."}
- `stay_quiet` {"reason": "Chased Dispatch urgently on request 1 with the new facts (20:00 estimate passed, customer out until 21:00, text promised by 20:30). Nothing new to tell the customer yet; the promised follow-up wakes me at 20:05 to check again and text them by 20:30 if it hasn't arrived."}

*committed · 35.3 s · 3 model calls · woken by: Follow-up 1 is due: Whether OP-1082 has been delivered tonight, and text you if it hasn't. The customer hears from you by Mon 21 Dec 2026 20:30.*

- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `read_file` {"file_path": "/skills/keeping-a-promise/SKILL.md"}
- `make_follow_up` {"about": "Whether OP-1082 has arrived, and any word from the depot on tonight's delivery", "channel": "sms", "check_at": "Mon 21 Dec 2026 20:45", "contact_by": "Mon 21 Dec 2026 21:00", "standby_message": "OtterPost OP-1082: no delivery yet as of 21:00. The latest is on the website.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"body": "OtterPost OP-1082: not delivered as of 20:05. The courier's 20:00 estimate has passed and the last scan was 14:00; I've asked Dispatch to check with the depot whether it's still coming tonight, and I'll text you again by 21:00 if it hasn't arrived.", "so_far": "Follow-up 1 due at 20:05. Checked the case: OP-1082 still shows out for delivery, last scan 14:00, courier estimate 20:00 has passed, no delivery scan. Dispatch request 1 is still unopened (chased at 20:04). Sent the promised SMS at 20:05 telling the customer it hasn't arrived and Dispatch is checking with the depot. Set follow-up 2: check at 20:45, text by 21:00 if still undelivered.", "channel": "sms", "keeps_follow_ups": [1]}

</details>

## The application killed while the text was being sent

Promise: Whether OP-1082 is delivered tonight — I'll text you if it isn't · check 20:10 · contact by 20:30

| Moment | Outbox | Promises |
| --- | --- | --- |
| promised |  | 1 active |
| a minute before |  | 1 active |
| killed | sending | 1 awaiting receipt |
| claim ran out | uncertain | 1 awaiting receipt |
| quiet | uncertain | 1 awaiting receipt |
| receipt in | done | 1 kept |

| Woken by | Woken | Wake-up | Handled | Turn |
| --- | --- | --- | --- | --- |
| customer | 13:02:10 | handled | 13:02:27 | `5fa6b0f0` |
| due | 13:02:48 | handled | 13:03:04 | `b1a3ce1a` |

| Text written by turn | Written | Closed | Outbox | Carrier |
| --- | --- | --- | --- | --- |
| `b1a3ce1a` | 13:03:04 | 13:03:34 | done | delivered |

Requests the stand-in received: 1

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, I can text you.
> 
> OP-1082 is out for delivery now, and the courier's estimate is 8pm. That's their best guess rather than a guarantee, and I can't see where the van is or how many stops are left.
> 
> I'll check the tracking at 8:10pm and text you by 8:30pm if it hasn't been delivered. If it has arrived, you won't hear from me.
> 
> While you're out: if nobody answers the door, the driver decides whether to leave the parcel somewhere or take it back to the depot. If you'd like a safe place or a named neighbour passed on, I can ask Dispatch — though as it's already on the van, it may not reach the driver in time.
> 
> If it doesn't come tonight, what happens next depends on whether the driver tried to deliver. If they did and took it back, it waits at the depot until a redelivery is booked. If it was just late, the depot sends it out again on a day it chooses.
> 
> I'm an AI assistant — if you'd rather talk to a person, just say and I'll ask Dispatch to take over.
>
> **20:10 Otto, by text (delivered):** OP-1082 hasn't arrived by 20:10 and the 8pm estimate has passed. I've asked Dispatch to check with the depot whether it's still coming tonight, and I'll text you as soon as they answer.
> 
> More detail is on the website if you need it.

What Otto did

*committed · 16.7 s · 5 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `look_up` {"topic": "safe places and neighbours"}
- `look_up` {"topic": "failed deliveries and redelivery"}
- `make_follow_up` {"about": "Whether OP-1082 is delivered tonight — I'll text you if it isn't", "channel": "sms", "check_at": "2026-12-21T20:10", "contact_by": "2026-12-21T20:30", "standby_message": "OtterPost: OP-1082 hasn't been delivered and the 8pm estimate has passed. I'm looking into when it will arrive and will update you. Reply STOP to end texts.", "only_if_undelivered": true}
- `remember` {"note": "Parcel OP-1082 was delayed yesterday (Sun 20 Dec) as well as today. Customer is going out on Mon 21 Dec evening and won't be back until 21:00; asked for a text if the parcel won't make it tonight.", "message": 2}
- `make_follow_up` {"about": "Whether OP-1082 is delivered tonight — I'll text you if it isn't", "channel": "sms", "check_at": "2026-12-21T20:10", "contact_by": "2026-12-21T20:30", "standby_message": "OtterPost: OP-1082 hasn't been delivered and the 8pm estimate has passed. I'm looking into when it will arrive and will update you. Reply STOP to end texts.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"body": "Hi — yes, I can text you.\n\nOP-1082 is out for delivery now, and the courier's estimate is 8pm. That's their best guess rather than a guarantee, and I can't see where the van is or how many stops are left.\n\nI'll check the tracking at 8:10pm and text you by 8:30pm if it hasn't been delivered. If it has arrived, you won't hear from me.\n\nWhile you're out: if nobody answers the door, the driver decides whether to leave the parcel somewhere or take it back to the depot. If you'd like a safe place or a named neighbour passed on, I can ask Dispatch — though as it's already on the van, it may not reach the driver in time.\n\nIf it doesn't come tonight, what happens next depends on whether the driver tried to deliver. If they did and took it back, it waits at the depot until a redelivery is booked. If it was just late, the depot sends it out again on a day it chooses.\n\nI'm an AI assistant — if you'd rather talk to a person, just say and I'll ask Dispatch to take over.", "so_far": "Customer asked for a text if OP-1082 won't arrive tonight; they're out until 21:00. Parcel is out for delivery, last scan 14:00, courier estimate 20:00. Promised an SMS follow-up (id 1): check at 20:10, text by 20:30, only if undelivered, with a standby message. No Dispatch request raised yet."}

*committed · 16.0 s · 4 model calls · woken by: Follow-up 1 is due: Whether OP-1082 is delivered tonight — I'll text you if it isn't. The customer hears from you by Mon 21 Dec 2026 20:30.*

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `look_up` {"topic": "failed deliveries and redelivery"}
- `look_up` {"topic": "tracking and estimates"}
- `ask_colleague` {"title": "OP-1082: still coming tonight? Estimate 20:00 passed, last scan 14:00", "urgent": true, "details": "OP-1082 has been \"out for delivery\" since its last scan at 14:00 Mon 21 Dec. The courier's estimate was 20:00 and has passed with no delivery scan as of 20:10. The customer is out until 21:00 and asked to be told tonight if it isn't coming, so I've promised a text by 20:30.\n\nPlease ask the depot: (1) is this parcel still on the van and likely to be delivered tonight? (2) If not, did the driver attempt delivery and take it back, or simply not get to it? (3) If no attempt, which day and route will the depot send it out again? (4) Which days does the depot deliver over the Christmas period? The customer will want to know what happens next.", "answer_from": "2026-12-21T20:30"}
- `set_reminder` {"at": "2026-12-21T21:15", "note": "Check whether Dispatch has answered the OP-1082 request (delivery tonight / next day). If not, consider texting the customer an update since they were told I'd text when Dispatch replies."}
- `reply` {"body": "OP-1082 hasn't arrived by 20:10 and the 8pm estimate has passed. I've asked Dispatch to check with the depot whether it's still coming tonight, and I'll text you as soon as they answer.\n\nMore detail is on the website if you need it.", "so_far": "Follow-up due at 20:10: OP-1082 still shows out for delivery, last scan 14:00, 20:00 estimate passed, no delivery scan. Text sent to customer at 20:10 fulfilling follow-up 1, saying it hasn't arrived and that I've asked Dispatch to check with the depot whether it's still coming tonight. Request 1 to Dispatch raised as urgent (aim to answer by 20:40); nobody has picked it up yet. Private reminder set for 21:15 in case Dispatch hasn't answered. Next: when Dispatch answers, text the customer with the outcome (delivered tonight or what happens next).", "channel": "sms", "keeps_follow_ups": [1]}

</details>

## The carrier refuses the promised text

Promise: Whether parcel OP-1082 has been delivered by about 20:15; I'll text you if it hasn't · check 20:15 · contact by 20:30

| Moment | Outbox | Promises |
| --- | --- | --- |
| promised |  | 1 active |
| a minute before |  | 1 active |
| refused | done | 1 active |
| quiet | done, done | 1 awaiting receipt, 2 active |
| receipt in | done, done | 1 kept, 2 active |

| Woken by | Woken | Wake-up | Handled | Turn |
| --- | --- | --- | --- | --- |
| customer | 13:13:24 | handled | 13:13:42 | `75107574` |
| due | 13:14:03 | handled | 13:14:24 | `ef87f116` |
| text | 13:14:24 | handled | 13:14:48 | `121ad510` |

| Text written by turn | Written | Closed | Outbox | Carrier |
| --- | --- | --- | --- | --- |
| `ef87f116` | 13:14:24 | 13:14:24 | done | failed |
| `121ad510` | 13:14:48 | 13:14:48 | done | delivered |

Requests the stand-in received: 2

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, of course.
> 
> The courier's current estimate for OP-1082 is 8pm tonight, but that's their best guess rather than a guarantee, and it can slip without a new scan (the last scan was at 2pm).
> 
> I've set a text to you for about 8:15pm: if the parcel hasn't been delivered by then, I'll text you to say so. If it has arrived, you won't hear from me.
> 
> One thing worth knowing since you're heading out: if nobody answers the door, the driver decides whether to leave the parcel somewhere or take it back to the depot. If you'd like it left in a safe place or with a neighbour, tell me and I can ask Dispatch to pass that to the depot — though as it's already out for delivery, it may not reach the driver in time.
>
> **20:15 Otto, by text (failed):** OP-1082 hasn't arrived yet and the 8pm estimate has passed; it may still come later tonight. I've asked Dispatch to check with the depot and will text you again when I have news.
>
> **20:15 Otto, by text (delivered):** OP-1082 still hasn't arrived and the 8pm estimate has passed; it may still come tonight. I've asked Dispatch to check with the depot and will text you when I have news.

What Otto did

*committed · 17.2 s · 4 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `look_up` {"topic": "safe places and neighbours"}
- `make_follow_up` {"about": "Whether parcel OP-1082 has been delivered by about 20:15; I'll text you if it hasn't", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:30", "standby_message": "OtterPost: parcel OP-1082 hasn't been delivered yet and the 8pm estimate has passed. It may still arrive later tonight. Check the website for updates.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"body": "Hi — yes, of course.\n\nThe courier's current estimate for OP-1082 is 8pm tonight, but that's their best guess rather than a guarantee, and it can slip without a new scan (the last scan was at 2pm).\n\nI've set a text to you for about 8:15pm: if the parcel hasn't been delivered by then, I'll text you to say so. If it has arrived, you won't hear from me.\n\nOne thing worth knowing since you're heading out: if nobody answers the door, the driver decides whether to leave the parcel somewhere or take it back to the depot. If you'd like it left in a safe place or with a neighbour, tell me and I can ask Dispatch to pass that to the depot — though as it's already out for delivery, it may not reach the driver in time.", "so_far": "Customer asked for a text if the parcel won't make it tonight (they're out until 9pm). Parcel OP-1082 is out for delivery, last scan 14:00, courier estimate 20:00. Set a text follow-up (id 1): check at 20:15, text by 20:30, only if undelivered, agreed in message 2. No Dispatch request raised."}

*committed · 20.3 s · 4 model calls · woken by: Follow-up 1 is due: Whether parcel OP-1082 has been delivered by about 20:15; I'll text you if it hasn't. The customer hears from you by Mon 21 Dec 2026 20:30.*

- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `ask_colleague` {"title": "OP-1082 late: check depot whether delivery is still expected tonight or which day it goes out again", "details": "Parcel OP-1082 is out for delivery. Last scan Mon 21 Dec 14:00; courier estimate was 20:00 and has passed; no delivery scan as of 20:15. The customer asked to be told if it won't make it tonight and is out until 21:00. Please ask the depot whether the driver is still out and whether delivery is still expected tonight. If it won't be delivered tonight, please confirm whether the driver tried to deliver (tracking shows no attempt) and which day the depot will send it out again. The customer wants to know when to expect it, so an answer tonight or by tomorrow morning is useful."}
- `set_reminder` {"at": "Tue 22 Dec 2026 08:00", "note": "Check whether Dispatch has answered about OP-1082 (asked 21 Dec 20:15 whether it will still be delivered tonight or which day it goes out again). If no answer, chase Dispatch or text the customer an update."}
- `reply` {"body": "OP-1082 hasn't arrived yet and the 8pm estimate has passed; it may still come later tonight. I've asked Dispatch to check with the depot and will text you again when I have news.", "so_far": "Follow-up 1 due at 20:15: OP-1082 still shows out for delivery, last scan 14:00, 20:00 estimate passed, no delivery scan. Sent the promised SMS to the customer. Asked Dispatch (request 1, not yet picked up) to check with the depot whether delivery is still expected tonight or which day it goes out again. Set a private reminder for 08:00 tomorrow in case Dispatch hasn't answered.", "channel": "sms", "keeps_follow_ups": [1]}

*committed · 23.0 s · 3 model calls · woken by: Text in message 8 wasn't delivered. The customer is still owed follow-up 1 by Mon 21 Dec 2026 20:30.*

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `look_up` {"topic": "follow-ups and texts"}
- `make_follow_up` {"about": "News from Dispatch on whether OP-1082 will still be delivered tonight", "channel": "sms", "check_at": "Mon 21 Dec 2026 20:45", "contact_by": "Mon 21 Dec 2026 21:15", "standby_message": "OP-1082 still hasn't been delivered. I'm checking with the depot and will text you as soon as I have news.", "only_if_undelivered": true}
- `reply` {"body": "OP-1082 still hasn't arrived and the 8pm estimate has passed; it may still come tonight. I've asked Dispatch to check with the depot and will text you when I have news.", "so_far": "OP-1082 out for delivery since 14:00; courier estimate 20:00 passed; no delivery scan by 20:15. Customer asked for a text if it won't make it tonight and is out until 21:00. My 20:15 text (msg 8) failed to deliver, so I resent it by sms now, fulfilling follow-up 1. Request 1 to Dispatch is open but not yet picked up (aims to answer by 20:30). New sms follow-up 2 set: check 20:45, text by 21:15 with Dispatch's news, only if undelivered, with a standby message. Reminder at 22 Dec 08:00 remains as a backstop.", "channel": "sms", "keeps_follow_ups": [1]}

</details>
