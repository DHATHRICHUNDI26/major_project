
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd

from app.services.dataset_data_service import load_dataset_dataframe

CORRELATION_THRESHOLD = 0.85
DATETIME_INFERENCE_THRESHOLD = 0.90
HIGH_CARDINALITY_MIN_UNIQUE = 50
HIGH_CARDINALITY_MIN_RATIO = 0.90
POTENTIAL_IDENTIFIER_MIN_UNIQUE = 10
SMALL_DATASET_ROW_THRESHOLD = 100

def _python_value(value: Any) -> Any:
    """Convert Pandas and NumPy values into JSON-compatible values."""

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    return value

def _is_datetime_column(series: pd.Series) -> bool:
    """Conservatively detect date strings in object/string columns."""

    if (
        not (
            pd.api.types.is_object_dtype(series)
            or pd.api.types.is_string_dtype(series)
        )
        or pd.api.types.is_numeric_dtype(series)
    ):
        return False

    non_null = series.dropna()

    if non_null.empty:
        return False

    # Numeric-only strings must not be interpreted as dates.
    string_values = non_null.astype(str).str.strip()

    if string_values.str.fullmatch(r"[+-]?\d+(?:\.\d+)?").all():
        return False

    parsed = pd.to_datetime(
        non_null,
        errors="coerce",
        format="mixed",
    )

    success_ratio = float(parsed.notna().mean())

    return success_ratio >= DATETIME_INFERENCE_THRESHOLD

def _classify_column(series: pd.Series) -> str:
    """Classify a column into one of four supported types."""

    if pd.api.types.is_bool_dtype(series):
        return "boolean"

    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    if (
        pd.api.types.is_numeric_dtype(series)
        and not pd.api.types.is_bool_dtype(series)
    ):
        return "numerical"

    if _is_datetime_column(series):
        return "datetime"

    return "categorical"

def _column_insight(
    series: pd.Series,
    column_type: str,
) -> dict[str, Any]:
    """Generate structural insights for one column."""

    total_values = len(series)
    missing_values = int(series.isna().sum())
    non_null_values = total_values - missing_values

    unique_values = int(series.nunique(dropna=True))

    missing_percentage = (
        (missing_values / total_values) * 100
        if total_values > 0
        else 0.0
    )

    unique_ratio = (
        unique_values / non_null_values
        if non_null_values > 0
        else 0.0
    )

    is_potential_identifier = (
        column_type not in ("boolean", "datetime")
        and unique_values >= POTENTIAL_IDENTIFIER_MIN_UNIQUE
        and unique_ratio >= HIGH_CARDINALITY_MIN_RATIO
    )

    return {
        "name": str(series.name),
        "data_type": str(series.dtype),
        "column_type": column_type,
        "total_values": total_values,
        "unique_values": unique_values,
        "missing_values": missing_values,
        "missing_percentage": round(missing_percentage, 2),
        "unique_ratio": round(unique_ratio, 4),
        "is_potential_identifier": is_potential_identifier,
    }

def _calculate_quality_score(
    df: pd.DataFrame,
    column_insights: dict[str, list[dict[str, Any]]],
    duplicate_rows: int,
) -> dict[str, Any]:
    """Calculate the weighted structural data quality score."""

    total_rows, total_columns = df.shape
    total_cells = total_rows * total_columns

    missing_cells = int(df.isna().sum().sum())

    missing_score = (
        100 - (missing_cells / total_cells * 100)
        if total_cells > 0
        else 100.0
    )

    duplicate_score = (
        100 - (duplicate_rows / total_rows * 100)
        if total_rows > 0
        else 100.0
    )

    constant_columns = len(column_insights["constant_columns"])

    constant_score = (
        100 - (constant_columns / total_columns * 100)
        if total_columns > 0
        else 100.0
    )

    categorical_count = len(column_insights["categorical"])
    high_cardinality_count = len(
        column_insights["high_cardinality"]
    )

    high_cardinality_score = (
        100 - (high_cardinality_count / categorical_count * 100)
        if categorical_count > 0
        else 100.0
    )

    factors = {
        "missing_values": round(missing_score, 2),
        "duplicate_rows": round(duplicate_score, 2),
        "constant_columns": round(constant_score, 2),
        "high_cardinality": round(high_cardinality_score, 2),
    }

    score = (
        factors["missing_values"] * 0.40
        + factors["duplicate_rows"] * 0.20
        + factors["constant_columns"] * 0.20
        + factors["high_cardinality"] * 0.20
    )

    score = round(score, 2)

    if score >= 90:
        grade = "Excellent"
    elif score >= 75:
        grade = "Good"
    elif score >= 60:
        grade = "Fair"
    elif score >= 40:
        grade = "Poor"
    else:
        grade = "Very Poor"

    return {
        "score": score,
        "grade": grade,
        "factors": factors,
    }

def _calculate_correlations(
    df: pd.DataFrame,
) -> dict[str, Any]:
    """Find highly correlated numerical column pairs."""

    numerical_columns = [
        column
        for column in df.columns
        if (
            pd.api.types.is_numeric_dtype(df[column])
            and not pd.api.types.is_bool_dtype(df[column])
        )
    ]

    pairs = []

    if len(numerical_columns) >= 2:
        correlation_matrix = df[numerical_columns].corr(
            method="pearson"
        )

        for i, column_1 in enumerate(numerical_columns):
            for column_2 in numerical_columns[i + 1:]:
                correlation = correlation_matrix.loc[
                    column_1,
                    column_2,
                ]

                if (
                    pd.notna(correlation)
                    and abs(float(correlation)) >= CORRELATION_THRESHOLD
                ):
                    pairs.append({
                        "column_1": str(column_1),
                        "column_2": str(column_2),
                        "correlation": round(float(correlation), 4),
                    })

    return {
        "threshold": CORRELATION_THRESHOLD,
        "highly_correlated_pairs": pairs,
    }

def _generate_ml_suitability(
    df: pd.DataFrame,
    column_insights: dict[str, list[dict[str, Any]]],
    correlation_insights: dict[str, Any],
) -> dict[str, Any]:
    """Generate structural ML preparation warnings and recommendations."""

    warnings = []
    recommendations = []

    total_missing = int(df.isna().sum().sum())

    if total_missing > 0:
        warnings.append(
            f"The dataset contains {total_missing} missing values."
        )
        recommendations.append(
            "Handle missing values using an appropriate imputation "
            "or removal strategy."
        )

    constant_columns = column_insights["constant_columns"]

    if constant_columns:
        names = [item["name"] for item in constant_columns]

        warnings.append(
            f"{len(names)} constant columns were detected: "
            f"{', '.join(names)}."
        )

        recommendations.append(
            "Review and consider removing constant columns because "
            "they provide no variation."
        )

    high_cardinality = column_insights["high_cardinality"]

    if high_cardinality:
        names = [item["name"] for item in high_cardinality]

        warnings.append(
            "High-cardinality categorical columns were detected: "
            f"{', '.join(names)}."
        )

        recommendations.append(
            "Review high-cardinality categorical columns and consider "
            "appropriate encoding or feature handling."
        )

    correlated_pairs = correlation_insights[
        "highly_correlated_pairs"
    ]

    if correlated_pairs:
        warnings.append(
            f"{len(correlated_pairs)} highly correlated numerical "
            "column pairs were detected."
        )

        recommendations.append(
            "Review highly correlated features for possible "
            "multicollinearity."
        )

    if len(df) < SMALL_DATASET_ROW_THRESHOLD:
        warnings.append(
            f"The dataset contains only {len(df)} rows."
        )

        recommendations.append(
            "Evaluate whether additional training data is needed "
            "for the intended prediction task."
        )

    identifiers = [
        item
        for items in column_insights.values()
        for item in items
        if item.get("is_potential_identifier")
    ]

    if identifiers:
        names = sorted({item["name"] for item in identifiers})

        warnings.append(
            "Potential identifier columns were detected: "
            f"{', '.join(names)}."
        )

        recommendations.append(
            "Review potential identifier columns before model "
            "training to avoid leakage or irrelevant features."
        )

    assessment = (
        "requires_preprocessing"
        if warnings
        else "no_major_structural_issues_detected"
    )

    return {
        "suitable": None,
        "assessment": assessment,
        "warnings": warnings,
        "recommendations": recommendations,
    }

def generate_dataset_insights(
    df: pd.DataFrame,
) -> dict[str, Any]:
    """Generate dataset summary, quality, column and ML insights."""

    total_rows, total_columns = df.shape

    column_insights = {
        "numerical": [],
        "categorical": [],
        "boolean": [],
        "datetime": [],
        "high_cardinality": [],
        "constant_columns": [],
        "all_null_columns": [],
    }

    for column in df.columns:
        series = df[column]

        column_type = _classify_column(series)

        insight = _column_insight(series, column_type)

        column_insights[column_type].append(insight)

        if insight["unique_values"] == 0:
            column_insights["all_null_columns"].append(insight)

        elif insight["unique_values"] == 1:
            column_insights["constant_columns"].append(insight)

        if (
            column_type == "categorical"
            and insight["unique_values"] >= HIGH_CARDINALITY_MIN_UNIQUE
            and insight["unique_ratio"] >= HIGH_CARDINALITY_MIN_RATIO
        ):
            column_insights["high_cardinality"].append(insight)

    duplicate_rows = int(df.duplicated().sum())

    quality_score = _calculate_quality_score(
        df,
        column_insights,
        duplicate_rows,
    )

    correlation_insights = _calculate_correlations(df)

    ml_suitability = _generate_ml_suitability(
        df,
        column_insights,
        correlation_insights,
    )

    return {
        "dataset_summary": {
            "total_rows": total_rows,
            "total_columns": total_columns,
            "numerical_columns": len(column_insights["numerical"]),
            "categorical_columns": len(column_insights["categorical"]),
            "boolean_columns": len(column_insights["boolean"]),
            "datetime_columns": len(column_insights["datetime"]),
        },
        "quality_score": quality_score,
        "column_insights": column_insights,
        "correlation_insights": correlation_insights,
        "ml_suitability": ml_suitability,
    }

def get_dataset_insights(
    file_path: str,
    file_type: str,
) -> dict[str, Any]:
    """Load a CSV/XLSX dataset and generate its insights."""

    normalized_type = file_type.lower().strip()

    try:
        df = load_dataset_dataframe(
            file_path=file_path,
            file_type=normalized_type,
        )

        return generate_dataset_insights(df)

    except FileNotFoundError:
        raise

    except ValueError as exc:
        raise ValueError(
            f"Unable to generate insights for {normalized_type.upper()} file"
        ) from exc