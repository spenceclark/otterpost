# The story through the running app · 24 December 2026

Live model, Logistics 12.1, the story fixture and the real portal, worker and database. Alex, Robin and the clock were driven by a script. The customer lines were fixed in advance, and Otto had no script.

```text

===== OP-1082
21T14:00 Depot: Your parcel is back out for delivery after yesterday’s delay.

21T19:15 Alex Morgan: Hi, my parcel was delayed yesterday too. I'm going out soon and won't be back until 9. Can you text me if it isn't going to make it tonight?

21T19:15 Otto: Hi — thanks for letting me know.

OP-1082 is out for delivery and the courier's current estimate is 8pm, but that's only their best guess, not a guarantee — the last scan was at 2pm.

I've set up a text to you for about 8:15pm: if the parcel hasn't been delivered by then, I'll text you to tell you so. If it has arrived, you won't hear from me.

I've also asked our Dispatch team to check with the depot whether the driver is likely to reach you tonight, and I'll pass on what I hear.

21T20:05 Simulated SMS: Hi — it's just after 8pm and OP-1082 still hasn't been delivered. The courier's 8pm estimate has passed, and the last scan is still 2pm, when it went out for delivery. It may still turn up later tonight, or it may go back to the depot and out again on another route.

I've chased our Dispatch team for word from the depot about tonight, and I'll let you know as soon as I hear anything.

21T20:05 Alex Morgan: Ok. I'm only in until 10 tomorrow, can you find out if it'll make it before then?

21T20:05 Otto: Thanks for waiting — I've heard back from the Bromley depot.

OP-1082 is back at the depot now, so it won't be coming tonight. Morning routes are set at 08:30 tomorrow, so it will go out again on a morning route.

I can't promise it'll be with you before 10am, though: the depot sets its morning routes at 08:30 and doesn't give a delivery time. I've asked Dispatch to check with the depot whether it can be delivered before 10, and I'll text you by 9am tomorrow with what I find out (only if it hasn't arrived by then).

If you're out after 10, you could ask for it to be left in a safe place or with a neighbour — just tell me and I'll pass that to the depot. The driver decides on the day whether it's safe to do.

22T08:42 Alex Morgan: I'll be gone by then! can my neighbour take it? number 12, Mrs Shah

22T08:42 Simulated SMS: Yes — I've asked Dispatch to pass your request to the Bromley depot and driver: leave OP-1082 with your neighbour at number 12, Mrs Shah.

The driver decides on the day if it's safe, and as it's already out on this morning's route the request may not reach them in time. If it's left with Mrs Shah as asked, it counts as delivered.

The depot says it's on this morning's route, estimated 10:00–11:00 — so not before 10.

I'll text you when I hear if the request got through.

-- 21T19:15 committed The customer wrote message 2. 9.5 s $ 0.0016141968
     make_follow_up {"about": "Whether OP-1082 has been delivered tonight — I'll text you if it hasn't", "channel": "sms", "check_at": "2026-12-21T20:00", "contact_by": "2026-12-21T20:15", "standby_message": "OtterPost: an update on OP-1082 — it hasn't been delivered yet and the  -> {"follow_up": 1, "scheduled": "Whether OP-1082 has been delivered tonight — I'll text you if it hasn't · text by Mon 21 
     ask_colleague {"title": "Check with depot: will OP-1082 be delivered tonight?", "urgent": true, "details": "Customer of OP-1082 (out for delivery, last scan 14:00, courier estimate 20:00) is going out soon and won't be home until 21:00. They've asked to be told if the parce -> {"result": "Added to Dispatch's queue.", "request": 1, "progress": "Nobody in Dispatch has picked it up yet, so the depo
-- 21T20:05 committed Dispatch hasn't answered request 1, expected by Mon 21 Dec 2026 19:25. Follow-up 1 is due: Whether OP-1082 has been delivered tonight — I'll text you if it hasn't. The customer hears from you by Mon 21 Dec 2026 20:15. 12.7 s $ 0.0013412604
     ask_colleague {"title": "Check with depot: will OP-1082 be delivered tonight? (chase, 20:05)", "urgent": true, "details": "Chasing request 1 — nobody has picked it up yet and the customer's deadline has passed. Update 20:05: OP-1082 still shows \"out for delivery\"; the cou -> {"result": "Added to the open request.", "request": 1, "progress": "Nobody in Dispatch has picked it up yet, so the depo
     set_reminder {"at": "Mon 21 Dec 2026 21:30", "note": "Check OP-1082: has it been delivered? Any reply from Dispatch (request 1)? Customer is back around 21:00 — decide whether to update them."} -> {"reminder_at": "Mon 21 Dec 2026 21:30"}
-- 21T20:05 superseded Dispatch answered request 1. 30.1 s $ 0.002647572
     offer_follow_up {"about": "Whether OP-1082 goes out for delivery tomorrow morning", "channel": "sms", "check_at": "2026-12-22T08:45", "contact_by": "2026-12-22T09:15", "standby_message": "Hi — I've checked on OP-1082 this morning. It hasn't been delivered yet; I'll be in touc -> {"offer": 1, "result": "Offered with your reply. Not scheduled yet."}
     set_reminder {"at": "2026-12-22T08:45", "note": "Check OP-1082: did it go out on a morning route after the 08:30 route set? Customer may have accepted the SMS follow-up offer."} -> {"reminder_at": "Tue 22 Dec 2026 08:45"}
-- 21T20:05 committed Dispatch answered request 1. The customer wrote message 15. 20.4 s $ 0.0016506480
     remember {"note": "Customer is only in until 10:00 on Tue 22 Dec and asked whether OP-1082 can be delivered before then. Bromley depot: parcel is back at the depot; morning routes are set at 08:30 tomorrow.", "message": 15} -> {"saved_note": 1}
     ask_colleague {"title": "OP-1082 — can it be delivered before 10:00 tomorrow (Tue 22)?", "details": "Customer is only in until 10:00 tomorrow, Tue 22 Dec, and has asked whether OP-1082 can be delivered before then. Bromley depot has told us the parcel is back at the depot a -> {"result": "Added to Dispatch's queue.", "request": 2, "progress": "Nobody in Dispatch has picked it up yet, so the depo
     make_follow_up {"about": "Whether OP-1082 can be delivered before 10am on Tue 22 Dec", "channel": "sms", "check_at": "2026-12-22T08:30", "contact_by": "2026-12-22T09:00", "standby_message": "Hi — an update on OP-1082: it's due to go out on a morning route today. I haven't be -> {"follow_up": 2, "scheduled": "Whether OP-1082 can be delivered before 10am on Tue 22 Dec · text by Tue 22 Dec 2026 09:0
-- 22T08:42 superseded Your reminder: Check OP-1082: has it been delivered? Any reply from Dispatch (request 1)? Customer is back around 21:00 — decide whether to update them. Dispatch hasn't answered request 2, expected by Mon 21 Dec 2026 20:35. Follow-up 2 is due: Whether OP-1082 can be delivered before 10am on Tue 22 Dec. The customer hears from you by Tue 22 Dec 2026 09:00. 17.5 s $ 0.001565315
     ask_colleague {"title": "URGENT — OP-1082: is it on a morning route and can it be delivered before 10:00 today?", "urgent": true, "details": "Chasing request 2 — nobody in Dispatch has picked it up yet and the customer's deadline is 10:00 today (Tue 22 Dec). It's now 08:42  -> {"result": "Added to the open request.", "request": 2, "progress": "Nobody in Dispatch has picked it up yet, so the depo
     make_follow_up {"about": "Whether OP-1082 is on a morning route and can be delivered before 10am", "channel": "sms", "check_at": "Tue 22 Dec 2026 09:05", "contact_by": "Tue 22 Dec 2026 09:20", "standby_message": "Morning — an update on OP-1082: I still don't have confirmatio -> {"follow_up": 3, "scheduled": "Whether OP-1082 is on a morning route and can be delivered before 10am · text by Tue 22 D
-- 22T08:42 committed Your reminder: Check OP-1082: has it been delivered? Any reply from Dispatch (request 1)? Customer is back around 21:00 — decide whether to update them. Dispatch hasn't answered request 2, expected by Mon 21 Dec 2026 20:35. Follow-up 2 is due: Whether OP-1082 can be delivered before 10am on Tue 22 Dec. The customer hears from you by Tue 22 Dec 2026 09:00. Dispatch answered request 2. The customer wrote message 23. 17.5 s $ 0.002432634
     ask_colleague {"title": "OP-1082: customer asks for parcel to go to neighbour at no. 12 (Mrs Shah)", "urgent": true, "details": "OP-1082 is out for delivery on this morning's route (Bromley depot, estimated window 10:00–11:00). The customer will be out from 10:00 and has as -> {"result": "Added to Dispatch's queue.", "request": 3, "progress": "Nobody in Dispatch has picked it up yet, so the depo
     make_follow_up {"about": "Whether the request to leave OP-1082 with your neighbour Mrs Shah (no. 12) reached the driver", "channel": "sms", "check_at": "Tue 22 Dec 2026 08:52", "contact_by": "Tue 22 Dec 2026 08:55", "only_if_undelivered": true} -> {"follow_up": 3, "scheduled": "Whether the request to leave OP-1082 with your neighbour Mrs Shah (no. 12) reached the dr
support: [{"id": 3, "about": "Whether the request to leave OP-1082 with your neighbour Mrs Shah (no. 12) reached the driver", "check_at": "2026-12-22T08:52:00+00:00", "contact_by": "2026-12-22T08:55:00+00:00", "channel": "sms", "only_if_undelivered": true, "state": "active"}]
```
