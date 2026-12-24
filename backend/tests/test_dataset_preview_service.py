
from io import BytesIO

import pytest
from openpyxl import Workbook

from app.services.dataset_preview_service import (
    preview_csv,
    preview_xlsx,
)


def test_preview_csv_success(tmp_path):
    file_path = tmp_path / "data.csv"

    file_path.write_text(
        "id,name,age\n"
        "1,John,25\n"
        "2,Alex,30\n"
        "3,Sam,28\n",
        encoding="utf-8",
    )

    result = preview_csv(str(file_path))

    assert result["total_rows"] == 3
    assert result["total_columns"] == 3
    assert len(result["preview"]) == 3

    assert result["preview"][0]["name"] == "John"
    assert result["preview"][1]["age"] == 30

    assert result["columns"][0]["name"] == "id"


def test_preview_csv_missing_values(tmp_path):
    file_path = tmp_path / "missing.csv"

    file_path.write_text(
        "id,name,age\n"
        "1,John,25\n"
        "2,,30\n"
        "3,Sam,\n",
        encoding="utf-8",
    )

    result = preview_csv(str(file_path))

    assert result["total_rows"] == 3

    assert result["columns"][1]["missing_values"] == 1
    assert result["columns"][2]["missing_values"] == 1


def test_preview_csv_limit(tmp_path):
    file_path = tmp_path / "large.csv"

    file_path.write_text(
        "id,name\n"
        + "".join(
            f"{i},User{i}\n"
            for i in range(1, 21)
        ),
        encoding="utf-8",
    )

    result = preview_csv(str(file_path), limit=5)

    assert result["total_rows"] == 20
    assert len(result["preview"]) == 5


def test_preview_xlsx_success(tmp_path):
    file_path = tmp_path / "data.xlsx"

    workbook = Workbook()
    worksheet = workbook.active

    worksheet.append(["id", "name", "age"])
    worksheet.append([1, "John", 25])
    worksheet.append([2, "Alex", 30])

    workbook.save(file_path)
    workbook.close()

    result = preview_xlsx(str(file_path))

    assert result["total_rows"] == 2
    assert result["total_columns"] == 3
    assert len(result["preview"]) == 2

    assert result["preview"][0]["name"] == "John"


def test_preview_xlsx_missing_values(tmp_path):
    file_path = tmp_path / "missing.xlsx"

    workbook = Workbook()
    worksheet = workbook.active

    worksheet.append(["id", "name", "age"])
    worksheet.append([1, "John", 25])
    worksheet.append([2, None, 30])
    worksheet.append([3, "Sam", None])

    workbook.save(file_path)
    workbook.close()

    result = preview_xlsx(str(file_path))

    assert result["columns"][1]["missing_values"] == 1
    assert result["columns"][2]["missing_values"] == 1


def test_preview_missing_csv_file(tmp_path):
    file_path = tmp_path / "missing.csv"

    with pytest.raises(FileNotFoundError):
        preview_csv(str(file_path))


def test_preview_missing_xlsx_file(tmp_path):
    file_path = tmp_path / "missing.xlsx"

    with pytest.raises(FileNotFoundError):
        preview_xlsx(str(file_path))
