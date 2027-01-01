"""Checks that the reviewable project files are present and well formed."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_power_query_scripts_exist():
    files = sorted((ROOT / "powerquery").glob("*.pq"))
    assert len(files) >= 12
    combined = (ROOT / "powerquery" / "04_JobsCombined.pq").read_text(encoding="utf-8")
    assert "fnCleanJobSheet" in combined
    assert "WorkbookPath" in combined


def test_dax_measures_are_commented():
    text = (ROOT / "dax" / "measures.dax").read_text(encoding="utf-8")
    assert "SLA Met %" in text
    assert text.count("//") >= 10


def test_pbip_pointer_and_model_files_exist():
    pbip = json.loads((ROOT / "powerbi" / "FieldServiceJobs.pbip").read_text(encoding="utf-8"))
    assert pbip["artifacts"][0]["report"]["path"] == "FieldServiceJobs.Report"
    pbir = json.loads(
        (ROOT / "powerbi" / "FieldServiceJobs.Report" / "definition.pbir").read_text(encoding="utf-8")
    )
    assert pbir["datasetReference"]["byPath"]["path"] == "../FieldServiceJobs.SemanticModel"
    model = ROOT / "powerbi" / "FieldServiceJobs.SemanticModel" / "definition"
    assert (model / "model.tmdl").is_file()
    assert (model / "tables" / "FactJob.tmdl").is_file()
    assert (model / "tables" / "DimDate.tmdl").is_file()
    fact = (model / "tables" / "FactJob.tmdl").read_text(encoding="utf-8")
    assert "measure 'SLA Met %'" in fact
