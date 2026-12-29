import { useEffect, useState, type FormEvent } from "react";
import { Bot, CheckCircle2, Clock3, Headphones, MessageCircle, RadioTower, Truck } from "lucide-react";
import { DepotChoice, FactFromAnswer, Given, Told } from "./Knowledge";
import { londonInput, readTurns, stamp, time, type Answer, type CaseView, type FollowUp, type Support, type Turn } from "./demo";

const byText = (f: FollowUp) => f.channel === "sms";

/** The saved terms, in the same words for the customer and for Dispatch. */
export function terms(f: FollowUp) {
  return (byText(f) ? "Text" : "Update here") + " by " + stamp(f.contact_by) +
    (f.only_if_undelivered ? " · only if it hasn’t arrived" : "");
}

export function Offer({ parcel, busy, business }: CaseView) {
  const offer = parcel.support?.offer;
  if (!offer) return null;
  const answer = (operation: string) => business("case", { operation, id: offer.id });
  return <div className="offer">
    <p><strong>{offer.about}</strong><br />{terms(offer)}</p>
    <div className="choices">
      <button disabled={busy} onClick={() => answer("accept")}>Yes please</button>
      <button disabled={busy} className="secondary" onClick={() => answer("decline")}>No thanks</button>
    </div>
  </div>;
}

function Promise({ f, busy, business }: Pick<CaseView, "busy" | "business"> & { f: FollowUp }) {
  const [check, setCheck] = useState("");
  return <section className="promise" aria-live="polite" aria-label="Follow-up">
    <h2><Clock3 size={19} />{f.about}</h2>
    <p>{f.blocked ? "Texts are off, so we’ll update you on this page instead." : terms(f)}</p>
    {!f.stage && <p>Otto will check at {stamp(f.check_at)}.</p>}
    <button className="secondary" disabled={busy} onClick={() => business("case", { operation: "cancel", id: f.id })}>
      Cancel follow-up</button>
    {!f.stage && !f.blocked && <details><summary>Change the time</summary>
      <label>Check at · London<input type="datetime-local" value={check || londonInput(f.check_at)}
        onChange={e => setCheck(e.target.value)} /></label>
      <button disabled={busy || !check} onClick={() => business("case", { operation: "edit", id: f.id, check_at: check })}>
        Move follow-up</button>
    </details>}
  </section>;
}

export function FollowUps({ parcel, busy, business }: CaseView) {
  const s = parcel.support!;
  return <>
    {s.follow_ups.map(f => <Promise key={f.id} f={f} busy={busy} business={business} />)}
    {s.asked && <p className="asked" role="status"><Headphones size={16} />{s.asked}</p>}
    {s.answer && <section className="notes depot">
      <small>From Dispatch · {stamp(s.answer.at)}</small>
      <h2>{s.answer.depot}</h2>
      <p>{s.answer.summary}</p>
      {s.answer.start && s.answer.end && <p>Estimate · {stamp(s.answer.start)} to {stamp(s.answer.end)}</p>}
    </section>}
  </>;
}

/** What Otto knows about this customer on every parcel. The customer deletes, Dispatch withdraws. */
export function KnownAbout({ parcel, busy, business, staff }: CaseView & { staff?: boolean }) {
  const known = parcel.support?.known;
  if (!known?.length) return null;
  return <section className="notes known" aria-label={staff ? "Known about this customer" : "What Otto knows about you"}>
    <h2>{staff ? "Known about this customer" : "What Otto knows about you"}</h2>
    <p>{staff ? "Otto sees this on all their parcels, and so does the customer." :
      "He uses this on all your parcels. Delete anything you don’t want him to know."}</p>
    <ul>{known.map(k => <li key={k.id}>
      <div><span>{k.note}</span><small>{k.parcel} · {stamp(k.at)}</small></div>
      <button className="secondary" disabled={busy} aria-label={(staff ? "Withdraw: " : "Delete: ") + k.note}
        onClick={() => business("case", { operation: "forget", id: k.id })}>{staff ? "Withdraw" : "Delete"}</button>
    </li>)}</ul>
  </section>;
}

const fields = (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
};

function AnswerForm({ parcel, business, busy, book, correct }: CaseView & { correct?: Answer }) {
  const r = parcel.support!.request;
  const [version, setVersion] = useState(r?.revision);
  if (!correct && version !== r?.revision) return <div role="alert">
    The request changed. Check the latest details before answering.
    <button onClick={() => setVersion(r?.revision)}>Review updated request</button>
  </div>;
  return <form className="report" onSubmit={async event => {
    const form = event.currentTarget;
    const data = fields(event);
    if (await business("case", { operation: correct ? "correct" : "complete", id: (correct ?? r)?.id,
      request_revision: version, ...data, verified: true })) form.reset();
  }}>
    <label>Source<input required name="depot" placeholder="Who told you, e.g. Bromley depot"
      defaultValue={correct?.depot} maxLength={60} /></label>
    <label>Answer for Otto and the customer<textarea name="summary" rows={3} required maxLength={600}
      defaultValue={correct?.summary} placeholder="What did they say? Keep what they expect apart from what they know." /></label>
    {book && <DepotChoice depots={book.depots} value={parcel.support!.knowledge?.depot} />}
    {book && <label className="verify"><input type="checkbox" name="just_this_case" defaultChecked={correct?.just_this_case} />
      Just this case. Leave it out of the overnight review</label>}
    <details>
      <summary>Add times</summary>
      <label>They’ll know more at<input type="datetime-local" name="review" /></label>
      <label>Delivery window from<input type="datetime-local" name="start" /></label>
      <label>Delivery window to<input type="datetime-local" name="end" /></label>
    </details>
    <label>Private call notes<textarea name="private" rows={2} maxLength={1600} /></label>
    <label className="verify"><input type="checkbox" required />Confirmed with the source and safe to share</label>
    <button disabled={busy}>{correct ? "Publish correction" : "Send answer"}</button>
  </form>;
}

function RequestPanel(props: CaseView & { operator: string; openKnowledge?: () => void }) {
  const { parcel: p, business, busy, operator } = props;
  const r = p.support!.request!;
  const left = Math.ceil((Date.parse(r.due) - Date.parse(p.clock_at)) / 60000);
  const early = !!r.answer_from && Date.parse(r.answer_from) > Date.parse(p.clock_at);
  const mine = r.claimant === operator;
  const change = (operation: string, more = {}) =>
    business("case", { operation, id: r.id, request_revision: r.revision, ...more });
  return <section className="request" aria-label="Request">
    <div className={"deadline" + (left < 0 ? " late" : "")}>
      <Clock3 size={18} /><strong>Answer by {stamp(r.due)}</strong>
      <span>{early ? "Can’t be known before " + stamp(r.answer_from!) : left < 0 ? -left + " min overdue" : left + " min left"}{r.escalated && " · Escalated"}</span>
    </div>
    <ol className="entries">
      {r.entries.map((e, i) => <li key={i}><small>{e.by} · {stamp(e.at)}</small><p>{e.body}</p></li>)}
    </ol>
    {r.check_wait ? <section className="given wait" aria-label="Does it have to wait?">
      <strong><Clock3 size={16} />Otto is waiting until {stamp(r.answer_from!)} for this</strong>
      <p>When he chose that time, he had been told this. Is it still right, and does this have to wait?</p>
      <ul>{r.hold!.told.map(f => <Told key={f.number} f={f} />)}</ul>
      <div className="choices">
        <button disabled={busy} onClick={() => change("wait")}>Yes, it has to wait</button>
        <button className="secondary" disabled={busy} onClick={() => change("answer_now")}>No, we can look now</button>
      </div>
      {props.openKnowledge && <button className="link" onClick={props.openKnowledge}>Not right any more?</button>}
    </section> : <>
      {r.hold?.by && early && <p className="from">{r.hold.by} agreed that it waits · {stamp(r.hold.at!)}</p>}
      <Given parcel={p} open={props.openKnowledge} />
    </>}
    <div className="choices">
      {!r.claimant && <button disabled={busy} onClick={() => change("claim")}>Claim request</button>}
      {mine && <button disabled={busy} onClick={() => change("release")}>Release request</button>}
      {mine && <button className="secondary" disabled={busy} onClick={() => change("no_answer")}>No answer yet</button>}
      {!r.escalated && <button className="secondary" disabled={busy} onClick={() => change("escalate")}>Escalate</button>}
    </div>
    <p className="chase">{r.escalated ? "Escalated at " + stamp(r.escalated) : "Escalates at " + stamp(r.escalate_at)}
      {r.attempted && " · No answer at " + time(r.attempted)}</p>
    {mine && <AnswerForm key={r.id} {...props} />}
    {r.claimant && !mine && <details><summary>Take over this request</summary>
      <form className="report" onSubmit={e => void change("reassign", fields(e))}>
        <label>Reason<input required name="reason" maxLength={300} /></label>
        <button disabled={busy}>Take over request</button>
      </form>
    </details>}
  </section>;
}

const outcomes: Record<string, string> = {
  kept: "Kept", late: "Kept late", missed: "Missed", cancelled: "Cancelled", changed: "Changed",
  "not needed": "Not needed", "standby sent": "Standby message sent",
  "awaiting receipt": "Texted, no delivery receipt yet",
};

function DeskMessage({ parcel: p, business, busy }: CaseView) {
  const s = p.support!;
  return <form className="report" onSubmit={async event => {
    const form = event.currentTarget;
    const keeps = new FormData(form).getAll("keeps").map(Number);
    const { body, channel } = fields(event);
    if (await business("case", { operation: "message", channel, body, keeps })) form.reset();
  }}>
    <label>Message to the customer<textarea name="body" required maxLength={1200} rows={3} /></label>
    <select name="channel" aria-label="Send by" defaultValue={s.texts ? s.channel : "web"}>
      <option value="web">Website</option>
      {s.texts && <option value="sms">Text</option>}
    </select>
    {s.follow_ups.map(f => <label className="verify" key={f.id}>
      <input type="checkbox" name="keeps" value={f.id} />Keeps “{f.about}”</label>)}
    <button disabled={busy}>Send as Dispatch</button>
  </form>;
}

export function Shift(props: CaseView & { operator: string; openKnowledge?: () => void }) {
  const { parcel: p, business, busy } = props;
  const s = p.support!;
  const r = s.request;
  const last = s.answers?.filter(a => a.state === "active").at(-1);
  return <section className="case shift">
    <h1>{p.reference} · {p.customer_name}</h1>
    <h2>{p.delivered_at && !r ? <CheckCircle2 size={21} /> : <Headphones size={21} />}
      {r?.title ?? (p.delivered_at ? "Delivered" : s.follow_ups.length ? "Follow-up promised" : "Nothing needed from Dispatch")}</h2>
    <p className="ownership">Owner · {p.owner === "otto" ? "Otto" : "Dispatch"}
      {r && <span>{r.claimant ? "Claimed by " + r.claimant : "Available to claim"}</span>}</p>
    {s.risk && <p role="alert">{s.risk}</p>}
    {r && <RequestPanel key={r.id} {...props} />}
    {s.follow_ups.map(f => <div className="deadline" key={f.id}>
      <Clock3 size={18} /><strong>{f.about}</strong><span>{terms(f)}{f.blocked && " · texts stopped"}</span>
    </div>)}
    {!!s.notes?.length && <dl className="remembered" aria-label="What Otto remembers">
      {s.notes.map(n => <div className="fact" key={n.id}>
        <dt><a href={"#entry-" + n.sequence}>{stamp(n.at)}</a></dt><dd>{n.note}</dd>
      </div>)}
    </dl>}
    {last && <section className="handover" aria-label="Latest answer">
      <div className="byline"><MessageCircle size={16} /><strong>{last.author}</strong> · {stamp(last.at)}</div>
      <strong>{last.depot}</strong>
      <blockquote>{last.summary}</blockquote>
      {last.private && <small>Private · {last.private}</small>}
      {last.just_this_case && <small>Just this case, so the overnight review leaves it out</small>}
      {last.review && <small>More expected {stamp(last.review)}</small>}
      {last.start && last.end && <small>Window · {stamp(last.start)} – {time(last.end)}</small>}
    </section>}
    <div className="courier-read"><Truck size={17} /><span>Courier scan · {p.scan_status.replaceAll("_", " ")}
      {p.scan_at && " · " + stamp(p.scan_at)}</span></div>
    {props.book && <form className="depot-choice" key={s.knowledge?.depot ?? ""} onChange={event =>
      void business("case", { operation: "depot", at_depot: new FormData(event.currentTarget).get("at_depot") })}>
      <fieldset disabled={busy}><DepotChoice depots={props.book.depots} value={s.knowledge?.depot} label="Handled by" /></fieldset>
    </form>}
    {last && <FactFromAnswer key={"fact " + last.id} {...props} answer={last} />}
    {!!s.history?.length && <details><summary>Past follow-ups</summary>
      {s.history.map(f => <p key={f.id}>{f.about} · {terms(f)} · {outcomes[f.state] ?? f.state}</p>)}
    </details>}
    {last && <details><summary>Correct the last answer</summary>
      <AnswerForm key={last.id} correct={last} {...props} /></details>}
    <details open={p.owner === "operator"}><summary>Message the customer</summary><DeskMessage {...props} /></details>
    {!r && <details><summary>Open a request</summary>
      <form className="report" onSubmit={e => void business("case", { operation: "request", ...fields(e) })}>
        <label>Title<input name="title" required maxLength={90} /></label>
        <label>What needs doing<textarea name="details" required maxLength={900} rows={2} /></label>
        <button disabled={busy}>Open request</button>
      </form>
    </details>}
  </section>;
}

/** Every turn, step by step, including the ones that failed. Dispatch only. */
export function Turns({ reference, revision }: { reference: string; revision: number }) {
  const [open, setOpen] = useState(false);
  const [turns, setTurns] = useState<Turn[]>();
  useEffect(() => {
    if (!open) return;
    let current = true;
    readTurns(reference).then(rows => { if (current) setTurns(rows); }).catch(() => { if (current) setTurns([]); });
    return () => { current = false; };
  }, [open, reference, revision]);
  return <details className="notes turns" onToggle={e => setOpen(e.currentTarget.open)}>
    <summary><Bot size={19} />What Otto did</summary>
    {turns && !turns.length && <p>No turns yet.</p>}
    {turns?.map(t => <article key={t.id}>
      <div className="byline"><strong>{stamp(t.clock_at)}</strong>
        {t.outcome === "superseded" ? "Restarted, because something new happened" : t.outcome === "failed" ? "Failed" : ""}
        <span>{t.trace.model_calls} model {t.trace.model_calls === 1 ? "call" : "calls"} · {t.trace.seconds} s</span></div>
      <p>{t.trace.woken_by.join(" ")}</p>
      {t.facts?.map(f => <p className="from" key={f.number}>Told about the depot · fact {f.number} · {f.fact}
        {t.trace.knowledge?.disputed?.includes(f.number) && " · told that an answer disagrees"}</p>)}
      {!!t.trace.knowledge?.left_out?.length && <p className="from">Over the limit, so not told: fact {t.trace.knowledge.left_out.join(", ")}</p>}
      {t.trace.knowledge?.unavailable && <p className="from">Facts about the depot couldn’t be read, so he worked without them.</p>}
      <ol>{t.trace.steps.map((step, i) => <li key={i} className={step.result.refused ? "refused" : ""}>
        <strong>{step.tool.replaceAll("_", " ")}</strong>
        <code>{JSON.stringify(step.args)}</code>
        <code>{JSON.stringify(step.result)}</code>
      </li>)}</ol>
    </article>)}
  </details>;
}

export function nextMoment(s: Support, now: string) {
  const times = [...s.follow_ups.flatMap(f => [f.check_at, f.contact_by]), ...(s.reminders ?? []).map(r => r.at),
    ...(s.request ? [s.request.due] : [])];
  return times.filter(t => Date.parse(t) > Date.parse(now)).sort((a, b) => Date.parse(a) - Date.parse(b))[0];
}

export function ClockControl({ parcel, busy, business }: CaseView) {
  const [local, setLocal] = useState("");
  const next = nextMoment(parcel.support!, parcel.clock_at);
  return <details className="controls">
    <summary><RadioTower size={17} />Simulation clock</summary>
    <label>London date and time<input type="datetime-local" value={local} onChange={e => setLocal(e.target.value)} /></label>
    <div className="choices">
      <button disabled={busy || !local} onClick={() => business("clock", { local })}>Advance time</button>
      {!parcel.delivered_at && <button disabled={busy || !local}
        onClick={() => business("clock_delivery", { local })}>Deliver at this time</button>}
      {next && <button disabled={busy} onClick={() => business("clock", { local: londonInput(next) })}>
        Advance to {stamp(next)}</button>}
    </div>
  </details>;
}
