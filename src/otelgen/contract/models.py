from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Duration parsing
# ---------------------------------------------------------------------------

_DURATION_RE = re.compile(r"^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$")


def parse_duration(value: str) -> timedelta:
    """Parse a human duration string such as '6h', '30m', '10s', '1h30m' into a timedelta."""
    if isinstance(value, timedelta):
        return value
    m = _DURATION_RE.match(str(value).strip())
    if not m or not any(m.groups()):
        raise ValueError(
            f"Cannot parse duration {value!r}. Expected format like '6h', '30m', '10s', '1h30m'."
        )
    hours = int(m.group(1) or 0)
    minutes = int(m.group(2) or 0)
    seconds = int(m.group(3) or 0)
    return timedelta(hours=hours, minutes=minutes, seconds=seconds)


# ---------------------------------------------------------------------------
# Topology models
# ---------------------------------------------------------------------------


class ComponentSpec(BaseModel):
    name: str
    type: str
    service_name: str
    depends_on: list[str] = Field(default_factory=list)
    base_rate: float = Field(gt=0, description="Baseline events per second")
    base_latency_ms: float = Field(gt=0, description="Baseline latency in milliseconds")
    error_ratio: float = Field(ge=0.0, le=1.0, description="Baseline error rate [0,1]")


class TopologyConfig(BaseModel):
    components: list[ComponentSpec]

    @model_validator(mode="after")
    def _unique_names(self) -> TopologyConfig:
        names = [c.name for c in self.components]
        if len(names) != len(set(names)):
            raise ValueError("Component names must be unique within a topology file.")
        return self

    @model_validator(mode="after")
    def _depends_on_exist(self) -> TopologyConfig:
        names = {c.name for c in self.components}
        for comp in self.components:
            for dep in comp.depends_on:
                if dep not in names:
                    raise ValueError(
                        f"Component '{comp.name}' depends_on '{dep}' which is not defined."
                    )
        return self


# ---------------------------------------------------------------------------
# Provider profile models
# ---------------------------------------------------------------------------


class ComponentTypeProfile(BaseModel):
    """Resource attributes emitted for a specific component type."""

    model_config = {"extra": "allow"}

    gcp_resource_type: str = Field(alias="gcp.resource.type", default="generic_node")

    def extra_attrs(self) -> dict[str, str]:
        return {k: str(v) for k, v in self.model_extra.items()}  # type: ignore[union-attr]


class ProviderProfile(BaseModel):
    name: str
    cloud_provider: str = Field(alias="cloud.provider")
    gcp_project_id: str = Field(alias="gcp.project_id")
    component_types: dict[str, dict[str, Any]] = Field(
        default_factory=dict,
        description="Per-component-type resource attribute overrides",
    )

    def resource_attrs_for(self, component: ComponentSpec) -> dict[str, str]:
        base: dict[str, str] = {
            "cloud.provider": self.cloud_provider,
            "gcp.project_id": self.gcp_project_id,
        }
        overrides = self.component_types.get(component.type, {})
        base.update({k: str(v) for k, v in overrides.items()})
        return base


# ---------------------------------------------------------------------------
# Scenario / phase models
# ---------------------------------------------------------------------------


class PhaseSpec(BaseModel):
    type: str = Field(description="Injector type: failure_spike | latency_degradation | stalled_job")
    target: str = Field(description="Component name this phase targets")
    start_offset: timedelta
    duration: timedelta
    magnitude: float = Field(ge=0.0, description="Injector-specific intensity parameter")

    @field_validator("start_offset", "duration", mode="before")
    @classmethod
    def _parse_duration(cls, v: Any) -> timedelta:
        if isinstance(v, timedelta):
            return v
        return parse_duration(str(v))


class ScenarioConfig(BaseModel):
    name: str
    extends: str | None = None
    phases: list[PhaseSpec] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Schema / ClickHouse models
# ---------------------------------------------------------------------------


class TableSpec(BaseModel):
    name: str
    columns: dict[str, str] = Field(
        description="Mapping of canonical field name to ClickHouse column name"
    )

    @property
    def ordered_columns(self) -> list[str]:
        """Ordered list of ClickHouse column names (insertion order)."""
        return list(self.columns.values())

    def canonical_to_ch(self, canonical_field: str) -> str:
        """Return the ClickHouse column name for a given canonical field."""
        try:
            return self.columns[canonical_field]
        except KeyError as exc:
            raise KeyError(
                f"Canonical field '{canonical_field}' not found in table '{self.name}' mapping."
            ) from exc

    def ch_to_canonical(self, ch_column: str) -> str:
        """Reverse lookup: ClickHouse column name → canonical field name."""
        for canonical, ch in self.columns.items():
            if ch == ch_column:
                return canonical
        raise KeyError(
            f"ClickHouse column '{ch_column}' not found in table '{self.name}' mapping."
        )


class SchemaConfig(BaseModel):
    batch_size: int = Field(gt=0, default=5000)
    tables: dict[str, TableSpec]

    @model_validator(mode="after")
    def _required_tables(self) -> SchemaConfig:
        required = {"logs", "traces", "metrics"}
        missing = required - set(self.tables.keys())
        if missing:
            raise ValueError(
                f"clickhouse_schema.yaml must define tables for: {sorted(missing)}"
            )
        return self
