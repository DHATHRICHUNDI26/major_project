
from typing import Any

import pandas as pd
from sklearn.preprocessing import MinMaxScaler, StandardScaler

from app.schemas.dataset_preprocessing import PreprocessingRequest


def detect_column_types(
    df: pd.DataFrame,
) -> tuple[list[str], list[str]]:
    """Detect numerical and categorical columns."""

    numerical_columns = [
        str(column)
        for column in df.columns
        if (
            pd.api.types.is_numeric_dtype(df[column])
            and not pd.api.types.is_bool_dtype(df[column])
        )
    ]

    categorical_columns = [
        str(column)
        for column in df.columns
        if (
            pd.api.types.is_bool_dtype(df[column])
            or (
                not pd.api.types.is_numeric_dtype(df[column])
                and not pd.api.types.is_datetime64_any_dtype(df[column])
            )
        )
    ]

    return numerical_columns, categorical_columns

def generate_preprocessing_recommendations(
    df: pd.DataFrame,
    target_column: str | None = None,
) -> dict[str, Any]:
    """Generate preprocessing recommendations without modifying data."""

    numerical_columns, categorical_columns = detect_column_types(df)

    if target_column is not None and target_column not in df.columns:
        raise ValueError("Target column not found in dataset")

    recommendations = {
        "mode": "automatic",
        "target_column": target_column,
        "missing_values": {},
        "remove_duplicates": bool(df.duplicated().any()),
        "encoding": {},
        "scaling": {},
        "outlier_handling": {},
        "drop_columns": [],
    }

    warnings = []

    for column in df.columns:
        column_name = str(column)
        series = df[column]

        if column_name == target_column:
            continue

        if series.isna().any():
            if pd.api.types.is_numeric_dtype(series):
                recommendations["missing_values"][column_name] = {
                    "strategy": "median",
                }
            else:
                recommendations["missing_values"][column_name] = {
                    "strategy": "most_frequent",
                }

        if column_name in numerical_columns:
            if series.nunique(dropna=True) > 1:
                recommendations["scaling"][column_name] = "standard"

                if series.notna().any():
                    recommendations["outlier_handling"][column_name] = (
                        "iqr_cap"
                    )

        elif column_name in categorical_columns:
            if series.nunique(dropna=True) > 1:
                recommendations["encoding"][column_name] = {
                    "strategy": "one_hot",
                }

    if df.empty:
        warnings.append("Dataset contains no rows")

    if not numerical_columns and not categorical_columns:
        warnings.append("No supported columns were detected")

    if target_column is not None:
        warnings.append(
            "The target column is excluded from recommended transformations"
        )

    return {
        "numerical_columns": numerical_columns,
        "categorical_columns": categorical_columns,
        "recommended_config": recommendations,
        "warnings": warnings,
    }


def _validate_columns(
    df: pd.DataFrame,
    request: PreprocessingRequest,
) -> None:
    """Validate configured columns and prevent conflicting operations."""

    if not df.columns.is_unique:
        raise ValueError(
            "Dataset contains duplicate column names"
        )

    available_columns = set(df.columns)

    if request.target_column is not None:
        if request.target_column not in available_columns:
            raise ValueError("Target column not found in dataset")

    configured_columns = (
        set(request.missing_values)
        | set(request.encoding)
        | set(request.scaling)
        | set(request.outlier_handling)
        | set(request.drop_columns)
    )

    unknown_columns = configured_columns - available_columns

    if unknown_columns:
        raise ValueError(
            f"Unknown columns: {', '.join(sorted(unknown_columns))}"
        )

    if request.target_column in configured_columns:
        raise ValueError(
            "Target column cannot be modified or removed"
        )

    conflicting_columns = (
        set(request.drop_columns)
        & (
            set(request.missing_values)
            | set(request.encoding)
            | set(request.scaling)
            | set(request.outlier_handling)
        )
    )

    if conflicting_columns:
        raise ValueError(
            "Columns cannot be dropped and transformed simultaneously: "
            f"{', '.join(sorted(conflicting_columns))}"
        )


def _handle_missing_values(
    df: pd.DataFrame,
    request: PreprocessingRequest,
) -> pd.DataFrame:
    """Apply configured missing-value strategies."""

    for column, config in request.missing_values.items():
        strategy = config.strategy

        if strategy == "drop_rows":
            df = df.dropna(subset=[column])

        elif strategy == "mean":
            if not pd.api.types.is_numeric_dtype(df[column]):
                raise ValueError(
                    f"Mean imputation requires numerical column: {column}"
                )

            value = df[column].mean()

            if pd.isna(value):
                raise ValueError(
                    f"Cannot calculate mean for column: {column}"
                )

            df[column] = df[column].fillna(value)

        elif strategy == "median":
            if not pd.api.types.is_numeric_dtype(df[column]):
                raise ValueError(
                    f"Median imputation requires numerical column: {column}"
                )

            value = df[column].median()

            if pd.isna(value):
                raise ValueError(
                    f"Cannot calculate median for column: {column}"
                )

            df[column] = df[column].fillna(value)

        elif strategy == "most_frequent":
            mode = df[column].mode(dropna=True)

            if mode.empty:
                raise ValueError(
                    f"Cannot calculate most frequent value for column: {column}"
                )

            df[column] = df[column].fillna(mode.iloc[0])

        elif strategy == "constant":
            df[column] = df[column].fillna(config.fill_value)

    return df


def _remove_duplicates(
    df: pd.DataFrame,
    enabled: bool,
) -> pd.DataFrame:
    """Remove duplicate rows when requested."""

    if enabled:
        df = df.drop_duplicates()

    return df


def _apply_encoding(
    df: pd.DataFrame,
    request: PreprocessingRequest,
) -> pd.DataFrame:
    """Apply configured categorical encoding."""

    for column, config in request.encoding.items():
        if pd.api.types.is_numeric_dtype(df[column]):
            raise ValueError(
                f"Encoding requires a categorical column: {column}"
            )

        if config.strategy == "one_hot":
            encoded = pd.get_dummies(
                df[column],
                prefix=column,
                dtype=int,
            )

            df = df.drop(columns=[column])
            df = pd.concat([df, encoded], axis=1)

        elif config.strategy == "ordinal":
            mapping = config.categories

            if mapping is None:
                raise ValueError(
                    f"Ordinal mapping required for column: {column}"
                )

            unknown_values = (
                set(df[column].dropna().unique())
                - set(mapping.keys())
            )

            if unknown_values:
                raise ValueError(
                    f"Ordinal mapping contains missing categories for: {column}"
                )

            df[column] = df[column].map(mapping)

    return df


def _apply_scaling(
    df: pd.DataFrame,
    request: PreprocessingRequest,
) -> pd.DataFrame:
    """Apply numerical scaling."""

    for column, strategy in request.scaling.items():
        if not pd.api.types.is_numeric_dtype(df[column]):
            raise ValueError(
                f"Scaling requires a numerical column: {column}"
            )

        if df[column].isna().any():
            raise ValueError(
                f"Missing values must be handled before scaling: {column}"
            )

        values = df[column].to_numpy().reshape(-1, 1)

        if strategy == "standard":
            scaler = StandardScaler()

        elif strategy == "minmax":
            scaler = MinMaxScaler()

        else:
            raise ValueError(
                f"Unsupported scaling strategy: {strategy}"
            )

        df[column] = scaler.fit_transform(values).ravel()

    return df


def _apply_outlier_handling(
    df: pd.DataFrame,
    request: PreprocessingRequest,
) -> pd.DataFrame:
    """Apply IQR-based outlier handling."""

    for column, strategy in request.outlier_handling.items():
        if not pd.api.types.is_numeric_dtype(df[column]):
            raise ValueError(
                f"Outlier handling requires a numerical column: {column}"
            )

        if df[column].isna().any():
            raise ValueError(
                f"Missing values must be handled before outlier handling: {column}"
            )

        q1 = df[column].quantile(0.25)
        q3 = df[column].quantile(0.75)

        iqr = q3 - q1

        lower_bound = q1 - (1.5 * iqr)
        upper_bound = q3 + (1.5 * iqr)

        if strategy == "iqr_cap":
            df[column] = df[column].clip(
                lower=lower_bound,
                upper=upper_bound,
            )

        elif strategy == "iqr_remove":
            df = df[
                (df[column] >= lower_bound)
                & (df[column] <= upper_bound)
            ]

        else:
            raise ValueError(
                f"Unsupported outlier strategy: {strategy}"
            )

    return df


def preprocess_dataframe(
    df: pd.DataFrame,
    request: PreprocessingRequest,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply configured preprocessing operations."""

    if not isinstance(df, pd.DataFrame):
        raise ValueError("Invalid dataset DataFrame")

    if df.empty:
        raise ValueError("Dataset contains no rows")

    _validate_columns(df, request)

    original_rows = len(df)
    original_columns = len(df.columns)

    processed_df = df.copy(deep=True)

    # 1. Remove selected columns.
    if request.drop_columns:
        processed_df = processed_df.drop(
            columns=request.drop_columns
        )

    # 2. Handle missing values.
    processed_df = _handle_missing_values(
        processed_df,
        request,
    )

    # 3. Remove duplicate rows.
    processed_df = _remove_duplicates(
        processed_df,
        request.remove_duplicates,
    )

    # 4. Apply outlier handling.
    processed_df = _apply_outlier_handling(
        processed_df,
        request,
    )

    # 5. Apply categorical encoding.
    processed_df = _apply_encoding(
        processed_df,
        request,
    )

    # 6. Apply numerical scaling.
    processed_df = _apply_scaling(
        processed_df,
        request,
    )

    if processed_df.empty:
        raise ValueError(
            "Preprocessing removed all dataset rows"
        )

    if len(processed_df.columns) == 0:
        raise ValueError(
            "Preprocessing removed all dataset columns"
        )

    metadata = {
        "original_rows": original_rows,
        "processed_rows": len(processed_df),
        "original_columns": original_columns,
        "processed_columns": len(processed_df.columns),
        "removed_rows": original_rows - len(processed_df),
        "columns": [
            {
                "name": str(column),
                "dtype": str(processed_df[column].dtype),
                "missing_values": int(
                    processed_df[column].isna().sum()
                ),
            }
            for column in processed_df.columns
        ],
    }

    return processed_df, metadata
