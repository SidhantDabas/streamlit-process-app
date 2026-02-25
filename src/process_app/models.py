"""Schema metadata and models for process step records."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
from typing import Collection, Mapping, Optional

LOGGER = logging.getLogger(__name__)

REQUIRED_COLUMNS = [
    "step_id",
    "actor",
    "action",
    "timestamp",
    "duration_seconds",
]

OPTIONAL_COLUMNS = [
    "notes",
    "status",
    "case_id",
    "source_system",
]


@dataclass(frozen=True, slots=True)
class ColumnSpec:
    """Expected schema details for a process-step CSV column.

    ``dtype`` is intentionally coarse (for example ``string``, ``datetime``,
    ``float``) so downstream validation logic can map it to pandas behavior.
    """

    dtype: str
    required: bool
    description: str
    allowed_values: frozenset[str] | None = None


DEFAULT_ALLOWED_VALUES: dict[str, set[str]] = {
    "actor": {
        "IntakeBot",
        "Ops Analyst",
        "Rules Engine",
        "Fulfillment Agent",
        "QA Reviewer",
        "Notifier",
    },
    "action": {
        "Receive request",
        "Validate payload",
        "Route case",
        "Create work item",
        "Review output",
        "Send confirmation",
    },
    "status": {"queued", "in_progress", "completed", "failed"},
}


def get_column_specs(
    allowed_values_overrides: Mapping[str, Collection[str]] | None = None,
) -> dict[str, ColumnSpec]:
    """Build column specs with configurable allowed-value examples.

    The override mapping replaces the example set for any provided column key.
    """
    effective_allowed: dict[str, set[str]] = {
        key: set(values) for key, values in DEFAULT_ALLOWED_VALUES.items()
    }
    if allowed_values_overrides:
        for key, values in allowed_values_overrides.items():
            effective_allowed[key] = set(values)
        LOGGER.debug(
            "Applied allowed-values overrides for columns: %s",
            sorted(allowed_values_overrides.keys()),
        )

    specs = {
        "step_id": ColumnSpec(
            dtype="string",
            required=True,
            description="Unique process-step identifier.",
        ),
        "actor": ColumnSpec(
            dtype="string",
            required=True,
            description="System or person performing the step.",
            allowed_values=frozenset(effective_allowed.get("actor", set())) or None,
        ),
        "action": ColumnSpec(
            dtype="string",
            required=True,
            description="Action taken during the process step.",
            allowed_values=frozenset(effective_allowed.get("action", set())) or None,
        ),
        "timestamp": ColumnSpec(
            dtype="datetime",
            required=True,
            description="Step execution timestamp (ISO-8601 preferred).",
        ),
        "duration_seconds": ColumnSpec(
            dtype="float",
            required=True,
            description="Elapsed step duration in seconds.",
        ),
        "notes": ColumnSpec(
            dtype="string",
            required=False,
            description="Free-form notes or annotations.",
        ),
        "status": ColumnSpec(
            dtype="string",
            required=False,
            description="Processing state for the step.",
            allowed_values=frozenset(effective_allowed.get("status", set())) or None,
        ),
        "case_id": ColumnSpec(
            dtype="string",
            required=False,
            description="Optional business case or request identifier.",
        ),
        "source_system": ColumnSpec(
            dtype="string",
            required=False,
            description="Originating system name.",
        ),
    }
    LOGGER.debug("Built %s column specs", len(specs))
    return specs


COLUMN_SPECS = get_column_specs()


@dataclass(slots=True)
class ProcessStep:
    """Canonical representation of a process step row."""

    step_id: str
    actor: str
    action: str
    timestamp: datetime
    duration_seconds: float
    notes: Optional[str] = None
