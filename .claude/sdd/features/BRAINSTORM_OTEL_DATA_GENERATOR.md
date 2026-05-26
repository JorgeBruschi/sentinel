# BRAINSTORM: OTel Data Generator

> Exploratory session to clarify intent and approach before requirements capture

## Metadata

| Attribute | Value |
|-----------|-------|
| **Feature** | OTel Data Generator |
| **Date** | 2026-05-25 |
| **Author** | brainstorm-agent |
| **Status** | Ready for Define |

---

## Initial Idea

**Raw Input:** Build the OTel data generator described in the 2026-05-19 Crew B: Sentinel weekly sync and the 2026-05-25 brainstorming sync 02. A clarified spec already exists at `specs/001-otel-data-generator/spec.md`; this session focuses on the **implementation approach** (the *how*) that the spec deliberately left open.

**Context Gathered:**
- Greenfield repository — only `README.md` is committed; no `src/`, no Go/Python/Rust code yet.
- A complete, clarified spec exists (`specs/001-otel-data-generator/spec.md`) with locked scope decisions.
- Sentinel is the team's autonomous AI-agent observability platform; this generator is explicitly "step one": generator → telemetry store → an agent reads the data and returns insights.
- The telemetry store (ClickStack = ClickHouse + HyperDX) is a separate, parallel workstream (Adilson) and is assumed available.

**Spec decisions already locked (inputs, not re-litigated here):**
- GCP (Google Cloud Monitoring) is the only provider profile for v1; provider-selection mechanism kept extensible.
- Anomaly catalog required in v1: failure-rate spike, latency degradation, stalled/silent job — over a healthy baseline.
- Broad component catalog: orchestration, compute (managed Spark), storage (object storage), Kubernetes, messaging/streaming.
- Dual delivery: OTLP via collector (default) + direct ClickHouse write (optional). **Both paths are in v1.**
- Run modes: bounded historical backfill (default) + continuous real-time streaming.
- Synthetic tagging via resource attributes: `sentinel.synthetic=true`, `sentinel.scenario`, `sentinel.run_id`.

**Technical Context Observed (for Define):**

| Aspect | Observation | Implication |
|--------|-------------|-------------|
| Likely Location | `src/` (Python package) + `contract/` (shared YAML) + `Dockerfile` at repo root | New greenfield layout to establish |
| Relevant KB Domains | OpenTelemetry (SDK, data model), ClickHouse/ClickStack schema, GCP Cloud Monitoring conventions | Patterns to consult during design/build |
| IaC Patterns | None yet; team uses Docker + a shared cloud VM (8 GB RAM) | Generator must be containerized (Docker) |

---

## Discovery Questions & Answers

| # | Question | Answer | Impact |
|---|----------|--------|--------|
| 1 | What's the scope of this build — which implementation are we designing for? | **Python implementation now + a language-agnostic shared contract** so Go/Rust pods stay consistent | Diverges from the meetings' "Go first" default; Python is the first build. A shared contract artifact becomes a first-class deliverable. |
| 2 | How should the generator construct and emit OTel signals? | **OTel SDK + thin ClickHouse writer** | Signals built via the OpenTelemetry Python SDK (OTLP export comes free); direct-write is a separate thin exporter behind an interface. Guarantees spec-compliant OTel. |
| 3 | How should component topology and anomaly scenarios be defined? | **Declarative config (YAML/JSON)** interpreted by the engine | The config schema *is* the cross-language contract. Adding scenarios/components needs no code change. |
| 4 | (Constraint added mid-session) Packaging? | **The generator must be containerized (Docker)** | Dockerfile + compose snippet; config (YAML contract) mounted as a volume or baked in; runtime params via flags/env. |

**Minimum Questions:** 3 ✅ (4 asked)

---

## Sample Data Inventory

> Samples improve LLM/agent accuracy and generated-data fidelity through grounding.

| Type | Location | Count | Notes |
|------|----------|-------|-------|
| Input files | N/A | 0 | No reference GCP Cloud Monitoring OTel payloads collected yet |
| Output examples | N/A | 0 | No captured examples of expected store records |
| Ground truth | N/A | 0 | Exact ClickStack/ClickHouse OTel schema not yet captured |
| Related code | N/A | 0 | Greenfield repo |

**Grounding gap (flagged):** No samples available yet. The two highest-leverage grounding artifacts are:
1. **Reference GCP Cloud Monitoring telemetry shapes** (resource attributes, metric/log naming) — drives provider-profile realism.
2. **The exact ClickStack/ClickHouse OTel schema** — now a **hard v1 prerequisite**, since the direct-write path targets ClickHouse tables directly (and it's also useful for validating OTLP-ingested data).

**Recommendation:** Make "capture reference samples of (1) and (2)" the first task in the build phase. (2) is blocking for the direct-write exporter, so coordinate with the ClickStack infra owner (Adilson) early. Until then, model GCP conventions from public OpenTelemetry semantic-convention docs.

---

## Approaches Explored

### Approach A: Config-driven Python engine with pluggable exporters ⭐ Recommended

**Description:** A Python generator engine reads a declarative contract (`topology/*.yaml`, `scenarios/*.yaml`), builds the component topology, runs the selected scenario (baseline + optional anomaly), constructs correlated logs/metrics/traces via the OpenTelemetry SDK (stamped with `sentinel.*` resource attributes and a GCP provider profile), and emits them through an Exporter interface. v1 ships **both** exporters: OTLP (default path into the collector → ClickHouse) and a direct ClickHouse writer (optional bypass path). The same YAML contract is consumed by the future Go and Rust pods.

```text
                    ┌─────────────────────────────────────┐
  scenarios/*.yaml  │   Python Generator Engine           │
  topology/*.yaml   │  1. Load + validate declarative cfg │
  (shared contract) │  2. Build topology (components)     │
        ───────────▶│  3. Run scenario (baseline+anomaly) │
                    │  4. Build signals via OTel SDK      │
                    │     + sentinel.* resource attrs     │
                    │     + GCP provider profile          │
                    └──────────────┬──────────────────────┘
                                   │  Exporter interface
                        ┌──────────┴───────────┐
                        ▼                       ▼
                  OTLP exporter           ClickHouse writer
                  (v1 default)            (v1, direct/optional)
                        │                       │
                        ▼                       ▼
                  OTel Collector ─────────▶  ClickHouse  ◀──┘
                        (runs in / alongside container; ClickStack)
```

**Pros:**
- Spec-compliant OTel by construction (SDK owns the data model).
- Cross-language consistency via a shared *artifact* (YAML), not shared code.
- New scenarios/components added declaratively — no code change.
- Clean Exporter seam keeps OTLP and direct-write as independent, swappable implementations.
- Containerizes cleanly; config mounts as a volume.

**Cons:**
- Upfront YAML schema design effort.
- Declarative config can't express arbitrarily complex behaviors (mitigated by parameterized, non-Turing-complete scenarios).

**Why Recommended:** Matches all three discovery answers, satisfies the containerization constraint, and keeps the Go/Rust pods aligned. The Exporter interface cleanly accommodates both v1 delivery paths (OTLP + direct ClickHouse write).

---

### Approach B: Code-defined components & scenarios (Python plugins)

**Description:** Each component type and scenario is a Python class/plugin; behavior lives in code.

**Pros:**
- Maximum expressiveness for complex, stateful behaviors.

**Cons:**
- The "contract" degrades to prose/docs — Go/Rust pods can drift.
- Adding scenarios requires code changes and releases.
- Harder to validate consistency across languages.

---

### Approach C: OTLP-only, drop direct write entirely

**Description:** Same engine but the direct-ClickHouse path is removed entirely.

**Pros:**
- Simplest possible surface area.

**Cons:**
- Abandons a capability the team explicitly chose to keep (bypassing the collector for a dependency-light path). Rejected — the user confirmed direct write is required in v1.

---

## Data Engineering Context

### Source Systems
| Source | Type | Volume Estimate | Current Freshness |
|--------|------|-----------------|-------------------|
| (synthetic) | Generated OTel logs/metrics/traces | Configurable (set in planning) | Backfill (historical window) + streaming (real-time) |

### Data Flow Sketch
```text
[YAML contract] → [Python engine + OTel SDK] → [OTLP] → [OTel Collector] → [ClickHouse/ClickStack] → [HyperDX UI + Agent pipeline]
                                              └────────→ [direct ClickHouse write] ────────────────┘
```

### Key Data Questions Explored
| # | Question | Answer | Impact |
|---|----------|--------|--------|
| 1 | Expected data volume? | Configurable; concrete default deferred to planning | Affects rate-limiting defaults |
| 2 | Freshness model? | Backfill (default) + streaming | Two timestamp strategies in run-mode controller |
| 3 | Who consumes output? | HyperDX (humans) + Sentinel agents (Detector/Diagnoser) | Data must be realistic + correlated + filterable via `sentinel.*` |

---

## Selected Approach

| Attribute | Value |
|-----------|-------|
| **Chosen** | Approach A — Config-driven Python engine with pluggable exporters |
| **User Confirmation** | 2026-05-25 (architecture concept confirmed; "Yes, and also keep in mind that the generator must be containerized") |
| **Reasoning** | Aligns with all discovery answers (Python-first + shared contract, OTel SDK, declarative scenarios), satisfies containerization, fastest path to the end-to-end milestone, keeps pods consistent. |

---

## Key Decisions Made

| # | Decision | Rationale | Alternative Rejected |
|---|----------|-----------|----------------------|
| 1 | Python is the first implementation (not Go) | User (co-owner of the generator) chose to prototype in Python first | Go-first (the meeting default) — Go pod mirrors the shared contract later |
| 2 | A declarative YAML contract (`topology/` + `scenarios/`) is a first-class deliverable | Cross-language consistency via shared artifact, not shared code | Prose-only contract / code-defined scenarios |
| 3 | Build signals with the OpenTelemetry SDK behind an Exporter interface | OTel-compliance for free; OTLP default; clean seam for direct-write later | Hand-built payloads |
| 4 | Both delivery paths ship in v1: OTLP-via-collector (default) and direct ClickHouse write (optional) | User requires both; Exporter interface keeps them independent. Requires capturing the exact ClickStack/ClickHouse OTel schema as a v1 prerequisite | OTLP-only / deferring direct write |
| 5 | Generator ships as a Docker container | Team standard (Docker + shared 8 GB VM); reproducible runs for all members | Bare-metal/script-only distribution |

---

## Features Removed (YAGNI)

| Feature Suggested | Reason Removed | Can Add Later? |
|-------------------|----------------|----------------|
| AWS / Azure / Databricks provider profiles | Spec already scoped v1 to GCP only | Yes — provider-selection mechanism kept extensible |

**Explicitly KEPT in v1 (user declined to defer):**
- Direct ClickHouse write path (alongside OTLP default) — *direct-write deferral was reversed by the user after the YAGNI checkpoint*
- Real-time streaming mode (alongside backfill default)
- Rate-limiting / backpressure handling for high-volume runs
- Per-invocation anomaly scenarios (one scenario per run)

---

## Incremental Validations

| Section | Presented | User Feedback | Adjusted? |
|---------|-----------|---------------|-----------|
| Architecture concept (Approach A) | ✅ | "Yes" + added containerization constraint | Yes — added Docker packaging |
| Component breakdown + YAGNI | ✅ | Initially deferred direct ClickHouse writer, then reversed — both delivery paths kept in v1 | Yes — FR-004 dual delivery confirmed for v1 |

**Minimum Validations:** 2 ✅

---

## Suggested Requirements for /define

### Problem Statement (Draft)
Sentinel needs a containerized, config-driven tool that produces realistic, OTel-compliant synthetic telemetry (logs, metrics, traces) — including injectable pipeline anomalies — and lands it in ClickStack so the storage layer and agent tiers can be built and demonstrated end-to-end before any real cloud connector exists.

### Target Users (Draft)
| User | Pain Point |
|------|------------|
| Sentinel engineers (all pods) | No data source exists to validate the store or agents end-to-end |
| Detector/Diagnoser agents (downstream) | Need realistic, anomaly-bearing telemetry to detect and reason about |

### Success Criteria (Draft)
- [ ] One containerized command produces queryable, OTel-compliant synthetic telemetry in ClickStack (default backfill run) within minutes.
- [ ] Generated data is correlated across all three signal types and filterable via `sentinel.*` resource attributes.
- [ ] At least one anomaly scenario (spike / latency / stall) is detectable by an agent or Claude Code reading the store.
- [ ] The declarative YAML contract is documented and usable by a future Go/Rust pod without reading Python code.
- [ ] Reproducible runs via a fixed seed.

### Constraints Identified
- Must be containerized (Docker); runs on the shared 8 GB VM and locally.
- v1 provider profile = GCP only; both delivery paths in v1 (OTLP-via-collector default + direct ClickHouse write).
- OpenTelemetry is the fixed data contract; target ClickStack's OTel-native schema.
- Telemetry store availability is an external dependency (separate workstream).

### Out of Scope (Confirmed)
- Real cloud connectors polling live provider APIs.
- Deploying/operating ClickStack or HyperDX.
- Any detection/diagnosis/healing/auditing logic (the agent tiers).
- AWS/Azure/Databricks provider profiles (deferred).

---

## Session Summary

| Metric | Value |
|--------|-------|
| Questions Asked | 4 (3 discovery + 1 constraint) + sample-collection |
| Approaches Explored | 3 (A recommended) |
| Features Removed (YAGNI) | 1 deferred (non-GCP providers) |
| Validations Completed | 2 |
| Duration | ~1 session |

---

## Next Step

**Ready for:** `/define .claude/sdd/features/BRAINSTORM_OTEL_DATA_GENERATOR.md`

> Note: A clarified speckit spec also exists at `specs/001-otel-data-generator/spec.md`. The DEFINE phase should reconcile the two — in particular, carry forward this session's refinements: Python-first, the declarative YAML contract as a deliverable, and containerization. FR-004's dual delivery (OTLP default + direct ClickHouse write) stays fully in v1, so the spec needs no change there — but the exact ClickHouse schema is now a v1 build prerequisite.
