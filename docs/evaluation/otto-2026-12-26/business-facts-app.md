# Robin explains once and Sam benefits · 26 December 2026

The running app on Logistics 12, with the live model and simulated texts. Part of [facts about a depot](business-facts.md). Otto's entries include his requests and saved promises as well as his messages. `given` lists the facts he had on that turn.

## Monday 21 December, 19:15: Alex

**Alex (OP-1047):** It's gone seven and nothing's come. Is it still coming tonight, or when will it go out again?

**Otto:** OP-1047 late out for delivery — still coming tonight, or which day next? · Customer asks at 19:15 Mon 21 Dec whether OP-1047 is still coming tonight or when it will go out again.

Facts: parcel status "out for delivery"; depot message at 14:00 said it was back out after yesterday's delay; courier estimate was Mon 21 Dec 18:00 (now passed by 75 min); no scan since loading (last_scan is null), so I can't tell whether the driver attempted delivery.

Please ask the depot: (1) is the driver still out with this parcel tonight, and has an attempt been made; (2) if it isn't coming tonight, which day will the depot send it out again (and does the holiday period change that)? The customer is deciding whether to wait in this evening, so an answer tonight is what helps.

**Otto:** Follow-up · Whether OP-1047 is still coming tonight, or which day it goes out again · website by Mon 21 Dec 2026 20:15 · only if undelivered

**Otto:** Hi — I can see why you're wondering. Your parcel is still showing as out for delivery, but the courier's 6pm estimate has passed and there's been no new scan since it was loaded onto the van. "Out for delivery" only means it's on the van; it doesn't tell us how many stops are left, and the estimate is the courier's best guess rather than a guarantee. A late parcel can still turn up later the same evening, so it may yet come tonight.

What I can't see is whether the driver has attempted delivery — that would show on the tracking, and there's no scan. I've asked Dispatch to check with the depot whether it's still out with the driver tonight and, if not, which day it will go out again. That request is in their queue now, and I'll message you as soon as I hear back — and by 8:15pm at the latest if it hasn't arrived by then.

For what it's worth on what happens next: if the driver doesn't attempt delivery, the depot simply sends it out again on a day and route it chooses, with nothing for you to book. If the driver does attempt and takes it back, it waits at the depot until a redelivery is booked.

I'm an AI assistant, so if you'd rather speak to a person at any point, just say and I'll arrange it.

_Turn on OP-1047: {"given":[],"left_out":[]}; tools look_up, look_up, read_file, ask_colleague, make_follow_up, reply_

**Alex (OP-1047):** Please ask the depot which day it's going out.

**Otto:** Yes — that's exactly what I've asked Dispatch: which day the depot will send OP-1047 out again if it isn't coming tonight. The request is in their queue now, though nobody has picked it up yet. Dispatch aim to answer by 7:25pm.

I'll message you as soon as I hear back, and by 8:15pm at the latest if the parcel hasn't turned up by then.

_Turn on OP-1047: {"given":[],"left_out":[]}; tools reply_

_Otto's request: Answer by 21 Dec · 19:25 / 10 min left · Escalated / Otto · 21 Dec · 19:15 / Customer asks at 19:15 Mon 21 Dec whether OP-1047 is still coming tonight or when it will go out again. / Facts: parcel status "out for delivery"; depot message at 14:00 said it was back out after yesterday's delay; courier estimate was Mon 21 Dec 18:00 (now passed by 75 min); no scan since loading (last_scan is null), so I can't tell whether the driver attempted delivery. / Please ask the depot: (1) is the driver still out with this parcel tonight, and has an attempt been made; (2) if it isn't coming tonight, which day will the depot send it out again (and does the holiday period change that)? The customer is deciding whether to wait in this evening, so an answer tonight is what helps. / Claim request / Escalated at 21 Dec · 19:15_

**Robin:** The parcel is back at Croydon depot and wasn't tried today. Croydon sets its delivery routes at 07:30, and before then nobody can say which parcels are going out.

**Otto:** Which day will Croydon send OP-1047 out again? · Customer's parcel OP-1047 (out for delivery, courier estimate 18:00 Mon 21 Dec, now passed) needs a day for its next delivery attempt. Croydon depot has told us the parcel is back at the depot and wasn't attempted today, and that Croydon sets its delivery routes at 07:30, so before then nobody can say which parcels go out. Please check with Croydon depot after 07:30 on Tue 22 Dec which day OP-1047 will go out again, and whether it is on today's route. The customer is waiting on this answer; I will message them by 09:00 Tue 22 Dec, so an answer before then is useful.

**Otto:** Follow-up 1 changed

**Otto:** Follow-up · Which day Croydon depot will send OP-1047 out again · website by Tue 22 Dec 2026 09:00 · only if undelivered

**Otto:** I've heard back from Dispatch, who checked with Croydon depot: your parcel is back at Croydon depot and wasn't attempted today, so it isn't coming tonight. I'm sorry — that's not the news you were hoping for.

On which day it goes out: Croydon sets its delivery routes at 7:30am, and before then nobody at the depot can say which parcels are going out. So the day can't be confirmed until tomorrow morning. There's nothing you need to book — the depot will send it out on a day and route it chooses.

I've asked Dispatch to check with Croydon again after 7:30am tomorrow, and I'll message you by 9am tomorrow with which day it's going out (sooner if I hear before then). If it happens to arrive before I write, I'll leave you in peace.

_Turn on OP-1047: {"given":[],"left_out":[]}; tools read_file, read_file, ask_colleague, change_follow_up, reply, reply_

_Robin saves a draft about Croydon: “Croydon sets its delivery routes at 07:30. Before then nobody can say which parcels are going out. Holds and neighbour requests can be placed at any time.”_

## Before it's approved: Sam

**Sam (OP-1061):** Hi, my parcel hasn't turned up. Is it coming tonight?

**Otto:** OP-1061 out for delivery, estimate 16:00 passed — will it arrive tonight? · Customer asks whether parcel OP-1061 is still coming tonight. Status: out for delivery; courier estimate was Mon 21 Dec 16:00 and has passed; no scan since. It's now 19:15. Please ask the depot whether the driver still has the parcel on the van and whether delivery is expected this evening. If it won't be delivered today, please confirm whether the driver attempted delivery (so it would need a redelivery booking) or not (so the depot re-sends it on a day/route it chooses), and which day that would be.

**Otto:** Hi — sorry it hasn't turned up yet. Your parcel is showing as out for delivery, which means it was loaded onto the van, but the courier's estimate of 4pm has passed and there's been no new scan since. That estimate is only a best guess, so it can pass without the parcel being scanned again — it may still arrive this evening, but I can't see where the van is or how many stops are left, so I can't promise it will.

I've asked Dispatch to check with the depot whether the driver still has your parcel and whether it's expected tonight. They aim to get back to me by around 7:25pm, and I'll message you as soon as I hear anything.

_Turn on OP-1061: {"given":[],"left_out":[]}; tools look_up, ask_colleague, reply_

_Robin approves it._

## After it's approved: Sam

**Sam (OP-1061):** OK. So if it doesn't come tonight, when would I know whether it's going out tomorrow?

**Otto:** Offered · Whether your parcel is going out for delivery today (Tue 22 Dec), once Croydon sets its routes at 7:30am · website by Tue 22 Dec 2026 09:00 · only if undelivered

**Otto:** Good question — and the honest answer is that nobody can tell you before tomorrow morning.

Croydon, the depot handling your parcel, sets its delivery routes at 7:30am. Until then, no one there can say which parcels are going out that day. So the earliest you'd know whether it's going out on Tuesday is just after 7:30am tomorrow.

Two things that affect what happens next, which the tracking will show once the depot has looked:
- If the driver didn't attempt delivery today, the parcel simply goes out again on a day and route the depot chooses — there's nothing you need to book.
- If the driver did attempt delivery and took it back, it waits at the depot until a redelivery is booked.

Dispatch is still checking with the depot about tonight, and I'll message you as soon as I hear back (they aim to reply to me by around 7:25pm).

Would you like me to check again tomorrow morning, after 7:30, and let you know whether your parcel is going out that day? If it's been delivered by then, I won't bother you.

_Turn on OP-1061: {"given":[1],"left_out":[]}; tools look_up, look_up, offer_follow_up, reply_

_Knowledge says Otto had it on: ["OP-1061"]_

_Robin withdraws it._

## After it's withdrawn: Sam

**Sam (OP-1061):** Thanks. And what time does the depot decide what's going out?

**Otto:** 7:30am — that's when Croydon sets its routes for the day, so that's the point at which anyone there can say which parcels are going out.

So the earliest you'd know about Tuesday is just after 7:30am tomorrow. My offer still stands: I can check then and let you know whether your parcel is going out that day — and I won't message you if it's already been delivered. Just say yes if you'd like that.

Dispatch is still checking with the depot about tonight, and I'll message you as soon as I hear back.

_Turn on OP-1061: {"given":[],"left_out":[]}; tools look_up, look_up, reply_

## Another depot: Sam's Bromley parcel

**Sam (OP-1052):** When will this one arrive?

**Otto:** OP-1052 out for delivery, estimate 19:00 passed — check with depot · Parcel OP-1052 is out for delivery. It left the depot at 14:00 and the courier's estimate was 19:00 today (Mon 21 Dec), which has now passed with no further scan. The customer has asked when it will arrive. Please ask the depot whether the driver is still expected to deliver this evening, and if not, whether the driver attempted delivery and which day the parcel will go out again. I'll pass the answer on to the customer.

**Otto:** Offered · whether your parcel has arrived this evening, and any news from the depot · website by Mon 21 Dec 2026 21:30 · only if undelivered

**Otto:** Hi — your parcel is out for delivery, which means it's on the van. The courier's estimate was 19:00 today, and that has just passed without a new scan, so I can't tell you a firm time. It may still arrive later this evening.

I've asked Dispatch to check with the depot whether the driver is still expected tonight, and if not, which day it will go out again. I'll let you know as soon as I hear back.

If it would help, I can also check in with you at about 9pm this evening to see whether it's arrived.

_Turn on OP-1052: {"given":[],"left_out":[]}; tools look_up, ask_colleague, offer_follow_up, reply_
