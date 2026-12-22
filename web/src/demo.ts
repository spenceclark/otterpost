export type Action = "subscribe" | "cancel" | "before_restart" | "advance" | "deliver";
export type Parcel = {
  reference: string;
  control_version: number;
  customer_name: string;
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

export type Session = {
  display_name: string;
  role: "operator" | "customer";
  csrf: string;
  references: string[];
};

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function request<T>(url: string, body?: object, session?: Session): Promise<T> {
  const response = await fetch(url, body ? {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(session ? { "X-CSRF-Token": session.csrf } : { "X-OtterPost-Login": "local" }),
    },
    body: JSON.stringify(body),
  } : {});
  if (!response.ok) {
    const detail = (await response.json()).detail;
    throw new ApiError(response.status, detail);
  }
  return response.status === 204 ? undefined as T : response.json();
}

export const current = () => request<Session>("/api/session");
export const login = (username: string, password: string) =>
  request<Session>("/api/session/login", { username, password });
export const logout = (session: Session) => request<void>("/api/session/logout", {}, session);

const parcelPath = (reference: string) =>
  `/api/${dispatch ? "dispatch" : "me"}/parcels/${encodeURIComponent(reference)}`;
export const read = (reference: string) => request<Parcel>(parcelPath(reference));
export type Submission = { request_id: string; body: string };
type Receipt = { request_id: string; receipt_id: string };

export function save(session: Session, reference: string, input: Submission) {
  return request<Receipt>(parcelPath(reference) + (dispatch ? "/notes" : "/messages"), input, session);
}

export function send(session: Session, parcel: Parcel, action: Action) {
  const path = dispatch ? "/api/demo/parcels/" + encodeURIComponent(parcel.reference)
    : parcelPath(parcel.reference);
  return request<Receipt>(path + "/commands", {
    action, request_id: crypto.randomUUID(), expected_version: parcel.control_version,
  }, session);
}
