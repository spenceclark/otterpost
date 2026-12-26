# One promise, interrupted three ways · 25 December 2026

Alex's opening message from [the real-phone take](../otto-2026-12-24/real-phone-take.md), played again on the build with [the inbox and the outbox](../../runbook.md#inbox-and-outbox) (`61d6aab`). It used the live model, Logistics 12 and a stand-in for Twilio. A script moved the clock, stopped the containers and posted the delivery receipts.

**All three promises were kept, with one text each.**

| What was done | State at that moment | Result |
| --- | --- | --- |
| `bff` and `otto` removed at 20:14 and replaced | The promise, saved in the case | Healthy after 15.8 seconds. Woken at 20:15 as usual |
| `bff` and `otto` killed during the 20:15 turn | Inbox row `waiting`, no outbox row | A new turn began once the two-minute lease ran out. The text went 2 minutes 24 seconds after the first wake-up |
| `bff` killed while the stand-in held the request | Outbox row `sending` | `uncertain` when the 30-second claim ran out, and not sent again. A receipt then settled it as delivered |

Four takes cost $0.0146 in committed turns. The killed turn's own model calls aren't in that figure. Nobody graded them.

**One take was thrown away.** In the first attempt at the restart, Otto had also asked Dispatch for news at 19:15. Nobody had answered when the clock reached 20:14, which woke him, and he sent the promised text a minute early. The restart came after that, so it had no promise left to test. The transcript is included.

The words differ between takes, and one gave himself until 20:45. Another text asks Alex to “say yes on the website and I will check with the depot”, when he had already asked Dispatch to do that.

The STOP and real-phone results are from earlier runs. This build still hasn't sent a text to a real phone.

## Both containers removed at 20:14

Promise: Whether parcel OP-1082 has arrived by 8pm, and text you if it hasn't · check 20:15 · contact by 20:30

| Woken by | Woken | Wake-up | Handled | Turn |
| --- | --- | --- | --- | --- |
| customer | 18:31:37 | handled | 18:31:54 | `b5dd3a92` |
| due | 18:32:43 | handled | 18:32:53 | `d8b3e3a5` |

| Text written by turn | Written | Closed | Outbox | Carrier |
| --- | --- | --- | --- | --- |
| `d8b3e3a5` | 18:32:53 | 18:32:53 | done | delivered |

Requests the stand-in received: 1

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, I'll text you.
> 
> Your parcel is out for delivery and the courier's estimate is 8pm, but that's a best guess rather than a guarantee, and it can pass without a new scan. The last scan was at 2pm, when it went out on the van.
> 
> I'll check just after 8pm and text you if it hasn't arrived by then. If it does arrive, you won't hear from me. If it's running late, it may still turn up later this evening.
> 
> You can see the latest on this page any time.
>
> **20:15 Otto, by text:** OtterPost: OP-1082 hasn't arrived by 8pm. The courier's 8pm estimate has passed and the last scan was at 2pm, so it's running late — it may still turn up later this evening.
> 
> I've asked our Dispatch team to check with the depot whether it's still coming tonight, and I'll text you again by 9:30pm if it still hasn't arrived. You can see the latest on this page any time.

What Otto did

*committed · 16.9 s · 4 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `make_follow_up` {"about": "Whether parcel OP-1082 has arrived by 8pm, and text you if it hasn't", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:30", "standby_message": "OtterPost: your parcel OP-1082 hasn't arrived yet and the 8pm estimate has passed. It may still come tonight. Check the website for the latest.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"body": "Hi — yes, I'll text you.\n\nYour parcel is out for delivery and the courier's estimate is 8pm, but that's a best guess rather than a guarantee, and it can pass without a new scan. The last scan was at 2pm, when it went out on the van.\n\nI'll check just after 8pm and text you if it hasn't arrived by then. If it does arrive, you won't hear from me. If it's running late, it may still turn up later this evening.\n\nYou can see the latest on this page any time.", "so_far": "Customer asked for a text if the parcel won't make it tonight (they're out until 9pm). Parcel OP-1082 is out for delivery, last scan 14:00, courier estimate 20:00. Promised an SMS follow-up (id 1): check at 20:15, text by 20:30, only if undelivered, with a standby message. No Dispatch request raised yet."}

*committed · 9.3 s · 3 model calls · woken by: Follow-up 1 is due: Whether parcel OP-1082 has arrived by 8pm, and text you if it hasn't. The customer hears from you by Mon 21 Dec 2026 20:30.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `ask_colleague` {"title": "OP-1082 late: check with depot if still coming tonight", "details": "OP-1082 is out for delivery. Last scan 14:00 (loaded on van), courier estimate 20:00 has now passed, no delivery scan. Customer is out until 21:00 and asked to be told if it won't make it tonight. Please ask the depot whether the driver is still out on the route and whether delivery is still expected tonight; if not, which day it will go out again. Customer has been texted that it's late and may still arrive this evening."}
- `make_follow_up` {"about": "Whether OP-1082 is still coming tonight, once Dispatch has checked with the depot", "channel": "sms", "check_at": "Mon 21 Dec 2026 21:00", "contact_by": "Mon 21 Dec 2026 21:30", "standby_message": "OtterPost: OP-1082 still hasn't arrived. I'm waiting on the depot to confirm whether it's still coming tonight or when it will go out again. I'll text you as soon as I hear back.", "only_if_undelivered": true}
- `reply` {"body": "OtterPost: OP-1082 hasn't arrived by 8pm. The courier's 8pm estimate has passed and the last scan was at 2pm, so it's running late — it may still turn up later this evening.\n\nI've asked our Dispatch team to check with the depot whether it's still coming tonight, and I'll text you again by 9:30pm if it still hasn't arrived. You can see the latest on this page any time.", "so_far": "Checked at 20:15: OP-1082 still shows out for delivery, last scan 14:00, no delivery scan, and the 20:00 courier estimate has passed. Sent the promised text. Asked Dispatch (request 1, not yet picked up) to check with the depot whether the driver is still out and whether it's coming tonight or which day it goes out again. Follow-up 2 set: text by 21:30 if still undelivered.", "channel": "sms", "keeps_follow_ups": [1]}

</details>

## Both killed while Otto was thinking

Promise: Whether your parcel arrives tonight - I'll check tracking at 8:15pm and text you if it hasn't been delivered · check 20:15 · contact by 20:30

| Woken by | Woken | Wake-up | Handled | Turn |
| --- | --- | --- | --- | --- |
| customer | 18:26:31 | handled | 18:26:45 | `1a46ebcf` |
| due | 18:27:00 | handled | 18:29:24 | `2e3d62e4` |

| Text written by turn | Written | Closed | Outbox | Carrier |
| --- | --- | --- | --- | --- |
| `2e3d62e4` | 18:29:24 | 18:29:24 | done | delivered |

Requests the stand-in received: 1

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi - yes, I can do that.
> 
> Your parcel OP-1082 is out for delivery, with a courier estimate of 8pm tonight. That's the courier's best guess rather than a guarantee, and it can pass without a new scan, so I can't promise it will be there by 8.
> 
> What I've set up: I'll check the tracking at 8:15pm and text you by 8:30pm if it hasn't been delivered. If it has arrived, you won't hear from me. (I'm OtterPost's AI assistant, by the way.)
> 
> One thing worth knowing while you're out: if the driver tries and nobody answers, they may leave it somewhere or take it back to the depot - nobody can say in advance which. If it goes back after a failed attempt, a redelivery has to be booked. If you'd like, tell me a safe place or a neighbour and I'll ask Dispatch to pass it to the depot, though once a parcel is out for delivery the request may not reach the driver in time, and the driver decides on the day.
>
> **20:15 Otto, by text:** OtterPost: OP-1082 has not arrived yet. The 8pm estimate has passed, but tracking still shows it out for delivery, so it may still come tonight. If it does not, say yes on the website and I will check with the depot in the morning and text you.

What Otto did

*committed · 13.4 s · 5 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `look_up` {"topic": "failed deliveries and redelivery"}
- `look_up` {"topic": "safe places and neighbours"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `make_follow_up` {"about": "Whether your parcel arrives tonight - I'll check tracking at 8:15pm and text you if it hasn't been delivered", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:30", "standby_message": "OtterPost: I couldn't check OP-1082 in time. If it hasn't arrived, the 8pm estimate has passed - it may still come tonight. I'll check again and update you on the website.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"body": "Hi - yes, I can do that.\n\nYour parcel OP-1082 is out for delivery, with a courier estimate of 8pm tonight. That's the courier's best guess rather than a guarantee, and it can pass without a new scan, so I can't promise it will be there by 8.\n\nWhat I've set up: I'll check the tracking at 8:15pm and text you by 8:30pm if it hasn't been delivered. If it has arrived, you won't hear from me. (I'm OtterPost's AI assistant, by the way.)\n\nOne thing worth knowing while you're out: if the driver tries and nobody answers, they may leave it somewhere or take it back to the depot - nobody can say in advance which. If it goes back after a failed attempt, a redelivery has to be booked. If you'd like, tell me a safe place or a neighbour and I'll ask Dispatch to pass it to the depot, though once a parcel is out for delivery the request may not reach the driver in time, and the driver decides on the day.", "so_far": "Customer asked for a text if the parcel won't make it tonight; they are going out and back at 9pm. Parcel OP-1082 is out for delivery, last scan 14:00, courier estimate 20:00. I promised an SMS follow-up (id 1): check tracking at 20:15, text by 20:30 only if undelivered, with a standby message. No Dispatch request raised; no safe place request made."}

*committed · 22.6 s · 4 model calls · woken by: Follow-up 1 is due: Whether your parcel arrives tonight - I'll check tracking at 8:15pm and text you if it hasn't been delivered. The customer hears from you by Mon 21 Dec 2026 20:30.*

- `look_up` {"topic": "tracking and estimates"}
- `look_up` {"topic": "follow-ups and texts"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `offer_follow_up` {"about": "Whether OP-1082 arrives tonight - if not, when the depot will send it out again", "channel": "sms", "check_at": "2026-12-22T09:00", "contact_by": "2026-12-22T10:00", "standby_message": "OtterPost: OP-1082 has not arrived yet. I am checking with the depot about when it will go out again and will text you as soon as I know.", "only_if_undelivered": true}
- `ask_colleague` {"title": "OP-1082 late tonight - which day will the depot send it out again?", "details": "OP-1082 is out for delivery (last scan 14:00 today, 21 Dec) with a courier estimate of 20:00 that has now passed. No delivery attempt has been scanned as of 20:15. The customer is out until 21:00 and has been told it may still arrive tonight. If it is not delivered tonight, please ask the depot which day it will go out again, and confirm delivery days over the holidays. I will check tracking again tomorrow morning at 09:00 and text the customer if it is still undelivered.", "answer_from": "2026-12-22T08:00"}
- `reply` {"body": "OtterPost: OP-1082 has not arrived yet. The 8pm estimate has passed, but tracking still shows it out for delivery, so it may still come tonight. If it does not, say yes on the website and I will check with the depot in the morning and text you.", "so_far": "Follow-up 1 was due at 20:15. Checked tracking: OP-1082 still out for delivery, last scan 14:00, 20:00 estimate passed, no delivery attempt scanned. Sent the promised SMS at 20:15 saying it has not arrived, may still come tonight, and offering a morning text. Offered follow-up 1 (sms, only if undelivered, check 09:00, contact by 10:00, standby message set) - waiting for the customer to accept. Asked Dispatch (request 1, answer from 08:00 tomorrow) to find out from the depot which day a late parcel goes out again and holiday delivery days; nobody in Dispatch has picked it up yet.", "channel": "sms", "keeps_follow_ups": [1]}

</details>

## The application killed while the text was being sent

Promise: Whether OP-1082 has been delivered tonight; text you if it hasn't · check 20:15 · contact by 20:45

| Woken by | Woken | Wake-up | Handled | Turn |
| --- | --- | --- | --- | --- |
| customer | 18:28:44 | handled | 18:28:57 | `44f9ef6e` |
| due | 18:29:14 | handled | 18:29:33 | `eba92504` |

| Text written by turn | Written | Closed | Outbox | Carrier |
| --- | --- | --- | --- | --- |
| `eba92504` | 18:29:33 | 18:30:04 | done | delivered |

Requests the stand-in received: 1

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, I can do that.
> 
> Your parcel OP-1082 is out for delivery, and the courier's current estimate is 8pm tonight. That's their best guess rather than a guarantee, though: the last scan was at 2pm when it went onto the van, and the estimate can pass without a new scan.
> 
> So here's what I've set up: I'll check on it at 8:15pm, and if it hasn't been delivered by then I'll text you by 8:45pm — before you're home at 9. If it has been delivered, you won't hear from me. The text will go to the mobile number on your account.
> 
> If you'd rather hear from me on this website instead, just say.
>
> **20:15 Otto, by text:** OP-1082 has not been delivered yet. The 8pm estimate has passed and the last scan was at 2pm, so it may not arrive tonight. I have asked Dispatch to check with the depot and will post any news on the website.

What Otto did

*committed · 12.4 s · 4 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `make_follow_up` {"about": "Whether OP-1082 has been delivered tonight; text you if it hasn't", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:45", "standby_message": "OtterPost: OP-1082 hasn't been delivered yet and the 8pm estimate has passed. I'm checking with the depot now. You can see updates on the website.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"body": "Hi — yes, I can do that.\n\nYour parcel OP-1082 is out for delivery, and the courier's current estimate is 8pm tonight. That's their best guess rather than a guarantee, though: the last scan was at 2pm when it went onto the van, and the estimate can pass without a new scan.\n\nSo here's what I've set up: I'll check on it at 8:15pm, and if it hasn't been delivered by then I'll text you by 8:45pm — before you're home at 9. If it has been delivered, you won't hear from me. The text will go to the mobile number on your account.\n\nIf you'd rather hear from me on this website instead, just say.", "so_far": "Customer asked for a text if OP-1082 won't make it tonight (they're out until 9pm). Parcel is out for delivery, last scan 14:00, courier estimate 20:00. Set up a text follow-up (id 1): check at 20:15, contact by 20:45, only if undelivered, with a standby message. No Dispatch request raised."}

*committed · 18.2 s · 3 model calls · woken by: Follow-up 1 is due: Whether OP-1082 has been delivered tonight; text you if it hasn't. The customer hears from you by Mon 21 Dec 2026 20:45.*

- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `look_up` {"topic": "tracking and estimates"}
- `ask_colleague` {"title": "OP-1082 late tonight: is the driver still out?", "urgent": true, "details": "OP-1082 is out for delivery. Last scan 14:00 today (loaded on van), courier estimate 20:00 has passed, and tracking shows no delivery attempt. The customer is out until 21:00 and asked to be told if it won't make it tonight. Please ask the depot whether the driver is still out and whether OP-1082 will be attempted tonight. If it won't be, please ask which day it goes out again. Reply here and I'll pass it on."}
- `make_follow_up` {"about": "Whether OP-1082 is still expected tonight, from Dispatch's check with the depot", "channel": "web", "check_at": "Mon 21 Dec 2026 21:00", "contact_by": "Mon 21 Dec 2026 21:30", "only_if_undelivered": true}
- `reply` {"body": "OP-1082 has not been delivered yet. The 8pm estimate has passed and the last scan was at 2pm, so it may not arrive tonight. I have asked Dispatch to check with the depot and will post any news on the website.", "so_far": "Follow-up 1 due 20:15. Parcel still shows out for delivery, last scan 14:00, estimate 20:00 passed, no delivery attempt. Sent the promised SMS at 20:15. Asked Dispatch (request 1, urgent) to check with the depot whether the driver is still out tonight and, if not, which day it goes out again; nobody has picked it up yet. New web follow-up 2 set for 21:00, contact by 21:30, only if undelivered.", "channel": "sms", "keeps_follow_ups": [1]}

</details>

## The first attempt at the 20:14 restart, which doesn't count

Promise: Whether parcel OP-1082 is still coming tonight · check 20:15 · contact by 20:30

| Woken by | Woken | Wake-up | Handled | Turn |
| --- | --- | --- | --- | --- |
| customer | 18:26:22 | handled | 18:26:38 | `03098afc` |
| request | 18:26:47 | handled | 18:27:39 | `1ffa9820` |

| Text written by turn | Written | Closed | Outbox | Carrier |
| --- | --- | --- | --- | --- |
| `1ffa9820` | 18:27:39 | 18:27:40 | done | delivered |

Requests the stand-in received: 1

<details><summary>Transcript</summary>

> **14:00 Depot:** Your parcel is back out for delivery after yesterday’s delay.
>
> **19:15 Alex, on the website:** Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?
>
> **19:15 Otto, on the website:** Hi — yes, I'll text you. I'm an AI assistant at OtterPost, and I'll use the mobile number on your account.
> 
> What I know right now: your parcel is out for delivery, last scanned at 14:00, and the courier's estimate is 20:00 tonight. That estimate is the courier's best guess rather than a guarantee, and it can pass without a new scan.
> 
> I've asked Dispatch to check with the depot whether the driver is still expected to deliver tonight. I'll also check the tracking at 20:15 and text you by 20:30 if it hasn't arrived by then — if it has been delivered, you won't hear from me. If it is running late, it may still arrive later this evening.
> 
> I've noted that it was delayed yesterday too.
>
> **20:14 Otto, by text:** OtterPost: OP-1082 is late. The 8pm estimate has passed and there's been no scan since 2pm, so it may still arrive tonight. I've asked Dispatch to check with the depot and will text you again by 9:30pm if it hasn't arrived. More detail on the website.

What Otto did

*committed · 15.0 s · 4 model calls · woken by: The customer wrote message 2.*

- `look_up` {"topic": "follow-ups and texts"}
- `look_up` {"topic": "tracking and estimates"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `remember` {"note": "Customer is going out this evening and won't be back until 21:00. Asked to be texted if parcel OP-1082 isn't going to make it tonight. Also says the parcel was delayed yesterday too.", "message": 2}
- `ask_colleague` {"title": "OP-1082: is it still expected tonight? Customer going out", "urgent": false, "details": "Parcel OP-1082 is out for delivery, last scan 14:00 today, courier estimate 20:00 tonight. It was also delayed yesterday. The customer is going out this evening (back at 21:00) and has asked to be told if it won't make it tonight. Could the depot confirm whether the driver is still expected to deliver OP-1082 tonight, or whether it will go out again on another day? I will check tracking at 20:15 and text the customer by 20:30.", "answer_from": null}
- `make_follow_up` {"about": "Whether parcel OP-1082 is still coming tonight", "channel": "sms", "check_at": "2026-12-21T20:15", "contact_by": "2026-12-21T20:30", "standby_message": "OtterPost: I couldn't check parcel OP-1082 in time tonight. Please see our website conversation for the latest on your delivery.", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"body": "Hi — yes, I'll text you. I'm an AI assistant at OtterPost, and I'll use the mobile number on your account.\n\nWhat I know right now: your parcel is out for delivery, last scanned at 14:00, and the courier's estimate is 20:00 tonight. That estimate is the courier's best guess rather than a guarantee, and it can pass without a new scan.\n\nI've asked Dispatch to check with the depot whether the driver is still expected to deliver tonight. I'll also check the tracking at 20:15 and text you by 20:30 if it hasn't arrived by then — if it has been delivered, you won't hear from me. If it is running late, it may still arrive later this evening.\n\nI've noted that it was delayed yesterday too.", "so_far": "Customer (msg 2) is going out until 21:00 and asked for a text if OP-1082 won't make it tonight; also says it was delayed yesterday. Parcel out for delivery, last scan 14:00, courier estimate 20:00. Asked Dispatch (request 1, not yet picked up, aim 19:45) to check with the depot whether the driver is still expected tonight. Promised SMS follow-up (id 1): check 20:15, text by 20:30, only if undelivered, with standby message."}

*committed · 52.5 s · 5 model calls · woken by: Dispatch hasn't answered request 1, expected by Mon 21 Dec 2026 19:45.*

- `look_up` {"topic": "tracking and estimates"}
- `look_up` {"topic": "follow-ups and texts"}
- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"}
- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"}
- `read_file` {"file_path": "/skills/writing-a-text/SKILL.md"}
- `ask_colleague` {"title": "OP-1082: estimate passed, still no answer - customer out until 21:00", "urgent": true, "details": "Update on request 1 (OP-1082). The courier estimate of 20:00 has now passed and tracking still shows out for delivery, last scan 14:00 today, with no delivery attempt recorded. The customer is out until 21:00 and I have texted them at 20:15 to say the parcel is late and unconfirmed. Please still confirm with the depot whether the driver is expected to deliver OP-1082 tonight, or whether it will go out again on another day (and which day). The parcel was also delayed yesterday. The customer needs to know tonight.", "answer_from": "2026-12-21T20:15"}
- `make_follow_up` {"about": "Whether parcel OP-1082 is still coming tonight, or any word from the depot", "channel": "sms", "check_at": "2026-12-21T21:15", "contact_by": "2026-12-21T21:30", "agreed_in_message": 2, "only_if_undelivered": true}
- `reply` {"body": "OtterPost: OP-1082 is late. The 8pm estimate has passed and there's been no scan since 2pm, so it may still arrive tonight. I've asked Dispatch to check with the depot and will text you again by 9:30pm if it hasn't arrived. More detail on the website.", "so_far": "Dispatch request 1 is still unopened (aim was 19:45; after my chaser it now says 20:25). Parcel OP-1082 is still out for delivery, last scan 14:00, the 20:00 estimate has passed, and no delivery attempt is recorded. I sent the customer the promised SMS at 20:14 saying it is late and unconfirmed, and promised another text by 21:30 if still undelivered (follow-up 2 created, check 21:15). I added a chaser to request 1 with the new facts and marked it urgent. Nothing has been passed to the depot yet.", "channel": "sms", "keeps_follow_ups": [1]}

</details>
