"""Reporting helpers for processed CSV data."""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd


def build_summary_report(df: pd.DataFrame) -> Dict[str, Any]:
    """Build a lightweight summary suitable for UI display."""
    if df.empty:
        return {
            "row_count": 0,
            "unique_actors": 0,
            "total_duration_seconds": 0.0,
            "actions": {},
        }

    durations = pd.to_numeric(df.get("duration_seconds"), errors="coerce").fillna(0)
    actions = (
        df.get("action", pd.Series(dtype="string"))
        .astype("string")
        .fillna("<missing>")
        .value_counts()
        .to_dict()
    )

    return {
        "row_count": int(len(df)),
        "unique_actors": int(df.get("actor", pd.Series(dtype="string")).nunique()),
        "total_duration_seconds": float(durations.sum()),
        "actions": {str(k): int(v) for k, v in actions.items()},
    }
