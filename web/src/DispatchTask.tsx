import { useState } from "react";
import { Clock3, LockKeyhole, Phone, TicketCheck, Truck } from "lucide-react";
import { type CaseView, stamp } from "./demo";

function urgency(ms: number, premium: boolean) {
  const minutes = Math.ceil(Math.abs(ms) / 60000);
  const interval = minutes >= 60 ? Math.floor(minutes / 60) + "h " + minutes % 60 + "m" : minutes + " min";
  if (ms > 0) return (premium ? "Expires in " : "Due in ") + interval;
  if (premium) return "Expired";
  return ms === 0 ? "Due now" : "Overdue by " + interval;
}

// The parent keys this component by claim ID. If delivery interrupts a call,
// keep the draft with that call and offer only a private history entry.
export function DispatchTask({ id, parcel: p, business, busy }: CaseView & { id: string }) {
  const [finding, setFinding] = useState("");
  const body = finding.trim();
  if (id === p.superseded_task_id) return <section className="notes work task" aria-label="Closed depot call">
    <h2><LockKeyhole size={19} />Depot call closed</h2>
    <p>The case changed during this call. A late finding stays in Dispatch history and cannot trigger redelivery.</p>
    <fieldset disabled={busy}>
      <label>Late finding<textarea rows={2} maxLength={2000} value={finding} onChange={e => setFinding(e.target.value)} /></label>
      <button disabled={!body} onClick={() => business("late_finding", { evidence_id: id, body })}>Save to history only</button>
    </fieldset>
  </section>;

  const detail = p.task_detail;
  const premium = p.task_kind === "premium";
  const remaining = p.task_expiry ? Date.parse(p.task_expiry) - Date.parse(p.clock_at) : 0;
  const proposal = { approval_id: id, slot: "premium-am" };
  // Access checks have a response target. Only premium approvals have a hard expiry.
  const stale = !detail || p.tracking_uncertain || p.scan_status !== "attempt_failed" ||
    (premium && (!p.evidence_id || remaining <= 0));
  return <section className={p.task_escalated_at ? "notes work task escalated" : "notes work task"} aria-label={premium ? "Premium review" : "Depot call"}>
    <h2>{premium ? <TicketCheck size={20} /> : <Phone size={19} />}
      {premium ? "Premium morning · £5" : "Depot call"}
      <span>{p.task_status}</span>
    </h2>
    {p.task_expiry && <p className={remaining <= 0 ? "deadline late" : "deadline"} aria-live="polite">
      <Clock3 size={16} /><strong>{urgency(remaining, premium)}</strong>
      <time dateTime={p.task_expiry}>{stamp(p.task_expiry)} London</time>
    </p>}
    {p.task_escalated_at && <p className="escalation" role="status">
      Escalated to Dispatch · <time dateTime={p.task_escalated_at}>{stamp(p.task_escalated_at)} London</time>
    </p>}
    {detail && <>
      <p className="question">{detail.question}</p>
      <dl>
        <dt>Evidence</dt><dd>{detail.evidence}</dd>
        <dt>Checks</dt><dd>{detail.checks}</dd>
        <dt>Next step</dt><dd>{detail.next_action}</dd>
      </dl>
    </>}
    {stale && <p role="status">This task needs fresh evidence or a new deadline. Check case activity for changes.</p>}
    <fieldset disabled={busy || stale}>
      {p.task_kind === "access" && p.task_status === "open" &&
        <button onClick={() => business("claim", { evidence_id: id })}>Claim depot call</button>}
      {p.task_kind === "access" && p.task_status === "claimed" && <>
        <label>Verified finding for {p.owner === "operator" ? "Dispatch" : "Otto"}
          <textarea value={finding} maxLength={2000} rows={2} onChange={e => setFinding(e.target.value)} />
        </label>
        <div>
          <button disabled={!body} onClick={() => business("complete", { body, evidence_id: id })}>Return finding</button>
          {p.owner === "otto" && <button disabled={!body} onClick={() =>
            business("complete", { body, evidence_id: id, slot: "premium-am" })}>Return for premium review</button>}
        </div>
      </>}
      {premium && <p>Simulated £5 approval. The standard slot has the same window.</p>}
      {premium && p.task_status === "open" && <div>
        <button onClick={() => business("approve", proposal)}>Approve</button>
        <button onClick={() => business("reject", proposal)}>Reject</button>
      </div>}
      {premium && p.task_status === "approved" &&
        <button onClick={() => business("book", { ...proposal, evidence_id: p.evidence_id })}>Book approved slot</button>}
    </fieldset>
  </section>;
}

export function Booking({ parcel: p, business, busy }: CaseView) {
  if (!p.booking_status) return null;
  return <section className="notes work booking" aria-label="Courier booking">
    <h2><Truck size={20} />Courier booking</h2>
    {p.booking_status === "uncertain" ? <>
      <p>Booking uncertain. Check with the courier for a receipt. This won’t submit another request for redelivery.</p>
      <button disabled={busy || !p.booking_id} onClick={() => business("reconcile", { evidence_id: p.booking_id })}>
        Check existing booking
      </button>
    </> : <p role="status">
      {p.booking_status === "confirmed" && p.confirmation ? "Courier receipt · " + p.confirmation :
        p.booking_status === "suppressed" ? "Booking closed without confirmation." : "Waiting for a courier receipt."}
    </p>}
  </section>;
}
