"""Two independent case writers. No HTTP or inference inside a DB transaction."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from time import monotonic
from typing import Any
from uuid import UUID

import httpx
from psycopg import Error
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from otterpost.adapters.platform import Assigned, Command, Platform, Receipt
from otterpost.adapters.postgres import Connection
from otterpost.agent.harness import DEFAULT_BUDGET, BudgetExhausted, RunContext, RunFailure
from otterpost.agent.langchain.planner import OttoPlanner
from otterpost.domain.contracts import CustomerMessage, Execution
from otterpost.domain.operations import REASONS
from otterpost.runtime.batches import LEASE, Work, claim, renew
from otterpost.runtime.commit import finish, save_timer, stage
from otterpost.runtime.operations import options_for
from otterpost.runtime.reviews import decision, latest, schedule_review
from otterpost.runtime.timers import check_due, rearm

type Pool = AsyncConnectionPool[Connection]
logger = logging.getLogger(__name__)


class Workers:
    def __init__(self, pool: Pool, planner: OttoPlanner, platform: Platform):
        self.pool = pool
        self.planner = planner
        self.platform = platform
        self.stop = asyncio.Event()
        self.beats: dict[str, float] = {}
        self.loops = {
            "reports": self.report,
            "reviews": self.reviews,
            "worker-1": self.process,
            "worker-2": self.process,
        }

    def ready(self) -> bool:
        return all(
            name in self.beats and monotonic() - self.beats[name] < 10 for name in self.loops
        )

    async def run(self) -> None:
        async with asyncio.TaskGroup() as group:
            for name, step in self.loops.items():
                group.create_task(self.loop(name, step), name=name)

    async def loop(self, name: str, step: Callable[[str], Awaitable[None]]) -> None:
        while not self.stop.is_set():
            try:
                await step(name)
                self.beats[name] = monotonic()
            except Error, PoolTimeout, httpx.HTTPError, ValueError:
                logger.warning("%s step failed. Retrying.", name)
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=0.5)
            except TimeoutError:
                pass

    async def report(self, name: str) -> None:
        # Deliver independently of the case lane. A lost acknowledgement reuses
        # the batch ID, and reporting cannot cancel consent or submit an effect.
        async with self.pool.connection() as db:
            row = await (
                await db.execute("""SELECT b.workspace_id,b.case_id,b.id,l.reference
              FROM otto.batches b JOIN otto.lanes l ON l.workspace_id=b.workspace_id AND l.id=b.case_id
              WHERE b.status='failed' AND b.receipt IS NULL AND b.reported_at IS NULL
                AND (b.retry_at IS NULL OR b.retry_at<=now())
              ORDER BY b.created_at LIMIT 1""")
            ).fetchone()
            if not row:
                return
            await db.execute(
                "UPDATE otto.batches SET retry_at=now()+interval '3 seconds' WHERE id=%s",
                (row["id"],),
            )
        response = await self.platform.http.post(
            "/internal/failures", json={k: str(v) for k, v in row.items()}
        )
        response.raise_for_status()
        data = response.json()
        async with self.pool.connection() as db:
            if data.get("receipt"):
                receipt = Receipt.model_validate(data["receipt"])
                if receipt.request_id != row["id"]:
                    raise ValueError("Mismatched recovery receipt")
                if data["action"] != "failure":
                    await save_timer(db, row["workspace_id"], row["case_id"], receipt)
                    await db.execute(
                        """UPDATE otto.inbox SET status='processed'
                        WHERE workspace_id=%s AND case_id=%s AND batch_id=%s AND status='failed'""",
                        (row["workspace_id"], row["case_id"], row["id"]),
                    )
                await db.execute(
                    """UPDATE otto.batches SET receipt=%s,status=%s,reported_at=now()
                    WHERE workspace_id=%s AND case_id=%s AND id=%s AND status='failed'""",
                    (
                        Jsonb(data["receipt"]),
                        "failed" if data["action"] == "failure" else "committed",
                        row["workspace_id"],
                        row["case_id"],
                        row["id"],
                    ),
                )
            elif not data.get("pending"):
                await db.execute(
                    "UPDATE otto.batches SET reported_at=now() WHERE id=%s", (row["id"],)
                )
            else:
                await db.execute(
                    "UPDATE otto.batches SET retry_at=now()+interval '8 seconds' WHERE id=%s",
                    (row["id"],),
                )

    async def reviews(self, name: str) -> None:
        items = await self.platform.eligible()
        await check_due(self.pool, self.platform, items)
        for item in items:
            async with self.pool.connection() as db:
                await schedule_review(db, item)

    async def decide(
        self, work: Work, current: Assigned, name: str
    ) -> tuple[Command | None, Execution | None]:
        p = current.parcel
        e = work.events[0]
        kind = e["event_type"]
        if (
            work.key.case_id != current.case_id
            or work.key.workspace_id != current.workspace_id
            or any(row["assignment"] != current.assignment for row in work.events)
            or not p.otto_assigned
            or p.delivered_at is not None
        ):
            return None, None

        def command(action: Any, **kwargs: Any) -> Command:
            return Command(
                action=action,
                request_id=work.batch_id,
                expected_version=p.control_version,
                events=[row["id"] for row in work.events],
                **kwargs,
            )

        if (kind == "operator.completed" and e["payload"].get("slot") == "premium-am") or (
            kind == "approval.decided" and e["payload"].get("interrupt_id")
        ):
            if (
                not current.finding
                or not p.evidence_id
                or p.tracking_uncertain
                or p.scan_status != "attempt_failed"
            ):
                return None, None
            if kind == "operator.completed" and (
                "book" not in current.actions
                or str(p.evidence_id) != e["payload"].get("evidence_id")
            ):
                return None, None
            # The BFF carries the opaque proposal thread and interrupt
            # together. Never send ordinary chat into a parked proposal.
            handle = e["payload"].get("interrupt_id")
            thread = UUID(handle.split(":")[0]) if handle else work.batch_id
            message = CustomerMessage(
                scope=work.key,
                event_id=e["id"],
                external_id=e["external_id"],
                actor_id=e["actor_id"],
                occurred_at=e["occurred_at"],
                event_type="operator.completed",
                body="Premium review",
            )
            context = RunContext(work.batch_id, thread, p, (message,))
            if not handle:
                pending = await self.guarded(self.planner.premium(context), work, name)
                return command(
                    "premium",
                    slot="premium-am",
                    evidence_id=p.evidence_id,
                    interrupt_id=f"{thread}:{pending}",
                ), None
            approved = e["payload"]["approved"]
            if approved and (
                str(p.task_id) != e["payload"]["approval_id"] or p.task_status != "approved"
            ):
                return None, None
            await self.guarded(
                self.planner.premium(context, approved, handle.split(":")[1]), work, name
            )
            if approved:
                return command(
                    "book", slot="premium-am", evidence_id=p.evidence_id, approval_id=p.task_id
                ), None
            return None, None
        if kind == "review.due":
            if "review" not in current.actions or latest(p.clock_at) != e["review_date"]:
                return None, None
            return command("review", body=decision(p)), None
        options = None
        if kind == "customer.followup_requested":
            if current.request_event != e["id"] or "schedule" not in current.actions:
                return None, None
        elif kind == "customer.message":
            if "reply" not in current.actions:
                return None, None
        else:
            options = options_for(work, current)
            if not options:
                return None, None

        try:
            plan = await self.guarded(self.planner(work.batch(p, options)), work, name)
            if (
                plan.batch_id != work.batch_id
                or plan.scope != work.key
                or plan.control_version != p.control_version
                or plan.event_ids != tuple(r["id"] for r in work.events)
            ):
                raise RunFailure("Invalid batch")
            trace = plan.execution.trace_id if plan.execution else None
            if options:
                intent = plan.decision
                if not intent or not options.permits(intent) or plan.reply or plan.follow_ups:
                    raise RunFailure("Invalid operational proposal")
                # Only the current platform projection can supply evidence or
                # the generation. Never accept a destination or model prose.
                match intent.action:
                    case "send":
                        return command(
                            "send", generation=p.generation, trace_id=trace
                        ), plan.execution
                    case "assist":
                        return command("assist", trace_id=trace), plan.execution
                    case "book":
                        return command(
                            "book", slot=intent.slot, evidence_id=p.evidence_id, trace_id=trace
                        ), plan.execution
                    case "review":
                        return command(
                            "review", body=REASONS[intent.reason], trace_id=trace
                        ), plan.execution
            if (
                kind == "customer.followup_requested"
                and len(plan.follow_ups) == 1
                and plan.follow_ups[0].evidence_ids == (e["id"],)
            ):
                return command(
                    "schedule",
                    due_at=plan.follow_ups[0].due_at,
                    evidence_id=e["id"],
                    trace_id=trace,
                ), plan.execution
            if kind == "customer.message" and plan.reply:
                return command("reply", body=plan.reply, trace_id=trace), plan.execution
            raise RunFailure("Wrong proposal")
        except (BudgetExhausted, RunFailure, TimeoutError, ValueError) as exc:
            if work.failures < 2 and not isinstance(exc, BudgetExhausted):
                raise RunFailure("Retry planner") from None
            return command("failure", evidence_id=e["id"]), None

    async def guarded[T](self, call: Awaitable[T], work: Work, name: str) -> T:
        """Both graph turns and approval interrupts share the same real-time budget."""
        task = asyncio.ensure_future(call)
        try:
            async with asyncio.timeout(DEFAULT_BUDGET.seconds):
                while not task.done():
                    done, _ = await asyncio.wait({task}, timeout=LEASE.total_seconds() / 3)
                    if not done:
                        async with self.pool.connection() as db:
                            if not await renew(db, work):
                                raise RunFailure("Lost lease")
                        self.beats[name] = monotonic()
                return task.result()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def process(self, name: str) -> None:
        async with self.pool.connection() as db:
            work = await claim(db)
        if not work:
            return
        retry_after = 0
        receipt = None
        peer_status = None
        outcome = "superseded"
        try:
            # A crash after either commit leaves the original payload and key.
            # Reconcile that command first, even if the case has since changed.
            if work.command:
                cmd = Command.model_validate(work.command)
            else:
                current = await self.platform.read(work.reference)
                # Peer work uses the normal case lease, never the customer graph.
                # Only a current assignment may release a scan status.
                event = work.events[0]
                if event["event_type"] == "peer.status_requested":
                    if (
                        event["source"] == "refund-desk"
                        and current.parcel.otto_assigned
                        and current.parcel.delivered_at is None
                        and event["assignment"] == current.assignment
                        and work.key.case_id == current.case_id
                        and work.key.workspace_id == current.workspace_id
                    ):
                        parcel = current.parcel
                        reliable = parcel.fresh and not parcel.tracking_uncertain
                        peer_status = {
                            "scan": parcel.scan_status if reliable else "unknown",
                            "as_of": parcel.clock_at.isoformat(),
                        }
                        if reliable:
                            if parcel.scan_at:
                                peer_status["observed_at"] = parcel.scan_at.isoformat()
                            if parcel.scan_status == "out_for_delivery":
                                peer_status["estimated_delivery_at"] = parcel.eta.isoformat()
                            if parcel.status == "scheduled" and parcel.due_at:
                                peer_status["next_review_at"] = parcel.due_at.isoformat()
                        outcome = "committed"
                    async with self.pool.connection() as db:
                        await finish(db, work, outcome, peer_status=peer_status)
                    return
                p = current.parcel
                # Case-local observations survive thread rollover, never a new assignment.
                async with self.pool.connection() as db:
                    notes = await (
                        await db.execute(
                            """SELECT body FROM otto.case_notes n WHERE workspace_id=%s AND case_id=%s
                       AND assignment=%s AND (expires_at IS NULL OR expires_at>%s)
                       AND NOT EXISTS(SELECT FROM otto.case_notes c WHERE c.supersedes=n.id)
                       ORDER BY created_at DESC LIMIT 3""",
                            (*work.ids[:2], current.assignment, p.clock_at),
                        )
                    ).fetchall()
                p = p.model_copy(update={"private_notes": tuple(n["body"] for n in notes)})

                current = current.model_copy(update={"parcel": p})
                if (
                    event["event_type"] == "ownership.returned"
                    and event["assignment"] == current.assignment
                    and work.key.case_id == current.case_id
                    and work.key.workspace_id == current.workspace_id
                    and p.otto_assigned
                    and not p.delivered_at
                    and not p.tracking_uncertain
                    and p.scan_status == "out_for_delivery"
                ):
                    async with self.pool.connection() as db:
                        if not await renew(db, work):
                            return
                        await rearm(db, current)
                cmd, execution = await self.decide(work, current, name)
                if cmd:
                    async with self.pool.connection() as db:
                        if not await stage(db, work, cmd, execution):
                            return
            if cmd:
                receipt = await self.platform.submit(
                    work.reference, cmd, work.events[0]["payload"].get("_traceparent")
                )
                outcome = "failed" if cmd.action == "failure" else "committed"
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code == 409:
                outcome = "stale" if work.failures < 2 else "failed"
            elif code in (408, 429) or code >= 500:
                delay = exc.response.headers.get("retry-after", "")
                if delay.isascii() and delay.isdigit() and len(delay) < 9:
                    retry_after = int(delay)
                outcome = "retry"
            elif code not in (403, 404):
                outcome = "failed"
        except RunFailure, TimeoutError:
            outcome = "failed" if work.failures >= 2 else "retry"
        except httpx.HTTPError, ValueError:
            outcome = "retry"
        if outcome == "retry" and work.failures >= 2:
            outcome = "failed"
        async with self.pool.connection() as db:
            await finish(db, work, outcome, receipt, retry_after=retry_after)
