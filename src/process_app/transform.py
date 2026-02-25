"""Pure transformation pipeline for process-step CSV data."""

from __future__ import annotations

import logging
from typing import Callable

import pandas as pd

LOGGER = logging.getLogger(__name__)

ACTION_CATEGORY_RULES: dict[str, tuple[str, ...]] = {
    "intake": ("receive", "intake", "ingest"),
    "validation": ("validate", "review", "check", "verify", "qa"),
    "routing": ("route", "assign", "dispatch"),
    "processing": ("create", "update", "process", "generate"),
    "notification": ("send", "notify", "email", "message"),
}


def _copy_input(df: pd.DataFrame) -> pd.DataFrame:
    """Return a deep copy to ensure the input frame is not mutated."""
    return df.copy(deep=True)


def _ensure_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure optional columns needed by the pipeline exist."""
    result = df.copy(deep=True)
    for col in ("step_id", "actor", "action", "timestamp", "duration_seconds"):
        if col not in result.columns:
            result[col] = pd.NA
            LOGGER.warning("Missing expected column '%s'; created with null values", col)
    if "notes" not in result.columns:
        result["notes"] = pd.NA
        LOGGER.info("Added missing optional column 'notes'")
    return result


def _standardize_step_id(df: pd.DataFrame) -> pd.DataFrame:
    """Convert step_id to a trimmed pandas string column."""
    result = df.copy(deep=True)
    original = result["step_id"]
    standardized = original.astype("string").str.strip()
    changed_count = int((original.astype("string") != standardized).fillna(False).sum())
    LOGGER.info("Standardized step_id values; changed=%s", changed_count)
    result["step_id"] = standardized
    return result


def _parse_timestamps(df: pd.DataFrame) -> pd.DataFrame:
    """Parse timestamp column to datetime, coercing invalid values to NaT."""
    result = df.copy(deep=True)
    original = result["timestamp"]
    parsed = pd.to_datetime(original, errors="coerce")
    parse_failures = int((original.notna() & parsed.isna()).sum())
    LOGGER.info("Parsed timestamps; parse_failures=%s", parse_failures)
    result["timestamp"] = parsed
    return result


def _standardize_actor_action_casing(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize actor to title case and action to lowercase."""
    result = df.copy(deep=True)

    actor_before = result["actor"].astype("string")
    actor_after = actor_before.str.strip().str.title()
    actor_changed = int((actor_before != actor_after).fillna(False).sum())
    result["actor"] = actor_after

    action_before = result["action"].astype("string")
    action_after = action_before.str.strip().str.lower()
    action_changed = int((action_before != action_after).fillna(False).sum())
    result["action"] = action_after

    LOGGER.info(
        "Standardized actor/action casing; actor_changed=%s action_changed=%s",
        actor_changed,
        action_changed,
    )
    return result


def _coerce_duration_seconds(df: pd.DataFrame) -> pd.DataFrame:
    """Convert duration_seconds to numeric and fill missing/invalid values with 0."""
    result = df.copy(deep=True)
    original = result["duration_seconds"]
    numeric = pd.to_numeric(original, errors="coerce")
    invalid_or_missing = int(numeric.isna().sum())
    result["duration_seconds"] = numeric.fillna(0)
    LOGGER.info(
        "Coerced duration_seconds to numeric; filled_with_zero=%s",
        invalid_or_missing,
    )
    return result


def _categorize_action_value(action: object) -> str:
    """Map a normalized action string to a broad category."""
    if not isinstance(action, str):
        return "other"

    text = action.strip().lower()
    if not text:
        return "other"

    for category, keywords in ACTION_CATEGORY_RULES.items():
        if any(keyword in text for keyword in keywords):
            return category
    return "other"


def _add_action_category(df: pd.DataFrame) -> pd.DataFrame:
    """Add action_category derived from simple keyword rules."""
    result = df.copy(deep=True)
    result["action_category"] = result["action"].map(_categorize_action_value)
    LOGGER.info(
        "Derived action_category values; unique_categories=%s",
        int(result["action_category"].nunique(dropna=False)),
    )
    return result


def _add_has_notes(df: pd.DataFrame) -> pd.DataFrame:
    """Add has_notes boolean column based on trimmed note presence."""
    result = df.copy(deep=True)
    notes = result["notes"].astype("string").str.strip()
    result["has_notes"] = notes.notna() & notes.ne("")
    LOGGER.info("Derived has_notes; true_count=%s", int(result["has_notes"].sum()))
    return result


def _remove_exact_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Drop exact duplicate rows and log how many were removed."""
    before = len(df)
    result = df.drop_duplicates().reset_index(drop=True)
    removed = before - len(result)
    LOGGER.info("Removed exact duplicate rows; removed=%s", removed)
    return result


def transform(df: pd.DataFrame) -> pd.DataFrame:
    """Apply the full process-step transformation pipeline.

    The input DataFrame is never mutated in-place.
    """
    pipeline: tuple[Callable[[pd.DataFrame], pd.DataFrame], ...] = (
        _copy_input,
        _ensure_columns,
        _standardize_step_id,
        _parse_timestamps,
        _standardize_actor_action_casing,
        _coerce_duration_seconds,
        _add_action_category,
        _add_has_notes,
        _remove_exact_duplicates,
    )

    result = df
    for step in pipeline:
        result = step(result)
    return result


def normalize_process_steps(df: pd.DataFrame) -> pd.DataFrame:
    """Backward-compatible alias for the new transform pipeline."""
    return transform(df)
