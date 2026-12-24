from pathlib import Path
from datetime import date, datetime
from typing import Any

import pandas as pd

from app.services.dataset_data_service import (
    load_csv_dataframe,
    load_xlsx_dataframe,
)


def _python_value(value: Any) -> Any:
    """Convert Pandas and NumPy values into JSON-compatible values."""

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    return value


def _profile_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    """Generate dataset-level and column-level profiling."""

    total_rows = len(df)
    total_columns = len(df.columns)
    duplicate_rows = int(df.duplicated().sum())

    columns = []

    for column in df.columns:
        series = df[column]

        missing_values = int(series.isna().sum())

        missing_percentage = (
            (missing_values / total_rows) * 100
            if total_rows > 0
            else 0.0
        )

        unique_values = int(series.nunique(dropna=True))
        data_type = str(series.dtype)

        statistics = {}

        if (
            pd.api.types.is_numeric_dtype(series)
            and not pd.api.types.is_bool_dtype(series)
        ):
            statistics = {
                "mean": _python_value(series.mean()),
                "median": _python_value(series.median()),
                "standard_deviation": _python_value(series.std()),
                "minimum": _python_value(series.min()),
                "maximum": _python_value(series.max()),
            }

        else:
            value_counts = series.value_counts(dropna=True)

            if not value_counts.empty:
                statistics = {
                    "most_frequent_value": _python_value(
                        value_counts.index[0]
                    ),
                    "most_frequent_count": int(
                        value_counts.iloc[0]
                    ),
                }

        columns.append({
            "name": str(column),
            "data_type": data_type,
            "missing_values": missing_values,
            "missing_percentage": round(
                missing_percentage,
                2,
            ),
            "unique_values": unique_values,
            "statistics": statistics,
        })

    return {
        "total_rows": total_rows,
        "total_columns": total_columns,
        "duplicate_rows": duplicate_rows,
        "columns": columns,
    }


def profile_csv(file_path: str) -> dict[str, Any]:
    """Profile an entire CSV dataset."""

    try:
        df = load_csv_dataframe(file_path)
        return _profile_dataframe(df)

    except FileNotFoundError:
        raise

    except ValueError as exc:
        raise ValueError(
            "Unable to profile CSV file"
        ) from exc


def profile_xlsx(file_path: str) -> dict[str, Any]:
    """Profile the first worksheet of an XLSX dataset."""

    try:
        df = load_xlsx_dataframe(file_path)
        return _profile_dataframe(df)

    except FileNotFoundError:
        raise

    except ValueError as exc:
        raise ValueError(
            "Unable to profile XLSX file"
        ) from exc