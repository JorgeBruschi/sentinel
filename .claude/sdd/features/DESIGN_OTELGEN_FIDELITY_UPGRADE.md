# DESIGN: OtelGen Fidelity & Contract Upgrade

> Technical design for aligning OtelGen with the May 26 meeting decisions and raising telemetry realism in one coordinated change.

## Metadata

| Attribute | Value |
|-----------|-------|
| **Feature** | OTELGEN_FIDELITY_UPGRADE |
| **Date** | 2026-05-28 |
| **Author** | design-agent |
| **DEFINE** | [DEFINE_OTELGEN_FIDELITY_UPGRADE.md](./DEFINE_OTELGEN_FIDELITY_UPGRADE.md) |
| **Status** | Ready for Build |

---

## Architecture Overview

The change is confined to the generator package (`src/otelgen/`) and the contract directory (`contract/`). Nothing in Collector/ClickStack territory is touched. The dashed boxes are the parts this feature rewrites or adds.

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│                       OTelGen (Pod 1) — this feature                          │
│                                                                                │
│  CLI (cli.py)                                                                  │
│   • defaults: --otlp-protocol grpc, --otlp-endpoint http://localhost:4317      │
│   • new: --dry-run ; direct-delivery WARNING                                   │
│        │ builds RunConfig (config.py: +dry_run, +otlp_insecure; gRPC defaults) │
│        ▼                                                                        │
│  ContractLoader (loader.py) ──reads──► contract/ (YAML, now versioned)         │
│        │  validates (pydantic, models.py +version mixin, +metrics, +params)    │
│        ▼                                                                        │
│  Topology ─► ┌───────────────────────────────────────────────┐                │
│              │  ScenarioEngine (engine.py)  ★ REWRITTEN        │                │
│              │  per tick, topological order:                   │                │
│              │   1. compute EmissionState per component        │                │
│              │      (injectors: error/latency/stall/           │                │
│              │       traffic_surge/pod_autoscale)              │                │
│              │   2. n_c = emit_count(base_rate·step·vol_mult)  │                │
│              │   3. global --rate cap (proportional scale)     │                │
│              │   4. build n_c event-sets per component;        │                │
│              │      link each to a random upstream event this  │                │
│              │      tick → one trace per pipeline run, root-    │                │
│              │      anchored at sources                        │                │
│              └───────────────────┬───────────────────────────┘                │
│                                  ▼                                              │
│              ┌───────────────────────────────────────────────┐                │
│              │  SignalFactory (factory.py)  ★ REWRITTEN        │                │
│              │   • correlated span tree (trace_id/parent_span) │                │
│              │   • GCP-faithful resource attrs (gcp.yaml)      │                │
│              │   • real Cloud Monitoring metric descriptors    │                │
│              │   • autoscale replica gauge when active         │                │
│              └───────────────────┬───────────────────────────┘                │
│                                  ▼  canonical signals (model.py)               │
│              ┌──────────────┬────────────────────────┐                         │
│              ▼              ▼                         ▼                         │
│   OTLPExporter      ClickHouseExporter      output_schema.py (NEW)             │
│   (gRPC :4317,      (DEV-ONLY, warns)       • CONTRACT_VERSION                  │
│    +insecure)                               • signal_to_contract_dict()        │
│        │                                    • validates vs JSON Schema          │
│        ▼                                    contract/schema/otlp_output.json    │
└────────┼───────────────────────────────────────────────────────────────────────┘
         │ OTLP gRPC :4317  (the published Pod 1 → Pod 2 contract)
         ▼
   OTel Collector (Pod 2 — OUT OF SCOPE) ──► ClickStack (Pod 3 — OUT OF SCOPE)
```

---

## Components

| Component | Purpose | Technology |
|-----------|---------|------------|
| `cli.py` | Flag surface; gRPC defaults; `--dry-run`; direct-path warning | Typer |
| `config.py` | `RunConfig`; gRPC defaults; `dry_run`, `otlp_insecure` | Pydantic |
| `contract/models.py` | Versioned contract models; metric catalog; injector `params` | Pydantic |
| `contract/loader.py` | Loads + validates versioned YAML (version enforced by models) | PyYAML + Pydantic |
| `contract/output_schema.py` (NEW) | Contract version constant; canonical-signal → contract-dict; schema path | stdlib + jsonschema (test) |
| `signals/factory.py` | Correlated trace building; GCP attrs; real metric descriptors; autoscale gauge | stdlib |
| `scenarios/base.py` | `EmissionState` (+`volume_mult`, `+autoscale`) ; injector registry | dataclasses |
| `scenarios/anomalies.py` | `traffic_surge` + `pod_autoscale` injectors (plus existing 3) | dataclasses |
| `scenarios/engine.py` | Volume-driven, rate-capped, correlated emission loop | stdlib |
| `exporters/otlp.py` | gRPC default + `insecure` for plaintext localhost | opentelemetry-exporter-otlp |
| `contract/provider_profiles/gcp.yaml` | Real GCP/OTel resource keys + metric descriptors | YAML |
| `contract/scenarios/black_friday.yaml` (NEW) | Traffic surge + pod autoscale (30→200) | YAML |
| `contract/schema/otlp_output.schema.json` (NEW) | Published Pod 1→2 contract | JSON Schema (draft 2020-12) |

---

## Key Decisions

### Decision 1: gRPC on :4317 is the default transport, with `insecure` for plaintext localhost

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-28 |

**Context:** Meeting D4 chose OTLP gRPC :4317 as canonical. Current default is `http/protobuf` on `:4318`. The existing gRPC exporter branch (`otlp.py:43-47`) builds `OTLPSpanExporter(endpoint=...)` **without** `insecure=True`, so against a plaintext local collector it would attempt TLS and fail.

**Choice:** Default `--otlp-protocol=grpc`, `--otlp-endpoint=http://localhost:4317`. Add an `otlp_insecure` config (default: auto — `True` when the endpoint scheme is `http://` or absent, `False` for `https://`), passed to the three gRPC exporters as `insecure=`.

**Rationale:** Matches the agreed transport and makes the default actually work against a local plaintext collector. HTTP stays selectable (AT-002).

**Alternatives Rejected:**
1. Keep HTTP default — violates D4.
2. Always `insecure=True` — breaks any future TLS collector; auto-from-scheme is safer.

**Consequences:** gRPC exporters need an `insecure` kwarg; preflight already defaults to 4317 for gRPC (`cli.py:39`). Output destination changes (acceptable — break-freely, A-002).

---

### Decision 2: GCP fidelity grounded in OTel/GCP conventions; metric catalog folded into the provider profile

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-28 |

**Context:** `gcp.yaml` uses invented keys (`gcp.resource.type`, `gcp.project_id`) and the factory hardcodes invented metric names (`operation.latency_ms`). DEFINE requires research-grounded GCP resource attributes + ≥1 real Cloud Monitoring descriptor per component type.

**Choice:** Rewrite `gcp.yaml` to the OTel GCP resource-detector convention (`cloud.provider=gcp`, `cloud.platform`, `cloud.account.id`, `cloud.region`, `cloud.availability_zone`, plus `k8s.*`/`gcp.*` per platform) and add a `metrics:` section keyed by component type listing real descriptors (name, instrument type, unit). `SignalFactory` emits from this catalog in addition to the generic operation span/log.

**Rationale:** One provider file = one cloud's full contract (attrs + metrics); keeps the config-driven design; representative subset balances fidelity vs maintenance (YAGNI).

**Alternatives Rejected:**
1. Separate `metric_catalog/` dir — extra file/loader surface for no benefit at one-cloud scale.
2. Full descriptor coverage — rejected by DEFINE scope.

**Consequences:** `ProviderProfile` model generalizes (arbitrary passthrough attrs + per-type attrs + per-type metrics); `gcp.project_id`-as-required is dropped in favor of `cloud.account.id`. Profile is flagged "research-grounded / unverified" pending a real capture (A-001).

**Representative metric descriptors (subset, v1):**

| Component type | Descriptor | Instrument | Unit |
|---|---|---|---|
| messaging (pubsub) | `pubsub.googleapis.com/topic/send_message_operation_count` | sum | `{operation}` |
| messaging (pubsub) | `pubsub.googleapis.com/subscription/oldest_unacked_message_age` | gauge | `s` |
| compute (dataproc) | `dataproc.googleapis.com/cluster/yarn/pending_memory_percentage` | gauge | `%` |
| storage (gcs) | `storage.googleapis.com/api/request_count` | sum | `{request}` |
| kubernetes (gke) | `kubernetes.io/container/cpu/core_usage_time` | sum | `s{CPU}` |
| kubernetes (gke) | `kubernetes.io/container/memory/used_bytes` | gauge | `By` |
| orchestration (composer) | `composer.googleapis.com/environment/dag_processing/total_parse_time` | gauge | `s` |

> Build phase MUST confirm these names against current GCP Cloud Monitoring docs (non-blocking open item from DEFINE).

---

### Decision 3: Contracts versioned via a shared model field; a JSON Schema is the published Pod 1→2 contract

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-28 |

**Context:** Meeting D8 requires versioned, machine-readable, validated-at-the-boundary contracts. Today the `contract/` YAML has no version and the OTLP output shape is undocumented.

**Choice:**
- Add a required `version: str` (semver, e.g. `"1.0.0"`) to every contract model via a shared `VersionedContract` base; loading a file without it fails validation (AT-006).
- Publish `contract/schema/otlp_output.schema.json` (JSON Schema draft 2020-12) describing resource attributes + the three signal shapes, carrying a top-level `version`.
- Add `src/otelgen/contract/output_schema.py` with `CONTRACT_VERSION`, `signal_to_contract_dict(signal)`, and `schema_path()`; a test validates generated samples against the schema using `jsonschema` (new dev dep).

**Rationale:** Gives Pod 2 a programmatic validation target (strongest "Lego" handoff) without coupling to Pod 3's ClickHouse table schema.

**Alternatives Rejected:**
1. Docs-only / version-field-only — weaker handoff (rejected in brainstorm).
2. Derive schema from Pydantic at runtime — canonical signals are dataclasses; a committed schema file is a clearer, reviewable artifact and decouples the published contract from internal types.

**Consequences:** All existing YAML files gain `version:`; integration tests must add it. `jsonschema` added to `[dev]`. The schema file is the source of truth for the boundary; `signal_to_contract_dict` must stay in sync (guarded by the validation test).

---

### Decision 4: Trace correlation = one trace per pipeline run, root-anchored at sources, via upstream linkage

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-28 |

**Context:** Today every component mints its own `trace_id` with `parent_span_id=None` (`factory.py:85-99`), so traces are disconnected single spans. DEFINE/brainstorm chose "one trace per pipeline run, root at sources." The Diagnoser needs causal trace trees following `depends_on`.

**Choice:** Within each tick, build components in topological order and buffer each component's emitted spans as `(trace_id, span_id, start_unix_nano)`. For a component:
- **Root (no upstream):** each event starts a new trace (`trace_id=new`, `parent_span_id=None`).
- **Non-root:** each event links to a randomly chosen parent event from its **first upstream** component's buffer this tick, inheriting that parent's `trace_id` and setting `parent_span_id` to the parent's `span_id`. Child `start_unix_nano = parent.start + jittered offset` within the parent's latency.
- If no upstream emitted this tick (rate/stall), the event degenerates to a new root trace (logged at DEBUG; documented limitation — no silent gap).

**Rationale:** Every emitted event belongs to exactly one source-anchored trace = one pipeline run, satisfying "one trace per pipeline run, root at sources," while still honoring per-component volume (Decision 5). Linkage within a tick avoids cross-tick buffering complexity.

**Alternatives Rejected:**
1. Single root-to-leaf traversal per run with one span per component — clean trace shape but can't honor differing per-component `base_rate` (AT-009 would only work for roots).
2. Span links instead of parent/child — weaker causal signal (rejected in brainstorm).

**Consequences:** `SignalFactory` builds one event-set (span+log+metrics) given an explicit `(trace_id, span_id, parent_span_id, start_ns)` rather than minting its own; the engine owns trace assembly and the per-tick buffer. Spans of joined branches pick the first upstream as parent (multi-parent joins simplified).

---

### Decision 5: Volume = `emit_count(base_rate · step · volume_mult)` per component, with a global `--rate` cap

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-28 |

**Context:** `engine.py:48-50` only down-gates when `base_rate < 1`; any `base_rate ≥ 1` emits exactly one batch per tick, and `--rate` (`config.py:38`) is never read. Volume is therefore unrealistic and `--rate` is dead.

**Choice:** Per component per tick, expected events `λ = base_rate · step_seconds · volume_mult`. Number emitted `n_c = floor(λ) + (1 if rng.random() < frac(λ) else 0)` (fractional-probability rounding). Compute all `n_c` for the tick, then apply a **global cap**: if `Σn_c / step_seconds > rate`, scale every `n_c` by `rate · step_seconds / Σn_c` (floored). `stalled_job` forces `n_c = 0`; `traffic_surge` sets `volume_mult`.

**Rationale:** Makes `base_rate`, `--step`, and `--rate` all meaningful and testable (AT-009); proportional scaling keeps the topology mix intact under the cap.

**Alternatives Rejected:**
1. Poisson sampling — marginally more realistic, more dependency/complexity; fractional rounding is deterministic-friendly with the seeded RNG.
2. Per-component cap — wouldn't bound total throughput as the meeting's "real-time" intent implies.

**Consequences:** Per-tick work scales with rates; for large windows × high rates the run is heavier (documented; `--rate` is the governor). The cap, when it bites, is **logged** (no silent truncation).

---

### Decision 6: Surge anomalies — `traffic_surge` (volume) + `pod_autoscale` (ramped replica gauge); injector `params` for extensibility

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-28 |

**Context:** The catalog covers error/latency/stall but nothing reproducing Luan's Black-Friday 30→200-pod surge (D10).

**Choice:**
- `traffic_surge`: during its window sets `state.volume_mult = magnitude` (e.g. `5.0`).
- `pod_autoscale`: during its window sets `state.autoscale_replicas = baseline + (peak-baseline)·progress`, where `progress = (t-start)/duration`; the factory emits a `kubernetes.io/container/...`-style replica/instance-count gauge from it. Reads `params.baseline_replicas` / `params.peak_replicas`.
- Extend `PhaseSpec` with `params: dict[str, Any] = {}` for injector-specific values; keep `magnitude` for the simple injectors.
- Add `contract/scenarios/black_friday.yaml`: `traffic_surge` on `messaging.ingestion_topic` (or `kubernetes.api_gateway`) + `pod_autoscale` on `kubernetes.api_gateway` ramping 30→200.

**Rationale:** Reproduces the canonical scenario end-to-end (volume spike *and* a visible replica ramp) — the highest-value outlier for the future Crew.

**Alternatives Rejected:**
1. Volume-only — misses the replica-count signal Luan described.
2. Hardcoding replica params in the injector — `params` keeps it declarative/config-driven.

**Consequences:** `EmissionState` gains `volume_mult: float = 1.0` and `autoscale_replicas: float | None = None`; depends on Decision 5 for the volume multiplier to take effect.

---

### Decision 7: Direct→ClickHouse demoted to dev-only with a warning; Pod-3 owns the CH schema

| Attribute | Value |
|-----------|-------|
| **Status** | Accepted |
| **Date** | 2026-05-28 |

**Context:** Meeting D6 rejected direct→ClickHouse for the main flow; Pod 3 owns the ClickStack schema. The exporter and `clickhouse_schema.yaml` remain useful for local testing.

**Choice:** Keep the exporter and `--delivery direct`, but log a WARNING on use ("non-canonical, dev/testing only; OTLP→Collector is canonical per D6; CH table schema owned by Pod 3"). Add a README note. Do not invest further in matching real ClickStack tables.

**Rationale:** Preserves a handy local path without implying it is the product path; prevents schema drift effort.

**Alternatives Rejected:** Removing it — loses a useful no-collector local test loop.

**Consequences:** `clickhouse_schema.yaml` still gets a `version:` field for consistency but is explicitly Pod-1-internal/dev.

---

## File Manifest

| # | File | Action | Purpose | Agent | Dependencies |
|---|------|--------|---------|-------|--------------|
| 1 | `contract/topology/default.yaml` | Modify | Add `version: "1.0.0"` | @data-contracts-engineer | None |
| 2 | `contract/scenarios/baseline.yaml` | Modify | Add `version` | @data-contracts-engineer | None |
| 3 | `contract/scenarios/failure_spike.yaml` | Modify | Add `version` | @data-contracts-engineer | None |
| 4 | `contract/scenarios/latency_degradation.yaml` | Modify | Add `version` | @data-contracts-engineer | None |
| 5 | `contract/scenarios/stalled_job.yaml` | Modify | Add `version` | @data-contracts-engineer | None |
| 6 | `contract/clickhouse_schema.yaml` | Modify | Add `version` (dev-only marker) | @data-contracts-engineer | None |
| 7 | `contract/provider_profiles/gcp.yaml` | Modify | Real GCP resource keys + `metrics:` catalog + `version` | @ai-data-engineer | None |
| 8 | `contract/scenarios/black_friday.yaml` | Create | traffic_surge + pod_autoscale (30→200) | @data-contracts-engineer | 7 |
| 9 | `contract/schema/otlp_output.schema.json` | Create | Published Pod 1→2 JSON Schema | @data-contracts-engineer | None |
| 10 | `src/otelgen/contract/models.py` | Modify | `VersionedContract` base; generalize `ProviderProfile` + metrics model; `PhaseSpec.params` | @python-developer | 1-7 |
| 11 | `src/otelgen/contract/loader.py` | Modify | Surface version errors clearly (models enforce) | @python-developer | 10 |
| 12 | `src/otelgen/contract/output_schema.py` | Create | `CONTRACT_VERSION`, `signal_to_contract_dict`, `schema_path` | @python-developer | 9 |
| 13 | `src/otelgen/config.py` | Modify | gRPC defaults; `dry_run`, `otlp_insecure` | @python-developer | None |
| 14 | `src/otelgen/exporters/otlp.py` | Modify | gRPC default + `insecure` kwarg | @python-developer | 13 |
| 15 | `src/otelgen/scenarios/base.py` | Modify | `EmissionState.volume_mult`, `.autoscale_replicas` | @python-developer | None |
| 16 | `src/otelgen/scenarios/anomalies.py` | Modify | `traffic_surge`, `pod_autoscale` injectors | @python-developer | 10, 15 |
| 17 | `src/otelgen/signals/factory.py` | Modify | Accept explicit trace ctx; GCP attrs; metric catalog; autoscale gauge | @python-developer | 7, 10, 15 |
| 18 | `src/otelgen/scenarios/engine.py` | Modify | Volume-driven, rate-capped, correlated loop | @python-developer | 15, 16, 17 |
| 19 | `src/otelgen/cli.py` | Modify | gRPC defaults; `--dry-run`; direct WARNING | @python-developer | 13, 18 |
| 20 | `pyproject.toml` | Modify | Add `jsonschema` to `[dev]` | @python-developer | None |
| 21 | `tests/unit/test_otlp_exporter.py` | Modify | gRPC default + insecure (AT-001/002) | @test-generator | 14 |
| 22 | `tests/unit/test_signal_factory.py` | Modify | Correlation + metric catalog (AT-003/004/008) | @test-generator | 17 |
| 23 | `tests/unit/test_anomalies.py` | Modify | traffic_surge + pod_autoscale (AT-010) | @test-generator | 16 |
| 24 | `tests/unit/test_contract_loader.py` | Modify | Version required (AT-006) | @test-generator | 10,11 |
| 25 | `tests/unit/test_output_contract.py` | Create | Generated sample validates vs JSON Schema (AT-007) | @test-generator | 12 |
| 26 | `tests/unit/test_volume.py` | Create | Rate proportionality + cap (AT-009) | @test-generator | 18 |
| 27 | `tests/unit/test_cli.py` | Modify | dry-run, direct warning, gRPC default (AT-001/011/012) | @test-generator | 19 |
| 28 | `tests/unit/test_clickhouse_mapping.py` | Modify | Keep mapping green with versioned schema | @test-generator | 6,10 |
| 29 | `tests/integration/test_e2e_clickhouse.py` | Modify | Add `version` to fixtures; correlation-aware | @test-generator | all |
| 30 | `README.md` | Modify | gRPC default, contract/schema, direct dev-only, black_friday, --dry-run | @code-documenter | all |
| 31 | `contract/golden/baseline_seed42.jsonl` | Create | Golden fixture for snapshot test (AT-005) | @test-generator | 17,18 |

**Total Files:** 31 (10 modify-src, 5 create-src/contract, 9 contract-YAML/schema/golden, 9 tests, README, pyproject)

---

## Agent Assignment Rationale

> Agents discovered from `${CLAUDE_PLUGIN_ROOT}/agents/`.

| Agent | Files Assigned | Why This Agent |
|-------|----------------|----------------|
| @python-developer | 10-19 | Core Python: dataclasses, Pydantic models, generators, CLI, exporters |
| @data-contracts-engineer | 1-6, 8, 9 | Contract versioning, scenario YAML, JSON Schema authoring (ODCS/contract patterns) |
| @ai-data-engineer | 7 | GCP OTel/Cloud Monitoring conventions + metric descriptor research |
| @test-generator | 21-29, 31 | pytest unit/integration, fixtures, golden snapshot |
| @code-documenter | 30 | README updates |

**Agent Discovery:** matched by file type (Python → python-developer; contracts/JSON Schema → data-contracts-engineer; GCP/OTel domain → ai-data-engineer; `tests/` → test-generator; docs → code-documenter).

---

## Code Patterns

### Pattern 1: gRPC default + insecure exporter (otlp.py)

```python
# config.py defaults
otlp_endpoint: str = "http://localhost:4317"
otlp_protocol: str = "grpc"            # "grpc" | "http/protobuf"
otlp_insecure: bool | None = None      # None = auto from endpoint scheme

# otlp.py — resolve insecure once, pass to all gRPC exporters
def _resolve_insecure(self) -> bool:
    if self._insecure is not None:
        return self._insecure
    return not self._endpoint.startswith("https://")

def _make_span_exporter(self):
    if self._protocol == "grpc":
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        return OTLPSpanExporter(
            endpoint=self._endpoint, headers=self._headers, insecure=self._resolve_insecure()
        )
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    return OTLPSpanExporter(endpoint=f"{self._endpoint}/v1/traces", headers=self._headers)
```

### Pattern 2: Versioned contract base (models.py)

```python
class VersionedContract(BaseModel):
    version: str = Field(description="Contract semver, e.g. '1.0.0'")

    @field_validator("version")
    @classmethod
    def _semver(cls, v: str) -> str:
        if not re.match(r"^\d+\.\d+\.\d+$", v):
            raise ValueError(f"version must be semver 'X.Y.Z', got {v!r}")
        return v

class TopologyConfig(VersionedContract):
    components: list[ComponentSpec]
    # ... existing validators unchanged
# ScenarioConfig, ProviderProfile, SchemaConfig also extend VersionedContract
```

### Pattern 3: Engine — volume-driven, rate-capped, correlated (engine.py)

```python
def _emit_count(self, lam: float) -> int:
    base = int(lam)
    return base + (1 if self._rng.random() < (lam - base) else 0)

def run(self, ticks, window_start_unix_nano):
    import otelgen.scenarios.anomalies as _a  # registers injectors
    injectors = _a.injectors_for_phases(self._scenario.phases, window_start_unix_nano)
    order = self._topology.topological_order()
    for t in ticks:
        # 1) states + 2) counts
        states, counts = {}, {}
        for node in order:
            st = EmissionState(error_ratio=node.spec.error_ratio, latency_mult=1.0,
                               silenced=False, volume_mult=1.0, autoscale_replicas=None)
            for inj in injectors.get(node.spec.name, []):
                if inj.applies_at(t):
                    inj.apply(st)
            states[node.spec.name] = st
            lam = node.spec.base_rate * self._step_s * st.volume_mult
            counts[node.spec.name] = 0 if st.silenced else self._emit_count(lam)
        # 3) global --rate cap
        total = sum(counts.values())
        if self._rate and total / self._step_s > self._rate:
            scale = (self._rate * self._step_s) / total
            counts = {k: int(v * scale) for k, v in counts.items()}
            log.info("rate cap applied: scaled tick emissions by %.3f", scale)
        # 4) build + link
        emitted: dict[str, list[tuple[str, str, int]]] = {}
        for node in order:                       # topological → upstream built first
            spec = node.spec
            parents = emitted.get(spec.depends_on[0]) if spec.depends_on else None
            buf = []
            for _ in range(counts[spec.name]):
                if parents:
                    ptid, psid, pstart = self._rng.choice(parents)
                    trace_id, parent_span_id, start = ptid, psid, pstart + self._child_offset()
                else:
                    trace_id, parent_span_id, start = new_trace_id(self._rng), None, t
                span_id = new_span_id(self._rng)
                yield from self._factory.build_event(spec, states[spec.name],
                    trace_id=trace_id, span_id=span_id, parent_span_id=parent_span_id, start_ns=start)
                buf.append((trace_id, span_id, start))
            emitted[spec.name] = buf
```

### Pattern 4: Provider profile with metric catalog (gcp.yaml)

```yaml
version: "1.0.0"
name: gcp
resource_attrs:                 # applied to every signal
  cloud.provider: gcp
  cloud.account.id: sentinel-synthetic
  cloud.region: us-central1
component_types:
  messaging:
    resource_attrs:
      cloud.platform: gcp_pubsub
      gcp.pubsub.topic: sentinel-ingest
    metrics:
      - name: pubsub.googleapis.com/topic/send_message_operation_count
        instrument: sum
        unit: "{operation}"
      - name: pubsub.googleapis.com/subscription/oldest_unacked_message_age
        instrument: gauge
        unit: s
  kubernetes:
    resource_attrs:
      cloud.platform: gcp_kubernetes_engine
      k8s.cluster.name: sentinel-gke
    metrics:
      - name: kubernetes.io/container/cpu/core_usage_time
        instrument: sum
        unit: "s{CPU}"
```

### Pattern 5: Published output contract (output_schema.py)

```python
CONTRACT_VERSION = "1.0.0"

def schema_path() -> Path:
    return Path(__file__).resolve().parents[2] / "contract" / "schema" / "otlp_output.schema.json"

def signal_to_contract_dict(signal: Signal) -> dict:
    kind, fields = _extract(signal)          # reuse the clickhouse-style extractor
    return {"signal_type": kind, "contract_version": CONTRACT_VERSION, **fields}
```

---

## Data Flow

```text
1. CLI parses flags → RunConfig (gRPC :4317 default)
   │
   ▼
2. load_contract() validates versioned YAML (topology, scenario, gcp profile+metrics, schema)
   │   └─ missing version → ContractError (exit 2)
   ▼
3. Per tick: ScenarioEngine computes EmissionState per component (injectors),
   derives n_c = emit_count(base_rate·step·volume_mult), applies --rate cap
   │
   ▼
4. Topological build: roots start new traces; downstream events link to a random
   upstream event this tick → SignalFactory builds span+log+metrics with GCP attrs
   + real metric descriptors (+ autoscale replica gauge when active)
   │
   ▼
5a. delivery=otlp (default) → OTLPExporter (gRPC :4317, insecure) → Collector (Pod 2)
5b. delivery=direct (dev-only, WARNS) → ClickHouseExporter
5c. --dry-run → count per signal type, export nothing, exit 0
   │
   ▼
6. RunReporter prints per-signal counts + exit code
   (test-time: signal_to_contract_dict validated vs otlp_output.schema.json)
```

---

## Integration Points

| External System | Integration Type | Authentication |
|-----------------|-----------------|----------------|
| OTel Collector (Pod 2) | OTLP gRPC :4317 (plaintext local) | Optional `authorization` header (`--otlp-api-key`) |
| ClickHouse (dev-only) | `clickhouse-connect` HTTP :8123 | user/password env |
| `jsonschema` (test only) | Library | — |

---

## Testing Strategy

| Test Type | Scope | Files | Tools | Coverage Goal |
|-----------|-------|-------|-------|---------------|
| Unit | Exporter defaults | `test_otlp_exporter.py` | pytest + monkeypatch | gRPC+insecure built (AT-001/002) |
| Unit | Factory correlation + GCP attrs + metrics | `test_signal_factory.py` | pytest | trace links, real keys/descriptors (AT-003/004/008) |
| Unit | Injectors | `test_anomalies.py` | pytest | surge volume_mult + autoscale ramp (AT-010) |
| Unit | Contract version | `test_contract_loader.py` | pytest | missing version → error (AT-006) |
| Unit | Output contract | `test_output_contract.py` | pytest + jsonschema | 0 violations (AT-007) |
| Unit | Volume/rate | `test_volume.py` | pytest | proportional counts + cap (AT-009) |
| Unit | Golden snapshot | via `test_signal_factory.py`/fixture | pytest | seed42 baseline matches `contract/golden/` (AT-005) |
| Unit | CLI | `test_cli.py` | pytest + CliRunner | dry-run, direct warning, gRPC default (AT-011/012) |
| Integration | E2E to ClickHouse | `test_e2e_clickhouse.py` | pytest + testcontainers | versioned schema, correlation-aware |

**Determinism note:** all volume/correlation randomness draws from the seeded `random.Random` (`seeding.py`), so the golden fixture and `--seed` reproducibility (existing contract) are preserved.

---

## Error Handling

| Error Type | Handling Strategy | Retry? |
|------------|-------------------|--------|
| Missing `version:` in any contract YAML | `ContractError` → exit 2 with field name | No |
| OTLP endpoint unreachable | Existing socket preflight → exit 1 | No |
| gRPC TLS mismatch (https endpoint, insecure) | `insecure` auto-resolved from scheme; explicit `--otlp-insecure` override | No |
| `--rate` cap engaged | INFO log of scale factor (no silent truncation) | N/A |
| Generated sample fails JSON Schema (test) | Test fails → contract/serializer out of sync | No |
| Unknown injector type | Existing `build_injector` KeyError with supported list | No |
| pod_autoscale missing `params` | Validation error naming required `baseline_replicas`/`peak_replicas` | No |

---

## Configuration

| Config Key | Type | Default | Description |
|------------|------|---------|-------------|
| `--otlp-protocol` | str | `grpc` | OTLP transport (was `http/protobuf`) |
| `--otlp-endpoint` | str | `http://localhost:4317` | OTLP endpoint (was `:4318`) |
| `--otlp-insecure` | bool | auto | Plaintext gRPC; auto-True for `http://` |
| `--rate` | int | `200` | Global events/sec cap (now enforced) |
| `--dry-run` | bool | `false` | Validate + estimate counts, export nothing |
| `--delivery` | str | `otlp` | `otlp` (canonical) or `direct` (dev-only, warns) |

---

## Security Considerations

- `--otlp-api-key` continues to be sent as the `authorization` header; prefer the `OTELGEN_OTLP_API_KEY` env var over the flag (shell history).
- `insecure` gRPC is for local/plaintext collectors only; production/TLS endpoints (`https://`) auto-disable insecure.
- ClickHouse password via env var, not flag (unchanged).
- Synthetic markers (`sentinel.synthetic=true`) retained so generated data is always filterable.

---

## Observability

| Aspect | Implementation |
|--------|----------------|
| Logging | Structured JSON to stdout (unchanged); new INFO log when `--rate` cap engages; WARNING on `--delivery direct` |
| Metrics | Run summary per-signal counts (existing `RunReporter`); `--dry-run` prints estimates |
| Tracing | The product *is* synthetic traces; correlation now produces real trace trees |

---

## Pipeline Architecture

### DAG / topology traversal

```text
messaging.ingestion_topic (root) ─► compute.spark_batch ─► storage.raw_bucket
orchestration.daily_etl   (root) ─► compute.spark_batch ─► storage.processed_bucket
                                  └► kubernetes.api_gateway (autoscale target)
```
Per tick: roots emit n events (new traces); downstream events link upward → one trace per pipeline run.

### Schema Evolution Plan (contract version)

| Change Type | Handling | Rollback |
|-------------|----------|----------|
| New resource attr / metric | Additive; bump provider profile patch version | Remove key |
| Output shape change | Bump `CONTRACT_VERSION` + `otlp_output.schema.json` version; update Pod 2 | Pin previous version |
| New injector type | Additive in `anomalies.py` + scenario YAML; no version bump needed | Remove scenario |

### Data Quality Gates

| Gate | Tool | Threshold | Action on Failure |
|------|------|-----------|-------------------|
| Output vs JSON Schema | jsonschema (test) | 0 violations | Block (test fail) |
| Contract version present | Pydantic | all files | Block (exit 2) |
| Golden fixture match | pytest snapshot | exact (seed 42) | Block (test fail) |
| Trace correlation | pytest | ≥1 trace spans ≥2 components | Block (test fail) |

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-05-28 | design-agent | Initial design from DEFINE_OTELGEN_FIDELITY_UPGRADE.md |

---

## Next Step

**Ready for:** `/build .claude/sdd/features/DESIGN_OTELGEN_FIDELITY_UPGRADE.md`
