# DESIGN: OTel Data Generator

> Technical design for implementing the OTel Data Generator

## Metadata

| Attribute | Value |
|-----------|-------|
| **Feature** | OTel Data Generator |
| **Date** | 2026-05-25 |
| **Author** | design-agent |
| **DEFINE** | [DEFINE_OTEL_DATA_GENERATOR.md](./DEFINE_OTEL_DATA_GENERATOR.md) |
| **Status** | Ready for Build |

---

## Architecture Overview

```text
┌──────────────────────────────────────────────────────────────────────────┐
│                         OTel Data Generator (Docker container)             │
│                                                                            │
│  CLI (flags + env)                                                         │
│      │  builds RunConfig (mode, delivery, provider, scenario, seed, …)     │
│      ▼                                                                      │
│  ConfigLoader ──reads──► contract/ (YAML)                                  │
│      │                    ├─ topology/*.yaml      (components + relations) │
│      │  validates (pydantic)  ├─ scenarios/*.yaml (baseline + anomalies)   │
│      │                    ├─ provider_profiles/gcp.yaml                    │
│      │                    └─ clickhouse_schema.yaml (editable mapping)     │
│      ▼                                                                      │
│  Topology ──► ScenarioEngine ──► SignalFactory ──► [canonical signals]     │
│  (graph)      (clock + anomaly    (OTel-shaped     LogSignal / MetricSignal│
│               injectors)           build + attrs)   / SpanSignal           │
│                   ▲                     │                                   │
│              RunModeClock          stamps resource attrs:                   │
│           (backfill | stream)      provider profile + sentinel.*           │
│                                         │                                   │
│                                         ▼                                   │
│                                  Exporter (ABC)                            │
│                          ┌──────────────┴───────────────┐                  │
│                          ▼                              ▼                   │
│                   OTLPExporter                   ClickHouseExporter         │
│                   (default)                      (--delivery=direct)        │
│                          │                              │                   │
│                  RunReporter collects per-signal counts / status           │
└──────────────────────────┼──────────────────────────────┼─────────────────┘
                           │ OTLP/gRPC|HTTP                │ clickhouse-connect
                           ▼                               ▼
                     OTel Collector ───────────────►  ClickHouse (ClickStack)
                                                           │
                                                           ▼
                                                  HyperDX UI + Sentinel agents
```

**Core idea:** a single **canonical signal model** (plain dataclasses with explicit timestamps) is produced once by the `SignalFactory`, then translated by whichever `Exporter` is selected. This keeps both delivery paths in lockstep and gives full control over historical (backfill) timestamps.

---

## Components

| Component | Purpose | Technology |
|-----------|---------|------------|
| CLI | Parse flags/env → `RunConfig`; orchestrate a run | `typer` (or argparse) |
| ConfigLoader + contract models | Load & validate the YAML contract | `pydantic` + `PyYAML` |
| Topology | In-memory component graph (services, deps) from `topology/*.yaml` | Python |
| RunModeClock | Yields timestamps: backfill (historical window) or streaming (real-time) | Python |
| ScenarioEngine | Drive baseline + anomaly behavior over the clock | Python |
| Anomaly injectors | Mutate emission behavior (spike, latency, stall) | Python (strategy pattern) |
| SignalFactory | Build canonical Log/Metric/Span signals with resource attrs (provider profile + `sentinel.*`) | Python + OTel semantic conventions |
| Exporter (ABC) | Common interface; two implementations | Python ABC |
| OTLPExporter | Map canonical → OTel SDK data model → OTLP export | `opentelemetry-sdk`, `opentelemetry-exporter-otlp` |
| ClickHouseExporter | Map canonical → rows per `clickhouse_schema.yaml`; batch insert | `clickhouse-connect` |
| RunReporter | Aggregate counts per signal/path; final summary; exit code | Python |
| Seeding | Deterministic RNG for reproducible runs | Python `random.Random(seed)` |

---

## Key Decisions

### Decision 1: Canonical internal signal model, exporters translate from it

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-25 |

**Context:** Two delivery paths (OTLP, direct ClickHouse) must produce equivalent data. Building OTLP objects and ClickHouse rows independently risks divergence.

**Choice:** Generate one canonical representation (`LogSignal`, `MetricSignal`, `SpanSignal` dataclasses with explicit `time_unix_nano`, attributes, resource attrs). Each `Exporter` maps from canonical to its wire format.

**Rationale:** Single source of truth for content + timestamps; exporters are thin and independently testable; satisfies the "equivalent data on both paths" success criterion.

**Alternatives Rejected:**
1. Build OTLP via SDK high-level API, ClickHouse separately — rejected: two content code paths, drift risk.
2. ClickHouse-only, derive OTLP by re-reading — rejected: couples paths, adds latency.

**Consequences:** One mapping layer per exporter to maintain; canonical model becomes the de-facto in-memory contract (complements the YAML cross-language contract).

---

### Decision 2: Use OTel SDK data-model objects (not the high-level API) for OTLP export

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-25 |

**Context:** The high-level OTel API auto-stamps timestamps at emission time. Backfill mode needs **arbitrary historical timestamps** across logs, metrics, and traces.

**Choice:** Construct SDK data-model objects with explicit timestamps — `ReadableSpan` (via `start_span(start_time=…)` / `span.end(end_time=…)`), `LogRecord(timestamp=…, observed_timestamp=…)`, and metric data points with explicit `time_unix_nano` — and hand them to the OTLP exporter's `export()` directly, rather than relying on auto-timestamping.

**Rationale:** Full timestamp control is mandatory for backfill; still OTLP-compliant because we use the official exporter/encoder.

**Alternatives Rejected:**
1. High-level API + post-hoc timestamp rewrite — rejected: fragile, not supported.
2. Hand-roll OTLP protobuf — rejected: reinvents the encoder, drift risk.

**Consequences:** Slightly lower-level OTLP code; pinned `opentelemetry-sdk` version to guard against data-model changes.

---

### Decision 3: ClickHouse schema is fully config-driven (`clickhouse_schema.yaml`)

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-25 |

**Context:** The real ClickStack schema isn't captured yet; we must invent one but not hardcode it (per user direction).

**Choice:** The `ClickHouseExporter` reads table names and OTel-field→column mappings from `clickhouse_schema.yaml`. No table/column names in code. A bundled `--init-schema` command can emit `CREATE TABLE` DDL from the same config for local bootstrapping.

**Rationale:** When the real schema arrives, update one YAML file (and re-run DDL) — zero code change (DEFINE AT-003 / A-002).

**Alternatives Rejected:**
1. Hardcode the invented schema — rejected: violates the explicit "easily configurable" requirement.
2. Reflect the live ClickHouse schema at runtime — rejected: premature; store may be empty/absent; adds a hard dependency.

**Consequences:** Mapping layer must handle missing/renamed columns gracefully with clear validation errors.

---

### Decision 4: Declarative, non-Turing-complete YAML for topology & scenarios

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-25 |

**Context:** The YAML contract is the cross-language artifact for the Go/Rust pods.

**Choice:** Topology (components, types, relationships, base rates) and scenarios (baseline params + an ordered list of anomaly phases with start/duration/target/magnitude) are pure data. The engine interprets them; behavior lives in a fixed library of anomaly injectors keyed by `type`.

**Rationale:** Any pod can implement the same injector types from the same data; adding a scenario instance needs no code.

**Alternatives Rejected:** Code-defined scenarios (drift across languages); embedding expressions/DSL (raises the bar for other pods).

**Consequences:** Net-new anomaly *types* require code in each language — acceptable; the v1 catalog is fixed (spike, latency, stall).

---

### Decision 5: Containerized, config mounted as a volume

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-25 |

**Context:** Team standard is Docker on a shared 8 GB VM and laptops.

**Choice:** Ship a slim Python image; bake default `contract/` in, allow override by mounting a host `contract/` at `/app/contract`. Runtime params via flags/env. Provide a `docker-compose.yaml` wiring the generator to a collector/ClickHouse for local E2E.

**Rationale:** One-command runs; reproducible; config editable without rebuilding.

**Consequences:** Document the volume-mount contract clearly in the README.

---

## File Manifest

| # | File | Action | Purpose | Agent | Dependencies |
|---|------|--------|---------|-------|--------------|
| 1 | `pyproject.toml` | Create | Package metadata + pinned deps (otel-sdk, otlp exporter, clickhouse-connect, pydantic, typer, pyyaml) | @python-developer | None |
| 2 | `Dockerfile` | Create | Slim runtime image | @python-developer | 1 |
| 3 | `docker-compose.yaml` | Create | Local E2E: generator + collector + ClickHouse | @python-developer | 2 |
| 4 | `README.md` | Create | Usage, flags, volume-mount contract | @code-documenter | 1 |
| 5 | `contract/topology/default.yaml` | Create | Default multi-component topology | @ai-data-engineer | None |
| 6 | `contract/scenarios/baseline.yaml` | Create | Healthy baseline params | @ai-data-engineer | 5 |
| 7 | `contract/scenarios/failure_spike.yaml` | Create | Failure-rate spike scenario | @ai-data-engineer | 6 |
| 8 | `contract/scenarios/latency_degradation.yaml` | Create | Latency degradation scenario | @ai-data-engineer | 6 |
| 9 | `contract/scenarios/stalled_job.yaml` | Create | Stalled/silent-job scenario | @ai-data-engineer | 6 |
| 10 | `contract/provider_profiles/gcp.yaml` | Create | GCP/Cloud Monitoring resource+naming conventions | @ai-data-engineer | None |
| 11 | `contract/clickhouse_schema.yaml` | Create | Invented, editable CH schema + column mappings | @ai-data-engineer | None |
| 12 | `src/otelgen/__init__.py` | Create | Package init / version | @python-developer | 1 |
| 13 | `src/otelgen/model.py` | Create | Canonical signal dataclasses | @python-developer | 12 |
| 14 | `src/otelgen/contract/models.py` | Create | Pydantic models for all contract files | @python-developer | 12 |
| 15 | `src/otelgen/contract/loader.py` | Create | Load + validate YAML; clear errors | @python-developer | 14 |
| 16 | `src/otelgen/config.py` | Create | `RunConfig` from flags/env | @python-developer | 14 |
| 17 | `src/otelgen/seeding.py` | Create | Deterministic RNG factory | @python-developer | 12 |
| 18 | `src/otelgen/topology.py` | Create | Build component graph from topology config | @python-developer | 14 |
| 19 | `src/otelgen/runmode.py` | Create | Backfill/stream clock (timestamp generator) | @python-developer | 16 |
| 20 | `src/otelgen/scenarios/anomalies.py` | Create | Anomaly injectors (spike, latency, stall) | @ai-data-engineer | 13, 18 |
| 21 | `src/otelgen/scenarios/engine.py` | Create | Orchestrate baseline + anomalies over the clock | @python-developer | 19, 20 |
| 22 | `src/otelgen/signals/factory.py` | Create | Build canonical signals + resource attrs (profile + `sentinel.*`) | @python-developer | 13, 18, 10 |
| 23 | `src/otelgen/exporters/base.py` | Create | `Exporter` ABC + factory | @python-developer | 13 |
| 24 | `src/otelgen/exporters/otlp.py` | Create | OTLP exporter (SDK data-model export) | @python-developer | 23 |
| 25 | `src/otelgen/exporters/clickhouse.py` | Create | Schema-config-driven CH writer + batch insert + `--init-schema` DDL | @ai-data-engineer | 23, 11 |
| 26 | `src/otelgen/reporting.py` | Create | Per-signal counts, summary, exit code | @python-developer | 13 |
| 27 | `src/otelgen/cli.py` | Create | Entry point wiring all components | @python-developer | 15,16,21,22,23,26 |
| 28 | `tests/unit/test_contract_loader.py` | Create | Validation + error cases | @test-generator | 15 |
| 29 | `tests/unit/test_anomalies.py` | Create | Each injector's effect | @test-generator | 20 |
| 30 | `tests/unit/test_signal_factory.py` | Create | Attrs, correlation IDs, `sentinel.*` | @test-generator | 22 |
| 31 | `tests/unit/test_clickhouse_mapping.py` | Create | Canonical→rows per schema config (incl. renamed cols) | @test-generator | 25 |
| 32 | `tests/unit/test_seeding.py` | Create | Reproducibility | @test-generator | 17 |
| 33 | `tests/integration/test_e2e_clickhouse.py` | Create | Run → query CH (compose/testcontainers) | @test-generator | 27 |

**Total Files:** 33

---

## Agent Assignment Rationale

| Agent | Files Assigned | Why This Agent |
|-------|----------------|----------------|
| @python-developer | 1,2,3,12,13,14,15,16,17,18,19,21,22,23,24,26,27 | Core Python architecture: dataclasses, type hints, generators, CLI, OTLP/SDK plumbing |
| @ai-data-engineer | 5,6,7,8,9,10,11,20,25 | Telemetry realism, GCP conventions, ClickHouse schema mapping + insert patterns |
| @test-generator | 28–33 | pytest unit/integration suites + fixtures |
| @code-documenter | 4 | README / usage docs |
| @code-reviewer | (review pass) | Final quality/security review of generated code |

**Agent Discovery:** matched by file type (Python/YAML), purpose keywords (telemetry, ClickHouse, tests), and KB domains (OpenTelemetry, ClickHouse).

---

## Code Patterns

### Pattern 1: Canonical signal model

```python
# src/otelgen/model.py
from dataclasses import dataclass, field

@dataclass(frozen=True)
class SpanSignal:
    trace_id: str
    span_id: str
    parent_span_id: str | None
    name: str
    service_name: str
    start_unix_nano: int
    end_unix_nano: int
    status_code: str               # "OK" | "ERROR"
    attributes: dict[str, str]
    resource_attributes: dict[str, str]   # includes provider profile + sentinel.*

@dataclass(frozen=True)
class LogSignal:
    time_unix_nano: int
    severity_text: str
    severity_number: int
    service_name: str
    body: str
    trace_id: str | None
    span_id: str | None
    attributes: dict[str, str]
    resource_attributes: dict[str, str]

@dataclass(frozen=True)
class MetricSignal:
    time_unix_nano: int
    name: str
    type: str                      # "gauge" | "sum" | "histogram"
    value: float
    service_name: str
    attributes: dict[str, str]
    resource_attributes: dict[str, str]
```

### Pattern 2: Exporter interface + factory

```python
# src/otelgen/exporters/base.py
from abc import ABC, abstractmethod
from collections.abc import Iterable
from otelgen.model import LogSignal, MetricSignal, SpanSignal

Signal = LogSignal | MetricSignal | SpanSignal

class Exporter(ABC):
    @abstractmethod
    def export(self, signals: Iterable[Signal]) -> None: ...
    @abstractmethod
    def flush(self) -> None: ...
    def close(self) -> None:  # default no-op
        self.flush()

def build_exporter(cfg) -> "Exporter":
    if cfg.delivery == "otlp":
        from otelgen.exporters.otlp import OTLPExporter
        return OTLPExporter(endpoint=cfg.otlp_endpoint, protocol=cfg.otlp_protocol)
    if cfg.delivery == "direct":
        from otelgen.exporters.clickhouse import ClickHouseExporter
        return ClickHouseExporter(cfg.clickhouse, schema=cfg.schema_config)
    raise ValueError(f"unknown delivery: {cfg.delivery!r}")
```

### Pattern 3: Resource attributes (provider profile + synthetic markers)

```python
# src/otelgen/signals/factory.py (excerpt)
def base_resource_attrs(component, profile, run_id, scenario) -> dict[str, str]:
    return {
        # GCP profile conventions, e.g. gcp.project_id, gcp.resource.type, cloud.provider=gcp
        **profile.resource_attrs_for(component),
        "service.name": component.service_name,
        "sentinel.synthetic": "true",
        "sentinel.scenario": scenario,
        "sentinel.run_id": run_id,
    }
```

### Pattern 4: ClickHouse exporter — schema-config-driven batch insert

```python
# src/otelgen/exporters/clickhouse.py (excerpt)
import clickhouse_connect
from datetime import datetime, timezone

def _ns_to_dt(ns: int) -> datetime:
    return datetime.fromtimestamp(ns / 1e9, tz=timezone.utc)

class ClickHouseExporter(Exporter):
    def __init__(self, conn, schema):
        self._client = clickhouse_connect.get_client(
            host=conn.host, port=conn.port, username=conn.user,
            password=conn.password, database=conn.database,
        )
        self._schema = schema          # parsed clickhouse_schema.yaml
        self._buf = {"logs": [], "traces": [], "metrics": []}

    def export(self, signals):
        for s in signals:
            kind, row = self._to_row(s)     # maps fields → columns per self._schema
            self._buf[kind].append(row)
        for kind, rows in self._buf.items():
            if len(rows) >= self._schema.batch_size:
                self._flush_kind(kind)

    def _flush_kind(self, kind):
        rows, self._buf[kind] = self._buf[kind], []
        if not rows:
            return
        tbl = self._schema.tables[kind]
        self._client.insert(tbl.name, rows, column_names=tbl.ordered_columns)
```

### Pattern 5: Backfill clock (historical timestamps)

```python
# src/otelgen/runmode.py (excerpt)
from datetime import datetime, timedelta, timezone

def backfill_ticks(window: timedelta, step: timedelta, end: datetime | None = None):
    end = end or datetime.now(timezone.utc)
    start = end - window
    t = start
    while t < end:
        yield int(t.timestamp() * 1e9)   # time_unix_nano
        t += step

def stream_ticks(step: timedelta, until: datetime):
    import time
    while datetime.now(timezone.utc) < until:
        yield int(datetime.now(timezone.utc).timestamp() * 1e9)
        time.sleep(step.total_seconds())
```

### Pattern 6: Configuration structure (`clickhouse_schema.yaml`)

```yaml
# contract/clickhouse_schema.yaml — invented v1; edit freely, no code change
batch_size: 5000
tables:
  logs:
    name: otel_logs
    columns:                       # canonical_field: clickhouse_column
      time_unix_nano: Timestamp    # written as DateTime64(9)
      service_name: ServiceName
      severity_text: SeverityText
      severity_number: SeverityNumber
      body: Body
      trace_id: TraceId
      span_id: SpanId
      attributes: LogAttributes            # Map(String,String)
      resource_attributes: ResourceAttributes
  traces:
    name: otel_traces
    columns:
      start_unix_nano: Timestamp
      trace_id: TraceId
      span_id: SpanId
      parent_span_id: ParentSpanId
      name: SpanName
      service_name: ServiceName
      duration_nano: Duration
      status_code: StatusCode
      attributes: SpanAttributes
      resource_attributes: ResourceAttributes
  metrics:
    name: otel_metrics
    columns:
      time_unix_nano: Timestamp
      name: MetricName
      type: MetricType
      value: Value
      service_name: ServiceName
      attributes: Attributes
      resource_attributes: ResourceAttributes
```

### Pattern 7: Scenario file shape

```yaml
# contract/scenarios/failure_spike.yaml
name: failure_spike
extends: baseline
phases:
  - type: failure_spike            # maps to an injector in anomalies.py
    target: orchestration.daily_etl # a component in topology
    start_offset: 6h               # into the backfill window
    duration: 30m
    magnitude: 0.6                 # error ratio during the phase
```

---

## Data Flow

```text
1. CLI parses flags/env → RunConfig (mode, delivery, provider, scenario, seed, window/caps, endpoints)
   │
   ▼
2. ConfigLoader loads + validates topology / scenario / provider / schema YAML (pydantic) → fail fast on errors
   │
   ▼
3. Topology graph built; ScenarioEngine seeded with deterministic RNG
   │
   ▼
4. RunModeClock yields timestamps (backfill window OR real-time stream)
   │
   ▼
5. For each tick: ScenarioEngine asks each component to emit; anomaly injectors mutate rates/latency/availability
   │
   ▼
6. SignalFactory builds canonical Log/Metric/Span signals (correlated trace/span IDs; resource attrs incl. sentinel.*)
   │
   ▼
7. Exporter.export(signals) → OTLP (collector) OR direct ClickHouse insert (schema-config mapping)
   │
   ▼
8. RunReporter prints per-signal counts + target + status; process exits 0 (success) or non-zero (failure)
```

---

## Integration Points

| External System | Integration Type | Authentication |
|-----------------|-----------------|----------------|
| OTel Collector | OTLP gRPC (4317) / HTTP (4318) via official exporter | None (local/dev); endpoint via env |
| ClickHouse (ClickStack) | `clickhouse-connect` HTTP(S) client | user/password via env (`CH_USER`, `CH_PASSWORD`) |

---

## Testing Strategy

| Test Type | Scope | Files | Tools | Coverage Goal |
|-----------|-------|-------|-------|---------------|
| Unit | Contract validation, anomaly math, factory attrs, CH mapping, seeding | `tests/unit/*` | pytest | 80%+ on `src/otelgen` |
| Integration | Run → ClickHouse insert → query back | `tests/integration/test_e2e_clickhouse.py` | pytest + testcontainers (or compose) | Both delivery paths happy path |
| E2E (manual) | `docker run` default → query in HyperDX; agent reads anomaly | docker-compose | Manual | First-milestone demo |

**Key test assertions:**
- Renaming a column in `clickhouse_schema.yaml` retargets the insert (AT-003) — parametrized mapping test.
- Same seed + config ⇒ identical canonical signals (AT-008).
- Every emitted signal carries `sentinel.synthetic/scenario/run_id` (AT-006).
- Anomaly phase produces the expected error-ratio/latency shift on the target component only (AT-004).

---

## Error Handling

| Error Type | Handling Strategy | Retry? |
|------------|-------------------|--------|
| Invalid/malformed contract YAML | Pydantic validation; print offending path/field; exit 2 before any write (AT-011) | No |
| Unsupported provider (e.g. aws) | Fail fast listing supported providers (gcp); exit 2 (AT-010) | No |
| Store/collector unreachable at start | Connectivity preflight; actionable error; exit 1 (AT-009) | No (fail fast) |
| Transient insert/export failure mid-run | Bounded retry w/ backoff (configurable); on exhaustion report written-so-far counts; exit non-zero | Yes (bounded) |
| Backpressure / high volume | Bounded in-memory buffer + batch flush; rate-limit emission to configured rate | N/A |
| Contradictory config (rate 0 + volume) | Validate in `RunConfig`; reject with guidance | No |

---

## Configuration

| Config Key | Type | Default | Description |
|------------|------|---------|-------------|
| `--mode` / `OTELGEN_MODE` | enum | `backfill` | `backfill` or `stream` |
| `--delivery` / `OTELGEN_DELIVERY` | enum | `otlp` | `otlp` or `direct` |
| `--provider` | enum | `gcp` | Provider profile (v1: gcp only) |
| `--scenario` | string | `baseline` | Scenario file name under `contract/scenarios` |
| `--window` | duration | `24h` | Backfill window size |
| `--step` | duration | `10s` | Tick granularity |
| `--rate` | int (events/s) | `200` | Streaming emission rate / backfill pacing cap |
| `--duration` | duration | `5m` | Streaming run cap |
| `--seed` | int | `0` | RNG seed (reproducibility) |
| `--contract-dir` | path | `/app/contract` | Root of YAML contract (mountable) |
| `--otlp-endpoint` / env | string | `http://localhost:4318` | Collector endpoint |
| `CH_HOST/PORT/USER/PASSWORD/DATABASE` | env | local defaults | Direct-write connection |
| `--init-schema` | flag | `false` | Emit CREATE TABLE DDL from schema config and exit |

---

## Security Considerations

- No real PII — all data synthetic; `sentinel.synthetic=true` prevents confusion with real telemetry.
- ClickHouse credentials only via env vars / Docker secrets — never in the contract YAML or image.
- Image runs as a non-root user; minimal base (`python:3.12-slim`).
- Pin dependency versions; no network calls beyond the configured endpoints.
- `--init-schema` emits DDL but does not execute destructive operations without an explicit `--apply` flag.

---

## Observability

| Aspect | Implementation |
|--------|----------------|
| Logging | Structured logs (JSON) to stdout for container friendliness; verbosity via `--log-level` |
| Metrics | RunReporter summary (counts per signal/path, duration, success/failure) at run end |
| Tracing | The generator itself is not traced in v1 (it *produces* traces); reconsider if perf tuning needed |

---

## Pipeline Architecture

### DAG Diagram

```text
[YAML contract] ─load+validate─► [Topology] ─► [ScenarioEngine + clock] ─► [SignalFactory]
                                                                              │
                                                  ┌───────────────────────────┘
                                                  ▼
                                         [Exporter] ──OTLP──► [Collector] ─► [ClickHouse]
                                                  └──direct (clickhouse-connect)──► [ClickHouse]
```

### Partition Strategy (invented schema; in `clickhouse_schema.yaml` DDL)

| Table | Partition Key | Granularity | Rationale |
|-------|---------------|-------------|-----------|
| otel_logs | `toYYYYMMDD(Timestamp)` | daily | Time-range queries; cheap drop of old synthetic data |
| otel_traces | `toYYYYMMDD(Timestamp)` | daily | Same |
| otel_metrics | `toYYYYMMDD(Timestamp)` | daily | Same |

### Schema Evolution Plan

| Change Type | Handling | Rollback |
|-------------|----------|----------|
| Real ClickStack schema differs from invented | Update `clickhouse_schema.yaml` mappings + re-run `--init-schema` | Revert the YAML file |
| New column in store | Add mapping entry; factory may supply value or leave default | Remove mapping entry |
| Renamed column | Change the column value in YAML | Revert YAML |

### Data Quality Gates

| Gate | Tool | Threshold | Action on Failure |
|------|------|-----------|-------------------|
| All signals carry `sentinel.*` | unit test | 0 missing | Block build |
| Insert accepted by store | integration test | 0 rejects | Fail run (non-zero exit) |
| Trace↔log↔metric correlation present | integration test | ≥1 correlated set per run | Fail integration |

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-05-25 | design-agent | Initial design from DEFINE_OTEL_DATA_GENERATOR.md |

---

## Next Step

**Ready for:** `/build .claude/sdd/features/DESIGN_OTEL_DATA_GENERATOR.md`
