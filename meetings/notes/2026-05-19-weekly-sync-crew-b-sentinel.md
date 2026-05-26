# Weekly Sync Up | Crew B: Sentinel

| Field | Value |
|-------|-------|
| **Title** | Weekly Sync Up — Crew B: Sentinel |
| **Date** | May 19, 2026 (Tuesday) — *inferred: meeting references "a aula do Jeff" as a prior event and confirms "hoje é terça-feira"* |
| **Project** | Sentinel — autonomous AI-agent-based observability and data-pipeline anomaly-detection platform |
| **Source** | Full verbatim transcript (Granola auto-transcription export) |
| **Duration** | ~67 minutes |

## Participants

| Name | Role |
|------|------|
| **Luan Moreno** | Crew leader / facilitator — runs Crews A, B, C, D; owns product vision |
| **Caio Reis** | Engineer — presented OTel homework; researching Go vs Rust for connector backend |
| **Ruan Pomponet** | Engineer — raised architecture questions (detector-as-connector, human-in-the-loop, recall/textual search) |
| **Lucas Tancredi** | Engineer |
| **Adilson** | Infrastructure specialist / SRE — "god of infrastructure"; leads ClickStack and connector work |
| **Victor Urquiola** | Engineer — elected first crew captain; Spanish speaker |
| **Vinícius Peres** | Engineer — present (note creator, not clearly heard on transcript) |
| **Alex Botelho** | Mentioned as crew member; not clearly audible in transcript |

---

## Executive Summary

This session established the foundational architecture, team structure, and first sprint priorities for Sentinel. Luan presented a four-tier agent architecture (Detectors → Diagnoser → Healer → Auditor) built on ClickStack (ClickHouse + HyperDX) as the telemetry store, with Go-written connectors ingesting OTel from cloud providers. The team agreed to work in rotating pairs/triplets organized around features ("pods"), elected Victor Urquiola as the first rotating captain, and left the meeting with three concrete priorities for the week: (1) build a synthetic OTel data generator, (2) deploy ClickStack via Railway and/or Docker, and (3) finalize the connector model (Go strongly favored). The choice of agent orchestration framework (CrewAI, LangGraph, or Agno) was explicitly deferred. Luan emphasized that the recall/memory service — retrieving the right historical context from ClickStack for the agents at the right moment — is the single hardest and most critical component of the entire system.

---

## Decisions

| # | Decision | Decided By | Context |
|---|----------|------------|---------|
| D1 | **Victor Urquiola is the first rotating captain** | Team (unopposed) | Captain role handles unblocking, status checks, and pulling discussions — not people management. Captaincy cycles through all members. |
| D2 | **Work is organized into pods = features, not teams** | Luan | Members rotate across pods in pairs or triplets (8 people → groups of 2–3). A pod maps to one feature (e.g., Detector V1, Diagnoser). |
| D3 | **ClickStack (ClickHouse + HyperDX) is the mandatory storage layer** | Luan | Team asked whether they could use Prometheus/Grafana/Elasticsearch; Luan confirmed ClickStack is the chosen stack. |
| D4 | **Connector model — not sidecar** | Luan | Polling-based connectors are non-intrusive for client deployments; sidecars are too invasive. |
| D5 | **Cloud providers (AWS, GCP, Azure) are Tier-1 targets — not data platforms (Snowflake, Databricks, Fabric)** | Luan (answering Victor) | Cloud providers natively emit OTel; data platforms (Fabric, Databricks) do not emit readable OTel today. |
| D6 | **Connectors will be written in Go (strong preference; not yet a final ADR)** | Luan (based on Caio's research) | Go has more mature OTel library support than Rust as of the research date. Final ADR to be written this week. |
| D7 | **Human-in-the-loop gating is tiered by confidence and change-type cluster** | Luan + Lucas + Ruan | Low-impact changes: fully automatic. Medium: semi-automatic. Critical changes (e.g., cluster autopilot): require multi-person approval (e.g., engineer + SRE). Trust layer grows over time. |
| D8 | **Auto-healing is out of scope for the MVP** | Luan | Explicitly flagged as scope creep to avoid. Focus is on the initial detection and diagnosis layers first. |
| D9 | **Elasticsearch is ruled out in favor of ClickHouse** | Luan | Elastic's new license can charge projects that publish open-source. ClickHouse is fully open-source-friendly, SQL-native, OTel-native, and supports BM25 textual search. |
| D10 | **Three synthetic generator implementations will be built in parallel (Python, Go, Rust)** | Luan | Builds cross-language understanding and allows pods to teach each other. |
| D11 | **N8N is not used for agent orchestration** | Luan | N8N is for component/process orchestration across applications. Agent orchestration (CrewAI/LangGraph/Agno) is a separate concern. N8N may still be used for broader component wiring. |
| D12 | **ADRs to be delivered by end of this week** | Luan | At minimum: Go-as-connector-language ADR and connector model ADR. |
| D13 | **EU AI Act / agent traceability is long-term important, not Day 1 mandatory** | Luan | Team will read the Discord markdown file on EU regulation constraints before next session. Compliance matters but should not block the MVP. |

---

## Action Items

| # | Action | Owner | Deadline | Priority |
|---|--------|-------|----------|----------|
| A1 | **Build synthetic OTel data generator** — CLI tool with flags (`--azure`, `--gcp`, `--databricks`) mapping to `otelgen-AzureMonitor`, `otelgen-CloudWatch`, `otelgen-CloudMonitoring`. Start with one cloud (GCP recommended; team to confirm). Three implementations: Python, Go, Rust across different pods. | Victor Urquiola (coordinate) + pods TBD | End of week (Wed–Fri) | Critical |
| A2 | **Deploy ClickStack (ClickHouse + HyperDX)** — Use Railway (Luan to grant access) and/or create a Dockerfile so every member can spin up the stack locally. Goal: shared deployed instance + local dev option. | Adilson (lead) | End of week | Critical |
| A3 | **Design and document the connector model** — Define the Go connector architecture (input: OTel from cloud provider; output: RAW table write in ClickStack). Finalize Go vs Rust decision as an ADR. | Caio Reis + Adilson (pod TBD) | End of week | Critical |
| A4 | **Write ADRs** — At minimum: (a) Go as connector language, (b) connector model (polling, non-sidecar). Additional ADRs as identified during brainstorming. Commit to repository. | All (pods) | End of week (Wed–Fri) | High |
| A5 | **Add all crew members to the GitHub repository** — Luan to collect GitHub usernames and grant access. | Luan Moreno | ASAP (next day) | High |
| A6 | **Read EU AI Act / agent traceability document** — The markdown file shared in Discord covers EU regulation constraints on agent observability and traceability. Read before next session. | All crew members | Before next meeting | Medium |
| A7 | **Confirm which cloud to start with for the synthetic generator** — Team to align in Discord (Luan suggests GCP). | Victor Urquiola (coordinate) | Before work begins | Medium |
| A8 | **Begin brainstorming agent orchestration framework** — Research and form opinions on CrewAI vs LangGraph vs Agno ahead of the dedicated decision meeting. Share findings in Discord. | All | Before next meeting | Medium |
| A9 | **First end-to-end proof of concept** — Synthetic generator writes OTel data (CloudWatch or GCP) into ClickStack; use Claude Code to connect to ClickStack, read the OTel, and return insights. This is the first concrete milestone Luan wants to see. | All (collaborative) | Next meeting | High |

---

## Open Questions

| # | Question | Blocker? | Follow-up |
|---|----------|----------|-----------|
| Q1 | **Which agent orchestration framework — CrewAI, LangGraph, or Agno?** | Yes — blocks agent layer design | Dedicated decision meeting scheduled (not this one). Team to research and bring opinions. |
| Q2 | **Which cloud do we start with for the synthetic generator?** — Luan suggests GCP; team decides. | Yes — blocks A1 | Align in Discord this week. |
| Q3 | **Go vs Rust — final confirmed language for connectors?** | Yes — blocks A3 and A4 | Go is strongly preferred based on OTel maturity. ADR to be finalized this week. |
| Q4 | **Where do contracts live — between architectural tiers or between pods?** | No — design-time concern | Caio raised this explicitly. To be resolved when component interfaces are defined. |
| Q5 | **What is the exact pod assignment for the three weekly priorities?** — Who works on generator, who on infra, who on connectors? | Yes — blocks execution | Victor (captain) to coordinate assignments this week. |
| Q6 | **Agno in production — does it have a self-hosted / on-prem option?** | No | Luan noted he has not used Agno in production; needs verification. |
| Q7 | **ClickHouse native integration with CrewAI / LangGraph / Agno — which ones have it out of the box?** | No — can be bridged via MCP/adapters | Luan showed LangGraph has a ClickHouse adapter; CrewAI supports it via Langchain adapter; Agno status unclear. Confirm during framework decision meeting. |
| Q8 | **EU AI Act compliance scope for Day 1 vs later releases?** | No | Luan confirmed it is long-term important but not blocking MVP. To be revisited after the team reads the Discord document. |

---

## Key Insights

- **Recall / memory is the hardest and most critical component.** Luan stated this explicitly and repeatedly: the ability to retrieve the right historical telemetry context from ClickStack at the right moment — progressive disclosure — is what separates a useful agent from a hallucinating one. Solving memory and context correctly is the difference between a valuable product and noise. This was also called out in the Apex crew for the same reason.

- **Build end-to-end first to get a baseline.** Without a working V1 — even a basic one — the team has no baseline to judge architectural decisions. Luan's principle: it is faster to build, observe, and refactor than to spend months in design without data. "If I don't see it end-to-end, I don't have a product."

- **Connector, not sidecar.** The connector model polls cloud APIs on a schedule (every 5, 15, or 20 minutes) and writes to ClickStack RAW. This is intentionally non-real-time and non-intrusive for client environments. A sidecar model would require embedding into the client's infrastructure — unacceptable for a commercial observability product.

- **Clouds emit OTel natively; data platforms do not.** This is the strategic reason for starting with AWS/GCP/Azure rather than Snowflake, Databricks, or Fabric. Cloud providers instrument everything they run (including Cloud Composer DAGs, Kubernetes, S3, Dataproc) and emit standard OTel. Fabric and Databricks telemetry is non-standard and difficult to parse consistently.

- **Trust layer reduces human-in-the-loop over time.** The system is not designed to always require human approval. As Sentinel accumulates a track record of correct diagnoses and safe remediations, the confidence thresholds for automatic action lower, and the required approval tier drops. The architecture is designed to grow in autonomy, not to be permanently gated.

- **Adversarial / fractal validation is structural.** The Auditor tier exists specifically to challenge the Healer's recommendations before they are executed — analogous to a senior engineer reviewing a mid-level engineer's work. This is not a logging layer; it is an active validation agent that checks blast radius and historical precedent before approval.

- **The agent frameworks (CrewAI, LangGraph, Agno) are LLM-orchestration layers only.** They do not replace N8N for general process orchestration, nor do they replace Go connectors for data ingestion. Each layer has a distinct role; conflating them is an anti-pattern Luan explicitly corrected during the meeting.

- **ClickHouse was chosen for strategic, not just technical, reasons.** Open-source licensing (no Elastic-style gotchas), SQL-native query model, native OTel support, BM25 textual search, MCP-compatibility, and proven scale (Alibaba/Colome) all contributed. HyperDX provides the UI layer that ClickHouse previously lacked.

---

## Data Engineering Context

### 4-Tier Agent Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  TIER 1 — DETECTORS                                         │
│  Groups of agents / connectors, organized by cloud:        │
│  AWS | GCP | Azure | Databricks | Fabric                   │
│  All implement a shared generic interface / base class.    │
│  Each cloud chunk may contain sub-agents (e.g., a Glue     │
│  investigator, an S3 analyzer) within the same group.      │
└────────────────────┬────────────────────────────────────────┘
                     │ writes diagnosis candidates
┌────────────────────▼────────────────────────────────────────┐
│  TIER 2 — DIAGNOSER (Reasoning)                             │
│  Diagnoses pipeline problems (Spark shuffle, partition      │
│  issues, Dataproc anomalies, etc.). Ranks findings.        │
│  Adversarial sub-agent validates the diagnosis             │
│  ("blast radius" check before promoting upstream).         │
└────────────────────┬────────────────────────────────────────┘
                     │ promotes validated diagnoses
┌────────────────────▼────────────────────────────────────────┐
│  TIER 3 — HEALER                                            │
│  Suggests or applies remediations.                         │
│  Tiered by confidence + change-type cluster:               │
│    Auto → Semi-auto → Requires approval (engineer + SRE)   │
│  Trust layer grows over time → fewer human gates needed.   │
└────────────────────┬────────────────────────────────────────┘
                     │ recommendation for audit
┌────────────────────▼────────────────────────────────────────┐
│  TIER 4 — AUDITOR (Adversarial Validation)                  │
│  Independent agent validates the Healer's recommendation.  │
│  Checks: is this diagnosis correct? Is this fix safe?      │
│  Has historical precedent? Blast radius acceptable?        │
│  Analogy: senior reviewing mid-level reviewing junior.     │
└─────────────────────────────────────────────────────────────┘

All tiers share access to the RECALL SERVICE (memory layer):
  - get_raw_data tool → ClickHouse RAW table
  - get_historical_info tool → past diagnoses / resolutions
  - Semantic (RAG) + BM25 textual retrieval
  - Critical: progressive disclosure — right context, right moment
```

### Data Flow

```
Cloud Provider
(Azure Monitor / AWS CloudWatch / GCP Cloud Monitoring)
        │
        │  native OTel emission
        ▼
Go Connector (polling — every 5 / 15 / 20 min)
        │
        │  writes raw OTel (JSON or gRPC)
        ▼
ClickStack RAW table (ClickHouse)
        │
        ├──► HyperDX UI (human visibility)
        │
        ▼
Detector agents poll RAW table
        │
        │  via MCP tools (get_raw_data, get_historical_info)
        ▼
Detector → Diagnoser → Healer → Auditor
(each tier writes its state back to ClickHouse — event-sourcing style)
        │
        ▼
Recall Service (reads ClickHouse; serves context to all agents)
        │
        ▼
Agent Orchestration Framework (CrewAI / LangGraph / Agno — TBD)
manages agent sequencing, tool calls, parallelism, inter-agent messaging
```

### Full Tech Stack

| Layer | Technology | Status | Notes |
|-------|------------|--------|-------|
| Telemetry storage | **ClickHouse** (via ClickStack) | Decided | OTel-native, SQL-native, BM25 search, fully open-source |
| Observability UI | **HyperDX** | Decided | Part of ClickStack; replaces Grafana in this stack |
| OTel collector / ingest UI | **ClickStack collector** | Decided | Bundled with ClickStack |
| Cloud connectors | **Go** | Strong preference (ADR pending) | More mature OTel SDK than Rust; polling model |
| Agent orchestration | **CrewAI / LangGraph / Agno** | Deferred — TBD | Decision in a future meeting |
| Memory / recall | **Custom service on ClickHouse** | Planned | RAG (semantic) + BM25; exposed via MCP tools |
| LLM access from agents | **MCP tools** | Planned | e.g., `get_raw_data`, `get_historical_info` |
| Component orchestration | **N8N** (optional) | Under consideration | For process-level wiring only; NOT agent orchestration |
| Infrastructure hosting | **Railway** + Docker | Planned | Railway for shared cloud instance; Docker for local dev |
| Connector runtime model | **Polling connector** (not sidecar) | Decided | Non-intrusive; no embedding in client environments |

### Synthetic OTel Data Generator Spec

**Purpose:** Provide a data source before real cloud connectors are built; enables end-to-end testing of the ClickStack ingestion and the agent layers from day one.

**Interface:** CLI with provider flags

```
otelgen --gcp        # generates GCP Cloud Monitoring OTel
otelgen --aws        # generates AWS CloudWatch OTel
otelgen --azure      # generates Azure Monitor OTel
otelgen --databricks # generates Databricks OTel (lower priority — no native OTel)
```

**Implementations:** Three parallel builds across pods — Python, Go, and Rust — to compare language ergonomics and cross-teach the team.

**Output:** Writes synthetic OTel payloads (logs, traces, metrics) into ClickStack RAW table.

**Starting cloud:** GCP recommended by Luan; team to confirm in Discord.

**First milestone target:** Synthetic generator writes data → ClickStack → Claude Code reads ClickStack and returns insights on the OTel. This is Luan's stated definition of "step one."

---

## Jeff DeVerter Session Reflections (Opening Discussion)

The meeting opened with team reflections on the prior Jeff DeVerter session (held May 14, 2026). Key themes:

- Caio: Impressed by how Jeff's answers to complex questions were fully formed and instantly delivered — a mark of deep, lived experience. Motivated to develop the same depth over the coming year.
- Ruan: Struck by Jeff's communication skill and the ability to hold attention. Also highlighted Jeff's weekly Claude Code self-improvement ritual: pause each week, ask "what did I do, what can I improve, how do I get myself out of the loop?" — a habit Ruan wants to adopt.
- Lucas: Appreciated Jeff's calm, direct communication style and the mindset/behavioral lessons (how to carry yourself, how to organize work).
- Adilson (not present at the Jeff session; Luan shared the transcript with him during this meeting).
- Luan: Called it a "lucky" exchange — he provided technical depth to Jeff; Jeff provided leadership and communication coaching in return.
