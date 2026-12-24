# Part one · Can Alex leave the house?

One parcel, one conversation, two shifts. Alex wants to plan his evening. By the morning, the question is whether he can leave at midday. Show who finds the answer and how it gets back to him.

[Latest model-written conversations and checks](authored-replies.md) · [How the case works](investigations.md)

These shot timings and the [older captures](rehearsal/README.md) come from the previous template-based build. Current replies are written by DeepSeek. Use the actual terms on screen.

## Main take

Aim for about three minutes. Use the times on **this run’s** agreement and follow the conversation. These times were observed on 21–22 December in London. The simulator advances the entire demo clock. Cut between times in order and leave the day labels visible.

| Cut | Picture and input | Story beat |
| --- | --- | --- |
| 0:00 | My parcel, OP-1082, 19:15. Type “Hi Otto, my parcel was delayed yesterday. Is it actually going to arrive tonight?” | Yesterday’s delay makes another generic scan unhelpful. Hold on the estimate and Otto’s suggestion. |
| 0:20 | Alex replies “Yes please” to the conditional text. Show the saved terms and close the tab. | He can get on with his evening. If there is no offer, ask for a conditional text before closing. |
| 0:35 | Advance to the agreed time, here 20:30. Cut to the phone. | The scan hasn’t changed. Otto has already asked Dispatch to check with the depot. |
| 0:50 | At 20:31 Alex texts “I'm heading out at nine. Is it likely to arrive before then?” | Read his actual question before showing the answer. If no request exists, let Alex ask for a depot check. Keep Alex on the phone. |
| 1:05 | Robin claims the request. If it changes during the call, review the update. At 20:36 enter **Bromley depot** and the finding below. | Show Alex’s departure time against the old scan. Robin supplies something tracking could never tell him. |
| 1:25 | Cut to the incoming explanation. At 20:39 Alex texts “I'm only going to be home until midday tomorrow.” | Pause. Alex has given availability, without asking for a reminder. Show the review and promised contact time together. |
| 1:50 | Sign Robin out. Replace the worker off camera. Sign Terri in. Advance to the saved review, here 08:30 Tuesday. | Hold on the handover. Point out Robin’s finding, Alex’s current availability and the 10:00 deadline. Follow the availability link back to the text. |
| 2:15 | Terri claims the new work. At 08:42 return the morning finding and estimate. | The team has an answer before the deadline. Cut directly to Alex’s phone. The window is an estimate. |
| 2:40 | Advance through the deadline. Use **Deliver at this time** at 10:24. | The phone stays quiet at the deadline. A courier event closes the case. End on the two fulfilled commitments. |

**Robin’s call.** Record “The van broke down. The parcel is expected back tonight. Routes are allocated from 08:00 tomorrow.” Set the next useful check to 22 December at 08:00. Verify the customer-safe wording, then return the finding. The operator plays the depot call. There is no telephony integration.

**Terri’s call.** Record “The driver has your parcel on this morning’s route.” Under **Estimated delivery window**, enter 10:00–11:00 on 22 December. If the clock has advanced further, supply a future interval based on the new scenario. Only the actual delivery control creates proof.

## Alternate take · The depot doesn’t answer

Start fresh. Keep the same shot order. Use the alternate as a complete second take so Alex’s revised time and the next morning’s deadline stay consistent.

1. At 19:15 type “I'm leaving the office. Please text me at 20:25 only if the parcel hasn't arrived.” Then “Could we make that quarter to nine instead?” Pause at 20:25. No text. Advance to 20:45.
2. At 20:46 text “I'm leaving at 22:00. Could someone call the depot to find out what's happening?” In the captured run Otto offered another update by 21:30. Watch what happens to it when the answer comes early.
3. At 20:51 Robin reports from **Croydon depot**. “The driver had to turn back after a road closure. The next routes are assigned from 07:30 tomorrow.” Enter 07:30 as the next useful check. At 20:54 Alex texts “Change of plan. I can only stay in until 11 tomorrow.”
4. The saved review was 07:30 with contact by 08:30. Replace Otto and change shifts as above. Terri claims the request and selects **No answer yet**. At five minutes before the deadline the service posts one holding text. Wait for it to arrive. Leave the request open.
5. Four minutes after the deadline, review any changed request and record Terri’s answer. The captured estimate was 10:00–10:45. Show the new information in the same thread. Deliver at 10:24. Count three fulfilled commitments and one replacement.

### Who decided what?

```mermaid
sequenceDiagram
    actor Alex
    participant Otto
    participant Case as Case service
    participant Desk as Robin then Terri
    participant Courier as Logistics 12
    Alex->>Otto: Web question and agreement
    Otto->>Case: Save conditional contact
    Case->>Courier: Check for evidence at review
    alt Delivery recorded
        Case->>Case: Retire conditional text quietly
    else No proof
        Case->>Otto: Reconsider with current facts
        Otto->>Desk: Ask for help
        Otto-->>Alex: Text with action taken
        Alex->>Otto: Evening availability by SMS
        Desk->>Case: Robin returns verified depot information
        Case->>Otto: New evidence
        Otto-->>Alex: Explain delay
        Alex->>Otto: Tomorrow's constraint
        Otto->>Case: Save review and contact deadline
        Note over Case,Desk: Worker replaced and shift changes
        Case->>Otto: Review with saved context
        Otto->>Desk: Request morning check
        opt Answer still missing near deadline
            Case-->>Alex: Holding text with receipt
        end
        Desk->>Case: Terri returns a window
        Case->>Otto: Fresh evidence
        Otto-->>Alex: Text estimate
        Courier->>Case: Delivery confirmed
    end
```

Arrows to Alex pass through the portal’s simulated inbox. Keep the visual story on Alex’s phone and the two staff views. Save the webhook experiment and version comparison for a different film.

## Start a fresh take

Use PowerShell in the repository root with Docker Compose, a free loopback port and the [frozen 12 image](runbook.md#record-four-scenes) available locally. Supply the OpenRouter key in the process environment. These steps incur inference charges. Keep the key out of recordings. Use a new project name per take.

```powershell
if (-not $env:OPENROUTER_API_KEY) { throw "OpenRouter key missing" }
docker image inspect otterpost-logistics:12-a1 --format '{{.Id}}'
if ($LASTEXITCODE) { throw "Frozen Logistics 12 image missing" }
$env:COMPOSE_PROJECT_NAME = "otterpost_take_$([guid]::NewGuid().ToString('N'))_check"
$env:COMPOSE_FILE = "compose.yaml;compose.frozen.yaml;compose.investigations.yaml"
$env:COMPOSE_PROFILES = "otto"
$env:OTTERPOST_PORT = "18590"
$env:OTTERPOST_URL = "http://127.0.0.1:$env:OTTERPOST_PORT"
$env:MODEL_PROVIDER = "openrouter"
$env:MODEL_ID = "deepseek/deepseek-v4.1-flash-1214"
$env:LIVE_SMS_ENABLED = "false"
$env:LANGSMITH_TRACING = "false"
$env:OTTERPOST_E2E = "1"
docker compose up -d --build --wait
if ($LASTEXITCODE) { throw "Stack failed to start" }
docker compose exec -T backend printenv SMS_PROVIDER LIVE_SMS_ENABLED
docker compose exec -T otto printenv INVESTIGATIONS MODEL_PROVIDER MODEL_ID
```

Check for **simulated**, **false**, then **simulated**, **openrouter** and the selected model. Keep this shell for all commands. Use [My parcel](http://127.0.0.1:18590/) and [Phone](http://127.0.0.1:18590/phone) in the same browser profile as `alex` / `blue-gate`. Open [Dispatch](http://127.0.0.1:18590/dispatch) in a different profile with `dispatch` / `mill-lane`. After signing Robin out, use `terri` / `morning-shift`. The **Simulation clock** lives in Dispatch. Let each response settle before advancing.

For the overnight cut run `docker compose up -d --force-recreate --no-deps --wait otto`. After the take use `docker compose down` to stop the isolated project and keep its volume. Keep the project name to resume later. Avoid the original pilot reset.

## Automated checks

For browser rehearsal use a fresh stack **before** manual interaction. Install the web dependencies with `npm.cmd --prefix web ci` if needed. With Node 24 and Chrome available, run the following in the same shell. The browser test signs in, advances the case and replaces this project’s worker. A successful run saves screenshots and a transcript under `web/test-results`. Copy any take you want to keep before the next test.

```powershell
$env:OTTERPOST_CAMPAIGN = "1"
$env:PLAYWRIGHT_CHANNEL = "chrome"
$env:OTTERPOST_TAKE = "main"  # use "alternative" on a fresh project
npm.cmd --prefix web test -- live-investigation.spec.ts --reporter=list
```

The separate paid evaluation uses in-memory cases and the project’s real spend ledger. With the same shell and campaign flag run `& ./evals/run-investigation-evals.ps1`. Each run writes three JSONL files in a fresh directory under `docs/evaluation`. A failed case makes the command fail after the other suites run. Stop the stack once the checks finish.
