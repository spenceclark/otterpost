import { useState, useRef, useLayoutEffect } from "react";
import { BellOff, MessageSquareText, Send, Smartphone, TriangleAlert } from "lucide-react";
import head from "../../artwork/Otter head with tangerine cap-3.png";
import { time, stamp, type CaseView, type Parcel, type SmsMode } from "./demo";

// These are SMS outcomes, independent of the parcel scan and the status of
// the original scheduled check. A terminal commitment can still be uncertain.
const outcomes = {
  pending: "Delay text pending",
  queued: "Delay text queued by carrier",
  sent: "Delay text sent",
  delivered: "Delay text delivered to phone",
  failed: "Delay text failed",
  uncertain: "Text delivery unconfirmed",
  suppressed: "Delay text stopped",
};

export function smsOutcome(p: Parcel) {
  if (p.status !== "queued" && p.status !== "sent") return null;
  if (p.sms_status) return outcomes[p.sms_status];
  return p.status === "queued" ? "Delay text queued" : "Delay text sent";
}

export function SmsModeLabel({ mode }: { mode: SmsMode }) {
  return <strong className={"sms-mode " + mode}>
    <Smartphone size={14} />
    {mode === "live" ? "Live SMS · real phone" :
      mode === "simulated" ? "Simulated SMS" : "SMS sending off"}
  </strong>;
}

// A change of selection only loads that case. Linking requires a separate
// click and uses the chosen parcel's own version and authenticated endpoint.
export function SmsPicker({ references, select, parcel, busy, business }: CaseView & {
  references: string[]; select: (ref: string) => void;
}) {
  return <section className="sms-picker" aria-labelledby="sms-choice">
    <h2 id="sms-choice"><MessageSquareText size={20} />Which parcel is your text about?</h2>
    <p>Your SMS is waiting. Choose the parcel to add it to that conversation.</p>
    <div>
      <select value={parcel.reference} aria-label="Parcel" disabled={busy} onChange={e => select(e.target.value)}>
        {references.map(ref => <option key={ref}>{ref}</option>)}
      </select>
      {parcel.delivered_at && !parcel.dispute_sms ? <p>Choose a parcel with an open conversation.</p> :
        <button disabled={busy} onClick={() => business("sms_select")}>Link text to {parcel.reference}</button>}
    </div>
  </section>;
}

function StopTexts({ business, busy }: Pick<CaseView, "business" | "busy">) {
  const [confirm, setConfirm] = useState(false);
  return confirm ? <div className="stop-texts">
    <p>Stop all texts for this account? This also cancels pending delay texts for your other parcels.</p>
    <div className="form-actions">
      <button disabled={busy} className="secondary" onClick={() => setConfirm(false)}>Keep texts</button>
      <button disabled={busy} onClick={() => business("sms_stop")}>Stop all texts</button>
    </div>
  </div> : <button className="link" disabled={busy} onClick={() => setConfirm(true)}>
    <BellOff size={15} />Stop texts for all parcels
  </button>;
}

export function PhoneInbox({ parcel: p, busy, business }: CaseView) {
  const [draft, setDraft] = useState("");
  const list=useRef<HTMLOListElement>(null);
  useLayoutEffect(()=>{
    if (list.current && location.pathname==="/phone") list.current.scrollTop=list.current.scrollHeight;
  },[p.timeline.at(-1)?.sequence]);
  if (p.delivered_at && !p.dispute_sms && !p.investigation) return null;
  if (p.sms_opted_out) return <p className="sms-off"><BellOff size={17} />Texts are off for all your parcels.</p>;
  if (!p.sms_contact) return null;
  const simulated = p.sms_mode === "simulated";
  const handset = !!p.investigation && location.pathname === "/phone";
  const day = new Intl.DateTimeFormat("en-GB", {weekday:"long",day:"numeric",month:"short",timeZone:"Europe/London"});
  const incoming = p.customer_name + " · SMS";
  const messages = p.timeline.filter(m => m.source === "Simulated SMS" || m.source === incoming);
  const hasText = messages.some(m => m.source === "Simulated SMS");

  return <section className="phone" aria-label={simulated ? "Simulated phone inbox" : "SMS settings"}>
    {simulated ? <details open={messages.length > 0 || location.pathname === "/phone"}>
      <summary>
        {handset ? <><img src={head} alt="" /><span>Otto at OtterPost<small>{p.reference} · Simulated SMS</small></span></> :
          <><Smartphone size={21} />
          <span>{p.customer_name.split(" ")[0]}’s phone<small>Simulated inbox · {p.sms_contact}</small></span></>}
      </summary>
      {messages.length ? <ol ref={list} aria-label="Simulated texts">
        {messages.map((m,index) => <li key={m.sequence} className={m.source === incoming ? "mine" : ""}>
          {handset && (!index || day.format(new Date(messages[index-1].occurred_at)) !== day.format(new Date(m.occurred_at))) && <div className="sms-day">{day.format(new Date(m.occurred_at))}</div>}
          <div className="byline">
            <strong>{m.source === incoming ? "You" : "OtterPost"}</strong>
            <time dateTime={m.occurred_at}>{p.investigation && !handset ? stamp(m.occurred_at) : time(m.occurred_at)}</time>
          </div>
          <p>{m.body}</p>
        </li>)}
      </ol> : <p>This is a simulated phone. Texts here stay in the demo.</p>}
      {p.delivered_at && !p.dispute_sms ? <p>Conversation closed</p> : p.sms_clarification ? <p>Link your waiting text to a parcel above.</p> :
        <form onSubmit={async event => {
          event.preventDefault();
          if (!busy && draft.trim() && await business("sms_reply", { body: draft.trim() })) setDraft("");
        }}>
          <label><span className={handset?"sr-only":""}>Simulated SMS reply</span>
            <input value={draft} readOnly={busy} maxLength={1000} placeholder={handset?"Text Otto…":"Text OtterPost…"}
              onChange={e => setDraft(e.target.value)} />
          </label>
          <button disabled={busy || !draft.trim()}><span className={handset?"sr-only":""}>{hasText ? "Reply by SMS" : "Send simulated SMS"}</span><Send size={18} /></button>
        </form>}
    </details> : <p><strong>Phone · {p.sms_contact}</strong><br />{p.sms_mode === "live"
      ? "Reply to a text on your phone to continue here." : "Outbound texts are switched off."}</p>}
    <StopTexts business={business} busy={busy} />
  </section>;
}

export function SmsRelease({ parcel: p, business, busy }: CaseView) {
  const [confirm, setConfirm] = useState(false);
  if (p.sms_mode !== "live" || p.status !== "queued" || p.sms_status !== "pending" ||
      !p.sms_contact || !p.sms_consent || p.sms_opted_out || p.delivered_at) return null;
  return <section className="notes work release" aria-labelledby="sms-release">
    <h2 id="sms-release"><TriangleAlert size={20} />Live SMS pending</h2>
    <p>One real delay text for {p.reference} to {p.sms_contact}.</p>
    <fieldset disabled={busy}>
      {confirm ? <>
        <p>Send this text now? Carrier charges may apply. You can’t undo this.</p>
        <div>
          <button onClick={() => setConfirm(false)}>Go back</button>
          <button className="send-live" onClick={() => {
            setConfirm(false);
            void business("release_sms", { generation: p.generation });
          }}>Send one live SMS</button>
        </div>
      </> : <button onClick={() => setConfirm(true)}>Review live SMS</button>}
    </fieldset>
  </section>;
}
