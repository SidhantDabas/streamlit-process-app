"""CSV I/O helpers for process-step CSV ingestion and export."""

from __future__ import annotations

import io
import logging
from pathlib import Path
import re
from typing import BinaryIO, Union

import pandas as pd

PathLike = Union[str, Path]
ReadableCsv = Union[PathLike, BinaryIO]

LOGGER = logging.getLogger(__name__)
_NON_ALNUM_RE = re.compile(r"[^a-zA-Z0-9]+")


def normalize_columns(cols: list[str]) -> list[str]:
    """Normalize header names to lowercase snake_case strings."""
    normalized: list[str] = []
    for col in cols:
        text = str(col).strip()
        text = _NON_ALNUM_RE.sub("_", text)
        text = text.strip("_").lower()
        normalized.append(text or "unnamed_column")
    return normalized


def _trim_object_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Trim leading/trailing whitespace for object/string-like columns."""
    trimmed = df.copy()
    object_cols = trimmed.select_dtypes(include=["object", "string"]).columns
    for col in object_cols:
        trimmed[col] = trimmed[col].map(
            lambda value: value.strip() if isinstance(value, str) else value
        )
    return trimmed


def read_csv_upload(uploaded_bytes: bytes) -> pd.DataFrame:
    """Read uploaded CSV bytes with encoding fallback and header normalization.

    Parsing order:
    1. ``utf-8-sig`` (handles UTF-8 BOM)
    2. ``latin1`` fallback for legacy exports
    """
    encodings = ("utf-8-sig", "latin1")
    last_error: UnicodeDecodeError | None = None

    for encoding in encodings:
        try:
            df = pd.read_csv(io.BytesIO(uploaded_bytes), encoding=encoding)
            LOGGER.info(
                "Parsed CSV upload with encoding '%s' (%s rows, %s cols)",
                encoding,
                len(df),
                len(df.columns),
            )
            df.columns = normalize_columns([str(col) for col in df.columns])
            return _trim_object_columns(df)
        except UnicodeDecodeError as exc:
            last_error = exc
            LOGGER.warning("CSV decode failed for encoding '%s'", encoding, exc_info=True)

    if last_error is not None:
        raise last_error

    raise ValueError("Failed to parse CSV bytes with supported encodings.")


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to UTF-8 CSV bytes without the index."""
    LOGGER.debug("Serializing DataFrame to CSV bytes (%s rows)", len(df))
    return df.to_csv(index=False).encode("utf-8")


def load_csv(source: ReadableCsv, **kwargs: object) -> pd.DataFrame:
    """Load a CSV file into a DataFrame."""
    return pd.read_csv(source, **kwargs)


def save_csv(df: pd.DataFrame, destination: PathLike, **kwargs: object) -> None:
    """Persist a DataFrame to CSV."""
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, **kwargs)
