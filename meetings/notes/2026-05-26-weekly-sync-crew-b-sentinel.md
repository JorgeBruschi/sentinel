# Weekly Sync Up | Crew B: Sentinel

| Field | Value |
|-------|-------|
| **Title** | Weekly Sync Up — Crew B: Sentinel |
| **Date** | May 26, 2026 (Tuesday), 7:00 PM GMT-3 |
| **Project** | Sentinel — autonomous AI-agent-based observability and data-pipeline anomaly-detection platform |
| **Source** | Two transcripts of the same meeting, cross-referenced: (1) full verbatim transcript export, (2) Granola structured notes |
| **Duration** | ~63 minutes |

## Participants

| Name | Role |
|------|------|
| **Luan Moreno** | Crew leader / facilitator — owns product vision; granted repo + GitHub Projects access during the call |
| **Rafael Rodrigues** | Engineer — drove the contracts-first design principle ("build it like Lego") |
| **Vinícius Peres** | Engineer — already built a working Python generator with two exporters (Collector + direct ClickHouse); assigned to Generator pod |
| **Caio Reis** | Engineer — proposed "trust but verify" validation against real cloud data; assigned to Generator pod |
| **Adilson** | Infrastructure specialist / SRE — leads architecture and ClickStack stack-up |
| **Victor Urquiola** | Engineer (captain) — Spanish speaker; assigned to Collector pod |
| **Ruan Pomponet** | Engineer — raised real-time vs. batch ingestion questions; volunteered to write in Go/Python; assigned to Collector pod (appears as "Juan" in the verbatim transcript — same person) |
| **Alex Botelho** | Engineer — assigned to Collector pod |
| **Lucas Tancredi** | Engineer — argued the OTel Collector makes a custom Kafka layer unnecessary |

---

## Executive Summary

This session converged the team on a concrete, contract-driven Phase 1 (ingestion) architecture and assigned three pods to execute it. The finalized data flow is **Data Generator → OTel Collector ("Hotel") → ClickStack (ClickHouse)**, using **OTLP gRPC on port 4317** as the transport. The team voted **GCP** as the first target cloud and agreed the generator must emit telemetry **100% identical** to real GCP output (logs, metrics, traces) to avoid a garbage-in/garbage-out trap. Vinícius demonstrated a working Python generator with two exporters (one to the Collector, one direct to ClickHouse); the direct-to-ClickHouse path was rejected for the main flow because the Collector must own protocol conversion. **Kafka was deferred** — the Collector routes natively, making a broker redundant for now (kept as a future fan-out option). Luan's central message: define **input/output contracts between every component first** (validated via Pydantic / Protobuf), so any piece — including the generator itself — can later be swapped for a real cloud connection without breaking downstream. The meeting opened with a cautionary tale (a prior crew burned two weeks building the wrong generator) reinforcing the theme: communicate and validate requirements before building.

---

## Decisions

| # | Decision | Decided By | Context |
|---|----------|------------|---------|
| D1 | **Phase 1 data flow: Generator → OTel Collector (Hotel) → ClickStack** | Luan + team | The Collector sits in the middle and owns protocol conversion (HTTP → OTLP). This is the canonical pipeline for ingestion. |
| D2 | **GCP is the first target cloud** | Team vote (Discord) | GCP won the vote over Azure/AWS. AWS explicitly slotted last. Each cloud handled one at a time. |
| D3 | **Generator must emit telemetry 100% identical to the real cloud** | Luan | Not "telemetry for telemetry's sake." If the shape is wrong it's garbage-in/garbage-out and the downstream Crew (Phase 2) work is wasted. |
| D4 | **OTLP gRPC on port 4317 is the transport protocol** | Luan + Rafael (Speaker 4) | Natively supported by GCP, Azure, and AWS. When the generator is later replaced, the Collector simply points at the cloud's port (e.g., Azure Monitor via Service Principal) — no reformatting needed. |
| D5 | **Kafka deferred — not in Phase 1** | Lucas + team | The OTel Collector handles routing/exporting natively (near real-time), so a broker is redundant now. Kept as a future option for multi-consumer fan-out (Delta, S3) or to decouple from ClickStack later. |
| D6 | **Direct generator → ClickHouse write rejected for the main flow** | Rafael + Luan | An interface (the Collector) must sit in the middle to simulate the real read/convert/write path. The generator keeps a modular `exporters` module, but the Collector path is the canonical one. |
| D7 | **No file/storage intermediate — ingestion is real-time (streaming)** | Luan (answering Ruan) | File output ruled out. Ingestion must be real-time even though *analysis* is not yet real-time, because a historical baseline is needed before proactive (near-real-time) detection is possible. |
| D8 | **Contract-driven development between every component** | Luan + Rafael | Every component defines explicit input/output contracts, validated at the boundary (Pydantic in Python; Protobuf in Go). Contracts are versioned. "Build it like Lego" — pieces become independently swappable. |
| D9 | **Phase 1 (ingestion) is the priority over Phase 2 (Crew AI / analysis)** | Luan | Get the "rice and beans" of ingestion solid and runnable first. Phase 2 (agent fleet / analysis) will consume far more time later, but a stable, correctly-shaped raw layer is the foundation it depends on. |
| D10 | **Anomaly injection belongs in the generator** | Luan (answering Vinícius) | Configurable (e.g., YAML configs, thresholds). Needed so the future Crew has outliers to detect. An anomaly class should abstract across GCP/Azure/AWS. "The more the merrier." |
| D11 | **Data modeling is required per cloud** | Luan | OTel is standardized, but each cloud handles it slightly differently, so a deliberate data model is needed for how raw telemetry lands and is stored in ClickStack. |
| D12 | **GitHub Projects board is the task tracker; main branch is protected** | Luan + Adilson | Each member works on their own branch and opens a pull request; only Luan merges to main. |

---

## Action Items

| # | Action | Owner | Deadline | Priority |
|---|--------|-------|----------|----------|
| A1 | **Write and assign project tasks/cards** on the Sentinel GitHub Project board, then attach the transcript | Luan Moreno | Morning of May 27 | High |
| A2 | **Confirm repo + Projects access** — push a test PR to verify 100% access (team was blocked on this) | All crew members | ASAP | High |
| A3 | **Define input/output contracts between components** (Generator ↔ Collector ↔ ClickStack) *before* building | All pods (jointly) | Before implementation | Critical |
| A4 | **Build the GCP OTel data generator** — cloud-parameterized (`--gcp`, later `--aws`/`--azure`), emitting logs + metrics + traces matching real GCP output; include configurable anomaly injection | Pod 1 — Vinícius, Caio | End of week | Critical |
| A5 | **Research exact GCP telemetry formats** — the demo output differed significantly from real GCP; nail the schema for logs/metrics/traces (PubSub, Storage, Cloud Monitoring exporters) | Pod 1 — Vinícius, Caio | Before finalizing schema | Critical |
| A6 | **Build/configure the OTel Collector ("Hotel")** — receives OTLP gRPC 4317, converts, exports to ClickStack; runs as a Docker container; decide implementation language | Pod 2 — Alex, Victor, Ruan | End of week | Critical |
| A7 | **Decide Collector implementation language** — Go strongly favored for performance (Python flagged as too slow; Java floated jokingly). Build the three and stress-test if time allows | Pod 2 | Before Collector build | High |
| A8 | **Set up infrastructure + ClickStack data model** — define how GCP telemetry (logs/metrics/traces) lands in ClickHouse (RAW first), table design, constructs | Pod 3 — Rafael, Adilson | End of week | Critical |
| A9 | **(Proposed) Trust-but-verify validation** — pull a small real GCP dataset (e.g., a simple e-commerce transactional pipeline with bronze/silver/gold) to compare against the generator's output | Caio (proposer) | TBD — not yet actioned | Medium |
| A10 | **Increase sync frequency + group participation** — more frequent check-ins; everyone engages on questions even without the right answer; build a shared `cloud/` folder of KBs, agents, and patterns | All | Ongoing | Medium |

---

## Open Questions

| # | Question | Blocker? | Follow-up |
|---|----------|----------|-----------|
| Q1 | **What is the exact real GCP telemetry format?** — Demo output diverged notably from real GCP data | Yes — blocks A4/A5 | Pod 1 to research GCP logs/metrics/traces schemas before finalizing the generator |
| Q2 | **How exactly is telemetry modeled/stored in ClickHouse?** — per-cloud differences require deliberate schema design | Yes — blocks A8 | Pod 3 owns; depends on the Collector's output contract (A3) |
| Q3 | **Collector implementation language — Go, Rust, or Python?** | Yes — blocks A6 | Performance is the deciding criterion; Go favored. Validation via Protobuf (Go) / Pydantic (Python); Rust validation approach unknown |
| Q4 | **Does the Collector handle per-service contracts as one structured pipeline or as separate contracts per service type?** | No — design-time | Pod 2 decides: receive a raw pipeline string and decompose internally, or receive pre-structured per service (PubSub, Kubernetes, etc.) |
| Q5 | **Is the standalone "ingestor" component still needed?** | No | Consensus emerging: the OTel Collector *is* the ingestor; no separate custom ingestor is built. To confirm during build |
| Q6 | **ClickStack all-in-one image vs. separate Collector container** — does bundling over-couple the Collector to ClickStack infra? | No | Vinícius raised it; either works as long as contracts hold and components stay swappable |
| Q7 | **Will the analysis Crew (Phase 2) be per-cloud (one GCP crew, one Azure crew, one AWS crew) or a single generic crew?** | No — Phase 2 concern | Only answerable once real GCP data exists; revisit in Phase 2 |
| Q8 | **JSON vs. Protobuf for the payload** | No | Protobuf noted as lighter/faster (favored for Go); JSON easier to query in ClickHouse. Decide per component |
| Q9 | **Kafka's future role** | No | Reintroduce after the Collector if multiple downstream consumers (Delta, S3, multi-destination) are needed |

---

## Key Insights

- **Contracts are the spine of the whole system.** Luan's strongest point: if every component (Generator → Collector → ClickStack) defines and validates explicit input/output contracts up front, development becomes "ridiculously easy" and the team won't break mid-stream. Without contracts, "we're screwed from day 1." Contracts are validated at the boundary (Pydantic / Protobuf) and versioned. The payoff is Lego-style swappability — the generator can later be removed and replaced with a live Azure Monitor / GCP connection with zero downstream change.

- **The generator is disposable scaffolding, by design.** It exists only to unblock end-to-end work before real cloud connectors exist. Once a dev environment connects directly to the cloud (e.g., Azure via Service Principal feeding Application Insights / Azure Monitor over OTLP), the generator is killed. This is *why* contracts matter so much — the swap must be seamless.

- **Real-time ingestion now buys proactive detection later.** Ingestion must be real-time even though analysis isn't yet. The reasoning: you first accumulate a historical baseline, then layer near-real-time analysis on top of it to act proactively. Luan's Black Friday example — a Kubernetes deployment autoscaling 30 → 200 pods — is the kind of event the system should surface in near real-time ("you're about to run out of budget; want to look at this?").

- **Phase 1 (ingestion) before Phase 2 (Crew AI), deliberately.** Luan pushed back on the instinct to jump straight to the agentic layer. Getting the raw layer correctly shaped and runnable is the foundation; if the raw data shape is wrong, the Crew architecture built on top of it will have to be redesigned anyway. He estimates Phase 2 will consume far more time — which is exactly why Phase 1 must be solid first.

- **OTel is standard at the core, divergent at the edges.** The OTLP "spine" is uniform across clouds, but each cloud emits provider-specific specifics. Hence: one cloud at a time (GCP first), with per-cloud data modeling and a generator parameterized by cloud.

- **OTLP gRPC 4317 is the universal on-ramp.** GCP, Azure, and AWS all natively expose this protocol — point the Collector at the port and data arrives in the expected format with no cloud-side configuration. GCP additionally exposes exporters via PubSub, Storage, and Manager; Azure via Monitor and Application Insights.

- **The cautionary tale that opened the meeting.** A prior crew spent two weeks building a Spark History data generator before discovering there was no actual SQL/recommendation code inside the Spark History to act on — all of it was thrown away. The lesson Luan drew: the hardest problem at the manager/lead level is communication and *knowing what you actually want* before building. "What solves this is not compute — it's communication."

---

## Data Engineering Context

### Finalized Phase 1 Data Flow

![Sentinel Phase 1 Data Flow](../../docs/images/2026-05-26-sentinel-phase1-dataflow.drawio.png)

### Pod Assignments

| Pod | Focus | Members | First task |
|-----|-------|---------|-----------|
| **Pod 1** | **Data Generator** (Hotel Gen) | Vinícius, Caio | Build GCP generator; research real GCP telemetry format |
| **Pod 2** | **OTel Collector** (Hotel) | Alex, Victor, Ruan | Build/configure Collector; decide language (Go favored) |
| **Pod 3** | **Infrastructure & Data Modeling** | Rafael, Adilson | Stand up ClickStack; design RAW data model for GCP telemetry |

> Pods must work tightly together because the **contract is the handoff**: Pod 1's output contract = Pod 2's input contract; Pod 2's output contract = Pod 3's (ClickStack) input contract. No pod can finalize its work without the upstream contract defined.

### Contracts — Working Definition (from the meeting)

A **contract** is the agreed data shape passed at a component boundary, validated on **both** output (producer) and input (consumer), and identical along the path.

- If the producer emits fields A, B, C, D (with types, e.g., numeric ID), the consumer must validate exactly those fields, same format.
- Validation is enforced in code at the boundary — not just documentation:
  - **Python:** a Pydantic class inheriting a base model; validates on arrival.
  - **Go:** Protobuf.
  - **Rust:** approach TBD (team unfamiliar).
- Contracts are **versioned** (multiple versions may coexist).
- Boundaries to define: Generator→Collector, Collector→ClickStack (and the reverse validation on each receive).

### Synthetic Generator — Updated Spec

| Aspect | Detail |
|--------|--------|
| **Status** | Working Python prototype already built by Vinícius (pushed to a new branch) |
| **Exporters** | Two modes: (1) OTLP → OTel Collector [canonical], (2) direct → ClickHouse [rejected for main flow] |
| **Telemetry types** | Logs, metrics, traces (JSON; Protobuf considered for efficiency) |
| **Parameterization** | By cloud — `--gcp` first; modular for `--aws` / `--azure`; optionally sub-typed by service (PubSub, Kubernetes/K8s, Blob, Queue) |
| **Anomaly injection** | In-scope; configurable (YAML); anomaly class abstracts across clouds |
| **Transport** | OTLP gRPC :4317 → Collector (no intermediate file/storage) |
| **First cloud** | GCP (team vote) |
| **Language** | Generator language is flexible (Python OK); the **Collector's** language is what matters for performance (Go favored) |

---

## Logistics / Process Notes

- Luan granted GitHub repo and **GitHub Projects** access live during the call (~8 members); 22 issues were already visible. Main branch is protected — work via personal branches + PRs, Luan merges.
- The team held a prep meeting the day before (May 25) to align ways of working: more frequent syncs, more active group participation (engage even without the right answer), and a shared `cloud/` folder seeding KBs, agents, and patterns everyone follows.
- Luan committed to writing the task breakdown the next morning (May 27), attaching the transcript, and dividing the cards across pods.
