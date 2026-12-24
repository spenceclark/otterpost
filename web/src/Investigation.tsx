import { useState } from "react";
import { Clock3, Headphones, RadioTower, Truck, MessageCircle, CheckCircle2 } from "lucide-react";
import { stamp, time, type CaseView, type Commitment } from "./demo";

function label(p: Commitment) {
  const channel = p.channel === "sms" ? "Text" : "Web update";
  const deadline = stamp(p.deadline);
  return {
    check: "Tracking check · " + stamp(p.review),
    late: channel + " only if still outstanding · " + deadline,
    watch: channel + " when Dispatch replies or by " + deadline,
    update: channel + " by " + deadline,
    monitor: channel + " for tracking issues until " + deadline,
  }[p.kind];
}

export function FollowUp({parcel, busy, business, offer}: CaseView & {offer?: boolean}) {
  const [review,setReview]=useState("");
  const i = parcel.investigation!;
  const p = offer ? i.offer : i.promise;
  const send = (operation: string) => business("investigate", {operation, id: p?.id});
  if (offer) return <div className="choices">
    <button disabled={busy} onClick={() => send("accept")}>Yes please</button>
    <button disabled={busy} className="secondary" onClick={() => send("decline")}>No thanks</button>
  </div>;
  return <>
    {p && <section className="promise" aria-live="polite">
      <h2><Clock3 size={19} />{label(p)}</h2>
      {p.kind === "update" && <p>Otto will check at {stamp(p.review)} London.</p>}
      <p>{p.blocked ? "Texts are off. Dispatch can see the outstanding check." :
        p.channel === "sms" ? "You can close this page. Reply by text to keep talking to Otto." : p.kind === "check" ? "This is a tracking check. It won’t send a message." : "Look here for your next update."}</p>
      <button className="secondary" disabled={busy} onClick={() => send("cancel")}>Cancel follow-up</button>
      {!p.checked && !p.blocked && <details><summary>Change check time</summary>
        <label>New check · London<input type="datetime-local" value={review} onChange={e=>setReview(e.target.value)} /></label>
        <button disabled={busy || !review} onClick={()=>business("investigate",{operation:"edit",id:p.id,review})}>Move follow-up</button>
      </details>}
    </section>}
    {i.finding && <section className="notes depot">
      <small>Dispatch update · {stamp(i.finding.at)}</small>
      <h2>{i.finding.depot}</h2>
      <p>{i.finding.summary}</p>
      {i.finding.start && i.finding.end && <p>Estimate · {stamp(i.finding.start)} to {stamp(i.finding.end)}</p>}
    </section>}
  </>;
}

function FindingForm({parcel, business, busy, correct}: CaseView & {correct?: boolean}) {
  const i=parcel.investigation!;
  const t=i.task;
  const last=i.reports?.at(-1);
  const [version, setVersion] = useState(t?.revision);
  if (!correct && version !== t?.revision) return <div role="alert">
    The request changed. Check the latest details before reporting back.
    <button onClick={() => setVersion(t?.revision)}>Review updated request</button>
  </div>;
  return <form className="report" onSubmit={async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    if (await business("investigate", {operation: correct ? "correct" : "complete", id: correct ? last?.id : t?.id,
      task_revision: version, ...data, verified: true})) form.reset();
  }}>
    <label>Source<input required name="depot" placeholder="Depot or courier" defaultValue={last?.depot} maxLength={60} /></label>
    <label>Customer-safe finding<textarea name="summary" rows={3} required maxLength={280}
      placeholder="What did they confirm? Keep expectations separate from facts." /></label>
    <label>Next useful check · London<input type="datetime-local" name="review" /></label>
    <details>
      <summary>Estimated delivery window</summary>
      <label>Earliest<input type="datetime-local" name="start" /></label>
      <label>Latest<input type="datetime-local" name="end" /></label>
    </details>
    <label>Private call notes<textarea name="private" rows={2} maxLength={1600} /></label>
    <label className="verify"><input type="checkbox" required />Verified with the source and safe to share</label>
    <button disabled={busy}>{correct ? "Publish correction" : "Return finding to case"}</button>
  </form>;
}

export function Shift(props: CaseView & {operator: string}) {
  const {parcel:p,business,busy,operator}=props;
  const i=p.investigation!;
  const t=i.task, promise=i.promise;
  const end=promise?.deadline ?? t?.due;
  const constraints=[...(i.constraints ?? [])].sort((a,b)=>Date.parse(b.time)-Date.parse(a.time));
  const completed=i.outcomes?.filter(o=>o.state==="fulfilled").length ?? 0;
  const remaining=end ? Math.ceil((Date.parse(end)-Date.parse(p.clock_at))/60000) : 0;
  const change=(operation:string) => business("investigate",{operation,id:t?.id,task_revision:t?.revision});
  const last=i.reports?.at(-1);
  return <section className="case shift">
    <h1>{p.reference} · {p.customer_name}</h1>
    <h2><Headphones size={21}/>{t?.title ?? (i.closed ? "Delivery confirmed" : promise ? "Follow-up in progress" : "Parcel investigation")}</h2>
    <p className="ownership">Owner · {p.owner==="otto"?"Otto":"Dispatch"} {t && <span>{t.claimant ? "Claimed by "+t.claimant : "Available to claim"}</span>}</p>
    {end && <div className={"deadline" + (remaining < 0 ? " late" : "")}>
      <Clock3 size={18}/><strong>{promise ? label(promise) : "Dispatch response by "+stamp(end)}</strong>
      <span>{remaining<0 ? -remaining+" min overdue" : remaining+" min left"}{t?.escalated && " · Escalated"}</span>
    </div>}
    {i.closed && <div className="resolution"><CheckCircle2 size={18}/><strong>{p.delivered_at && stamp(p.delivered_at)} · Delivered</strong>
      <span>{completed} {completed===1?"update":"updates"} on time</span></div>}
    {i.risk && <p role="alert">{i.risk}</p>}
    {!!constraints.length && <dl className="availability">
      {constraints.map(c => {
        const past=c.relation==="until" && Date.parse(c.time)<Date.parse(p.clock_at);
        return <div className="fact" key={c.id}>
          <dt><a href={"#entry-"+c.sequence}>{past?"Earlier":p.customer_name.split(" ")[0]}</a></dt>
          <dd className={past?"past":""}>Available {c.relation} {stamp(c.time)}</dd>
        </div>;
      })}
    </dl>}
    {last && <section className="handover" aria-label="Dispatch handover">
      <div className="byline"><MessageCircle size={16}/><strong>{last.author}</strong> · {stamp(last.at)}</div>
      <strong>{last.depot}{!i.finding && " · historical"}</strong>
      <blockquote>{last.summary}</blockquote>
      {last.review && <small>Check from {stamp(last.review)}</small>}
      {last.start && last.end && <small>Estimate · {stamp(last.start)} – {time(last.end)}</small>}
    </section>}
    <div className="courier-read"><Truck size={17}/><span>Courier scan · {p.scan_status.replaceAll("_"," ")} {p.scan_at && "· "+stamp(p.scan_at)}</span></div>
    {t && <div className="choices">
      {!t.claimant && <button disabled={busy} onClick={()=>change("claim")}>Claim request</button>}
      {t.claimant===operator && <button disabled={busy} onClick={()=>change("release")}>Release request</button>}
      {t.claimant===operator && <button className="secondary" disabled={busy} onClick={()=>change("no_answer")}>No answer yet</button>}
      {!t.escalated && <button className="secondary" disabled={busy} onClick={()=>change("escalate")}>Escalate</button>}
    </div>}
    {t && <p className="chase">{t.escalated ? "Escalated at "+stamp(t.escalated) : "Escalate if unanswered by "+stamp(t.escalate_at)}{t.attempted && " · No answer at "+time(t.attempted)}</p>}
    {t?.claimant===operator && <FindingForm key={t.id} {...props} />}
    {t?.claimant && t.claimant!==operator && <details><summary>Reassign request to me</summary>
      <form className="report" onSubmit={e=>{
        e.preventDefault();
        void business("investigate",{operation:"reassign",id:t.id,task_revision:t.revision,
          private:new FormData(e.currentTarget).get("reason")});
      }}>
        <label>Handover reason<input required name="reason" maxLength={300}/></label>
        <button disabled={busy}>Reassign request</button>
      </form>
    </details>}
    {!!i.outcomes?.length && <details open={i.closed}><summary>Promises and outcomes</summary>
      {i.outcomes.map(o=><p key={o.id}>{label(o)} · {o.state}</p>)}
    </details>}
    {last && !p.delivered_at && <details><summary>Correct the last report</summary><FindingForm correct {...props} /></details>}
    {!i.closed && <details><summary>Manual investigation actions</summary>
      <form className="report" onSubmit={e=>{
        e.preventDefault();
        const data=new FormData(e.currentTarget);
        void business("investigate",{operation:"request",question:data.get("question")});
      }}>
        <select name="question" aria-label="Request type" defaultValue={t?.question}>
          <option value="eta">Updated ETA</option><option value="route">Route and availability</option>
          <option value="arrangement">Arrangement</option><option value="verification">Verify tracking</option>
          <option value="review">Review request</option><option value="transfer">Transfer to Dispatch</option>
        </select>
        <button disabled={busy}>{t?"Amend request":"Open request"}</button>
      </form>
      <form className="report" onSubmit={e=>{
        e.preventDefault();
        const data=new FormData(e.currentTarget);
        void business("investigate",{operation:"manual",channel:promise?.channel ?? i.channel,
          body:data.get("body"),cover:data.has("cover")});
      }}>
        <label>Manual reply from Dispatch<textarea name="body" required maxLength={720} /></label>
        {promise && <label className="verify"><input type="checkbox" name="cover"/>Answer the outstanding promise</label>}
        <button disabled={busy}>Send via {promise?.channel ?? i.channel}</button>
      </form>
    </details>}
  </section>;
}

export function ClockControl({parcel,busy,business}: CaseView) {
  const i=parcel.investigation!;
  const [local,setLocal]=useState("");
  if (parcel.delivered_at) return null;
  const p=i.promise;
  const next=p && !p.checked ? p.review : p?.deadline;
  return <details className="controls">
    <summary><RadioTower size={17}/>Simulation clock</summary>
    <label>London date and time<input type="datetime-local" value={local} onChange={e=>setLocal(e.target.value)} /></label>
    <div className="choices">
      <button disabled={busy || !local} onClick={()=>business("clock",{local})}>Advance time</button>
      <button disabled={busy || !local} onClick={()=>business("clock_delivery",{local})}>Deliver at this time</button>
      {next && Date.parse(next)>Date.parse(parcel.clock_at) && <button disabled={busy}
        onClick={()=>business("clock",{local:new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/London",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit"}).format(new Date(next)).replace(" ","T")})}>
        Advance to {stamp(next)}</button>}
    </div>
  </details>;
}
