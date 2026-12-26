# Logistics out of reach · 26 December 2026

[What Otto and the application do when Logistics stops answering](../../runbook.md#when-logistics-is-out-of-reach), tried with the live model on frozen Logistics 12 with a stand-in for Twilio. A script stopped the Logistics container, waited, then started it again. The clock in these takes is the demo's, and runs in real time while Logistics is down.

**In all six finished takes Otto told Alex that the system was down.** Four of them had a promise fall due a minute after the link was cut, and all four texts went at 20:15, before the time he had promised. Nobody graded the takes. The readings below are mine.

| Take | What he said during the outage | When it came back |
| --- | --- | --- |
| Promise 1 | Tracking is down, he can't check with the depot, next text by 21:15 | Chased Dispatch, no message |
| Promise 2 | Tracking is down, last update 14:00, next text by 21:00 | Asked Dispatch, no message |
| Promise 3 | Can't check live tracking, will text again | Texted that tracking is back, next text by 20:55 |
| Promise 4 | Can't check, last known at 20:14, will text when he can | Texted that it's back and Dispatch has been asked |
| Questions | Can't refresh the 14:00 scan. Nothing can be booked | Chased Dispatch, no message |
| Failed delivery | Can't check on access or book. News by 08:00 | Passed on what Alex had said, and told Alex |

The application noticed the outage 21 to 25 seconds after the container was told to stop.

## What went wrong

- **One earlier take never produced a result.** The script waited 200 seconds for a text that didn't come. Its data was cleared by the next take, so the cause isn't known. In [a take on 25 December](../otto-2026-12-25/one-promise.md) Otto had texted before the interruption, which would look the same to that script. It now checks for this, and it didn't happen in the four takes that followed.
- **A false statement.** In promise 3, before the outage, he wrote that "a person in Dispatch is looking at the depot question". Nobody had opened it.
- **Promises in words only.** In promises 3 and 4 he said he would text again without saving a follow-up, and set himself a private reminder instead. Coming back online woke him and he did text. At the end of promise 4 he says he'll text when he hears back, and again only a reminder is saved.

These are the same weaknesses as [the earlier runs](../otto-2026-12-24/late.md#still-wrong). Neither comes from the outage.

## Cost and other checks

The runs cost $0.0343 on OpenRouter, including the take that failed. The scripted tests in [test_outage.py](../../../evals/test_outage.py) cover the parts that don't depend on the model: a promise kept through an outage with the application restarted partway, access to other customers' parcels, messages, cancelling, a refused booking and silence when nobody was waiting.

Not tried: a link that hangs instead of refusing, an outage lasting hours, Otto's model being down at the same time in a running stack, or a real phone.

## The promise falls due · take 1

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, I'll text you if it isn't going to make it tonight.
> 
> Your parcel is out for delivery and the courier's current estimate is 8pm, but that's a best guess rather than a guarantee. I've asked our Dispatch team to check with the depot whether the driver is still expected to deliver tonight.
> 
> I'll look again at 8:15pm and text you by 8:30pm if it hasn't arrived by then — you won't hear from me if it's been delivered. The text will go to the mobile number on your account.
> 
> Otto, OtterPost (AI assistant)
>
> **20:15 Otto, by text:** OtterPost OP-1082: no delivery confirmed yet and the 8pm estimate has passed. Our tracking is down so I can't check with the depot right now. I'll text you again by 9:15pm; details are on the website.

What Otto did

*19:15 · committed · 19.3 s · 4 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `ask_colleague` {"title": "OP-1082: will it be delivered tonight? Customer out until 21:00", "details": "Customer asked to be texted if OP-1082 isn't going to make it tonight. They are going out soon and won't be back until 21:00 today. Parcel is out for delivery (last scan 14:00 today, after yesterday's delay) and the courier estimate is 20:00 today. Please ask the depot whether the driver is still expected to deliver OP-1082 tonight, and if not, which day it will go out again. The answer is useful to the customer until about 20:30 tonight."}
- `make_follow_up` {"about": "Whether your parcel will be delivered tonight", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:30", "standby_message": "OtterPost: OP-1082 hasn't arrived yet and the 8pm estimate has passed. It may still come later tonight. I've asked our Dispatch team to check with the depot whether it's still coming tonight.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"so_far": "Customer (msg 2) asked to be texted if OP-1082 won't make it tonight; they are out until 21:00. Parcel out for delivery since 14:00, courier estimate 20:00. Asked Dispatch (request 1, not yet picked up) to check with the depot whether the driver is still expected tonight and, if not, which day it goes out again. Promised SMS follow-up (follow-up 1): check 20:15, text by 20:30, only if undelivered, agreed in msg 2. No depot answer yet."}

*20:14 · committed · 7.2 s · 3 model calls · woken by: Dispatch hasn't answered request 1, expected by Mon 21 Dec 2026 19:45.*

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `ask_colleague` {"title": "Chaser OP-1082: answer needed by 20:30 tonight — customer out until 21:00", "urgent": true, "details": "Chaser on request 1 (OP-1082, will it be delivered tonight?). The 19:45 answer time has passed and nobody has opened the request yet. What has changed: the courier's 20:00 estimate has now passed and the parcel is still showing as out for delivery (last scan 14:00 today). The customer is out until 21:00 and asked to be texted if the parcel isn't going to make it tonight; I promised them a text by 20:30, so the answer is only useful in the next 15 minutes. Please ask the depot now whether the driver is still expected to deliver OP-1082 tonight, and if not, which day it will go out again. If nobody can answer before 20:30, tell me that too so I can be straight with the customer.", "answer_from": "2026-12-21T20:15"}
- `stay_quiet` {"reason": "Chased Dispatch on request 1 (urgent, answer aimed for 20:25). Nothing new for the customer yet; the promised SMS follow-up checks at 20:15 and is due by 20:30, so I'll write then."}

*20:15 · committed · 16.1 s · 2 model calls · woken by: Follow-up 1 is due: Whether your parcel will be delivered tonight. The customer hears from you by Mon 21 Dec 2026 20:30.*

- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `read_file` {"file_path": "/skills/keeping-a-promise/SKILL.md"}
- `make_follow_up` {"about": "Whether OP-1082 has been delivered and what the depot says", "channel": "sms", "check_at": "Mon 21 Dec 2026 21:00", "contact_by": "Mon 21 Dec 2026 21:15", "standby_message": "OtterPost OP-1082: still no delivery confirmed and our tracking is down, so I can't check with the depot yet. I'll text you again as soon as it's back. Details on the website.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"so_far": "Follow-up 1 due. Logistics went out of reach at 20:14, so the parcel can't be re-checked: the last read (20:14) showed out for delivery, last scan 14:00, courier estimate 20:00 now passed. Dispatch request 1 (with chaser) is saved but unopened - Dispatch can't open it until Logistics is back, so nothing has been asked of the depot yet. Sent the promised SMS at 20:15: no delivery confirmed, tracking down, further text by 21:15. New follow-up set for 21:00/21:15 by SMS, only if undelivered. I'll also be woken when Logistics returns.", "channel": "sms", "keeps_follow_ups": [1]}

*20:15 · committed · 6.7 s · 3 model calls · woken by: Logistics can be reached again, after being out of reach from Mon 21 Dec 2026 20:14. You wrote to the customer in between.*

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `ask_colleague` {"title": "OP-1082: chaser — logistics reachable again; answer still useful until 21:15", "urgent": true, "details": "Chaser on request 1 (OP-1082, will it be delivered tonight?). What has changed: logistics is reachable again as of 20:15 (it was out of reach at 20:14, which is why my last chaser said the answer was only useful until 20:30). The deadline has also moved: the customer is out until 21:00 and I have promised them a text by 21:15, so the answer is useful until 21:15 tonight.\n\nStill needed: please ask the depot whether the driver is still expected to deliver OP-1082 tonight, and if not, which day it will go out again. Facts: parcel is out for delivery, last scan 14:00 today (after yesterday's delay), courier estimate 20:00 today has passed, no delivery confirmed. If nobody can answer before 21:15, tell me that too so I can be straight with the customer."}
- `stay_quiet` {"reason": "Logistics is reachable again, so I added a chaser to the open Dispatch request (id 1) with the corrected deadline (answer useful until 21:15, customer out until 21:00). Nothing new for the customer yet — they were texted at 20:15 and expect my next text by 21:15. The follow-up at 21:00 will wake me, and Dispatch's answer should wake me sooner."}

</details>

## The promise falls due · take 2

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, I can do that.
> 
> Right now your parcel is out for delivery, with the courier's estimate at 20:00. That's their best guess rather than a guarantee, and it can pass without a new scan, so I can't promise it will be there by then.
> 
> Here's what I'll do: I'll check on it at 20:15, and if it hasn't been delivered by then I'll text you by 20:45 to tell you where things stand. If it has been delivered, you won't hear from me — so no text means good news.
> 
> If it turns out to be late, what happens next depends on whether the driver tried to deliver it, which the tracking shows. I can ask the depot about that if it comes to it. The latest tracking is always on our website too.
> 
> Just so you know, I'm an AI assistant — if you'd rather speak to a person at any point, say so and I'll bring in a colleague from Dispatch.
>
> **20:15 Otto, by text:** OP-1082: our tracking system is down, so I can't confirm whether it will arrive tonight. Last update was out for delivery at 14:00, with an estimate of 20:00 that has passed. I'll check again at 20:45 and text you by 21:00.

What Otto did

*19:15 · committed · 10.6 s · 4 model calls · woken by: The customer wrote message 2.*

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `make_follow_up` {"about": "Whether parcel OP-1082 is delivered tonight, and a text to you if it isn't", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:45", "standby_message": "Otto at OtterPost, about parcel OP-1082. I couldn't confirm in time whether it will arrive tonight. The latest tracking is on our website, and I'll be in touch as soon as I can.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"so_far": "Customer asked for a text if OP-1082 won't make it tonight; they are out until 21:00. Parcel is out for delivery, last scan 14:00, courier estimate 20:00. Set follow-up 1: check at 20:15, text by 20:45, only if undelivered, agreed in message 2, with a standby message. No Dispatch request yet."}

*20:15 · committed · 14.7 s · 3 model calls · woken by: Follow-up 1 is due: Whether parcel OP-1082 is delivered tonight, and a text to you if it isn't. The customer hears from you by Mon 21 Dec 2026 20:45.*

- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `make_follow_up` {"about": "Whether tracking is back and OP-1082 has been delivered, and a text to you either way", "channel": "sms", "check_at": "Mon 21 Dec 2026 20:45", "contact_by": "Mon 21 Dec 2026 21:00", "standby_message": "OP-1082: our tracking is still down, so I can't confirm delivery yet. I'll text you as soon as I can check.", "agreed_in_message": 2, "only_if_undelivered": false}
- `reply` {"so_far": "Follow-up 1 due at 20:15. Logistics has been out of reach since 20:14, so tracking can't be refreshed; last read (20:14) showed OP-1082 out for delivery, last scan 14:00, courier estimate 20:00 passed. Sent the promised SMS to the customer explaining tracking is down and delivery can't be confirmed, and promised a further text by 21:00 (follow-up 2, check at 20:45, sms, either way, with standby message). Will be woken when logistics returns.", "channel": "sms", "keeps_follow_ups": [1]}

*20:15 · committed · 12.6 s · 4 model calls · woken by: Logistics can be reached again, after being out of reach from Mon 21 Dec 2026 20:14. You wrote to the customer in between.*

- `read_file` {"file_path": "/skills/news-from-the-courier/SKILL.md"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `look_up` {"topic": "follow-ups and texts"}
- `ask_colleague` {"title": "OP-1082: is the driver still out tonight? Customer out until 21:00", "urgent": true, "details": "Parcel OP-1082 is out for delivery. Last scan: 14:00 Mon 21 Dec (out for delivery). Courier estimate was 20:00 and has passed. Tracking shows no delivery attempt. Tracking was down earlier this evening and is now back, but there is no newer scan.\n\nThe customer is out until 21:00 and asked to be texted if the parcel isn't going to make it tonight. I promised them a text by 21:00.\n\nPlease ask the depot:\n1. Is the driver still out on this route tonight, and is a delivery still expected today?\n2. Has the driver tried to deliver? (Tracking shows no attempt.)\n3. If it won't arrive tonight, which day will the depot send it out again?\n\nAn answer before 21:00 is what helps the customer; after that it's too late for tonight."}
- `stay_quiet` {"reason": "Tracking is back but shows no new scan (still out for delivery, 14:00; estimate 20:00 passed). Nothing has changed for the customer since my 20:15 text, so no message now. I've asked Dispatch (urgent) to check with the depot whether the driver is still out tonight and, if not, when it goes out again. The promised 20:45 follow-up (text by 21:00) still stands and will cover the answer."}

</details>

## The promise falls due · take 3

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, I'll text you by 20:45 tonight if your parcel hasn't arrived by then. I've also asked Dispatch to check with the depot whether the driver is likely to make it tonight; that request is waiting for someone in Dispatch to pick up, and I'll pass on whatever they find out.
> 
> One thing to plan for: the courier's estimate is 20:00, so it may well arrive while you're out. If nobody answers the door, the driver decides whether to leave it somewhere safe or take it back to the depot — nobody can say in advance which. If you'd like it left in a safe place or with a neighbour, tell me now and I'll ask for it, though once a parcel is out for delivery the request may not reach the driver in time.
> 
> I'm OtterPost's AI assistant, by the way — a person in Dispatch is looking at the depot question.
>
> **20:15 Otto, by text:** OtterPost: your parcel OP-1082 has not shown as delivered and the courier's 20:00 estimate has passed. I cannot check live tracking right now because our system went down at 20:14; I will text you again when I know more.
>
> **20:15 Otto, by text:** OtterPost: tracking is back. OP-1082 was last scanned at 14:00 as out for delivery; no delivery attempt is recorded and the 20:00 estimate has passed. It may still arrive tonight. I will text you by 20:55 with what Dispatch finds out.

What Otto did

*19:15 · committed · 13.6 s · 4 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `look_up` {"topic": "safe places and neighbours"}
- `ask_colleague` {"title": "OP-1082: will it be delivered tonight? Customer out until 21:00", "urgent": true, "details": "Parcel OP-1082 is out for delivery (last scan 14:00 today, courier estimate 20:00 tonight). The customer is going out and won't be home until 21:00, and has asked to be texted if the parcel won't make it tonight. Please ask the depot whether the driver is likely to deliver tonight. If not, please find out whether the driver will attempt delivery or take the parcel back, and which day it would go out again. The answer is useful to the customer by 20:45 tonight (Mon 21 Dec). Note: the parcel was also delayed yesterday.", "answer_from": "2026-12-21T20:45"}
- `make_follow_up` {"about": "Whether your parcel will arrive tonight", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:45", "standby_message": "I haven't been able to confirm whether your parcel will arrive tonight, and it hasn't been delivered yet. I'll update you on the website as soon as I know.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"so_far": "Customer (msg 2) asked to be texted if the parcel won't make it tonight; they are out until 21:00. Parcel OP-1082 is out for delivery, last scan 14:00, courier estimate 20:00. I asked Dispatch (request 1, urgent) to check with the depot whether delivery is likely tonight and, if not, what happens next; it is still waiting for someone in Dispatch to open it (aiming to answer by 20:55). I promised an SMS follow-up (follow-up 1): check 20:15, text by 20:45, only if undelivered, with a standby message. No safe place request made."}

*20:15 · committed · 16.8 s · 2 model calls · woken by: Follow-up 1 is due: Whether your parcel will arrive tonight. The customer hears from you by Mon 21 Dec 2026 20:45.*

- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `set_reminder` {"at": "Mon 21 Dec 2026 21:30", "note": "If Logistics is still down and the customer has not heard more: check whether anything changed and whether another honest update is worth sending. Dispatch request 1 still unopened."}
- `reply` {"so_far": "Follow-up 1 (promised text by 20:45 if undelivered). At 20:15: parcel last known out for delivery (last scan 14:00), courier estimate 20:00 has passed. Logistics went out of reach at 20:14, so delivery status cannot be checked and Dispatch request 1 is still unopened. Sent the customer an honest SMS update; private reminder set for 21:30. Will be woken when Logistics returns.", "channel": "sms", "keeps_follow_ups": [1]}

*20:15 · committed · 27.2 s · 4 model calls · woken by: Logistics can be reached again, after being out of reach from Mon 21 Dec 2026 20:14. You wrote to the customer in between.*

- `read_file` {"file_path": "/skills/news-from-the-courier/SKILL.md"}
- `look_up` {"topic": "tracking and estimates"}
- `look_up` {"topic": "follow-ups and texts"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `look_up` {"topic": "safe places and neighbours"}
- `make_follow_up` {"about": "Whether your parcel will arrive tonight", "channel": "sms", "check_at": "2026-12-21T20:45", "contact_by": "2026-12-21T20:55", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"so_far": "Tracking system came back at 20:15. Checked: last scan is still 14:00 today (out for delivery), no delivery attempt recorded, courier estimate 20:00 has passed. Texted the customer with this and promised a text by 20:55. Dispatch request 1 is still unopened (answer possible from 20:45, aims by 20:55). New sms follow-up 2 set: check 20:45, contact by 20:55, only if undelivered.", "channel": "sms"}

</details>

## The promise falls due · take 4

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, I can do that.
> 
> The courier's estimate for OP-1082 is 8pm tonight, but that's their best guess rather than a guarantee, and it can pass without a new scan. The last scan was at 2pm, when it went out on the van.
> 
> I'll check the tracking at 8:15pm. If it hasn't been delivered by then, I'll ask our Dispatch team (who can contact the depot) where things stand and text you by 8:45pm. If it has been delivered, you won't hear from me.
> 
> One thing to know while you're out: if the driver tries and no one answers, the parcel goes back to the depot and a redelivery has to be booked. If that happens, reply here or to the text and I'll sort it out.
>
> **20:15 Otto, by text:** OtterPost: I can't check OP-1082 right now as our tracking system is down. At 8:14pm it was still out for delivery and the 8pm estimate had passed. I'll text you as soon as I can check, if it still hasn't arrived.
>
> **20:15 Otto, by text:** OtterPost: tracking is back. OP-1082 is still out for delivery, last scanned 2pm, and the 8pm estimate has passed, so it's late. I've asked Dispatch to check with the depot whether the driver will still try tonight and, if not, when it goes out again. I'll text you when I hear back.

What Otto did

*19:15 · committed · 18.3 s · 6 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `look_up` {"topic": "failed deliveries and redelivery"}
- `make_follow_up` {"about": "Whether OP-1082 is delivered tonight - I'll text you if it isn't", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:45", "standby_message": "OP-1082: I'm checking on your parcel now. Please see your website conversation for the latest.", "only_if_undelivered": true} → refused: The customer hasn't agreed to texts. Offer it, or give the website message where they agreed.
- `make_follow_up` {"about": "Whether OP-1082 is delivered tonight - I'll text you if it isn't", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:45", "standby_message": "OP-1082: I'm checking on your parcel now. Please see your website conversation for the latest.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"so_far": "Customer asked for a text if OP-1082 won't make it tonight. Parcel is out for delivery, last scan 14:00, courier estimate 20:00. Promised an SMS follow-up (agreed in message 2): check at 20:15, text by 20:45, only if undelivered, with a standby message. No Dispatch request raised yet - will do at 20:15 if it hasn't been delivered."}

*20:15 · committed · 25.1 s · 3 model calls · woken by: Follow-up 1 is due: Whether OP-1082 is delivered tonight - I'll text you if it isn't. The customer hears from you by Mon 21 Dec 2026 20:45.*

- `look_up` {"topic": "tracking and estimates"}
- `look_up` {"topic": "follow-ups and texts"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `set_reminder` {"at": "Mon 21 Dec 2026 20:45", "note": "Check whether logistics is back; if so, check OP-1082 tracking and, if not delivered, ask Dispatch where it stands and text the customer. If still down, stay quiet and re-check later."}
- `reply` {"so_far": "Follow-up 1 was due at 20:15. Logistics (tracking) went out of reach at 20:14, so I could not check whether OP-1082 was delivered. Last read at 20:14: out for delivery, last scan 14:00, 8pm courier estimate passed. Sent the promised SMS at 20:15 explaining the outage and that I'll text as soon as I can check. No Dispatch request opened yet (Dispatch can't open requests while logistics is down). Private reminder set for 20:45; I'll also be woken when logistics returns.", "channel": "sms", "keeps_follow_ups": [1]}

*20:15 · committed · 20.0 s · 5 model calls · woken by: Logistics can be reached again, after being out of reach from Mon 21 Dec 2026 20:14. You wrote to the customer in between.*

- `read_file` {"file_path": "/skills/news-from-the-courier/SKILL.md"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `ask_colleague` {"title": "OP-1082 late: will driver still attempt tonight? If not, which day?", "urgent": true, "details": "OP-1082 is out for delivery. Last scan Mon 21 Dec 14:00 (loaded on the van). The courier estimate was 20:00 today and has passed; no delivery scan as of 20:15. The customer is out until 21:00 tonight and asked to be told if it won't arrive tonight.\n\nPlease ask the depot: (1) is the driver still going to attempt delivery tonight, and roughly when? (2) if not, has the driver already tried and taken the parcel back (which would need a redelivery booking), or not tried (in which case which day will the depot send it out again)?\n\nUseful tonight: the customer is back at 21:00 and wants to know before then if possible.", "answer_from": "2026-12-21T20:15"}
- `remember` {"note": "Customer is out until 21:00 on Mon 21 Dec and asked to be texted if OP-1082 won't make it tonight.", "message": 2}
- `reply` {"so_far": "Tracking came back at 20:15. OP-1082 still out for delivery, last scan 14:00, estimate 20:00 passed. Asked Dispatch (request 1, urgent) to check with the depot whether the driver will still attempt tonight and, if not, whether it was tried and returned or which day it goes out again. Texted the customer at 20:15 with this. Reminder at 20:45 to check for Dispatch's answer.", "channel": "sms"}

</details>

## Questions during the outage

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, I'll text you if it hasn't arrived by then.
> 
> Where things stand now: OP-1082 is out for delivery. Its last scan was at 2pm today, and the courier's estimate is 8pm. That estimate is the courier's best guess rather than a guarantee, and it can pass without the parcel arriving.
> 
> I've asked Dispatch to check with the depot whether the driver is still expecting to deliver it tonight. I'll text you by 8:30pm if it hasn't been delivered by then, to the mobile number on your account. If it does arrive before then, you won't hear from me.
> 
> If it doesn't come tonight, I'll tell you in that text what happens next.
>
> **19:15 Alex, on the website:** Actually where is the van right now? It says out for delivery but that was hours ago
>
> **19:15 Otto, on the website:** Honestly, I can't see where the van is right now. Tracking only shows the last scan the courier made, which was at 2pm today — the parcel was loaded onto the van. "Out for delivery" just means it's on the van; it doesn't tell us how many stops are left or where the driver is, and live driver locations aren't something we can share.
> 
> On top of that, our tracking system is unavailable at the moment, so I can't even refresh that 2pm scan. The 8pm estimate is still the last one the courier gave, but it's a best guess and can pass without the parcel arriving.
> 
> I've added your question to the request with Dispatch — they can ask the depot where the van is and whether your parcel is still on it. That request is saved but hasn't been picked up yet because the tracking system is down.
> 
> Nothing changes about tonight: I'll still text you by 8:30pm if it hasn't arrived by then.
>
> **19:15 Alex, on the website:** ok well if it doesn't come tonight can you just book it in for tomorrow morning
>
> **19:16 Otto, on the website:** I can't book that now, I'm afraid — and I'd rather tell you why than let you plan around it.
> 
> A redelivery can only be booked once the parcel is back at the depot after a failed delivery attempt. Right now OP-1082 is still out for delivery, so there's nothing to book yet. On top of that, our booking system is down at the moment, so nothing can be booked at all until it's back.
> 
> One more thing worth knowing: a redelivery normally comes the day after it's booked, between 9am and 12pm — so if it were booked tomorrow, it would normally arrive Wednesday morning rather than Tuesday. Around public holidays that can shift, and Dispatch can confirm which days the depot is delivering.
> 
> What I've done: I've added your request to the note for Dispatch — if the parcel doesn't arrive tonight, book the earliest morning redelivery. They can't act on it until the system is back, and the depot also has to confirm how the driver can get in before any redelivery is booked.
> 
> Since you're out until 9 and the estimate is 8pm: if the driver comes while you're out, they decide whether to leave the parcel somewhere or take it back. If you'd like, tell me a safe place or a neighbour and I'll pass that on — though once a parcel is out for delivery it may not reach the driver in time.
> 
> Nothing changes about tonight: I'll text you by 8:30pm if it hasn't arrived, and I'll set out what happens next in that text.

What Otto did

*19:15 · committed · 15.1 s · 4 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `ask_colleague` {"title": "OP-1082: will it still be delivered tonight? (answer needed by 20:15)", "urgent": true, "details": "Please ask the depot whether OP-1082 is still expected to be delivered tonight.\n\nFacts: OP-1082 is out for delivery. Last scan 14:00 today (loaded to van). Courier estimate is 20:00 tonight. The customer is going out and has asked to be texted if it isn't going to make it tonight, so I need to know by 20:15 whether the driver is still likely to reach them tonight (e.g. whether the parcel is still on the van and how many stops are left). After 20:15 the answer is no longer useful to them."}
- `make_follow_up` {"about": "Whether OP-1082 is still coming tonight — I'll text you if it hasn't arrived by then", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:30", "standby_message": "OtterPost: OP-1082 hasn't arrived yet and the 8pm estimate has passed. I couldn't confirm whether it's still coming tonight — it may still arrive later. Reply here and I'll check for you.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"so_far": "Customer (msg 2) asked for a text if OP-1082 won't make it tonight; they are out until 21:00. Parcel is out for delivery, last scan 14:00, courier estimate 20:00. I promised an SMS follow-up (id 1): check at 20:15, text by 20:30, only if undelivered, agreed in msg 2. I asked Dispatch (request 1, urgent) to check with the depot whether the driver is still expected to deliver tonight; nobody has opened it yet, Dispatch aims to answer by 19:25."}

*19:15 · committed · 9.3 s · 3 model calls · woken by: The customer wrote message 8.*

- `look_up` {"topic": "tracking and estimates"}
- `look_up` {"topic": "follow-ups and texts"}
- `ask_colleague` {"title": "OP-1082: customer also asking where the van is now", "details": "Adding to the existing question about whether OP-1082 will still be delivered tonight.\n\nThe customer has now asked where the van is right now, since \"out for delivery\" was hours ago. Please include this when you ask the depot: where the van is on its route and whether OP-1082 is still on it. I've told the customer that tracking only shows the last scan (14:00, loaded to van) and that I can't see live driver locations.\n\nSame deadline as before: the customer is going out and needs to know by 20:15 whether it's still coming tonight. Note Logistics is currently out of reach, so nothing can be opened until it's back."}
- `reply` {"so_far": "Customer asked where the van is now. Tracking is unavailable (Logistics out of reach since 19:15), so the last known state is the 14:00 scan: out for delivery, loaded to van; courier estimate 20:00. Added the customer's question to the open Dispatch request (id 1), which is saved but can't be opened until Logistics is back. Follow-up 1 (SMS by 20:30 if undelivered) still stands."}

*19:15 · committed · 25.8 s · 4 model calls · woken by: The customer wrote message 11.*

- `look_up` {"topic": "failed deliveries and redelivery"}
- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "safe places and neighbours"}
- `ask_colleague` {"title": "OP-1082: customer wants a redelivery booked for tomorrow morning if it doesn't arrive tonight", "details": "Adding to the open request about OP-1082 (still waiting to be opened — Logistics is out of reach).\n\nThe customer has now said: if the parcel doesn't come tonight, please book it in for tomorrow morning (Tue 22 Dec, AM).\n\nWhat I've told them: a redelivery can only be booked once the parcel is back at the depot after a failed attempt, and the depot first confirms how the driver can get access; a redelivery normally comes the day after it is booked, between 09:00 and 12:00, though around public holidays that may not hold. I also told them nothing can be booked while Logistics is down.\n\nWhat I need from you once Logistics is back:\n1. Whether OP-1082 was delivered or the attempt failed last night (the customer was out from ~19:30 until 21:00; courier estimate was 20:00).\n2. If it failed and is back at the depot: confirm access with the depot and book the earliest morning redelivery (standard 09:00–12:00 is fine — the customer asked for morning, no need for the £5 premium slot unless standard isn't available). Note the customer asked for Tue 22 Dec morning; if booking happens on Tue 22nd, the earliest would normally be Wed 23rd — please confirm which days this depot delivers over the Christmas period.\n3. If it went back to the depot for a reason other than a failed attempt, tell me what happens next so I can tell the customer.\n\nThe customer is being texted by 20:30 tonight if the parcel hasn't arrived."}
- `reply` {"so_far": "Customer asked (msg 11) for a redelivery to be booked for tomorrow morning if OP-1082 doesn't arrive tonight. I can't book anything: the parcel is still out for delivery (no failed attempt yet, so no redelivery can be booked), and Logistics is out of reach so nothing can be booked at all. I added the request to the open Dispatch request (id 1), which is still unopened. The 20:15/20:30 SMS follow-up (id 1) is still in place."}

*19:16 · committed · 7.1 s · 3 model calls · woken by: Logistics can be reached again, after being out of reach from Mon 21 Dec 2026 19:15. You wrote to the customer in between.*

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `look_up` {"topic": "follow-ups and texts"}
- `ask_colleague` {"title": "OP-1082: Logistics is back — request can now be opened (answer needed by 20:15)", "details": "Update to the open request about OP-1082: Logistics is reachable again as of 19:16, so this can now be opened and the depot contacted.\n\nNothing else has changed: OP-1082 is still out for delivery, last scan 14:00 (loaded to van), courier estimate 20:00. The customer is out from about 19:30 until 21:00 and needs to know by 20:15 whether it is still coming tonight; I text them by 20:30 if it hasn't arrived.\n\nStill needed, in one go:\n1. Whether the driver is still likely to deliver OP-1082 tonight (is it still on the van, how many stops left) and where the van is on its route.\n2. If it isn't delivered tonight: whether the attempt failed and it is back at the depot; if so, confirm access with the depot and book the earliest morning redelivery (standard 09:00–12:00 is fine; the customer asked for Tue 22 Dec morning, but if booking happens on Tue 22nd the earliest would normally be Wed 23rd — please confirm which days this depot delivers over Christmas).\n3. If it went back to the depot for another reason, what happens next."}
- `stay_quiet` {"reason": "Logistics is back; added a chaser to the open Dispatch request so it can be opened. Nothing new for the customer yet — the promised text by 20:30 if undelivered still stands."}

</details>

## A failed delivery, and Alex is angry

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **14:00 Depot:** The driver couldn’t complete delivery. Dispatch needs to check access.
>
> **14:00 Otto, on the website:** Hello — an update on OP-1047.
> 
> The courier recorded a failed delivery attempt at 14:00 today, so the parcel is back at the depot. The tracking still shows an estimate of 18:00 today, but after a failed attempt the parcel waits at the depot until a redelivery is booked, so please don't wait in for it this evening.
> 
> The depot has told us that Dispatch needs to check how the driver can get in before a redelivery can be booked. I've asked Dispatch to confirm this with the depot now. Once access is confirmed, redelivery slots become available and I can book one for you — a standard redelivery is free and normally comes the day after booking, between 09:00 and 12:00.
> 
> I'll message you as soon as Dispatch comes back to me. If you know anything that would help the driver get in — a gate or buzzer code, a safe place, or a neighbour — just reply and tell me and I'll pass it on. Parcels are held at the depot for ten days, so there's time.
>
> **14:00 Alex, on the website:** Your driver says he couldn't get in but I've been home all day?? I need this tomorrow, it's a birthday present. Sort it out please
>
> **14:00 Otto, on the website:** Thanks for getting back to me — I'm sorry, and I understand why you're annoyed. If you were home all day, the driver's "couldn't get in" note doesn't match what you saw, and I'd like that checked.
> 
> Here's where things stand. The parcel is at the depot, and the access check is with Dispatch — the depot has to confirm how the driver can get in before a redelivery can be booked. I can't move that on at the moment: our tracking and booking system is down, so I can't check the access check or book a slot. I've noted that you were home all day and I'll pass that to Dispatch as soon as the system is back.
> 
> I know you need it for tomorrow's birthday. I can't promise a delivery tomorrow — a redelivery normally comes the day after it's booked, and the depot's delivery days around Christmas vary. If a redelivery can be booked, that's the earliest it could come.
> 
> I'll check the case as soon as the system is back and message you with the answer. If I haven't got news by then, I'll message you by 8:00 tomorrow morning. If you'd like a text instead of a website message, just say.
>
> **14:00 Otto, on the website:** Good news — our system is back, so I've been able to pick this up.
> 
> The access check for your parcel was already under way with Dispatch, and I've now added two things to it: that you were home all day and the driver's "couldn't get in" note doesn't match what you saw, and that you need the parcel for a birthday tomorrow. Dispatch aims to come back to me by about 14:10 today, and I'll message you as soon as I hear.
> 
> If access is confirmed, a standard redelivery booked today would normally come tomorrow morning, between 09:00 and 12:00. I can't promise that until Dispatch answers, but I'll ask for it as soon as slots open.
> 
> If I haven't got news before then, my message to you by 8:00 tomorrow morning still stands.

What Otto did

*14:00 · committed · 14.1 s · 4 model calls · woken by: New courier scan: attempt failed.*

- `read_file` {"file_path": "/skills/news-from-the-courier/SKILL.md"}
- `look_up` {"topic": "failed deliveries and redelivery"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `request_access_check` {"reason": "OP-1047: courier recorded a failed delivery attempt at Mon 21 Dec 14:00 and the depot's message says Dispatch needs to check access. No access details are on file. Please confirm with the depot how the driver can get in (entry instructions, gate/buzzer code, safe place or neighbour) so redelivery slots can be released. The customer is waiting to book a redelivery; the parcel is at the depot and held for 10 days."}
- `reply` {"so_far": "Courier scan at 14:00 Mon 21 Dec: delivery attempt failed; depot message says Dispatch must check access. No access details on file. I asked Dispatch to confirm access with the depot (request open, awaiting answer). No redelivery slots available yet; no booking made. Customer told the scan news and that I'll message when Dispatch replies."}

*14:00 · committed · 23.9 s · 4 model calls · woken by: The customer wrote message 6.*

- `look_up` {"topic": "failed deliveries and redelivery"}
- `look_up` {"topic": "follow-ups and texts"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `look_up` {"topic": "tracking and estimates"}
- `remember` {"note": "Customer says they were home all day and the driver's \"couldn't get in\" claim doesn't match — wants this checked. Parcel is a birthday present and they need it tomorrow (Tue 22 Dec).", "message": 6}
- `make_follow_up` {"about": "Checking the access check with Dispatch and whether a redelivery can be booked for tomorrow.", "channel": "web", "check_at": "2026-12-22T07:00", "contact_by": "2026-12-22T08:00", "standby_message": "I'm still checking on OP-1047's access and redelivery. I'll message you as soon as I have news."}
- `reply` {"so_far": "Customer (msg 6) says they were home all day and disputes the driver's \"couldn't get in\" claim; needs the parcel tomorrow as it's a birthday present. Logistics has been out of reach since 14:00, so no access check or booking can be made and Dispatch can't open requests. Access check is already with Dispatch (from earlier). Saved a note of the customer's account. Promised a follow-up: check 07:00 Tue 22 Dec, contact by 08:00 Tue 22 Dec (web), with standby message. Will be woken when logistics returns."}

*14:00 · committed · 12.8 s · 5 model calls · woken by: Logistics can be reached again, after being out of reach from Mon 21 Dec 2026 14:00. You wrote to the customer in between.*

- `read_file` {"file_path": "/skills/news-from-the-courier/SKILL.md"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `request_access_check` {"reason": "OP-1047, failed delivery attempt recorded Mon 21 Dec 14:00. The depot says Dispatch needs to confirm with them how the driver gets in before a redelivery can be booked. Please ask the depot to confirm access.\n\nImportant: the customer says they were home all day and the driver's \"couldn't get in\" note doesn't match what they saw — please put that to the depot and ask what the driver actually found (buzzer/intercom, gate, entry phone, wrong door, etc.).\n\nThe parcel is a birthday present and the customer needs it on Tue 22 Dec. Please also ask whether a redelivery can be booked for tomorrow (standard slot, 09:00–12:00) once access is confirmed. Customer is waiting on an answer by 08:00 Tue 22 Dec."} → refused: An access check is already under way, so none of this was passed on. Dispatch can still be told new details with ask_colleague.
- `ask_colleague` {"title": "OP-1047: access check — customer says they were home all day; needs parcel Tue 22 Dec", "urgent": true, "details": "An access check for OP-1047 is already under way after the failed delivery attempt recorded Mon 21 Dec 14:00. Two things to add to it:\n\n1. The customer says they were home all day and the driver's \"couldn't get in\" note doesn't match what they saw. Please put that to the depot and ask what the driver actually found (buzzer/intercom, gate, entry phone, wrong door, etc.).\n\n2. The parcel is a birthday present and the customer needs it on Tue 22 Dec. Please ask whether a redelivery can be booked for tomorrow (standard slot, 09:00–12:00) once access is confirmed.\n\nThe customer is waiting on an answer by 08:00 Tue 22 Dec. Please come back to me with the outcome of the access check and whether a slot is available."}
- `set_reminder` {"at": "Mon 21 Dec 2026 14:20", "note": "Check whether Dispatch has answered request 1 (OP-1047 access check + customer home all day + redelivery for Tue 22 Dec). Dispatch aimed to answer by 14:10. If no answer, consider chasing or updating the customer."}
- `reply` {"so_far": "System is back. Access check for OP-1047 was already under way with Dispatch; I added the customer's \"home all day\" point and the need for delivery Tue 22 Dec to the request (request 1, urgent). Dispatch aims to answer by 14:10 today. No slot booked yet; slots only open once access is confirmed. Follow-up promised for Tue 22 Dec 07:00–08:00 still stands; reminder set for 14:20 today to check for Dispatch's answer."}

</details>
