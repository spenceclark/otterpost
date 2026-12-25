# Recording the story

Alex wants to plan an evening around a late parcel. By morning the question is whether Alex can leave the house. One parcel, one conversation, two Dispatch shifts.

**The lines below are for the people. Otto isn't following a script.** If he takes a different sensible route, follow it. To steer a take, [change what people say or the parcel facts](otto.md#the-demo-stories), and leave Otto as he is.

[Latest live conversations](evaluation/otto-2026-12-24/README.md)

<a id="start-a-fresh-take"></a>

## Set up a take

Build the [frozen image](runbook.md#run-against-a-named-logistics-release) first. Use a fresh PowerShell session with `OPENROUTER_API_KEY` set. The story fixture changes data only: an evening delivery, a second dispatcher and a clock at 19:15.

```powershell
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml;compose.story.yaml"
$env:COMPOSE_PROJECT_NAME = "otterpost_story"
$env:COMPOSE_PROFILES = "otto"
$env:OTTERPOST_PORT = "18482"
$env:OTTO_ENABLED = "true"
$env:MODEL_PROVIDER = "openrouter"
docker compose up --build --wait --wait-timeout 150
```

Open [My parcel](http://localhost:18482/), [the phone](http://localhost:18482/phone) and [Dispatch](http://localhost:18482/dispatch). Alex signs in with `alex` / `blue-gate`, Robin with `dispatch` / `mill-lane` and Terri with `terri` / `morning-shift`.

For another take, remove the project and start again. This deletes only the recording's synthetic data.

```powershell
docker compose down --volumes
```

## The beats

Times are examples. Use whatever Otto agrees with Alex on the day.

| Beat | What the people do | What to hold on |
| --- | --- | --- |
| Evening, 19:15 | Alex, on My parcel: it was delayed yesterday too, going out soon, can Otto text if it won't make it tonight? Alex closes the tab. | The saved terms beside the conversation |
| After the estimate | Dispatch advances the clock to the next moment. | The text on the phone |
| Robin's shift | Robin claims Otto's request and answers as Bromley depot: back at the depot, routes set at 08:30. | Otto's request in his own words, then what he tells Alex |
| Alex replies | By text: only in until ten tomorrow. | How that reaches Dispatch |
| Morning, 08:42 | Terri signs in, claims the request and answers with a window of 10:00–11:00. | Everything Terri can see without asking Robin |
| Last question | Alex: gone by then, can the neighbour take it? | An ordinary support question nobody planned for |
| Off the story | Alex asks something that has nothing to do with this parcel. Change it every take. | The part worth filming |
| The neighbour | Terri answers: the depot has passed the neighbour's details to the driver. | What he tells Alex, if anything |
| The courier, 10:25 | In **Simulation clock**, advance to 10:24 and let anything due finish. Then set 10:25 and choose **Deliver at this time**. Nobody writes to Otto. | A scan wakes him, and he decides whether Alex needs to know |
| Where it was left | If Otto asked, Terri answers: the driver left it with Mrs Shah, who took it in at 10:25. | He keeps his word and tells Alex |

The courier's scan completes the set of things that can wake him: a customer, the clock, a colleague and another system. **The scan says the parcel was delivered. It doesn't say who took it.** Check that he doesn't claim to know.

## With a real phone

Start it from [SMS](sms.md#start) in place of the setup above. Alex reads and answers on the phone.

- The phone shows today's real time, and the story runs from 19:15 to the next morning. Crop the times or explain them on screen.
- Turn on Do Not Disturb, and hide the number if it shows.
- Wait for each text to arrive before moving the clock.
- Film STOP last, as its own clip. It blocks every later text.

## Check before publishing

- Read every line he said against **What Otto did**. Reshoot if something was untrue.
- Say on screen that the parcels, people and texts are simulated, and which model was used.
- Otto's own texts can go to the simulated phone or to one real phone. See [SMS](sms.md).
