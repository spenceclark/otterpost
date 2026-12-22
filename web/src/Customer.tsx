import { useLayoutEffect, useRef, useState } from "react";
import { ArrowRight, BellRing, Clock3, PackageCheck, PackageSearch, Truck } from "lucide-react";
import head from "../../artwork/Otter head with tangerine cap-3.png";
import otto from "../../artwork/Otter courier waving with a parcel-2.png";
import { Composer } from "./Composer";
import { delivery, stamp, time, type CaseView } from "./demo";

function PromisePanel({ parcel, act, busy }: CaseView) {
  const { due_at, status, delivered_at } = parcel;
  const owner = parcel.owner === "operator" ? "Dispatch" : "Otto";
  const active = status === "scheduled" || status === "queued";
  if (parcel.sms_consent && !active && status !== "sent" && !delivered_at) {
    return <section className="promise" aria-live="polite">
      <h2><Clock3 size={20} />{owner === "Otto" ? "Otto is choosing a check time" : "Check requested from Dispatch"}</h2>
      <p>We’ll show the time here once it’s confirmed.</p>
      <button className="secondary" disabled={busy} onClick={() => act("cancel")}>
        Cancel delay text
      </button>
    </section>;
  }
  if (!status && !parcel.can_request_delay) return null;
  const title = {
    scheduled: owner + " will check at " + (due_at && time(due_at)),
    queued: "Delay text queued",
    sent: "Delay text sent",
    cancelled: "Delay text cancelled",
    available: `Want ${owner} to check?`,
  }[status ?? "available"];
  return <section className="promise" aria-live="polite">
    <h2><BellRing size={20} />{title}</h2>
    <p>{active || !status
      ? "We’ll text you only if your parcel still hasn’t arrived. You can close this page."
      : status === "sent" ? "You can read the simulated text in your conversation."
      : delivered_at ? "Your parcel arrived before the check."
      : "You won’t receive a text about this delay."}</p>
    {parcel.can_request_delay && <button disabled={busy} onClick={() => act("subscribe")}>
      {status === "cancelled" ? "Turn delay text back on" : "Text me if it’s late"} <ArrowRight size={19} />
    </button>}
    {active && <button className="secondary" disabled={busy} onClick={() => act("cancel")}>
      Cancel delay text
    </button>}
  </section>;
}

function Conversation({ parcel, busy, submit, business }: CaseView) {
  const [sms, setSms] = useState("");
  const manual = parcel.owner === "operator";
  const list = useRef<HTMLOListElement>(null);
  const followLatest = useRef(true);
  useLayoutEffect(() => {
    const el = list.current;
    if (el && followLatest.current) el.scrollTop = el.scrollHeight;
  }, [parcel.timeline.at(-1)?.sequence]);

  return <section className="conversation">
    <h2><img src={head} alt="" />Conversation with {manual ? "Dispatch" : "Otto"}</h2>
    <ol aria-label="Parcel updates" role="log" tabIndex={0} ref={list} onScroll={event => {
      const el = event.currentTarget;
      followLatest.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
    }}>
      {parcel.timeline.map(entry => {
        const mine = entry.source === parcel.customer_name;
        const sms = entry.source === "Simulated SMS";
        const author = mine ? "You · Web" : sms ? "Otto · Simulated SMS" :
          entry.source === "Otto" ? "Otto · Web" : entry.source;
        return <li key={entry.sequence} className={mine ? "mine" : sms ? "sms" : ""}>
          <div className="byline"><strong>{author}</strong>
            <time dateTime={entry.occurred_at}>{stamp(entry.occurred_at)}</time>
          </div>
          <p>{entry.body}</p>
        </li>;
      })}
    </ol>
    {!manual && !!parcel.pending_messages && <p className="pending" role="status">
      <Clock3 size={15} />{parcel.pending_messages === 1 ? "Message queued for Otto" :
        parcel.pending_messages + " messages queued for Otto"}
    </p>}
    {parcel.delivered_at && !parcel.dispute_open ? <p className="closed">
      {parcel.dispute_resolved_at ? "Dispatch has closed this review." : "Delivery confirmed."} This conversation is closed.
    </p> :
      <Composer submit={submit} busy={busy} manual={manual} />}
    {parcel.status === "sent" && !parcel.delivered_at && <div className="composer">
      <label>Simulated SMS reply<input value={sms} maxLength={1000} onChange={e => setSms(e.target.value)} /></label>
      <button disabled={busy || !sms.trim()} onClick={async () => {
        if (await business("sms_reply", {body: sms})) setSms("");
      }}>Reply by SMS</button>
    </div>}
  </section>;
}

export function Customer(props: CaseView) {
  const { parcel } = props;
  return <div className="customer">
    <div className="summary">
      <section className="hero">
        <div>
          <strong>{parcel.dispute_open ? <PackageSearch /> : parcel.delivered_at ? <PackageCheck /> : <Truck />} {parcel.reference}</strong>
          <h1>{parcel.dispute_open ? "Delivery under review" : parcel.dispute_resolved_at ? "Delivery review closed" :
            parcel.delivered_at ? "Delivered" : parcel.tracking_uncertain ? "Checking delivery" :
            parcel.scan_status === "attempt_failed" ? "Delivery attempted" : "Out for delivery"}</h1>
          <p>{delivery(parcel)}</p>
          {parcel.scan_at && !parcel.dispute_open && !parcel.dispute_resolved_at &&
            <small>Last scan · {time(parcel.scan_at)} London</small>}
        </div>
        <img src={otto} alt="" />
      </section>
      {parcel.dispute_open ?
        <section className="promise" aria-live="polite">
          <h2><PackageSearch size={20} />Dispatch is checking the delivery record</h2>
          <p>Send a message here if you have details that could help.</p>
        </section> : parcel.dispute_resolved_at ?
        <section className="promise">
          <h2><Clock3 size={20} />Review completed</h2>
          <p>Dispatch closed the review on {stamp(parcel.dispute_resolved_at)} London. You can still read your conversation.</p>
        </section> : parcel.tracking_uncertain && !parcel.delivered_at ?
        <section className="promise"><h2><Clock3 size={20} />Checking the latest scans</h2>
          <p>No delay text is planned while Dispatch checks the delivery status.</p>
        </section> : parcel.scan_status === "attempt_failed" ?
        <section className="promise"><h2><Clock3 size={20} />Access check needed</h2>
          <p>No delay text is planned. You can leave a message about the entrance.</p>
        </section> :
        (!parcel.delivered_at || parcel.status) && <PromisePanel {...props} />}
    </div>
    <Conversation {...props} />
  </div>;
}
