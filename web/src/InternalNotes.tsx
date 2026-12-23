import { useState } from "react";
import type { CaseView, OperationalNote } from "./demo";

export function InternalNotes({ parcel, busy, submit }: CaseView) {
  const [draft, setDraft] = useState("");
  const [verified, setVerified] = useState(false);
  const [scope, setScope] = useState<OperationalNote["scope"]>("case");
  const [previous, setPrevious] = useState<OperationalNote>();
  const [request, setRequest] = useState<string>();
  const current = parcel.notes?.filter(n => n.visibility === "internal" && n.current) ?? [];
  const subject = { case: parcel.case_id, delivery: parcel.delivery_id, customer: parcel.customer_id }[scope];
  function edit(note?: OperationalNote) {
    setPrevious(note);
    setDraft(note?.body ?? "");
    setScope(note?.scope ?? "case");
    setVerified(false);
    setRequest(undefined);
  }
  return <section className="notes work" aria-label="Internal notes">
    <h2>Shared internally</h2>
    <p>Dispatch and assigned services can read these notes. Otto uses verified instructions only.</p>
    {current.map(note => <article key={note.id}>
      <strong>{note.author_name} · {note.scope} · {note.verified ? "Verified" : "Reported"}</strong>
      <p>{note.body}</p>
      <button className="link" disabled={busy} onClick={() => edit(note)}>Correct note</button>
    </article>)}
    <form onChange={() => setRequest(undefined)} onSubmit={async event => {
      event.preventDefault();
      if (!draft.trim() || !subject || busy) return;
      const request_id = request ?? crypto.randomUUID();
      setRequest(request_id);
      if (await submit({ request_id, body: draft.trim(), visibility: "internal", scope, subject,
        verified, supersedes: previous?.id })) edit();
    }}>
      <fieldset disabled={busy}>
        <select aria-label="Note applies to" value={scope} disabled={!!previous}
          onChange={e => setScope(e.target.value as OperationalNote["scope"])}>
          <option value="case">This investigation</option>
          <option value="delivery">This delivery</option>
          <option value="customer">This customer’s parcels</option>
        </select>
        <textarea aria-label="Internal instruction" placeholder="Add a reported or verified instruction…"
          maxLength={2000} rows={2} value={draft} onChange={e => setDraft(e.target.value)} />
        <label><input type="checkbox" checked={verified} onChange={e => setVerified(e.target.checked)} /> Verified with depot</label>
        <button disabled={!draft.trim() || !subject}>{previous ? "Save correction" : "Share note"}</button>
        {previous && <button type="button" className="link" onClick={() => edit()}>Cancel correction</button>}
      </fieldset>
    </form>
  </section>;
}
