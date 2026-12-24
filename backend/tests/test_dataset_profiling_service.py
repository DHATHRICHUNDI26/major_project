
import pytest
from openpyxl import Workbook

from app.services.dataset_profiling_service import (
    profile_csv,
    profile_xlsx,
)


def test_profile_csv_success(tmp_path):
    file_path = tmp_path / "data.csv"

    file_path.write_text(
        "age,salary,city\n"
        "25,30000,Delhi\n"
        "30,40000,Mumbai\n"
        "35,50000,Delhi\n",
        encoding="utf-8",
    )

    result = profile_csv(str(file_path))

    assert result["total_rows"] == 3
    assert result["total_columns"] == 3
    assert result["duplicate_rows"] == 0

    age_profile = next(
        col for col in result["columns"]
        if col["name"] == "age"
    )

    assert age_profile["statistics"]["mean"] == 30.0
    assert age_profile["statistics"]["median"] == 30.0
    assert age_profile["statistics"]["minimum"] == 25
    assert age_profile["statistics"]["maximum"] == 35


def test_profile_csv_missing_values(tmp_path):
    file_path = tmp_path / "missing.csv"

    file_path.write_text(
        "id,name,age\n"
        "1,John,25\n"
        "2,,30\n"
        "3,Sam,\n",
        encoding="utf-8",
    )

    result = profile_csv(str(file_path))

    name_profile = next(
        col for col in result["columns"]
        if col["name"] == "name"
    )

    age_profile = next(
        col for col in result["columns"]
        if col["name"] == "age"
    )

    assert name_profile["missing_values"] == 1
    assert name_profile["missing_percentage"] == pytest.approx(33.33)

    assert age_profile["missing_values"] == 1
    assert age_profile["missing_percentage"] == pytest.approx(33.33)


def test_profile_csv_unique_values(tmp_path):
    file_path = tmp_path / "categories.csv"

    file_path.write_text(
        "city\n"
        "Delhi\n"
        "Mumbai\n"
        "Delhi\n"
        "Chennai\n",
        encoding="utf-8",
    )

    result = profile_csv(str(file_path))

    city_profile = result["columns"][0]

    assert city_profile["unique_values"] == 3
    assert city_profile["statistics"]["most_frequent_value"] == "Delhi"
    assert city_profile["statistics"]["most_frequent_count"] == 2


def test_profile_csv_duplicate_rows(tmp_path):
    file_path = tmp_path / "duplicates.csv"

    file_path.write_text(
        "id,name\n"
        "1,John\n"
        "2,Alex\n"
        "1,John\n"
        "3,Sam\n",
        encoding="utf-8",
    )

    result = profile_csv(str(file_path))

    assert result["total_rows"] == 4
    assert result["duplicate_rows"] == 1


def test_profile_xlsx_success(tmp_path):
    file_path = tmp_path / "data.xlsx"

    workbook = Workbook()
    worksheet = workbook.active

    worksheet.append(["age", "salary", "city"])
    worksheet.append([25, 30000, "Delhi"])
    worksheet.append([30, 40000, "Mumbai"])
    worksheet.append([35, 50000, "Delhi"])

    workbook.save(file_path)
    workbook.close()

    result = profile_xlsx(str(file_path))

    assert result["total_rows"] == 3
    assert result["total_columns"] == 3
    assert result["duplicate_rows"] == 0

    age_profile = next(
        col for col in result["columns"]
        if col["name"] == "age"
    )

    assert age_profile["statistics"]["mean"] == 30.0


def test_profile_xlsx_duplicate_rows(tmp_path):
    file_path = tmp_path / "duplicates.xlsx"

    workbook = Workbook()
    worksheet = workbook.active

    worksheet.append(["id", "name"])
    worksheet.append([1, "John"])
    worksheet.append([2, "Alex"])
    worksheet.append([1, "John"])

    workbook.save(file_path)
    workbook.close()

    result = profile_xlsx(str(file_path))

    assert result["total_rows"] == 3
    assert result["duplicate_rows"] == 1


def test_profile_missing_csv_file(tmp_path):
    file_path = tmp_path / "missing.csv"

    with pytest.raises(FileNotFoundError):
        profile_csv(str(file_path))


def test_profile_missing_xlsx_file(tmp_path):
    file_path = tmp_path / "missing.xlsx"

    with pytest.raises(FileNotFoundError):
        profile_xlsx(str(file_path))
