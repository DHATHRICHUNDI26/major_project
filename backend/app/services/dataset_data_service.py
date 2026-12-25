from pathlib import Path

import pandas as pd


def load_csv_dataframe(file_path: str) -> pd.DataFrame:
    """Load a complete CSV file into a Pandas DataFrame."""

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("Dataset file not found")

    try:
        return pd.read_csv(
            path,
            encoding="utf-8-sig",
        )

    except (
        pd.errors.ParserError,
        pd.errors.EmptyDataError,
        UnicodeDecodeError,
    ) as exc:
        raise ValueError("Unable to read CSV file") from exc


def load_xlsx_dataframe(file_path: str) -> pd.DataFrame:
    """Load the first worksheet of an XLSX file into a DataFrame."""

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("Dataset file not found")

    try:
        return pd.read_excel(
            path,
            sheet_name=0,
            engine="openpyxl",
        )

    except Exception as exc:
        raise ValueError("Unable to read XLSX file") from exc


def load_dataset_dataframe(
    file_path: str,
    file_type: str,
) -> pd.DataFrame:
    """Load a dataset using its file type."""

    normalized_type = file_type.lower().strip()

    if normalized_type == "csv":
        return load_csv_dataframe(file_path)

    if normalized_type == "xlsx":   
        return load_xlsx_dataframe(file_path)

    raise ValueError("Unsupported dataset file type")