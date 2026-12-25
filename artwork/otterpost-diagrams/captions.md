# OtterPost figures

Each figure comes as a standalone SVG with editable text and as a 2,240-pixel-wide PNG. The SVG has an embedded Otto mark and accessible title and description. The PNG preserves the original typography across devices. Use the alt text below for either format when embedding an image in a post.

## Suggested running order

Open the customer story with **03**. Use **02** to explain what happens while Alex is away. Introduce **01** at the point where the reader asks how much of OtterPost had to change. **06** suits the technical companion. Use **05** for the separate vendor maintenance story. **04** shows a test of Otto's first version, so use it only as history.

**01**, **02** and **06** were redrawn on 24 December 2026 for the rebuilt Otto. **01** and **06** were updated on 25 December 2026 to show the inbox and outbox.

## 01 · Where Otto fits at OtterPost

**Caption** — OtterPost adds chat to its existing website and builds Dispatch, a shared application API and an agent worker. The application keeps every case, so staff can still work in Dispatch while Otto is offline.

**Alt text** — The customer site and Dispatch both use a FastAPI application. It keeps conversations, consent, promises, an inbox and an outbox, and sends texts through Twilio. The existing .NET Logistics platform keeps parcels, tracking and bookings, and deals with the courier. Otto gets the whole case each time he is woken, returns a reply and actions, and keeps nothing between turns.

“Existing” describes the fictional engagement. The reference implementation built the vendor simulation alongside Otto and froze Logistics 12 before testing the integration. BFF stands for backend for frontend. The services use separate PostgreSQL schemas. The default live model is DeepSeek via OpenRouter.

## 02 · What wakes Otto?

**Caption** — Closing the browser ends the chat session on screen. The case can still move forward when a deadline arrives, a parcel moves or a person replies.

**Alt text** — Eight things can wake Otto. They are a customer message, a deadline he set, a scan the courier pushed, a tracking change found by polling, a booking result, a person in Dispatch, an overdue answer and a failed text. The case is checked before Otto chooses what to do.

Consent being withdrawn also wakes him when he had promised to text. The application does the waking.

## 03 · Alex closes the tab. Otto follows up.

**Caption** — Alex leaves the site at 14:00 and gets a delay text at 18:30. When the driver cannot get in, a dispatcher calls the depot. Otto picks up the same case and confirms Tuesday’s slot.

**Alt text** — The worker is replaced at 18:20. The saved check still runs at 18:30. Alex replies by SMS, the depot reports a failed attempt and a dispatcher verifies access. Otto books a redelivery and waits for the courier’s confirmation.

The timeline uses the scripted scenario’s London clock. The depot call and customer are simulated.

## 04 · One promise, two ways to wake Otto

**Caption** — A test of Otto's first version, on 23 December 2026. The vendor's deadline event and Otto's private timer referred to one promise. The 40 scripted trials produced one simulated SMS receipt for each late parcel and none for parcels delivered a minute before the deadline.

**Alt text** — In Otto's first version, a vendor webhook and a private timer led to the same case check. All 20 late runs produced one simulated text each. All 20 runs delivered at 18:29 stayed silent.

Two releases × two subscription profiles × two outcomes × five repeats. The restricted subscription excluded only `followup.due`. The experiment used scripted inference, a fixture courier and simulated SMS. Otto no longer works this way. The application keeps the only deadline and wakes him itself, and these trials haven't been repeated.

## 05 · Why couldn’t anyone rebook?

**Caption** — When Tuesday’s delivery failed, both Otto and a dispatcher hit the same problem. Replaying the case on Logistics 12.1 let the dispatcher open another depot call and Otto book Wednesday.

**Alt text** — Logistics 12 treats a used booking as active, blocking both staff and Otto. In a clean run on 12.1 a dispatcher checks the new entrance and Otto gets a fresh receipt for Wednesday.

The supplier exchange is part of the fictional engagement. This comparison illustrates one of five reported defects. Both takes used Otto's first version and started from fresh data. Existing bookings were not automatically repaired. On Logistics 12, Otto can now ask Dispatch for help in his own words, but still can't start another depot check.

## 06 · Who actually sends the text?

**Caption** — The deadline puts a wake-up in Otto's inbox. The text he writes goes into the outbox in the same transaction that marks the wake-up handled. The application then makes its last checks and sends it once.

**Alt text** — The application keeps the deadline. When it arrives, the application reads the parcel from Logistics, adds a wake-up to the inbox and gives Otto the case. Otto checks the text is still needed and writes it. One transaction saves the case, marks the inbox row handled and adds the text to the outbox. The application checks consent, STOP and the daily limit, submits the text to Twilio once and marks the outbox row done when Twilio accepts it. The signed receipt is verified and stored separately.

As part of the switch, OtterPost turned off SMS in Logistics and sends texts itself. The diagram shows a live text. Simulated texts skip the outbox and nothing goes to Twilio. If the application stops while sending, the outbox row becomes uncertain and the text isn't sent again. A message receipt says nothing about whether the parcel arrived.

## Editable Mermaid versions of the system map and message sequence

```mermaid
flowchart TD
  C["Updated customer site"] <-->|"Messages and updates"| B["New FastAPI application API"]
  D["New Dispatch portal"] <-->|"Actions and updates"| B
  B -->|"Reads and actions"| L["Existing Logistics 12"]
  L -->|"Signed events"| B
  B -->|"The whole case"| O["New Otto worker"]
  O -->|"Reply and actions"| B
  B --- A[("Conversations, consent, promises, requests, inbox, outbox, every turn")]
  L --- V[("Parcels, tracking, ownership, bookings")]
  L -->|"Poll and book"| X["Courier"]
  X -.->|"Pushed scans, passed to Logistics to verify"| B
  B -->|"Texts"| T["Twilio"]
  T -->|"Receipts and replies"| B
  O -->|"Model calls"| M["OpenRouter"]
  classDef updated fill:#ffe5ce,stroke:#913a08,color:#003f43
  classDef existing fill:#e9eff8,stroke:#344f73,color:#003f43
  classDef added fill:#def3e9,stroke:#00685f,color:#003f43
  class C updated
  class L,V existing
  class B,D,O,A added
```

```mermaid
sequenceDiagram
  participant L as Logistics 12
  participant S as Twilio
  participant B as Application
  participant O as Otto
  Note over B: The promised time arrives
  B->>L: Read the parcel
  L-->>B: Latest tracking and owner
  Note over B: Inbox: waiting
  B->>O: The case and what's due
  Note over O: Check the text is still needed, then write it
  O-->>B: One text to send
  Note over B: One transaction: save the case, inbox handled, text in the outbox
  Note over B: Check consent, STOP and the daily limit. Outbox: sending
  B->>S: Submit the text once
  S-->>B: Accepted
  Note over B: Outbox: done
  S-->>B: Signed receipt
  Note over B: Verify and store the receipt
```
