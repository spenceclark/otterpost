import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Clock3 } from "lucide-react";
import logo from "../../artwork/OtterPost horizontal logo lockup-4.png";

import { type Action, type CaseView, type Parcel, type Session, ApiError, current, logout, save, dispatch, read, send, time } from "./demo";
import { SignIn } from "./SignIn";
import { Customer } from "./Customer";
import { Dispatch } from "./Dispatch";
import "./style.css";

type Props = { session: Session; reference: string; select: (reference: string) => void };

function Workspace({ session, reference, select }: Props) {
  const [parcel, setParcel] = useState<Parcel>();
  const [offline, setOffline] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const retry = useRef<{ action: Action; version: number; id: string } | null>(null);
  useEffect(() => {
    if (busy) return;
    let stopped = false;
    let timer: number;
    async function refresh() {
      try {
        const next = await read(reference);
        if (!stopped) { setParcel(next); setOffline(false); }
      } catch (err) {
        if (!stopped && err instanceof ApiError && [401, 403, 404].includes(err.status)) {
          location.reload();
          return;
        }
        if (!stopped) setOffline(true);
      }
      if (!stopped) timer = window.setTimeout(refresh, 2000);
    }
    void refresh();
    return () => { stopped = true; clearTimeout(timer); };
  }, [busy, reference]);

  async function submit(write: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await write();
      return true;
    } catch (err) {
      if (err instanceof ApiError && [401, 403].includes(err.status)) location.reload();
      setError(err instanceof ApiError ? err.message : "Couldn’t confirm that change. Check for updates before retrying.");
      return false;
    } finally { setBusy(false); }
  }

  const props: CaseView | undefined = parcel && {
    parcel,
    busy: busy || offline,
    act: action => {
      // Reuse the command ID if the response was lost and the same edit is retried.
      const version = parcel.control_version;
      const previous = retry.current;
      const id = previous?.action === action && previous.version === version
        ? previous.id : crypto.randomUUID();
      retry.current = { action, version, id };
      void submit(() => send(session, parcel, action, id));
    },
    submit: input => submit(() => save(session, reference, input)),
  };

  return <>
    {offline && <p role="status">Reconnecting to OtterPost…</p>}
    {error && <p role="alert">{error}</p>}
    {props && <>
      <div className="account">
        <strong>{session.display_name}</strong>
        {!dispatch && session.references.length > 1 &&
          <select value={reference} aria-label="Parcel" onChange={e => select(e.target.value)}>
            {session.references.map(ref => <option key={ref}>{ref}</option>)}
          </select>}
        <span><Clock3 size={15} />Demo time · {time(props.parcel.clock_at)} London</span>
      </div>
      {dispatch ? <Dispatch {...props} references={session.references} select={select} /> :
        <Customer {...props} />}
    </>}
  </>;
}

function App() {
  const [session, setSession] = useState<Session | null>();
  const [reference, setReference] = useState("");
  const [error, setError] = useState("");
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
      <div className="demo">{session ? session.model_provider === "openrouter" ? "OpenRouter" : "Scripted demo" : "Local demo"} · Simulated SMS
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
        {reference ? <Workspace select={setReference} session={session} reference={reference} key={reference} /> :
          <p>No parcels to show.</p>}
      </>}
    </main>
  </>;
}

createRoot(document.getElementById("root")!).render(<App />);
