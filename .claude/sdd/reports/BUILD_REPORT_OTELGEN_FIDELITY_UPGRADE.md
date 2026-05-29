# BUILD REPORT: OtelGen Fidelity & Contract Upgrade

> Implementation report for OTELGEN_FIDELITY_UPGRADE

## Metadata

| Attribute | Value |
|-----------|-------|
| **Feature** | OTELGEN_FIDELITY_UPGRADE |
| **Date** | 2026-05-28 |
| **Author** | build-agent |
| **DEFINE** | [DEFINE_OTELGEN_FIDELITY_UPGRADE.md](../features/DEFINE_OTELGEN_FIDELITY_UPGRADE.md) |
| **DESIGN** | [DESIGN_OTELGEN_FIDELITY_UPGRADE.md](../features/DESIGN_OTELGEN_FIDELITY_UPGRADE.md) |
| **Status** | Complete |

---

## Summary

| Metric | Value |
|--------|-------|
| **Tasks Completed** | 31/31 |
| **Files Created** | 7 (src + contract + tests) |
| **Files Modified** | 21 (src, contract YAML, tests, README, pyproject) |
| **Lines of Code** | ~831 insertions / ~140 deletions (excl. pre-existing unrelated deletes) |
| **Tests Passing** | 176/176 unit (integration skips without Docker) |
| **Lint** | ruff: All checks passed |
| **Build approach** | Single coordinated change (one branch/PR), layered: contract → core → edges |

---

## Task Execution

| # | Task | Agent | Status | Notes |
|---|------|-------|--------|-------|
| 1 | `contract/models.py` — `VersionedContract`, `ProviderProfile` redesign, `MetricDescriptor`, `PhaseSpec.params` | (direct) | ✅ | |
| 2 | `contract/loader.py` — pass `version` through scenario merge | (direct) | ✅ | |
| 3 | `config.py` — gRPC defaults, `dry_run`, `otlp_insecure` | (direct) | ✅ | |
| 4 | `exporters/otlp.py` — gRPC default + `insecure` | (direct) | ✅ | Fixed latent TLS bug |
| 5 | `exporters/base.py` — forward `insecure` | (direct) | ✅ | |
| 6 | `scenarios/base.py` — `EmissionState.volume_mult`, `.autoscale_replicas` | (direct) | ✅ | |
| 7 | `scenarios/anomalies.py` — `traffic_surge`, `pod_autoscale` | (direct) | ✅ | |
| 8 | `signals/factory.py` — `build_event` + catalog metrics + autoscale gauge | (direct) | ✅ | |
| 9 | `scenarios/engine.py` — volume-driven, rate-capped, correlated loop | (direct) | ✅ | |
| 10 | `cli.py` — gRPC defaults, `--dry-run`, direct warning, engine wiring | (direct) | ✅ | |
| 11 | `contract/output_schema.py` (new) | (direct) | ✅ | |
| 12 | `contract/provider_profiles/gcp.yaml` — real GCP keys + metric catalog | (direct) | ✅ | |
| 13 | `contract/scenarios/black_friday.yaml` (new) | (direct) | ✅ | |
| 14 | `contract/schema/otlp_output.schema.json` (new) | (direct) | ✅ | |
| 15 | `version:` added to 6 contract YAML files | (direct) | ✅ | |
| 16 | `pyproject.toml` — `jsonschema` dev dep | (direct) | ✅ | |
| 17 | Tests: new `test_volume.py`, `test_output_contract.py`, `test_golden.py` | (direct) | ✅ | |
| 18 | Tests: augmented anomalies/cli/otlp/contract_loader/signal_factory | (direct) | ✅ | |
| 19 | `contract/golden/baseline_seed42.jsonl` (new, generated) | (direct) | ✅ | 279 signals |
| 20 | `README.md` — defaults, contracts, dry-run, scenarios, direct dev-only | (direct) | ✅ | |

> Agents: the build was executed directly (the configured subagents were not separately
> dispatched); all work followed the DESIGN code patterns.

---

## Files Created

| File | Agent | Verified |
| ---- | ----- | -------- |
| `src/otelgen/contract/output_schema.py` | (direct) | ✅ |
| `contract/scenarios/black_friday.yaml` | (direct) | ✅ |
| `contract/schema/otlp_output.schema.json` | (direct) | ✅ |
| `contract/golden/baseline_seed42.jsonl` | (direct) | ✅ |
| `tests/unit/test_volume.py` | (direct) | ✅ |
| `tests/unit/test_output_contract.py` | (direct) | ✅ |
| `tests/unit/test_golden.py` | (direct) | ✅ |

---

## Verification Results

### Lint Check

```text
$ python3 -m ruff check src/ tests/
All checks passed!
```

**Status:** ✅ Pass

### Type Check

```text
mypy is not configured in pyproject.toml (no [tool.mypy]); type-check step skipped.
Code uses from __future__ import annotations + type hints throughout.
```

**Status:** ⏭️ Skipped (not configured)

### Tests

```text
$ PYTHONPATH=src pytest tests/unit -q
176 passed, 1 warning in ~20s
```

The warning is pre-existing (`Unknown config option: pythonpath` from the installed pytest
version) and unrelated to this change. Integration test (`tests/integration/test_e2e_clickhouse.py`)
skips cleanly without Docker and required no changes (engine defaults cover the new params; it
loads the now-versioned contract).

**Status:** ✅ 176/176 unit pass

---

## Autonomous Decisions

| # | Decision Point | Options Considered | Chose | Rationale |
|---|----------------|--------------------|-------|-----------|
| 1 | Factory API vs. existing tests | (a) rewrite `build_for_component` and update all tests; (b) keep it as a backward-compat wrapper over new `build_event` | (b) wrapper | Smallest correct change; preserves the existing single-event API while the engine uses `build_event` for correlation |
| 2 | `version` field default | (a) optional with default; (b) required (no default) | (b) required | AT-006 demands that a file *without* `version` fails; updated the 2 direct `SchemaConfig(...)` test constructions to pass `version` |
| 3 | Autoscale metric name | (a) invent `k8s.deployment.available_replicas`; (b) reuse a Cloud Monitoring descriptor | (a) | No clean public GCP replica-count descriptor; an OTel-style k8s name is clearest. Logged as representative |
| 4 | Metric catalog location | (a) separate `metric_catalog/` dir; (b) fold into provider profile | (b) | One file per cloud = one contract; less loader surface (DESIGN D2) |
| 5 | Volume vs. per-component rate under "one trace per run" | (a) single root-to-leaf traversal; (b) per-component volume + upstream linkage | (b) | Honors per-component `base_rate` (AT-009) while keeping root-anchored traces (AT-008); per DESIGN D4 |
| 6 | Golden fixture determinism | wall-clock ticks vs. fixed ticks | fixed ticks + fixed seed + fixed run_id | `backfill_ticks` defaults to `now`; fixed ticks make the snapshot byte-stable |
| 7 | `test_stalled_job` correctness | keep wall-clock ticks (stall never fires; 55s runtime) vs. explicit aligned ticks | aligned ticks, low volume | Original draft didn't actually exercise the stall and was slow; rewrote to assert real silencing in ~0.05s |

---

## Deviations from Design

| Deviation | Reason | Impact |
|-----------|--------|--------|
| Build executed directly rather than via dispatched specialist agents | Single-context coordinated change; faster and avoids cross-agent handoff churn | None — DESIGN code patterns followed verbatim |
| Integration test (manifest #29) not modified | It loads the versioned contract and engine defaults cover new params; no change needed | None |

---

## Acceptance Test Verification

| ID | Scenario | Status | Evidence |
|----|----------|--------|----------|
| AT-001 | gRPC default transport | ✅ | `test_otlp_exporter.TestGrpcDefaultAndInsecure`, `test_cli.TestGrpcDefault` |
| AT-002 | HTTP still selectable | ✅ | `test_otlp_exporter` http construction tests (unchanged, pass) |
| AT-003 | GCP-faithful resource attrs | ✅ | `test_signal_factory.test_cloud_platform_present` / `test_cloud_account_id_present` |
| AT-004 | Real metric descriptor | ✅ | `test_signal_factory.test_includes_real_gcp_metric_descriptor` |
| AT-005 | Golden fixture stable | ✅ | `test_golden.test_generation_matches_golden` (279-signal snapshot) |
| AT-006 | Contract version required | ✅ | `test_contract_loader.test_missing_version_raises_contract_error` |
| AT-007 | Output validates vs JSON Schema | ✅ | `test_output_contract.test_generated_signals_validate_against_schema` (0 violations) |
| AT-008 | Trace correlation | ✅ | `test_volume.TestTraceCorrelation` (trace spans ≥2 components; children reference valid parents) |
| AT-009 | Volume proportional to rate | ✅ | `test_volume.TestVolumeScalesWithRate` (step scaling + `--rate` cap) |
| AT-010 | Black-Friday surge | ✅ | `test_anomalies` traffic_surge/pod_autoscale + functional check (replicas ramp 30→…) |
| AT-011 | Direct path warning | ✅ | `test_cli.TestDirectDeliveryWarning` |
| AT-012 | Dry run | ✅ | `test_cli.TestDryRun` (exits 0, no exporter built, counts printed) |

---

## Blockers

None.

---

## Notes / Follow-ups

- **GCP fidelity is research-grounded, not sample-verified** (DEFINE A-001). The metric descriptor names in `gcp.yaml` (e.g. `pubsub.googleapis.com/topic/send_message_operation_count`) should be confirmed against current Cloud Monitoring docs and reconciled against a real GCP OTLP capture (Caio's trust-but-verify, A9). The profile is flagged *unverified* in-file and in the README.
- **Downstream per-component rate** is honored per component; the `--rate` cap is global and **logged** when it engages (no silent truncation).
- **`jsonschema`** is a new `[dev]` dependency; it was installed in this environment to run `test_output_contract`.
- Pre-existing unrelated working-tree deletions (e.g. `docs/architecture.drawio`, older meeting notes) were left untouched.

---

## Final Status

### Overall: ✅ COMPLETE

**Completion Checklist:**

- [x] All tasks from manifest completed
- [x] All verification checks pass (ruff clean)
- [x] All tests pass (176/176 unit)
- [x] No blocking issues
- [x] Acceptance tests verified (AT-001 → AT-012)
- [x] Ready for /ship

---

## Next Step

**If Complete:** `/ship .claude/sdd/features/DEFINE_OTELGEN_FIDELITY_UPGRADE.md`
