# Feature Specification: OTel Synthetic Data Generator

**Feature Branch**: `001-otel-data-generator`

**Created**: 2026-05-25

**Status**: Draft

**Input**: User description: "Create the OTel data generator mentioned in both the 2026-05-19 weekly sync (Crew B: Sentinel) and the 2026-05-25 brainstorming sync 02."

## Context & Motivation

Sentinel is an autonomous, AI-agent-based observability platform that detects, diagnoses, and (eventually) heals anomalies in data pipelines. The platform depends on a telemetry store fed by cloud connectors that do not exist yet.

The OTel Synthetic Data Generator unblocks the entire team by producing realistic OpenTelemetry telemetry (logs, metrics, traces) on demand, so the storage layer and the agent tiers (Detector → Diagnoser → Healer → Auditor) can be built, tested, and demonstrated end-to-end **before** any real cloud connector is written. It is explicitly the team's "step one": generator → telemetry store → an agent reads the data and returns insights.

## Clarifications

### Session 2026-05-25

- Q: How should the generator deliver telemetry into the store (OTLP via collector vs. direct write)? → A: Support both — OTLP to the OTel Collector by default, with direct write into the store (ClickHouse) as an optional mode.
- Q: How should the generator handle its run lifecycle and timestamps? → A: Support both — bounded historical backfill (default) and continuous real-time streaming, selectable via flags.
- Q: How should synthetic records be tagged so they are distinguishable from real telemetry? → A: Dedicated OTel resource attributes — `sentinel.synthetic=true`, plus `sentinel.scenario` and `sentinel.run_id`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Populate the telemetry store with synthetic OTel data (Priority: P1)

A Sentinel engineer runs a single command to generate a stream of synthetic OpenTelemetry data (logs, metrics, and traces) that lands in the project's telemetry store, ready to be queried by humans (via the observability UI) and by the agent pipeline.

**Why this priority**: This is the foundational capability and the team's defined first milestone. Without a data source, neither the storage layer nor any agent tier can be validated end-to-end. Every other story depends on this one.

**Independent Test**: Run the generator against a reachable telemetry store with default settings; confirm that synthetic logs, metrics, and traces appear in the store and are queryable, with no manual data shaping required.

**Acceptance Scenarios**:

1. **Given** a reachable, empty telemetry store, **When** the engineer runs the generator with default settings, **Then** synthetic logs, metrics, and traces are written to the store and are immediately queryable.
2. **Given** a completed generation run, **When** the engineer queries the store, **Then** every emitted record conforms to the OpenTelemetry data model and is clearly identifiable as synthetic (not real production telemetry).
3. **Given** a generation run targeting all three signal types, **When** the run completes, **Then** the store contains coherent, correlated telemetry (e.g., traces whose spans reference services that also emit matching logs and metrics).

---

### User Story 2 - Generate anomalous pipeline scenarios for the agents to detect (Priority: P2)

A Sentinel engineer instructs the generator to inject realistic data-pipeline anomalies (e.g., a spike in failures, latency degradation, or a job that stops emitting) on top of a healthy baseline, so the Detector and Diagnoser agents have genuine problems to find and reason about.

**Why this priority**: Sentinel's core value is anomaly detection and diagnosis. A generator that only produces healthy data cannot exercise the product's reason for existing. Anomalous scenarios make the end-to-end demo meaningful, but a healthy baseline (Story 1) is still independently valuable for plumbing validation.

**Independent Test**: Run the generator with an anomaly scenario selected; confirm the store contains a clearly bounded healthy baseline followed by an injected anomaly, and that a human or agent inspecting the data can identify the anomaly window and affected component.

**Acceptance Scenarios**:

1. **Given** an anomaly scenario is selected, **When** the generator runs, **Then** the store contains a healthy baseline period plus a distinct anomaly period with telemetry consistent with the chosen failure type.
2. **Given** generated anomalous data, **When** an agent (or Claude Code) reads the store, **Then** it can locate the anomaly and identify the affected service/component and approximate time window.
3. **Given** a scenario catalog, **When** the engineer lists available scenarios, **Then** each scenario has a human-readable name and description of the anomaly it simulates.

---

### User Story 3 - Emulate a specific cloud provider's telemetry shape (Priority: P3)

A Sentinel engineer selects, via a command flag, which cloud provider's telemetry conventions the generated data should follow (e.g., resource names, service identifiers, and metric naming for that provider), so provider-specific detector logic can be developed and tested.

**Why this priority**: Detectors are organized by cloud provider, so provider-shaped data improves test fidelity. For v1 the only supported profile is **GCP (Google Cloud Monitoring)**; the provider-selection mechanism exists so AWS, Azure, and Databricks can be added later without redesign.

**Independent Test**: Run the generator with the GCP provider flag; confirm the emitted telemetry's resource and service attributes match GCP/Cloud Monitoring conventions. Run it with any other provider value; confirm it fails fast.

**Acceptance Scenarios**:

1. **Given** the GCP provider flag, **When** the generator runs, **Then** the emitted telemetry carries resource/service attributes consistent with GCP/Cloud Monitoring conventions.
2. **Given** an unsupported, not-yet-implemented, or misspelled provider flag, **When** the generator runs, **Then** it fails fast with a clear message listing the currently supported providers (GCP for v1).

---

### User Story 4 - Control volume, rate, and duration of generated data (Priority: P3)

A Sentinel engineer configures how much data is produced, how fast, and for how long, so the same tool supports quick smoke tests, demo-sized datasets, and higher-volume soak tests of the storage layer.

**Why this priority**: Useful for scaling and performance validation, but the default-sized run (Story 1) already delivers the core value.

**Independent Test**: Run the generator with different volume/rate/duration settings; confirm the resulting record counts and run durations match the requested configuration within a reasonable tolerance.

**Acceptance Scenarios**:

1. **Given** a requested volume and rate, **When** the generator runs, **Then** the number of emitted records and the run duration match the configuration within tolerance.
2. **Given** a fixed random seed, **When** the generator runs twice with identical settings, **Then** it produces equivalent data both times (reproducible runs).

---

### Edge Cases

- **Telemetry store unreachable**: The generator must fail fast with a clear, actionable error (connection target, likely cause) rather than silently dropping data or hanging indefinitely.
- **Partial write failure mid-run**: If the store becomes unavailable partway through, the generator must report how much data was successfully written and exit with a non-zero status.
- **Unsupported provider or scenario flag**: Fail fast and list valid options.
- **Zero or contradictory configuration** (e.g., duration 0, or rate 0 with a volume target): Validate inputs up front and reject with guidance.
- **Very high requested volume/rate**: The generator should apply or surface backpressure so it does not overwhelm the store or exhaust local resources unboundedly.
- **Clock/time alignment**: Generated timestamps must be internally consistent so that traces, logs, and metrics for the same simulated event correlate in time.
- **Distinguishing synthetic from real data**: Synthetic records must be tagged so they can be filtered out and never confused with real telemetry once connectors exist.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The generator MUST produce synthetic telemetry covering all three OpenTelemetry signal types — logs, metrics, and traces.
- **FR-002**: All emitted telemetry MUST conform to the OpenTelemetry data model so that it is accepted by an OTel-native telemetry store without transformation.
- **FR-003**: The generator MUST be operable as a command-line tool driven by flags/arguments (no code changes required to run a different scenario).
- **FR-004**: The generator MUST deliver generated telemetry into the telemetry store via two selectable paths: (a) **OTLP** to the OTel Collector (the default), and (b) **direct write** into the store (ClickHouse), bypassing the collector. Both paths MUST produce data conforming to the store's OTel-native schema so it is queryable by the observability UI and by the agent pipeline.
- **FR-005**: The generator MUST be able to produce a "healthy baseline" of telemetry representing a normally functioning data pipeline.
- **FR-006**: The generator MUST be able to inject anomalous scenarios on top of a healthy baseline so the agent tiers have realistic anomalies to detect and diagnose. v1 MUST include at minimum a catalog of: (a) a failure-rate spike, (b) latency degradation, and (c) a stalled/silent job that stops emitting telemetry. The catalog MUST be extensible with additional scenarios over time.
- **FR-007**: The generator MUST support two run modes, selectable via flags: (a) **bounded backfill** (the default) — generate telemetry across a specified historical time window and exit, with timestamps spanning that past window; and (b) **continuous real-time streaming** — emit telemetry at the current time, running until a duration/volume cap is reached or the process is stopped. Configuration MUST include the backfill window (for mode a), and emission rate plus a duration or volume cap (for mode b).
- **FR-008**: Every synthetic record MUST carry dedicated OpenTelemetry **resource attributes** that make it unambiguously identifiable and filterable: `sentinel.synthetic=true` (marks the record as generator-produced), `sentinel.scenario` (the scenario that produced it), and `sentinel.run_id` (a unique per-invocation identifier). These attributes MUST propagate to all three signal types.
- **FR-009**: The generator MUST support reproducible runs (e.g., via a fixed seed) so the same configuration yields equivalent data for repeatable tests and demos.
- **FR-010**: The generator MUST handle a missing or unreachable telemetry store gracefully — failing fast with an actionable error and a non-zero exit status.
- **FR-011**: The generator MUST emit telemetry with resource and service attributes representative of real data-pipeline components (e.g., orchestration jobs, compute clusters, storage services), so the data is realistic enough for detector/diagnoser development.
- **FR-012**: The generator MUST emulate **GCP (Google Cloud Monitoring)** telemetry conventions for v1. A provider-selection flag MUST exist so additional providers (AWS, Azure, Databricks) can be added later; for v1 only GCP is a supported value, and any other value MUST fail fast with a clear message.
- **FR-013**: The generator MUST simulate telemetry for a broad catalog of data-platform component types — at minimum: orchestration (scheduled/triggered pipeline jobs), compute (e.g., managed Spark / data-processing clusters), storage (object storage), container/cluster workloads (Kubernetes), and messaging/streaming. Each component type MUST emit signals appropriate to it (logs, metrics, and — where it participates in a request/processing flow — traces), so generated data resembles a realistic multi-component platform rather than a single pipeline.
- **FR-014**: The generator MUST provide clear run feedback (records emitted per signal type, target store, success/failure summary) so an operator can confirm what was produced.

### Key Entities *(include if feature involves data)*

- **Telemetry Signal**: A single unit of generated observability data — a log record, a metric data point, or a trace span. Each carries a timestamp, attributes, and an association to the emitting resource/service.
- **Provider Profile**: The set of conventions (resource naming, service identifiers, metric naming, attribute keys) that make generated telemetry resemble a given cloud provider's output.
- **Simulated Resource / Service**: A modeled data-pipeline component that "emits" telemetry (e.g., an orchestration job, a compute cluster, a storage service). Defines which entities appear in the generated data.
- **Scenario**: A named generation profile describing the behavior to simulate — a healthy baseline or a specific anomaly (e.g., rising failure rate, latency degradation, a silent/stalled job).
- **Run Configuration**: The user-supplied parameters for a single invocation — run mode (backfill or streaming), delivery path (OTLP or direct write), provider, scenario, backfill window or volume/rate/duration caps, seed, and target store.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A team member can produce queryable synthetic telemetry in the store with a single command and default settings in under 5 minutes from a clean checkout (assuming the store is already running).
- **SC-002**: 100% of emitted records are accepted by the telemetry store without rejection or schema errors across a full default run.
- **SC-003**: A default run produces correlated data across all three signal types, such that at least one trace can be tied to its corresponding logs and metrics by a shared identifier.
- **SC-004**: Using generated data, an agent (or Claude Code reading the store) can return at least one correct insight about the telemetry — and, when an anomaly scenario is used, correctly identify the affected component and time window. (This is the team's defined first end-to-end milestone.)
- **SC-005**: The generator can sustain a configurable emission rate and complete a higher-volume run (target volume set during planning) without manual intervention or exhausting local resources.
- **SC-006**: Two runs with identical configuration and a fixed seed produce equivalent datasets, enabling repeatable tests and demos.

## Assumptions

- **Telemetry store availability**: A telemetry store (the project's chosen OTel-native store) is deployed and reachable when the generator runs; standing up that store is a separate, parallel workstream and is out of scope here.
- **OpenTelemetry as the data contract**: OpenTelemetry is the fixed, project-wide telemetry standard; the generator targets the OTel data model rather than any proprietary format.
- **Delivery path**: The generator supports two delivery paths — OTLP to the OTel Collector (default) and direct write into the store (ClickHouse). OTLP keeps the generator decoupled from the store schema; direct write offers a dependency-light path when no collector is running. Both must yield identical, queryable OTel-native data.
- **Implementation language is a separate decision**: The team plans parallel implementations in multiple languages (Go first, then others) across different pods. Language choice is an implementation/planning concern and does not affect this specification's requirements.
- **GCP is the v1 provider**: v1 ships with a single, well-modeled GCP (Google Cloud Monitoring) provider profile; AWS, Azure, and Databricks are deferred but the design must not preclude them.
- **Reference telemetry shapes**: GCP/Cloud Monitoring telemetry conventions can be modeled from documented provider formats; the team's prior Azure Monitor format research carries over as a secondary reference for the eventual Azure profile.
- **Auto-healing and downstream agent behavior are out of scope**: The generator only produces and delivers data; it does not detect, diagnose, or remediate.

## Out of Scope

- Building real cloud connectors that poll live provider APIs (this generator is the stand-in until those exist).
- Deploying or operating the telemetry store / observability UI.
- Any detection, diagnosis, healing, or auditing logic (the agent tiers).
- Choosing or implementing the agent orchestration framework.
