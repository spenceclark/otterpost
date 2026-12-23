import { useState } from "react";
import { Check, Flag, LockKeyhole, PackageSearch, ThumbsUp } from "lucide-react";
import { type CaseView, type Entry, type Rating, stamp } from "./demo";

type Actions = Pick<CaseView, "business" | "busy">;

// The server identifies the original decision by its case-local sequence.
// A trace is optional, and the browser never supplies the feedback destination.
export function DecisionFeedback({ entry, business, busy }: Actions & { entry: Entry }) {
  const [open, setOpen] = useState(false);
  const [rating, setRating] = useState<Rating>();
  const [comment, setComment] = useState("");
  if (entry.rating) return <>
    <span className="rating">
      <LockKeyhole size={13} /> Rated {entry.rating === "helpful" ? "helpful" : "needs review"}
    </span>
    {entry.replay && <a
      href={`data:application/json;charset=utf-8,${encodeURIComponent(JSON.stringify(entry.replay))}`}
      download={`otto-${entry.replay.decision}.json`}
      title="Selects a synthetic test. Excludes customer details and comments."
    >Download synthetic replay</a>}
  </>;
  if (!entry.can_rate) return null;
  return <div className="feedback">
    <button className="rate" aria-expanded={open} onClick={() => setOpen(!open)}>
      <Flag size={14} /> {open ? "Hide feedback" : "Rate decision"}
    </button>
    {open && <fieldset disabled={busy}>
      <legend>How did Otto do?</legend>
      <div>
        <button aria-pressed={rating === "helpful"} onClick={() => setRating("helpful")}>
          <ThumbsUp size={14} /> Helpful
        </button>
        <button aria-pressed={rating === "needs_review"} onClick={() => setRating("needs_review")}>
          <Flag size={14} /> Needs review
        </button>
      </div>
      <label>Private comment (optional)
        <textarea rows={2} maxLength={2000} value={comment} onChange={event => setComment(event.target.value)} />
      </label>
      <p>Only Dispatch sees your comment. Ratings are final.</p>
      <button disabled={!rating} onClick={() => business("feedback", {
        decision_sequence: entry.sequence, rating, body: comment.trim() || undefined,
      })}>Save feedback</button>
    </fieldset>}
  </div>;
}

export function CustomerReply({ business }: Pick<CaseView, "business">) {
  const [body, setBody] = useState("");
  return <>
    <label>Customer reply<textarea value={body} maxLength={2000} rows={2} onChange={e => setBody(e.target.value)} /></label>
    <button disabled={!body.trim()} onClick={async () => {
      if (await business("reply", { body: body.trim() })) setBody("");
    }}>Send as Dispatch</button>
  </>;
}

// Reopening preserves the delivery scan. The private reason and the message
// to the customer have separate drafts, so one can never prefill the other.
export function Dispute({ parcel, business, busy }: CaseView) {
  const [reason, setReason] = useState("");
  const open = parcel.dispute_open;
  return <section className="notes work dispute" aria-label="Delivery dispute">
    <h2><PackageSearch size={21} />{open ? "Delivery under review" :
      parcel.dispute_resolved_at ? "Delivery review closed" : "Delivery recorded"}</h2>
    {open ? <>
      <p>Check the courier’s proof with the customer. Dispatch owns this review. Otto will stay paused on this case.</p>
      <fieldset disabled={busy}><CustomerReply business={business} /></fieldset>
    </> : parcel.dispute_resolved_at &&
      <p>Dispatch closed the review on {stamp(parcel.dispute_resolved_at)} London.</p>}
    <details>
      <summary>{open ? "Resolve dispute" : "Reopen disputed delivery"}</summary>
      <fieldset disabled={busy}>
        <label>{open ? "Private resolution" : "Private reason for reopening"}
          <textarea rows={3} maxLength={2000} required value={reason} onChange={e => setReason(e.target.value)} />
        </label>
        <p className="hint">Only Dispatch sees this note. {open
          ? "Closing the review ends the conversation. Send any customer update first."
          : "Opening the review lets the customer message Dispatch again."}</p>
        <button disabled={!reason.trim()} onClick={() => business(open ? "resolve_dispute" : "reopen_dispute", { body: reason.trim() })}>
          {open ? <Check size={16} /> : <PackageSearch size={16} />}
          {open ? "Close review" : "Open review"}
        </button>
      </fieldset>
    </details>
  </section>;
}
