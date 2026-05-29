# DEFINE: OtelGen Fidelity & Contract Upgrade

> Align the OtelGen generator with the May 26 meeting decisions and raise telemetry realism in one coordinated change: gRPC transport, GCP-faithful output, versioned + machine-readable contracts, correlated traces, correct volume semantics, and a scale-surge anomaly.

## Metadata

| Attribute | Value |
|-----------|-------|
| **Feature** | OTELGEN_FIDELITY_UPGRADE |
| **Date** | 2026-05-28 |
| **Author** | define-agent |
| **Status** | Ready for Design |
| **Clarity Score** | 15/15 |

---

## Problem Statement

The OtelGen generator (Pod 1) works end-to-end but diverges from the decisions made in the May 26 Weekly Sync and lacks the realism the Phase 2 Crew will depend on. Specifically: the default OTLP transport is HTTP/4318 instead of the agreed gRPC/4317; the GCP telemetry shape is hand-invented rather than GCP-faithful (the "garbage-in/garbage-out" risk Luan and Caio flagged); inter-pod contracts are neither versioned nor published in a machine-readable form; the `--rate`/`base_rate` volume controls are effectively dead; traces are not causally correlated across the component graph; and there is no scale-surge anomaly to reproduce the canonical Black-Friday scenario. These gaps block Pod 2's Collector contract and weaken the data the Diagnoser will reason over.

---

## Target Users

| User | Role | Pain Point |
|------|------|------------|
| Pod 2 (Alex, Victor, Ruan) | OTel Collector builders | No versioned, machine-readable contract describing what they will receive; wrong port assumption (HTTP/4318 vs gRPC/4317) blocks receiver config |
| Pod 3 / Phase 2 Crew | Infra + analysis (Rafael, Adilson; future agents) | Telemetry is not GCP-faithful and traces are not causally connected, undermining anomaly detection and root-cause reasoning |
| Pod 1 (Vinícius, Caio) | Generator owners | `--rate` is dead config; per-tick volume is unrealistic; cannot demo the Black-Friday surge scenario; contract drift risk against Pod 3's schema |

---

## Goals

| Priority | Goal |
|----------|------|
| **MUST** | Default OTLP transport is gRPC on port 4317 (HTTP remains selectable) |
| **MUST** | GCP provider profile + emitted metrics use real OTel/GCP conventions (research-grounded), with a committed golden fixture |
| **MUST** | Every contract YAML carries a validated `version:` field, and a machine-readable JSON Schema of the OTLP output shape is published and CI-validated |
| **MUST** | A single tick produces causally-connected traces (one trace per pipeline run, root at source components, children sharing trace_id + parent_span_id) following `depends_on` |
| **MUST** | Per-tick emission volume is proportional to `base_rate * step` and capped by `--rate`; both are demonstrably honored |
| **SHOULD** | `traffic_surge` and `pod_autoscale` injectors exist with a Black-Friday scenario YAML reproducing the 30→200 replica surge |
| **SHOULD** | The direct→ClickHouse path is demoted to a dev-only path with a non-canonical warning; README documents Pod-3 ownership of the CH schema |
| **COULD** | `--dry-run` validates contracts and estimates signal counts without exporting |

---

## Success Criteria

- [ ] With no transport flags, the generator builds gRPC OTLP exporters targeting `:4317`; a unit test asserts gRPC exporter classes are instantiated.
- [ ] `provider_profiles/gcp.yaml` uses real GCP resource-detector keys (`cloud.provider`, `cloud.platform`, `cloud.region`, `cloud.account.id`, `gcp.*`, `k8s.*` as applicable); ≥1 real Cloud Monitoring metric descriptor is emitted per component type; a golden-fixture snapshot test passes.
- [ ] 100% of contract YAML files (`topology/`, `scenarios/`, `provider_profiles/`, `clickhouse_schema.yaml`) contain a `version:` field; loading a file without one fails validation with a clear error.
- [ ] A JSON Schema describing the OTLP resource/attribute/signal output is committed under `contract/` and a test validates a generated sample against it (0 violations).
- [ ] For a single backfill tick, a generated dataset contains traces where ≥1 trace_id spans ≥2 components and child spans reference a valid parent_span_id consistent with `depends_on` (verified by a test).
- [ ] Two runs differing only in `base_rate` (or `--rate`) produce measurably different signal counts in the expected proportion (±10%); `--rate` caps total events/sec.
- [ ] Running the `black_friday` scenario produces a measurable emission-volume increase on the targeted component and a rising replica/instance-count metric series during the surge window (verified by a test).
- [ ] The `direct` delivery path logs a WARNING that it is non-canonical; README states the ClickHouse table schema is owned by Pod 3.
- [ ] `--dry-run` exits 0 without exporting, printing per-signal estimated counts (if implemented; COULD).
- [ ] All existing and new unit/integration tests pass; `ruff check src/ tests/` is clean.

---

## Acceptance Tests

| ID | Scenario | Given | When | Then |
|----|----------|-------|------|------|
| AT-001 | gRPC default transport | No `--otlp-protocol`/`--otlp-endpoint` flags | The generator builds its exporter | It uses gRPC and targets port 4317 |
| AT-002 | HTTP still selectable | `--otlp-protocol http/protobuf --otlp-endpoint http://localhost:4318` | The generator runs | It exports over HTTP to 4318 (no regression) |
| AT-003 | GCP-faithful resource attrs | GCP profile + a compute component | A signal is generated | Its resource attributes match the researched GCP/OTel convention keys, not the old invented keys |
| AT-004 | Real metric descriptor | GCP profile + pubsub component | Metrics are generated | At least one metric uses a real Cloud Monitoring descriptor name for that service |
| AT-005 | Golden fixture stable | A fixed `--seed` + `baseline` scenario | Output is compared to the committed golden fixture | They match (snapshot test passes) |
| AT-006 | Contract version required | A contract YAML with no `version:` | `load_contract` runs | It raises a validation error naming the missing field |
| AT-007 | Output validates vs JSON Schema | A generated OTLP sample | Validated against the published JSON Schema | 0 schema violations |
| AT-008 | Trace correlation | `depends_on` chain etl→spark→gcs | One tick is generated | A single trace_id links the three with correct parent/child span references |
| AT-009 | Volume proportional to rate | Two configs differing only in `base_rate`/`--rate` | Both run for the same window | Signal counts differ in the expected proportion; `--rate` caps throughput |
| AT-010 | Black-Friday surge | `black_friday` scenario active | Backfill covers the surge window | Targeted component's volume rises and a replica-count metric increases over the window, returning to baseline after |
| AT-011 | Direct path warning | `--delivery direct` | The run starts | A WARNING is logged that direct delivery is non-canonical (dev-only) |
| AT-012 | Dry run (COULD) | `--dry-run` | The generator runs | It validates contracts, prints estimated counts, exports nothing, exits 0 |

---

## Out of Scope

- Building, configuring, or operating the OTel Collector (Pod 2) or ClickStack/ClickHouse (Pod 3).
- AWS, Azure, and Databricks provider profiles (GCP-first per meeting D2; additive later).
- Full GCP Cloud Monitoring metric-descriptor coverage (a representative subset only).
- Deep reconciliation of `clickhouse_schema.yaml` with the real ClickStack tables (Pod 3 owns that schema).
- Any detection, diagnosis, healing, or auditing logic (the Phase 2 Crew).
- Capturing a real live-GCP OTLP sample this round (research-grounded now; real-sample verification is a fast-follow).
- Splitting the work across multiple PRs (this is a single coordinated change by explicit user constraint).

---

## Constraints

| Type | Constraint | Impact |
|------|------------|--------|
| Process | Single coordinated change, not separate PRs | All 8 items land together on one feature branch / PR |
| Scope | Collector + ClickStack out of scope | Changes confined to `src/otelgen/` and `contract/`; the Pod 1→2 boundary is the only external contract touched |
| Technical | Break-freely allowed — no downstream consumers yet | New defaults (gRPC/4317), volume semantics, and trace shape may change output; tests updated to new behavior |
| Technical | GCP fidelity grounded in official conventions, not a live tenant | Profile is "research-grounded / unverified"; flagged for later reconciliation |
| Technical | Existing config-driven architecture must be preserved | New behavior should remain YAML/contract-driven where possible (injector registry, provider profiles, schema) |
| Process | Protected `main`; work via feature branch + PR (D12) | Merge gated through Luan |
| Resource | Python generator stays containerized; no cloud IaC | No new infrastructure |

---

## Technical Context

> Essential context for Design phase - prevents misplaced files and missed infrastructure needs.

| Aspect | Value | Notes |
|--------|-------|-------|
| **Deployment Location** | `src/otelgen/` (signals, scenarios, exporters, contract, config, cli) + `contract/` YAML + new `contract/schema/` for the published JSON Schema | Generator package and its contract directory |
| **KB Domains** | OpenTelemetry semantic conventions, GCP Cloud Monitoring + resource detection, OTLP gRPC transport, JSON Schema | Patterns to consult for fidelity + contract work |
| **IaC Impact** | None | No infra; `docker-compose.yaml` may need a 4317 note but no new resources |

**Why This Matters:**

- **Location** → All changes are in the generator package and contract dir; nothing belongs in Collector/ClickStack territory.
- **KB Domains** → GCP/OTel conventions are the authoritative spec for the fidelity work; JSON Schema governs the published contract.
- **IaC Impact** → No "works locally" infra surprises; the generator is already containerized.

---

## Data Contract

> This feature defines the Pod 1 → Pod 2 producer contract (the OTLP output shape).

### Source Inventory
| Source | Type | Volume | Freshness | Owner |
|--------|------|--------|-----------|-------|
| OtelGen (synthetic) | OTLP gRPC emitter | Configurable: `base_rate * step`, capped by `--rate` (default 200 ev/s) | Backfill (historical window) + stream (real-time, wall-clock paced) | Pod 1 |

### Schema Contract (canonical signal → published JSON Schema)
| Element | Type | Constraints | PII? |
|---------|------|-------------|------|
| Resource attributes | map<string,string> | Must include researched GCP/OTel keys + `sentinel.synthetic`, `sentinel.scenario`, `sentinel.run_id`; `version` of contract recorded | No |
| LogSignal | record | `time_unix_nano:int`, `severity_*`, `service_name`, `body`, `trace_id?`, `span_id?`, attrs | No |
| SpanSignal | record | `trace_id`, `span_id`, `parent_span_id?` (now populated for correlation), timings, `status_code` | No |
| MetricSignal | record | `time_unix_nano`, real descriptor `name`, `type∈{gauge,sum}`, `value`, attrs | No |

### Freshness SLAs
| Layer | Target | Measurement |
|-------|--------|-------------|
| Stream mode | Emits at real-time pace (per `--step`) | Wall-clock tick interval |
| Backfill mode | Covers `[now - window, now)` at `--step` granularity | Tick timestamps |

### Completeness Metrics
- 0 contract YAML files without a `version:` field.
- 0 JSON Schema violations on a generated sample.
- ≥1 multi-component trace per pipeline run.

### Lineage Requirements
- Trace tree mirrors the topology `depends_on` graph (root → children).
- `sentinel.run_id` groups all signals from a single invocation.

---

## Assumptions

| ID | Assumption | If Wrong, Impact | Validated? |
|----|------------|------------------|------------|
| A-001 | Researched GCP/OTel conventions are close enough to real GCP output to be useful before a live sample exists | Golden fixture would need rework once a real capture lands (planned fast-follow) | [ ] |
| A-002 | No downstream consumer depends on current output shape/defaults | A breaking change would disrupt a consumer (none known; Pod 2 unbuilt) | [x] |
| A-003 | ClickStack/Collector accept standard OTLP gRPC on 4317 (per meeting D4) | Transport default would need revisiting | [x] |
| A-004 | A representative metric subset is sufficient for Pod 2/Crew validation | Would need broader descriptor coverage | [ ] |
| A-005 | `opentelemetry-sdk`/exporter versions in `pyproject.toml` support the gRPC exporters and explicit timestamps already used | Dependency bump needed | [ ] |

**Note:** Validate A-001, A-004, A-005 during/just before DESIGN.

---

## Clarity Score Breakdown

| Element | Score (0-3) | Notes |
|---------|-------------|-------|
| Problem | 3 | Specific, tied to concrete code gaps and meeting decisions |
| Users | 3 | Three named pods with distinct pain points |
| Goals | 3 | Prioritized MUST/SHOULD/COULD across all 8 items |
| Success | 3 | Measurable, testable criteria with numbers and fixtures |
| Scope | 3 | Explicit in/out boundaries; Collector + ClickStack excluded |
| **Total** | **15/15** | Derived from a pre-validated BRAINSTORM with locked decisions |

**Minimum to proceed: 12/15** ✅

---

## Open Questions

None blocking — ready for Design. Items to confirm during DESIGN (non-blocking):
- Exact list of real GCP metric descriptors per component type (research output to be reviewed).
- Whether `--rate` caps globally or per component (lean: global events/sec cap).
- Whether the published contract artifact is JSON Schema only or also a sample payload alongside it.

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-05-28 | define-agent | Initial version extracted from BRAINSTORM_OTELGEN_FIDELITY_UPGRADE.md |

---

## Next Step

**Ready for:** `/design .claude/sdd/features/DEFINE_OTELGEN_FIDELITY_UPGRADE.md`
