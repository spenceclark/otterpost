# A real text in Otto's own words · 24 December 2026

The app sent this through Twilio's IE1 region to the allow-listed phone, using the live model and the standard frozen Logistics build. A script typed Alex's message and moved the clock. Twilio's signed receipt recorded it as **delivered**. It used seven segments.

> **14:00 Alex, on the website:** Hi, I'm heading out so I won't see this page. If the parcel still isn't here at half six, can you text me to let me know?
>
> **14:00 Otto, on the website:** Hi — yes, that's all set. Your parcel OP-1047 is out for delivery today, with an estimated arrival of 6pm. If it still hasn't arrived by 6:30pm, I'll text you then to let you know where things stand. If it's delivered before that, you won't hear from me — no news is good news.
>
> **18:25 Otto, by text:** Hi — Otto from OtterPost. It's 6:30 and OP-1047 hasn't arrived yet. It's still showing as out for delivery, but the courier's 6pm estimate has passed and there's been no new scan since it went on the van. It may still come later this evening; if not, it goes back to the depot and out again on another route. I've asked Dispatch to check with the depot, and I'll text you again by 8:30pm if it still hasn't arrived.

He chose the time, asked Dispatch to check with the depot and saved the second follow-up himself. He says it is 6:30, but the clock said 18:25.

**Not tested on the real phone:** a reply and STOP. Both need the number's incoming webhook to point at the tunnel, and someone holding the phone. They pass against a [stand-in for Twilio](../../../evals/test_twilio.py) with real signatures.
