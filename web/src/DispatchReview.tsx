import { useState } from "react";
import { Check, PackageSearch } from "lucide-react";
import { type CaseView, stamp } from "./demo";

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
      {!parcel.support && <fieldset disabled={busy}><CustomerReply business={business} /></fieldset>}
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
