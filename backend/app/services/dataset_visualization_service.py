
from typing import Any

import numpy as np
import pandas as pd

from app.services.dataset_data_service import load_dataset_dataframe


HISTOGRAM_BINS = 10
TOP_CATEGORIES = 10


def _is_numerical_column(series: pd.Series) -> bool:
    """Check whether a column contains numerical data."""

    return (
        pd.api.types.is_numeric_dtype(series)
        and not pd.api.types.is_bool_dtype(series)
    )


def _generate_numerical_distribution(
    series: pd.Series,
) -> dict[str, Any]:
    """Generate histogram data for a numerical column."""

    values = pd.to_numeric(
        series,
        errors="coerce",
    ).replace([np.inf, -np.inf], np.nan).dropna()

    bins = []

    if not values.empty:
        counts, edges = np.histogram(
            values,
            bins=HISTOGRAM_BINS,
        )

        for index, count in enumerate(counts):
            bins.append({
                "bin_start": float(edges[index]),
                "bin_end": float(edges[index + 1]),
                "count": int(count),
            })

    return {
        "column_name": str(series.name),
        "total_values": int(len(values)),
        "bins": bins,
    }


def _generate_categorical_distribution(
    series: pd.Series,
) -> dict[str, Any]:
    """Generate the top 10 category frequencies."""

    value_counts = series.value_counts(
        dropna=True,
    )

    top_categories = value_counts.head(
        TOP_CATEGORIES
    )

    categories = [
        {
            "label": str(value),
            "count": int(count),
        }
        for value, count in top_categories.items()
    ]

    other_count = int(
        value_counts.iloc[TOP_CATEGORIES:].sum()
    )

    return {
        "column_name": str(series.name),
        "total_values": int(series.notna().sum()),
        "categories": categories,
        "other_count": other_count,
    }


def _generate_missing_value_visualization(
    series: pd.Series,
) -> dict[str, Any]:
    """Generate missing and available value statistics."""

    total_values = len(series)

    missing_values = int(
        series.isna().sum()
    )

    available_values = total_values - missing_values

    missing_percentage = (
        (missing_values / total_values) * 100
        if total_values > 0
        else 0.0
    )

    return {
        "column_name": str(series.name),
        "total_values": total_values,
        "missing_values": missing_values,
        "available_values": available_values,
        "missing_percentage": round(
            missing_percentage,
            2,
        ),
    }


def _generate_correlation_heatmap(
    df: pd.DataFrame,
) -> dict[str, Any]:
    """Generate a Pearson correlation matrix."""

    numerical_columns = [
        column
        for column in df.columns
        if _is_numerical_column(df[column])
    ]

    if not numerical_columns:
        return {
            "columns": [],
            "matrix": [],
        }

    correlation_matrix = df[
        numerical_columns
    ].corr(method="pearson")

    matrix = []

    for row in correlation_matrix.to_numpy():
        matrix.append([
            (
                round(float(value), 4)
                if pd.notna(value)
                else None
            )
            for value in row
        ])

    return {
        "columns": [
            str(column)
            for column in numerical_columns
        ],
        "matrix": matrix,
    }


def _generate_box_plot(
    series: pd.Series,
) -> dict[str, Any] | None:
    """Generate box plot statistics using the IQR method."""

    values = pd.to_numeric(
        series,
        errors="coerce",
    ).replace([np.inf, -np.inf], np.nan).dropna()

    if values.empty:
        return None

    q1 = float(values.quantile(0.25))
    median = float(values.quantile(0.50))
    q3 = float(values.quantile(0.75))

    minimum = float(values.min())
    maximum = float(values.max())

    iqr = q3 - q1

    lower_bound = q1 - (1.5 * iqr)
    upper_bound = q3 + (1.5 * iqr)

    non_outliers = values[
        (values >= lower_bound)
        & (values <= upper_bound)
    ]

    outliers = values[
        (values < lower_bound)
        | (values > upper_bound)
    ]

    return {
        "column_name": str(series.name),
        "minimum": minimum,
        "first_quartile": q1,
        "median": median,
        "third_quartile": q3,
        "maximum": maximum,
        "lower_whisker": float(non_outliers.min()),
        "upper_whisker": float(non_outliers.max()),
        "outliers": [
            float(value)
            for value in outliers.tolist()
        ],
    }


def generate_dataset_visualizations(
    df: pd.DataFrame,
) -> dict[str, Any]:
    """Generate all applicable dataset visualizations."""

    total_rows, total_columns = df.shape

    numerical_distributions = []
    categorical_distributions = []
    missing_values = []
    box_plots = []

    for column in df.columns:
        series = df[column]

        missing_values.append(
            _generate_missing_value_visualization(series)
        )

        if _is_numerical_column(series):
            numerical_distributions.append(
                _generate_numerical_distribution(series)
            )

            box_plot = _generate_box_plot(series)

            if box_plot is not None:
                box_plots.append(box_plot)

        elif (
            pd.api.types.is_bool_dtype(series)
            or not pd.api.types.is_datetime64_any_dtype(series)
        ):
            categorical_distributions.append(
                _generate_categorical_distribution(series)
            )

    correlation_heatmap = _generate_correlation_heatmap(df)

    return {
        "total_rows": total_rows,
        "total_columns": total_columns,
        "numerical_distributions": numerical_distributions,
        "categorical_distributions": categorical_distributions,
        "missing_values": missing_values,
        "correlation_heatmap": correlation_heatmap,
        "box_plots": box_plots,
    }


def get_dataset_visualizations(
    file_path: str,
    file_type: str,
) -> dict[str, Any]:
    """Load a CSV/XLSX dataset and generate visualization data."""

    normalized_type = file_type.lower().strip()

    try:
        df = load_dataset_dataframe(
            file_path=file_path,
            file_type=normalized_type,
        )

        return generate_dataset_visualizations(df)

    except FileNotFoundError:
        raise

    except ValueError as exc:
        raise ValueError(
            f"Unable to generate visualizations for "
            f"{normalized_type.upper()} file"
        ) from exc
