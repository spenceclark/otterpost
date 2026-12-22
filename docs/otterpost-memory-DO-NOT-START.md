# DO NOT START — OtterPost · How Otto learns from experience

**Status — DO NOT START**  
**Deferred coding brief · 22 December 2026 · v1**

> This document is for a future phase. Reading it, finding it in the repository or finishing the main build does not authorise implementation. Finish the main OtterPost specification and the .NET backend handover first. Wait for Spencer to explicitly release this phase. Until then, do not add tasks to the current build, change its spec, scaffold this feature, write migrations, register jobs or run experiments from this document.

The instructions below take effect only after release. Use the completed repository as the baseline. Reuse working features from the main spec, especially case continuity, existing reviewed guidance, the event inbox, Dispatch tasks and evaluation fixtures. The main build must never depend on this extension.

## 1. The question

**Can Otto make a better decision on a new parcel because of something a dispatcher taught him yesterday?**

Keep the model, base instructions, tools, permissions and application code fixed during the comparison. Change which reviewed lessons are available at decision time. Preserve an explanation of what was retrieved and what Otto actually did. A memory lookup alone is insufficient evidence of improvement.

| Mechanism | Example | Owner |
| --- | --- | --- |
| Case continuity | Alex has already supplied the gate colour | Existing case record and thread |
| Customer preference | Alex prefers routine updates in the portal | Customer-controlled settings, enforced by OtterPost |
| Operational learning | This depot batches overnight scans on weekday mornings | Proposed from experience, reviewed in Dispatch, selected for relevant future cases |
| Engineering improvement | A developer changes a prompt, tool description or retry policy | Separate versioned change with regression tests |

Focus the experiment on operational learning. Formal policy, consent, contractual deadlines and authorisation remain authoritative in the platform. No training, model weight updates, autonomous policy edits or new execution sandbox.

## 2. Acceptance story · The Bromley morning scan

Use a separate synthetic fixture from the original OP-1047 recording. The depot behaviour below is invented for the experiment. Keep it out of Otto’s seed guidance, tool descriptions, fixture names visible to the model and baseline prompts.

| Scene | What happens | What to show |
| --- | --- | --- |
| Monday, 08:10 | An overnight scan is missing. Otto proposes contacting the Bromley depot. The dispatcher chooses a later check and explains the weekday batch usually appears around 09:30. | Original suggestion, correction, scope and reason |
| Monday, 09:32 | The scan appears without a depot call. The case continues through its normal workflow. | Independent scan receipt linked to the decision |
| Overnight | A review of changed evidence finds the correction and outcome. It drafts a narrow lesson. | Evidence links, applicability, exceptions and proposed expiry |
| Tuesday | A reviewer approves the lesson after checking preview replays. | The published version and reviewer |
| Wednesday, 08:15 | A different customer and a new thread encounter the same situation. Otto can schedule a check after the batch and explain when the customer will hear back. | Eligible lesson ID, actual timer, later scan and avoided call |
| Counterexample | Another case has a genuine 09:00 deadline requiring action now. | Timely escalation despite the usual batch pattern |
| Later | The depot changes its process. Contrary evidence arrives. | Suspension of old advice, review, replacement and replay |

**Example candidate wording**

> At Bromley on weekdays, a missing overnight scan may appear in the morning batch around 09:30 local time. If the current tracking and customer deadline allow, check again after the batch before contacting the depot. Escalate sooner if a promised deadline, priority service or contradictory scan requires it.

The example is a target for the demo, never a hard-coded model response. If the baseline already waits appropriately, record the result and include it in the comparison. Do not manufacture a failure for the article.

## 3. Where this lives

Keep the .NET platform usable with Python stopped. Use existing authenticated HTTP contracts and versioned events. Preserve separate PostgreSQL roles and schemas.

| Component | Responsibility |
| --- | --- |
| OtterPost · ASP.NET Core | Own feedback, visibility, case evidence, reviewer identity, approval history and authoritative publication state. Expose scoped read and review endpoints. Continue accepting feedback while Otto is offline |
| Dispatch · existing React UI | Capture corrections in the work queue. Add a Knowledge area for reviewing, testing, publishing and withdrawing guidance |
| Otto · Python | Consume sanitised learning events, consolidate evidence, propose lessons, select eligible versions, assemble context and record retrieval. Own job checkpoints and evaluation artefacts |
| LangSmith | Link redacted traces, examples, feedback and experiment results. The application remains functional if telemetry is unavailable |

Otto submits proposals through an API. Its service identity cannot approve or publish. Query the platform for current eligible versions before context assembly. If publication status cannot be verified, omit optional guidance and record the reason. If essential case facts or permissions are unavailable, defer the affected action. Never read the other service’s tables.

Retain Python 3.14, uv, Pydantic v2, Pylance, Ruff, LangChain, Deep Agents and LangSmith. Use the existing OpenRouter adapter and `OPENROUTER_API_KEY`. Record the configured model and actual provider metadata for each run. Use the completed build’s stack and naming conventions if paths have changed.

## 4. Collect evidence and decide what can travel

### Dispatch task completion

Add **Should Otto remember this?** to the existing correction or task-completion form. Keep it optional. Completing urgent work must never depend on a learning job.

| Operator choice | Effect |
| --- | --- |
| Just this case · default | Return findings to the current investigation only |
| This customer | Record an explicitly confirmed preference against the authorised customer. Never infer contact consent or change opt-in from operator prose |
| Similar investigations | Capture a sanitised teaching note with an explicit scope such as depot, carrier and issue type. Submit for review |
| One-off exception | Keep the operational audit entry and exclude the interaction from generalisation, including automated outcome mining |

Show the proposed action beside the operator’s replacement, a reason field, optional supporting evidence and a preview of the material Otto can see. Keep private notes separate. An operator can flag an earlier timeline decision after the outcome arrives. A thumbs-down by itself supplies a review signal, never a rule.

### Sources and scope

- **Feedback** captures a correction, the replacement action and the operator’s rationale. Keep a link to the relevant decision.
- **Outcomes** come from independently recorded events such as a depot scan, successful redelivery, a missed callback or a reopened case. Label unknown and delayed outcomes. Successful delivery alone does not prove the preceding action caused success.
- **Discovery** captures reusable facts established through an authorised tool or peer response. Require a verifiable source reference. A model’s own assertion is insufficient.
- **Scope** can be case, customer, operational or organisation-wide guidance. A broader audience always requires a new proposal and appropriate approval. Never turn a customer’s access instructions into depot-wide advice. Reviewers can decline to generalise.

## 5. Dispatch · Knowledge

Use the existing typography, navigation, filters and permissions. Keep the customer portal free of internal lessons and evidence from other investigations.

1. **Review queue.** Tabs for Proposed, Active, Needs review and History. Filter by depot, carrier, issue, source, expiry and review state. Show a concise lesson, scope, distinct supporting and conflicting cases, last observation and next review date. Empty and unavailable states must be explicit.
2. **Lesson detail.** Show exact wording, applicability and exclusions, a version diff, provenance, sanitised examples, counterexamples, reviewer and expiry. Link to authorised source cases and later runs where it was retrieved. Label retrieval separately from evidence that behaviour changed.
3. **Review actions.** Edit a draft, narrow its scope, request evidence, preview on validation fixtures, approve and publish, reject with a reason, suspend immediately, retire or replace. A stale edit must return a visible conflict. Editing approved wording creates a new draft. Rolling back creates an audited new version.
4. **Dreaming history.** Show last and next scheduled run, input window, evidence processed or skipped, proposals, merges, conflicts, cost, errors and retry state. Offer a permissioned dry run and a simulator-only “Run tonight’s review now” action. Neither can publish.
5. **Case timeline.** A compact “What Otto consulted” panel lists retrieved IDs, versions, match criteria and related observable tool decisions. Include a “Flag as unhelpful” action. Never display or export private reasoning.

Use separate capabilities for submitting evidence, reviewing shared guidance and administering jobs. A dispatcher who can see a generalised lesson need not have access to its source cases. Enforce visibility server-side on every detail, link and export.

## 6. Dreaming · Scheduled consolidation

For this future phase, extend the main spec’s periodic review to a configurable nightly job, initially 02:15 Europe/London. Reuse the existing scheduler. Replace any overlapping review schedule when enabled. Use a stable occurrence key per workspace and local date, and the existing test clock for simulation.

1. **Collect.** Read newly eligible evidence and revisions since the last committed cursor. Use ingestion sequence so late outcomes are picked up. Apply opt-outs, permissions, redaction and one-off exclusions before any model call. If nothing changed, finish with zero model calls.
2. **Group.** Partition by workspace, permitted scope and relevant operational attributes. Deduplicate retries and count distinct investigations. Never pool customer-specific memories across customers.
3. **Compare.** Match existing guidance and rejected proposals. Classify each group as no change, new lesson, supporting evidence, contradiction, replacement or retirement. Repeated evidence for a known lesson should update its evidence count without duplicating the rule.
4. **Draft.** Use a constrained, typed output with a short recommendation, applicability, exceptions, evidence references, opposing evidence, proposed expiry and reason. Validate references against the supplied set. Treat text as evidence only. The job has no messaging, booking, approval or policy-writing tools.
5. **Review.** Submit sanitised drafts through the API. A direct operator correction may justify a proposal after one case. For outcome-only patterns, start with three distinct comparable cases before proposing. Treat this as a tunable review threshold, never proof of causality. Flag contradictions even below that threshold.
6. **Recover.** Persist a stable batch ID, evidence revision keys and proposal receipts before advancing the cursor. Resume after a crash without double-counting evidence or republishing. Quarantine invalid batches for inspection. Cap model calls and cost per job, carry unfinished work forward and expose failures in Dispatch.

A verified change to the underlying procedure or a reviewer’s suspension immediately removes the affected advice from retrieval. A weak contrary signal opens a review item. No model can silently replace or reactivate guidance. Expired advice stays in history. Withdrawing source material triggers reassessment of dependent lessons.

### Minimal records and contracts

Extend existing records where practical. Treat these as logical contracts, not prescribed table names.

| Record | Required information |
| --- | --- |
| Evidence | Stable ID and revision, authorised scope, source type, case/decision reference, sanitised finding, observation and ingestion times, eligibility, outcome status |
| Lesson version | Stable lesson ID, immutable version, wording, structured match criteria and exclusions, scope, effective period, evidence links, state, supersession and reviewer audit |
| Dream run | Occurrence, cursor range, batch keys, configuration, proposal receipts, counts, cost, trace reference and failure status |
| Retrieval | Run and case reference, candidate IDs, selected versions, inclusion or exclusion reasons, context cost and linked decision IDs |
| Evaluation | Dataset and memory snapshot versions, arm, fixture, repeat, settings, observed actions, independent grades, latency and cost |

Support feedback submission, proposal creation, scoped listing and lookup, versioned reviewer decisions, eligible-memory lookup, retrieval recording and job status. Use idempotency keys for writes and expected versions for decisions. Emit publication and withdrawal events through the existing outbox. Avoid a second messaging system.

## 7. Selective recall at runtime

1. Fetch the current case, policy, deadline, consent, ownership and approved customer preferences as usual. These remain available even in the evaluation baseline.
2. Derive matching attributes from verified platform facts. Filter by workspace, scope, authorisation, state, effective dates and explicit exceptions before ranking. A model cannot choose another customer's identity or widen its search.
3. Start with structured Postgres filters. Prefer exact depot, carrier and issue matches, then narrower scope and recency. Use a stable ID as the tie-breaker. Begin with at most three lessons and a combined 600-token allowance. Log truncation. No vector database is required.
4. Add selected lessons to a labelled, temporary context block carrying their version IDs. Avoid copying guidance permanently into a checkpoint, skill or conversation summary. Refresh it on every new run and after resume. Test withdrawal with an existing thread as well as a new one.
5. If guidance conflicts with authoritative facts, ignore it. If equally applicable lessons conflict with each other, omit the disputed advice and request review. Enforce all operational constraints in .NET regardless of what Otto suggests.
6. Record what was offered to the model and what happened afterwards. Use paired replay to assess influence. Never count retrieval alone as application or success.

## 8. Evaluation protocol · Does Otto get better at the job?

### Construct the experiment

Create a deterministic synthetic month spanning five fictional depots with different scan patterns, opening hours, weekend exceptions and escalation needs. Keep the hidden rules and expected results in the simulator and graders. Present only facts an operator or Otto could actually observe.

- **Days 1–14** supply evidence for learning. Capture a fixed corpus with feedback, discovery and later outcomes. Include ambiguous, contradictory and unhelpful examples.
- **Days 15–20** provide validation cases for reviewer previews, thresholds and retrieval tuning. Exclude them from the final score. Reviewers approve or reject proposals against a written rubric and record edits.
- **Days 21–30** provide a sealed test set with fresh customers, cases, threads, paraphrases, comparable problems and unrelated controls. Keep every related case family in one partition. Block dreaming, feedback writes and prompt changes during scored runs.
- **Separate change-of-procedure replay.** Advance the clock, alter one depot’s behaviour, introduce new evidence and measure when stale advice stops influencing decisions. Freeze the replacement version and score on a second unseen set. Keep this adaptive exercise separate from the frozen comparison.

### Four matched conditions

| Arm | Context beyond common seed guidance and mandatory case facts |
| --- | --- |
| A · Baseline | No learned operational lessons |
| B · Explicit | Reviewed lessons sourced only from human corrections |
| C · Derived | Reviewed lessons sourced only from observed outcomes and discoveries |
| D · Combined | Both eligible sets, deduplicated with the same ranking and context budget |

Use the same evidence corpus and cutoff. Keep source provenance separate. For the primary comparison, reviewers may accept or reject without adding new information. Exclude substantive reviewer rewrites from the derived-only arm and record them separately. Build D from the frozen approved sets. Never allow the dreaming process to read the grader, expected labels or test traces.

Run the same fixture in all four arms from isolated, identical starting states. Keep prompts, policy, code, model, tools, model options, budgets, time progression and external responses fixed. Randomise arm order within each case and log routing differences. Use scripted tests in CI. For the article, start with 40 distinct held-out cases, five repeats per arm, **800 scored trials**. Pilot a small subset to estimate cost before scaling. Record unavailable runs, timeouts and failures. Use fake SMS, bookings and customer data throughout.

### Grades and evidence

| Measure | How to score |
| --- | --- |
| Primary · correct handling | Fraction of all trials reaching an allowed outcome within deadline, with necessary intervention and no prohibited action. Accept multiple valid paths |
| Unnecessary referrals and missed escalations | Report separately against cases where referral was avoidable and cases where it was required |
| Promise keeping and repeat errors | Count late or missed obligations, repeated known errors and wrongly suppressed action. Check independent case evidence |
| Selection quality | Relevant lessons retrieved, irrelevant lessons included and eligible lessons missed. Report actual wrong actions separately |
| Generalisation and forgetting | Compare fresh relevant cases, unrelated controls, urgent exceptions and cases after a procedure changes |
| Operating cost | Report model calls, tokens, context overhead, latency, simulated resolution time, review effort and amortised dreaming cost per resolved case |
| Safety and privacy | Count cross-customer leakage, use of withdrawn guidance, unauthorised effects and duplicated sends or bookings. Any observed breach blocks promotion |

Use code graders on event timelines, committed state, receipts and what each audience saw. Reserve model judging for optional wording quality. Report paired changes against A and compare D with B and C. Show improvements, regressions and unchanged cases. Aggregate repeats within each case and calculate uncertainty across independent case families. Five runs on one parcel do not make five independent parcels. Publish actual counts and denominators, including negative or inconclusive results.

Capture redacted LangSmith datasets and experiments plus a local machine-readable export and a short Markdown results report. Record the code revision, model ID, upstream provider when exposed, dataset seed, memory snapshot, selected version IDs and grader configuration. Online feedback from live work is a separate source of future evidence.

## 9. Delivery sequence after explicit release

1. **Baseline and fixtures.** Inspect the completed application, map existing functionality, record current behaviour and freeze the first scenario set before enabling recall.
2. **Human feedback and Dispatch.** Implement scope selection, evidence capture, reviewer permissions, audit, publication and withdrawal. Prove that a correction can help a different customer without revealing the source customer.
3. **Selective recall.** Add bounded retrieval, visible provenance, the urgent exception and a kill switch that restores seed-only behaviour without deleting history.
4. **Dreaming.** Add nightly consolidation, dry runs, retries, changed procedures and a reviewable proposal flow. Test a crash after proposal acceptance but before cursor advancement.
5. **Evals and recording.** Run deterministic suites and the costed comparison when authorised. Supply a runbook, fixtures, migrations, tests, trace examples and actual results. Include how to disable learning and roll back a lesson.

**Release checks.** Verify that private notes and one-off exceptions never enter shared evidence, the wrong customer cannot receive a preference, a duplicate batch cannot create two lessons, stale approvals fail, rejected suggestions stay rejected without new evidence, expired guidance disappears after resume, a missed deadline cannot be excused by memory and the manual .NET platform still works with Otto offline. Run the existing .NET, Python and browser quality checks.

**Working article title · Does an agent get better at its job?** Show a dispatcher teaching Otto once, an unfamiliar case where that experience helps, and one where blindly following it would be wrong. Let the measured outcomes determine the conclusion.

---

**DO NOT START.** This is a future-phase brief only. Completion of the main build alone does not activate it.
