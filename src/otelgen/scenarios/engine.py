from __future__ import annotations

import random
from collections.abc import Iterable, Iterator

from otelgen.contract.models import ScenarioConfig
from otelgen.model import Signal
from otelgen.scenarios.base import EmissionState
from otelgen.signals.factory import SignalFactory
from otelgen.topology import Topology


class ScenarioEngine:
    """Orchestrates baseline + anomaly emission over a sequence of ticks."""

    def __init__(
        self,
        topology: Topology,
        scenario: ScenarioConfig,
        factory: SignalFactory,
        rng: random.Random,
    ) -> None:
        self._topology = topology
        self._scenario = scenario
        self._factory = factory
        self._rng = rng

    def run(
        self,
        ticks: Iterable[int],
        window_start_unix_nano: int,
    ) -> Iterator[Signal]:
        import otelgen.scenarios.anomalies as _anomalies_mod  # noqa: F401 — registers injectors

        injectors_map = _anomalies_mod.injectors_for_phases(
            self._scenario.phases,
            window_start_unix_nano,
        )

        for t in ticks:
            for node in self._topology.topological_order():
                spec = node.spec

                # Probabilistic emission: respect base_rate per tick.
                # base_rate is events/second; we emit with p=min(1,base_rate * step_s).
                # Without explicit step size here, treat each tick as a unit opportunity
                # and let base_rate gate emission (rate ≥ 1 always emits).
                if spec.base_rate < 1.0:
                    if self._rng.random() >= spec.base_rate:
                        continue

                state = EmissionState(
                    error_ratio=spec.error_ratio,
                    latency_mult=1.0,
                    silenced=False,
                )

                for injector in injectors_map.get(spec.name, []):
                    if injector.applies_at(t):
                        injector.apply(state)

                yield from self._factory.build_for_component(spec, t, state)
