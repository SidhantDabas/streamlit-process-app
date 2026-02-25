from __future__ import annotations

import pandas as pd

from process_app.transform import transform
from process_app.validate import validate



def test_main_processing_flow_transform_then_validate() -> None:
    raw = pd.DataFrame(
        {
            "step_id": [" S-1 ", "S-1", "S-1", "S-2"],
            "actor": ["ops analyst", "Ops Analyst", "Ops Analyst", "Unknown Actor"],
            "action": [
                "Validate Payload",
                "Validate Payload",
                "Review Output",
                "Do Something",
            ],
            "timestamp": [
                "2026-02-20T09:16:05Z",
                "2026-02-20T09:16:05Z",
                "2026-02-20T09:20:05Z",
                "bad-ts",
            ],
            "duration_seconds": [None, None, 5, -1],
            "notes": [" ok ", " ok ", "checked", ""],
        }
    )

    cleaned = transform(raw)
    issues = validate(cleaned)

    assert len(cleaned) == 3  # one exact duplicate row removed after normalization
    assert "action_category" in cleaned.columns
    assert "has_notes" in cleaned.columns

    issue_types = set(issues["issue_type"].astype(str).tolist())
    assert "duplicate_step_id" in issue_types
    assert "invalid_timestamp" in issue_types
    assert "negative_duration_seconds" in issue_types
    assert "invalid_actor_value" in issue_types
    assert "invalid_action_value" in issue_types
