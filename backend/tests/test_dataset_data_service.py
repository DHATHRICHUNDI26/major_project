import pandas as pd
import pytest
from openpyxl import Workbook

from app.services.dataset_data_service import (
    load_csv_dataframe,
    load_xlsx_dataframe,
    load_dataset_dataframe,
)


def test_load_csv_dataframe_success(tmp_path):
    file_path = tmp_path / "data.csv"

    file_path.write_text(
        "id,name,age\n"
        "1,John,25\n"
        "2,Alex,30\n",
        encoding="utf-8",
    )

    df = load_csv_dataframe(str(file_path))

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 2
    assert len(df.columns) == 3
    assert df.iloc[0]["name"] == "John"
    assert df.iloc[1]["age"] == 30


def test_load_csv_dataframe_missing_file(tmp_path):
    file_path = tmp_path / "missing.csv"

    with pytest.raises(FileNotFoundError):
        load_csv_dataframe(str(file_path))


def test_load_csv_dataframe_invalid_file(tmp_path):
    file_path = tmp_path / "empty.csv"
    file_path.write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="Unable to read CSV file"):
        load_csv_dataframe(str(file_path))


def test_load_xlsx_dataframe_success(tmp_path):
    file_path = tmp_path / "data.xlsx"

    workbook = Workbook()
    worksheet = workbook.active

    worksheet.append(["id", "name", "age"])
    worksheet.append([1, "John", 25])
    worksheet.append([2, "Alex", 30])

    workbook.save(file_path)
    workbook.close()

    df = load_xlsx_dataframe(str(file_path))

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 2
    assert len(df.columns) == 3
    assert df.iloc[0]["name"] == "John"
    assert df.iloc[1]["age"] == 30


def test_load_xlsx_dataframe_missing_file(tmp_path):
    file_path = tmp_path / "missing.xlsx"

    with pytest.raises(FileNotFoundError):
        load_xlsx_dataframe(str(file_path))


def test_load_xlsx_dataframe_invalid_file(tmp_path):
    file_path = tmp_path / "invalid.xlsx"
    file_path.write_text("not a valid Excel file", encoding="utf-8")

    with pytest.raises(ValueError, match="Unable to read XLSX file"):
        load_xlsx_dataframe(str(file_path))


def test_load_dataset_dataframe_csv(tmp_path):
    file_path = tmp_path / "data.csv"

    file_path.write_text(
        "id,name\n"
        "1,John\n",
        encoding="utf-8",
    )

    df = load_dataset_dataframe(str(file_path), "csv")

    assert len(df) == 1
    assert df.iloc[0]["name"] == "John"


def test_load_dataset_dataframe_xlsx(tmp_path):
    file_path = tmp_path / "data.xlsx"

    workbook = Workbook()
    worksheet = workbook.active

    worksheet.append(["id", "name"])
    worksheet.append([1, "John"])

    workbook.save(file_path)
    workbook.close()

    df = load_dataset_dataframe(str(file_path), "xlsx")

    assert len(df) == 1
    assert df.iloc[0]["name"] == "John"


def test_load_dataset_dataframe_unsupported_type(tmp_path):
    file_path = tmp_path / "data.json"

    with pytest.raises(
        ValueError,
        match="Unsupported dataset file type",
    ):
        load_dataset_dataframe(str(file_path), "json")