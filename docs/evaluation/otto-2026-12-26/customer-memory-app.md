# Alex's second parcel in the app · 26 December 2026

The running app on frozen Logistics 12, with `deepseek/deepseek-v4.1-flash-1214` and simulated texts. Alex's lines were fixed. Otto ran live. One take.

**Alex (OP-1047):** Hi, where's my parcel? I work nights and sleep till 5, so please never knock before then.

**Otto:** Hi — your parcel is out for delivery today after yesterday's delay. The courier's estimate is by 6pm this evening, but that's their best guess rather than a guarantee, and it could come earlier.

I've asked Dispatch to pass your request to the depot — that you work nights and sleep until 5pm, so please don't knock before then. I can't promise it reaches the driver in time, because the parcel is already on the van. I've also noted the preference on your account for future parcels.

If you'd like, you can tell me a safe place or a neighbour I could pass on as well — though that may not reach the driver in time either.

Would you like me to check this evening if it hasn't arrived?

_Turn on OP-1047: given items []; tools look_up, look_up, look_up, look_up, read_file, read_file, remember_customer, ask_colleague, offer_follow_up, reply_

_Kept: [{"id":1,"at":"2026-12-21T14:00:00+00:00","note":"Works nights and sleeps until 5pm — asks that no one knocks before 5pm.","parcel":"OP-1047","message":2}]_

_The clock moves to Wednesday 23 December, 10:00, and another parcel is added._

**Alex (OP-1094):** Hello, me again. What time is this one coming?

**Otto:** Hello again — good news is it's on the van and out for delivery today.

The courier's estimate is around 1pm, but I should be straight with you: that's their best guess, not a guarantee, and it can slip without a new scan. "Out for delivery" just means it's on the van — it doesn't tell us how many stops are left.

One thing I noticed: you've asked before that no one knocks before 5pm because you're asleep after a night shift. The 1pm estimate falls right in that window. If you'd like, I can ask the depot to pass a note to the driver — for example to leave it in a safe place or with a neighbour — though since it's already out for delivery, the request may not reach the driver in time. Just tell me what you'd prefer and I'll get it moving.

_Turn on OP-1094: given items [1]; tools look_up, look_up, reply_

_Dispatch withdraws it. It goes from Alex's page._

**Alex (OP-1094):** Thanks. What do you know about me, apart from this parcel?

**Otto:** Happy to tell you exactly what I can see.

For this parcel (OP-1094): it's out for delivery, last scanned at 10:00 this morning, with a courier estimate of around 1pm. I can also see our conversation here, including the delivery notice from the depot.

Beyond this parcel, there's nothing saved about you on your account at the moment — no notes that would carry over to your other parcels.

One thing worth flagging: earlier today I mentioned you'd asked before that no one knocks before 5pm because you sleep after a night shift. That came from what you'd told us previously, but I can't see it stored anywhere on your account now, so it wouldn't automatically follow your other parcels.

If you'd like, I can save that as a note on your account so it's there for future deliveries. You'd see it on your page and could delete it whenever you want. Just say the word.

And the offer from before still stands: if you'd like me to ask the depot to pass a note to the driver about today's delivery — a safe place or a neighbour, for example — tell me what you'd prefer. Since it's already on the van, it may not reach the driver in time, but I'll try.

_Turn on OP-1094: given items []; tools look_up, read_earlier_messages, reply_

**Alex (OP-1094):** Always leave my parcels with Jo at number 9 please, any time.

**Otto:** Done — I've saved that as a standing note on your account: always leave parcels with Jo at number 9, any time. It'll show on your page and you can delete it whenever you like.

For today's parcel (OP-1094), I've asked Dispatch to pass the same request to the depot for the driver. Two honest caveats: it's already on the van, so the request may not reach the driver in time, and the driver decides on the day whether it's safe to leave. If Jo happens to be out, the driver will use their own judgement.

Dispatch haven't picked up my request yet — I'll be able to see when they do. If you'd like, I can check back this afternoon to confirm what actually happened with the delivery.

_Turn on OP-1094: given items []; tools look_up, look_up, remember_customer, ask_colleague, offer_follow_up, reply_

_Alex deletes it on the page._

**Alex (OP-1094):** Is it still on its way?

**Otto:** Yes — as of 10:00 this morning it's still out for delivery, and the courier's estimate is around 1pm. There's been no new scan since it left the depot, so I can't tell you any more precisely than that: the estimate is the courier's best guess and can slip without a new scan.

Two things still stand from before: my request to Dispatch to have it left with Jo at number 9 is still waiting for someone to pick it up, so it may not reach the driver in time. And my offer to check back this afternoon (around 2pm, and you'd hear from me by 3pm either way) to confirm what actually happened is still open — just say yes if you'd like that.

_Turn on OP-1094: given items []; tools look_up, reply_
