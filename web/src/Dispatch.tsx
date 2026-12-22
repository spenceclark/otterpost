import { useState } from "react";
import { Clock3, History, Inbox, LockKeyhole, Truck } from "lucide-react";
import { Composer } from "./Composer";
import { type CaseView, type Parcel, type QueueItem, delivery, stamp, time } from "./demo";

function Controls({ parcel, act, busy }: CaseView) {
  if (parcel.delivered_at) return parcel.due_at && Date.parse(parcel.clock_at) <= Date.parse(parcel.due_at)
    ? <button className="link" disabled={busy} onClick={() => act("past_check")}>Advance beyond cancelled check</button> : null;
  const due = parcel.due_at ? Date.parse(parcel.due_at) : 0;
  const now = Date.parse(parcel.clock_at);
  const before = (minutes: number) => time(new Date(due - minutes * 60000).toISOString());
  return <details className="controls" open>
    <summary><Clock3 size={18} />Demo controls</summary>
    <p>Time changes apply to all parcels.</p>
    {!!due && <div>
      <button disabled={busy || now >= due - 600000} onClick={() => act("before_restart")}>
        Advance to {before(10)}
      </button>
      <button disabled={busy || now >= due - 60000} onClick={() => act("deliver")}>
        Deliver at {before(1)}
      </button>
      <button disabled={busy || now >= due} onClick={() => act("advance")}>
        Advance to check
      </button>
    </div>}
    <div>
      <button disabled={busy || parcel.scan_status === "attempt_failed"} onClick={() => act("depot_failed")}>
        Report failed attempt
      </button>
      <button disabled={busy} onClick={() => act("depot_delivered")}>
        Confirm delivery
      </button>
    </div>
    <div>
      <button disabled={busy} onClick={() => act("partner_delivered")}>Stage partner delivery</button>
      <button disabled={busy} onClick={() => act("next_poll")}>
        Next poll · {time(new Date((Math.floor(now / 300000) + 1) * 300000).toISOString())}
      </button>
    </div>
    <div>
      <button disabled={busy} onClick={() => act("morning_review")}>Next morning review · 08:00 London</button>
    </div>
  </details>;
}

function Work({ parcel: p, business, busy }: CaseView) {
  const [body, setBody] = useState("");
  const [finding, setFinding] = useState("");
  const [grace, setGrace] = useState(30);
  const choices = [30, 15, 45, 60].map(minutes => ({
    minutes, due: new Date(Date.parse(p.eta) + 60000 * minutes),
  })).filter(option => option.due.valueOf() >= Date.parse(p.clock_at) + 300000);
  const due = choices.find(option => option.minutes === grace)?.due ?? choices[0]?.due;
  const manual = p.owner === "operator";
  const premium = { approval_id: p.task_id, slot: "premium-am" };
  return <section className="notes work">
    <h2>Dispatch actions</h2>
    <fieldset disabled={busy}>
      <div>
        {p.automation_enabled && <button onClick={() => business(manual ? "handback" : "takeover")}>
          {manual ? "Return to Otto" : "Take ownership"}</button>}
        {(p.automation_enabled || p.paused) && <button onClick={() => business(p.paused ? "resume" : "pause")}>
          {p.paused ? "Enable Otto" : "Pause Otto for all"}</button>}
      </div>
      {p.stalled && <p>Otto is unreachable. Events are waiting for delivery.</p>}
      {p.fired_at && p.status === "scheduled" &&
        <button onClick={() => business("send", { generation: p.generation })}>Send due delay text</button>}
      {p.sms_consent && (!p.status || p.status === "cancelled") && due && <div>
        <select aria-label="Check at" value={due.toISOString()} onChange={event =>
          setGrace(choices.find(option => option.due.toISOString() === event.target.value)!.minutes)}>
          {choices.map(({due}) => <option key={due.toISOString()} value={due.toISOString()}>{time(due.toISOString())} London</option>)}
        </select>
        <button onClick={() => business("schedule", { due_at: due.toISOString() })}>Promise delay text</button>
      </div>}
      {p.scan_status === "attempt_failed" && !p.task_id && !p.evidence_id &&
        <button onClick={() => business("assist")}>Request depot call</button>}
      {p.task_kind === "access" && (p.task_status === "open" ?
        <button onClick={() => business("claim", { evidence_id: p.task_id })}>Claim depot call</button> :
        <><label>Verified finding for Otto<textarea value={finding} maxLength={2000} onChange={e => setFinding(e.target.value)} /></label>
        <button disabled={!finding.trim()} onClick={() => business("complete", { body: finding, evidence_id: p.task_id })}>Return finding</button>
        {!manual && <button disabled={!finding.trim()} onClick={() => business("complete", { body: finding, evidence_id: p.task_id, slot: "premium-am" })}>Return for premium review</button>}</>)}
      {p.evidence_id && !p.task_id && p.scan_status === "attempt_failed" && (!p.booking_status || p.booking_status === "suppressed") &&
        <div><button onClick={() => business("book", { slot: "standard-am", evidence_id: p.evidence_id })}>Book standard morning</button>
        <button onClick={() => business("premium", { slot: "premium-am", evidence_id: p.evidence_id })}>Request premium · £5</button></div>}
      {p.task_kind === "premium" && <><p>Premium morning · £5 · expires {p.task_expiry && stamp(p.task_expiry)}</p>
        {p.task_status === "approved" ? <button onClick={() => business("book", { ...premium, evidence_id: p.evidence_id })}>Book approved slot</button> :
        <div><button onClick={() => business("approve", premium)}>Approve</button>
        <button onClick={() => business("reject", premium)}>Reject</button></div>}</>}
      {p.booking_status && <p>Booking {p.booking_status} {p.confirmation}</p>}
      {p.sms_consent && (p.status === "scheduled" || p.status === "queued") && <button onClick={() => business("cancel")}>Cancel delay text</button>}
      <label>Customer reply<textarea value={body} maxLength={2000} rows={2} onChange={e => setBody(e.target.value)} /></label>
      <button disabled={!body.trim()} onClick={async () => {
        if (await business("reply", { body })) setBody("");
      }}>Send as Dispatch</button>
    </fieldset>
  </section>;
}

function Activity({ parcel }: { parcel: Parcel }) {
  return <section className="activity">
    <h2><History size={20} />Case activity</h2>
    <ol aria-label="Case activity">
      {parcel.timeline.toReversed().map(entry =>
        <li key={entry.sequence}>
          <div className="byline">
            {entry.source.startsWith("Private note ·") && <LockKeyhole size={14} />}
            <strong>{entry.source}</strong>
            <time dateTime={entry.occurred_at}>{stamp(entry.occurred_at)}</time>
          </div>
          <p>{entry.body}</p>
          {entry.trace_id && <a
            href={`/api/dispatch/parcels/${encodeURIComponent(parcel.reference)}/traces/${entry.trace_id}`}
            target="_blank" rel="noreferrer">View LangSmith trace</a>}
        </li>
      )}
    </ol>
  </section>;
}

const labels = {
  review: "Needs review", failed: "Failed", overdue: "Overdue", due_soon: "Due soon",
  open: "Open", paused: "Paused", resolved: "Resolved",
};

type Props = CaseView & {
  queue: QueueItem[];
  select: (reference: string) => void;
  filter: string;
  setFilter: (filter: string) => void;
};

export function Dispatch({ queue, select, filter, setFilter, ...props }: Props) {
  const { parcel, submit, busy } = props;
  const selected = queue.find(item => item.reference === parcel.reference);
  const visible = queue.filter(item => filter === "all" || item.state === filter);
  return <div className="dispatch">
    <aside className="queue">
      <h2><Inbox size={20} />Cases <span>{visible.length}</span></h2>
      <select aria-label="Filter cases" value={filter} onChange={event => setFilter(event.target.value)}>
        <option value="all">All cases</option>
        {Object.entries(labels).map(([state, label]) =>
          <option key={state} value={state}>{label} ({queue.filter(q => q.state === state).length})</option>)}
      </select>
      <div>
        {visible.map(item => <button key={item.reference} aria-pressed={item.reference === parcel.reference}
          onClick={() => select(item.reference)}>
          <span><strong>{item.reference}</strong>
            <small className={item.state}>{labels[item.state]}</small>
          </span>
          <span>{item.customer_name}</span>
          <small>{item.next_action}{item.deadline && " · " + time(item.deadline)}</small>
        </button>)}
        {!visible.length && <p>No cases match this filter.</p>}
      </div>
    </aside>
    <div className="investigation">
      <section className="case">
        <h1>{parcel.reference} · {parcel.customer_name}</h1>
        <p><Truck size={18} />{delivery(parcel)}</p>
        <dl>
          {selected && <><dt>Next action</dt><dd>{selected.next_action}
            {selected.deadline && " · " + time(selected.deadline)}</dd></>}
          <dt>Owner</dt><dd>{parcel.owner === "operator" ? "Dispatch" : "Otto"}</dd>
          {parcel.scan_at && <><dt>Last scan</dt><dd>{time(parcel.scan_at)} London</dd></>}
          <dt>Follow-up</dt>
          <dd>{parcel.due_at ? "Delay text at " + time(parcel.due_at) + " · " + parcel.status :
            "No delay text requested"}</dd>
          {parcel.pending_messages !== undefined && <>
            <dt>Inbox</dt><dd aria-live="polite">{parcel.pending_messages} queued</dd>
          </>}
        </dl>
      </section>
      {!parcel.delivered_at && <Work {...props} />}
      <Composer privateNote busy={busy} submit={submit} />
      <Controls {...props} />
      {parcel.automation_enabled && <button className="link" disabled={busy} onClick={() => props.business("replay")}>Replay case events</button>}
    </div>
    <Activity parcel={parcel} />
  </div>;
}
