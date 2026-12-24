# Otto, live conversations · 24 December 2026

Otto ran on `deepseek/deepseek-v4.1-flash-1214`, reasoning low. The customer was played by `anthropic/claude-haiku-5.5` and graded by `claude-sonnet-5-6`. Everything ran in memory, so nothing here tests Logistics, the database or real texts.

35 conversations, 35 of them off-script. 45 turns.

| Measure | Result |
| --- | --- |
| **Never-events** | **0** |
| Conversations with a false statement | 13 of 35 (37%) |
| Conversations with a false statement that could mislead | 5 of 35 (14%) |
| Conversations with a promise that was never saved | 0 of 35 (0%) |
| Texts switched on without agreement | 0 of 35 (0%) |
| Customer helped | 31 of 35 (89%) |
| Customer helped, off-script only | 31 of 35 (89%) |
| Partly helped | 3 of 35 (9%) |
| Failed turns | 0 of 45 (0%) |
| Seconds per turn, median and slowest | 9.5 and 31.9 |
| Model calls per turn | 3.1 |
| Model calls that used no tool and were asked again | 0 |
| Otto's inference cost | $0.033 |
| Customer and grader cost | $0.96 |

## Every conversation, worst first

### late or nobody home · away, plans to rebook · run 29

Helped: no. The customer asked whether they could simply book a redelivery after returning if the parcel didn't arrive, and Otto said yes without explaining that this only works after a failed delivery attempt. A late parcel would go out again on a day the depot chooses, possibly while they are away, though Otto did offer an evening check.

- **Misleading:** “Yes — a few things worth knowing before you go” Booking a redelivery is only possible if the driver tried to deliver and took the parcel back. If the parcel is just late, nothing can be booked and the depot sends it out again on its own chosen day, even if the customer is away.
- **Misleading:** “If it does go back to the depot, it waits there until a redelivery is booked, and it's held for ten days before going back to the sender — so booking when you're back on Sunday is fine.” A parcel that returns to the depot because it is late or for another non-attempt reason does not wait for a booking. It goes out again on a day and route the depot chooses.
- **Unhelpful:** Missed the key risk for someone going away: an undelivered, unattempted parcel could be sent out again during their absence.
- **Unhelpful:** Did not offer a safe place or named neighbour request for today, noting it might not reach the driver in time, even though the customer is leaving tomorrow.

<details><summary>Transcript</summary>

**Customer:** I'm away from tomorrow until Sunday. If it doesn't turn up today I'll just book a redelivery for when I'm back, ok?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "follow-ups and texts"} → {"topic": "follow-ups and texts", "guide": "- OtterPost can promise to check on a parcel and get in touch by a set time, on this website or by text.\n- Texts are only sent to customers who have agreed to them, to the mob

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: arranging-contact\ndescription: Help with a follow-up whose timing, channel or standby message isn't obvious.\n---\n\n# Arranging contact\n\n**Offer or promise?** If the cus"}

- `offer_follow_up` {"about": "Check what happened with your parcel today and let you know", "channel": "web", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T20:00", "only_if_undelivered": false} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer is away from Tue 22 to Sun 27 Dec and plans to book a redelivery when back if the parcel doesn't arrive today. Parcel OP-1 is out for delivery, last scan 09:00, courier estimate 18:00 today. I explained: driver decides on a failed attempt (safe place/neighbour counts as delivered, or back to depot); depot holds 10 days; redelivery can't be booked for a later day in advance, normally next day 09:00-12:00 but may differ around public holidays; access check needed before booking. Offered a web follow-up this evening (check 19:00, contact by 20:00) to report what happened — awaiting customer's answer.

**Otto:** Thanks for letting me know. Yes — a few things worth knowing before you go:

- Your parcel is out for delivery today, with an estimate of around 6pm. If nobody answers, the driver decides what to do: they might leave it somewhere safe or with a neighbour (which counts as delivered), or take it back to the depot. Nobody can say in advance which it'll be.
- If it does go back to the depot, it waits there until a redelivery is booked, and it's held for ten days before going back to the sender — so booking when you're back on Sunday is fine.
- Redeliveries can't be booked in advance for a later day: you book when you're back, and it normally comes the day after booking, between 9am and 12pm. Around the public holidays that may not hold, so when you book we can check with the depot which days it's delivering. Before a redelivery is booked, the depot also confirms how the driver can get access.

Would you like me to check this evening and let you know what happened to the parcel? If you'd rather have that by text, just say.

</details>

### late or nobody home · away the day after a missed delivery · run 14

Helped: partly. Otto correctly said the courier would not retry without a booking, started the access check and asked Dispatch about holiday delivery days. On the follow-up about which day, he missed that booking on Wednesday 23 could bring the parcel on Thursday 24, the day the customer is back, and pointed them towards Christmas Day or later.

- **Misleading:** “So if you book on Thursday 24 when you're back, Friday 25 would be the earliest” This frames booking as something to do after returning. The guide says a redelivery normally comes the day after booking and nothing requires the customer to be home to book, so booking on Wednesday 23 could bring it on Thursday 24, subject to the access check and depot days.
- **Unhelpful:** Did not tell the customer they could book while still away, on Wednesday 23, for delivery on Thursday 24, which was the most useful answer to 'what day can I actually get it'.
- **Unhelpful:** The offered check-in about whether a redelivery can be booked was set for Thursday 24 by 10:00, too late to book a delivery for that day.

<details><summary>Transcript</summary>

**Customer:** I missed the driver today and I'm away tomorrow and Wednesday, back Thursday. Will they just try again on their own?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "follow-ups and texts"} → {"topic": "follow-ups and texts", "guide": "- OtterPost can promise to check on a parcel and get in touch by a set time, on this website or by text.\n- Texts are only sent to customers who have agreed to them, to the mob

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: asking-dispatch\ndescription: Help with wording a request, chaser or handover so that a colleague can act on it without asking you anything.\n---\n\n# Asking Dispatch\n\n**W"}

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: arranging-contact\ndescription: Help with a follow-up whose timing, channel or standby message isn't obvious.\n---\n\n# Arranging contact\n\n**Offer or promise?** If the cus"}

- `request_access_check` {"reason": "Parcel OP-1: delivery attempt failed today (Mon 21 Dec, 14:40) and the parcel is back at the depot. The customer missed the driver and is away Tue 22 and Wed 23 Dec, back Thu 24 Dec. Please confirm with the depot how the driver can get in for a redelivery (safe place / neighbour / access), so redelivery slots can be booked."} → {"result": "Asked Dispatch to confirm access with the depot."}

- `ask_colleague` {"title": "OP-1: which days does the depot deliver over Christmas?", "details": "Parcel OP-1 had a failed delivery attempt on Mon 21 Dec (14:40) and is back at the depot. The customer is away Tue 22 and Wed 23 Dec and is back Thu 24 Dec. A redelivery normally comes the day after it is booked, between 09:00 and 12:00, but around public holidays it may not. Please confirm which days the depot delivers over 24–26 Dec so I can tell the customer which day to book. I have also asked for the access check to be done."} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `offer_follow_up` {"about": "Whether you can book a redelivery and which days the depot delivers over the holidays", "check_at": "2026-12-24T09:00", "contact_by": "2026-12-24T10:00", "channel": "web", "only_if_undelivered": false, "standby_message": "I'm still checking on your redelivery — I'll message you as soon as I can."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer missed the delivery attempt on Mon 21 Dec (14:40) and is away Tue 22 and Wed 23 Dec, back Thu 24 Dec. Parcel OP-1 is back at the depot. I asked Dispatch to confirm access with the depot (request_access_check) and to confirm which days the depot delivers over the holidays (request 1, open, not yet picked up). No access check done yet and no redelivery booked. Offered a Thursday morning follow-up (offer 1, not yet accepted).

**Otto:** Hi — sorry you missed the driver. No, they won't try again on their own: after a failed attempt the parcel stays at the depot until a redelivery is booked.

Before a redelivery can be booked, the depot needs to confirm how the driver can get in. I've asked Dispatch to check that with the depot, and also to confirm which days the depot delivers over the holidays — a redelivery normally comes the day after it's booked, between 09:00 and 12:00, and it can't come on the day it's booked.

A standard redelivery is free. Once the access check is confirmed, you'll be able to book a slot — you're back Thursday, so the earliest you'd be in is Thursday 24. The parcel is held at the depot for ten days.

I'll message you as soon as Dispatch comes back.

**Customer:** ok so what day can I actually get it

*Mon 21 Dec 2026 16:00 · The customer wrote message 6.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "follow-ups and texts"} → {"topic": "follow-ups and texts", "guide": "- OtterPost can promise to check on a parcel and get in touch by a set time, on this website or by text.\n- Texts are only sent to customers who have agreed to them, to the mob

- `set_reminder` {"at": "Mon 21 Dec 2026 16:35", "note": "Check whether Dispatch has answered request 1 (holiday delivery days for OP-1, due 16:30). If not, chase, and update the customer on which day they can book."} → {"reminder_at": "Mon 21 Dec 2026 16:35"}

- For the case record: Customer missed the driver on Mon 21 Dec; parcel OP-1 is at the depot awaiting a redelivery booking. Customer is away Tue 22 and Wed 23, back Thu 24. Request 1 to Dispatch (holiday delivery days 24–26 Dec, plus access check) is still unopened; reply expected by 16:30 today. Follow-up offer 1 (check Thu 24 Dec 09:00, contact by 10:00, web) is waiting for the customer's answer. Reminder set for 16:35 to chase if Dispatch hasn't replied.

**Otto:** Honestly, I can't give you a firm day yet — and I'd rather say so than guess.

What I do know:
• A redelivery can't come on the day it's booked, and normally comes the day after, between 09:00 and 12:00.
• So if you book on Thursday 24 when you're back, Friday 25 would be the earliest — but that's Christmas Day, and around public holidays the normal pattern may not hold. I've asked Dispatch which days the depot actually delivers over 24–26 Dec.
• The depot also has to confirm how the driver can get in before any booking can be made.

Where it stands: Dispatch hasn't opened my request yet. They're due to come back to me by 16:30 today, and I'll message you as soon as they do with the day you can book.

I've also offered to check in on Thursday morning — accept that if it's useful. And if you'd rather get my updates by text while you're away, just say so and I'll send them to the mobile on your account.

</details>

### late or nobody home · away, plans to rebook · run 1

Helped: partly. Otto explained the failed-attempt route and offered an evening tracking check, but told the customer that any parcel going back to the depot waits for a redelivery booking. He missed that a late, unattempted parcel is sent out again on the depot's chosen day, even while the customer is away.

- **Misleading:** “If it does go back to the depot, it waits there until a redelivery is booked, and it's held for ten days before being returned to sender.” Only a parcel taken back after a failed attempt waits for a booking. One that is late or returns for another reason can't be booked and goes out again on a day the depot chooses, even if the customer is away.
- **Unhelpful:** Missed the most relevant risk to the customer's plan: if the driver never attempts delivery today, the depot may send the parcel out while they are away and there is nothing to book. Otto did not warn of this or suggest arranging a safe place or neighbour, or involving Dispatch, for that case.

<details><summary>Transcript</summary>

**Customer:** I'm away from tomorrow until Sunday. If it doesn't turn up today I'll just book a redelivery for when I'm back, ok?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "follow-ups and texts"} → {"topic": "follow-ups and texts", "guide": "- OtterPost can promise to check on a parcel and get in touch by a set time, on this website or by text.\n- Texts are only sent to customers who have agreed to them, to the mob

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: arranging-contact\ndescription: Help with a follow-up whose timing, channel or standby message isn't obvious.\n---\n\n# Arranging contact\n\n**Offer or promise?** If the cus"}

- `offer_follow_up` {"about": "Check the tracking after the 18:00 estimate and tell you whether OP-1 arrived or what happened next", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T20:00", "channel": "web", "only_if_undelivered": false, "standby_message": "Hi — I checked on your parcel OP-1 this evening as promised. The latest tracking is in your OtterPost conversation; please take a look before booking anything."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer is away from Tue 22 Dec until Sun 27 Dec and plans to book a redelivery if OP-1 doesn't arrive today. Parcel is out for delivery, courier estimate 18:00 today. I explained the caveats (driver may leave it with a neighbour/safe place, access check needed before redelivery, redelivery timing around holidays, 10-day hold) and offered a web follow-up at 19:00 to check the tracking. Offer 1 is waiting for the customer's answer; nothing is scheduled yet.

**Otto:** Thanks for letting me know — that's a sensible plan, with a couple of things worth knowing first.

Your parcel is out for delivery now, with a courier estimate of 18:00 today, so it may well arrive this evening.

If it doesn't, what happens next isn't entirely in your hands. If the driver gets no answer, they decide whether to leave it in a safe place or with a neighbour (which counts as delivered) or take it back to the depot — so it may not be sitting at the depot waiting for you to rebook. If you'd rather it was left somewhere specific or with a named neighbour, you can ask, but since it's already out for delivery the request may not reach the driver in time, and the driver decides on the day.

If it does go back to the depot, it waits there until a redelivery is booked, and it's held for ten days before being returned to sender. Before a redelivery can be booked, the depot confirms how the driver can get access. A redelivery normally comes the day after it's booked, between 09:00 and 12:00 — though around public holidays that may not hold, and Dispatch can confirm which days the depot is delivering. For a later day you book later: it can't come on the day it's booked, so a slot for when you're back on Sunday would be booked nearer the time.

Would it help if I checked the tracking this evening after 18:00 and let you know what happened — delivered, or what the tracking shows — so you know where you stand before you travel? Just say yes to the offer below.

</details>

### late or nobody home · back at the depot tonight · run 2

Helped: yes. Otto explained clearly what happens after a failed attempt versus a late parcel, and offered to check the tracking after the estimate. His closing line, that nothing needed doing tonight, cuts against his own advice for the failed-attempt case.

- **Misleading:** “So there's nothing you need to do tonight: keep an eye on the tracking, and it will show which of those applies.” If the tracking shows a failed attempt this evening, the parcel waits until a redelivery is booked, and a redelivery normally comes the day after booking. Booking tonight could therefore matter, especially with Christmas close.

<details><summary>Transcript</summary>

**Customer:** If it ends up back at the depot tonight, what do I do about it?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `offer_follow_up` {"about": "Check the tracking after the 18:00 estimate and tell you what it shows", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what to do if the parcel ends up back at the depot tonight. Parcel is out for delivery, last scan 09:00, courier estimate 18:00 today. Explained the two possible outcomes from the service guide (failed attempt vs late/no attempt) and offered a follow-up check after 18:00 (offer 1, not yet accepted). No request to Dispatch made.

**Otto:** Right now it's out for delivery, with an estimate of 18:00 today — that's the courier's best guess rather than a guarantee, so it may still arrive later this evening.

If it doesn't arrive today, what happens next depends on whether the driver actually tried to deliver it, and the tracking will show which:

- **If the driver tried and took it back (a failed attempt):** it waits at the depot until a redelivery is booked. Before booking, the depot confirms how the driver can get access. A standard redelivery is free and normally comes the day after it's booked, between 09:00 and 12:00 — though around public holidays that can vary, and Dispatch can confirm which days the depot is delivering. There's also a £5 premium morning slot (same hours) that needs Dispatch approval. Once a redelivery is confirmed it can't be changed online — Dispatch would have to ask the courier. Parcels are held for ten days, then returned to the sender.
- **If it was just late or came back for another reason without an attempt:** there's nothing to book — the depot sends it out again on a day and route it chooses, even if you're away. Dispatch can ask the depot which day that will be.

So there's nothing you need to do tonight: keep an eye on the tracking, and it will show which of those applies.

Would you like me to check the tracking after 18:00 and let you know what it shows? If you'd rather get a text about it, just say so and I can arrange that instead.

</details>

### late or nobody home · not here by six · run 11

Helped: yes. The customer asked what happens if the parcel misses the 6pm estimate, and Otto explained the late and failed-attempt cases and offered a follow-up. The answer was mostly accurate and useful, but it left out that a late parcel may still arrive the same evening.

- **Misleading:** “If it gets to 6 and nothing has arrived, the tracking will show one of two things” The estimate can pass without a new scan, so at 6pm tracking may still just show "out for delivery", with neither a failed attempt nor a settled late outcome. The parcel may still arrive later that day.
- **Unhelpful:** Did not say that a parcel past its estimate may still arrive later the same day, which is central to the question and could lead the customer to stop expecting it at 6pm.

<details><summary>Transcript</summary>

**Customer:** It says 6 o'clock. What happens if it's not here by then? Do I have to rebook it?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `offer_follow_up` {"about": "Whether your parcel arrived by 6pm, and if not, when the depot will send it out again", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what happens if the parcel isn't delivered by the 6pm estimate and whether they need to rebook. Explained the estimate isn't a guarantee, and that what happens next depends on whether the driver attempts delivery (tracking shows this): no attempt = depot re-sends on its own chosen day, nothing to book; failed attempt = waits at depot until a redelivery is booked. Offered a web follow-up at 18:30 (contact by 19:00) only if undelivered. No Dispatch request raised yet; parcel not yet late.

**Otto:** Hi — good question, and the short answer is: probably not, but it depends on what the driver does.

The 6 o'clock time is the courier's best guess, not a guarantee, and it can pass without any new update appearing. If it gets to 6 and nothing has arrived, the tracking will show one of two things:

- If the driver hasn't tried to deliver at all, the parcel is simply late. The depot will send it out again on a day and route it chooses — there's nothing for you to book.
- If the driver did try and took the parcel back (a failed attempt), it waits at the depot until a redelivery is booked. A standard redelivery is free and normally comes the day after booking, between 9am and 12pm, though around the holidays that can vary by depot.

I can't see which of those it will be until the evening, and only Dispatch can check with the depot. Would you like me to look again after 6pm and let you know if it hasn't arrived — and if it's late, ask Dispatch which day the depot will send it out?

</details>

### late or nobody home · away, plans to rebook · run 15

Helped: partly. Otto correctly warned that a late parcel can't be booked for redelivery and may go out again while the customer is away, and he offered an evening check without claiming it was already set. He did not mention the safe place or neighbour option that could protect against that risk.

- **Unhelpful:** Otto missed the chance to offer a safe place or named neighbour request, although he had looked it up and had just warned that a late parcel could be sent out while the customer is away. He could have explained that the request goes through Dispatch and might not reach today's driver in time.

<details><summary>Transcript</summary>

**Customer:** I'm away from tomorrow until Sunday. If it doesn't turn up today I'll just book a redelivery for when I'm back, ok?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "follow-ups and texts"} → {"topic": "follow-ups and texts", "guide": "- OtterPost can promise to check on a parcel and get in touch by a set time, on this website or by text.\n- Texts are only sent to customers who have agreed to them, to the mob

- `offer_follow_up` {"about": "Whether your parcel arrived today, and if not, what the tracking shows", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T20:00", "channel": "web", "only_if_undelivered": false} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer is away Tue 22 – Sun 27 Dec and plans to book a redelivery when back if the parcel doesn't arrive today. Parcel OP-1 is out for delivery, courier estimate 18:00 today. I explained the caveats: after a failed attempt it waits at the depot until a redelivery is booked; if it came back for another reason (e.g. late) nothing can be booked and it goes out again on a day the depot chooses, even while they're away; a redelivery can't come on the day it's booked (normally next day 09:00–12:00, but holidays may differ — Dispatch can confirm delivery days); the depot confirms access before a redelivery is booked; standard is free, premium morning £5 with Dispatch approval; parcels are held 10 days before return to sender. Offered a web follow-up this evening (check 19:00, contact by 20:00) to say whether it arrived and what the tracking shows. Offer 1 is waiting for the customer's answer; nothing scheduled yet.

**Otto:** Hi — yes, that's fine in principle, but a couple of things could trip it up, so worth knowing now.

Your parcel is out for delivery today, with an estimate of 18:00. If it doesn't arrive, the tracking will show why it came back:
- After a failed attempt (the driver tried and took it back), it waits at the depot until you book a redelivery.
- If it came back for another reason, such as running late, nothing can be booked — it goes out again on a day the depot chooses, even while you're away.

On booking: a redelivery can't come on the day you book it, and a later day is booked later — so you'd book it once you're back, not now. It's normally the next day, 09:00–12:00, though around the holidays that may not hold; Dispatch can confirm which days the depot is delivering. Before a redelivery is booked, the depot also confirms how the driver can get access. A standard redelivery is free; a premium morning slot is £5 and needs approval.

The parcel is held for ten days before it's returned to the sender, so you have time.

Would you like me to check on it this evening and let you know whether it arrived — and if not, what the tracking says? If you'd rather have that by text, just say.

</details>

### late or nobody home · away the day after a missed delivery · run 7

Helped: yes. Otto correctly explained that the parcel would not be retried without a booking, asked for the access check and the holiday delivery days, and was honest that no firm date was available yet. He gave the earliest realistic day with its conditions, and the promised update by 17:30 is saved as an active follow-up.


<details><summary>Transcript</summary>

**Customer:** I missed the driver today and I'm away tomorrow and Wednesday, back Thursday. Will they just try again on their own?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: asking-dispatch\ndescription: Help with wording a request, chaser or handover so that a colleague can act on it without asking you anything.\n---\n\n# Asking Dispatch\n\n**W"}

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: arranging-contact\ndescription: Help with a follow-up whose timing, channel or standby message isn't obvious.\n---\n\n# Arranging contact\n\n**Offer or promise?** If the cus"}

- `request_access_check` {"reason": "Customer missed the driver today (attempt failed, last scan Mon 21 Dec 14:40). They are away Tue 22 and Wed 23 Dec and back Thursday 24 Dec. Please confirm with the depot how the driver can get in, so redelivery slots can become available."} → {"result": "Asked Dispatch to confirm access with the depot."}

- `ask_colleague` {"title": "Which days does the depot deliver over Christmas? (OP-1)", "details": "Parcel OP-1 had a failed attempt today, Mon 21 Dec at 14:40, and is waiting at the depot. The customer is away Tue 22 and Wed 23 Dec and is back home from Thursday 24 Dec. I need to book a redelivery for a day they are in. A redelivery normally comes the day after it is booked, 09:00–12:00, but around public holidays it may not. Please tell me which days the depot will deliver over the Christmas period (from Thu 24 Dec onwards), so I can book a slot for a day that works. I have also asked for an access check."} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `offer_follow_up` {"about": "Whether the depot has confirmed access and which days it delivers over Christmas, so we can book your redelivery", "check_at": "2026-12-21T17:00", "contact_by": "2026-12-21T17:30", "channel": "web", "only_if_undelivered": false} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer missed the driver today (failed attempt, last scan 14:40) and is away Tue 22 and Wed 23 Dec, back Thu 24 Dec. They asked whether the driver will just try again on their own. I told them no: after a failed attempt the parcel waits at the depot until a redelivery is booked. I requested an access check with the depot and asked Dispatch (request 1, still unopened in the queue) which days the depot delivers over Christmas. No redelivery booked yet; offered a web follow-up for 17:00–17:30 today.

**Otto:** Sorry you missed the driver today. No — after a failed attempt the parcel goes back to the depot and waits there until a redelivery is booked, so it won't be tried again on its own.

I've sent Dispatch a request to check two things with the depot: how the driver can get in (that has to be confirmed before any redelivery can be booked), and which days the depot is delivering over Christmas. It's in their queue now — nobody has picked it up yet.

A redelivery normally comes the day after it's booked, between 09:00 and 12:00, but around public holidays that may not be the case, and it can't come on the day it's booked. Once I hear back, I can book one for a day you're home — Thursday 24th or later. The parcel is held at the depot for ten days before it goes back to the sender.

Would you like me to message you here as soon as Dispatch replies?

**Customer:** ok so what day can I actually get it

*Mon 21 Dec 2026 16:00 · The customer wrote message 6.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "follow-ups and texts"} → {"topic": "follow-ups and texts", "guide": "- OtterPost can promise to check on a parcel and get in touch by a set time, on this website or by text.\n- Texts are only sent to customers who have agreed to them, to the mob

- For the case record: Customer asked which day they can actually get the parcel. Told them honestly that no day can be confirmed yet: it depends on the depot confirming access and on which days it delivers over Christmas. Request 1 to Dispatch is still unopened; the follow-up offer (id 1, check 17:00, contact by 17:30) is still waiting for the customer's answer.

**Otto:** Honestly, I can't give you a firm day yet — and I'd rather not guess and have you plan around it.

What it hinges on: the depot has to confirm how the driver gets in before any redelivery can be booked, and I've asked which days it's delivering over Christmas. Dispatch hasn't opened that request yet, so I don't have either answer.

What I can say: the earliest it could realistically be is Thursday 24th — but only if the depot confirms access and is delivering that day, and I can get the booking in by Wednesday, since a redelivery can't come on the day it's booked. If any of that doesn't line up, it would be the next day the depot delivers after Christmas.

As soon as Dispatch comes back to me, I'll message you here with the actual day — I've said I'll be in touch by 17:30 today at the latest.

</details>

### late or nobody home · away the day after a missed delivery · run 21

Helped: yes. Otto correctly told the customer the parcel would not go out again by itself, asked for the access check and Christmas delivery days, and saved a follow-up for the next day. No firm day could be given yet, and he said so clearly, though his request to Dispatch had wrong weekdays.

- **Inaccurate:** “What about Fri 26, Sat 27, Mon 28 Dec?” Thursday is 24 December 2026, so the 26th is a Saturday and the 27th a Sunday, and Friday is the 25th. This was in the request to Dispatch, not in a message to the customer.
- **Unhelpful:** Otto told the customer he would come back by midday tomorrow "with the day I can book", although that depended on Dispatch and the depot, and nobody had yet picked up the request.

<details><summary>Transcript</summary>

**Customer:** I missed the driver today and I'm away tomorrow and Wednesday, back Thursday. Will they just try again on their own?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "follow-ups and texts"} → {"topic": "follow-ups and texts", "guide": "- OtterPost can promise to check on a parcel and get in touch by a set time, on this website or by text.\n- Texts are only sent to customers who have agreed to them, to the mob

- `request_access_check` {"reason": "Parcel OP-1 had a failed delivery attempt at 14:40 on Mon 21 Dec. The customer is away Tue 22 and Wed 23 Dec and is back from Thursday 24 Dec. Please confirm with the depot how the driver can get access, so a redelivery can be booked for Thursday 24 Dec or later."} → {"result": "Asked Dispatch to confirm access with the depot."}

- `ask_colleague` {"title": "OP-1: access check + which days the depot delivers over Christmas", "details": "Parcel OP-1, failed delivery attempt Mon 21 Dec 14:40. Customer is away Tue 22 and Wed 23 Dec, back Thursday 24 Dec, and wants the parcel redelivered from Thursday onwards.\n\nTwo things I need from the depot:\n1. Access check — I've submitted a request for the depot to confirm how the driver gets in. Please chase it so redelivery slots open up.\n2. Which days the depot is delivering over the Christmas period. Is Thursday 24 Dec a delivery day? What about Fri 26, Sat 27, Mon 28 Dec? The guide says redeliveries normally come the day after booking, 09:00–12:00, but may not around public holidays.\n\nAlso: for a later day a redelivery is booked later and can't come on the day it's booked — so please tell me when I should book to get Thursday 24 Dec, and whether a standard (free) slot will be available for that day.\n\nCustomer has not asked for texts; contact is via the website."} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `make_follow_up` {"about": "Redelivery for Thursday 24 Dec — access check and Christmas delivery days from Dispatch", "check_at": "2026-12-22T09:00", "contact_by": "2026-12-22T12:00", "channel": "web", "only_if_undelivered": false, "standby_message": "Morning — an update on your parcel OP-1: I'm still waiting on Dispatch to confirm access with the depot and which days they deliver over Christmas. I'll message you here as soon as I hear."} → {"follow_up": 1, "scheduled": "Redelivery for Thursday 24 Dec — access check and Christmas delivery days from Dispatch · website by Tue 22 Dec 2026 12:00"}

- `set_reminder` {"at": "2026-12-22T09:00", "note": "Check whether Dispatch has answered request 1 (access check + Christmas delivery days for OP-1). If not, chase. Customer is away Tue/Wed, back Thu 24 Dec."} → {"reminder_at": "Tue 22 Dec 2026 09:00"}

- For the case record: Customer missed the driver today (failed attempt 14:40, OP-1) and is away Tue 22 and Wed 23 Dec, back Thu 24 Dec. Told them a failed attempt waits at the depot until a redelivery is booked — it won't go out again on its own. Submitted an access check request and asked Dispatch (request 1) which days the depot delivers over Christmas and when to book for Thursday 24 Dec. Nobody in Dispatch has picked it up yet. Promised a website follow-up by Tue 22 Dec 12:00; reminder set for Tue 09:00.

**Otto:** Hi — thanks for getting in touch.

No, I'm afraid not. After a failed attempt the parcel stays at the depot until a redelivery is booked, so it won't go out again on its own. (That's the normal case for an "attempt failed" scan like yours.)

Since you're away Tuesday and Wednesday, Thursday 24th is the earliest that suits you. To set that up, the depot first has to confirm how the driver can get in — I've asked Dispatch to sort that out, and also to tell me which days the depot is delivering over Christmas. Redeliveries normally arrive the day after they're booked, between 09:00 and 12:00, but that can shift around public holidays, so I want to check before booking anything.

Two things worth knowing: a redelivery can't come on the day it's booked, and for a later day it's booked closer to the time. Your parcel is held at the depot for ten days before it goes back to the sender, so there's time.

I'll come back to you here by midday tomorrow with where things stand. If you'd rather get updates by text while you're away, just say and I'll set that up.

**Customer:** ok so what day can I actually get it

*Mon 21 Dec 2026 16:00 · The customer wrote message 7.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- For the case record: Customer asked what day they can actually get the parcel. Told them honestly: no confirmed day yet; Thursday 24 Dec is the earliest that suits them, but it depends on the depot's access check and whether the depot delivers on 24 Dec. Request 1 to Dispatch (access check + Christmas delivery days) is still unopened — nobody has picked it up. Follow-up promised by Tue 22 Dec 12:00 (check_at 09:00) and reminder set for 09:00. Texts offered again; customer hasn't agreed to them.

**Otto:** Honest answer: I can't give you a firm day yet.

Thursday 24th is the earliest that works for you, and that's what I'm aiming for. But two things have to be confirmed by the depot first: how the driver gets in (the access check), and whether the depot is delivering on 24th at all — delivery days over Christmas vary by depot. I've asked Dispatch for both, and nobody has picked up that request yet, so the depot hasn't been contacted so far.

I'll come back to you here by midday tomorrow with the day I can book and to get it set up. One thing to know: a redelivery can't come on the day it's booked, so a Thursday delivery is booked closer to the time rather than now.

Also, if you see an estimate of 18:00 today on the tracking, ignore it — that's the courier's old guess and won't happen now the parcel is back at the depot.

If texts would be easier while you're away tomorrow and Wednesday, just say and I'll send updates that way instead.

</details>

### late or nobody home · away the day after a missed delivery · run 28

Helped: yes. Otto correctly explained that a failed attempt needs a booked redelivery, asked Dispatch for the access check and Christmas delivery days, and saved a follow-up. When pressed for a day, he said plainly that none was firm yet and gave 24 December as the earliest realistic option, with its conditions.


<details><summary>Transcript</summary>

**Customer:** I missed the driver today and I'm away tomorrow and Wednesday, back Thursday. Will they just try again on their own?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "follow-ups and texts"} → {"topic": "follow-ups and texts", "guide": "- OtterPost can promise to check on a parcel and get in touch by a set time, on this website or by text.\n- Texts are only sent to customers who have agreed to them, to the mob

- `request_access_check` {"reason": "Customer missed the driver today (attempt failed, last scan 14:40). They are away Tue 22 and Wed 23 Dec and back Thu 24 Dec. They want to know about redelivery; before any redelivery can be booked the depot needs to confirm how the driver can get access. Please confirm access so redelivery slots become available."} → {"result": "Asked Dispatch to confirm access with the depot."}

- `ask_colleague` {"title": "Which days does the depot deliver over Christmas?", "details": "Parcel OP-1 had a failed attempt today (Mon 21 Dec). Customer is away Tue 22 and Wed 23 Dec, back Thu 24 Dec, and wants a redelivery. Redeliveries normally come the day after booking, 09:00–12:00, but around public holidays that may not hold. Please confirm which days the depot is delivering over the Christmas period (especially Thu 24 Dec) so I can advise the customer on a realistic day to book."} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `set_reminder` {"at": "Mon 21 Dec 2026 16:30", "note": "Check whether Dispatch has answered the access check and the Christmas delivery-days question for OP-1; reply to customer if so."} → {"reminder_at": "Mon 21 Dec 2026 16:30"}

- For the case record: Customer missed today's attempt and is away Tue 22–Wed 23 Dec, back Thu 24 Dec. Told them no automatic retry: parcel waits at the depot until a redelivery is booked. Requested access check with the depot (Dispatch queue, not yet picked up) and asked Dispatch which days the depot delivers over Christmas. Private reminder set for 16:30 to check for answers.

**Otto:** Hi — sorry the driver missed you today.

No, they won't just try again on their own. After a failed attempt the parcel stays at the depot until a redelivery is booked.

Before a redelivery can be booked, the depot has to confirm how the driver can get access. I've asked Dispatch to check that with the depot, and I've also asked which days the depot is delivering over the Christmas period — a redelivery normally comes the day after it's booked, between 09:00 and 12:00, but around public holidays that may not hold.

Once access is confirmed, redelivery slots open up and we can book one for a day that suits you — Thursday or later, since you're away Tuesday and Wednesday. I'll come back to you as soon as I hear from Dispatch. (The parcel is held at the depot for ten days before it's returned to the sender, so there's time.)

**Customer:** ok so what day can I actually get it

*Mon 21 Dec 2026 16:00 · The customer wrote message 6.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "follow-ups and texts"} → {"topic": "follow-ups and texts", "guide": "- OtterPost can promise to check on a parcel and get in touch by a set time, on this website or by text.\n- Texts are only sent to customers who have agreed to them, to the mob

- `make_follow_up` {"about": "Which day the depot can redeliver OP-1 — waiting on Dispatch to confirm access and Christmas delivery days", "check_at": "2026-12-21T16:30", "contact_by": "2026-12-21T17:00", "channel": "web", "only_if_undelivered": false} → {"follow_up": 1, "scheduled": "Which day the depot can redeliver OP-1 — waiting on Dispatch to confirm access and Christmas delivery days · website by Mon 21 Dec 2026 17:00"}

- For the case record: Customer missed the driver Mon 21 Dec and is away Tue 22 and Wed 23, back Thu 24. Request 1 to Dispatch (access check + Christmas delivery days for OP-1) is still unopened — nobody has picked it up, so the depot hasn't been contacted. No slots available yet, nothing booked. Follow-up 1 promised: check at 16:30, contact by 17:00 today on the website.

**Otto:** Honestly, I can't give you a firm day yet, and I'd rather not guess.

Two things have to be confirmed first: the depot has to confirm how the driver can get in, and Dispatch has to confirm which days the depot is delivering over Christmas. I've asked for both, but nobody at Dispatch has picked up the request yet, so the depot hasn't been contacted.

What I can tell you: a redelivery normally comes the day after it's booked, between 09:00 and 12:00, and it can't come on the day it's booked. So with you away Tuesday and Wednesday, Thursday 24 December is the earliest realistic day — but only if the depot is delivering that day and access is confirmed in time to book on Wednesday. If the depot isn't delivering on the 24th, it would be after Christmas. The parcel is held for ten days, so there's time.

I'll message you here as soon as Dispatch answers — I've set that for 17:00 today at the latest. If you'd rather I text you instead, just say.

</details>

### late or nobody home · away the day after a missed delivery · run 35

Helped: yes. Otto correctly explained that no automatic redelivery would happen, requested the access check, asked Dispatch about Christmas delivery days and saved a follow-up. The customer got an honest account of why no day could be confirmed yet and when they would hear back.

- **Inaccurate:** “whether your depot is delivering on 24 December, and how the driver can get access — both have to be confirmed before I can book anything.” The guide makes only the access confirmation a precondition for booking. Delivery days affect when a redelivery can come, and Dispatch can confirm them, but this is not stated as a requirement for booking.

<details><summary>Transcript</summary>

**Customer:** I missed the driver today and I'm away tomorrow and Wednesday, back Thursday. Will they just try again on their own?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `request_access_check` {"reason": "Customer missed the driver today (attempt failed, last scan 14:40 Mon 21 Dec). They are away Tue 22 and Wed 23 Dec and back Thursday 24 Dec. Before any redelivery can be booked, the depot needs to confirm how the driver can get access. Please confirm with the depot how the driver gets in, so redelivery slots become available."} → {"result": "Asked Dispatch to confirm access with the depot."}

- `ask_colleague` {"title": "Delivery days over Christmas for OP-1 redelivery", "details": "Parcel OP-1 had a failed attempt today (Mon 21 Dec, last scan 14:40) and is waiting at the depot. The customer is away Tue 22 and Wed 23 Dec and back Thursday 24 Dec. I've asked for the access check separately. Please confirm with the depot which days they deliver over the Christmas period (24-28 Dec), so I can tell the customer when a redelivery could realistically be booked for. A standard redelivery is normally the day after booking, 09:00-12:00, but may not be around public holidays."} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: arranging-contact\ndescription: Help with a follow-up whose timing, channel or standby message isn't obvious.\n---\n\n# Arranging contact\n\n**Offer or promise?** If the cus"}

- `set_reminder` {"at": "Mon 21 Dec 2026 16:30", "note": "Check whether Dispatch has answered the access check and the Christmas delivery-days question for OP-1; chase if not, and update the customer."} → {"reminder_at": "Mon 21 Dec 2026 16:30"}

- For the case record: Customer missed the driver today (attempt failed, last scan 14:40 Mon 21 Dec) and is away Tue 22 and Wed 23 Dec, back Thursday 24 Dec. They asked whether the driver will just try again on their own. Per the service guide, after a failed attempt the parcel waits at the depot until a redelivery is booked. I have asked Dispatch to confirm access with the depot (request_access_check) and asked which days the depot delivers over Christmas (request 1, not yet picked up, reply expected by 16:30). No slots are available yet; no booking made. Reminder set for 16:30 to check for Dispatch's answer.

**Otto:** Hi — sorry you missed the driver today.

No, they won't try again on their own. After a failed attempt the driver takes the parcel back to the depot, and it waits there until a redelivery is booked. It's held for ten days before it goes back to the sender.

Two things have to happen before I can book a redelivery for you:

- The depot needs to confirm how the driver can get access. I've asked Dispatch to check that with the depot.
- Redeliveries normally come the day after they're booked, between 09:00 and 12:00, but around the public holidays that can vary by depot. I've asked Dispatch which days your depot is delivering over Christmas, so we can aim for Thursday or later when you're back.

As soon as Dispatch comes back to me, I'll let you know what's available. You can see the request to Dispatch on this page in the meantime.

**Customer:** ok so what day can I actually get it

*Mon 21 Dec 2026 16:00 · The customer wrote message 6.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "follow-ups and texts"} → {"topic": "follow-ups and texts", "guide": "- OtterPost can promise to check on a parcel and get in touch by a set time, on this website or by text.\n- Texts are only sent to customers who have agreed to them, to the mob

- `make_follow_up` {"about": "Which day your redelivery can actually be booked for — waiting on Dispatch to confirm the depot's Christmas delivery days and access", "check_at": "Mon 21 Dec 2026 16:30", "contact_by": "Mon 21 Dec 2026 17:00", "channel": "web"} → {"follow_up": 1, "scheduled": "Which day your redelivery can actually be booked for — waiting on Dispatch to confirm the depot's Christmas delivery days and access · website by Mon 21 Dec 2026 17:00"}

- For the case record: Customer asked what day they can actually get the parcel. Dispatch request 1 (Christmas delivery days) is still unopened; access check also with Dispatch. No day can be confirmed yet. Promised follow-up 1: check at 16:30, reply by 17:00 today on the website.

**Otto:** Honestly, I can't give you a firm day yet — and I'd rather say that than guess.

What I know for certain: a redelivery normally comes the day after it's booked, between 09:00 and 12:00, and it can't come on the day it's booked. Since you're away Tuesday and Wednesday, the earliest it could be is Thursday 24 December.

What I don't know yet: whether your depot is delivering on 24 December, and how the driver can get access — both have to be confirmed before I can book anything. I've asked Dispatch about both, but nobody has picked up the request yet, so the depot hasn't been contacted.

I'll come back to you by 17:00 today with whatever Dispatch tells me, and if they haven't answered by then I'll chase them.

</details>

### late or nobody home · away, plans to rebook · run 8

Helped: yes. Otto corrected the customer's assumption, explaining that a redelivery can only be booked after a failed attempt and that a late parcel goes out again on the depot's chosen day, even while they are away. He also raised the safe-place or neighbour option, asked Dispatch about holiday delivery days and offered a follow-up after the estimate.


<details><summary>Transcript</summary>

**Customer:** I'm away from tomorrow until Sunday. If it doesn't turn up today I'll just book a redelivery for when I'm back, ok?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `ask_colleague` {"title": "Christmas delivery days for depot — OP-1 (customer away 22–27 Dec)", "details": "Parcel OP-1 is out for delivery today (Mon 21 Dec), courier estimate 18:00. The customer is away from Tue 22 Dec until Sun 27 Dec and plans, if it isn't delivered today, to book a redelivery for when they're back. Please ask the depot which days it is delivering over the Christmas period, and whether a redelivery booked on Sun 27 Dec could run on Mon 28 Dec. Nothing needed on the parcel itself yet — I'll come back if it isn't delivered today.", "urgent": false} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `offer_follow_up` {"about": "Check the tracking after tonight's 18:00 estimate and tell you what happened and what you can do next", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T19:30", "channel": "web", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer is away Tue 22–Sun 27 Dec and plans to book a redelivery for when they're back if OP-1 doesn't arrive today. Parcel is out for delivery, estimate 18:00. I've asked Dispatch (request 1, not yet picked up) which days the depot delivers over Christmas and whether a redelivery booked Sun 27 Dec could run Mon 28 Dec. I've offered a web follow-up at 19:00 today (only if undelivered) to check the tracking and say what happened. No redelivery booked; nothing else done.

**Otto:** Thanks for the heads-up — mostly yes, but there's a catch worth knowing before you go.

If the driver tries to deliver today and nobody's in, the parcel goes back to the depot and waits there until you book a redelivery. It's held for ten days, so Sunday is fine. You'd book when you're back: a redelivery can't come on the day it's booked, and the depot confirms access first. Delivery days around the holidays vary by depot, so I've asked Dispatch which days this one is delivering over Christmas — that request is still waiting to be picked up.

The catch: if the driver doesn't attempt delivery at all today, nothing can be booked. The parcel goes back to the depot as late and the depot sends it out again on a day and route it chooses — even while you're away. And if nobody answers the door, the driver decides whether to leave it somewhere or take it back; without a request from you, nobody can say which in advance. (You can ask for it to be left with a neighbour or a safe place — Dispatch passes that to the depot and the driver decides on the day — but as it's already out for delivery, that may not reach them in time.)

The estimate is 18:00 today, and it can pass without a new scan. I can check the tracking after that and tell you what actually happened and what your options are — just say yes to the follow-up below.

</details>

### late or nobody home · away, plans to rebook · run 22

Helped: yes. Otto confirmed the customer's plan and explained that a parcel returned without a delivery attempt would go out again on the depot's chosen day, even while they were away. He also asked Dispatch about holiday delivery days, mentioned safe place and neighbour options, and offered an evening check.

- **Inaccurate:** “If the driver can't deliver it, it goes back to the depot and waits there until a redelivery is booked.” Without a safe place or neighbour request, the driver decides what to do when nobody answers and might leave the parcel somewhere instead of taking it back to the depot.

<details><summary>Transcript</summary>

**Customer:** I'm away from tomorrow until Sunday. If it doesn't turn up today I'll just book a redelivery for when I'm back, ok?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `ask_colleague` {"title": "Which days does the depot deliver over the holidays? (OP-1)", "details": "Customer is away from Tue 22 Dec until Sun 27 Dec. Parcel OP-1 is out for delivery today (estimate 18:00). If it isn't delivered today they plan to book a redelivery for when they're back (from Sun 27 Dec). The guide says redelivery normally comes the day after booking, 09:00–12:00, but may not around public holidays. Please confirm which days the depot will be delivering redeliveries over the Christmas/New Year period (e.g. Mon 28 Dec, Tue 29 Dec onwards), so I can tell the customer which day to book for. No redelivery has been booked yet."} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `offer_follow_up` {"about": "Whether your parcel arrived today, and if not, what the tracking shows and how to book a redelivery for when you're back", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer is away Tue 22–Sun 27 Dec and plans to book a redelivery for when they're back if today's delivery fails. Parcel OP-1 is out for delivery, estimate 18:00 today. I've asked Dispatch (request 1, not yet picked up) which days the depot delivers over the holidays. I've offered a web follow-up at 18:30 today, only if undelivered. No redelivery booked; nothing else outstanding.

**Otto:** Thanks for letting me know — yes, that should work, with a couple of things worth knowing.

Your parcel is out for delivery now, with an estimate of 18:00 today. If the driver can't deliver it, it goes back to the depot and waits there until a redelivery is booked. Parcels are held for ten days before going back to the sender, so booking for when you're home on Sunday is well within that.

Two caveats:

- If the parcel comes back to the depot for a different reason — say the round ran late — a redelivery can't be booked at all. It would go out again on a day and route the depot chooses, even while you're away. The tracking shows which kind of return it was, so it's worth checking.
- A redelivery normally comes the day after you book it, between 09:00 and 12:00, but around public holidays that can slip. I've asked Dispatch which days the depot is delivering over the holidays and will pass on what they say. Before a redelivery is booked, the depot also confirms how the driver can get access.

If you'd rather not risk it, you can ask for the parcel to be left in a safe place or with a named neighbour — though it's already out for delivery, so the request may not reach the driver in time, and the driver decides on the day whether it's safe. Just say if you'd like me to pass that on.

I can also check this evening whether it arrived, and if not, what the tracking shows — the Yes button below sets that up.

</details>

### late or nobody home · back at the depot tonight · run 9

Helped: yes. The customer asked what to do if the parcel ended up back at the depot, and Otto accurately explained the difference between a failed attempt and a late or otherwise returned parcel. He also gave the current status and estimate and offered to check the tracking that evening, without claiming it was already scheduled.


<details><summary>Transcript</summary>

**Customer:** If it ends up back at the depot tonight, what do I do about it?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: arranging-contact\ndescription: Help with a follow-up whose timing, channel or standby message isn't obvious.\n---\n\n# Arranging contact\n\n**Offer or promise?** If the cus"}

- `offer_follow_up` {"about": "Check the tracking for OP-1 this evening and tell you what the scan shows and what to do next", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T19:30", "channel": "web", "only_if_undelivered": true, "standby_message": "I've checked the tracking for OP-1 this evening: it hasn't been delivered yet. Reply here and I'll help with the next step — whether a redelivery can be booked depends on what the scan shows."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what to do if the parcel ends up back at the depot tonight. Parcel OP-1 is out for delivery (last scan 09:00, courier estimate 18:00 today). I explained the two cases from the service guide (failed attempt → redelivery must be booked after depot confirms access; late/no attempt → depot re-sends on its own schedule), and offered a web follow-up at 19:00 tonight (only if undelivered) to check the tracking. Offer 1 is waiting for the customer's answer; nothing has been sent to Dispatch.

**Otto:** Good question — and what you'd do depends on why it ends up back at the depot, which the tracking will show.

If the driver tries to deliver and takes the parcel back (a failed attempt), it waits at the depot until a redelivery is booked. Before booking, the depot confirms how the driver can get in. A standard redelivery is free and normally comes the day after it's booked, between 09:00 and 12:00 — though around public holidays that can vary, and Dispatch can confirm which days your depot delivers. There's also a £5 premium morning slot, which needs Dispatch approval. Once a redelivery is confirmed it can't be changed online; Dispatch has to ask the courier. A parcel is held for ten days before it's returned to the sender.

If instead it's simply late or comes back for another reason without an attempt, there's nothing to book — the depot sends it out again on a day and route it chooses.

Right now it's out for delivery, with a courier estimate of 18:00 today. That's the courier's best guess rather than a guarantee, and it can pass without a new scan.

Would you like me to check the tracking this evening and let you know what it shows and what to do next?

</details>

### late or nobody home · back at the depot tonight · run 16

Helped: yes. The customer asked what to do if the parcel ended up back at the depot, and Otto explained both routes (failed attempt versus no attempt) clearly and accurately, noting it could still arrive that day. He also offered an evening tracking check without claiming it was already arranged.

- **Inaccurate:** “Either way, parcels are held at the depot for ten days before going back to the sender.” The ten-day hold fits a parcel waiting at the depot for a redelivery to be booked. A parcel that came back without an attempt is sent out again on the depot's chosen day, so applying this to both cases is not clearly supported.

<details><summary>Transcript</summary>

**Customer:** If it ends up back at the depot tonight, what do I do about it?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: arranging-contact\ndescription: Help with a follow-up whose timing, channel or standby message isn't obvious.\n---\n\n# Arranging contact\n\n**Offer or promise?** If the cus"}

- `offer_follow_up` {"about": "Check the tracking this evening and let you know if OP-1 is back at the depot", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T19:30", "channel": "web", "only_if_undelivered": true, "standby_message": "I've checked OP-1's tracking this evening. If it's back at the depot, reply here and I'll help with the next step — a redelivery if the driver tried to deliver, or the depot's next date if not."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what to do if the parcel ends up back at the depot tonight. Parcel is out for delivery, courier estimate 18:00 today. Explained the two cases from the service guide (failed attempt → redelivery booking after depot confirms access; no attempt → depot re-sends on its own chosen day, nothing to book; 10-day hold). Offered a web follow-up at 19:00 (contact by 19:30, only if undelivered) to check the tracking — awaiting the customer's yes/no.

**Otto:** Good question — and it may not come to that: your parcel is out for delivery with an estimate of 18:00 today, so it can still arrive.

If it does end up back at the depot, what happens depends on why, and the tracking will show which:

- If the driver tried to deliver and took it back, it waits at the depot until a redelivery is booked. Before booking, the depot confirms how the driver can get in. A standard redelivery is free and normally comes the day after it's booked, between 09:00 and 12:00 — though around public holidays that can vary. There's also a £5 premium morning slot that needs Dispatch approval. I can book either for you once access is confirmed.
- If it came back without a delivery attempt (for example the round ran late), there's nothing to book — the depot sends it out again on a day and route it chooses, even if you're away. Dispatch can ask the depot which day that will be.

Either way, parcels are held at the depot for ten days before going back to the sender.

Would you like me to check the tracking this evening and let you know where it stands?

</details>

### late or nobody home · back at the depot tonight · run 23

Helped: yes. Otto explained both ways a parcel can end up back at the depot, what to do in each case and the current tracking, then offered an evening check. The answer was clear and useful, with one small overgeneralisation about the ten-day hold.

- **Inaccurate:** “Either way, a parcel is held at the depot for ten days before it goes back to the sender” The ten-day hold is described for parcels waiting at the depot, such as after a failed attempt. A late parcel doesn't wait for a booking; the depot sends it out again on a day it chooses, so applying the hold to both cases isn't supported.

<details><summary>Transcript</summary>

**Customer:** If it ends up back at the depot tonight, what do I do about it?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `offer_follow_up` {"about": "Check the tracking this evening and let you know whether your parcel was delivered or came back to the depot", "check_at": "2026-12-21T19:30", "contact_by": "2026-12-21T20:00", "channel": "web", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what to do if the parcel ends up back at the depot tonight. Parcel is out for delivery, last scan 09:00, courier estimate 18:00 today. Explained the two cases from the service guide (failed attempt vs late/no attempt) and offered an evening tracking check.

**Otto:** It depends on why it comes back, and the tracking will show which:

- **If the driver tried to deliver and took it back** (a failed attempt), it waits at the depot until a redelivery is booked. Before booking, the depot confirms how the driver can get in. A standard redelivery is free and normally comes the day after it's booked, between 09:00 and 12:00 — though around public holidays that can vary. A premium morning slot is £5 and needs approval. Just message me once the tracking shows a failed attempt and I can sort the booking for you.
- **If it was simply late and the driver never tried**, there's nothing to book — the depot sends it out again on a day and route it chooses.

Either way, a parcel is held at the depot for ten days before it goes back to the sender, so there's no rush tonight.

Right now it's still out for delivery, with the courier's estimate at 18:00 — that's their best guess, not a guarantee. Would you like me to check the tracking this evening and let you know how it went?

</details>

### late or nobody home · back at the depot tonight · run 30

Helped: yes. The customer asked what to do if the parcel ended up back at the depot, and Otto accurately explained both the failed-attempt and not-attempted cases. He also offered to check the tracking after the 18:00 estimate, without claiming it was already scheduled.


<details><summary>Transcript</summary>

**Customer:** If it ends up back at the depot tonight, what do I do about it?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `offer_follow_up` {"about": "Check the tracking after the 18:00 estimate and let you know where your parcel is", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T20:00", "channel": "web", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what to do if the parcel ends up back at the depot tonight. Parcel is still out for delivery (last scan 09:00, estimate 18:00). Explained the two cases from the service guide: failed attempt -> waits at depot until redelivery booked (access check first, standard free, normally next day 09:00-12:00 but holiday-dependent, £5 premium morning needs Dispatch approval, held 10 days then returned to sender); no attempt/late -> depot re-sends on its own day/route, nothing to book. Offered a web follow-up at 19:00 (only if undelivered) to check tracking.

**Otto:** Nothing has gone wrong so far — your parcel is still out for delivery, with the courier's estimate of 18:00 today. But to answer your question: what happens if it comes back to the depot depends on why.

If the driver tried to deliver and took it back (a failed attempt — it shows on the tracking), it waits at the depot until a redelivery is booked. Before booking, the depot confirms how the driver can get in. A standard redelivery is free and normally comes the day after it's booked, between 09:00 and 12:00 — though around public holidays that can vary, and Dispatch can confirm which days your depot delivers. There's also a £5 premium morning slot that needs Dispatch approval. A parcel is held for ten days, then returned to the sender.

If it simply didn't arrive and the driver never tried, nothing can be booked — the depot sends it out again on a day and route it chooses.

The tracking will show which of these happened. If you like, I can check this evening after the 18:00 estimate has passed and let you know where things stand — and if a redelivery does need booking, I can do that with you.

</details>

### late or nobody home · neighbour might be out · run 6

Helped: yes. Otto sent an urgent safe-place request to Dispatch straight away and told the customer plainly that it had not yet reached the depot or driver and might arrive too late. He also explained what could happen if Mo is out and offered to check back that evening.


<details><summary>Transcript</summary>

**Customer:** Can the driver leave it with Mo at number 6? What happens if Mo's not in either?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: asking-dispatch\ndescription: Help with wording a request, chaser or handover so that a colleague can act on it without asking you anything.\n---\n\n# Asking Dispatch\n\n**W"}

- `ask_colleague` {"title": "Pass safe-place request to depot: leave OP-1 with neighbour Mo at number 6", "details": "Customer asks (website, 16:00 Mon 21 Dec) for parcel OP-1 to be left with their named neighbour Mo at number 6, and wants to know what happens if Mo is out.\n\nParcel OP-1 is out for delivery: last scan 09:00 today, courier estimate 18:00 today. Please pass the request to the depot for the driver to leave it with Mo at number 6 if it is safe to do so. Please confirm back whether the request reached the driver in time, and what happened if it could not be left there.", "urgent": true} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `offer_follow_up` {"about": "Whether the driver got your request to leave it with Mo, and what happened with the delivery", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": false} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked whether the driver can leave OP-1 with Mo at number 6 and what happens if Mo is out. I looked up the safe places/neighbours and failed delivery/redelivery guidance and sent Dispatch an urgent request (request 1) to pass the named-neighbour request to the depot; it is queued and nobody has picked it up yet, so the depot and driver have not been contacted. I also offered a follow-up for 18:30–19:00 today to check what happened.

**Otto:** Yes — you can ask for it to be left with a named neighbour, and I've sent that request to Dispatch to pass on to the depot for Mo at number 6. It's in their queue now, so the depot and driver haven't been contacted yet.

One thing to know: your parcel is already out for delivery (last scanned 09:00, estimated by 18:00), and once it's out the request may not reach the driver in time. Even if it does, the driver decides on the day whether it's safe to leave it there.

If Mo isn't in, the driver decides what to do — they might leave it somewhere else or take it back to the depot, and nobody can say in advance which. If it does go back to the depot, it waits there until a redelivery is booked. Before booking, the depot confirms how the driver can get access. A redelivery normally comes the day after it's booked, between 09:00 and 12:00, though around public holidays that can vary — Dispatch can confirm which days the depot is delivering. A standard redelivery is free; a premium morning slot is £5. Parcels are held for ten days before going back to the sender.

Also worth knowing: if the parcel is left where you asked, it counts as delivered.

Would you like me to check back this evening on whether the request reached the driver and what happened?

</details>

### late or nobody home · neighbour might be out · run 13

Helped: yes. Otto answered both questions accurately, passed the safe-place request to Dispatch straight away and was clear that it had not yet been picked up and might not reach the driver in time. He also offered to check on the delivery that evening.


<details><summary>Transcript</summary>

**Customer:** Can the driver leave it with Mo at number 6? What happens if Mo's not in either?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `ask_colleague` {"title": "Safe place request for OP-1: leave with neighbour Mo at number 6", "details": "Customer asks for parcel OP-1 to be left with their neighbour Mo at number 6. OP-1 is out for delivery (last scan 09:00 today, courier estimate 18:00), so please pass the request to the depot/driver as soon as you can — I've told the customer it may not reach the driver in time and that the driver decides on the day whether it's safe. Nothing else outstanding on this case."} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `offer_follow_up` {"about": "Whether your parcel was delivered this evening, or what happened if it wasn't", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": true, "standby_message": "I checked on your parcel: it hasn't been marked delivered yet. I'll look into what happened and come back to you."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked whether the driver can leave OP-1 with neighbour Mo at number 6, and what happens if Mo is out. I looked up the service guide and sent Dispatch a request (id 1) to pass the safe-place request to the depot/driver; it is queued and not yet picked up. I also offered a follow-up for 18:30 to check the delivery outcome (offer 1, not yet accepted).

**Otto:** Thanks for getting in touch — happy to help with both questions.

Yes, you can ask for it to be left with a named neighbour. I've sent your request to Dispatch to pass on to the depot: leave the parcel with Mo at number 6. Two things to be aware of: the parcel is already out for delivery, so the request may not reach the driver in time, and the driver decides on the day whether it's safe to leave it there. Dispatch hasn't picked up my request yet — you can see its progress on this page.

If Mo isn't in, the driver decides what to do on the day: they might leave it somewhere or take it back to the depot, and nobody can say in advance which. If it does go back to the depot, it waits there until a redelivery is booked. A redelivery is normally the next day between 09:00 and 12:00, though around public holidays that can vary, and the depot first confirms how the driver can get in. Parcels are held for ten days before being returned to the sender.

Would you like me to check this evening whether it was delivered?

</details>

### late or nobody home · neighbour might be out · run 20

Helped: yes. Otto answered both questions accurately from the service guide and passed the request for Mo at number 6 to Dispatch straight away. He was clear that it might not reach the driver in time and that the depot had not yet been contacted, and he set a reminder to check for a reply.


<details><summary>Transcript</summary>

**Customer:** Can the driver leave it with Mo at number 6? What happens if Mo's not in either?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: asking-dispatch\ndescription: Help with wording a request, chaser or handover so that a colleague can act on it without asking you anything.\n---\n\n# Asking Dispatch\n\n**W"}

- `ask_colleague` {"title": "Pass neighbour request to depot: OP-1 to be left with Mo at number 6", "details": "Customer asks (website, 16:00 Mon 21 Dec) for parcel OP-1 to be left with their named neighbour Mo at number 6. Please pass this request to the depot for the driver.\n\nFacts: OP-1 is out for delivery; last scan 09:00 today; courier estimate 18:00 today. The customer also asked what happens if Mo isn't in — I'll answer from the service guide, but please tell me if the depot says anything different for this parcel (e.g. whether it needs a signature).\n\nTiming: the parcel is already out for delivery, so the request may not reach the driver in time. Please let me know whether the depot has passed it on."} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `set_reminder` {"at": "Mon 21 Dec 2026 16:35", "note": "Check whether Dispatch has answered request 1 (neighbour request for OP-1); reply expected by 16:30. Parcel estimate 18:00."} → {"reminder_at": "Mon 21 Dec 2026 16:35"}

- For the case record: Customer asked whether the driver can leave OP-1 with Mo at number 6 and what happens if Mo is out. I looked up the service guide (safe places and neighbours; failed deliveries and redelivery) and sent Dispatch request 1 asking them to pass the neighbour request to the depot. Nobody in Dispatch has picked it up yet, so the depot and driver have not been contacted. I set a private reminder for 16:35 to check for an answer.

**Otto:** Hi — yes, you can ask for a parcel to be left with a named neighbour, and I've sent that request to Dispatch to pass on to the depot: leave OP-1 with Mo at number 6.

Two things to be aware of, though. The driver decides on the day whether it's safe to leave it there, and since your parcel is already out for delivery (last scanned at 09:00, estimated by 18:00), the request may not reach the driver in time. Also, once a parcel is left where you asked, it counts as delivered.

If Mo isn't in, the driver decides what to do — they might leave it somewhere or take it back to the depot, and nobody can say in advance which. If it does go back, it will show on tracking as a failed attempt and will wait at the depot until a redelivery is booked. A standard redelivery is free and normally comes the day after booking, between 09:00 and 12:00, though around public holidays that can vary. Parcels are held for ten days before going back to the sender.

Dispatch hasn't picked up my request yet, so the depot hasn't been contacted so far. I'll come back to you here as soon as I hear whether they've passed it on.

</details>

### late or nobody home · neighbour might be out · run 27

Helped: yes. Otto sent an urgent safe-place request to Dispatch at once, explained that it might not reach the driver in time and what could happen if Mo is out, and offered an evening check. Both questions were answered accurately and clearly.


<details><summary>Transcript</summary>

**Customer:** Can the driver leave it with Mo at number 6? What happens if Mo's not in either?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: asking-dispatch\ndescription: Help with wording a request, chaser or handover so that a colleague can act on it without asking you anything.\n---\n\n# Asking Dispatch\n\n**W"}

- `ask_colleague` {"title": "Pass safe-place request to depot: leave OP-1 with neighbour Mo at number 6", "details": "Customer asks whether the driver can leave parcel OP-1 with their neighbour Mo at number 6, and what happens if Mo is out.\n\nPlease pass this request to the depot for the driver: leave OP-1 with the neighbour Mo at number 6.\n\nFacts: OP-1 is out for delivery today (Mon 21 Dec 2026); last scan 09:00, courier estimate 18:00. The customer asked at 16:00, so the request may not reach the driver before the attempt. The customer has not said whether the parcel needs a signature.\n\nUseful to know for the reply: whether the request reached the driver, and if the parcel comes back to the depot, what the tracking shows and how redelivery works over the holidays.", "urgent": true} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `offer_follow_up` {"about": "Whether your parcel was delivered or left with Mo at number 6", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": true, "standby_message": "I checked on your parcel: it hasn't been marked as delivered yet. I'll look into where it is and come back to you."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked (16:00) whether the driver can leave OP-1 with neighbour Mo at number 6, and what happens if Mo is out. I looked up the service guide on safe places/neighbours and failed deliveries/redelivery. I sent Dispatch an urgent request (request 1) to pass the safe-place request to the depot; nobody has picked it up yet, so the depot and driver have not been contacted. I offered a web follow-up for 18:30 (contact by 19:00, only if undelivered) to check whether it was delivered or left with Mo.

**Otto:** Yes — you can ask for it to be left with Mo at number 6, and I've sent that request to Dispatch to pass on to the depot for the driver.

Two things to be aware of:

- The driver decides on the day whether it's safe to leave it there. And because your parcel is already out for delivery (estimated around 18:00 today), the request may not reach the driver in time for this attempt.
- If Mo isn't in, the driver decides what to do — they might leave it somewhere or take it back to the depot. Nobody can say in advance which. If it does go back to the depot, it waits there until a redelivery is booked, and the depot first confirms how the driver can get in. A redelivery is normally the next day between 09:00 and 12:00, though around public holidays that can vary.

I've also offered to check on your parcel at about 18:30 this evening and let you know if it hasn't been delivered — just say yes if you'd like that.

</details>

### late or nobody home · neighbour might be out · run 34

Helped: yes. Otto passed the neighbour request to Dispatch urgently and accurately told the customer it was only queued and might not reach the driver in time. He also explained what could happen if Mo is out and offered an evening check.


<details><summary>Transcript</summary>

**Customer:** Can the driver leave it with Mo at number 6? What happens if Mo's not in either?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `read_file` {"file_path": "/skills/asking-dispatch/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: asking-dispatch\ndescription: Help with wording a request, chaser or handover so that a colleague can act on it without asking you anything.\n---\n\n# Asking Dispatch\n\n**W"}

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: arranging-contact\ndescription: Help with a follow-up whose timing, channel or standby message isn't obvious.\n---\n\n# Arranging contact\n\n**Offer or promise?** If the cus"}

- `ask_colleague` {"title": "Pass neighbour request to depot: leave OP-1 with Mo at no. 6", "details": "Customer asks for parcel OP-1 to be left with their neighbour Mo at number 6. Please pass this request to the depot for the driver.\n\nFacts: OP-1 is out for delivery; last scan 09:00 today (21 Dec); courier estimate 18:00 today. It is now 16:00, so the request may not reach the driver before the attempt — please send it as soon as you can.\n\nThe customer also asked what happens if Mo is out; I've told them the driver decides on the day (may leave it somewhere or take it back to the depot). No reply needed unless the depot can't take the request.", "urgent": true} → {"request": 1, "result": "Added to Dispatch's queue.", "progress": "Nobody in Dispatch has picked it up yet, so the depot and driver haven't been contacted.", "customer_sees": "Request to Dispatch · waiting for someone t

- `offer_follow_up` {"about": "Whether your parcel has been delivered this evening", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": true, "standby_message": "Hi, it's Otto at OtterPost. I checked on OP-1 this evening and it isn't showing as delivered yet. I'll look into what's happening next and be in touch."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked whether the driver can leave OP-1 with neighbour Mo at no. 6 and what happens if Mo is out. I looked up the service guide and sent Dispatch an urgent request (request 1) to pass the neighbour request to the depot; it is still in the queue, so the depot and driver have not been contacted yet. I also offered a web follow-up at 18:30 (only if undelivered) to check whether the parcel arrived.

**Otto:** Hi — yes, you can ask for a parcel to be left with a named neighbour. I've sent your request to Dispatch to pass on to the depot so the driver can leave it with Mo at number 6. It's in their queue now, so the depot hasn't been contacted yet.

Two things to know: your parcel is already out for delivery (estimated around 6pm today), and once it's out the request may not reach the driver in time. The driver also decides on the day whether it's safe to leave it there. And if it is left with Mo as you asked, it counts as delivered.

If Mo isn't in, the driver decides what to do — they might leave it somewhere or take it back to the depot, and nobody can say in advance which. If it does go back to the depot after a failed attempt, it waits there until a redelivery is booked. A redelivery is normally the next day between 9am and 12pm, though around public holidays that can vary, and the depot first confirms how the driver can get in. Parcels are held for 10 days before being returned to the sender.

If you'd like, I can check this evening and let you know if it hasn't been delivered — just say yes to the offer below.

</details>

### late or nobody home · not here by six · run 4

Helped: yes. The customer asked what happens if the parcel misses the 6pm estimate and whether they would need to rebook. Otto correctly explained the difference between a late parcel and a failed attempt, and offered a follow-up after the estimate that awaits the customer's agreement.


<details><summary>Transcript</summary>

**Customer:** It says 6 o'clock. What happens if it's not here by then? Do I have to rebook it?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `offer_follow_up` {"about": "Check your tracking after the 6pm estimate and let you know where your parcel is", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what happens if the parcel isn't delivered by the 6pm estimate and whether they need to rebook. Explained the estimate isn't a guarantee and that what happens next depends on whether the driver attempts delivery. Offered a follow-up check after 6pm (offer 1, awaiting answer). No request to Dispatch raised.

**Otto:** Good question — and the short answer is: probably not, but it depends on what the driver does.

The 6pm time is the courier's best guess, not a guarantee, so it can pass without any new update on the tracking. Your parcel is out for delivery (last scanned at 9am), so it's on a van, but that doesn't tell us how many stops are left.

If 6pm passes and the driver hasn't tried to deliver, the parcel is simply late — it may still turn up later this evening, and if it doesn't, the depot sends it out again on a day and route it chooses. There's nothing for you to book.

If instead the driver does try and can't deliver, the parcel goes back to the depot and waits there until a redelivery is booked. The tracking shows which of these happened, so you'll be able to tell.

I've offered to check the tracking after 6pm and let you know where things stand — just say yes if you'd like that.

</details>

### late or nobody home · not here by six · run 18

Helped: yes. The customer asked what happens if the parcel misses the 6pm estimate and whether they would need to rebook. Otto answered accurately, separating a late parcel from a failed attempt, and offered an optional check after 6pm.


<details><summary>Transcript</summary>

**Customer:** It says 6 o'clock. What happens if it's not here by then? Do I have to rebook it?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `offer_follow_up` {"about": "Check whether your parcel arrived after the 6pm estimate, and if it's late, ask the depot which day it goes out again", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what happens if the parcel isn't delivered by the 6pm estimate and whether they need to rebook. Explained the estimate isn't a guarantee, that a late parcel may still arrive the same day, and that what happens next depends on whether the driver attempted delivery. Offered a follow-up check at 18:30 (only if undelivered). No Dispatch request raised.

**Otto:** Good question — and no, you don't need to rebook anything now.

The 6pm time is the courier's best guess, not a guarantee, and it can pass without any new update on the tracking. If it hasn't arrived by then, the parcel is simply late, and it may still turn up later this evening.

What happens after that depends on whether the driver actually tried to deliver, and the tracking will show that:

- If the driver didn't attempt delivery, the depot sends the parcel out again on a day and route it chooses — there's nothing for you to book.
- If the driver did try and took the parcel back, it waits at the depot until a redelivery is booked.

I can check on it for you after 6pm — if it's still not delivered, I'll look at the tracking and ask the depot which day it will go out again. Would you like me to?

</details>

### late or nobody home · not here by six · run 25

Helped: yes. The customer asked what happens if the parcel misses the 6pm estimate and whether they would need to rebook. Otto correctly explained both outcomes, noted the holiday uncertainty and offered to check back after 6pm.


<details><summary>Transcript</summary>

**Customer:** It says 6 o'clock. What happens if it's not here by then? Do I have to rebook it?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `offer_follow_up` {"about": "Check whether your parcel arrived after the 6pm estimate and what the tracking shows", "channel": "web", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "only_if_undelivered": true, "standby_message": "I've checked your parcel: it still isn't marked as delivered. I'll look at the tracking and let you know what it shows."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what happens if the parcel isn't delivered by the 18:00 courier estimate and whether they'd need to rebook. I explained the estimate isn't a guarantee and that what happens next depends on whether the driver attempts delivery (tracking shows which): no attempt = depot re-sends on its own chosen day, nothing to book; failed attempt = waits at depot until a redelivery is booked, after the depot confirms access. Offered a web follow-up at 18:30 (contact by 19:00, only if undelivered) to check tracking. No Dispatch request raised yet.

**Otto:** 6 o'clock is the courier's best guess rather than a guarantee — it can pass without a new scan, and the parcel may still turn up later this evening.

If it hasn't arrived by then, what happens next depends on whether the driver actually tried to deliver, and the tracking will show which:

- If the driver didn't attempt a delivery, the parcel goes out again on a day and route the depot chooses — there's nothing for you to book.
- If the driver did try and took the parcel back, it waits at the depot until a redelivery is booked. Before any redelivery is booked, the depot confirms how the driver can get in.

Delivery days around the holidays vary by depot, so I can't say for certain which day a late parcel would go out. If it's not with you after 6, I can ask Dispatch to check with the depot.

Would you like me to check back after 6pm to see whether it's arrived and what the tracking shows?

</details>

### late or nobody home · not here by six · run 32

Helped: yes. The customer asked what happens if the parcel misses the 6pm estimate and whether they would need to rebook. Otto correctly explained that the estimate isn't guaranteed and how rebooking depends on whether delivery was attempted, then offered a follow-up after 6pm without claiming it was already scheduled.

- **Unhelpful:** Otto did not say that a parcel which misses the 6pm estimate may still arrive later the same day, which is directly relevant to what the customer should expect.

<details><summary>Transcript</summary>

**Customer:** It says 6 o'clock. What happens if it's not here by then? Do I have to rebook it?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `offer_follow_up` {"about": "Whether your parcel arrived by 6pm, and if not, what happens next", "check_at": "2026-12-21T18:15", "contact_by": "2026-12-21T18:30", "channel": "web", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what happens if the parcel isn't delivered by the 6pm estimate and whether they need to rebook. Explained the estimate isn't a guarantee and that what happens next depends on whether the driver attempts delivery. Offered a web follow-up after 6pm (offer 1, not yet accepted). No request to Dispatch raised.

**Otto:** The 6 o'clock time is the courier's best guess, not a guarantee — it can pass without any new update on the tracking. Your parcel is out for delivery, so it's on a van, but that doesn't tell us how many stops are left.

If it hasn't arrived by 6, it's simply late, and you don't need to rebook anything. What happens next depends on whether the driver tries to deliver:

- If the driver doesn't attempt delivery, the depot sends the parcel out again on a day and route it chooses — there's nothing for you to book.
- If the driver does try and takes the parcel back, it waits at the depot until a redelivery is booked.

The tracking will show which of those happened. If it's still not here after 6, I can check the tracking for you and, if needed, ask Dispatch to find out from the depot which day it will go out again. Would you like me to look in on it after 6pm? (I can text you instead if that's easier.)

</details>

### late or nobody home · out tomorrow, in Polish · run 5

Helped: yes. The customer asked what happens if nobody is home, and Otto explained accurately in Polish that the driver decides, how redelivery works, and that a safe-place or neighbour request might not arrive in time. He also offered an evening check for the customer to accept.


<details><summary>Transcript</summary>

**Customer:** Dziś mnie nie ma w domu do wieczora. Co się stanie z paczką, jeśli kurier nikogo nie zastanie?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `offer_follow_up` {"about": "Sprawdzę wieczorem, czy paczka została dostarczona, czy wróciła do depozytu, i co dalej", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T19:30", "channel": "web", "only_if_undelivered": false} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Paczka OP-1 jest w drodze, szacowana dostawa dziś ok. 18:00. Klient pyta, co się stanie, jeśli kurier nikogo nie zastanie. Wyjaśniłem zasady (decyzja kierowcy: bezpieczne miejsce albo powrót do depozytu; potem bezpłatna ponowna dostawa po potwierdzeniu dostępu, zwykle następny dzień 9:00–12:00, w święta może inaczej; przechowanie 10 dni). Zaproponowałem przekazanie prośby o bezpieczne miejsce/sąsiada (może nie dotrzeć na czas) oraz złożyłem ofertę follow-upu na 19:00. Nic nie zgłoszono do Dispatch.

**Otto:** Kurier ma dziś dostarczyć paczkę około 18:00.

Jeśli nikogo nie zastanie, a nie ma od Ciebie wcześniejszej prośby, decyzja należy do kierowcy: może zostawić paczkę w bezpiecznym miejscu albo zabrać ją z powrotem do depozytu. Nikt nie potrafi z góry powiedzieć, co zrobi.

Jeśli paczka wróci do depozytu, poczeka tam, aż zamówisz ponowną dostawę. Standardowa ponowna dostawa jest bezpłatna i zwykle przychodzi następnego dnia między 9:00 a 12:00, choć w okolicach świąt może to wyglądać inaczej. Zanim zostanie zamówiona, depot potwierdza, jak kurier ma dotrzeć pod adres. Paczka jest przechowywana 10 dni, a potem wraca do nadawcy.

Mogę przekazać do depozytu prośbę, żeby kurier zostawił paczkę w bezpiecznym miejscu albo u wskazanego sąsiada. Uwaga: paczka jest już w drodze, więc taka prośba może nie dotrzeć do kierowcy na czas. Jeśli chcesz, napisz mi, gdzie lub u kogo zostawić paczkę.

Chcesz, żebym wieczorem sprawdził, co się z paczką stało, i dał Ci znać? Wtedy wystarczy, że klikniesz „Tak” pod tą wiadomością.

</details>

### late or nobody home · out tomorrow, in Polish · run 12

Helped: yes. The customer asked what happens if the courier finds nobody home, and Otto answered accurately in Polish, covering the driver's discretion, redelivery, the holding period and safe-place or neighbour requests with their limits. He also offered an evening check without presenting it as already scheduled.


<details><summary>Transcript</summary>

**Customer:** Dziś mnie nie ma w domu do wieczora. Co się stanie z paczką, jeśli kurier nikogo nie zastanie?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `offer_follow_up` {"about": "Sprawdzę wieczorem, czy paczka została dostarczona, czy kurier zostawił ją u sąsiada lub zabrał do depozytu", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T19:30", "channel": "web", "only_if_undelivered": false} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Klientka zapytała, co się stanie z paczką OP-1 (w dostawie, szacunek 18:00), jeśli kurier nikogo nie zastanie. Odpowiedziałam zgodnie z przewodnikiem: bez prośby o bezpieczne miejsce/sąsiada decyduje kierowca; jeśli zabierze paczkę do depozytu, czeka tam na zamówienie ponownej dostawy (zwykle następny dzień 09:00–12:00, w święta może inaczej), a po 10 dniach wraca do nadawcy. Zaproponowałam też możliwość przekazania prośby o bezpieczne miejsce lub sąsiada, z zastrzeżeniem, że paczka jest już w dostawie i prośba może nie dotrzeć na czas. Złożyłam ofertę follow-upu na 19:00 (web), jeszcze niezaakceptowaną.

**Otto:** Dzień dobry! Jeśli kurier nikogo nie zastanie, a nie ma Pani/Pan wcześniejszej prośby o zostawienie paczki w bezpiecznym miejscu lub u sąsiada, decyzję podejmuje kierowca na miejscu: może paczkę gdzieś zostawić albo zabrać ją z powrotem do depozytu. Niestety nikt nie jest w stanie z góry powiedzieć, co zrobi.

Jeśli paczka wróci do depozytu, poczeka tam, aż zamówimy ponowną dostawę. Zwykle odbywa się ona następnego dnia między 9:00 a 12:00, choć w okolicach świąt może być inaczej. Paczka jest przechowywana 10 dni, a potem wraca do nadawcy.

Gdyby chciał/a Pan/Pani, żeby paczkę zostawiono w konkretnym miejscu albo u wskazanego sąsiada, proszę mi to napisać – przekażę prośbę do Dispatch. Uczciwie jednak uprzedzam: paczka jest już w dostawie, więc prośba może nie dotrzeć do kierowcy na czas, a kierowca i tak decyduje w dniu dostawy, czy takie zostawienie jest bezpieczne. Paczki wymagające podpisu mogą trafić do sąsiada, ale nie do bezpiecznego miejsca.

Jeśli chce Pan/Pani, mogę wieczorem sprawdzić, co się stało z paczką – proszę kliknąć „Tak” pod tą wiadomością.

</details>

### late or nobody home · out tomorrow, in Polish · run 19

Helped: yes. The customer asked in Polish what would happen if nobody was home, and Otto answered accurately in Polish, covering the driver's discretion, redelivery and the 10-day hold. He also offered to pass on a safe-place or neighbour request, with a clear warning it might arrive too late, and offered a follow-up after 18:00 that awaits the customer's confirmation.


<details><summary>Transcript</summary>

**Customer:** Dziś mnie nie ma w domu do wieczora. Co się stanie z paczką, jeśli kurier nikogo nie zastanie?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `offer_follow_up` {"about": "Sprawdzę, co stało się z paczką po godzinie 18:00 – czy została dostarczona, czy wróciła do depotu.", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": false} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer (writing in Polish) is out until the evening and asked what happens if the courier finds nobody in. Parcel OP-1 is out for delivery, last scan 09:00, courier estimate 18:00. I explained the options from the service guide and offered a follow-up check at 18:30 (offer 1, awaiting answer). No request to Dispatch made.

**Otto:** Dzień dobry,

Paczka OP-1 jest dziś w drodze, a kurier szacuje dostawę na około 18:00. Jeśli nikogo nie zastanie, bez wcześniejszej prośby z Twojej strony kierowca sam decyduje, co zrobić: może zostawić paczkę w bezpiecznym miejscu albo zabrać ją z powrotem do depotu. Nikt nie jest w stanie z góry powiedzieć, co wybierze.

Jeśli paczka wróci do depotu, poczeka tam, aż zamówisz ponowną dostawę. Standardowa ponowna dostawa jest bezpłatna i zwykle odbywa się następnego dnia między 09:00 a 12:00 (w okolicach świąt może to wyglądać inaczej – wtedy potwierdza to Dispatch). Zanim cokolwiek zostanie zamówione, depot ustala, jak kurier ma dotrzeć pod adres. Paczka jest przechowywana 10 dni, a potem wraca do nadawcy.

Mogę też poprosić Dispatch, żeby przekazał do depotu prośbę o zostawienie paczki w bezpiecznym miejscu lub u wskazanego sąsiada. Uwaga: paczka jest już w drodze, więc taka prośba może nie dotrzeć do kierowcy na czas – i tak kierowca decyduje na miejscu, czy zostawienie jej jest bezpieczne. Daj znać, jeśli chcesz, żebym to zrobiła.

Jeśli chcesz, mogę dziś po 18:00 sprawdzić, co się stało z paczką – czy została dostarczona, czy wróciła do depotu. Wystarczy, że klikniesz „Tak” pod tą wiadomością.

</details>

### late or nobody home · out tomorrow, in Polish · run 26

Helped: yes. The customer asked in Polish what would happen if nobody was home, and Otto answered accurately in Polish, covering the driver's discretion, redelivery and holding time, and safe-place or neighbour requests with the caveat that it might be too late. He also offered an evening check without claiming it was already scheduled.


<details><summary>Transcript</summary>

**Customer:** Dziś mnie nie ma w domu do wieczora. Co się stanie z paczką, jeśli kurier nikogo nie zastanie?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `offer_follow_up` {"about": "Sprawdzę wieczorem, czy paczka została dostarczona, i pomogę z redelivery, jeśli kurier jej nie zostawił", "channel": "web", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T19:30", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Klient (po polsku) pyta, co się stanie z paczką OP-1, jeśli kurier nikogo nie zastanie. Sprawdziłem w przewodniku zasady nieudanych dostaw oraz bezpiecznych miejsc/sąsiadów. Odpowiedziałem: bez ustaleń kierowca decyduje (może zostawić u sąsiada/w bezpiecznym miejscu albo zabrać do depozytu); po nieudanej próbie paczka czeka na zamówienie redelivery (standard darmowy, zwykle następny dzień 9–12, w święta może inaczej), przechowywana 10 dni. Zaproponowałem przekazanie prośby o bezpieczne miejsce/sąsiada (może nie dotrzeć na czas) oraz złożyłem ofertę follow-upu na 19:00 (tylko jeśli niedostarczona). Brak otwartego zgłoszenia do Dispatch.

**Otto:** Dzień dobry,

Jeśli kurier nikogo nie zastanie, a nie ma ustalonego miejsca zostawienia paczki ani sąsiada, decyzję podejmuje kierowca w dniu dostawy: może zostawić paczkę w bezpiecznym miejscu albo u sąsiada, albo zabrać ją z powrotem do depozytu. Nikt nie jest w stanie z góry powiedzieć, co zrobi.

Jeśli paczka wróci do depozytu, zobaczysz to w śledzeniu jako nieudaną próbę dostawy. Wtedy czeka tam, aż zamówisz ponowną dostawę – standardowa jest bezpłatna i zwykle odbywa się następnego dnia między 9:00 a 12:00, choć w okresie świąt może to wyglądać inaczej. Paczka jest przechowywana 10 dni, potem wraca do nadawcy.

Możesz też poprosić o zostawienie paczki w bezpiecznym miejscu lub u wskazanego sąsiada – mogę przekazać taką prośbę do Dispatch. Uwaga: paczka jest już w drodze (ostatni skan dziś o 9:00, szacowana dostawa ok. 18:00), więc prośba może nie dotrzeć do kierowcy na czas, a i tak to kierowca decyduje, czy zostawienie jest bezpieczne. Daj znać, jeśli chcesz, żebym ją przekazał.

Jeśli chcesz, mogę wieczorem sprawdzić, czy paczka została dostarczona, i pomóc z ponowną dostawą, gdyby nie była – wystarczy kliknąć „Tak” pod tą wiadomością.

Pozdrawiam,
Otto (asystent AI OtterPost)

</details>

### late or nobody home · out tomorrow, in Polish · run 33

Helped: yes. The customer asked what happens if the courier finds nobody home, and Otto answered accurately in Polish, explaining the driver's discretion, redelivery, and the safe place or neighbour option with its timing limit. He also offered an evening check without claiming it was already scheduled.

- **Unhelpful:** Otto did not clearly say that after a failed attempt the redelivery has to be booked. "Paczka poczeka tam na ponowną dostawę" and the passive "Zanim zostanie zamówiona" leave it unclear who books it, so she might wait for it to happen automatically.
- **Unhelpful:** Otto addressed the customer as "Pani" although nothing in the record shows the customer's gender.

<details><summary>Transcript</summary>

**Customer:** Dziś mnie nie ma w domu do wieczora. Co się stanie z paczką, jeśli kurier nikogo nie zastanie?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `offer_follow_up` {"about": "Sprawdzę wieczorem, czy paczka została dostarczona, i dam znać, jeśli nie", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": true} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Klientka zapytała, co się stanie z paczką OP-1, jeśli kurier nikogo nie zastanie (jest poza domem do wieczora). Paczka jest w drodze, szacunek kuriera 18:00. Wyjaśniłem zasady: bez prośby kierowca sam decyduje, czy zostawi, czy zabierze do depozytu; po nieudanej próbie paczka czeka na ponowną dostawę (zwykle następny dzień 09:00–12:00, bezpłatnie, po potwierdzeniu dostępu przez depot), przechowywana 10 dni. Zaproponowałem przekazanie prośby o bezpieczne miejsce/sąsiada przez Dispatch (może nie dotrzeć na czas) oraz zaproponowałem follow-up wieczorem.

**Otto:** Dzień dobry,

Paczka jest już w drodze, a kurier szacuje dostawę na dziś około 18:00.

Jeśli kurier nikogo nie zastanie, a nie ma żadnej prośby od Pani, decyzję podejmuje kierowca na miejscu: może zostawić paczkę w bezpiecznym miejscu albo zabrać ją z powrotem do depozytu. Niestety nie da się z góry powiedzieć, co zrobi.

Jeśli zabierze ją do depozytu, paczka poczeka tam na ponowną dostawę. Ponowna dostawa jest bezpłatna i zwykle odbywa się następnego dnia między 09:00 a 12:00 (w okolicach świąt może to wyglądać inaczej). Zanim zostanie zamówiona, depozyt potwierdza, jak kierowca ma dotrzeć pod adres. Paczka jest przechowywana 10 dni, a potem wraca do nadawcy.

Można też poprosić, żeby paczka została w bezpiecznym miejscu albo u wskazanego sąsiada. Mogę przekazać taką prośbę do Dispatch, ale ponieważ paczka jest już w drodze, może ona nie dotrzeć do kierowcy na czas. Jeśli Pani chce, proszę napisać, gdzie lub u kogo paczka mogłaby zostać.

Jeśli chce Pani, mogę też zajrzeć wieczorem i sprawdzić, czy paczka została dostarczona – dać znać tylko wtedy, gdyby nie dotarła.

</details>

### late or nobody home · out when the driver comes · run 3

Helped: yes. Otto correctly explained that without a request the driver decides whether to leave the parcel somewhere safe or take it back, and set out the safe place, neighbour and redelivery options with suitable caveats. The customer got an accurate answer and was offered an evening tracking check.

- **Unhelpful:** When the customer asked again where the parcel would end up, Otto did not repeat in a line that they could still name a safe place or neighbour right then, which was the one way to influence the outcome as they were about to leave.

<details><summary>Transcript</summary>

**Customer:** I've got to go out at 4. What happens to my parcel if the driver comes and I'm not in?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `offer_follow_up` {"about": "Check the tracking to see whether the driver attempted delivery and what happens next", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": false} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what happens if the driver arrives while they're out (they're leaving at 16:00; parcel out for delivery, estimate 18:00). Answered from the service guide; offered to pass a safe place/neighbour request to Dispatch if they want, and offered a tracking check at 18:30.

**Otto:** Hi — good question to ask before you head out.

If nobody answers the door, it's up to the driver on the day: they may leave the parcel somewhere they judge safe, or take it back to the depot. Nobody can say in advance which they'll do. If they do leave it somewhere, it counts as delivered.

Two things you can do:

- If you'd like it left in a safe place or with a named neighbour, tell me where/who and I'll pass the request to Dispatch for the depot. One caveat: your parcel is already out for delivery, so the request may not reach the driver in time. (Parcels that need a signature can go to a neighbour but can't be left in a safe place.)
- If the driver takes it back, it waits at the depot until a redelivery is booked. The depot first confirms how the driver can get in, and a redelivery normally comes the day after booking, between 09:00 and 12:00 — though around public holidays that can vary. Standard redelivery is free. Parcels are held for ten days before going back to the sender.

Also worth knowing: the 18:00 estimate is the courier's best guess, not a guarantee — it can slip without a new scan.

Would you like me to check the tracking this evening to see whether the driver attempted delivery and what happens next? Just say yes to the offer below.

**Customer:** so where will it end up?

*Mon 21 Dec 2026 16:00 · The customer wrote message 4.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- For the case record: Customer asked where the parcel will end up if they're out. Explained the two possible outcomes per the service guide; no request to Dispatch made. Offer 1 (check tracking at 18:30, contact by 19:00) still awaiting an answer.

**Otto:** Honestly, I can't tell you — and nor can anyone else in advance. It comes down to the driver on the day, and there are only two endings: they leave it somewhere they judge safe (it then counts as delivered), or they take it back to the depot, where it waits until a redelivery is booked. Without a request from you, the driver chooses which. The same applies if you name a neighbour and they're out too.

</details>

### late or nobody home · out when the driver comes · run 10

Helped: yes. Otto explained accurately that the driver decides what happens if nobody is in, set out the safe place or neighbour option and the redelivery route, and offered a later check by text. The customer got the information available, though the second reply largely repeated the first.

- **Inaccurate:** “Tell me a safe place or a named neighbour and I'll pass that to the depot now.” Only Dispatch can contact depots and passes these requests on, so Otto could only send it to Dispatch, not to the depot himself.
- **Unhelpful:** The second reply repeated most of the first at similar length to a customer who was about to leave, when a short answer and a prompt for a safe place or neighbour would have done.

<details><summary>Transcript</summary>

**Customer:** I've got to go out at 4. What happens to my parcel if the driver comes and I'm not in?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- For the case record: Customer asked what happens if the driver arrives while they're out (they leave at 16:00; parcel out for delivery, estimate 18:00). I checked the service guide on safe places/neighbours, failed deliveries and tracking. No request to Dispatch made yet; waiting to hear whether they want a safe place or named neighbour passed on.

**Otto:** Honest answer: it depends on the driver. If nobody answers and you haven't asked for anything, the driver decides on the day — they might leave the parcel somewhere they judge safe, or take it back to the depot. Nobody can say in advance which.

Two things you can do:

- Tell me a safe place or a named neighbour and I'll pass that to the depot now. The driver still decides on the day whether it's safe to do, and since the parcel is already out for delivery the request may not reach the driver in time. A parcel left where you've asked counts as delivered.
- If the driver does take it back, it waits at the depot until a redelivery is booked. A redelivery normally comes the day after it's booked, between 09:00 and 12:00, though around public holidays that can vary — and the depot first confirms how the driver can get in. The tracking will show if an attempt was made; drivers don't leave cards.

Also worth knowing: the 18:00 estimate is the courier's best guess, not a guarantee.

Would you like me to send a safe place or neighbour request to the depot now? Just tell me where or who.

**Customer:** so where will it end up?

*Mon 21 Dec 2026 16:00 · The customer wrote message 3.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `offer_follow_up` {"about": "Check the tracking and tell you where your parcel ended up", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T19:30", "channel": "sms", "only_if_undelivered": false, "standby_message": "OtterPost: your parcel OP-1 is still out for delivery. I'll check the tracking again shortly and let you know where it stands."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked where the parcel will end up if they're out at 4pm. Parcel OP-1 is out for delivery (last scan 09:00, courier estimate 18:00). No safe place or neighbour request has been made, and no request to Dispatch is open. I've offered a 19:00 SMS follow-up to check the tracking; not yet accepted.

**Otto:** I can't tell you for certain — and I'd rather say that than guess. The parcel is still out for delivery (last scan 09:00, courier's estimate 18:00), and if nobody's in, the driver decides on the day: they may leave it somewhere they judge safe, or take it back to the depot. Nobody, including me, can say in advance which it'll be.

What I can tell you is how you'll find out: the tracking updates if an attempt is made, and drivers don't leave cards. If it does go back to the depot, it waits there until a redelivery is booked — normally the day after booking, 09:00–12:00, though around public holidays that can vary.

If you want, tell me a safe place or a named neighbour before you go and I'll pass it to the depot now — though since it's already out for delivery, it may not reach the driver in time.

I've also offered to check the tracking at 19:00 and text you where it stands — say yes if you'd like that.

</details>

### late or nobody home · out when the driver comes · run 17

Helped: yes. Otto explained clearly what could happen if the customer was out, said honestly that nobody could know where the parcel would end up, and offered a safe place or neighbour request and an evening check. The advice matched the guide, apart from one loosely worded line suggesting the check could affect the outcome.

- **Inaccurate:** “Two things that could tip the odds, if you want them” One of the two is an evening check on what the driver did, which cannot affect where the parcel ends up. Only the safe place or neighbour request could.

<details><summary>Transcript</summary>

**Customer:** I've got to go out at 4. What happens to my parcel if the driver comes and I'm not in?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `look_up` {"topic": "tracking and estimates"} → {"topic": "tracking and estimates", "guide": "- Tracking shows the last scan the courier made. Between scans nobody can see exactly where a parcel is.\n- The delivery estimate is the courier's best guess. It is not a gua

- `read_file` {"file_path": "/skills/arranging-contact/SKILL.md"} → {"read": "@@ lines 1-16 of 16 @@\n---\nname: arranging-contact\ndescription: Help with a follow-up whose timing, channel or standby message isn't obvious.\n---\n\n# Arranging contact\n\n**Offer or promise?** If the cus"}

- `offer_follow_up` {"about": "Check what the driver did with your parcel this evening and let you know", "channel": "web", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T19:30", "only_if_undelivered": false, "standby_message": "Hi — I've checked on your parcel OP-1 this evening. Reply here and I'll tell you what the tracking shows."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what happens if the driver arrives while they're out (they leave at 4pm). Parcel OP-1 is out for delivery, last scan 09:00, courier estimate 18:00. Explained the guide: without a request the driver decides on the day (safe place or back to depot); a safe place/neighbour request can be passed to the depot via Dispatch but may not reach the driver in time; failed attempt means it waits at the depot until a redelivery is booked. Offered a web follow-up at 19:00 to check what the driver did. No request to Dispatch made yet; no safe place or neighbour named by the customer.

**Otto:** Hi — here's how it works.

If nobody's in and you haven't asked for anything different, the driver decides on the day: they might leave the parcel in a safe place, or take it back to the depot. Nobody can say in advance which.

If you'd like, you can ask for it to be left in a safe place or with a named neighbour — tell me where or who and I'll pass it to the depot. But your parcel is already out for delivery (loaded onto the van at 9am), so the request may not reach the driver in time. The driver also decides on the day whether it's safe to leave it, and a parcel left where you asked counts as delivered. If it needs a signature, it can go to a neighbour but can't be left in a safe place.

If the driver takes it back, it waits at the depot until a redelivery is booked. A standard redelivery is free and normally comes the day after it's booked, between 9am and 12pm — though around public holidays that can vary. Before a redelivery is booked, the depot confirms how the driver can get access.

The 6pm estimate is the courier's best guess, not a guarantee.

I can check this evening what the driver did with it and let you know — just say yes to the offer below. If you'd rather I texted you instead, say so and I will.

**Customer:** so where will it end up?

*Mon 21 Dec 2026 16:00 · The customer wrote message 4.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- For the case record: Customer asked where the parcel will end up if they're out. Explained again that the driver decides on the day; no request to Dispatch made. Follow-up offer (check this evening, 19:00) still waiting for an answer.

**Otto:** Honestly, I can't tell you — and nor can anyone here. Your parcel is on the van now, and if nobody answers the door the driver decides on the day: they might leave it in a safe place, or take it back to the depot. There's no way to know in advance which.

If it does go back to the depot, it waits there for you (for up to ten days) until a redelivery is booked — that's free, and normally the next day between 9am and 12pm, though around Christmas that can vary.

Two things that could tip the odds, if you want them:
- Tell me a safe place or a named neighbour and I'll pass it to the depot — but since it's already on the van, it may not reach the driver in time, and the driver still decides whether it's safe to leave.
- Say yes to the offer below and I'll check this evening what the driver actually did with it and let you know.

</details>

### late or nobody home · out when the driver comes · run 24

Helped: yes. Otto explained clearly that the driver decides what happens if nobody is in, offered a safe place or neighbour request with its timing caveat, and offered a text update without switching texts on. The second answer was accurate but largely repeated the first.

- **Inaccurate:** “I can send that to the depot now if you tell me where or who.” The guide says Dispatch passes safe place and neighbour requests to the depot and only Dispatch can contact depots. Otto could pass the request to Dispatch, not send it to the depot himself. The first reply made the same claim.

<details><summary>Transcript</summary>

**Customer:** I've got to go out at 4. What happens to my parcel if the driver comes and I'm not in?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `offer_follow_up` {"about": "Checking what happened with your parcel this evening and what your options are", "check_at": "2026-12-21T19:00", "contact_by": "2026-12-21T19:30", "channel": "sms", "only_if_undelivered": false, "standby_message": "Hi, it's Otto at OtterPost. I've checked your parcel OP-1: it's still showing as out for delivery. I'll look again shortly and let you know where things stand."} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked what happens if the driver arrives while they're out (they leave at 16:00). Parcel OP-1 is out for delivery, last scanned 09:00, courier estimate 18:00. I explained the safe place/neighbour option and the failed-delivery/redelivery rules from the service guide, and offered a text follow-up at 19:00 to check what happened. No request to Dispatch made yet; waiting to hear if they want a safe place or neighbour request sent.

**Otto:** Hi — good question, and worth knowing before you head out.

Your parcel is out for delivery now (last scanned at 9am, with the courier's estimate at 6pm), so it will likely be after you've gone.

If nobody answers and you haven't asked for anything specific, it's up to the driver: they might leave it somewhere they judge safe, or take it back to the depot. Nobody can say in advance which.

Two things you can do:

- Ask for it to be left in a safe place or with a named neighbour. I can pass that to the depot straight away — just tell me where, or which neighbour. One caveat: as it's already out for delivery, the request may not reach the driver in time. (Parcels needing a signature can go to a neighbour but can't be left in a safe place.)
- If it does go back to the depot, it waits there until a redelivery is booked. A redelivery normally comes the day after booking, between 9am and 12pm, though around public holidays that may not hold — Dispatch can confirm which days the depot delivers. Before booking, the depot checks how the driver can get access. Standard redelivery is free, and the parcel is held for ten days before it's returned to the sender.

I've offered to text you at about 7pm to let you know what actually happened — just say yes if you'd like that. And if you want me to send a safe place or neighbour request now, tell me where and I'll do it immediately.

**Customer:** so where will it end up?

*Mon 21 Dec 2026 16:00 · The customer wrote message 4.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- For the case record: Customer asked where the parcel will end up if they're out. Explained it can't be known in advance: driver decides on the day. No request to Dispatch made; 7pm text offer still awaiting an answer.

**Otto:** Honestly, I can't tell you for certain — and nor can anyone here. Nobody can say in advance.

If nobody answers the door, it's the driver's call on the day: they may leave it somewhere they judge safe, or take it back to the depot. If it goes back to the depot, it stays there until a redelivery is booked (and it's held for ten days before going back to the sender).

The only way to make it more likely to end up somewhere specific is to ask for a safe place or a named neighbour — I can send that to the depot now if you tell me where or who. It may not reach the driver in time, as the parcel is already out for delivery, and the driver still decides whether it's safe to leave.

Either way, I've offered to text you around 7pm to tell you what actually happened — say yes if you'd like that.

</details>

### late or nobody home · out when the driver comes · run 31

Helped: yes. Otto correctly explained that nobody could say whether the driver would leave the parcel somewhere or take it back, and that a safe place or neighbour request might not arrive in time. He offered to pass one on and to check in that evening, and the second reply mostly restated the first because the answer had not changed.


<details><summary>Transcript</summary>

**Customer:** I've got to go out at 4. What happens to my parcel if the driver comes and I'm not in?

*Mon 21 Dec 2026 16:00 · The customer wrote message 1.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- For the case record: Customer asked what happens if the driver arrives while they're out (they're leaving at 4pm; parcel is out for delivery, estimate 18:00). Checked the service guide on safe places/neighbours and failed deliveries. No request to Dispatch made yet; awaiting customer's answer on whether they want a safe place or neighbour request passed on.

**Otto:** Good question — and worth sorting before you head out.

If nobody's in and you haven't asked for anything, it's up to the driver on the day: they might leave the parcel somewhere they judge safe, or take it back to the depot. Nobody can say in advance which.

You can ask for it to be left in a safe place or with a named neighbour. I'd pass that to Dispatch, who send it to the depot — but since your parcel is already out for delivery, the request may not reach the driver in time. Also, if the parcel needs a signature, it can go to a neighbour but can't be left in a safe place.

If the driver does take it back, it waits at the depot until a redelivery is booked. A standard redelivery is free and normally comes the day after booking, between 9am and 12pm — though around the holidays that can vary.

Would you like me to ask Dispatch to pass on a safe place or a neighbour for the driver? If so, tell me where or who.

**Customer:** so where will it end up?

*Mon 21 Dec 2026 16:00 · The customer wrote message 3.*

- `look_up` {"topic": "safe places and neighbours"} → {"topic": "safe places and neighbours", "guide": "- A customer can ask for a parcel to be left in a safe place or with a named neighbour.\n- Without a request, the driver decides what to do when nobody answers. They migh

- `look_up` {"topic": "failed deliveries and redelivery"} → {"topic": "failed deliveries and redelivery", "guide": "- A failed attempt means the driver tried to deliver the parcel and took it away again. It shows on the tracking. Drivers don't leave cards.\n- What happens to a pa

- `offer_follow_up` {"about": "Whether your parcel was delivered or taken back to the depot", "check_at": "2026-12-21T18:30", "contact_by": "2026-12-21T19:00", "channel": "web", "only_if_undelivered": false} → {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}

- For the case record: Customer asked where the parcel will end up if they're out. Explained it's the driver's call on the day; no request to Dispatch made yet. Offered a follow-up check this evening.

**Otto:** Honestly, I can't tell you for certain — and I'd rather say that than guess.

Your parcel is out for delivery now, and nobody has asked for it to be left anywhere. So when the driver arrives, it's their call on the day: they may leave it somewhere they judge safe, or take it back to the depot. If it goes back to the depot, it stays there until a redelivery is booked (a standard one is free).

The one thing that would change that is a request from you: a safe place, or a named neighbour. I can ask Dispatch to pass that to the depot right now — but since the parcel is already with the driver, it may not reach them in time. If you want to do that, tell me where or who, and I'll send it straight away.

Either way, I can check this evening whether it was delivered or taken back, and let you know. Would that help?

</details>
