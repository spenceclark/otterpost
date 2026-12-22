import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ArrowRight, BellRing, Clock3, History, PackageCheck, Truck } from "lucide-react";
import logo from "../../artwork/OtterPost horizontal logo lockup-4.png";
import otto from "../../artwork/Otter courier waving with a parcel-2.png";
import { type Action, type Parcel, type Session, ApiError, current, logout, save, dispatch, read, send, time } from "./demo";
import { SignIn } from "./SignIn";
import { Composer } from "./Composer";
import "./style.css";

function Timeline({ parcel }: { parcel: Parcel }) {
  return <section className="timeline">
    <h2><History />{dispatch ? "Case activity" : "Parcel updates"}</h2>
    <ol>
      {parcel.timeline.toReversed().map(entry =>
        <li key={entry.sequence}>
          <time dateTime={entry.occurred_at}>{time(entry.occurred_at)}</time>
          <div><strong>{entry.source}</strong><p>{entry.body}</p></div>
        </li>
      )}
    </ol>
  </section>;
}

type PanelProps = { parcel: Parcel; act: (action: Action) => void; busy: boolean };

function PromisePanel({ parcel, act, busy }: PanelProps) {
  const { due_at, status, delivered_at } = parcel;
  const active = status === "scheduled" || status === "queued";
  const title = {
    scheduled: "Otto will check at " + (due_at && time(due_at)),
    queued: "Checking your delivery",
    sent: "Delay text sent",
    cancelled: "Delay text cancelled",
    available: "Want Otto to check?",
  }[status ?? "available"];
  return <section className="promise">
    <h2><BellRing />{title}</h2>
    {active || !status ?
      <p>Otto will text you only if your parcel still hasn’t arrived. You can close this page.</p>
      : <p>{delivered_at ? "Your parcel arrived before the check." :
        status === "sent" ? "You can read the simulated text in your parcel updates." :
        "You won’t receive a text about this delay."}</p>}
    {!status && <button disabled={busy} onClick={() => act("subscribe")}>Text me if it’s late <ArrowRight /></button>}
    {active && <button className="secondary" disabled={busy} onClick={() => act("cancel")}>Cancel delay text</button>}
  </section>;
}

function Controls({ parcel, act, busy }: PanelProps) {
  const due = Date.parse(parcel.due_at ?? "");
  const now = Date.parse(parcel.clock_at);
  return <section className="promise">
    <h2><Clock3 />Demo clock</h2>
    {parcel.due_at ?
      <p>Delay text at {time(parcel.due_at)} · {parcel.status}</p> :
      <p>Waiting for the customer to request a delay text.</p>}
    {parcel.due_at && <>
      <button disabled={busy || now >= due - 600000} onClick={() => act("before_restart")}>Advance to {time(new Date(due - 600000).toISOString())}</button>
      <button disabled={busy || now >= due - 60000} onClick={() => act("deliver")}>Deliver at {time(new Date(due - 60000).toISOString())}</button>
      <button disabled={busy || now >= due} onClick={() => act("advance")}>Advance to check</button>
    </>}
  </section>;
}

function Workspace({ session, reference }: { session: Session; reference: string }) {
  const [parcel, setParcel] = useState<Parcel>();
  const [offline, setOffline] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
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

  function act(action: Action) {
    if (parcel) void submit(() => send(session, parcel, action));
  }

  return <>
      {offline && <p role="status">Reconnecting to OtterPost…</p>}
      {error && <p role="alert">{error}</p>}
      {parcel && <>
        <section className="hero">
          <div>
            <strong>{parcel.delivered_at ? <PackageCheck /> : <Truck />} {parcel.reference} · {parcel.customer_name}</strong>
            <small>Demo time · {time(parcel.clock_at)} London</small>
            <h1>{dispatch ? "Dispatch" : parcel.delivered_at ? "Delivered" : "Out for delivery"}</h1>
            <p>{parcel.delivered_at ? "Delivered today at " + time(parcel.delivered_at) :
              Date.parse(parcel.clock_at) > Date.parse(parcel.eta) ? "We’re still waiting for a delivery scan." :
              "Expected today by " + time(parcel.eta)}</p>
          </div>
          <img src={otto} alt="" />
        </section>
        <div className="columns">
          <aside>
            {dispatch ? <Controls parcel={parcel} act={act} busy={busy || offline} /> :
              <PromisePanel parcel={parcel} act={act} busy={busy || offline} />}
            <Composer busy={busy || offline}
              submit={input => submit(() => save(session, reference, input))} />
          </aside>
          <Timeline parcel={parcel} />
        </div>
      </>}
  </>;
}

function App() {
  const [session, setSession] = useState<Session | null>();
  const [reference, setReference] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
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
    <header><nav>
      <a href="/"><img src={logo} alt="OtterPost" /></a>
      <a href="/" aria-current={!dispatch ? "page" : undefined}>My parcel</a>
      <a href="/dispatch" aria-current={dispatch ? "page" : undefined}>Dispatch</a>
    </nav></header>
    <main>
      <div className="demo"><Clock3 size={16} />Scripted demo · Simulated SMS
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
        {(dispatch || session.references.length > 1) && <div className="account">
          <strong>{session.display_name}</strong>
          {session.references.length > 1 &&
            <select value={reference} aria-label="Parcel" onChange={e => setReference(e.target.value)}>
              {session.references.map(ref => <option key={ref}>{ref}</option>)}
            </select>}
        </div>}
        {reference ? <Workspace session={session} reference={reference} key={reference} /> :
          <p>No parcels to show.</p>}
      </>}
    </main>
  </>;
}

createRoot(document.getElementById("root")!).render(<App />);
