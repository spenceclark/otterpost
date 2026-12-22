import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ArrowRight, BellRing, Clock3, History, PackageCheck, Truck } from "lucide-react";
import logo from "../../artwork/OtterPost horizontal logo lockup-4.png";
import otto from "../../artwork/Otter courier waving with a parcel-2.png";
import { type Action, type Parcel, dispatch, read, send, time } from "./demo";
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
      <p>Open <a href="/">My parcel</a> to request a delay text first.</p>}
    {parcel.due_at && <>
      <button disabled={busy || now >= due - 600000} onClick={() => act("before_restart")}>Advance to 18:20</button>
      <button disabled={busy || now >= due - 60000} onClick={() => act("deliver")}>Deliver at 18:29</button>
      <button disabled={busy || now >= due} onClick={() => act("advance")}>Advance to check</button>
    </>}
  </section>;
}

function App() {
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
        const next = await read();
        if (!stopped) { setParcel(next); setOffline(false); }
      } catch { if (!stopped) setOffline(true); }
      if (!stopped) timer = window.setTimeout(refresh, 2000);
    }
    void refresh();
    return () => { stopped = true; clearTimeout(timer); };
  }, [busy]);

  async function act(action: Action) {
    setBusy(true);
    setError("");
    try { await send(action); setParcel(await read()); }
    catch { setError("Couldn’t confirm that change. Check the latest updates before trying again."); }
    finally { setBusy(false); }
  }

  return <>
    <header><nav>
      <a href="/"><img src={logo} alt="OtterPost" /></a>
      <a href="/" aria-current={!dispatch ? "page" : undefined}>My parcel</a>
      <a href="/dispatch" aria-current={dispatch ? "page" : undefined}>Dispatch</a>
    </nav></header>
    <main>
      <div className="demo"><Clock3 size={16} />{parcel && time(parcel.clock_at)} London · Scripted demo · Simulated SMS</div>
      {offline && <p role="status">Reconnecting to OtterPost…</p>}
      {error && <p role="alert">{error}</p>}
      {parcel && <>
        <section className="hero">
          <div>
            <strong>{parcel.delivered_at ? <PackageCheck /> : <Truck />} {parcel.reference} · Alex Morgan</strong>
            <h1>{dispatch ? "Dispatch" : parcel.delivered_at ? "Delivered" : "Out for delivery"}</h1>
            <p>{parcel.delivered_at ? "Delivered today at " + time(parcel.delivered_at) :
              Date.parse(parcel.clock_at) > Date.parse(parcel.eta) ? "We’re still waiting for a delivery scan." :
              "Expected today by " + time(parcel.eta)}</p>
          </div>
          <img src={otto} alt="" />
        </section>
        <div className="columns">
          {dispatch ? <Controls parcel={parcel} act={act} busy={busy || offline} /> :
            <PromisePanel parcel={parcel} act={act} busy={busy || offline} />}
          <Timeline parcel={parcel} />
        </div>
      </>}
    </main>
  </>;
}

createRoot(document.getElementById("root")!).render(<App />);
