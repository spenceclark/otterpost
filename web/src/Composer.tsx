import { useState } from "react";
import { dispatch, type Submission } from "./demo";

type Props = { busy: boolean; submit: (input: Submission) => Promise<boolean> };

export function Composer({ busy, submit }: Props) {
  const [input, setInput] = useState({ body: "", request_id: crypto.randomUUID() });
  return <form className="composer" onSubmit={async event => {
    event.preventDefault();
    if (await submit(input)) setInput({ body: "", request_id: crypto.randomUUID() });
  }}>
    <label>{dispatch ? "Private note" : "Message for Otto"}
      <textarea maxLength={2000} required disabled={busy} value={input.body}
        onChange={e => setInput({ body: e.target.value, request_id: crypto.randomUUID() })} />
    </label>
    <p>{dispatch ? "Only Dispatch can see this note." : "Messages are saved. Scripted Otto can’t reply yet."}</p>
    <button disabled={busy || !input.body.trim()}>{dispatch ? "Save private note" : "Send message"}</button>
  </form>;
}
