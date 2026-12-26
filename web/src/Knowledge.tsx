import { useState, type FormEvent } from "react";
import { BookOpen, Clock3, Moon } from "lucide-react";
import { type Answer, type Book, type BookView, type CaseView, type Fact, type GivenFact, type Quote, type ReviewRun, londonInput, stamp } from "./demo";

const DAY = 86400000;
const fields = (event: FormEvent<HTMLFormElement>) => {
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
};
/** A week unless somebody chooses otherwise. Confirming takes one press, and a wrong fact misleads every day it stays. */
const checkDate = (now: string) => londonInput(new Date(Date.parse(now) + 7 * DAY).toISOString());
const overdue = (f: { check_at: string | null }, now: string) => !!f.check_at && Date.parse(f.check_at) <= Date.parse(now);

export function DepotChoice({ depots, value, label = "Depot handling this parcel" }:
  { depots: string[]; value?: string | null; label?: string }) {
  return <label>{label}<select name="at_depot" defaultValue={value ?? ""}>
    <option value="">Not known</option>
    {depots.map(d => <option key={d}>{d}</option>)}
  </select></label>;
}

/** The words, and who said them. The same for a new fact and for changing one. */
function Words({ fact, source }: { fact?: string; source?: string }) {
  return <>
    <label>What is true<textarea name="fact" required maxLength={300} rows={3} defaultValue={fact} /></label>
    <p className="hint">Say how the depot works and what that doesn’t affect. Leave out customers, parcels and
      what Otto should do.</p>
    <label>Who said so<input name="source" required maxLength={60} defaultValue={source}
      placeholder="e.g. Bromley depot" /></label>
  </>;
}

/** Turn what a colleague has just found out into something that helps the next customer. */
export function FactFromAnswer({ parcel, book, decide, busy, answer }: CaseView & { answer: Answer }) {
  const [saved, setSaved] = useState(false);
  if (!book || !decide) return null;
  if (saved) return <p role="status">Saved as a draft. Otto can’t use it until it’s approved under Knowledge.</p>;
  return <details><summary>Save something about the depot</summary>
    <form className="report" onSubmit={async event => {
      const { at_depot, ...words } = fields(event);
      if (await decide("write", { ...words, depot: at_depot, reference: parcel.reference, answer: answer.id })) setSaved(true);
    }}>
      <p className="hint">For anything in this answer that would be true for other customers too.</p>
      <label>Depot<select name="at_depot" required defaultValue={parcel.support?.knowledge?.depot ?? ""}>
        <option value="" disabled>Choose a depot</option>
        {book.depots.map(d => <option key={d}>{d}</option>)}
      </select></label>
      <Words source={answer.depot} />
      <button disabled={busy}>Save as a draft</button>
    </form>
  </details>;
}

export function Told({ f }: { f: GivenFact }) {
  return <li>{f.fact}<small>{f.source} · last confirmed {stamp(f.confirmed)}
    {f.disputed && <> · an answer on {stamp(f.disputed)} disagrees, and he’s told so</>}</small></li>;
}

/** Beside a request, so that a dispatcher who knows better notices. */
export function Given({ parcel, open }: Pick<CaseView, "parcel"> & { open?: () => void }) {
  const k = parcel.support?.knowledge;
  if (!k?.facts.length) return null;
  return <section className="given" aria-label="What Otto knows about the depot">
    <strong><BookOpen size={16} />What Otto is told about {k.depot}</strong>
    <ul>{k.facts.map(f => <Told key={f.number} f={f} />)}</ul>
    {open && <button className="link" onClick={open}>Not right any more?</button>}
  </section>;
}

function Said({ q, go, label }: { q: Quote; go: (reference: string) => void; label?: string }) {
  return <blockquote>
    {label && <strong>{label}</strong>}
    {q.summary ? <>{q.summary}<small>{q.author} · {stamp(q.at!)}</small></> : "This answer is no longer on record."}
    {q.summary && q.corrected && <span className="flag">This answer has since been corrected</span>}
    <button className="link" onClick={() => go(q.reference)}>Open {q.reference}</button>
  </blockquote>;
}

type Row = BookView & { f: Fact; now: string; go: (reference: string) => void };

function History({ f }: { f: Fact }) {
  return <small>
    Written by {f.written_by} · {stamp(f.written)}
    {f.approved && <> · Approved by {f.approved_by} · {stamp(f.approved)}</>}
    {f.ended && <> · {f.state[0].toUpperCase() + f.state.slice(1)} by {f.ended_by} · {stamp(f.ended)}</>}
  </small>;
}

function FactCard({ f, now, go, busy, decide, book }: Row) {
  const replaces = book.facts.find(o => o.number === f.replaces && o.state === "approved");
  const late = f.state === "approved" && overdue(f, now);
  const older = book.facts.find(o => o.number === (f.disagrees_with[0] ?? f.turned_down[0]));
  const press = (operation: string, more: object = {}) => void decide(operation, { number: f.number, ...more });
  return <article className={"fact-card " + f.state + (late ? " late" : "")} aria-label={"Fact " + f.number}>
    <div className="byline"><strong>{f.depot} · Fact {f.number}</strong>
      {late ? <span className="flag">Due a check. Otto isn’t using it</span> : f.state === "draft" ? <span className="flag">Draft</span> : null}
      {!!f.disagrees_with.length && f.state === "draft" && <span className="flag warn">Contradicts fact {f.disagrees_with[0]}</span>}
      {!!f.against.length && f.state === "approved" && <span className="flag warn">An answer disagrees</span>}
    </div>
    <p className="words">{f.fact}</p>
    {f.state === "draft" && f.question && <p className="question"><strong>Find out before you approve it</strong>{f.question}</p>}
    <p className="from">{f.source} · first said {stamp(f.first_seen)}, last confirmed {stamp(f.confirmed)}
      {f.check_at && <> · check again {stamp(f.check_at)}</>}</p>
    {replaces && <p className="from">Would replace: “{replaces.fact}”</p>}
    {f.state === "draft" && older && !replaces && <p className="from">
      {f.turned_down.length ? <>{older.state === "withdrawn" ? "Withdrawn" : "Rejected"} before by {older.ended_by} · {stamp(older.ended!)}. It has been said again since: </>
        : "Disagrees with: "}“{older.fact}”</p>}
    {f.sources.map((q, i) => <Said key={i} {...{ q, go }} />)}
    {f.also.map((q, i) => <Said key={i} {...{ q, go }} label="Said again" />)}
    {f.state === "approved" && f.against.map((q, i) => <Said key={i} {...{ q, go }}
      label={q.draft ? `Disagrees. See fact ${q.draft}, waiting for a decision` : "Disagrees, without saying what is true now"} />)}
    {f.state === "approved" && !!f.against.length && <p className="from">
      Otto goes on being given this until you decide.{f.disputed && " He’s told that an answer disagrees, not what it said."}</p>}
    {f.state === "draft" && <form className="choices" onSubmit={event => press("approve", fields(event))}>
      <label>Check it again on · London<input type="datetime-local" name="check_at" required defaultValue={checkDate(now)} /></label>
      <button disabled={busy}>Approve</button>
      <button type="button" className="secondary" disabled={busy} onClick={() => press("reject")}>Reject</button>
    </form>}
    {f.state === "approved" && <form className="choices" onSubmit={event => press("confirm", fields(event))}>
      <label>Check it again on · London<input type="datetime-local" name="check_at" required defaultValue={checkDate(now)} /></label>
      <button disabled={busy}>Still true</button>
      <button type="button" className="secondary" disabled={busy} onClick={() => press("withdraw")}>Withdraw</button>
    </form>}
    {(f.state === "draft" || f.state === "approved") && <details><summary>Change the words</summary>
      <form className="report" onSubmit={async event => {
        const form = event.currentTarget;
        if (await decide("edit", { number: f.number, ...fields(event) })) form.closest("details")!.open = false;
      }}>
        <Words fact={f.fact} source={f.source} />
        {f.state === "approved" && <p className="hint">Otto keeps the old words until the new ones are approved.</p>}
        {f.state === "draft" && f.question && <p className="hint">Write in what you found out. The question goes.</p>}
        <button disabled={busy}>Save as a draft</button>
      </form>
    </details>}
    <History f={f} />
    {!!f.given_to.length && <p className="from">Otto had this on {f.given_to.map((ref, i) => <span key={ref}>
      {i > 0 && ", "}<button className="link" onClick={() => go(ref)}>{ref}</button></span>)}</p>}
  </article>;
}

const count = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const failure = (error: string | null) => error === "BudgetExhausted" ? "today’s spending limit was reached"
  : error === "Interrupted" ? "it was interrupted" : `it didn’t get a usable answer (${error})`;

function outcome(r: ReviewRun) {
  if (r.state === "running") return "Reading the answers…";
  if (r.state === "waiting") return r.error ? `Trying again soon, because ${failure(r.error)}.` : "Waiting for Otto’s worker.";
  if (r.state === "failed") return `Failed, because ${failure(r.error)}. The next review reads the same answers.`;
  if (!r.answers) return "Nothing new to read.";
  const n = (kind: string) => r.found.filter(f => f.kind === kind).length;
  const parts = [n("new") && count(n("new"), "new draft"), n("contradicts") && count(n("contradicts"), "contradiction"),
    n("supports") && `${n("supports")} already on record`, n("again") && `${n("again")} said again after being turned down`].filter(Boolean);
  return `Read ${count(r.answers, "answer")}. ${parts.length ? parts.join(", ") + "." : "Nothing about how a depot works."}`;
}

function Nights({ book, busy, go, reviewNow }: Pick<BookView, "book" | "busy"> & { go: (reference: string) => void; reviewNow?: () => void }) {
  const { runs, unread, no_depot, next } = book.review;
  const under = runs.some(r => r.state === "running" || r.state === "waiting");
  const line = (r: ReviewRun) => <li key={r.id} className={r.state}>
    <strong>{r.night ? stamp(r.night) : stamp(r.clock_at) + " · asked for by " + r.asked_by}</strong>
    <span>{outcome(r)}</span>
    {r.left_out.map((l, i) => <span key={i}>Left out: {l.why} {[...new Set(l.from.map(a => a.reference))].map(ref =>
      <button className="link" key={ref} onClick={() => go(ref)}>Open {ref}</button>)}</span>)}
    {r.cost_usd > 0 && <small>${r.cost_usd.toFixed(4)} · {Math.round(r.seconds)} s · {r.model}</small>}
  </li>;
  return <section className="notes nights" aria-label="Overnight review">
    <h2><Moon size={20} />Overnight review</h2>
    <p>Reads the answers Dispatch gave and drafts what they show about a depot. It can’t approve or withdraw anything.
      {next && <> Next one {stamp(next)}.</>}</p>
    <p className="from">{unread ? count(unread, "answer") + " to read." : "No answers waiting to be read."}
      {!!no_depot && ` ${count(no_depot, "more has", "more have")} no depot, so can’t be read until someone chooses one on the case.`}</p>
    {reviewNow && <button disabled={busy || under} onClick={reviewNow}>Run tonight’s review now</button>}
    {!!runs.length && <ul>{runs.slice(0, 1).map(line)}</ul>}
    {runs.length > 1 && <details><summary>Earlier reviews ({runs.length - 1})</summary><ul>{runs.slice(1).map(line)}</ul></details>}
  </section>;
}

export function Knowledge({ book, busy, decide, now, go, reviewNow }:
  BookView & { now: string; go: (reference: string) => void; reviewNow?: () => void }) {
  const rows = (test: (f: Fact) => boolean) => book.facts.filter(test).toReversed();
  const groups: [string, string, Fact[]][] = [
    ["Waiting for a decision", "Otto can’t see these. Approve only what’s true for every customer at the depot.",
      rows(f => f.state === "draft" || (f.state === "approved" && overdue(f, now)))],
    ["In use", "Otto is given these on every parcel the depot handles.", rows(f => f.state === "approved" && !overdue(f, now))],
  ];
  const past = rows(f => ["rejected", "withdrawn", "replaced"].includes(f.state));
  const card = (f: Fact) => <FactCard key={f.number} {...{ f, book, busy, decide, now, go }} />;
  return <div className="knowledge">
    <section className="notes">
      <h1><BookOpen size={24} />Knowledge</h1>
      <p>How our depots work. Nothing here reaches Otto until someone approves it, and it stops as soon as it’s withdrawn.</p>
      <details><summary>Write a fact</summary>
        <form className="report" onSubmit={async event => {
          const form = event.currentTarget;
          if (await decide("write", fields(event))) { form.reset(); form.closest("details")!.open = false; }
        }}>
          <label>Depot<select name="depot" required defaultValue=""><option value="" disabled>Choose a depot</option>
            {book.depots.map(d => <option key={d}>{d}</option>)}</select></label>
          <Words />
          <button disabled={busy}>Save as a draft</button>
        </form>
      </details>
    </section>
    <Nights {...{ book, busy, go, reviewNow }} />
    {groups.map(([title, about, facts]) => <section className="notes" key={title} aria-label={title}>
      <h2>{title} <small>{facts.length}</small></h2><p>{about}</p>
      {facts.map(card)}
    </section>)}
    {!!past.length && <details className="notes"><summary><Clock3 size={18} />No longer in use ({past.length})</summary>{past.map(card)}</details>}
  </div>;
}

export const waiting = (book: Book | undefined, now: string) =>
  book?.facts.filter(f => f.state === "draft"
    || (f.state === "approved" && (overdue(f, now) || f.against.some(q => !q.draft)))).length ?? 0;
