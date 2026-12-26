export type Action = "subscribe" | "cancel" | "before_restart" | "advance" | "deliver"
  | "depot_failed" | "depot_delivered" | "partner_delivered" | "next_poll" | "morning_review" | "past_check" | "expire";
export type QueueItem = {
  filters?: string[];
  reference: string;
  customer_name: string;
  owner: "otto" | "operator";
  state: "open" | "due_soon" | "overdue" | "review" | "paused" | "failed" | "resolved";
  next_action: string;
  deadline: string | null;
};
export type BusinessAction = "case" | "clock" | "clock_delivery" | "cancel" | "schedule" | "reply" | "takeover" | "handback" | "send" | "pause" | "resume"
  | "claim" | "complete" | "assist" | "book" | "premium" | "approve" | "reject" | "replay"
  | "sms_reply" | "sms_stop" | "sms_select"
  | "confirm_absence" | "resolve_conflict" | "late_finding" | "reconcile" | "reopen_dispute" | "resolve_dispute";
export type SmsMode = "simulated" | "disabled" | "live";
export type SmsStatus = "pending" | "queued" | "sent" | "delivered" | "uncertain" | "failed" | "suppressed";
export type Entry = {
  sequence: number;
  occurred_at: string;
  source: string;
  body: string;
  audience?: "dispatch" | "shared";
  author?: string;
  keeps?: number[];
  automatic?: boolean;
  delivery?: "waiting" | "submitting" | "queued" | "sent" | "delivered" | "failed" | "uncertain" | "stopped";
};
export type OperationalNote = {
  id: string;
  body: string;
  subject: string;
  scope: "case" | "delivery" | "customer";
  visibility: "internal" | "staff";
  verified: boolean;
  current: boolean;
  author_name: string;
};
export type FollowUp = {
  id: number; about: string; check_at: string; contact_by: string; channel: "sms" | "web";
  only_if_undelivered: boolean; state: string; blocked?: boolean; stage?: number;
};
export type Answer = {
  id: number; state: string; author: string; at: string; depot: string; summary: string; private?: string;
  review?: string; start?: string; end?: string; just_this_case?: boolean;
};
export type SupportRequest = {
  id: number; title: string; revision: number; due: string; escalate_at: string; urgent: boolean; transfer: boolean;
  claimant: string | null; answer_from?: string | null;
  /** Otto put it off, and these are the facts he had. `check_wait` until a dispatcher agrees or says it needn't wait. */
  hold?: { told: GivenFact[]; by?: string; at?: string }; check_wait: boolean;
  escalated?: string; attempted?: string; entries: { at: string; by: string; body: string }[];
};
/** Something Otto knows about the customer, whichever of their parcels it came from. */
export type Known = { id: number; at: string; note: string; parcel: string; message: number };
/** A fact about a depot, as Otto is given it. */
export type GivenFact = { number: number; fact: string; source: string; confirmed: string; check_at: string;
  /** When an answer disagreed with it, until somebody decides. Otto is told the same. */
  disputed: string | null };
/** One wording of a fact. Changing the words makes another. */
export type Fact = Omit<GivenFact, "check_at"> & {
  depot: string; state: "draft" | "approved" | "rejected" | "withdrawn" | "replaced"; check_at: string | null;
  reference: string | null; answer: number | null; replaces: number | null; first_seen: string;
  written_by: string; written: string; approved_by: string | null; approved: string | null;
  ended_by: string | null; ended: string | null;
  /** What the overnight review couldn't tell from the answer. */
  question: string | null; given_to: string[];
  /** The answers behind it, others that say the same, and ones that disagree. */
  sources: Quote[]; also: Quote[]; against: (Quote & { draft: number | null })[];
  /** Facts a review's draft contradicts, or says again after someone turned it down. One at most. */
  disagrees_with: number[]; turned_down: number[];
};
export type Quote = { reference: string; summary: string | null; author: string | null; at: string | null; corrected: boolean };
export type Finding = { kind: "new" | "supports" | "contradicts" | "again"; number: number | null; draft: number | null };
/** One overnight review, or one that somebody asked for. */
export type ReviewRun = {
  id: string; night: string | null; asked_by: string | null; clock_at: string; state: "waiting" | "running" | "done" | "failed";
  attempts: number; answers: number; found: Finding[]; left_out: { why: string; from: { reference: string }[] }[];
  model: string | null; cost_usd: number; seconds: number; error: string | null;
};
export type Book = { depots: string[]; facts: Fact[];
  review: { runs: ReviewRun[]; unread: number; no_depot: number; next: string | null } };
export type BookView = { book: Book; busy: boolean; decide: (operation: string, args: object) => Promise<boolean> };
/** Otto's side of the case. The second group is only sent to Dispatch. */
export type Support = {
  revision: number; checked_at: string; offer: FollowUp | null; follow_ups: FollowUp[]; texts: boolean;
  asked: string | null;
  known?: Known[];
  answer: Pick<Answer, "summary" | "at" | "depot" | "start" | "end"> | null;
  request?: SupportRequest | null; notes?: { id: number; at: string; note: string; sequence: number }[];
  answers?: Answer[]; history?: FollowUp[]; reminders?: { id: number; at: string; note: string }[];
  risk?: string | null; channel?: "sms" | "web";
  knowledge?: { depot: string | null; facts: GivenFact[] };
};
export type Turn = {
  id: string; clock_at: string; outcome: "committed" | "superseded" | "failed";
  facts?: { number: number; fact: string | null }[];
  trace: { woken_by: string[]; model_calls: number; seconds: number;
    knowledge?: { given?: number[]; left_out?: number[]; disputed?: number[]; unavailable?: string };
    steps: { tool: string; args: object; result: { refused?: string } }[] };
};
export type Parcel = {
  /** Set while Logistics can't be reached. Everything about the parcel is as it stood then. */
  unreachable_since?: string;
  support?: Support;
  notes?: OperationalNote[];
  delivery_id?: string;
  case_id?: string;
  customer_id?: string;
  worker_available?: boolean;
  recovery_actions?: string[];
  conflict_id?: string;
  conflicting_status?: string;
  dispute_sms?: boolean;
  automation_enabled: boolean;
  paused: boolean;
  stalled: boolean;
  fired_at: string | null;
  generation: number;
  task_id: string | null;
  task_kind: string | null;
  task_status: string | null;
  task_expiry: string | null;
  task_escalated_at?: string | null;
  task_detail?: { question: string; evidence: string; checks: string; next_action: string } | null;
  superseded_task_id?: string | null;
  evidence_id: string | null;
  booking_id?: string | null;
  booking_status: string | null;
  confirmation: string | null;
  reference: string;
  control_version: number;
  owner: "otto" | "operator";
  pending_messages?: number;
  customer_name: string;
  clock_at: string;
  eta: string;
  delivered_at: string | null;
  dispute_open: boolean;
  dispute_resolved_at?: string | null;
  scan_status: "delivered" | "attempt_failed" | "out_for_delivery";
  scan_at: string | null;
  tracking_uncertain: boolean;
  due_at: string | null;
  sms_consent: boolean;
  sms_mode: SmsMode;
  sms_contact?: string | null;
  sms_status?: SmsStatus | null;
  sms_opted_out: boolean;
  sms_clarification: boolean;
  can_release_sms: boolean;
  can_request_delay: boolean;
  status: "scheduled" | "queued" | "cancelled" | "sent" | null;
  timeline: Entry[];
};

const formatter = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Europe/London", hour: "2-digit", minute: "2-digit",
});
export const time = (date: string) => formatter.format(new Date(date));
const day = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Europe/London", day: "numeric", month: "short",
});
export const stamp = (date: string) => day.format(new Date(date)) + " · " + time(date);
/** For a datetime-local field. */
export const londonInput = (date: string) => new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Europe/London", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
}).format(new Date(date)).replace(" ", "T");
export const dispatch = location.pathname === "/dispatch";

export type Session = {
  demo_controls?: boolean;
  sms_mode: SmsMode;
  model_provider: "scripted" | "openrouter";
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
    const detail: unknown = (await response.json().catch(() => null))?.detail;
    const message = typeof detail === "string" && detail.trim() ? detail :
      response.status === 422 ? "Check the form fields and try again." : "This request is unavailable.";
    throw new ApiError(response.status, message);
  }
  return response.status === 204 ? undefined as T : response.json();
}

export const current = () => request<Session>("/api/session");
export const login = (username: string, password: string) =>
  request<Session>("/api/session/login", { username, password });
export const logout = (session: Session) => request<void>("/api/session/logout", {}, session);

const parcelPath = (reference: string) =>
  `/api/${dispatch ? "dispatch" : "me"}/parcels/${encodeURIComponent(reference)}`;
export const readQueue = () => request<QueueItem[]>("/api/dispatch/queue");
export const read = (reference: string) => request<Parcel>(parcelPath(reference));
export const readTurns = (reference: string) =>
  request<Turn[]>("/api/dispatch/parcels/" + encodeURIComponent(reference) + "/turns");
export const readBook = () => request<Book>("/api/dispatch/knowledge");
export const reviewNow = (session: Session) =>
  request<object>("/api/demo/review", { request_id: crypto.randomUUID() }, session);
export const decide = (session: Session, body: object) => request<object>("/api/dispatch/knowledge", body, session);
export type Submission = {
  request_id: string;
  body: string;
  scope?: OperationalNote["scope"];
  subject?: string;
  visibility?: OperationalNote["visibility"];
  verified?: boolean;
  supersedes?: string;
};
export type CaseView = {
  parcel: Parcel;
  busy: boolean;
  act: (action: Action) => void;
  business: (action: BusinessAction, args?: object) => Promise<boolean>;
  submit: (input: Submission) => Promise<boolean>;
  /** Dispatch only, and absent while business facts are switched off. */
  book?: Book;
  decide?: BookView["decide"];
  /** Demo only. */
  reviewNow?: () => void;
};

const londonDate = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/London" });

export function laterDeliveryDay(parcel: Parcel) {
  const eta = new Date(parcel.eta);
  const now = new Date(parcel.clock_at);
  return eta > now && londonDate.format(eta) !== londonDate.format(now);
}

export function delivery(parcel: Parcel) {
  if (parcel.delivered_at && (parcel.dispute_open || parcel.dispute_resolved_at))
    return "The courier marked this parcel as delivered on " + stamp(parcel.delivered_at) + " London.";
  if (parcel.delivered_at) return "Delivered at " + time(parcel.delivered_at);
  if (parcel.tracking_uncertain) return "Dispatch needs to confirm the delivery status.";
  if (parcel.scan_status === "attempt_failed") return "The driver couldn’t get in. Dispatch needs to check access.";
  if (Date.parse(parcel.clock_at) > Date.parse(parcel.eta)) return "The estimated delivery time has passed.";
  const when = laterDeliveryDay(parcel) ? day.format(new Date(parcel.eta)) : "today";
  return "Expected " + when + " by " + time(parcel.eta);
}

type Receipt = { request_id: string; receipt_id: string };

export function save(session: Session, reference: string, input: Submission) {
  return request<Receipt>(parcelPath(reference) + (dispatch ? "/notes" : "/messages"), input, session);
}

export function send(session: Session, parcel: Parcel, action: Action, requestId: string) {
  const path = dispatch ? "/api/demo/parcels/" + encodeURIComponent(parcel.reference)
    : parcelPath(parcel.reference);
  return request<Receipt>(path + "/commands", {
    action, request_id: requestId, expected_version: parcel.control_version,
  }, session);
}

export function operate(session: Session, parcel: Parcel, action: BusinessAction, args: object, request_id: string) {
  const ref = encodeURIComponent(parcel.reference);
  if (action === "case") return request<Receipt>("/api/cases/" + ref, {
    request_id, revision: parcel.support?.revision, ...args,
    // Otto's own turns change the revision. Removing something he knows shouldn't have to wait for him.
    ...("operation" in args && args.operation === "forget" ? { revision: undefined } : {}),
  }, session);
  const path = action === "sms_reply" || action === "sms_stop" || action === "sms_select"
    ? parcelPath(parcel.reference) + "/commands"
    : ["replay","clock","clock_delivery"].includes(action) ? "/api/demo/parcels/" + ref + "/commands"
    : "/api/v1/cases/" + ref + "/actions";
  return request<Receipt>(path, { request_id, action, expected_version: parcel.control_version, ...args }, session);
}
