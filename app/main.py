"""Streamlit UI for process-step CSV cleaning and validation."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterable

import pandas as pd
import streamlit as st

# Make `src/` importable when running `streamlit run app/main.py` from repo root.
_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_DIR = _REPO_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from process_app.io import read_csv_upload, to_csv_bytes
from process_app.transform import transform
from process_app.validate import validate

ISSUE_WARNING_TYPES_ALWAYS = {"warning_allowed_values_not_configured"}
ISSUE_WARNING_TYPES_STRICT_DEPENDENT = {"invalid_actor_value", "invalid_action_value"}
ROW_LEVEL_CRITICAL_ISSUES_BASE = {
    "missing_required_value",
    "duplicate_step_id",
    "invalid_timestamp",
    "negative_duration_seconds",
    "duration_seconds_too_high",
}


@st.cache_data(show_spinner=False)
def _load_csv_cached(uploaded_bytes: bytes) -> pd.DataFrame:
    """Cache CSV parsing for repeat UI interactions."""
    return read_csv_upload(uploaded_bytes)


@st.cache_data(show_spinner=False)
def _transform_cached(df: pd.DataFrame) -> pd.DataFrame:
    """Cache deterministic transform results."""
    return transform(df)


@st.cache_data(show_spinner=False)
def _validate_cached(df: pd.DataFrame) -> pd.DataFrame:
    """Cache deterministic validation results."""
    return validate(df)


def _issue_severity(issue_type: str, strict_mode: bool) -> str:
    """Map issue types to UI severity labels."""
    if issue_type in ISSUE_WARNING_TYPES_ALWAYS:
        return "warning"
    if issue_type in ISSUE_WARNING_TYPES_STRICT_DEPENDENT:
        return "error" if strict_mode else "warning"
    return "error"


def _annotate_issues(issues: pd.DataFrame, strict_mode: bool) -> pd.DataFrame:
    """Add UI severity metadata to the issues table."""
    if issues.empty:
        result = issues.copy()
        result["severity"] = pd.Series(dtype="string")
        return result

    result = issues.copy()
    result["severity"] = (
        result["issue_type"].astype("string").map(lambda x: _issue_severity(str(x), strict_mode))
    )
    return result


def _critical_issue_types(strict_mode: bool) -> set[str]:
    """Return row-level issue types that should cause row removal."""
    critical = set(ROW_LEVEL_CRITICAL_ISSUES_BASE)
    if strict_mode:
        critical.update(ISSUE_WARNING_TYPES_STRICT_DEPENDENT)
    return critical


def _drop_rows_with_critical_errors(
    cleaned_df: pd.DataFrame,
    issues_with_severity: pd.DataFrame,
    strict_mode: bool,
) -> tuple[pd.DataFrame, int]:
    """Drop rows referenced by critical row-level issues, if any."""
    if cleaned_df.empty or issues_with_severity.empty:
        return cleaned_df.copy(), 0

    critical_types = _critical_issue_types(strict_mode)
    mask = (
        issues_with_severity["issue_type"].astype("string").isin(critical_types)
        & issues_with_severity["row_index"].notna()
    )
    if not mask.any():
        return cleaned_df.copy(), 0

    drop_index = set(issues_with_severity.loc[mask, "row_index"].astype(int).tolist())
    keep_mask = ~cleaned_df.index.isin(drop_index)
    filtered = cleaned_df.loc[keep_mask].reset_index(drop=True)
    return filtered, len(drop_index)


def _issues_by_type_table(issues_with_severity: pd.DataFrame) -> pd.DataFrame:
    """Aggregate issue counts by type and severity for display."""
    if issues_with_severity.empty:
        return pd.DataFrame(columns=["issue_type", "severity", "count"])

    counts = (
        issues_with_severity.groupby(["issue_type", "severity"], dropna=False)
        .size()
        .reset_index(name="count")
        .sort_values(["severity", "issue_type"], kind="stable")
        .reset_index(drop=True)
    )
    return counts


def _render_error(message: str, exc: Exception | None = None) -> None:
    """Display a user-friendly error message with optional technical details."""
    st.error(message)
    if exc is not None:
        with st.expander("Technical details"):
            st.code(str(exc))


def _render_table(df: pd.DataFrame, *, max_rows: int = 20, label: str | None = None) -> None:
    """Render a DataFrame with a graceful fallback when optional deps are missing."""
    preview = df.head(max_rows)
    try:
        st.dataframe(preview, use_container_width=True, hide_index=True)
    except Exception as exc:  # pragma: no cover - UI fallback path
        if label:
            st.warning(
                f"{label}: interactive dataframe rendering is unavailable. Showing HTML preview."
            )
        else:
            st.warning("Interactive dataframe rendering is unavailable. Showing HTML preview.")
        with st.expander("Rendering details"):
            st.code(str(exc))
        st.markdown(preview.to_html(index=False), unsafe_allow_html=True)


def _render_downloads(cleaned_df: pd.DataFrame, issues_df: pd.DataFrame) -> None:
    """Render CSV download buttons for cleaned data and validation issues."""
    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            label="Download cleaned_output.csv",
            data=to_csv_bytes(cleaned_df),
            file_name="cleaned_output.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with col2:
        st.download_button(
            label="Download validation_issues.csv",
            data=to_csv_bytes(issues_df),
            file_name="validation_issues.csv",
            mime="text/csv",
            use_container_width=True,
        )


def _render_summary(
    raw_df: pd.DataFrame,
    cleaned_df: pd.DataFrame,
    issues_df: pd.DataFrame,
    rows_dropped: int,
) -> None:
    """Render summary metrics and issue counts."""
    total_issues = int(len(issues_df))
    error_count = int((issues_df.get("severity", pd.Series(dtype="string")) == "error").sum())
    warning_count = int((issues_df.get("severity", pd.Series(dtype="string")) == "warning").sum())

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Raw rows", int(len(raw_df)))
    m2.metric("Cleaned rows", int(len(cleaned_df)))
    m3.metric("Total issues", total_issues)
    m4.metric("Errors", error_count)
    m5.metric("Warnings", warning_count)

    if rows_dropped:
        st.caption(f"Dropped {rows_dropped} row(s) with critical errors from cleaned output.")

    st.subheader("Issue Counts by Type")
    _render_table(_issues_by_type_table(issues_df), label="Issue count table")


def main() -> None:
    """Render the Streamlit app."""
    st.set_page_config(page_title="Process CSV App", layout="wide")
    st.title("Process CSV Processor")
    st.write(
        "Upload a CSV containing process-step records. The app will parse, clean, "
        "validate, preview results, and let you download cleaned output and issues."
    )

    with st.sidebar:
        st.header("Options")
        strict_mode = st.toggle(
            "Strict mode",
            value=False,
            help="Treat actor/action allowed-value violations as errors instead of warnings.",
        )
        drop_critical_rows = st.toggle(
            "Drop rows with critical errors",
            value=False,
            help="If enabled, cleaned output excludes rows flagged with critical row-level issues.",
        )

    uploaded_file = st.file_uploader("Upload CSV file", type=["csv"])
    if uploaded_file is None:
        st.info("Choose a CSV file to begin.")
        return

    try:
        uploaded_bytes = uploaded_file.getvalue()
        raw_df = _load_csv_cached(uploaded_bytes)
    except Exception as exc:  # pragma: no cover - UI error path
        _render_error(
            "We couldn't read that file as a CSV. Please verify the file format and try again.",
            exc,
        )
        return

    st.subheader("Raw Preview")
    _render_table(raw_df, label="Raw preview")

    try:
        transformed_df = _transform_cached(raw_df)
        issues_df = _validate_cached(transformed_df)
        issues_with_severity = _annotate_issues(issues_df, strict_mode=strict_mode)

        cleaned_output_df = transformed_df
        rows_dropped = 0
        if drop_critical_rows:
            cleaned_output_df, rows_dropped = _drop_rows_with_critical_errors(
                transformed_df,
                issues_with_severity,
                strict_mode=strict_mode,
            )
    except Exception as exc:  # pragma: no cover - UI error path
        _render_error(
            "The file was loaded, but processing failed during cleaning or validation.",
            exc,
        )
        return

    st.subheader("Cleaned Preview")
    _render_table(cleaned_output_df, label="Cleaned preview")

    st.subheader("Validation Issues")
    if issues_with_severity.empty:
        st.success("No validation issues found.")
        _render_table(issues_with_severity, label="Validation issues")
    else:
        _render_table(issues_with_severity, label="Validation issues")

    _render_summary(raw_df, cleaned_output_df, issues_with_severity, rows_dropped)
    _render_downloads(cleaned_output_df, issues_with_severity)


if __name__ == "__main__":
    main()
