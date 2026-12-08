import csv
import logging
import re
from datetime import datetime, time
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "data" / "attendance.csv"
REPORT_DIR = BASE_DIR / "reports"
ATTENDANCE_REPORT = REPORT_DIR / "attendance_report.csv"
ERROR_REPORT = REPORT_DIR / "attendance_errors.csv"
SUMMARY_REPORT = REPORT_DIR / "attendance_summary.txt"
LOG_FILE = BASE_DIR / "automation.log"

# An arrival later than 09:15 is late. Exactly 09:15 is on time.
LATE_CUTOFF = time(9, 15)

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)


def parse_date(date_text):
    """Parse a date and require the exact YYYY-MM-DD format."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_text):
        raise ValueError("Date must use YYYY-MM-DD format")

    try:
        return datetime.strptime(date_text, "%Y-%m-%d").date()
    except ValueError as error:
        raise ValueError("Date is not a valid calendar date") from error


def parse_time(time_text, field_name):
    """Parse a time and require the exact HH:MM format."""
    if not re.fullmatch(r"\d{2}:\d{2}", time_text):
        raise ValueError(f"{field_name} time must use HH:MM format")

    try:
        return datetime.strptime(time_text, "%H:%M").time()
    except ValueError as error:
        raise ValueError(f"{field_name} is not a valid time") from error


def validate_record(row):
    """Validate one CSV row and return a normalized attendance record."""
    employee_id = (row.get("employee_id") or "").strip()
    employee_name = (row.get("employee_name") or "").strip()
    date_text = (row.get("date") or "").strip()
    check_in_text = (row.get("check_in") or "").strip()
    check_out_text = (row.get("check_out") or "").strip()

    if not employee_id:
        raise ValueError("Missing employee_id")
    if not employee_name:
        raise ValueError("Missing employee_name")
    if not date_text:
        raise ValueError("Missing date")

    attendance_date = parse_date(date_text)

    # Validate any time that was entered, even if the other time is missing.
    check_in = (
        parse_time(check_in_text, "Check-in")
        if check_in_text
        else None
    )
    check_out = (
        parse_time(check_out_text, "Check-out")
        if check_out_text
        else None
    )

    # A missing time is incomplete rather than a malformed record.
    if check_in is None or check_out is None:
        return {
            "employee_id": employee_id,
            "employee_name": employee_name,
            "date": attendance_date.isoformat(),
            "check_in": check_in_text,
            "check_out": check_out_text,
            "working_hours": "",
            "status": "Incomplete",
        }

    check_in_minutes = check_in.hour * 60 + check_in.minute
    check_out_minutes = check_out.hour * 60 + check_out.minute

    if check_out_minutes <= check_in_minutes:
        raise ValueError("Check-out must be later than check-in")

    minutes_worked = check_out_minutes - check_in_minutes
    hours_worked = minutes_worked / 60
    status = "Late" if check_in > LATE_CUTOFF else "Present"

    return {
        "employee_id": employee_id,
        "employee_name": employee_name,
        "date": attendance_date.isoformat(),
        "check_in": check_in.strftime("%H:%M"),
        "check_out": check_out.strftime("%H:%M"),
        "working_hours": f"{hours_worked:.2f}",
        "status": status,
    }


def process_file(file_path):
    """Read a CSV and separate valid records from invalid rows."""
    valid_records = []
    errors = []
    seen_employee_dates = set()

    required_columns = {
        "employee_id",
        "employee_name",
        "date",
        "check_in",
        "check_out",
    }

    with file_path.open("r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        actual_columns = set(reader.fieldnames or [])
        missing_columns = required_columns - actual_columns

        if missing_columns:
            missing_list = ", ".join(sorted(missing_columns))
            raise ValueError(f"Input CSV is missing columns: {missing_list}")

        for row_number, row in enumerate(reader, start=2):
            try:
                record = validate_record(row)

                # The input should contain one row per employee per date.
                key = (record["employee_id"], record["date"])
                if key in seen_employee_dates:
                    raise ValueError(
                        "Duplicate employee_id and date combination"
                    )

                seen_employee_dates.add(key)
                valid_records.append(record)

            except ValueError as error:
                message = str(error)
                errors.append({
                    "row_number": row_number,
                    "employee_id": (row.get("employee_id") or "").strip(),
                    "reason": message,
                })

                # The log records the row and issue, but not employee names.
                logging.warning("Input row %s skipped: %s", row_number, message)

    return valid_records, errors


def create_summary(records, errors):
    """Calculate record counts and hours for complete records."""
    late_count = 0
    incomplete_count = 0
    total_hours = 0.0

    for record in records:
        if record["status"] == "Incomplete":
            incomplete_count += 1
            continue

        total_hours += float(record["working_hours"])

        if record["status"] == "Late":
            late_count += 1

    return {
        "processed_records": len(records) + len(errors),
        "valid_records": len(records),
        "invalid_records": len(errors),
        "late_arrivals": late_count,
        "incomplete_records": incomplete_count,
        "total_working_hours": round(total_hours, 2),
    }


def write_csv_report(file_path, records, fieldnames):
    """Write records to a CSV file."""
    with file_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def write_reports(records, errors, summary):
    """Create the attendance, error, and summary reports."""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    attendance_fields = [
        "employee_id",
        "employee_name",
        "date",
        "check_in",
        "check_out",
        "working_hours",
        "status",
    ]
    error_fields = ["row_number", "employee_id", "reason"]

    write_csv_report(ATTENDANCE_REPORT, records, attendance_fields)
    write_csv_report(ERROR_REPORT, errors, error_fields)

    summary_text = (
        "Employee Attendance Summary\n"
        "===========================\n"
        f"Rows processed: {summary['processed_records']}\n"
        f"Valid records: {summary['valid_records']}\n"
        f"Invalid records: {summary['invalid_records']}\n"
        f"Late arrivals: {summary['late_arrivals']}\n"
        f"Incomplete records: {summary['incomplete_records']}\n"
        "Total recorded working hours: "
        f"{summary['total_working_hours']:.2f}\n"
    )
    SUMMARY_REPORT.write_text(summary_text, encoding="utf-8")


def run_attendance(input_file):
    """Process a selected CSV file and create the reports."""
    input_file = Path(input_file).expanduser()

    if not input_file.is_absolute():
        input_file = BASE_DIR / input_file

    if not input_file.is_file():
        print(f"File not found: {input_file}")
        return

    try:
        records, errors = process_file(input_file)
        summary = create_summary(records, errors)
        write_reports(records, errors, summary)

        logging.info(
            "Processing completed: %s valid, %s invalid",
            summary["valid_records"],
            summary["invalid_records"],
        )

        print("\nATTENDANCE PROCESSING COMPLETED")
        print(f"Rows processed: {summary['processed_records']}")
        print(f"Valid records: {summary['valid_records']}")
        print(f"Invalid records: {summary['invalid_records']}")
        print(f"Late arrivals: {summary['late_arrivals']}")
        print(f"Incomplete records: {summary['incomplete_records']}")
        print(
            "Total recorded working hours: "
            f"{summary['total_working_hours']:.2f}"
        )
        print(f"Reports created in: {REPORT_DIR}")

    except (OSError, csv.Error, ValueError) as error:
        logging.exception("Attendance processing failed")
        print(f"Could not process the file: {error}")


def show_menu():
    """Display the interactive options."""
    print("\n=== Employee Attendance Automation ===")
    print("1. Process the sample attendance file")
    print("2. Process another CSV file")
    print("3. View the latest summary")
    print("4. Show attendance rules")
    print("0. Exit")


def main():
    """Run the interactive menu."""
    while True:
        show_menu()
        choice = input("Choose an option: ").strip()

        if choice == "1":
            run_attendance(INPUT_FILE)

        elif choice == "2":
            entered_path = input(
                "Enter the CSV path. "
                "Relative paths start from the project folder: "
            ).strip().strip('"')

            if entered_path:
                run_attendance(entered_path)
            else:
                print("No file path was entered.")

        elif choice == "3":
            if SUMMARY_REPORT.is_file():
                print("\n" + SUMMARY_REPORT.read_text(encoding="utf-8"))
            else:
                print("No summary exists yet. Process a file first.")

        elif choice == "4":
            print("\nAttendance rules")
            print("- Arrivals after 09:15 are late.")
            print("- An arrival at exactly 09:15 is on time.")
            print("- Missing check-in or check-out is incomplete.")
            print("- Check-out must be later than check-in.")
            print("- Shifts are assumed to start and end on the same day.")
            print("- Breaks and overtime are not calculated.")

        elif choice == "0":
            print("Goodbye.")
            break

        else:
            print("Invalid choice. Enter 1, 2, 3, 4, or 0.")


if __name__ == "__main__":
    main()