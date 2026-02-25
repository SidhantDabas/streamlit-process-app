from __future__ import annotations

import pandas as pd

from process_app.validate import validate



def test_validate_catches_missing_required_columns() -> None:
    df = pd.DataFrame({"step_id": ["S-1"], "actor": ["Ops Analyst"]})

    issues = validate(df)

    missing_cols = issues.loc[
        issues["issue_type"] == "missing_required_column", "column"
    ].dropna().tolist()
    assert "action" in missing_cols
    assert "timestamp" in missing_cols
    assert "duration_seconds" in missing_cols



def test_validate_catches_duplicate_step_id() -> None:
    df = pd.DataFrame(
        {
            "step_id": ["S-1", " S-1 ", None],
            "actor": ["Ops Analyst", "Ops Analyst", "Ops Analyst"],
            "action": ["Receive request", "Receive request", "Receive request"],
            "timestamp": [
                "2026-02-20T09:15:23Z",
                "2026-02-20T09:15:24Z",
                "2026-02-20T09:15:25Z",
            ],
            "duration_seconds": [1, 2, 3],
        }
    )

    issues = validate(df)

    dupes = issues[issues["issue_type"] == "duplicate_step_id"]
    assert len(dupes) == 2
    assert set(dupes["row_index"].dropna().astype(int).tolist()) == {0, 1}



def test_validate_catches_negative_duration() -> None:
    df = pd.DataFrame(
        {
            "step_id": ["S-1"],
            "actor": ["Ops Analyst"],
            "action": ["Receive request"],
            "timestamp": ["2026-02-20T09:15:23Z"],
            "duration_seconds": [-5],
        }
    )

    issues = validate(df)

    neg = issues[issues["issue_type"] == "negative_duration_seconds"]
    assert len(neg) == 1
    assert int(neg.iloc[0]["row_index"]) == 0
    assert neg.iloc[0]["column"] == "duration_seconds"



def test_validate_catches_invalid_timestamp() -> None:
    df = pd.DataFrame(
        {
            "step_id": ["S-1"],
            "actor": ["Ops Analyst"],
            "action": ["Receive request"],
            "timestamp": ["not-a-date"],
            "duration_seconds": [10],
        }
    )

    issues = validate(df)

    invalid = issues[issues["issue_type"] == "invalid_timestamp"]
    assert len(invalid) == 1
    assert int(invalid.iloc[0]["row_index"]) == 0
    assert invalid.iloc[0]["column"] == "timestamp"
