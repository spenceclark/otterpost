# OtterPost figures

Each figure comes as a standalone SVG with editable text and as a 2,240-pixel-wide PNG. The SVG has an embedded Otto mark and accessible title and description. The PNG preserves the original typography across devices. Use the alt text below for either format when embedding an image in a post.

## Suggested running order

Open the customer story with **03**. Use **02** to explain what happens while Alex is away. Introduce **01** at the point where the reader asks how much of OtterPost had to change. **06** suits the technical companion. Use **04** for the missing webhook and **05** for the separate vendor maintenance story.

## 01 · Where Otto fits at OtterPost

**Caption** — OtterPost adds chat to its existing website and builds Dispatch, a shared application API and an agent worker. Staff can still run a case in Dispatch while Otto is offline.

**Alt text** — The updated customer site and new Dispatch portal use FastAPI. It relays signed events from the existing .NET Logistics platform to Otto. Otto reads cases and requests actions through FastAPI. Logistics controls bookings and SMS. Each service keeps its own data.

“Existing” describes the fictional engagement. The reference implementation built the vendor simulation alongside Otto and froze Logistics 12 before testing the integration. BFF stands for backend for frontend. The services use separate PostgreSQL schemas. Model and tracing integrations are optional. The default live model is DeepSeek via OpenRouter.

## 02 · What wakes Otto?

**Caption** — Closing the browser ends the chat session on screen. The case can still move forward when a deadline arrives, a parcel moves or a person replies.

**Alt text** — Seven triggers can wake Otto. They are a customer message, the daily review, a deadline Otto chose, a pushed scan, a tracking change found by polling, another agent’s request and a human decision. Otto checks the case before acting.

## 03 · Alex closes the tab. Otto follows up.

**Caption** — Alex leaves the site at 14:00 and gets a delay text at 18:30. When the driver cannot get in, a dispatcher calls the depot. Otto picks up the same case and confirms Tuesday’s slot.

**Alt text** — The worker is replaced at 18:20. The saved check still runs at 18:30. Alex replies by SMS, the depot reports a failed attempt and a dispatcher verifies access. Otto books a redelivery and waits for the courier’s confirmation.

The timeline uses the scripted scenario’s London clock. The depot call and customer are simulated.

## 04 · One promise, two ways to wake Otto

**Caption** — The vendor’s deadline event and Otto’s private timer refer to one promise. The 40 scripted trials produced one simulated SMS receipt for each late parcel and none for parcels delivered a minute before the deadline.

**Alt text** — A vendor webhook and a private timer converge on the same case check. All 20 late runs produced one simulated text each. All 20 runs delivered at 18:29 stayed silent.

Two releases × two subscription profiles × two outcomes × five repeats. The restricted subscription excludes only `followup.due`. The experiment used scripted inference, a fixture courier and simulated SMS. It measures behaviour in the test scenarios.

## 05 · Why couldn’t anyone rebook?

**Caption** — When Tuesday’s delivery failed, both Otto and a dispatcher hit the same problem. Replaying the case on Logistics 12.1 let the dispatcher open another depot call and Otto book Wednesday.

**Alt text** — Logistics 12 treats a used booking as active, blocking both staff and Otto. In a clean run on 12.1 a dispatcher checks the new entrance and Otto gets a fresh receipt for Wednesday.

The supplier exchange is part of the fictional engagement. This comparison illustrates one of five reported defects. Both takes start from fresh data. Existing bookings were not automatically repaired.

## 06 · Who actually sends the text?

**Caption** — Otto proposes the text. Logistics checks the current assignment, consent and tracking, submits the message and records the provider’s response.

**Alt text** — A signed deadline event passes through FastAPI to Otto. Otto reads the case through FastAPI and proposes a delay text. Logistics sends it from its outbox. FastAPI forwards the provider’s signed status callback to Logistics for verification.

This sequence follows the normal webhook path and the live SMS callback contract. The recovery trials used a simulated provider. A message receipt says nothing about whether the parcel arrived.

## Editable Mermaid versions of the system map and message sequence

```mermaid
flowchart TD
  C["Updated customer site"] <-->|"Messages and updates"| B["New FastAPI application API"]
  D["New Dispatch portal"] <-->|"Actions and updates"| B
  B -->|"Scoped API requests"| L["Existing Logistics 12"]
  L -->|"Signed events"| B
  B -->|"Queued work"| O["New Otto worker"]
  O -->|"Reads and commands"| B
  B --- A[("Application data")]
  L --- V[("Operational data")]
  O --- P[("Private agent state")]
  L -->|"Poll, book and send"| X["Courier and SMS services"]
  X -->|"Signed callbacks"| B
  O -->|"Model calls and traces"| M["OpenRouter and LangSmith"]
  R["Refund desk agent"] <-->|"A2A"| O
  classDef updated fill:#ffe5ce,stroke:#913a08,color:#003f43
  classDef existing fill:#e9eff8,stroke:#344f73,color:#003f43
  classDef added fill:#def3e9,stroke:#00685f,color:#003f43
  class C updated
  class L,V existing
  class B,D,O,A,P added
```

```mermaid
sequenceDiagram
  participant S as SMS provider
  participant L as Logistics 12
  participant B as FastAPI BFF
  participant O as Otto
  L->>B: Signed followup.due
  B->>O: Queue event
  O->>B: Read case
  B->>L: Request with scoped access
  L-->>B: Case and permissions
  B-->>O: Case and allowed actions
  O->>B: Propose delay text
  B->>L: Send with request ID
  Note over L: Check consent, assignment and tracking
  L->>S: Submit from outbox
  S-->>B: Signed status callback
  B->>L: Forward for verification
  Note over L: Record message outcome
```
