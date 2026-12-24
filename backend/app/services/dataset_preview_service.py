
from pathlib import Path
from datetime import date, datetime
from typing import Any

import pandas as pd
from openpyxl import load_workbook


CHUNK_SIZE = 10_000


def _python_value(value: Any) -> Any:
    """Convert values into JSON-compatible Python values."""

    if pd.isna(value):
        return None

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    return value


def _merge_data_types(current: str | None, new: str) -> str:
    """Merge inferred types across CSV chunks."""

    if current is None:
        return new

    if current == new:
        return current

    if {current, new} <= {"int64", "float64"}:
        return "float64"

    return "object"


def preview_csv(
    file_path: str,
    limit: int = 10,
) -> dict[str, Any]:

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("Dataset file not found")

    try:
        header = pd.read_csv(
            path,
            nrows=0,
            encoding="utf-8-sig",
        )

        columns = list(header.columns)

        missing_counts = {column: 0 for column in columns}
        data_types = {column: None for column in columns}

        total_rows = 0
        preview_rows = []

        chunks = pd.read_csv(
            path,
            chunksize=CHUNK_SIZE,
            encoding="utf-8-sig",
        )

        for chunk in chunks:
            total_rows += len(chunk)

            for column in columns:
                missing_counts[column] += int(
                    chunk[column].isna().sum()
                )

                chunk_type = str(chunk[column].dtype)

                data_types[column] = _merge_data_types(
                    data_types[column],
                    chunk_type,
                )

            if len(preview_rows) < limit:
                remaining = limit - len(preview_rows)

                preview_rows.extend(
                    chunk.head(remaining).to_dict(
                        orient="records"
                    )
                )

        preview_rows = [
            {
                key: _python_value(value)
                for key, value in row.items()
            }
            for row in preview_rows
        ]

        return {
            "total_rows": total_rows,
            "total_columns": len(columns),
            "columns": [
                {
                    "name": column,
                    "data_type": data_types[column] or "object",
                    "missing_values": missing_counts[column],
                }
                for column in columns
            ],
            "preview": preview_rows,
        }

    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise ValueError("Unable to read CSV file") from exc


def _infer_excel_type(value: Any) -> str:
    if value is None:
        return "object"

    if isinstance(value, bool):
        return "bool"

    if isinstance(value, int):
        return "int64"

    if isinstance(value, float):
        return "float64"

    if isinstance(value, (date, datetime)):
        return "datetime64"

    return "object"


def _merge_excel_types(current: str | None, new: str) -> str:
    if current is None:
        return new

    if current == new:
        return current

    if current == "object":
        return new

    if new == "object":
        return current

    if {current, new} <= {"int64", "float64"}:
        return "float64"

    return "object"


def preview_xlsx(
    file_path: str,
    limit: int = 10,
) -> dict[str, Any]:

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("Dataset file not found")

    workbook = None

    try:
        workbook = load_workbook(
            filename=path,
            read_only=True,
            data_only=True,
        )

        worksheet = workbook.active
        rows = worksheet.iter_rows(values_only=True)

        headers = next(rows, None)

        if headers is None:
            raise ValueError("Excel worksheet is empty")

        columns = [
            str(value) if value is not None else f"column_{index + 1}"
            for index, value in enumerate(headers)
        ]

        missing_counts = {column: 0 for column in columns}
        data_types = {column: None for column in columns}

        preview_rows = []
        total_rows = 0

        for row in rows:
            if all(value is None for value in row):
                continue

            total_rows += 1

            record = {}

            for index, column in enumerate(columns):
                value = row[index] if index < len(row) else None

                if value is None:
                    missing_counts[column] += 1
                else:
                    new_type = _infer_excel_type(value)

                    data_types[column] = _merge_excel_types(
                        data_types[column],
                        new_type,
                    )

                record[column] = _python_value(value)

            if len(preview_rows) < limit:
                preview_rows.append(record)

        return {
            "total_rows": total_rows,
            "total_columns": len(columns),
            "columns": [
                {
                    "name": column,
                    "data_type": data_types[column] or "object",
                    "missing_values": missing_counts[column],
                }
                for column in columns
            ],
            "preview": preview_rows,
        }

    except Exception as exc:
        raise ValueError("Unable to read XLSX file") from exc

    finally:
        if workbook is not None:
            workbook.close()
