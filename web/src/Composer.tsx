import { useState } from "react";
import { LockKeyhole, Send } from "lucide-react";
import { type CaseView } from "./demo";

type Props = Pick<CaseView, "submit" | "busy"> & { manual?: boolean; privateNote?: boolean };

export function Composer({ busy, submit, manual, privateNote }: Props) {
  const [draft, setDraft] = useState("");
  const [requestId, setRequestId] = useState<string>();
  return <form className={privateNote ? "notes" : "composer"} onSubmit={async event => {
    event.preventDefault();
    if (busy || !draft.trim()) return;
    const request_id = requestId ?? crypto.randomUUID();
    setRequestId(request_id);
    if (await submit({ request_id, body: draft.trim() })) {
      setDraft("");
      setRequestId(undefined);
    }
  }}>
    <label htmlFor="draft">
      {privateNote ? <><LockKeyhole size={17} />Private note</> : manual ? "Message for Dispatch" : "Message for Otto"}
    </label>
    <textarea id="draft" maxLength={2000} rows={privateNote ? 3 : 2} required readOnly={busy}
      placeholder={privateNote ? "Add context for the next operator…" : "Type a message…"}
      value={draft} onChange={event => {
        setDraft(event.target.value);
        setRequestId(undefined);
      }} />
    <div className="form-actions">
      {privateNote && <small>Visible to Dispatch only</small>}
      <button disabled={busy || !draft.trim()}>
        {privateNote ? "Save private note" : <>Send message <Send size={17} /></>}
      </button>
    </div>
  </form>;
}
