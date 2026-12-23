# How Otto uses LangChain and Deep Agents

Start with [OttoPlanner.__call__](planner.py). The Otto worker process builds one planner at
startup and gives it to the [case workers](../../runtime/worker.py). Each call takes
a claimed `Batch` and returns a typed `RunPlan`. The scheduler, SQL commit rules
and SMS adapter work independently of the model libraries.

## Follow a delay request

1. A customer selects **Text me if it’s late**. [Platform intake](../../../../platform/Actions.cs)
   records consent and a distinct `customer.followup_requested` event. Writing
   the same words in chat produces an ordinary message. The event type determines
   which tool can finish the run. Web and SMS replies share the same case
   thread. Otto sees the channel and untrusted message text without the
   provider envelope, sender number or delivery identifiers.
2. [planner.py](planner.py) creates a fresh [RunContext](../harness.py) from the
   claimed batch. A LangGraph thread is a history of model and tool messages.
   Its ID comes from the case session in Postgres. The human message ID combines
   the batch ID and control version so the planner can recognise a replay.
   For investigations it also includes tracking freshness, the eligible
   terminal tools, slots and reasons. Changing an option forces a fresh read.
3. [graph.py](graph.py) builds the Deep Agents graph. A harness profile disables
   delegation and excludes built-in tools. The virtual backend has no host file
   access. Middleware narrows the tools on every model call, checks the returned
   name and arguments, and checks the name again before execution.
   [history.py](history.py) retains up to three complete prior turns and the
   current turn. Older turns contribute only counts of chats and delay requests.
   Compaction needs no model call. A changed workspace, case or assignment,
   or a switch to or from an investigation, clears that context.
4. [tools.py](tools.py) defines the allowlisted tools. LangChain injects `ToolRuntime`
   into `get_case` on the server. Its public schema takes no arguments. The model
   receives projected facts and permitted intervals. After a successful read,
   it may call `schedule_follow_up` for an opt-in or `stage_reply` for chat.
   Both return data and stop the graph via `return_direct=True`.
   The [middleware](graph.py) adds current verified internal notes and private
   case observations only to the active read sent to the model. That keeps
   superseded instructions out of later turns, checkpoints and trace exports.
5. [planner.py](planner.py) validates the final tool receipt and constructs the
   proposal. For example, 45 minutes after an 18:00 ETA yields 18:45. The
   [command journal](../../runtime/commit.py) checks the lease and persists
   a stable key and proposal. The [HTTP client](../../adapters/platform.py)
   submits it through the BFF. The BFF stores the upstream key and .NET checks consent, ownership, version and deadline.
   The platform transaction publishes the promise using the saved time.
   Otto commits a [private check](../../runtime/timers.py) alongside the returned receipt.
   The inbound notification and the locally generated check compete for the same
   obligation and generation. A local check needs fresh evidence through the BFF.
6. For a premium finding the same graph calls `request_premium` on a proposal
   thread named by the batch UUID. The tool interrupts before returning. The
   BFF binds the checkpoint handle to the proposal operation. Only a matching staff decision
   resumes the tool. .NET checks the reviewer, expiry, version and slot again
   before accepting a booking.

## Follow an investigation

[Admission checks](../../runtime/operations.py) compare a single triggering event
with the current assigned case. Unchanged scans, invalidated timer generations,
unrelated receipts and obsolete evidence consume no model calls. Routine morning
checks still use [the private review schedule](../../runtime/reviews.py).

The profile lists the three [read-only skills](skills.py). The protected
`get_case` tool loads just one set of instructions for the current turn.
Disputed proof takes precedence over failed delivery and depot assistance.
Ordinary delay checks use the missed delivery skill. The profile denies file
access, so customers and tools cannot change this guidance.

After the read, the model chooses from the permitted proposals. The worker
checks the returned receipt against the same [typed options](../../domain/operations.py).

| Tool | Limit on the proposed change |
| --- | --- |
| `request_assistance` | Ask Dispatch to check missing entrance evidence. The platform supplies the task details and deadline. |
| `arrange_redelivery` | Select an eligible standard slot after verified access. Only the worker supplies the evidence ID. The courier must confirm before the customer sees success. |
| `notify_customer` | Propose a due, consented delay SMS. The worker supplies the current generation. During a partner outage, the platform can hold the queued message until fresh tracking permits dispatch. |
| `record_no_action` | Choose a permitted reason code. The worker renders a fixed private review with the next step. |

A handback can offer assistance or redelivery alongside a request for
clarification. Middleware labels the explicit handback as untrusted data and
adds it only to copies of that turn's provider messages. The original event
stays in the private inbox. The note is absent from the case thread and
LangSmith export. The model sees whether access was verified without receiving
the raw depot finding. Each investigation uses only its own turn, and later
customer calls exclude earlier investigation turns.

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
The worker also rotates the case thread after twelve committed graph decisions.
Parked approvals have separate threads. Each new turn reads current consent,
promise status and verified access through `get_case`. Old messages and counts
cannot authorise a send. The execution journal records `active_turns` and
`compacted_turns`. Compaction bounds active context and leaves historical
checkpoints intact. See the [long case test](../../../../evals/test_long_case.py).

## Private LangSmith traces

[traces.py](traces.py) exports one root per planner invocation. Its metadata
includes the opaque case, batch, event and thread identifiers, the trigger,
skill and prompt version (otto-v4). A completed decision includes checkpoint
and model information, usage, lease generation and terminal tool. A staged
proposal still needs the business commit. A due notification gets its own trace.

Automatic graph tracing stays disabled. In redacted and synthetic modes,
[trace_steps.py](trace_steps.py) records the bounded messages and schemas
offered on each model call, plus validated tool arguments and results. Only
synthetic mode includes demo customer text. Model responses contain the
validated choice and reported usage. Call IDs are local aliases. Private notes,
handbacks, provider headers, model prose and reasoning are excluded even when
a later call sees a previous tool result. Metadata mode skips the child runs.

A premium interrupt and its resume have separate roots on the proposal thread.
A restored decision reports no new inference. Failures carry a fixed category
without exception text. A projection failure marks the trace as incomplete.
Export uses a bounded background queue and can drop runs on overload or outage.
The application database records the outcome. A trace ID identifies an export attempt.

The BFF maps the commitment operation back to the original decision trace. Once the
simulated receipt commits, the worker attaches `simulated_sms_sent` feedback to
that decision using the receipt UUID as its feedback ID. A confirmed Twilio
send instead attaches `twilio_sms_sent` once using the opaque notification UUID.
No provider SID, number or message body goes to the feedback endpoint. Dispatch checks the
operator and case before resolving the private link. Customer responses omit the ID value.

## Dispatch feedback and disputes

Dispatch stores the rating and optional correction locally. For a traced
decision, the authenticated BFF sends `operator.feedback` with just the
original trace UUID and a rating. The [subscriber](../../api/ingress.py)
checks provenance and rejects unknown fields. The [inbox](../../runtime/reviews.py)
stores an already-processed marker with an empty payload. Its event ID and
namespaced receipt ID prevent replays from exporting another rating. No model
call, graph checkpoint or operational command follows a rating.

After that commit, [traces.py](traces.py) queues optional LangSmith feedback
on the original run. The `operator_helpful` score is 1 for `helpful` and 0 for
`needs_review`. Only the BFF chooses the run from its decision history. The receipt UUID is the
feedback ID. The exporter reuses the same v2 project lookup and bounded
background queue as SMS feedback. If export fails or tracing is disabled,
Dispatch retains the authoritative record. Private corrections stay there.

The disputed-proof skill covers conflicting scans on an assigned case. Once
Dispatch explicitly reopens a delivery dispute, the [worker](../../runtime/worker.py)
and [run context](../harness.py) deny automation even with a stale Otto owner
flag. Existing journal recovery still checks the original request with the
platform, which enforces the current assignment and case version.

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
The [investigation tests](../../../tests/langchain/test_investigations.py)
exercise scoped guidance, adversarial proposals, handback privacy, replay,
changed eligibility and approval across planner replacement.
The [adapter tests](../../../tests/langchain/test_planner.py) replace the provider
and trace transports, keeping tool binding, message conversion and trace serialisation real.
The [recovery probe](../../../../evals/runtime_probe.py) uses separate processes
and Postgres. Run it via the [disposable Compose checks](../../../../docs/runbook.md#disposable-integration-checks).
