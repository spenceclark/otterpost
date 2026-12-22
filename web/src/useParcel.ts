import { useEffect, useRef, useState } from "react";
import { type Parcel, type QueueItem, ApiError, dispatch, read, readQueue } from "./demo";

export function useParcel(reference: string) {
  const [parcel, setParcel] = useState<Parcel>();
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [offline, setOffline] = useState(false);
  const invalidate = useRef<() => void>(() => {});

  useEffect(() => {
    let stopped = false;
    let loading = false;
    let dirty = false;
    let timer: number;
    const stream = new EventSource("/api/events");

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
          location.reload();
          return;
        }
        setOffline(true);
        schedule(3000);
      } finally {
        loading = false;
        if (dirty) { dirty = false; schedule(); }
      }
    }

    invalidate.current = () => schedule(0);
    for (const kind of ["timeline", "clock", "snapshot", "open"]) {
      stream.addEventListener(kind, () => schedule());
    }
    stream.addEventListener("expired", () => { stream.close(); location.reload(); });
    stream.onerror = () => { setOffline(true); schedule(1000); };
    void refresh();
    return () => { stopped = true; stream.close(); clearTimeout(timer); };
  }, [reference]);
  return { parcel, queue, offline, refresh: () => invalidate.current() };
}
