# Employee Attendance Automation System

## Purpose

This Python application processes fictional employee attendance records from
a CSV file. It validates the rows, calculates working hours, classifies late
and incomplete records, and creates CSV and text reports.

## Business rules

- Arrivals later than 09:15 are late; arrival at 09:15 is on time.
- Missing check-in or check-out is classified as incomplete.
- Check-out must be later than check-in.
- Duplicate employee and date combinations are reported as invalid.
- Hours are calculated for same-day shifts.
- Unpaid breaks and overtime are not calculated.

## Requirements

- Python 3.11 or newer
- pytest

## Install

python -m pip install -r requirements.txt