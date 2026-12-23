import { useEffect, useRef, useState } from "react";
import { type Parcel, type QueueItem, ApiError, dispatch, read, readQueue } from "./demo";

export function useParcel(reference: string) {
  const [unavailable, setUnavailable] = useState("");
  const [parcel, setParcel] = useState<Parcel>();
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [offline, setOffline] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const invalidate = useRef<() => void>(() => {});

  useEffect(() => {
    let stopped = false;
    let loading = false;
    let dirty = false;
    let timer: number;
    const stream = new EventSource("/api/events");

    function stopReading(status: number) {
      if (stopped) return;
      stopped = true;
      stream.close();
      clearTimeout(timer);
      setParcel(undefined);
      setOffline(false);
      if (status === 401) window.dispatchEvent(new Event("session-expired"));
      else setUnavailable(status === 403 ? "You don’t have access to this parcel." : "This parcel is unavailable.");
    }

    // Coalesce bursts and serialise snapshot reads. Never repeat a mutation
    // when EventSource reconnects with its last committed event ID.
    function schedule(delay = 50) {
      if (stopped) return;
      clearTimeout(timer);
      timer = window.setTimeout(refresh, delay);
    }

    async function refresh() {
      if (loading) { dirty = true; return; }
      loading = true;
      try {
        const [next, items] = await Promise.all([read(reference), dispatch ? readQueue() : []]);
        if (!stopped) {
          setParcel(next);
          setQueue(items);
          setOffline(false);
          if (stream.readyState !== EventSource.OPEN) schedule(3000);
        }
      } catch (err) {
        if (stopped) return;
        if (err instanceof ApiError && [401, 403, 404].includes(err.status)) {
          stopReading(err.status);
          return;
        }
        setOffline(true);
        schedule(3000);
      } finally {
        loading = false;
        if (dirty) { dirty = false; schedule(); }
        else if (!stopped) setRefreshing(false);
      }
    }

    // Hold actions after a write (including a conflict) until a read started
    // after that response completes. An in-flight snapshot can still be stale.
    invalidate.current = () => { setRefreshing(true); void refresh(); };
    for (const kind of ["timeline", "clock", "snapshot", "open"]) {
      stream.addEventListener(kind, () => schedule());
    }
    stream.addEventListener("expired", () => stopReading(401));
    stream.onerror = () => { setOffline(true); schedule(1000); };
    void refresh();
    return () => { stopped = true; stream.close(); clearTimeout(timer); };
  }, [reference]);
  return { parcel, queue, unavailable, offline, refreshing, refresh: () => invalidate.current() };
}
