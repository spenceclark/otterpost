export type Action = "subscribe" | "cancel" | "before_restart" | "advance" | "deliver";
export type Parcel = {
  reference: string;
  clock_at: string;
  eta: string;
  delivered_at: string | null;
  due_at: string | null;
  sms_consent: boolean;
  status: "scheduled" | "queued" | "cancelled" | "sent" | null;
  timeline: { sequence: number; occurred_at: string; source: string; body: string }[];
};

const formatter = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Europe/London", hour: "2-digit", minute: "2-digit",
});
export const time = (date: string) => formatter.format(new Date(date));
export const dispatch = location.pathname === "/dispatch";

export async function read(): Promise<Parcel> {
  const response = await fetch(dispatch ? "/api/demo/dispatch" : "/api/demo/parcel");
  if (!response.ok) throw new Error("Parcel unavailable");
  return response.json();
}

export async function send(action: Action) {
  const response = await fetch("/api/demo/commands", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-OtterPost-Demo": "local" },
    body: JSON.stringify({ action, request_id: crypto.randomUUID() }),
  });
  if (!response.ok) throw new Error("The parcel changed. Check its latest status and try again.");
}
