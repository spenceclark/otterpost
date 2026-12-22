# Otto’s reviewed instructions

The [read-only catalogue](../backend/otterpost/agent/langchain/skills.py) ships
inside the worker so scripted and live investigations use the same instructions.
Otto selects missed delivery, depot assistance or disputed proof from current
facts. The case tool reveals only the relevant guidance. The worker records
the skill version and selected tool alongside the checkpoint.

Change the version with its guidance and update the
[decision tests](../backend/tests/langchain/test_investigations.py) and
[recording checks](../evals/test_recording.py). Instructions cannot grant a
permission. The platform rechecks consent, evidence, assignment and approval
when applying a command.
