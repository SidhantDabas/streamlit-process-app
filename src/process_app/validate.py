"""Validation utilities for process-step DataFrames."""

from __future__ import annotations

import logging
from typing import Iterable

import pandas as pd

try:
    from .models import COLUMN_SPECS, REQUIRED_COLUMNS
except Exception:  # pragma: no cover - defensive fallback for partial environments
    COLUMN_SPECS = {}
    REQUIRED_COLUMNS = ["step_id", "actor", "action", "timestamp", "duration_seconds"]

LOGGER = logging.getLogger(__name__)

ISSUE_COLUMNS = ["issue_type", "row_index", "column", "value", "details"]
MAX_REASONABLE_DURATION_SECONDS = 86400


def _empty_issues() -> pd.DataFrame:
    """Return an empty issues DataFrame with stable columns and nullable dtypes."""
    return pd.DataFrame(
        {
            "issue_type": pd.Series(dtype="string"),
            "row_index": pd.Series(dtype="Int64"),
            "column": pd.Series(dtype="string"),
            "value": pd.Series(dtype="string"),
            "details": pd.Series(dtype="string"),
        }
    )


def _single_issue(
    issue_type: str,
    details: str,
    row_index: int | None = None,
    column: str | None = None,
    value: str | None = None,
) -> pd.DataFrame:
    """Create a one-row issues DataFrame."""
    frame = pd.DataFrame(
        [
            {
                "issue_type": issue_type,
                "row_index": row_index,
                "column": column,
                "value": value,
                "details": details,
            }
        ]
    )
    return _coerce_issue_dtypes(frame)


def _coerce_issue_dtypes(issues: pd.DataFrame) -> pd.DataFrame:
    """Normalize issue column dtypes and ordering."""
    if issues.empty:
        return _empty_issues()

    result = issues.reindex(columns=ISSUE_COLUMNS).copy()
    result["issue_type"] = result["issue_type"].astype("string")
    result["row_index"] = result["row_index"].astype("Int64")
    result["column"] = result["column"].astype("string")
    result["value"] = result["value"].astype("string")
    result["details"] = result["details"].astype("string")
    return result


def _issues_from_mask(
    df: pd.DataFrame,
    *,
    mask: pd.Series,
    issue_type: str,
    column: str | None,
    details: str,
    value_series: pd.Series | None = None,
) -> pd.DataFrame:
    """Build row-level issues from a boolean mask using vectorized selection."""
    if mask.empty or not mask.any():
        return _empty_issues()

    matched_index = df.index[mask]
    values = (
        value_series.loc[mask].astype("string")
        if value_series is not None
        else pd.Series([pd.NA] * len(matched_index), index=matched_index, dtype="string")
    )

    issues = pd.DataFrame(
        {
            "issue_type": pd.Series(issue_type, index=matched_index, dtype="string"),
            "row_index": pd.Series(matched_index, index=matched_index, dtype="Int64"),
            "column": pd.Series(column, index=matched_index, dtype="string"),
            "value": values,
            "details": pd.Series(details, index=matched_index, dtype="string"),
        }
    ).reset_index(drop=True)
    return _coerce_issue_dtypes(issues)


def _concat_issues(parts: Iterable[pd.DataFrame]) -> pd.DataFrame:
    """Concatenate issue frames, skipping empties."""
    non_empty = [part for part in parts if not part.empty]
    if not non_empty:
        return _empty_issues()
    return _coerce_issue_dtypes(pd.concat(non_empty, ignore_index=True))


def _missing_required_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Emit an issue for each missing required column."""
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if not missing:
        return _empty_issues()

    LOGGER.info("Missing required columns detected: %s", missing)
    frames = [
        _single_issue(
            issue_type="missing_required_column",
            row_index=None,
            column=col,
            value=None,
            details=f"Required column '{col}' is missing.",
        )
        for col in missing
    ]
    return _concat_issues(frames)


def _missing_required_values(df: pd.DataFrame) -> pd.DataFrame:
    """Emit row-level issues for missing required values in key string columns."""
    frames: list[pd.DataFrame] = []
    for col in ("step_id", "actor", "action"):
        if col not in df.columns:
            continue
        values = df[col]
        as_string = values.astype("string")
        missing_mask = values.isna() | as_string.str.strip().eq("")
        frames.append(
            _issues_from_mask(
                df,
                mask=missing_mask,
                issue_type="missing_required_value",
                column=col,
                value_series=as_string,
                details=f"Required value missing in column '{col}'.",
            )
        )
        if missing_mask.any():
            LOGGER.info("Missing required values in %s: %s", col, int(missing_mask.sum()))
    return _concat_issues(frames)


def _duplicate_step_id(df: pd.DataFrame) -> pd.DataFrame:
    """Emit row-level issues for duplicate non-null/non-blank step_id values."""
    if "step_id" not in df.columns:
        return _empty_issues()

    step_ids = df["step_id"].astype("string")
    normalized = step_ids.str.strip()
    valid_mask = step_ids.notna() & normalized.ne("")
    dup_mask = valid_mask & normalized.duplicated(keep=False)
    if dup_mask.any():
        LOGGER.info("Duplicate step_id rows detected: %s", int(dup_mask.sum()))
    return _issues_from_mask(
        df,
        mask=dup_mask,
        issue_type="duplicate_step_id",
        column="step_id",
        value_series=normalized,
        details="Duplicate step_id detected.",
    )


def _invalid_timestamp(df: pd.DataFrame) -> pd.DataFrame:
    """Emit row-level issues for timestamps that parse to NaT."""
    if "timestamp" not in df.columns:
        return _empty_issues()

    source = df["timestamp"]
    parsed = pd.to_datetime(source, errors="coerce")
    invalid_mask = parsed.isna()
    if invalid_mask.any():
        LOGGER.info("Invalid timestamp rows detected: %s", int(invalid_mask.sum()))
    return _issues_from_mask(
        df,
        mask=invalid_mask,
        issue_type="invalid_timestamp",
        column="timestamp",
        value_series=source.astype("string"),
        details="Timestamp is invalid or could not be parsed (NaT).",
    )


def _duration_out_of_range(df: pd.DataFrame) -> pd.DataFrame:
    """Emit row-level issues for negative or unrealistically high durations."""
    if "duration_seconds" not in df.columns:
        return _empty_issues()

    source = df["duration_seconds"]
    numeric = pd.to_numeric(source, errors="coerce")

    negative_mask = numeric < 0
    high_mask = numeric > MAX_REASONABLE_DURATION_SECONDS

    if negative_mask.any():
        LOGGER.info("Negative duration rows detected: %s", int(negative_mask.sum()))
    if high_mask.any():
        LOGGER.info("High duration rows detected: %s", int(high_mask.sum()))

    return _concat_issues(
        [
            _issues_from_mask(
                df,
                mask=negative_mask.fillna(False),
                issue_type="negative_duration_seconds",
                column="duration_seconds",
                value_series=source.astype("string"),
                details="duration_seconds must be >= 0.",
            ),
            _issues_from_mask(
                df,
                mask=high_mask.fillna(False),
                issue_type="duration_seconds_too_high",
                column="duration_seconds",
                value_series=source.astype("string"),
                details=(
                    "duration_seconds exceeds maximum reasonable threshold "
                    f"({MAX_REASONABLE_DURATION_SECONDS})."
                ),
            ),
        ]
    )


def _allowed_value_issues_for_column(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Emit invalid-value issues for a configured allowed-values column."""
    if column not in df.columns:
        return _empty_issues()

    spec = COLUMN_SPECS.get(column) if isinstance(COLUMN_SPECS, dict) else None
    allowed = getattr(spec, "allowed_values", None)
    if not allowed:
        LOGGER.warning("Allowed values not configured for '%s'", column)
        return _single_issue(
            issue_type="warning_allowed_values_not_configured",
            row_index=None,
            column=column,
            value=None,
            details=f"Allowed values not configured for '{column}'; membership check skipped.",
        )

    values = df[column].astype("string")
    cleaned = values.str.strip()
    present_mask = values.notna() & cleaned.ne("")

    allowed_lookup = {str(v).strip().casefold() for v in allowed}
    invalid_mask = present_mask & ~cleaned.str.casefold().isin(allowed_lookup)

    if invalid_mask.any():
        LOGGER.info(
            "Invalid allowed-set values detected for %s: %s",
            column,
            int(invalid_mask.sum()),
        )

    return _issues_from_mask(
        df,
        mask=invalid_mask,
        issue_type=f"invalid_{column}_value",
        column=column,
        value_series=values,
        details=f"Value is not in configured allowed set for '{column}'.",
    )


def _allowed_value_issues(df: pd.DataFrame) -> pd.DataFrame:
    """Validate actor/action values against configured allowed sets, if available."""
    return _concat_issues(
        [
            _allowed_value_issues_for_column(df, "actor"),
            _allowed_value_issues_for_column(df, "action"),
        ]
    )


def _sort_issues(issues: pd.DataFrame) -> pd.DataFrame:
    """Sort issues by issue_type then row_index and reset index."""
    if issues.empty:
        return _empty_issues()
    return (
        _coerce_issue_dtypes(issues)
        .sort_values(by=["issue_type", "row_index"], kind="stable", na_position="last")
        .reset_index(drop=True)
    )


def validate(df: pd.DataFrame) -> pd.DataFrame:
    """Validate a process-step DataFrame and return a normalized issues table.

    Returns a DataFrame with columns:
    ``issue_type``, ``row_index``, ``column``, ``value``, ``details``.
    """
    if df.empty:
        LOGGER.info("Validation received an empty DataFrame")
        return _single_issue(
            issue_type="empty_dataframe",
            row_index=None,
            column=None,
            value=None,
            details="Input dataframe is empty.",
        )

    issues = _concat_issues(
        [
            _missing_required_columns(df),
            _missing_required_values(df),
            _duplicate_step_id(df),
            _invalid_timestamp(df),
            _duration_out_of_range(df),
            _allowed_value_issues(df),
        ]
    )
    return _sort_issues(issues)


def validate_process_steps(df: pd.DataFrame) -> list[str]:
    """Backward-compatible wrapper returning issue messages as strings."""
    issues = validate(df)
    if issues.empty:
        return []

    messages: list[str] = []
    for row in issues.itertuples(index=False):
        location = (
            f"row={row.row_index}" if pd.notna(row.row_index) else "row=<none>"
        )
        column = f" col={row.column}" if pd.notna(row.column) else ""
        value = f" value={row.value}" if pd.notna(row.value) else ""
        messages.append(f"{row.issue_type}: {location}{column}{value} - {row.details}")
    return messages
