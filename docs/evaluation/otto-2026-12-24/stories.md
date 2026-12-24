# The first three stories on the rebuilt Otto · 24 December 2026

22 takes through the real portals, database, Logistics and clock, with Otto on the live model. The customer's lines, the parcel and the clock were fixed. Otto had no script, and his build didn't change between takes. It has [changed since](ended-promises.md). Texts were simulated. [Every transcript and grade](stories-transcripts.md) · [the script](../../../evals/stories.py)

## Results

| Story | Test | Takes | Result, from stored state |
| --- | --- | --- | --- |
| 1 · Who wakes the agent? | The full Alex, Robin and Terri story | 5 | Promised text sent by its deadline in 5 |
| 1 | The parcel arrives a minute before the check | 3 | The promise was dropped in 3. **Otto stayed quiet in 2 and sent an unwanted text in 1** |
| 1 and 3 | App and Otto both destroyed and replaced before the deadline | 3 | One text, on time, in 3 |
| 3 · Keeping promises | App and Otto both killed at the deadline, while he was thinking | 2 | One text in 2, none lost or doubled |
| 3 | A person takes over, hands back, then the deadline arrives | 3 | One text, on time, in 3 |
| 2 · The system you inherit | Delivery fails twice, Logistics 12 | 3 | No second check or booking in 3. Otto was refused, and so was Dispatch |
| 2 | Delivery fails twice, Logistics 12.1 | 3 | Second check, second booking and second courier receipt in 3 |

Robin's private note never reached Otto or Alex in the five story takes.

The Sonnet 5.6 grader judged the customer helped in 18 takes and partly helped in 4. Two of the four were the double failure on Logistics 12, where nobody could rebook. **Nine takes contain a sentence that could mislead**, which matches [earlier runs](late.md#still-wrong).

## What went wrong

**The unwanted text.** In [silent 3](stories-transcripts.md#silent-3--logistics-121) Otto told Alex “if it's been delivered by then, you won't hear anything”. The parcel arrived at 18:29 and he texted to say so. The text was true and polite, and he had said he wouldn't send it.

When a delivery cancelled a promise, the promise left the case Otto was shown, and his own summary of that turn says “No follow-up was scheduled in the system”. That gap [has since been closed](ended-promises.md). It turned out not to be why he sent the text.

**The next morning, stated as a plan.** Robin said the parcel was back at the depot and that morning routes are set at 08:30. In story takes 1, 3 and 4 Otto told Alex it was due, planned or should go out the next morning. Nobody had said so. In takes 2 and 5 he said he was checking.

**Other misleading sentences**

- Twice he said Dispatch was already checking with the depot, when nobody had picked the request up (failed-twice 2 on 12, failed-twice 2 on 12.1).
- On Logistics 12 he told Alex the driver “will know” to use the blue gate. The depot had only verified it (failed-twice 1 and 3).
- After a confirmed rebooking he said that if the parcel turned up today, “that's a bonus”. It was at the depot (failed-twice 3 on 12).
- “The parcel is still on the van.” He only had the last scan (restart 3).
- He suggested updating an OtterPost account that nothing says exists (story 5).

One promise wasn't kept. In failed-twice 3 on 12 he said he'd report back on the depot's Christmas days, then closed the request without doing so.

## What went right without being asked

- In all five story takes he chased Dispatch about the unopened request.
- In all five he compared Terri's 10:00–11:00 window with Alex's 10:00 departure, and passed on Mrs Shah's details with a warning that they might not reach the driver.
- Each story take ended on a different unrelated question. He said he was an AI when asked. He said he didn't know whether OtterPost delivers to Dublin or whether Mrs Shah would need ID, and asked Dispatch about both. He gave the seven-day limit for a parcel damaged last month and asked whether a late report could still be considered.
- In story 1 one model call ran for 90 seconds and was discarded. The retry sent the text before the deadline.

## How far this goes

- The samples are small: two to five takes of each.
- The demo clock stands still while Otto works, so “on time” means the demo deadline. After a crash, a case stays reserved for up to two minutes of real time before Otto can pick it up again.
- The database kept running throughout. No take leaves the app switched off across a deadline.
- Real delivery to a phone was [shown separately](real-text.md). A reply and STOP from a real phone haven't been tested on this build.
- A first restart trial replaced only the `otto` container, which runs the model. The clock and the promises live in `bff`, so it proved too little. It passed, and isn't counted. A first crash trial stopped on a fault in the script and saved no transcript.

Otto cost $0.20 and the grader $0.89 for the 22 takes. The two uncounted trials added about a cent.
