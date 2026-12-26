# OtterPost

A demo delivery company with an AI support agent, Otto.

**Before changing anything Otto says, decides or is tested on, read [docs/otto.md](docs/otto.md).** That covers prompts, tools, `backend/otterpost/agent/`, `domain/case.py`, `domain/events.py`, evals and demo takes. It outranks the other documents, the existing code and the existing tests.

Otto is a general support agent. The Alex, Robin and Terri story is one test of him. When he fails a case or a take, follow [When Otto gets one wrong](docs/otto.md#when-otto-gets-one-wrong).

## Working here

- `platform/`, `vendor/`, `db/vendor/` and `db/migrations/` are the frozen supplier product. Release tests hash them. Work around its limits in the application, and record anything that truly needs a supplier change as a request in [docs/contract.md](docs/contract.md).
- `MODEL_PROVIDER=scripted` is a UI and recovery fixture. A passing scripted run says nothing about how Otto behaves.
- Live model runs and real SMS are pre-approved (Spencer, 24 December 2026). Real SMS goes only to the allow-listed phone. Report what a run cost.
- Reports in `docs/` are dated evidence. Leave their results as they are and write new ones separately.
- The pilot's specs, plans, reviews and reports were removed on 24 December 2026. They are in Git at `b9d3f63`. Don't restore them or build from them.
- Memory work follows [docs/otterpost-memory.md](docs/otterpost-memory.md), one stage at a time. Stop for Spencer after each.
- Leave [docs/otterpost-olive-spec-DO-NOT-START.md](docs/otterpost-olive-spec-DO-NOT-START.md) alone until Spencer releases it.
- Run `backend/tests` and `evals` as separate pytest commands. Their module names clash.

When reporting on Otto, include transcripts, with the failures. Pass counts alone have hidden the problem twice.
