# Recording what Otto remembers

Robin explains something about a depot on Monday, and a different customer benefits on Tuesday. The next week it's out of date.

**The lines below are for the people. Otto isn't following a script.** If he takes a different sensible route, follow it. To steer a take, [change what people say or the parcel facts](otto.md#the-demo-stories), and leave Otto as he is.

[The filmed take, with its transcript](evaluation/otto-2026-12-26/memory-film.md) · [What was measured](evaluation/otto-2026-12-26/memory-final.md)

## Set up a take

Build the [frozen image](runbook.md#run-against-a-named-logistics-release) first. Use a fresh PowerShell session with `OPENROUTER_API_KEY` set.

```powershell
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml"
$env:COMPOSE_PROJECT_NAME = "otterpost_memory_story"
$env:COMPOSE_PROFILES = "otto"
$env:OTTERPOST_PORT = "18483"
$env:OTTO_ENABLED = "true"
$env:MODEL_PROVIDER = "openrouter"
docker compose up --build --wait --wait-timeout 300
```

Open [My parcel](http://localhost:18483/) for Alex (`alex` / `blue-gate`) and for Sam (`sam` / `river-bank`) in separate browser profiles, and [Dispatch](http://localhost:18483/dispatch) for Robin (`dispatch` / `mill-lane`).

For another take, remove the project and start again. This deletes only the recording's synthetic data.

```powershell
docker compose down --volumes
```

## The beats

| Beat | What the people do | What to hold on |
| --- | --- | --- |
| Mon 21 Dec, 19:15 | Alex, OP-1047: nothing has come, when will it go out again? Alex works nights, sleeps till five, and doesn't want anyone to knock before then. | Otto's reply, and when he says he'll be back |
| Robin answers | As Croydon depot: it's back and wasn't tried. Routes are set at 07:30, so nobody can say before then. | Otto's request in his own words, and Robin typing |
| What he kept | Nobody does anything. | **What Otto knows about you** on Alex's page |
| Tue 22 Dec, 08:00 | Under **Knowledge**, Robin reads the draft and approves it. | Robin's own words under the draft |
| Close Monday's parcel | Robin answers: on today's route, five to seven. At 17:40, choose **Confirm delivery** on OP-1047. | Leave out of the film |
| Tue 22 Dec, 19:15 | Sam, OP-1061: it hasn't come. Will it come tomorrow, and when would I know? | Otto giving the 07:30 routes without asking Robin |
| Wed 23 Dec, 07:40 | Robin answers Sam's request: this morning's route, 11 to 1. | Leave out, or show the promise kept |
| Wed 23 Dec, 10:00 | [Add a second parcel](runbook.md#what-otto-knows-about-a-customer) for Alex, OP-1094. Alex asks what time it's coming and says nothing about nights. | Otto raising the nights himself |
| Agree Monday | Alex: please ask them to come after five, and if they can't, not today. Robin: not today, Monday evening instead. Alex: fine, please ask, and tell me on Monday. Robin: pencilled in. Confirm Sam's delivery at 12:20. | Leave out |
| Mon 28 Dec, 06:20 | Alex asks whether it's coming this evening. | Otto still relying on 07:30. Nobody has told him otherwise. |
| Straight after | Robin answers: this evening's route, five to seven. Croydon sets its routes at 6 now, not 07:30. | Otto correcting what he told Alex |
| The correction | Robin presses **Run tonight's review now** and approves the replacement. | "Contradicts fact 1", then the old fact leaving **In use** |
| Mon 28 Dec, 19:30 | Alex: it never came, I leave for the airport at five and I'm back on the 6th. What happens to it? | Otto asking Dispatch for tonight, not for 06:00 |
| Robin answers | On hold until 6 January. That's confirmed. | Alex hearing before leaving |

## Moving the clock

- **Let Otto finish first.** Moving the clock or approving a fact can interrupt him.
- **Stop at every time he promised.** A jump past one makes him late, and he will say so. His saved promises are on the case.
- **Approve on Tuesday the 22nd.** The fact is due to be checked again a week later, so it is still in use on Monday the 28th.
- **Answer his Tuesday request.** If Robin has nothing open at 08:00, look again at 09:00. Otherwise he spends the day chasing.
- If Otto asks Robin to correct a fact, answer that request once it's done. Otherwise it stays open and goes overdue.

## Check before publishing

- Use one take from start to finish. Don't join the good halves of two.
- Read every line he said against **What Otto did**. Reshoot if something was untrue.
- Say on screen that the parcels, people and clock are simulated, which model was used, and that waiting is cut.
- Say what he still gets wrong. One good take isn't a rate.
