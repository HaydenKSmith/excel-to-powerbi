import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "powerbi" / "FieldServiceJobs.Report" / "definition" / "pages"
MODEL = ROOT / "powerbi" / "FieldServiceJobs.SemanticModel" / "definition"


def test_dashboard_cards_are_readable_and_visuals_do_not_overlap():
    page_files = sorted(PAGES.glob("*/page.json"))
    assert len(page_files) == 3
    for page_file in page_files:
        page = json.loads(page_file.read_text(encoding="utf-8"))
        visuals = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((page_file.parent / "visuals").glob("*/visual.json"))
        ]
        for visual in visuals:
            pos = visual["position"]
            assert pos["x"] >= 0 and pos["y"] >= 0
            assert pos["x"] + pos["width"] <= page["width"]
            assert pos["y"] + pos["height"] <= page["height"]
            if visual["visual"]["visualType"] == "card":
                assert pos["height"] >= 110
                assert pos["width"] >= 170
        for index, first in enumerate(visuals):
            a = first["position"]
            for second in visuals[index + 1 :]:
                b = second["position"]
                overlap = (
                    a["x"] < b["x"] + b["width"]
                    and b["x"] < a["x"] + a["width"]
                    and a["y"] < b["y"] + b["height"]
                    and b["y"] < a["y"] + a["height"]
                )
                assert not overlap, (page["displayName"], first["name"], second["name"])


def test_date_dimension_only_uses_complete_opened_dates():
    from python.clean_jobs import build_model

    tables = build_model(ROOT / "sample_data" / "field_service_jobs.xlsx")
    dates = tables["DimDate"]
    fact = tables["FactJob"]
    assert dates["month_year"].notna().all()
    assert dates["month_year"].str.strip().ne("").all()
    assert fact["opened_date"].notna().all()
    assert set(fact["opened_date"]).issubset(set(dates["date"]))

    relationships = (MODEL / "relationships.tmdl").read_text(encoding="utf-8")
    date_links = [
        block
        for block in relationships.strip().split("\n\n")
        if "toColumn: DimDate.date" in block
    ]
    assert len(date_links) == 1
    assert "fromColumn: FactJob.opened_date" in date_links[0]
    fact_model = (MODEL / "tables" / "FactJob.tmdl").read_text(encoding="utf-8")
    assert "USERELATIONSHIP" not in fact_model
    assert "TREATAS ( SelectedDates, FactJob[closed_date] )" in fact_model


def test_dashboard_headers_filters_and_theme():
    report = ROOT / "powerbi" / "FieldServiceJobs.Report"
    definition = json.loads((report / "definition" / "report.json").read_text(encoding="utf-8"))
    theme = definition["themeCollection"]["customTheme"]
    assert theme["type"] == "RegisteredResources"
    theme_file = report / "StaticResources" / "RegisteredResources" / theme["name"]
    assert json.loads(theme_file.read_text(encoding="utf-8"))["dataColors"]

    for page_file in sorted(PAGES.glob("*/page.json")):
        visuals = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in (page_file.parent / "visuals").glob("*/visual.json")
        ]
        headers = [v for v in visuals if v["visual"]["visualType"] == "textbox"]
        assert len(headers) == 1
        header = headers[0]["position"]
        for container in visuals:
            if container is headers[0]:
                continue
            assert container["position"]["y"] >= header["y"] + header["height"]
            visual = container["visual"]
            for state in visual["query"]["queryState"].values():
                for projection in state["projections"]:
                    assert projection["displayName"]
                    assert "_" not in projection["displayName"]
            if visual["visualType"] == "slicer":
                mode = visual["objects"]["data"][0]["properties"]["mode"]
                assert mode["expr"]["Literal"]["Value"] == "'Dropdown'"
                assert visual["objects"]["header"][0]["properties"]["text"]
