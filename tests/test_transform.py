from __future__ import annotations

import pandas as pd

from process_app.io import normalize_columns, read_csv_upload
from process_app.transform import transform


def test_column_normalization_and_trimming_from_csv_upload() -> None:
    csv_bytes = (
        "Step ID, Actor Name ,Action Taken, Timestamp ,Duration Seconds, Notes\n"
        " S-1 ,  ops analyst  , Validate Payload ,2026-02-20T09:16:05Z,95,  ok  \n"
    ).encode("utf-8-sig")

    df = read_csv_upload(csv_bytes)

    assert list(df.columns) == [
        "step_id",
        "actor_name",
        "action_taken",
        "timestamp",
        "duration_seconds",
        "notes",
    ]
    assert df.loc[0, "step_id"] == "S-1"
    assert df.loc[0, "actor_name"] == "ops analyst"
    assert df.loc[0, "action_taken"] == "Validate Payload"
    assert df.loc[0, "notes"] == "ok"



def test_normalize_columns_helper_snake_cases_headers() -> None:
    cols = [" Step ID ", "Actor/Team", "Duration (Seconds)", "###"]
    assert normalize_columns(cols) == [
        "step_id",
        "actor_team",
        "duration_seconds",
        "unnamed_column",
    ]



def test_transform_parses_timestamp_and_adds_derived_columns() -> None:
    source = pd.DataFrame(
        {
            "step_id": [" S-1001 "],
            "actor": ["ops analyst"],
            "action": ["Validate Payload"],
            "timestamp": ["2026-02-20T09:16:05Z"],
            "duration_seconds": [None],
            "notes": ["  reviewed  "],
        }
    )

    result = transform(source)

    assert source.loc[0, "step_id"] == " S-1001 "
    assert result.loc[0, "step_id"] == "S-1001"
    assert result.loc[0, "actor"] == "Ops Analyst"
    assert result.loc[0, "action"] == "validate payload"
    assert pd.api.types.is_datetime64_any_dtype(result["timestamp"])
    assert pd.notna(result.loc[0, "timestamp"])
    assert result.loc[0, "duration_seconds"] == 0
    assert result.loc[0, "action_category"] == "validation"
    assert bool(result.loc[0, "has_notes"]) is True



def test_transform_removes_exact_duplicate_rows() -> None:
    source = pd.DataFrame(
        {
            "step_id": ["S-1", "S-1"],
            "actor": ["Ops Analyst", "Ops Analyst"],
            "action": ["validate payload", "validate payload"],
            "timestamp": ["2026-02-20T09:16:05Z", "2026-02-20T09:16:05Z"],
            "duration_seconds": [12, 12],
            "notes": ["ok", "ok"],
        }
    )

    result = transform(source)

    assert len(result) == 1
    assert result.loc[0, "step_id"] == "S-1"
