"""Tests for mixed date parsing."""

from datetime import date, datetime

from python.dates import parse_date, parse_excel_serial


def test_iso_and_day_first_text_dates():
    assert parse_date("2025-03-15") == date(2025, 3, 15)
    assert parse_date("15/03/2025") == date(2025, 3, 15)
    assert parse_date("15-03-2025") == date(2025, 3, 15)
    assert parse_date("15 Mar 2025") == date(2025, 3, 15)
    assert parse_date("15-Mar-2025") == date(2025, 3, 15)


def test_ambiguous_slash_dates_are_day_first():
    # 03/04/2025 is 3 April, not 4 March.
    assert parse_date("03/04/2025") == date(2025, 4, 3)


def test_excel_serial_and_datetime_values():
    serial = (datetime(2025, 1, 20) - datetime(1899, 12, 30)).days
    assert parse_excel_serial(serial) == date(2025, 1, 20)
    assert parse_date(serial) == date(2025, 1, 20)
    assert parse_date(datetime(2025, 6, 2, 8, 30)) == date(2025, 6, 2)


def test_blank_and_invalid_dates_return_none():
    assert parse_date(None) is None
    assert parse_date("") is None
    assert parse_date("not a date") is None
