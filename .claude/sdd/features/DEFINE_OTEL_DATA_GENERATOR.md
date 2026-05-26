# DEFINE: OTel Data Generator

> A containerized, config-driven Python tool that produces realistic, OTel-compliant synthetic telemetry (logs, metrics, traces) — with injectable pipeline anomalies — and lands it in ClickStack so Sentinel's storage and agent layers can be built and demonstrated end-to-end before real cloud connectors exist.

## Metadata

| Attribute | Value |
|-----------|-------|
| **Feature** | OTel Data Generator |
| **Date** | 2026-05-25 |
| **Author** | define-agent |
| **Status** | Ready for Design |
| **Clarity Score** | 15/15 |

---

## Problem Statement

Sentinel's storage layer (ClickStack) and its agent tiers (Detector → Diagnoser → Healer → Auditor) cannot be built, tested, or demonstrated because no telemetry exists yet — the real cloud connectors that would feed it have not been written. Engineers have no data source to validate the end-to-end pipeline, and the agents have no realistic, anomaly-bearing telemetry to detect and reason about.

---

## Target Users

| User | Role | Pain Point |
|------|------|------------|
| Sentinel engineers (all pods) | Build/test the platform | No data source to validate the store or agents end-to-end; can't get a baseline without real telemetry |
| Go & Rust generator pods | Parallel implementations | Risk of building divergent generators with no shared definition of "correct" output |
| Detector/Diagnoser agents (downstream) | Consume telemetry | Need realistic, correlated, anomaly-bearing data to exercise detection/diagnosis |
| New team members | Onboarding | Need a one-command way to produce a working dataset locally |

---

## Goals

| Priority | Goal |
|----------|------|
| **MUST** | Produce OTel-compliant logs, metrics, and traces, correlated across signals, tagged as synthetic |
| **MUST** | Land data in ClickStack via two selectable paths: OTLP-to-collector (default) and direct ClickHouse write (optional) |
| **MUST** | Drive topology and scenarios from a declarative config (the cross-language contract); make the ClickHouse schema mapping a separate, editable config file |
| **MUST** | Inject the v1 anomaly catalog (failure-rate spike, latency degradation, stalled/silent job) over a healthy baseline |
| **MUST** | Ship as a Docker container runnable locally and on the shared VM |
| **MUST** | Emulate the GCP (Cloud Monitoring) provider profile |
| **SHOULD** | Support both run modes: bounded historical backfill (default) and continuous real-time streaming |
| **SHOULD** | Support reproducible runs via a fixed seed |
| **SHOULD** | Provide run reporting (per-signal counts, target, success/failure summary) and graceful failure on an unreachable store |
| **COULD** | Apply rate-limiting/backpressure for very-high-volume runs |

---

## Success Criteria

- [ ] A single `docker run` with default settings produces queryable, OTel-compliant synthetic telemetry in ClickStack within 5 minutes (store already running).
- [ ] 100% of emitted records are accepted by the store without schema/rejection errors across a full default run (both delivery paths).
- [ ] A default run yields correlation across all 3 signal types: ≥1 trace tied to its logs and metrics by a shared identifier.
- [ ] All synthetic records carry `sentinel.synthetic=true`, `sentinel.scenario`, and `sentinel.run_id`, and are filterable by these in the store.
- [ ] At least 1 anomaly scenario (spike / latency / stall) is locatable by an agent or Claude Code reading the store, identifying the affected component and time window.
- [ ] The same declarative YAML contract drives a run with no code changes; a Go/Rust pod can read it without reading Python.
- [ ] The ClickHouse schema mapping lives in an editable config file; changing a table or column name there changes the direct-write target with no code change.
- [ ] Two runs with identical config + fixed seed produce equivalent datasets.

---

## Acceptance Tests

| ID | Scenario | Given | When | Then |
|----|----------|-------|------|------|
| AT-001 | Default backfill, OTLP path | A reachable collector + ClickStack | Engineer runs the container with defaults | Synthetic logs/metrics/traces for a past window appear in ClickStack, queryable |
| AT-002 | Direct ClickHouse write | A reachable ClickHouse + schema config | Engineer runs with `--delivery=direct` | Records are written straight to the configured CH tables, conforming to the schema config |
| AT-003 | Schema reconfiguration | A renamed column/table in the schema config file | Engineer reruns direct-write mode | Generator targets the new names with no code change; no errors |
| AT-004 | Anomaly injection | A scenario file selecting "failure-rate spike" | Engineer runs the generator | Store shows a healthy baseline then a distinct spike window on the affected component |
| AT-005 | Correlation | A completed default run | Engineer queries one trace | Its spans, logs, and metrics share a correlating identifier |
| AT-006 | Synthetic tagging | A completed run | Engineer filters by `sentinel.synthetic=true` | Only generated records return; `sentinel.scenario` and `sentinel.run_id` are present |
| AT-007 | Streaming mode | Streaming mode + duration cap | Engineer runs with `--mode=stream` | Telemetry emits at ~now until the cap, then exits cleanly |
| AT-008 | Reproducibility | A fixed seed + identical config | Engineer runs twice | Both runs produce equivalent datasets |
| AT-009 | Store unreachable | No reachable collector/store | Engineer runs the generator | Fails fast with an actionable error and non-zero exit; no silent hang |
| AT-010 | Invalid provider | `--provider=aws` (not in v1) | Engineer runs the generator | Fails fast listing supported providers (GCP) |
| AT-011 | Invalid config | Malformed topology/scenario YAML | Engineer runs the generator | Validation error pinpointing the offending field; non-zero exit before any write |

---

## Out of Scope

- Real cloud connectors polling live provider APIs (this generator is the stand-in).
- Deploying or operating ClickStack / HyperDX / the OTel Collector.
- Any detection, diagnosis, healing, or auditing logic (the agent tiers).
- Choosing or implementing the agent orchestration framework.
- AWS / Azure / Databricks provider profiles (deferred; selection mechanism kept extensible).
- The Go and Rust implementations (this DEFINE covers the Python build + the shared contract they will consume).
- Guaranteeing the invented ClickHouse schema matches the real ClickStack schema — the schema is config-driven and will be reconciled once the real schema is captured from infra.

---

## Constraints

| Type | Constraint | Impact |
|------|------------|--------|
| Technical | OpenTelemetry is the fixed data contract; build signals via the OpenTelemetry Python SDK | Output is OTel-compliant by construction |
| Technical | Must be containerized (Docker) | Dockerfile + compose snippet; config mounted as a volume |
| Technical | ClickHouse schema is invented for now and MUST be defined in an editable config file | Direct-write target is data-driven; reconcile with real ClickStack schema later without code changes |
| Technical | v1 provider = GCP only; both delivery paths (OTLP default + direct write) in v1 | Two exporter implementations behind one interface |
| Technical | Declarative YAML contract is a first-class deliverable | Topology + scenarios consumed identically by Go/Rust pods |
| Dependency | Telemetry store (ClickStack) availability is a separate workstream (Adilson) | Generator assumes a reachable endpoint; not responsible for standing it up |
| Resource | Runs on a shared 8 GB RAM VM and on laptops | Default volumes must be modest; high-volume is opt-in |

---

## Technical Context

| Aspect | Value | Notes |
|--------|-------|-------|
| **Deployment Location** | `src/` (Python package, e.g. `otelgen/`) + `contract/` (shared YAML: `topology/`, `scenarios/`, `clickhouse_schema.yaml`, `provider_profiles/`) + `Dockerfile` + `docker-compose.yaml` at repo root | Greenfield layout to establish |
| **KB Domains** | OpenTelemetry (SDK + data model + semantic conventions), ClickHouse/ClickStack OTel schema, GCP Cloud Monitoring conventions | Patterns to consult in Design |
| **IaC Impact** | New: Dockerfile + compose for the generator. None for the store (external). | Container is the only new artifact to ship/run |

---

## Data Contract

> This feature *generates* telemetry and writes it to ClickStack. The schema below is **invented for v1** and lives in an editable config file (`contract/clickhouse_schema.yaml`); it can be replaced wholesale once the real ClickStack schema is captured, with no code changes.

### Source Inventory
| Source | Type | Volume | Freshness | Owner |
|--------|------|--------|-----------|-------|
| Synthetic generator | Generated OTel logs/metrics/traces | Configurable (modest default) | Backfill window (default) or real-time stream | This feature |

### Schema Contract (invented, config-driven)

Modeled loosely on ClickStack/HyperDX OTel tables. **Table and column names are overridable via `clickhouse_schema.yaml`.**

**`otel_logs`**
| Column | Type | Constraints | PII? |
|--------|------|-------------|------|
| Timestamp | DateTime64(9) | NOT NULL | No |
| TraceId | String | nullable | No |
| SpanId | String | nullable | No |
| SeverityText | LowCardinality(String) | | No |
| SeverityNumber | Int32 | | No |
| ServiceName | LowCardinality(String) | NOT NULL | No |
| Body | String | | No |
| ResourceAttributes | Map(String, String) | includes `sentinel.*` | No |
| LogAttributes | Map(String, String) | | No |

**`otel_traces`**
| Column | Type | Constraints | PII? |
|--------|------|-------------|------|
| Timestamp | DateTime64(9) | NOT NULL | No |
| TraceId | String | NOT NULL | No |
| SpanId | String | NOT NULL | No |
| ParentSpanId | String | nullable | No |
| SpanName | LowCardinality(String) | | No |
| ServiceName | LowCardinality(String) | NOT NULL | No |
| Duration | Int64 (ns) | | No |
| StatusCode | LowCardinality(String) | | No |
| SpanAttributes | Map(String, String) | | No |
| ResourceAttributes | Map(String, String) | includes `sentinel.*` | No |

**`otel_metrics`** (generic; one row per data point)
| Column | Type | Constraints | PII? |
|--------|------|-------------|------|
| Timestamp | DateTime64(9) | NOT NULL | No |
| MetricName | LowCardinality(String) | NOT NULL | No |
| MetricType | LowCardinality(String) | gauge/sum/histogram | No |
| Value | Float64 | | No |
| ServiceName | LowCardinality(String) | NOT NULL | No |
| Attributes | Map(String, String) | | No |
| ResourceAttributes | Map(String, String) | includes `sentinel.*` | No |

**Schema config shape (`contract/clickhouse_schema.yaml`)** — illustrative:
```yaml
tables:
  logs:    { name: otel_logs,    timestamp_col: Timestamp, service_col: ServiceName, resource_attrs_col: ResourceAttributes }
  traces:  { name: otel_traces,  timestamp_col: Timestamp, trace_id_col: TraceId,    span_id_col: SpanId }
  metrics: { name: otel_metrics, timestamp_col: Timestamp, name_col: MetricName,     value_col: Value }
# column mappings overridable; add/rename without code changes
```

### Synthetic Marker Attributes (resource-level, all signals)
| Attribute | Type | Meaning |
|-----------|------|---------|
| `sentinel.synthetic` | bool (`true`) | Marks the record as generator-produced |
| `sentinel.scenario` | string | The scenario that produced it (e.g., `baseline`, `failure_spike`) |
| `sentinel.run_id` | string | Unique per-invocation identifier |

### Freshness SLAs
| Layer | Target | Measurement |
|-------|--------|-------------|
| Backfill mode | Full window written before process exit | Run-report completion |
| Streaming mode | Emitted within seconds of "now" | Timestamp vs. wall clock |

### Completeness Metrics
- 100% of generated records accepted by the store (no rejects) per run.
- Zero records missing the `sentinel.*` resource attributes.
- Every trace's spans resolve to a consistent service in the topology.

### Lineage Requirements
- Each record traceable to its run via `sentinel.run_id` and to its scenario via `sentinel.scenario`.

---

## Assumptions

| ID | Assumption | If Wrong, Impact | Validated? |
|----|------------|------------------|------------|
| A-001 | A reachable ClickStack/OTel-collector endpoint is available at run time | Generator can't deliver; only dry-run/validation usable | [ ] |
| A-002 | The invented ClickHouse schema is close enough to bootstrap; real schema captured later | Direct-write needs a schema-config update (no code change by design) | [ ] |
| A-003 | The OpenTelemetry Python SDK can express GCP-shaped resource/service attributes adequately | May need custom attribute injection beyond SDK defaults | [ ] |
| A-004 | Modest default volume fits the 8 GB shared VM and laptops | Would need stricter default caps / mandatory rate-limiting | [ ] |
| A-005 | A declarative (non-Turing-complete) config can express the v1 topology + anomaly catalog | Some scenarios might need code-defined hooks | [ ] |

**Note:** A-001 and A-002 depend on the ClickStack infra workstream (Adilson) — coordinate early.

---

## Clarity Score Breakdown

| Element | Score (0-3) | Notes |
|---------|-------------|-------|
| Problem | 3 | Specific pain (no data source blocks store + agents), clear impact, named in two meetings + clarified spec |
| Users | 3 | Multiple personas with concrete pain points, including downstream agents and other-language pods |
| Goals | 3 | Prioritized MUST/SHOULD/COULD, all actionable |
| Success | 3 | Measurable, numbered, testable criteria mapped to acceptance tests |
| Scope | 3 | Explicit in/out boundaries; deferrals and dependencies named |
| **Total** | **15/15** | |

**Minimum to proceed: 12/15** ✅

---

## Open Questions

None blocking — ready for Design. To revisit during/after Design:
- Exact real ClickStack schema (captured from infra) to replace the invented config (A-002).
- Concrete default and max volume/rate numbers (tune in Design against the 8 GB VM).

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-05-25 | define-agent | Initial version from BRAINSTORM_OTEL_DATA_GENERATOR.md; ClickHouse schema invented + made config-driven per user direction |

---

## Next Step

**Ready for:** `/design .claude/sdd/features/DEFINE_OTEL_DATA_GENERATOR.md`
