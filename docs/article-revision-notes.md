# Five draft revisions after the two-day rehearsal

Editorial notes for the existing drafts under `E:\Blog\src\content\blog`. The drafts, cover images and published video are untouched. Keep the existing Otto artwork. These new stills come from the live browser rehearsals, with simulated SMS. They can replace the pilot screenshots wherever the article changes story.

## 1 · Who wakes the agent?

**Lead with the question Alex actually needs answered.** Replace the earlier 18:30 button, parcel picker and booking sequence with the [main journey](rehearsal/main/transcript.json). A possible opening follows.

> Alex has to leave at nine. The courier’s website still says his parcel is out for delivery, which is exactly what it said six hours ago. He could spend the next half hour refreshing the page. What he’d really like to know is whether there’s any point staying in.
>
> An hour earlier he’d asked Otto if the parcel was going to turn up tonight. Otto offered to text if there was still no delivery scan at half past eight. Alex said yes and closed the tab.
>
> When the text came, there was a small but important detail in it. Someone was already checking with the depot.

Use the [web agreement](rehearsal/main/01-agreement.png) after the second paragraph. Caption it “Alex agrees to a check in the conversation.” Follow with the [first text](rehearsal/main/02-delay.png). Its useful information is the action taken. Let Robin supply the breakdown. Hold back the mechanics of waking Otto until Alex gets a concrete promise for tomorrow. Use [the phone](rehearsal/main/04-plan.png) and finish on [Terri’s view](rehearsal/main/05-terri.png). The [shot list](recording-investigation.md) has a diagram for the explainer.

End with the driver confirming delivery. Keep the road closure as a separate sidebar or later post. The existing YouTube link shows the earlier pilot and needs a label if retained.

## 2 · The system you inherit

Keep the supplier discovery, frozen API and the bug that prevented a second booking. Introduce the boundary using [Robin’s screen](rehearsal/main/03-robin.png). Suggested alt text is “Dispatch sees Alex’s departure time beside the last courier scan.” Follow with the existing supplier diagram.

> The courier still had the parcel out for delivery. Robin had spoken to the depot and knew the van had broken down. Both records were worth keeping. One was the last scan. The other explained why there hadn’t been another one.

Explain the 12.1 comparison and missing webhook as separate experiments. Neither happens in Alex’s two-day take. Keep the Logistics status vocabulary unchanged in every diagram.

## 3 · Keeping promises

Use the [revised agreement](rehearsal/alternative/01-agreement.png) to make “quarter to nine” the opening problem. If the original job still fires at 20:25, the customer sees the bug. Show the replacement outcome and then the service’s [single holding text](rehearsal/alternative/06-holding.png). Suggested caption is “The phone gets an answer even while the depot is silent.”

Draw two lanes for a review and a contact deadline. A review can create work quietly. A contact deadline needs a receipt. Reuse the [case architecture](investigations.md#decisions-and-persistence). Keep the pilot’s Deep Agents checkpoints, outbox and webhook recovery in a clearly dated subsection. This take uses the LangChain tool loop, portal validation and a PostgreSQL investigation record. Its receipt confirms a simulated inbox entry. The previous physical handset test was separate.

## 4 · What should an agent remember?

Open with Terri’s first minute on shift. Crop or link [the actual handover](rehearsal/main/05-terri.png). Alt text could read “Terri sees Robin’s report, Alex’s midday departure and a text due by ten.” Show the source message behind the availability and distinguish it from yesterday’s constraint.

> Terri needs to know what happened to this parcel. A dispatcher handling another customer’s parcel tomorrow has a different question. Should one broken van change what they expect from Bromley depot?

Keep the proposed shared-memory design as a question. A private call note stays out of the planner. A verified finding belongs to its case. Neither establishes a general pattern about the depot.

## 5 · Does an agent get better at its job?

Lead with two sentences that sound almost the same. “I’m only home until noon” and “I won’t be home until noon” should produce opposite availability records. Use one [scorecard example](evaluation/confirmation/investigation_scorecard.jsonl), then explain how a plausible answer can conceal a wrong timer.

Put the baseline, failures, repeats and model identifier in a small linked [results note](morning-report.md). The current tests measure changes to software and model behaviour. The larger proposed learning experiment, including its 800 trials, still needs to be run. Avoid presenting the repeat runs as independent customers or a measured improvement from stored experience.
