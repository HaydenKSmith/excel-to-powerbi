"""End-to-end tests for workbook generation and star-schema cleaning."""

from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from python.clean_jobs import build_model, combine_workbook, find_header_row
from sample_data.generate_messy_workbook import generate_workbook


def test_generator_writes_monthly_tabs_and_noise(tmp_path: Path):
    workbook_path = generate_workbook(tmp_path / "jobs.xlsx", seed=2025)
    workbook = load_workbook(workbook_path)
    assert "Jan 2025" in workbook.sheetnames
    assert "Feb-2025" in workbook.sheetnames
    assert "Lookups" in workbook.sheetnames
    assert "Notes" in workbook.sheetnames

    january = workbook["Jan 2025"]
    assert january["A1"].value == "Field Service Job Tracker"
    assert january["A3"].value == "Job ID"

    february = workbook["Feb-2025"]
    # February uses an extra instruction row, so headers sit on row 4.
    assert february["A4"].value == "JobID"


def test_header_detection_skips_title_banners(tmp_path: Path):
    workbook_path = generate_workbook(tmp_path / "jobs.xlsx", seed=2025)
    raw = pd.read_excel(workbook_path, sheet_name="May", header=None, dtype=object)
    assert find_header_row(raw) == 3  # 0-based index of row 4


def test_non_job_sheets_are_ignored(tmp_path: Path):
    workbook_path = generate_workbook(tmp_path / "jobs.xlsx", seed=2025)
    combined = combine_workbook(workbook_path)
    assert set(combined["source_sheet"].unique()).isdisjoint({"Lookups", "Notes"})
    assert combined["job_id"].map(lambda value: str(value).strip().lower() == "total").sum() == 0


def test_pipeline_builds_a_consistent_star_schema(tmp_path: Path):
    workbook_path = generate_workbook(tmp_path / "jobs.xlsx", seed=2025)
    tables = build_model(workbook_path)
    fact = tables["FactJob"]

    assert fact["job_id"].is_unique
    assert fact["job_id"].str.match(r"FS-2025-\d{4}").all()
    assert fact["opened_date"].notna().all()
    assert set(tables["DimRegion"]["region"]).issubset({"Central", "East", "North", "South", "West", "Unknown"})
    assert "Unknown" not in set(tables["DimRegion"]["region"])
    assert set(tables["DimCategory"]["category"]).issubset(
        {"Call-out", "Inspection", "Installation", "Maintenance", "Repair"}
    )

    assert set(fact["region_key"]).issubset(set(tables["DimRegion"]["region_key"]))
    assert set(fact["category_key"]).issubset(set(tables["DimCategory"]["category_key"]))
    assert set(fact["priority_key"]).issubset(set(tables["DimPriority"]["priority_key"]))
    assert set(fact["status_key"]).issubset(set(tables["DimStatus"]["status_key"]))
    assert set(fact["technician_key"]).issubset(set(tables["DimTechnician"]["technician_key"]))
    assert set(fact["opened_date_key"]).issubset(set(tables["DimDate"]["date_key"]))

    closed_keys = fact.loc[fact["closed_date_key"].notna(), "closed_date_key"]
    assert set(closed_keys).issubset(set(tables["DimDate"]["date_key"]))


def test_duplicates_are_removed_and_blank_rows_do_not_become_jobs(tmp_path: Path):
    workbook_path = generate_workbook(tmp_path / "jobs.xlsx", seed=2025)
    combined = combine_workbook(workbook_path)
    tables = build_model(workbook_path)
    # Combined still contains duplicate job ids; the fact table does not.
    assert combined["job_id"].duplicated().any() or combined["job_id"].map(
        lambda value: str(value).strip().upper().replace(" ", "")
    ).duplicated().any()
    assert tables["FactJob"]["job_id"].is_unique
    assert len(tables["FactJob"]) < len(combined)


def test_sla_and_backlog_fields_are_populated(tmp_path: Path):
    workbook_path = generate_workbook(tmp_path / "jobs.xlsx", seed=2025)
    fact = build_model(workbook_path)["FactJob"]

    closed = fact[fact["is_closed"]]
    assert closed["turnaround_hours"].notna().all()
    assert closed["sla_met"].notna().all()
    assert set(closed["sla_met"].unique()).issubset({True, False})

    open_jobs = fact[fact["is_open"]]
    assert open_jobs["age_days"].notna().all()
    assert (open_jobs["age_days"] >= 0).all()
    assert fact.loc[~fact["is_open"], "age_days"].isna().all()

    cancelled = fact[fact["is_cancelled"]]
    assert cancelled["turnaround_hours"].isna().all()


def test_same_seed_is_reproducible(tmp_path: Path):
    first = generate_workbook(tmp_path / "a.xlsx", seed=99)
    second = generate_workbook(tmp_path / "b.xlsx", seed=99)
    model_a = build_model(first)["FactJob"]
    model_b = build_model(second)["FactJob"]
    pd.testing.assert_frame_equal(model_a, model_b)
