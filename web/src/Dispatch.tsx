import { useState } from "react";
import { Clock3, History, Inbox, LockKeyhole, Truck } from "lucide-react";
import { InternalNotes } from "./InternalNotes";
import { Knowledge, waiting } from "./Knowledge";
import { ClockControl, KnownAbout, Shift, Turns } from "./Support";
import { Composer } from "./Composer";
import { Booking, DispatchTask } from "./DispatchTask";
import { CustomerReply, Dispute } from "./DispatchReview";
import { Receipt, smsOutcome } from "./Sms";
import { type CaseView, type QueueItem, delivery, stamp, time } from "./demo";

function Controls({ parcel, act, busy }: CaseView) {
  if (parcel.delivered_at) return parcel.due_at && Date.parse(parcel.clock_at) <= Date.parse(parcel.due_at)
    ? <button className="link" disabled={busy} onClick={() => act("past_check")}>Advance beyond cancelled check</button> : null;
  const due = parcel.due_at ? Date.parse(parcel.due_at) : 0;
  const now = Date.parse(parcel.clock_at);
  const before = (minutes: number) => time(new Date(due - minutes * 60000).toISOString());
  return <details className="controls" open>
    <summary><Clock3 size={18} />Demo controls</summary>
    <p>Time changes apply to all parcels.</p>
    {parcel.task_expiry && Date.parse(parcel.task_expiry) > now && <div>
      <button disabled={busy} onClick={() => act("expire")}>
        Advance 31 min · {parcel.task_kind === "premium" ? "expire approval" : "escalate depot call"}
      </button>
    </div>}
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

function Handback({ business }: Pick<CaseView, "business">) {
  const [reason, setReason] = useState("");
  return <>
    <label>Handback reason
      <textarea rows={2} required maxLength={2000} value={reason} aria-describedby="handback-hint"
        onChange={e => setReason(e.target.value)} />
    </label>
    <p className="hint" id="handback-hint">Only Dispatch and Otto can see this. Tell Otto what changed and what to check next.</p>
    <button disabled={!reason.trim()} onClick={() => business("handback", { body: reason.trim() })}>Return to Otto</button>
  </>;
}

function Recovery({ parcel: p, business }: Pick<CaseView, "parcel" | "business">) {
  const [reason, setReason] = useState("");
  const [reference, setReference] = useState("");
  const [status, setStatus] = useState("");
  const conflict = p.recovery_actions?.includes("resolve_conflict");
  const missing = p.recovery_actions?.includes("confirm_absence");
  if (!p.tracking_uncertain && p.booking_status !== "uncertain") return null;
  if (!p.recovery_actions) return <p>Escalate to the depot. This version cannot close the issue in Dispatch.</p>;
  if (!conflict && !missing) return <p>Take ownership to record the depot’s response.</p>;
  return <>
    <label>Private evidence and reason
      <textarea rows={2} maxLength={2000} value={reason} onChange={e => setReason(e.target.value)} />
    </label>
    {conflict && <>
      <label>Verified status
        <select value={status} onChange={e => setStatus(e.target.value)}>
          <option value="">Select the scan confirmed by the depot</option>
          {[p.scan_status, p.conflicting_status].map(s => <option key={s} value={s}>{s?.replaceAll("_", " ")}</option>)}
        </select>
      </label>
      <button disabled={!status || !reason.trim()} onClick={() => business("resolve_conflict",
        { body: reason.trim(), evidence_id: p.conflict_id, selected_status: status })}>Resolve conflicting scans</button>
    </>}
    {missing && <>
      <p>Only close this operation if the courier has confirmed no booking exists. This stops any late submission.</p>
      <label>Courier confirmation reference
        <input maxLength={120} value={reference} onChange={e => setReference(e.target.value)} />
      </label>
      <button disabled={!reason.trim() || !reference.trim()} onClick={() => business("confirm_absence",
        { body: reason.trim(), evidence_id: p.booking_id, courier_reference: reference.trim() })}>Record confirmed absence</button>
    </>}
  </>;
}

function Work({ parcel: p, business, busy }: CaseView) {
  const [grace, setGrace] = useState(30);
  const choices = [30, 15, 45, 60].map(minutes => ({
    minutes, due: new Date(Date.parse(p.eta) + 60000 * minutes),
  })).filter(option => option.due.valueOf() >= Date.parse(p.clock_at) + 300000);
  const due = choices.find(option => option.minutes === grace)?.due ?? choices[0]?.due;
  const manual = p.owner === "operator";
  // Otto keeps the follow-ups. Logistics' simulated delay text is for a desk without him.
  const delayText = !p.support;
  const canArrange = p.scan_status === "attempt_failed" && !p.tracking_uncertain && !p.task_id &&
    (!p.booking_status || p.booking_status === "suppressed");
  return <section className="notes work">
    <h2>Dispatch actions</h2>
    <fieldset disabled={busy}>
      {manual && p.automation_enabled && <Handback business={business} />}
      <div>
        {!manual && <button onClick={() => business("takeover")}>Take ownership</button>}
        {(p.automation_enabled || p.paused) && <button onClick={() => business(p.paused ? "resume" : "pause")}>
          {p.paused ? "Enable Otto" : "Pause Otto for all"}</button>}
      </div>
      {p.automation_enabled && p.worker_available === false && <p role="status">
        Otto is offline. Dispatch can take ownership and continue.
      </p>}
      {p.paused && <p>Automation paused. Dispatch can continue manually.</p>}
      {p.stalled && <p>Event delivery is delayed. Check the operation history before intervening.</p>}
      <Recovery key={[p.booking_id, p.conflict_id, p.control_version].join("/")} parcel={p} business={business} />
      {p.booking_status === "confirmed" && p.scan_status === "attempt_failed" &&
        <p>Confirm the previous booking with the depot before arranging another attempt.</p>}
      {delayText && p.fired_at && p.status === "scheduled" && p.sms_consent && !p.sms_opted_out &&
        <button onClick={() => business("send", { generation: p.generation })}>
          Send due delay text
        </button>}
      {delayText && p.sms_consent && (!p.status || p.status === "cancelled") && due && <div>
        <select aria-label="Check at" value={due.toISOString()} onChange={event =>
          setGrace(choices.find(option => option.due.toISOString() === event.target.value)!.minutes)}>
          {choices.map(({due}) => <option key={due.toISOString()} value={due.toISOString()}>{time(due.toISOString())} London</option>)}
        </select>
        <button onClick={() => business("schedule", { due_at: due.toISOString() })}>Promise delay text</button>
      </div>}
      {canArrange && !p.evidence_id &&
        <button onClick={() => business("assist")}>Request depot call</button>}
      {canArrange && p.evidence_id &&
        <div><button onClick={() => business("book", { slot: "standard-am", evidence_id: p.evidence_id })}>Book standard morning</button>
        <p>Simulated £5 approval. Both slots use 09:00–12:00 London.</p>
        <button onClick={() => business("premium", { slot: "premium-am", evidence_id: p.evidence_id })}>Request premium · £5</button></div>}
      {delayText && p.sms_consent && (p.status === "scheduled" || p.status === "queued") && <button onClick={() => business("cancel")}>Cancel delay text</button>}
      {!p.support && <CustomerReply business={business} />}
    </fieldset>
  </section>;
}

function Activity({ parcel }: CaseView) {
  const [privateOnly, setPrivateOnly] = useState(false);
  const [audit, setAudit] = useState(false);
  const entries = parcel.timeline.filter(entry => privateOnly ? entry.audience === "dispatch" :
    !parcel.support || audit || entry.audience !== "dispatch");
  return <section className="activity" id="activity">
    <div className="activity-heading">
      <h2><History size={20} />{parcel.support && !audit && !privateOnly ? "Customer conversation" : "Case activity"}</h2>
      {parcel.support && <button aria-pressed={audit} onClick={()=>{setPrivateOnly(false);setAudit(!audit)}}>Full history</button>}
      <button aria-pressed={privateOnly} onClick={() => {setAudit(false);setPrivateOnly(!privateOnly)}}>
        <LockKeyhole size={14} />Private only
      </button>
    </div>
    {!entries.length && <p>{privateOnly ? "No private activity yet." : "No activity yet."}</p>}
    <ol aria-label="Case activity">
      {entries.toReversed().map(entry =>
        <li key={entry.sequence} id={"entry-"+entry.sequence}>
          <div className="byline">
            <strong>{parcel.support && (entry.source==="Simulated SMS" || entry.source==="SMS") ? (entry.author ?? "OtterPost") + " · SMS" : entry.source}</strong>
            {entry.audience === "dispatch" && <span className="private"><LockKeyhole size={12} />
              {entry.source.startsWith("Internal note ·") ? "Shared internally" : "Private"}</span>}
            <time dateTime={entry.occurred_at}>{stamp(entry.occurred_at)}</time>
          </div>
          <p>{entry.body}</p>
          <Receipt entry={entry} />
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
  operator: string;
  demoControls: boolean;
  queue: QueueItem[];
  select: (reference: string) => void;
  filter: string;
  setFilter: (filter: string) => void;
  screen: "cases" | "knowledge";
  setScreen: (screen: "cases" | "knowledge") => void;
};

export function Dispatch({ demoControls, queue, select, filter, setFilter, operator, screen, setScreen, ...props }: Props) {
  const { parcel, submit, busy, book, decide, reviewNow } = props;
  const undecided = waiting(book, parcel.clock_at);
  const go = (reference: string) => { setScreen("cases"); select(reference); };
  const selected = queue.find(item => item.reference === parcel.reference);
  const visible = queue.filter(item => filter === "all" || item.state === filter || item.filters?.includes(filter));
  return <div className="dispatch">
    <aside className="queue">
      {book && <button className="screen" aria-pressed={screen === "knowledge"} onClick={() => setScreen("knowledge")}>
        <span><strong>Knowledge</strong>{!!undecided && <small className="review">{undecided} to decide</small>}</span>
        <small>How our depots work</small>
      </button>}
      <h2><Inbox size={20} />Cases <span>{visible.length}</span></h2>
      <select aria-label="Filter cases" value={filter} onChange={event => setFilter(event.target.value)}>
        <option value="all">All cases</option>
        {Object.entries(labels).map(([state, label]) =>
          <option key={state} value={state}>{label} ({queue.filter(q => q.state === state).length})</option>)}
        {queue.some(q=>q.filters) && Object.entries({unclaimed:"Unclaimed",claimed:"Claimed",waiting:"Awaiting answer",contact:"Contact blocked"}).map(([state,label])=>
          <option key={state} value={state}>{label} ({queue.filter(q=>q.filters?.includes(state)).length})</option>)}
      </select>
      <div>
        {visible.map(item => <button key={item.reference} aria-pressed={screen === "cases" && item.reference === parcel.reference}
          onClick={() => go(item.reference)}>
          <span><strong>{item.reference}</strong>
            <small className={item.state}>{labels[item.state]}</small>
          </span>
          <span>{item.customer_name}</span>
          <small>{item.next_action}{item.deadline && " · " + time(item.deadline)}</small>
        </button>)}
        {!visible.length && <p>No cases match this filter.</p>}
      </div>
    </aside>
    {screen === "knowledge" && book && decide ? <Knowledge {...{ book, busy, decide, go, reviewNow }} now={parcel.clock_at} /> : <>
    <div className="investigation">
      {parcel.support && !parcel.dispute_open ? <Shift {...props} operator={operator} openKnowledge={() => setScreen("knowledge")} /> : <section className="case">
        <h1>{parcel.reference} · {parcel.customer_name}</h1>
        <p><Truck size={18} />{delivery(parcel)}</p>
        <dl>
          {selected && <><dt>Next action</dt><dd>{selected.next_action}
            {selected.deadline && " · " + time(selected.deadline)}</dd></>}
          <dt>Owner</dt><dd>{parcel.owner === "operator" ? "Dispatch" : "Otto"}</dd>
          {parcel.scan_at && <><dt>Last scan</dt><dd>{time(parcel.scan_at)} London</dd></>}
          <dt>Follow-up</dt>
          <dd>{smsOutcome(parcel) ?? (parcel.due_at ? "Delay text at " + time(parcel.due_at) + " · " + parcel.status :
            "No delay text requested")}</dd>
          <dt>SMS</dt><dd>{parcel.sms_opted_out ? "Opted out" : parcel.sms_contact ?? "No enrolled phone"}</dd>
          {parcel.pending_messages !== undefined && <>
            <dt>Inbox</dt><dd aria-live="polite">{parcel.pending_messages} queued</dd>
          </>}
        </dl>
        <a className="activity-link" href="#activity"><History size={16} />View case activity</a>
      </section>}
      <KnownAbout {...props} staff />
      {demoControls && parcel.support && <ClockControl {...props}/>}
      {parcel.sms_status === "uncertain" && <p role="alert">
        Check the carrier record before taking action. Do not send another text.
      </p>}
      {parcel.delivered_at && <Dispute key={parcel.dispute_open ? "open" : "closed"} {...props} />}
      {!parcel.dispute_open && <Booking {...props} />}
      {[parcel.task_id, parcel.superseded_task_id].map(id =>
        id && <DispatchTask key={id} id={id} {...props} />)}
      {!parcel.delivered_at && (parcel.support && !parcel.dispute_open ? <details className="additional"><summary>Ownership and courier actions</summary><Work {...props} /></details> : <Work {...props} />)}
      {parcel.support && <Turns key={"turns " + parcel.reference} reference={parcel.reference} revision={parcel.support.revision} />}
      <InternalNotes key={parcel.reference} {...props} />
      <Composer privateNote busy={busy} submit={submit} />
      {demoControls && parcel.sms_mode === "simulated" && <Controls {...props} />}
    </div>
    <Activity key={parcel.reference} {...props} />
    </>}
  </div>;
}
