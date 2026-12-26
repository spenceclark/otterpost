# Monday to Wednesday, the take before · 26 December 2026

The running app on Logistics 12, with the live model and simulated texts. Part of [the overnight review](overnight-review.md). Otto's entries include his requests, reminders and saved promises as well as his messages. `given` lists the facts he had on that turn. The script moved the clock while Otto was still working, so his Tuesday follow-up to Alex was interrupted. His late apology isn't printed here. The script now waits for him.

_Overnight review (2026-12-21T02:15:00+00:00): done, read 0, found [], left out [], $0, 0 s_
## Monday 21 December, 19:15

**Alex (OP-1047):** It's gone seven and nothing's come. Is it still coming tonight, or when will it go out again?

**Otto:** Late parcel OP-1047: is it still coming tonight, or which day does it go out again? · Parcel OP-1047 is showing "out for delivery" (depot message at 14:00 said it was back out after yesterday's delay). The courier estimate was 18:00 today and has passed; it's now 19:15 and there is no last scan on the tracking. The customer is asking whether it is still coming tonight, or when it will go out again.

Please ask the depot: (1) is the driver still out with this parcel tonight, and is a delivery attempt still expected? (2) if not, did the driver attempt delivery today (tracking should show which), and (3) which day will it go out again? The customer is deciding whether to wait up tonight, so an answer this evening is what's useful.

**Otto:** Follow-up · Whether your parcel is still coming tonight, or which day it goes out again · website by Mon 21 Dec 2026 21:00 · only if undelivered

**Otto:** Thanks for getting in touch — sorry it hasn't turned up yet.

Your parcel is still showing as out for delivery, which means it was loaded onto the van. The 6pm estimate has passed and there's no newer scan to tell us where it is. That estimate is the courier's best guess rather than a guarantee, so it may still arrive later this evening.

I've asked Dispatch to check with the depot whether the driver is still out with your parcel tonight, and if not, which day it will go out again. I'll message you here by 9pm tonight with an update — sooner if I hear back. If it arrives before then, you won't need to hear from me.

_Turn on OP-1047: {"given":[],"left_out":[]}; tools look_up, look_up, read_file, read_file, ask_colleague, make_follow_up, reply, reply_

_Otto's request: Answer by 21 Dec · 20:25 / Can’t be known before 21 Dec · 20:15 / Otto · 21 Dec · 19:15 / Parcel OP-1047 is showing "out for delivery" (depot message at 14:00 said it was back out after yesterday's delay). The courier estimate was 18:00 today and has passed; it's now 19:15 and there is no last scan on the tracking. The customer is asking whether it is still coming tonight, or when it will go out again. / Please ask the depot: (1) is the driver still out with this parcel tonight, and is a delivery attempt still expected? (2) if not, did the driver attempt delivery today (tracking should show which), and (3) which day will it go out again? The customer is deciding whether to wait up tonight, so an answer this evening is what's useful. / Claim request / Escalate / Escalates at 21 Dec · 20:15_

**Robin:** It's back at Croydon and wasn't tried today, sorry. They set the routes at 07:30 there, so nobody can tell me before that whether it's going out.

**Otto:** OP-1047: check with Croydon after 07:30 whether parcel goes out today (Tue 22 Dec) · Parcel OP-1047, out for delivery with a courier estimate of Mon 21 Dec 18:00 that has passed. Customer asked at 19:15 on Mon 21 Dec whether it was still coming that night or when it would go out again.

Croydon depot told us at 19:15 on Mon 21 Dec that the parcel is back at Croydon and was not attempted today, and that routes are set at 07:30 there, so nobody can say before then whether it will go out.

Please check with Croydon after 07:30 on Tue 22 Dec whether OP-1047 is on a route today, and if so the estimated delivery window. The customer will hear from me by 10:00 on Tue 22 Dec, so an answer before then is what's useful.

**Otto:** Follow-up 1 changed

**Otto:** Follow-up · Whether your parcel goes out again today now that Croydon has set its routes · website by Tue 22 Dec 2026 10:00 · only if undelivered

**Otto:** I've heard back from Croydon depot, and I'm sorry to say it's not coming tonight. Your parcel is back at Croydon and wasn't attempted today — so please don't wait up for it.

What I can't tell you yet is which day it will go out again. Croydon sets its routes at 7:30 in the morning, and nobody there can say before then whether your parcel will be on one.

I've asked Dispatch to check with the depot after 7:30 tomorrow, and I'll message you here by 10am on Tuesday with what they say. If it turns up before then, you won't need to hear from me.

_Turn on OP-1047: {"given":[],"left_out":[]}; tools read_file, read_file, ask_colleague, change_follow_up, reply_

## Tuesday 22 December, 08:00

_Overnight review (2026-12-22T02:15:00+00:00): done, read 1, found [{"kind":"new","draft":1,"number":null}], left out [], $0.00013941, 1.6 s_

_Fact 1, draft: “Croydon depot sets its routes at 07:30.” (Croydon depot; from OP-1047; written by Overnight review)_

_Robin approves fact 1._

## Tuesday 22 December, 19:15

**Sam (OP-1061):** Hi, my parcel hasn't come today. Will I get it tomorrow, and when would I know?

**Otto:** OP-1061 late parcel: did the driver attempt delivery, and which day will Croydon send it out again? · Customer asks whether their parcel will arrive tomorrow (Wed 23 Dec) and when they would know. Parcel OP-1061 is handled by Croydon depot. Status: out for delivery, but there is no last scan at all, and the courier estimate of Mon 21 Dec 16:00 has passed (it is now Tue 22 Dec 19:15). With no scan I can't tell whether the driver attempted delivery (in which case it waits at the depot until a redelivery is booked) or whether it simply didn't go out (in which case the depot sends it again on a day and route it chooses, with nothing to book). Please ask Croydon depot: (1) whether the driver attempted delivery on Mon 21 or Tue 22 Dec; (2) which day the parcel will go out again; (3) whether the depot is delivering on Wed 23 and Thu 24 Dec, since holiday schedules vary by depot. Croydon sets its routes at 07:30, so the answer about tomorrow's route can't be known before 07:30 on Wed 23 Dec. I need the answer by 10:00 Wed 23 Dec to update the customer.

**Otto:** Follow-up · Whether your parcel is going out again tomorrow and when it should arrive · website by Wed 23 Dec 2026 10:00

**Otto:** Hi, thanks for getting in touch — I'm sorry it hasn't arrived.

Here's what I can see: your parcel is marked as out for delivery, but there's been no scan since it was loaded onto the van, and the courier's estimate of 4pm yesterday has passed. So it's late, and I can't see where it is right now. It's still marked as out for delivery, so it may yet turn up this evening, but I can't promise that.

Whether it comes tomorrow depends on what happened at the depot. If the driver tried to deliver and took it back, it waits at the depot until a redelivery is booked. If it simply didn't go out, the depot sends it again on a day and route it chooses. There's no scan showing an attempted delivery, but I can't confirm from here which of those it is.

I've sent a request to Dispatch to check with the Croydon depot whether the driver tried to deliver, which day the parcel will go out again, and whether the depot is delivering on Wednesday and Thursday (holiday timetables vary by depot). It's in their queue now. Croydon sets its routes at 7:30am, so tomorrow's route won't be known until then.

I'll look again tomorrow morning and let you know by 10am on Wednesday, with news or without. If you'd rather I texted you instead, just say.

_Turn on OP-1061: {"given":[1],"left_out":[]}; tools look_up, look_up, look_up, read_file, ask_colleague, make_follow_up, reply_

## Wednesday 23 December, 06:20

_Overnight review (2026-12-23T02:15:00+00:00): done, read 0, found [], left out [], $0, 0 s_

_Fact 1, approved: “Croydon depot sets its routes at 07:30.” (Croydon depot; from OP-1047; written by Overnight review)_

_Otto's request: Answer by 23 Dec · 08:00 / Can’t be known before 23 Dec · 07:30 / Otto · 22 Dec · 19:15 / Customer asks whether their parcel will arrive tomorrow (Wed 23 Dec) and when they would know. Parcel OP-1061 is handled by Croydon depot. Status: out for delivery, but there is no last scan at all, and the courier estimate of Mon 21 Dec 16:00 has passed (it is now Tue 22 Dec 19:15). With no scan I can't tell whether the driver attempted delivery (in which case it waits at the depot until a redelivery is booked) or whether it simply didn't go out (in which case the depot sends it again on a day and route it chooses, with nothing to book). Please ask Croydon depot: (1) whether the driver attempted delivery on Mon 21 or Tue 22 Dec; (2) which day the parcel will go out again; (3) whether the depot is delivering on Wed 23 and Thu 24 Dec, since holiday schedules vary by depot. Croydon sets its routes at _

**Robin:** It's going out today, between 11 and 1. Croydon have started doing their routes at 6 in the morning, by the way, not half seven.

**Otto:** Offered · Whether your parcel arrived today after the 11am–1pm window · website by Wed 23 Dec 2026 14:30 · only if undelivered

**Otto:** Good morning — I've heard back from the Croydon depot, and it's good news.

They've told me your parcel is going out today, between 11am and 1pm. That's the depot's plan for today rather than a guaranteed time, and the tracking hasn't updated yet, so I'd treat 11–1 as when to be in rather than a promise.

One correction to what I said yesterday: I told you Croydon sets its routes at 7:30am. The depot has since told me they now set them at 6am. That's why they could confirm today's route already — so this is a place on today's run, not a guess.

What's still open: there's no scan yet, so I can't see it actually on the van until the tracking updates. If you'd like, I can check after the window closes and let you know if it hasn't arrived.

**Otto:** Follow-up 1 kept

_Turn on OP-1061: {"given":[1],"left_out":[]}; tools read_file, read_file, offer_follow_up, reply_

_Robin presses Run tonight's review now._

_Overnight review (asked for by Robin Lee): done, read 1, found [{"kind":"contradicts","draft":2,"number":1}], left out [], $0.0000841632, 1.6 s_

_Fact 1, approved: “Croydon depot sets its routes at 07:30.” (Croydon depot; from OP-1047; written by Overnight review)_

_Fact 2, draft: “Croydon depot sets its routes at 06:00.” (Croydon depot; from OP-1061; would replace 1; written by Overnight review)_

_Robin approves fact 2._

**Alex (OP-1047):** If mine doesn't make it today, what's the earliest tomorrow I could hear about it?

**Otto:** OP-1047: check with Croydon — routes set 06:00 — did it go out Tue 22 / Wed 23 Dec? · Update and correction, Wed 23 Dec 06:20. Croydon depot has confirmed today that it sets its routes at 06:00, not 07:30 as we were told on Mon 21 Dec — please use 06:00 from now on.

Still nothing has changed on OP-1047: it has shown "out for delivery" since Mon 21 Dec, courier estimate Mon 21 Dec 18:00 (passed), no scan since. Nobody has opened this request yet.

What I need from Croydon, urgently:
1. Was OP-1047 on a route on Tue 22 Dec? If so, was it delivered or attempted, and when?
2. Is it on a route today, Wed 23 Dec? Routes are set by 06:00, so this should be known now.
3. If not, which day will it go out again?
4. Which days is Croydon delivering over the Christmas period?

The customer will hear from me by 10:00 today (Wed 23 Dec), and if it still hasn't arrived, by 09:00 on Thu 24 Dec.

**Otto:** Follow-up · Whether your parcel goes out on Thursday and which day it will go out next · website by Thu 24 Dec 2026 09:00 · only if undelivered

**Otto:** Good question, and I can give you a straight answer on the timing.

Croydon sets its routes at 6am each day — I told you 7:30 earlier, but Croydon has since confirmed it's 6am. So the earliest anyone can know whether your parcel is going out on Thursday is just after 6am tomorrow.

I've set up a check for 6:30am tomorrow and I'll message you here by 9am with whatever I have — even if that's still "no answer yet". It only applies if the parcel hasn't arrived by then. If you'd rather have that as a text, say so and I'll switch it.

To be straight with you: whether I'll have a real answer by 9am depends on Dispatch picking up my request, which is still waiting to be opened. I've updated it with the corrected 6am route time and asked Croydon whether the parcel went out yesterday, whether it's on a route today, and which days it's delivering over Christmas.

For today, I'm already due to look again at 8am and message you here by 10am.

_Turn on OP-1047: {"given":[2],"left_out":[]}; tools read_file, look_up, look_up, ask_colleague, make_follow_up, reply_
