import { useLayoutEffect, useRef } from "react";
import { ArrowRight, BellRing, Clock3, PackageCheck, PackageSearch, Truck } from "lucide-react";
import head from "../../artwork/Otter head with tangerine cap-3.png";
import otto from "../../artwork/Otter courier waving with a parcel-2.png";
import { Composer } from "./Composer";
import { FollowUps, KnownAbout, Offer } from "./Support";
import { PhoneInbox, Receipt, smsOutcome } from "./Sms";
import { delivery, laterDeliveryDay, stamp, time, type CaseView } from "./demo";

// Logistics' own simulated delay text, for a desk without Otto.
function PromisePanel({ parcel, act, busy }: CaseView) {
  const { due_at, status, delivered_at } = parcel;
  const active = status === "scheduled" || status === "queued";
  const contact = parcel.sms_contact;
  const canText = !!contact && !parcel.sms_opted_out && parcel.sms_mode === "simulated";
  if (parcel.sms_consent && !active && status !== "sent" && !delivered_at && canText) {
    return <section className="promise" aria-live="polite">
      <h2><Clock3 size={20} />Check requested from Dispatch</h2>
      <p>We’ll show the time here once it’s confirmed. Your text will go to {contact}.</p>
      <button className="secondary" disabled={busy} onClick={() => act("cancel")}>
        Cancel delay text
      </button>
    </section>;
  }
  if (!status && !(canText && parcel.can_request_delay)) return null;
  const title = smsOutcome(parcel) ?? {
    scheduled: "Dispatch will check at " + (due_at && time(due_at)),
    queued: "Delay text queued",
    sent: "Delay text sent",
    cancelled: "Delay text cancelled",
    available: "Want us to check?",
  }[status ?? "available"];
  const outcome = parcel.sms_status;
  const message = outcome === "uncertain" ? "We’re checking with the carrier. No second text will be sent." :
    outcome === "failed" ? "The text couldn’t reach your phone. Check this page for parcel updates." :
    outcome === "delivered" ? "Your phone received the text. Check the latest scan for the parcel’s location." :
    outcome === "suppressed" ? "This text was stopped before it could be sent." :
    outcome === "queued" ? "The carrier is processing your text." :
    status === "sent" ? "You can read the text in your conversation." :
    status === "queued" ? "Your text is waiting to be sent." :
    status === "cancelled" ? "You won’t receive a text about this delay." :
    "We’ll text you only if your parcel still hasn’t arrived. You can close this page.";
  return <section className="promise" aria-live="polite">
    <h2><BellRing size={20} />{title}</h2>
    <p>{message}</p>
    {canText && (active || parcel.can_request_delay) &&
      <p className="sms-destination">Simulated phone · {contact}</p>}
    {canText && parcel.can_request_delay && <button disabled={busy} onClick={() => act("subscribe")}>
      {status === "cancelled" ? "Turn delay text back on" : "Text me if it’s late"} <ArrowRight size={19} />
    </button>}
    {active && <button className="secondary" disabled={busy} onClick={() => act("cancel")}>
      Cancel delay text
    </button>}
  </section>;
}

function Conversation(props: CaseView) {
  const { parcel, busy, submit } = props;
  const manual = parcel.owner === "operator";
  const list = useRef<HTMLOListElement>(null);
  const followLatest = useRef(true);
  useLayoutEffect(() => {
    const el = list.current;
    if (el && followLatest.current) el.scrollTop = el.scrollHeight;
  }, [parcel.timeline.at(-1)?.sequence, parcel.support?.offer?.id]);

  return <section className="conversation">
    <h2><img src={head} alt="" />Conversation with {manual ? "Dispatch" : "Otto"}</h2>
    <ol aria-label="Parcel updates" role="log" tabIndex={0} ref={list} onScroll={event => {
      const el = event.currentTarget;
      followLatest.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
    }}>
      {parcel.timeline.map(entry => {
        const inbound = entry.source === parcel.customer_name + " · SMS";
        const mine = inbound || entry.source === parcel.customer_name;
        const sms = entry.source === "Simulated SMS" || entry.source === "SMS";
        const author = entry.automatic ? "OtterPost · Automatic" : inbound ? "You · SMS" : mine ? "You · Web" : sms ? "OtterPost · " + entry.source :
          entry.source === "Otto" ? "Otto · Web" : entry.source;
        return <li key={entry.sequence} className={mine ? "mine" : sms ? "sms" : ""}>
          <div className="byline"><strong>{author}</strong>
            <time dateTime={entry.occurred_at}>{stamp(entry.occurred_at)}</time>
          </div>
          <p>{entry.body}</p>
          <Receipt entry={entry} />
        </li>;
      })}
      {parcel.support?.offer && !manual && <li><Offer {...props} /></li>}
    </ol>
    {!manual && !!parcel.pending_messages && <p className="pending" role="status">
      <Clock3 size={15} />{parcel.support ? "Otto is replying…" : parcel.pending_messages + " messages queued"}
    </p>}
    {parcel.delivered_at && !parcel.dispute_open && !parcel.support ? <p className="closed">
      {parcel.dispute_resolved_at ? "Dispatch has closed this review." : "Delivery confirmed."} This conversation is closed.
    </p> :
      <Composer submit={submit} busy={busy} manual={manual} />}
  </section>;
}

export function Customer(props: CaseView) {
  const { parcel } = props;
  if (location.pathname === "/phone") return <div className="handset"><PhoneInbox {...props} /></div>;
  return <div className="customer">
    {parcel.unreachable_since && <p className="outage" role="status">
      <strong>We can’t reach our parcel system right now.</strong> The tracking here is from {stamp(parcel.unreachable_since)} London.
      {parcel.owner === "otto" && " You can still write to Otto."}
    </p>}
    <div className="summary">
      <section className="hero">
        <div>
          {parcel.support && <small className="source-label">Courier tracking</small>}
          <strong>{parcel.dispute_open ? <PackageSearch /> : parcel.delivered_at ? <PackageCheck /> : <Truck />} {parcel.reference}</strong>
          <h1>{parcel.dispute_open ? "Delivery under review" : parcel.dispute_resolved_at ? "Delivery review closed" :
            parcel.delivered_at ? "Delivered" : parcel.tracking_uncertain ? "Checking delivery" :
            parcel.scan_status === "attempt_failed" ? "Delivery attempted" :
            parcel.booking_status === "confirmed" && laterDeliveryDay(parcel) ? "Redelivery booked" : "Out for delivery"}</h1>
          <p>{parcel.support?.answer && !parcel.delivered_at && !parcel.tracking_uncertain ? "See the latest update from Dispatch below." : delivery(parcel)}</p>
          {parcel.delivered_at && !parcel.dispute_open && <p>{parcel.support ? "Something not right? Tell Otto in the conversation." :
            <>Can’t find your parcel? Contact Dispatch and quote {parcel.reference} to request a delivery review.</>}</p>}
          {parcel.scan_at && !parcel.dispute_open && !parcel.dispute_resolved_at &&
            <small>Last scan · {parcel.support ? stamp(parcel.scan_at) : time(parcel.scan_at)} London</small>}
          {parcel.support && <div><small>Checked · {stamp(parcel.support.checked_at)}</small></div>}
        </div>
        <img src={otto} alt="" />
      </section>
      {parcel.support && !parcel.dispute_open ? <FollowUps {...props} /> : parcel.dispute_open ?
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
      <KnownAbout {...props} />
      {parcel.support && parcel.sms_mode === "simulated" ? <a className="phone-link" href="/phone" target="_blank" rel="noreferrer">Open simulated phone ↗</a> : <PhoneInbox {...props} />}
    </div>
    <Conversation {...props} />
  </div>;
}
