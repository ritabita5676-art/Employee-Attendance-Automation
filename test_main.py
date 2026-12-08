import pytest

from main import create_summary, validate_record


def test_valid_late_record_calculates_hours_and_status():
    row = {
        "employee_id": "E001",
        "employee_name": "Sam Example",
        "date": "2026-12-07",
        "check_in": "09:30",
        "check_out": "17:15",
    }

    result = validate_record(row)

    assert result["working_hours"] == "7.75"
    assert result["status"] == "Late"


def test_invalid_checkout_is_rejected():
    row = {
        "employee_id": "E002",
        "employee_name": "Alex Example",
        "date": "2026-12-07",
        "check_in": "17:00",
        "check_out": "09:00",
    }

    with pytest.raises(ValueError, match="Check-out must be later"):
        validate_record(row)


def test_incomplete_record_is_counted_as_edge_case():
    row = {
        "employee_id": "E003",
        "employee_name": "Taylor Example",
        "date": "2026-12-07",
        "check_in": "09:10",
        "check_out": "",
    }

    record = validate_record(row)
    summary = create_summary([record], [])

    assert record["status"] == "Incomplete"
    assert summary["incomplete_records"] == 1
    assert summary["total_working_hours"] == 0