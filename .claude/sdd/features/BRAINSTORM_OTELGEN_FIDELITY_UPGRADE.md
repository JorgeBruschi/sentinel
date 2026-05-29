# BRAINSTORM: OtelGen Fidelity & Contract Upgrade

> Exploratory session to clarify intent and approach before requirements capture

## Metadata

| Attribute | Value |
|-----------|-------|
| **Feature** | OTELGEN_FIDELITY_UPGRADE |
| **Date** | 2026-05-28 |
| **Author** | brainstorm-agent |
| **Status** | Ready for Define |

---

## Initial Idea

**Raw Input:** "I would like to implement all suggestions above. They are not going to be in separated PRs, so we should consider implementing all at once."

The "suggestions above" are the 8 next-steps identified for the OtelGen data generator (Pod 1) after the May 26 Weekly Sync, derived from a code review of the existing implementation against the meeting's decisions.

**Context Gathered:**
- OtelGen is already a mature, config-driven Python CLI (`src/otelgen/`), not a greenfield build. It has a canonical signal model, scenario/anomaly engine, OTLP + direct-ClickHouse exporters, backfill + stream modes, deterministic seeding, and unit/integration tests.
- The `contract/` directory (topology, scenarios, provider_profiles, clickhouse_schema) is the intended cross-language contract for future Go/Rust pods.
- Several meeting decisions are **not yet reflected** in the code: gRPC :4317 transport (D4), 100%-identical GCP telemetry (D3), versioned/published inter-pod contracts (D8), and the Black-Friday-style scale anomaly (D10).
- The user is Vinícius (viniaperes), on Pod 1 (Generator) alongside Caio. Per the user's constraint, **the OTel Collector and ClickStack are out of scope** — those belong to Pods 2 and 3.

**Technical Context Observed (for Define):**

| Aspect | Observation | Implication |
|--------|-------------|-------------|
| Likely Location | `src/otelgen/` (signals, scenarios, exporters, contract) + `contract/` YAML + new `contract/schema/` for the published artifact | Changes are concentrated in the generation core and the contract layer |
| Relevant KB Domains | OpenTelemetry semantic conventions, GCP Cloud Monitoring / resource detector, OTLP transport | Patterns to consult for the GCP fidelity work |
| IaC Patterns | `Dockerfile` + `docker-compose.yaml` already present; no cloud IaC | No infra changes; generator stays containerized |

---

## Discovery Questions & Answers

| # | Question | Answer | Impact |
|---|----------|--------|--------|
| 1 | How do we ground the "real GCP" telemetry shape? | **Research from official conventions** (OTel GCP resource detector + Cloud Monitoring descriptors) | No live sample dependency; profile modeled from docs and flagged as research-grounded, reconciled later against a real capture |
| 2 | How much do we care about backward compatibility? | **Break freely — no consumers yet** | gRPC:4317 default, rate-semantics fix, and trace correlation may change output; tests are updated to new behavior, old defaults not preserved |
| 3 | How formal should the versioned output contract be? | **Version field + machine-readable schema** | Add `version:` to each contract YAML AND publish a JSON Schema describing the OTLP resource/attribute/signal shape Pod 2 validates against |
| 4 | How should distributed traces be modeled across `depends_on`? | **One trace per pipeline run, root at sources** | Engine emits correlated traces: root spans at source components, child spans for downstream sharing trace_id + parent_span_id |
| 5 | How many GCP metric descriptors do we model now? | **Representative subset per component type** | ~1–2 real Cloud Monitoring descriptors per component type plus generic latency/error; full coverage deferred |
| 6 | What surge anomaly do we add (Black Friday)? | **Both traffic_surge + pod_autoscale** | Volume-multiplier injector + rising replica/instance-count metric; depends on the rate/volume fix |

**Minimum Questions:** 3 ✅ (6 asked)

---

## Sample Data Inventory

> Samples improve LLM accuracy through in-context learning and few-shot prompting.

| Type | Location | Count | Notes |
|------|----------|-------|-------|
| Input files | N/A | 0 | Generator produces data; no input samples |
| Output examples | `README.md` query examples + current generator output | — | Current (invented) shape; to be replaced |
| Ground truth | **None captured yet** | 0 | Decision #1: research official GCP/OTel conventions instead of a live sample. A real GCP OTLP capture remains the future trust-but-verify fixture (Caio's A9). |
| Related code | `src/otelgen/` (full implementation) | — | Existing patterns to reuse: contract loader, injector registry, exporter ABC |

**How samples will be used:**

- Official OTel/GCP convention references become the spec for `provider_profiles/gcp.yaml` and the new metric catalog.
- A representative researched payload will be committed as a golden fixture for snapshot tests, replaced by a real capture when available.

---

## Approaches Explored

### Approach A: Layered single PR — contract → core → edges ⭐ Recommended

**Description:** Implement all 8 suggestions in one branch/PR, but internally ordered into three layers so each builds on the last:
1. **Contract layer:** add `version:` to all contract YAML + validation; research-ground `gcp.yaml`; add metric-descriptor catalog; publish the machine-readable JSON Schema output contract.
2. **Generation core:** refactor `SignalFactory` + `ScenarioEngine` for one-trace-per-run correlation; fix `base_rate`/`--rate` volume semantics.
3. **Edges:** flip OTLP default to gRPC :4317; add `traffic_surge` + `pod_autoscale` injectors + a Black-Friday scenario; demote the direct/ClickHouse path (dev-only) and clarify ownership; add `--dry-run`.

**Pros:**
- Each layer is independently reviewable inside the PR; reviewers can read it top-down.
- The contract layer lands first, so the core refactor is validated against the published schema.
- Matches the meeting's "contract is the handoff" principle.

**Cons:**
- One large PR is harder to review than several small ones (mitigated by clear commit-per-layer structure).

**Why Recommended:** It respects the user's "all at once" constraint while keeping a sane internal dependency order; the contract is defined before the code that must satisfy it.

---

### Approach B: Edges-first quick wins, then realism

**Description:** Land the cheap decisions first (gRPC default, scope cleanup, `--dry-run`), then do GCP fidelity, trace correlation, and rate fixes.

**Pros:**
- Fast visible progress; the transport decision (a literal meeting decision) is satisfied immediately.

**Cons:**
- The realism refactor would re-touch files just changed; more churn.
- Contract artifact would land after the code it describes — backwards from the meeting's intent.

---

### Approach C: Big-bang simultaneous rewrite

**Description:** Rewrite `factory.py` + `engine.py` + contracts together in a single pass without internal layering.

**Pros:**
- Potentially fewer intermediate states.

**Cons:**
- Hardest to review; highest risk of correlated bugs across correlation + volume + metrics at once.
- No checkpoint to validate the contract before the core depends on it.

---

## Data Engineering Context

### Source Systems
| Source | Type | Volume Estimate | Current Freshness |
|--------|------|-----------------|-------------------|
| Synthetic generator (self) | OTLP emitter | Configurable via `--rate`/`--window`/`--step` | Backfill (historical) + stream (real-time) |

### Data Flow Sketch
```text
OtelGen (Pod 1)  ──OTLP gRPC :4317──►  OTel Collector (Pod 2)  ──►  ClickStack (Pod 3)
   ▲ this feature touches only here          (out of scope)            (out of scope)
```

### Key Data Questions Explored
| # | Question | Answer | Impact |
|---|----------|--------|--------|
| 1 | What transport does the canonical path use? | OTLP gRPC :4317 | New default; HTTP stays selectable |
| 2 | What freshness is required? | Real-time for stream mode; historical for backfill | Both already exist; volume fix makes stream realistic |
| 3 | Who consumes the output? | Pod 2 Collector → Pod 3 ClickStack → Phase 2 Crew | Output contract + trace correlation serve the Diagnoser's causality reasoning |

---

## Selected Approach

| Attribute | Value |
|-----------|-------|
| **Chosen** | Approach A — Layered single PR |
| **User Confirmation** | 2026-05-28 (via structured decisions) |
| **Reasoning** | Honors the "all at once / single PR" constraint while ordering work so the versioned contract is defined before the code that must satisfy it |

---

## Key Decisions Made

| # | Decision | Rationale | Alternative Rejected |
|---|----------|-----------|----------------------|
| 1 | Research-ground the GCP profile from official OTel/GCP conventions | No live tenant access; conventions are authoritative and reconcilable later | Waiting for a captured sample (blocks progress) |
| 2 | Break output compatibility freely | No downstream consumers exist yet (Pod 2 unbuilt) | Preserving old defaults (needless surface area) |
| 3 | Publish a machine-readable JSON Schema as the Pod 1→2 contract | Strongest "Lego" handoff; lets Pod 2 validate programmatically | Docs-only or version-field-only (weaker handoff) |
| 4 | One trace per pipeline run rooted at source components | Gives the Phase 2 Diagnoser real causal trace trees | Per-component traces with span links (weaker causality) |
| 5 | Representative subset of GCP metric descriptors | YAGNI-balanced fidelity for a synthetic generator | Full descriptor coverage (large maintenance surface) |
| 6 | Add both `traffic_surge` and `pod_autoscale` injectors | Reproduces Luan's Black Friday 30→200-pod scenario end-to-end | Volume-only (misses the replica-count signal) |
| 7 | Keep the direct→ClickHouse exporter as a dev-only path | Meeting rejected it for the main flow; Pod 3 owns the CH schema | Removing it (loses a useful local test path) |

---

## Features Removed (YAGNI)

| Feature Suggested | Reason Removed | Can Add Later? |
|-------------------|----------------|----------------|
| Full GCP Cloud Monitoring metric-descriptor coverage | A representative subset is enough to exercise the Collector and Crew | Yes |
| AWS / Azure / Databricks provider profiles | GCP-first per meeting D2; profiles are additive YAML later | Yes |
| Deep reconciliation of `clickhouse_schema.yaml` with real ClickStack tables | Direct path is non-canonical; Pod 3 owns the CH schema | Yes |
| Preserving HTTP/4318 as the default transport | Decision #2 — break freely; HTTP remains selectable, just not default | N/A (still selectable) |
| Span-link-based trace model | Superseded by the stronger one-trace-per-run model (decision #4) | No |

---

## Incremental Validations

| Section | Presented | User Feedback | Adjusted? |
|---------|-----------|---------------|-----------|
| Grounding / back-compat / contract formality | ✅ | Research conventions; break freely; version + JSON Schema | No |
| Trace model / metric scope / surge anomaly | ✅ | One-trace-per-run; subset; both surge injectors | No |
| Overall approach (layered single PR) | ✅ | Confirmed via "all at once / single PR" constraint | No |

**Minimum Validations:** 2 ✅ (3 completed)

---

## Suggested Requirements for /define

### Problem Statement (Draft)
The OtelGen generator works but diverges from the May 26 meeting decisions and lacks the realism the Phase 2 Crew needs: wrong default transport, invented (not GCP-faithful) telemetry, unversioned/unpublished inter-pod contracts, broken volume semantics, uncorrelated traces, and no scale-surge anomaly.

### Target Users (Draft)
| User | Pain Point |
|------|------------|
| Pod 2 (Collector) | No versioned, machine-readable contract describing what they'll receive; wrong port assumption |
| Pod 3 / Phase 2 Crew | Telemetry isn't GCP-faithful and traces aren't causally connected, undermining anomaly detection |
| Pod 1 (Vinícius, Caio) | `--rate` is dead config; volume isn't realistic; can't demo the Black Friday scenario |

### Success Criteria (Draft)
- [ ] OTLP **gRPC :4317** is the default transport; a test asserts the gRPC exporters are built.
- [ ] `provider_profiles/gcp.yaml` uses real GCP/OTel resource-detector keys; a representative set of real Cloud Monitoring metric descriptors is emitted; a golden fixture snapshot test passes.
- [ ] Every contract YAML carries a validated `version:` field; a machine-readable JSON Schema of the OTLP output shape is published under `contract/` and validated in CI.
- [ ] A single tick produces causally-connected traces (root at source components, children sharing trace_id + parent_span_id) following `depends_on`.
- [ ] Per-tick emission volume is proportional to `base_rate * step` and capped by `--rate`; both are demonstrably honored.
- [ ] `traffic_surge` and `pod_autoscale` injectors exist with a Black-Friday scenario YAML; the surge changes observable volume and emits a rising replica/instance-count metric.
- [ ] The direct→ClickHouse path logs a non-canonical warning; README documents Pod-3 ownership of the CH schema.
- [ ] `--dry-run` validates contracts and estimates signal counts without exporting.

### Constraints Identified
- **Single PR / coordinated change** — not split across PRs.
- **Out of scope:** the OTel Collector and ClickStack/ClickHouse infrastructure (Pods 2 and 3).
- Protected `main`; work on a feature branch with a PR (D12).
- Python generator stays containerized; no cloud IaC.

### Out of Scope (Confirmed)
- Building or configuring the OTel Collector or ClickStack.
- AWS/Azure/Databricks provider profiles.
- Full GCP metric-descriptor coverage.
- Detection/diagnosis logic (Phase 2 Crew).

---

## Session Summary

| Metric | Value |
|--------|-------|
| Questions Asked | 6 |
| Approaches Explored | 3 |
| Features Removed (YAGNI) | 5 |
| Validations Completed | 3 |
| Duration | ~1 session |

---

## Next Step

**Ready for:** `/define .claude/sdd/features/BRAINSTORM_OTELGEN_FIDELITY_UPGRADE.md`
