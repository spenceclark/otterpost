# OtterPost recording guide

**Historical.** These captures show the pilot, which was replaced on 24 December 2026. To film Otto now, use [the recording guide](recording-investigation.md).

For the new two-day take, use the [DeepSeek shot list](recording-investigation.md) and [browser captures](rehearsal/README.md). The captures below belong to the original pilot.

Open `dist/recording/index.html` locally. Each row pairs a playable clip with the full-resolution screenshots taken during it. Select a screenshot to open the original PNG. `shot-list.csv` gives relative paths and cue times in seconds from the beginning of each **individual** MP4. The small JPEGs in `previews/` are for browsing.

The delivered set has **32 silent clips and 73 stills**. Each numbered folder contains `clips/`, `stills/` and a `take.json` record of durations, cues, image IDs and receipt counts. The two alternatives in scene 3 and the two releases in scene 4 start from fresh cases. Keep the folder names when importing media because some filenames repeat.

| Take | Logistics | Clips | Stills | What to look for |
| --- | --- | ---: | ---: | --- |
| 01 · Where’s my parcel? | 12 | 9 | 18 | Alex’s 18:30 promise survives closing the page and replacing the worker. One simulated text arrives. Sam gets an answer while the depot call remains claimed through another restart. The last poll confirms delivery. |
| 02 · What happens when Otto goes away? | 12 | 4 | 11 | Dispatch takes over and replies while the worker is stopped. Delivery at 18:29 cancels the text. After restart and two replays, Dispatch still owns the case. |
| 03a · The webhook we didn’t get | 12 | 5 | 13 | Dispatch corrects gate 3 to gate 4 and records a private note. The subscription omits the deadline event. Otto’s scheduler wakes the case and one simulated text goes out. |
| 03b · One minute early | 12 | 3 | 6 | Same subscription. Hold on the 18:29 delivery and the closed conversation at 18:31. The private check was superseded and the outbox stayed empty. |
| 04a · The vendor strikes back | 12 | 5 | 11 | On Tuesday the second attempt fails. Compare the owner and the old receipt before and after takeover. Dispatch cannot open a new depot call either. |
| 04b · The replay | 12.1 | 6 | 14 | The second failure opens a fresh depot call. Hold on the second receipt, then Alex’s Wednesday confirmation. |

## For the edit

- All clips are 1920 × 1080 H.264 MP4, 30 fps, with no audio track. Leave room for narration over the opening and closing holds. The pointer and click pulse appear in motion only. The 3840 × 2160 PNGs come directly from the browser at double pixel density.
- In 03a, hold on the saved gate 3 instruction before correcting it. Once gate 4 is saved, the activity history keeps both entries while the current instruction shows gate 4.
- Customer and Dispatch views are separate shots. Clock changes, simulated SMS input, worker operations, resets and replay happen off camera. The visible London clock and simulated message labels belong to the app. Use narration to explain the restarts and the missing subscription event.
- For the article, try the pair **03a / still 12** and **03b / still 05** for the two outcomes. For F1, compare **04a / stills 10–11** with **04b / stills 10, 13 and 14**. Compare receipt IDs within each take. They change on reset.
- Cut after **04a / clip 05**. Suggested cards are “Houston, we have a problem. We reproduced five defects in the logistics platform without Otto and reported them to the vendor.” and “A little while later… The vendor supplied Logistics 12.1 for testing.” Return to the same Tuesday failure in **04b / clip 04** for a shorter replay. End on “Same Otto. Same application. Different vendor release.”
- Logistics 12 does not show a rejection dialog. The warning and the unchanged receipt are visible. A separate operator request returned HTTP 409 off camera. The 12.1 run produced two bookings using the same application and worker image IDs as the 12 run of scene 4.

**Disclosure for publication** — OtterPost and its supplier are fictional. The software, defects and fixes are real. The original frozen release was preserved and a separate maintenance build modelled the supplier response. These takes use synthetic parcels, scripted Otto and simulated SMS. The vendor correspondence is part of the story.

## Retakes

From the repository root, use PowerShell 7 with Docker Desktop, Compose v2, Chrome, Node, FFmpeg with libx264 and FFprobe. Install the web dependencies with `npm ci --prefix web` if needed. The pinned vendor images must already be available locally. The script checks their IDs against the [frozen manifest](vendor-release.json) and [maintenance manifest](vendor-12.1-release.json) for the selected takes. It builds the application and Otto once and never builds either vendor image.

```powershell
# All takes and an offline catalogue
pwsh -NoProfile -File .\web\capture\run.ps1

# Just the two F1 takes, using a different free loopback port
pwsh -NoProfile -Command '& ./web/capture/run.ps1 -Scenes "04a","04b" -Port 18812'
```

Each invocation starts a uniquely named Docker project, resets synthetic data for each take, and removes the project’s containers and volumes between releases and on completion. Port 18797 is the default. A separate PowerShell process keeps the capture settings out of your normal shell. Outputs go to a new `dist/takes-<id>/recording/` directory. Intermediate frames stay under the adjacent `frames/` folder. The media is local and gitignored.

[The recording harness](https://github.com/spenceclark/otterpost/blob/95c876b/web/capture/record.mjs) drives the app in separate sessions. [Capture styling](https://github.com/spenceclark/otterpost/blob/95c876b/web/capture/clean.css) hides the simulator and frames the relevant panels inside the recording browser. [The recorder](https://github.com/spenceclark/otterpost/blob/95c876b/web/capture/screen.mjs) uses the page surface, waits at each transition and checks the screenshot dimensions and controls. [The catalogue builder](https://github.com/spenceclark/otterpost/blob/95c876b/web/capture/catalog.mjs) checks all six manifests, file counts, media formats, vendor IDs, scene 4 application parity and receipt totals before writing the index and CSV. Partial runs retain individual manifests. From the repository root, run `node web/capture/catalog.mjs --verify` to fully decode the clips and compare a sample frame at every cue against the corresponding still. It reads `dist/recording` by default. Set `OTTERPOST_TAKES_DIR` to the new recording directory when verifying a full retake. For the operator script and earlier rehearsal, see [scene 4](scene4.md).
