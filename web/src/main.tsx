import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Clock3 } from "lucide-react";
import logo from "../../artwork/OtterPost horizontal logo lockup-4.png";

import { type Action, type Book, type CaseView, type Session, ApiError, current, decide, logout, readBook, reviewNow, save, dispatch, send, stamp, operate } from "./demo";
import { SignIn } from "./SignIn";
import { Customer } from "./Customer";
import { Dispatch } from "./Dispatch";
import { SmsModeLabel, SmsPicker } from "./Sms";
import { useParcel } from "./useParcel";
import "./style.css";

type Props = { session: Session; reference: string; select: (reference: string) => void;
  filter: string; setFilter: (value: string) => void;
  screen: "cases" | "knowledge"; setScreen: (value: "cases" | "knowledge") => void };

function Workspace({ session, reference, select, filter, setFilter, screen, setScreen }: Props) {
  const { parcel, queue, unavailable, offline, refreshing, refresh } = useParcel(reference);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [book, setBook] = useState<Book>();
  // Every change to a case or a fact brings a new parcel reading, so the facts are read with it.
  useEffect(() => {
    if (!dispatch || !parcel?.support) return;
    let latest = true;
    readBook().then(next => { if (latest) setBook(next); }).catch((err: unknown) => {
      if (latest && err instanceof ApiError && err.status === 404) setBook(undefined);
    });
    return () => { latest = false; };
  }, [parcel]);
  const retry = useRef<{ action: Action; version: number; id: string } | null>(null);

  const pending = useRef<{ fingerprint: string; id: string } | null>(null);
  async function submit(write: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await write();
      return true;
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) window.dispatchEvent(new Event("session-expired"));
      const message = err instanceof ApiError ? err.message : "Couldn’t confirm that change. Check for updates before retrying.";
      setError(dispatch && err instanceof ApiError && err.status === 409
        ? message + " Review the latest case activity before retrying." : message);
      return false;
    } finally { setBusy(false); refresh(); }
  }

  const props: CaseView | undefined = parcel && {
    parcel,
    busy: busy || offline || refreshing,
    act: action => {
      // Reuse the command ID if the response was lost and the same edit is retried.
      const version = parcel.control_version;
      const previous = retry.current;
      const id = previous?.action === action && previous.version === version
        ? previous.id : crypto.randomUUID();
      retry.current = { action, version, id };
      void submit(() => send(session, parcel, action, id)).then(accepted => {
        // Successful clock advances leave the case version alone. The next
        // click is a new command even when the button and version match.
        if (accepted && retry.current?.id === id) retry.current = null;
      });
    },
    business: async (action, args = {}) => {
      const fingerprint = JSON.stringify([reference, action, args, parcel.control_version]);
      const id = pending.current?.fingerprint === fingerprint ? pending.current.id : crypto.randomUUID();
      pending.current = { fingerprint, id };
      const accepted = await submit(() => operate(session, parcel, action, args, id));
      if (accepted) pending.current = null;
      return accepted;
    },
    submit: input => submit(() => save(session, reference, input)),
    book,
    reviewNow: session.demo_controls ? () => void submit(() => reviewNow(session)) : undefined,
    decide: async (operation, args) => {
      const fingerprint = JSON.stringify([operation, args]);
      const id = pending.current?.fingerprint === fingerprint ? pending.current.id : crypto.randomUUID();
      pending.current = { fingerprint, id };
      const accepted = await submit(() => decide(session, { request_id: id, operation, ...args }));
      if (accepted) pending.current = null;
      return accepted;
    },
  };

  return <>
    {unavailable && <p role="alert">{unavailable} <button onClick={() => location.reload()}>Try again</button></p>}
    {offline && <p role="status">Reconnecting to OtterPost…</p>}
    {error && <p role="alert">{error}</p>}
    {props && <>
      <div className="account">
        <strong>{session.display_name} · {props.parcel.automation_enabled ? "Otto enabled" : "Manual desk"}</strong>
        {!dispatch && !props.parcel.sms_clarification && session.references.length > 1 &&
          <select value={reference} aria-label="Parcel" onChange={e => select(e.target.value)}>
            {session.references.map(ref => <option key={ref}>{ref}</option>)}
          </select>}
        <span><Clock3 size={15} />{session.demo_controls ? "Demo time" : "Case time"} · {stamp(props.parcel.clock_at)} London</span>
      </div>
      {!dispatch && props.parcel.sms_clarification &&
        <SmsPicker {...props} references={session.references} select={select} />}
      {dispatch ? <Dispatch {...props} operator={session.display_name} demoControls={session.demo_controls === true} queue={queue} {...{ select, filter, setFilter, screen, setScreen }} /> :
        <Customer {...props} />}
    </>}
  </>;
}

function App() {
  const [session, setSession] = useState<Session | null>();
  const [filter, setFilter] = useState("all");
  const [screen, setScreen] = useState<"cases" | "knowledge">("cases");
  const [reference, setReference] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    function expire() { setSession(null); setReference(""); }
    window.addEventListener("session-expired", expire);
    return () => window.removeEventListener("session-expired", expire);
  }, []);
  useEffect(() => {
    document.title = dispatch ? "OtterPost · Dispatch" : "OtterPost · My parcel";
    current().then(data => {
      setSession(data);
      setReference(data.references[0] ?? "");
    }).catch(err => {
      if (err instanceof ApiError && err.status === 401) setSession(null);
      else setError("Couldn’t load your session. Reload to try again.");
    });
  }, []);
  const rightRole = session && (session.role === "operator") === dispatch;

  return <>
    <header><nav className={dispatch && rightRole ? "wide" : ""}>
      <a href="/"><img src={logo} alt="OtterPost" /></a>
      <a href="/" aria-current={!dispatch ? "page" : undefined}>My parcel</a>
      <a href="/dispatch" aria-current={dispatch ? "page" : undefined}>Dispatch</a>
    </nav></header>
    <main className={dispatch && rightRole ? "wide" : ""}>
      <div className="demo">{session ? <>
        <span>{session.model_provider === "openrouter" ? "OpenRouter" : "Scripted demo"}</span>
        <SmsModeLabel mode={session.sms_mode} />
      </> : "Local demo"}
        {session && <button className="link" onClick={async () => {
          try { await logout(session); location.reload(); }
          catch (err) {
            if (err instanceof ApiError && err.status === 401) location.reload();
            else setError("Couldn’t sign out. Reload to try again.");
          }
        }}>Sign out</button>}
      </div>
      {error && <p role="alert">{error}</p>}
      {session === null && <SignIn />}
      {session && !rightRole && <p>Signed in as {session.display_name}. Sign out to switch accounts.</p>}
      {session && rightRole && <>
        {reference ? <Workspace select={setReference} session={session} reference={reference} key={reference}
          {...{ filter, setFilter, screen, setScreen }} /> :
          <p>No parcels to show.</p>}
      </>}
    </main>
  </>;
}

createRoot(document.getElementById("root")!).render(<App />);
