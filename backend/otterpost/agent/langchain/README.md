# How Otto uses LangChain and Deep Agents

Start with [OttoPlanner.__call__](planner.py). The application builds one planner at
startup and gives it to the [case workers](../../runtime/worker.py). Each call takes
a claimed `Batch` and returns a typed `RunPlan`. The scheduler, SQL commit rules
and simulated SMS adapter work independently of the model libraries.

## Follow a delay request

1. A customer selects **Text me if it’s late**. [Platform intake](../../../../platform/Actions.cs)
   records consent and a distinct `customer.followup_requested` event. Writing
   the same words in chat produces an ordinary message. The event type determines
   which tool can finish the run.
2. [planner.py](planner.py) creates a fresh [RunContext](../harness.py) from the
   claimed batch. A LangGraph thread is a history of model and tool messages.
   Its ID comes from the case session in Postgres. The human message ID combines
   the batch ID and control version so the planner can recognise a replay.
3. [graph.py](graph.py) builds the Deep Agents graph. A harness profile disables
   delegation and excludes built-in tools. The virtual backend has no host file
   access. Middleware narrows the tools on every model call, checks the returned
   name and arguments, and checks the name again before execution. Only the four
   most recent turns are sent to the model. Automatic summarisation is disabled.
4. [tools.py](tools.py) defines the allowlisted tools. LangChain injects `ToolRuntime`
   into `get_case` on the server. Its public schema takes no arguments. The model
   receives projected facts and permitted intervals. After a successful read,
   it may call `schedule_follow_up` for an opt-in or `stage_reply` for chat.
   Both return data and stop the graph via `return_direct=True`.
5. [planner.py](planner.py) validates the final tool receipt and constructs the
   proposal. For example, 45 minutes after an 18:00 ETA yields 18:45. The
   [command journal](../../runtime/commit.py) checks the lease and persists
   a stable key and proposal. The [HTTP client](../../adapters/platform.py)
   submits it to .NET for consent, ownership, version and deadline checks.
   The platform transaction publishes the promise using the saved time.
6. For a premium finding the same graph calls `request_premium` on a proposal
   thread named by the batch UUID. The tool interrupts before returning. The
   staff task stores the checkpoint handle. Only a matching platform decision
   resumes the tool. .NET checks the reviewer, expiry, version and slot again
   before accepting a booking.

## Model and recovery

[models.py](models.py) selects the offline fixture or OpenRouter. Both implement
LangChain's chat model interface and exercise the same graph. The fixture requests
30 minutes when eligible. OpenRouter receives customer messages and projected
facts, so use synthetic data. The worker limits each attempt to 90 seconds.
The graph limits it to eight model calls and twelve tool calls.

[checkpoints.py](checkpoints.py) sets up the LangGraph tables with the migration
role. Workers use a separate pool with a search path restricted to `checkpoints`.
Checkpoints contain customer text and tool receipts. Treat them as sensitive.
The demo reset clears the fixture's threads along with its case data.

A crash can leave a finished graph with no committed promise. The next worker
gets a fresh writer thread and inspects the expired thread read-only. A matching,
finished turn can be decoded again without inference. An incomplete or stale
turn requires a fresh run. A new thread starts with the current case facts.
The previous thread's full conversation is not copied across a lease rollover.

[traces.py](traces.py) exports one optional LangSmith record per staged decision.
Automatic graph tracing is disabled. Export uses a fixed set of opaque IDs,
versions, model settings and counters. Trace delivery is best effort. A trace ID
identifies an export attempt, while the application database records the outcome.
The commitment retains the original decision trace when a timer fires. Once the
simulated receipt commits, the worker attaches `simulated_sms_sent` feedback to
that decision using the receipt UUID as its feedback ID. Dispatch checks the
operator and case before resolving the private link. Customer responses omit the ID value.

## Daily inference spend

The graph asks the [ledger](../../adapters/spend.py) for a reservation before
each live call. A short Postgres transaction serialises admission and settlement
across workers. It releases the lock before contacting OpenRouter. The estimate
allows one input token per serialised UTF-8 byte plus 4,096 tokens for framing
and tool schemas, and the configured output maximum. The adapter sets matching
[OpenRouter route price ceilings](https://openrouter.ai/docs/guides/routing/provider-selection#max-price)
of $1 per million input tokens, $4 per million output tokens and zero fixed fee.
Routes above those prices are ineligible even if the daily budget is higher.

Actual USD charges settle before tool validation. A timeout, missing cost or
crash leaves the reservation counted for the original UTC day. Replaying a
completed checkpoint makes no paid request. The ledger counts all cases in this
database, independently of customer fixtures, simulated SMS and virtual time.
The following query shows the amount counted against today's limit.

```sql
SELECT count(*) AS calls,
       coalesce(sum(cost_usd), 0) AS reported_usd,
       coalesce(sum(reserved_usd) FILTER (WHERE cost_usd IS NULL), 0) AS held_usd,
       coalesce(sum(coalesce(cost_usd, reserved_usd)), 0) AS counted_usd
FROM otto.inference_calls
WHERE billing_day = (clock_timestamp() AT TIME ZONE 'UTC')::date;
```

## Verify changes

Run `uv run pytest backend/tests/langchain` from the repository root.
The [adapter tests](../../../tests/langchain/test_planner.py) replace the provider
and trace transports, keeping tool binding, message conversion and trace serialisation real.
The [recovery probe](../../../../evals/runtime_probe.py) uses separate processes
and Postgres. Run it via the [disposable Compose checks](../../../../README.md#disposable-integration-checks).
