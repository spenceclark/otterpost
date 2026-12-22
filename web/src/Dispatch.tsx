import { ChevronRight, Clock3, History, Inbox, LockKeyhole, Package, Truck } from "lucide-react";
import { Composer } from "./Composer";
import { type CaseView, type Parcel, delivery, time } from "./demo";

function Controls({ parcel, act, busy }: CaseView) {
  if (!parcel.due_at) return null;
  const due = Date.parse(parcel.due_at);
  const now = Date.parse(parcel.clock_at);
  const before = (minutes: number) => time(new Date(due - minutes * 60000).toISOString());
  return <details className="controls" open>
    <summary><Clock3 size={18} />Demo clock</summary>
    <p>Time changes apply to all parcels.</p>
    <div>
      <button disabled={busy || now >= due - 600000} onClick={() => act("before_restart")}>
        Advance to {before(10)}
      </button>
      <button disabled={busy || now >= due - 60000} onClick={() => act("deliver")}>
        Deliver at {before(1)}
      </button>
      <button disabled={busy || now >= due} onClick={() => act("advance")}>
        Advance to check
      </button>
    </div>
  </details>;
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
            <time dateTime={entry.occurred_at}>{time(entry.occurred_at)}</time>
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

type Props = CaseView & { references: string[]; select: (reference: string) => void };

export function Dispatch({ references, select, ...props }: Props) {
  const { parcel, submit, busy } = props;
  return <div className="dispatch">
    <aside className="queue">
      <h2><Inbox size={20} />Cases</h2>
      <div>
        {references.map(ref => <button key={ref} aria-pressed={ref === parcel.reference}
          onClick={() => select(ref)}>
          <Package size={17} />{ref}<ChevronRight size={16} />
        </button>)}
      </div>
    </aside>
    <div className="investigation">
      <section className="case">
        <h1>{parcel.reference} · {parcel.customer_name}</h1>
        <p><Truck size={18} />{delivery(parcel)}</p>
        <dl>
          <dt>Owner</dt><dd>{parcel.owner === "operator" ? "Dispatch" : "Otto"}</dd>
          <dt>Follow-up</dt>
          <dd>{parcel.due_at ? "Delay text at " + time(parcel.due_at) + " · " + parcel.status :
            "No delay text requested"}</dd>
          {parcel.pending_messages !== undefined && <>
            <dt>Inbox</dt><dd aria-live="polite">{parcel.pending_messages} queued</dd>
          </>}
        </dl>
      </section>
      <Composer privateNote busy={busy} submit={submit} />
      <Controls {...props} />
    </div>
    <Activity parcel={parcel} />
  </div>;
}
