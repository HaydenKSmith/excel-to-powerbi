"""Write the Power BI Project (PBIP) files from the Power Query and DAX sources.

The generated project is text-based so it can be reviewed on Linux. JSON files
are checked against the published Fabric schemas. The project still has to be
opened in Power BI Desktop on Windows before it can be treated as verified.
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PQ = ROOT / "powerquery"
DAX = ROOT / "dax" / "measures.dax"
PBIP_ROOT = ROOT / "powerbi"
MODEL_NAME = "FieldServiceJobs"
SM = PBIP_ROOT / f"{MODEL_NAME}.SemanticModel"
RP = PBIP_ROOT / f"{MODEL_NAME}.Report"


def guid() -> str:
    return str(uuid.uuid4())


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def read_pq(name: str) -> str:
    text = (PQ / name).read_text(encoding="utf-8")
    # Drop leading comment-only lines? Keep comments: Power Query allows //.
    return text.strip() + "\n"


def indent_m(source: str, spaces: int = 16) -> str:
    pad = " " * spaces
    return "\n".join(pad + line if line else pad.rstrip() for line in source.splitlines())


def tmdl_column(
    name: str,
    data_type: str,
    source: str | None = None,
    fmt: str | None = None,
    hidden: bool = False,
    key: bool = False,
    sort_by: str | None = None,
    date: bool = False,
) -> str:
    quoted = f"'{name}'" if " " in name else name
    lines = [f"\tcolumn {quoted}", f"\t\tdataType: {data_type}"]
    if key:
        lines.append("\t\tisKey")
    if hidden:
        lines.append("\t\tisHidden")
    if fmt:
        lines.append(f"\t\tformatString: {fmt}")
    lines.append(f"\t\tlineageTag: {guid()}")
    lines.append("\t\tsummarizeBy: none")
    source_name = source or name
    source_quoted = f'"{source_name}"' if " " in source_name else source_name
    lines.append(f"\t\tsourceColumn: {source_quoted}")
    if sort_by:
        sort_quoted = f"'{sort_by}'" if " " in sort_by else sort_by
        lines.append(f"\t\tsortByColumn: {sort_quoted}")
    lines.append("")
    lines.append("\t\tannotation SummarizationSetBy = Automatic")
    if date:
        lines.append("\t\tannotation UnderlyingDateTimeDataType = Date")
    return "\n".join(lines)


def tmdl_measure(name: str, expression: str, fmt: str | None, comment: str) -> str:
    quoted = f"'{name}'" if " " in name or "%" in name else name
    expr_lines = expression.strip().splitlines()
    if len(expr_lines) == 1:
        body = f"\tmeasure {quoted} = {expr_lines[0]}"
    else:
        body = f"\tmeasure {quoted} = {expr_lines[0]}\n" + "\n".join("\t\t\t" + line for line in expr_lines[1:])
    extra = [f"\t\t/// {comment}", body]
    # The docstring must come before the measure in TMDL. Rebuild.
    block = [f"\t/// {comment}"]
    if len(expr_lines) == 1:
        block.append(f"\tmeasure {quoted} = {expr_lines[0]}")
    else:
        block.append(f"\tmeasure {quoted} =")
        for line in expr_lines:
            block.append(f"\t\t\t{line}")
    if fmt:
        block.append(f"\t\tformatString: {fmt}")
    block.append(f"\t\tlineageTag: {guid()}")
    return "\n".join(block)


def parse_measures(path: Path) -> list[tuple[str, str, str]]:
    """Return (name, expression, comment) from measures.dax."""
    text = path.read_text(encoding="utf-8")
    blocks = []
    comment = ""
    current_name = None
    current_expr: list[str] = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("//"):
            if current_name is None and not comment:
                comment = line[2:].strip()
            continue
        if not line.strip():
            if current_name is not None:
                blocks.append((current_name, "\n".join(current_expr).strip(), comment))
                current_name = None
                current_expr = []
                comment = ""
            continue
        if current_name is None and "=" in line:
            current_name, first = line.split("=", 1)
            current_name = current_name.strip()
            current_expr = [first.strip()] if first.strip() else []
        elif current_name is not None:
            current_expr.append(line)
    if current_name is not None:
        blocks.append((current_name, "\n".join(current_expr).strip(), comment))
    return blocks


MEASURE_FORMATS = {
    "Job Count": "#,0",
    "Open Jobs": "#,0",
    "Closed Jobs": "#,0",
    "Cancelled Jobs": "#,0",
    "Backlog": "#,0",
    "Jobs Opened": "#,0",
    "Jobs Closed": "#,0",
    "Avg Turnaround Hours": "#,0.0",
    "Avg Turnaround Days": "#,0.0",
    "Median Turnaround Hours": "#,0.0",
    "SLA Eligible Jobs": "#,0",
    "SLA Met Jobs": "#,0",
    "SLA Missed Jobs": "#,0",
    "SLA Met %": "0.0%",
    "Avg Backlog Age Days": "#,0.0",
    "Backlog Over 7 Days": "#,0",
    "Critical Open Jobs": "#,0",
    "SLA Met % PY": "0.0%",
}


def partition(table: str, query_name: str, source: str) -> str:
    return (
        f"\tpartition {table} = m\n"
        f"\t\tmode: import\n"
        f"\t\tsource = ```\n"
        f"{indent_m(source)}\n"
        f"\t\t\t\t```\n"
    )


def write_expression(name: str, source: str, kind: str, parameter: bool = False) -> str:
    quoted = f"'{name}'" if " " in name else name
    if parameter:
        # A parameter is written in TMDL's single-line form: the default value
        # followed by one meta record. The .pq file keeps its own meta record for
        # readability, so only the quoted default value is taken from it here.
        # (Adding a second meta after a fenced block that already ends in meta
        # makes Power BI Desktop reject the project with "Token ';' expected".)
        value = re.search(r'^\s*("[^"]*")', source, re.M).group(1)
        lines = [
            f'expression {quoted} = {value} meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
            f"\tlineageTag: {guid()}",
        ]
    else:
        lines = [
            f"expression {quoted} = ```",
            indent_m(source, 8).rstrip(),
            "\t```",
            f"\tlineageTag: {guid()}",
        ]
    if parameter:
        lines.append("\tqueryGroup: Parameters")
    lines.append("")
    lines.append(f"\tannotation PBI_ResultType = {kind}")
    return "\n".join(lines)


def write_model() -> None:
    definition = SM / "definition"
    tables = definition / "tables"
    tables.mkdir(parents=True, exist_ok=True)

    (definition / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1567\n", encoding="utf-8")

    expressions = [
        write_expression("WorkbookPath", read_pq("00_WorkbookPath.pq"), "Text", parameter=True),
        write_expression("fnParseDate", read_pq("01_fnParseDate.pq"), "Function"),
        write_expression("fnStandardiseLabel", read_pq("02_fnStandardiseLabel.pq"), "Function"),
        write_expression("fnCleanJobSheet", read_pq("03_fnCleanJobSheet.pq"), "Function"),
        write_expression("JobsCombined", read_pq("04_JobsCombined.pq"), "Table"),
    ]
    (definition / "expressions.tmdl").write_text("\n\n".join(expressions) + "\n", encoding="utf-8")

    measures = parse_measures(DAX)
    measure_tmdl = "\n\n".join(
        tmdl_measure(name, expr, MEASURE_FORMATS.get(name), comment or name)
        for name, expr, comment in measures
    )

    fact_columns = "\n\n".join(
        [
            tmdl_column("job_key", "int64", hidden=True),
            tmdl_column("job_id", "string"),
            tmdl_column("opened_date", "dateTime", fmt="yyyy-mm-dd", date=True),
            tmdl_column("closed_date", "dateTime", fmt="yyyy-mm-dd", date=True),
            tmdl_column("opened_date_key", "int64", hidden=True),
            tmdl_column("closed_date_key", "int64", hidden=True),
            tmdl_column("region_key", "int64", hidden=True),
            tmdl_column("category_key", "int64", hidden=True),
            tmdl_column("priority_key", "int64", hidden=True),
            tmdl_column("status_key", "int64", hidden=True),
            tmdl_column("technician_key", "int64", hidden=True),
            tmdl_column("sla_hours", "int64", fmt="#,0"),
            tmdl_column("turnaround_hours", "double", fmt="#,0.0"),
            tmdl_column("sla_met", "boolean"),
            tmdl_column("is_open", "boolean"),
            tmdl_column("is_closed", "boolean"),
            tmdl_column("is_cancelled", "boolean"),
            tmdl_column("age_days", "int64", fmt="#,0"),
            tmdl_column("source_sheet", "string"),
            tmdl_column("notes", "string"),
        ]
    )
    fact = (
        f"table FactJob\n\tlineageTag: {guid()}\n\n"
        f"{measure_tmdl}\n\n"
        f"{fact_columns}\n\n"
        f"{partition('FactJob', 'FactJob', read_pq('05_FactJob.pq'))}\n"
        f"\tannotation PBI_ResultType = Table\n"
    )
    (tables / "FactJob.tmdl").write_text(fact, encoding="utf-8")

    def dim_table(table: str, pq_file: str, columns: list[str], date_table: bool = False) -> None:
        header = f"table {table}\n\tlineageTag: {guid()}\n"
        if date_table:
            header += "\tdataCategory: Time\n"
        body = "\n\n".join(columns)
        text = f"{header}\n{body}\n\n{partition(table, table, read_pq(pq_file))}\n\tannotation PBI_ResultType = Table\n"
        (tables / f"{table}.tmdl").write_text(text, encoding="utf-8")

    dim_table(
        "DimRegion",
        "06_DimRegion.pq",
        [
            tmdl_column("region_key", "int64", hidden=True, key=True),
            tmdl_column("region", "string", sort_by="sort_order"),
            tmdl_column("sort_order", "int64", hidden=True),
        ],
    )
    dim_table(
        "DimCategory",
        "07_DimCategory.pq",
        [
            tmdl_column("category_key", "int64", hidden=True, key=True),
            tmdl_column("category", "string", sort_by="sort_order"),
            tmdl_column("sort_order", "int64", hidden=True),
        ],
    )
    dim_table(
        "DimPriority",
        "08_DimPriority.pq",
        [
            tmdl_column("priority_key", "int64", hidden=True, key=True),
            tmdl_column("priority", "string", sort_by="sort_order"),
            tmdl_column("sort_order", "int64", hidden=True),
        ],
    )
    dim_table(
        "DimStatus",
        "09_DimStatus.pq",
        [
            tmdl_column("status_key", "int64", hidden=True, key=True),
            tmdl_column("status", "string", sort_by="sort_order"),
            tmdl_column("sort_order", "int64", hidden=True),
        ],
    )
    dim_table(
        "DimTechnician",
        "10_DimTechnician.pq",
        [
            tmdl_column("technician_key", "int64", hidden=True, key=True),
            tmdl_column("technician", "string"),
        ],
    )
    dim_table(
        "DimDate",
        "11_DimDate.pq",
        [
            tmdl_column("date_key", "int64", hidden=True),
            tmdl_column("date", "dateTime", fmt="yyyy-mm-dd", key=True, date=True),
            tmdl_column("year", "int64", fmt="0"),
            tmdl_column("quarter_number", "int64", fmt="0", hidden=True),
            tmdl_column("quarter", "string"),
            tmdl_column("month_number", "int64", fmt="0", hidden=True),
            tmdl_column("month_name", "string", sort_by="month_number"),
            tmdl_column("month_year", "string", sort_by="month_year_sort"),
            tmdl_column("month_year_sort", "int64", fmt="0", hidden=True),
            tmdl_column("day_of_week_number", "int64", fmt="0", hidden=True),
            tmdl_column("day_of_week", "string", sort_by="day_of_week_number"),
        ],
        date_table=True,
    )

    relationships = "\n\n".join(
        [
            f"relationship {guid()}\n\tfromColumn: FactJob.region_key\n\ttoColumn: DimRegion.region_key",
            f"relationship {guid()}\n\tfromColumn: FactJob.category_key\n\ttoColumn: DimCategory.category_key",
            f"relationship {guid()}\n\tfromColumn: FactJob.priority_key\n\ttoColumn: DimPriority.priority_key",
            f"relationship {guid()}\n\tfromColumn: FactJob.status_key\n\ttoColumn: DimStatus.status_key",
            f"relationship {guid()}\n\tfromColumn: FactJob.technician_key\n\ttoColumn: DimTechnician.technician_key",
            f"relationship {guid()}\n\tfromColumn: FactJob.opened_date\n\ttoColumn: DimDate.date",
        ]
    )
    (definition / "relationships.tmdl").write_text(relationships + "\n", encoding="utf-8")

    model = """model Model
	culture: en-US
	defaultPowerBIDataSourceVersion: powerBI_V3
	discourageImplicitMeasures
	sourceQueryCulture: en-GB
	dataAccessOptions
		legacyRedirects
		returnErrorValuesAsNull

queryGroup Parameters

	annotation PBI_QueryGroupOrder = 0

annotation PBI_QueryOrder = ["WorkbookPath","fnParseDate","fnStandardiseLabel","fnCleanJobSheet","JobsCombined","DimRegion","DimCategory","DimPriority","DimStatus","DimTechnician","DimDate","FactJob"]

annotation __PBI_TimeIntelligenceEnabled = 0

ref table FactJob
ref table DimRegion
ref table DimCategory
ref table DimPriority
ref table DimStatus
ref table DimTechnician
ref table DimDate
ref expression WorkbookPath
ref expression fnParseDate
ref expression fnStandardiseLabel
ref expression fnCleanJobSheet
ref expression JobsCombined
"""
    (definition / "model.tmdl").write_text(model, encoding="utf-8")

    write_json(
        SM / "definition.pbism",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
            "version": "4.2",
            "settings": {},
        },
    )
    write_json(
        SM / ".platform",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": "SemanticModel", "displayName": MODEL_NAME},
            "config": {"version": "2.0", "logicalId": guid()},
        },
    )


def visual_name() -> str:
    return uuid.uuid4().hex[:20]


def column_field(entity: str, prop: str) -> dict:
    return {
        "Column": {
            "Expression": {"SourceRef": {"Entity": entity}},
            "Property": prop,
        }
    }


def measure_field(entity: str, prop: str) -> dict:
    return {
        "Measure": {
            "Expression": {"SourceRef": {"Entity": entity}},
            "Property": prop,
        }
    }


def projection(field: dict, query_ref: str, native: str) -> dict:
    return {"field": field, "queryRef": query_ref, "nativeQueryRef": native}


NAVY = "#102A43"
ACCENT = "#1769AA"
TEXT = "#243442"
MUTED = "#5F6C78"
PAGE_BG = "#F2F4F7"
BORDER = "#DDE3E9"
FONT = "Segoe UI"
FONT_SEMIBOLD = "Segoe UI Semibold"
THEME_FILE = "FieldServiceTheme.json"

DISPLAY_NAMES = {
    "month_year": "Month",
    "region": "Region",
    "category": "Category",
    "priority": "Priority",
    "status": "Status",
    "Avg Turnaround Hours": "Average Turnaround (Hours)",
    "Avg Backlog Age Days": "Average Backlog Age (Days)",
    "Median Turnaround Hours": "Median Turnaround (Hours)",
    "SLA Missed Jobs": "Jobs Missing SLA",
}

PAGE_HEADERS = {
    "Overview": ("Field Service Jobs: Overview", "Job volumes, current backlog and service performance across regions and categories."),
    "Backlog": ("Backlog", "Open jobs, ageing and critical work that still needs attention."),
    "SLA and turnaround": ("SLA and Turnaround", "Service-level performance and the time taken to close jobs."),
}

TABLE_TITLES = {
    "Overview": "Summary by Region",
    "Backlog": "Backlog by Region, Category and Priority",
    "SLA and turnaround": "Closed Jobs by Priority and Category",
}


class Colour(str):
    pass


def display_name(name: str) -> str:
    if name in DISPLAY_NAMES:
        return DISPLAY_NAMES[name]
    if name == name.lower():
        return name.replace("_", " ").title()
    return name


def obj(**properties) -> list[dict]:
    return [{"properties": properties}]


def pbir_value(value):
    if isinstance(value, Colour):
        return {
            "solid": {
                "color": {"expr": {"Literal": {"Value": "'" + str(value) + "'"}}}
            }
        }
    if isinstance(value, bool):
        literal = "true" if value else "false"
    elif isinstance(value, (int, float)):
        literal = f"{value}D"
    else:
        literal = "'" + str(value).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": literal}}}


def pbir_objects(objects: dict) -> dict:
    return {
        name: [{"properties": {key: pbir_value(value) for key, value in entry["properties"].items()}}
               for entry in entries]
        for name, entries in objects.items()
    }


def theme_value(value):
    if isinstance(value, Colour):
        return {"solid": {"color": str(value)}}
    if isinstance(value, dict):
        if set(value) == {"properties"}:
            return theme_value(value["properties"])
        return {key: theme_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [theme_value(item) for item in value]
    return value


def tile(padding: int = 12) -> dict:
    return {
        "background": obj(show=True, color=Colour("#FFFFFF"), transparency=0),
        "border": obj(show=True, color=Colour(BORDER), radius=6),
        "padding": obj(top=8, bottom=8, left=padding, right=padding),
        "visualHeader": obj(show=False),
    }


def title_style(text: str | None = None) -> list[dict]:
    properties = {
        "show": True,
        "fontColor": Colour(NAVY),
        "fontFamily": FONT_SEMIBOLD,
        "fontSize": 11,
        "alignment": "left",
        "titleWrap": False,
    }
    if text is not None:
        properties["text"] = text
    return obj(**properties)


def precision_for(name: str) -> int:
    fmt = MEASURE_FORMATS.get(name, "")
    return 1 if ".0" in fmt else 0


def report_theme() -> dict:
    chart_style = {
        "categoryAxis": obj(
            showAxisTitle=False, fontFamily=FONT, fontSize=9,
            labelColor=Colour(MUTED), gridlineShow=False,
        ),
        "valueAxis": obj(
            showAxisTitle=False, fontFamily=FONT, fontSize=9,
            labelColor=Colour(MUTED), gridlineShow=True,
            gridlineColor=Colour("#E8ECF0"), labelDisplayUnits=1,
        ),
        "labels": obj(color=Colour(TEXT), fontFamily=FONT, fontSize=9, labelDisplayUnits=1),
        "dataPoint": obj(defaultColor=Colour(ACCENT)),
        "legend": obj(show=False),
    }
    styles = {
        "*": {
            "*": {
                **tile(),
                "title": title_style(),
            }
        },
        "page": {
            "*": {
                "background": obj(color=Colour(PAGE_BG), transparency=0),
                "outspace": obj(color=Colour(PAGE_BG), transparency=0),
            }
        },
        "card": {
            "*": {
                "labels": obj(color=Colour(NAVY), fontFamily=FONT_SEMIBOLD, fontSize=26, labelDisplayUnits=1),
                "categoryLabels": obj(show=True, color=Colour(MUTED), fontFamily=FONT, fontSize=10),
            }
        },
        "slicer": {
            "*": {
                "data": obj(mode="Dropdown"),
                "header": obj(show=True, fontColor=Colour(NAVY), fontFamily=FONT_SEMIBOLD, textSize=9,
                              background=Colour("#FFFFFF")),
                "items": obj(fontColor=Colour(TEXT), fontFamily=FONT, textSize=10,
                             background=Colour("#FFFFFF")),
            }
        },
        "tableEx": {
            "*": {
                "columnHeaders": obj(
                    bold=True, fontColor=Colour(NAVY), backColor=Colour("#E8EEF3"),
                    fontFamily=FONT, fontSize=9, wordWrap=False,
                ),
                "values": obj(
                    fontColorPrimary=Colour(TEXT), fontColorSecondary=Colour(TEXT),
                    backColorPrimary=Colour("#FFFFFF"), backColorSecondary=Colour("#F6F8FA"),
                    fontFamily=FONT, fontSize=9, wordWrap=False,
                ),
                "grid": obj(
                    gridHorizontal=True, gridHorizontalColor=Colour("#E8ECF0"),
                    gridVertical=False, rowPadding=1,
                ),
                "total": obj(
                    totals=True, bold=True, fontColor=Colour(NAVY),
                    backColor=Colour("#E8EEF3"), fontFamily=FONT, fontSize=9,
                ),
            }
        },
    }
    for chart_type in ["lineChart", "clusteredBarChart", "clusteredColumnChart"]:
        styles[chart_type] = {"*": chart_style}
    return {
        "name": "FieldServiceTheme",
        "dataColors": [ACCENT] * 8,
        "foreground": TEXT,
        "foregroundNeutralSecondary": MUTED,
        "foregroundNeutralTertiary": "#7B8792",
        "background": "#FFFFFF",
        "backgroundLight": PAGE_BG,
        "backgroundNeutral": BORDER,
        "tableAccent": ACCENT,
        "firstLevelElements": TEXT,
        "secondLevelElements": MUTED,
        "thirdLevelElements": BORDER,
        "fourthLevelElements": PAGE_BG,
        "hyperlink": ACCENT,
        "textClasses": {
            "callout": {"fontSize": 26, "fontFace": FONT_SEMIBOLD, "color": NAVY},
            "title": {"fontSize": 11, "fontFace": FONT_SEMIBOLD, "color": NAVY},
            "header": {"fontSize": 10, "fontFace": FONT_SEMIBOLD, "color": NAVY},
            "label": {"fontSize": 9, "fontFace": FONT, "color": TEXT},
        },
        "visualStyles": theme_value(styles),
    }


def fields_of(query_state: dict) -> list[dict]:
    return [
        projection
        for state in query_state.values()
        for projection in state.get("projections", [])
    ]


def field_name(item: dict) -> str:
    field = item["field"]
    return next(iter(field.values()))["Property"]


def write_visual(
    page_dir: Path, visual_type: str, x: int, y: int, w: int, h: int, z: int,
    query_state: dict, page_name: str = "Overview",
) -> None:
    name = visual_name()
    visual = {
        "visualType": visual_type,
        "query": {"queryState": json.loads(json.dumps(query_state))},
        "drillFilterOtherVisuals": True,
    }
    payload = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/1.4.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": visual,
    }

    if visual_type == "textbox":
        title, subtitle = PAGE_HEADERS[page_name]
        del visual["query"]
        visual["objects"] = {
            "general": obj(paragraphs=[
                {
                    "textRuns": [{
                        "value": title,
                        "textStyle": {
                            "fontFamily": FONT_SEMIBOLD, "fontSize": "20pt",
                            "fontWeight": "bold", "color": "#FFFFFF",
                        },
                    }],
                    "horizontalTextAlignment": "left",
                },
                {
                    "textRuns": [{
                        "value": subtitle,
                        "textStyle": {"fontFamily": FONT, "fontSize": "10pt", "color": "#FFFFFF"},
                    }],
                    "horizontalTextAlignment": "left",
                },
            ])
        }
        visual["visualContainerObjects"] = pbir_objects({
            "background": obj(show=True, color=Colour(NAVY), transparency=0),
            "border": obj(show=False),
            "padding": obj(top=8, bottom=4, left=16, right=16),
            "title": obj(show=False),
            "visualHeader": obj(show=False),
        })
        write_json(page_dir / "visuals" / name / "visual.json", payload)
        return

    state = visual["query"]["queryState"]
    for item in fields_of(state):
        original = field_name(item)
        item["displayName"] = display_name(original)

    objects = {}
    container = tile(12)
    container["title"] = obj(show=False)

    if visual_type == "card":
        measure = field_name(state["Values"]["projections"][0])
        objects = {
            "labels": obj(
                fontSize=26, color=Colour(NAVY), fontFamily=FONT_SEMIBOLD,
                labelDisplayUnits=1, labelPrecision=precision_for(measure),
            ),
            "categoryLabels": obj(
                show=True, fontSize=10, color=Colour(MUTED), fontFamily=FONT,
            ),
        }
        container["border"] = obj(show=True, color=Colour("#CBD5DF"), radius=6)
    elif visual_type == "slicer":
        label = display_name(field_name(state["Values"]["projections"][0]))
        objects = {
            "data": obj(mode="Dropdown"),
            "header": obj(
                show=True, text=label, fontColor=Colour(NAVY),
                fontFamily=FONT_SEMIBOLD, textSize=9, background=Colour("#FFFFFF"),
            ),
            "items": obj(
                fontColor=Colour(TEXT), fontFamily=FONT, textSize=10,
                background=Colour("#FFFFFF"),
            ),
        }
        container["padding"] = obj(top=6, bottom=6, left=12, right=12)
    elif visual_type in ["lineChart", "clusteredBarChart", "clusteredColumnChart"]:
        category = state["Category"]["projections"][0]
        measure_item = state["Y"]["projections"][0]
        measure = field_name(measure_item)
        cat = field_name(category)
        titles = {
            ("month_year", "Jobs Opened"): "Jobs Opened by Month",
            ("month_year", "SLA Met %"): "SLA Met by Month",
            ("region", "SLA Met %"): "SLA Met by Region",
            ("category", "Job Count"): "Jobs by Category",
            ("region", "Backlog"): "Backlog by Region",
            ("status", "Open Jobs"): "Open Jobs by Status",
            ("category", "Avg Turnaround Hours"): "Average Turnaround (Hours) by Category",
        }
        container["title"] = title_style(titles.get((cat, measure), f"{display_name(measure)} by {display_name(cat)}"))
        objects = {
            "general": obj(responsive=False),
            "categoryAxis": obj(
                showAxisTitle=False, titleText=display_name(cat),
                fontFamily=FONT, fontSize=9, labelColor=Colour(MUTED),
            ),
            "valueAxis": obj(
                show=False, showAxisTitle=False, titleText=display_name(measure),
                gridlineShow=False,
            ),
            "labels": obj(
                show=True, color=Colour(TEXT), fontFamily=FONT, fontSize=9,
                labelDisplayUnits=1, labelPrecision=precision_for(measure),
            ),
            "dataPoint": obj(defaultColor=Colour(ACCENT)),
            "legend": obj(show=False),
        }
        if visual_type == "lineChart":
            objects["lineStyles"] = obj(strokeWidth=2, showMarker=True, markerShape="circle", markerSize=4,
                                        markerColor=Colour(ACCENT))
            objects["categoryAxis"][0]["properties"]["axisType"] = "Categorical"
            sort_field, direction = category["field"], "Ascending"
        else:
            objects["labels"][0]["properties"]["labelPosition"] = "OutsideEnd"
            sort_field, direction = measure_item["field"], "Descending"
        visual["query"]["sortDefinition"] = {
            "sort": [{"field": sort_field, "direction": direction}],
            "isDefaultSort": False,
        }
    elif visual_type == "tableEx":
        container["title"] = title_style(TABLE_TITLES[page_name])
        objects = report_theme_source_table()

    visual["objects"] = pbir_objects(objects)
    if visual_type == "tableEx":
        items = state["Values"]["projections"]
        weights = [
            (1.65 if w < 1000 else 1.35) if field_name(item) in ["Avg Turnaround Hours", "Avg Backlog Age Days"]
            else 1.1 if field_name(item) == "category"
            else 0.75 if field_name(item) in ["Backlog", "region"] and page_name == "Overview"
            else 1.0
            for item in items
        ]
        # Leave room for the table's vertical scrollbar.
        available = w - 24 - 30
        visual["objects"]["columnWidth"] = [
            {
                "properties": {"value": pbir_value(int(available * weight / sum(weights)))},
                "selector": {"metadata": item["queryRef"]},
            }
            for item, weight in zip(items, weights)
        ]
    if visual_type == "tableEx":
        visual["objects"]["columnFormatting"] = []
        for item in state["Values"]["projections"]:
            numeric = "Measure" in item["field"]
            properties = {
                "alignment": pbir_value("Left"),
                "styleHeader": pbir_value(True),
                "styleTotal": pbir_value(True),
                "styleValues": pbir_value(True),
            }
            if numeric:
                properties["labelDisplayUnits"] = pbir_value(1)
                properties["labelPrecision"] = pbir_value(precision_for(field_name(item)))
            visual["objects"]["columnFormatting"].append({
                "properties": properties,
                "selector": {"metadata": item["queryRef"]},
            })
    visual["visualContainerObjects"] = pbir_objects(container)
    write_json(page_dir / "visuals" / name / "visual.json", payload)


def report_theme_source_table() -> dict:
    return {
        "columnHeaders": obj(
            bold=True, fontColor=Colour(NAVY), backColor=Colour("#E8EEF3"),
            fontFamily=FONT, fontSize=9, wordWrap=False,
        ),
        "values": obj(
            fontColorPrimary=Colour(TEXT), fontColorSecondary=Colour(TEXT),
            backColorPrimary=Colour("#FFFFFF"), backColorSecondary=Colour("#F6F8FA"),
            fontFamily=FONT, fontSize=9, wordWrap=False,
        ),
        "grid": obj(
            gridHorizontal=True, gridHorizontalColor=Colour("#E8ECF0"),
            gridVertical=False, rowPadding=1,
        ),
        "total": obj(
            totals=True, bold=True, fontColor=Colour(NAVY),
            backColor=Colour("#E8EEF3"), fontFamily=FONT, fontSize=9,
        ),
    }


def layout_page(visuals: list[tuple]) -> list[tuple]:
    """Arrange a header, a filter row, KPI cards and two rows of detail visuals."""
    left, right, gap = 16, 1264, 12
    width = right - left

    def row(items: list[tuple], y: int, h: int, fixed_width: int | None = None) -> list[tuple]:
        if not items:
            return []
        count = len(items)
        available = width - gap * (count - 1)
        result = []
        x = left
        for index, item in enumerate(items):
            w = fixed_width or (available // count + (1 if index < available % count else 0))
            visual_type, _, _, _, _, query_state = item
            result.append((visual_type, x, y, w, h, query_state))
            x += w + gap
        return result

    slicers = [v for v in visuals if v[0] == "slicer"]
    cards = [v for v in visuals if v[0] == "card"]
    middle = sorted([v for v in visuals if v[0] not in ["slicer", "card"] and v[2] < 400], key=lambda v: v[1])
    bottom = sorted([v for v in visuals if v[0] not in ["slicer", "card"] and v[2] >= 400], key=lambda v: v[1])

    return (
        [("textbox", 0, 0, 1280, 72, {})]
        + row(slicers, 84, 64, fixed_width=(width - 2 * gap) // 3)
        + row(cards, 160, 112)
        + row(middle, 284, 196)
        + row(bottom, 492, 212)
    )


def write_page(pages_dir: Path, display_name: str, visuals: list[tuple]) -> str:
    page_id = uuid.uuid4().hex[:20]
    page_dir = pages_dir / page_id
    write_json(
        page_dir / "page.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/1.0.0/schema.json",
            "name": page_id,
            "displayName": display_name,
            "displayOption": "FitToPage",
            "height": 720,
            "width": 1280,
            "objects": pbir_objects({
                "background": obj(color=Colour(PAGE_BG), transparency=0),
                "outspace": obj(color=Colour(PAGE_BG), transparency=0),
            }),
        },
    )
    for index, visual in enumerate(layout_page(visuals)):
        visual_type, x, y, w, h, query_state = visual
        write_visual(page_dir, visual_type, x, y, w, h, index, query_state, display_name)
    return page_id


def slicer(entity: str, prop: str) -> dict:
    return {"Values": {"projections": [projection(column_field(entity, prop), f"{entity}.{prop}", prop)]}}


def card(measure: str) -> dict:
    return {"Values": {"projections": [projection(measure_field("FactJob", measure), f"FactJob.{measure}", measure)]}}


def chart(category_entity: str, category_prop: str, measure: str, series: tuple[str, str] | None = None) -> dict:
    state = {
        "Category": {
            "projections": [
                projection(column_field(category_entity, category_prop), f"{category_entity}.{category_prop}", category_prop)
            ]
        },
        "Y": {"projections": [projection(measure_field("FactJob", measure), f"FactJob.{measure}", measure)]},
    }
    if series:
        entity, prop = series
        state["Series"] = {"projections": [projection(column_field(entity, prop), f"{entity}.{prop}", prop)]}
    return state


def table_values(fields: list[tuple[str, str, str]]) -> dict:
    projections = []
    for kind, entity, prop in fields:
        field = measure_field(entity, prop) if kind == "measure" else column_field(entity, prop)
        projections.append(projection(field, f"{entity}.{prop}", prop))
    return {"Values": {"projections": projections}}


def write_report() -> None:
    definition = RP / "definition"
    pages_dir = definition / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    overview = write_page(
        pages_dir,
        "Overview",
        [
            ("slicer", 16, 12, 168, 128, slicer("DimDate", "month_year")),
            ("slicer", 192, 12, 152, 128, slicer("DimRegion", "region")),
            ("slicer", 352, 12, 168, 128, slicer("DimCategory", "category")),
            ("card", 536, 12, 173, 128, card("Job Count")),
            ("card", 721, 12, 173, 128, card("Backlog")),
            ("card", 906, 12, 173, 128, card("SLA Met %")),
            ("card", 1091, 12, 173, 128, card("Avg Turnaround Hours")),
            ("lineChart", 16, 152, 760, 264, chart("DimDate", "month_year", "Jobs Opened")),
            ("clusteredBarChart", 792, 152, 472, 264, chart("DimRegion", "region", "SLA Met %")),
            ("clusteredColumnChart", 16, 428, 616, 276, chart("DimCategory", "category", "Job Count")),
            (
                "tableEx",
                648,
                428,
                616,
                276,
                table_values(
                    [
                        ("column", "DimRegion", "region"),
                        ("measure", "FactJob", "Job Count"),
                        ("measure", "FactJob", "Backlog"),
                        ("measure", "FactJob", "SLA Met %"),
                        ("measure", "FactJob", "Avg Turnaround Hours"),
                    ]
                ),
            ),
        ],
    )
    backlog = write_page(
        pages_dir,
        "Backlog",
        [
            ("slicer", 16, 12, 216, 128, slicer("DimRegion", "region")),
            ("slicer", 244, 12, 216, 128, slicer("DimPriority", "priority")),
            ("card", 476, 12, 188, 128, card("Backlog")),
            ("card", 676, 12, 188, 128, card("Avg Backlog Age Days")),
            ("card", 876, 12, 188, 128, card("Backlog Over 7 Days")),
            ("card", 1076, 12, 188, 128, card("Critical Open Jobs")),
            ("clusteredBarChart", 16, 152, 616, 264, chart("DimRegion", "region", "Backlog")),
            ("clusteredColumnChart", 648, 152, 616, 264, chart("DimStatus", "status", "Open Jobs")),
            (
                "tableEx",
                16,
                428,
                1248,
                276,
                table_values(
                    [
                        ("column", "DimRegion", "region"),
                        ("column", "DimCategory", "category"),
                        ("column", "DimPriority", "priority"),
                        ("measure", "FactJob", "Backlog"),
                        ("measure", "FactJob", "Avg Backlog Age Days"),
                    ]
                ),
            ),
        ],
    )
    sla = write_page(
        pages_dir,
        "SLA and turnaround",
        [
            ("slicer", 16, 12, 216, 128, slicer("DimDate", "month_year")),
            ("slicer", 244, 12, 216, 128, slicer("DimPriority", "priority")),
            ("card", 476, 12, 236, 128, card("SLA Met %")),
            ("card", 724, 12, 236, 128, card("SLA Missed Jobs")),
            ("card", 972, 12, 292, 128, card("Median Turnaround Hours")),
            ("lineChart", 16, 152, 760, 264, chart("DimDate", "month_year", "SLA Met %")),
            ("clusteredBarChart", 792, 152, 472, 264, chart("DimCategory", "category", "Avg Turnaround Hours")),
            (
                "tableEx",
                16,
                428,
                1248,
                276,
                table_values(
                    [
                        ("column", "DimPriority", "priority"),
                        ("column", "DimCategory", "category"),
                        ("measure", "FactJob", "Closed Jobs"),
                        ("measure", "FactJob", "SLA Met %"),
                        ("measure", "FactJob", "Avg Turnaround Hours"),
                    ]
                ),
            ),
        ],
    )

    write_json(
        pages_dir / "pages.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
            "pageOrder": [overview, backlog, sla],
            "activePageName": overview,
        },
    )
    write_json(
        definition / "version.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
            "version": "2.0.0",
        },
    )
    write_json(
        definition / "report.json",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/1.0.0/schema.json",
            "themeCollection": {
                "baseTheme": {
                    "name": "CY24SU10",
                    "reportVersionAtImport": "5.55",
                    "type": "SharedResources",
                },
                "customTheme": {
                    "name": THEME_FILE,
                    "reportVersionAtImport": "5.55",
                    "type": "RegisteredResources",
                },
            },
            "resourcePackages": [
                {
                    "name": "RegisteredResources",
                    "type": "RegisteredResources",
                    "items": [
                        {
                            "name": THEME_FILE,
                            "path": THEME_FILE,
                            "type": "CustomTheme",
                        }
                    ],
                }
            ],
            "layoutOptimization": "None",
            "settings": {
                "useStylableVisualContainerHeader": True,
                "defaultFilterActionIsDataFilter": True,
            },
        },
    )
    write_json(RP / "StaticResources" / "RegisteredResources" / THEME_FILE, report_theme())
    write_json(
        RP / "definition.pbir",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": f"../{MODEL_NAME}.SemanticModel"}},
        },
    )
    write_json(
        RP / ".platform",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
            "metadata": {"type": "Report", "displayName": MODEL_NAME},
            "config": {"version": "2.0", "logicalId": guid()},
        },
    )
    write_json(
        PBIP_ROOT / f"{MODEL_NAME}.pbip",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
            "version": "1.0",
            "artifacts": [{"report": {"path": f"{MODEL_NAME}.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )


def model_identifiers(relative: str, text: str) -> dict[str, str]:
    """Map each model object in a TMDL file to its identifier."""
    result = {}
    if relative.endswith("relationships.tmdl"):
        for block in text.strip().split("\n\n"):
            fields = dict(
                line.strip().split(": ", 1)
                for line in block.splitlines()[1:]
                if ": " in line
            )
            key = f"{fields.get('fromColumn')}->{fields.get('toColumn')}"
            result[key] = block.splitlines()[0].split(" ", 1)[1]
        return result

    scope = {}
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip("\t"))
        content = line.strip()
        match = re.match(r"(table|expression|column|measure) (.+)", content)
        if match and indent <= 1:
            name = match.group(2).split(" =", 1)[0]
            scope[indent] = f"{match.group(1)} {name}"
            scope = {level: value for level, value in scope.items() if level <= indent}
        elif content.startswith("lineageTag:"):
            key = "/".join(scope[level] for level in sorted(scope))
            result[key] = content.split(":", 1)[1].strip()
    return result


def preserve_identifiers(previous: dict[Path, bytes]) -> None:
    """Reuse identifiers from the previous project, matching objects by meaning."""
    mapping: dict[str, str] = {}

    def pair(new: str, old: str) -> None:
        if new != old:
            mapping[new] = old

    def load(path: Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    current = [path.relative_to(PBIP_ROOT) for path in PBIP_ROOT.rglob("*") if path.is_file()]
    for relative in current:
        if relative not in previous:
            continue
        if relative.suffix == ".tmdl":
            old = model_identifiers(relative.as_posix(), previous[relative].decode("utf-8"))
            new = model_identifiers(relative.as_posix(), (PBIP_ROOT / relative).read_text(encoding="utf-8"))
            for key in new.keys() & old.keys():
                pair(new[key], old[key])
        elif relative.name == ".platform":
            pair(
                load(PBIP_ROOT / relative)["config"]["logicalId"],
                json.loads(previous[relative])["config"]["logicalId"],
            )

    pages_relative = Path(f"{MODEL_NAME}.Report") / "definition" / "pages"
    old_pages = {}
    for relative, content in previous.items():
        if relative.parent.parent == pages_relative and relative.name == "page.json":
            page = json.loads(content)
            old_pages[page["displayName"]] = page["name"]

    moves = []
    pages_dir = PBIP_ROOT / pages_relative
    for page_file in sorted(pages_dir.glob("*/page.json")):
        page = load(page_file)
        old_page = old_pages.get(page["displayName"])
        if old_page is None:
            continue
        pair(page["name"], old_page)
        old_visuals = {}
        visual_root = pages_relative / old_page / "visuals"
        for relative, content in previous.items():
            if relative.parent.parent == visual_root and relative.name == "visual.json":
                visual = json.loads(content)
                old_visuals[visual_key(visual)] = visual["name"]
        for visual_file in sorted((page_file.parent / "visuals").glob("*/visual.json")):
            visual = load(visual_file)
            old_visual = old_visuals.get(visual_key(visual))
            if old_visual is not None:
                pair(visual["name"], old_visual)
                if visual_file.parent.name != old_visual:
                    moves.append((pages_relative / page["name"] / "visuals" / visual_file.parent.name, old_visual))
        if page["name"] != old_page:
            moves.append((pages_relative / page["name"], old_page))

    if not mapping:
        return
    pattern = re.compile("|".join(re.escape(key) for key in sorted(mapping, key=len, reverse=True)))
    for path in PBIP_ROOT.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            updated = pattern.sub(lambda match: mapping[match.group(0)], text)
            if updated != text:
                path.write_text(updated, encoding="utf-8")

    # Rename deepest directories first, through temporary names to avoid collisions.
    for depth in sorted({len(path.parts) for path, _ in moves}, reverse=True):
        staged = []
        for index, (relative, target) in enumerate(moves):
            if len(relative.parts) == depth:
                path = PBIP_ROOT / relative
                temporary = path.with_name(f".rename-{index}")
                path.rename(temporary)
                staged.append((temporary, target))
        for temporary, target in staged:
            temporary.rename(temporary.with_name(target))


def visual_key(visual: dict) -> str:
    body = visual["visual"]
    state = body.get("query", {}).get("queryState", {})
    fields = {
        role: [item.get("queryRef") for item in value.get("projections", [])]
        for role, value in state.items()
    }
    return json.dumps([body["visualType"], fields], sort_keys=True)


def main() -> None:
    previous = {}
    if PBIP_ROOT.exists():
        previous = {
            path.relative_to(PBIP_ROOT): path.read_bytes()
            for path in PBIP_ROOT.rglob("*")
            if path.is_file()
        }
        for path in sorted(PBIP_ROOT.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                path.rmdir()
    write_model()
    write_report()
    preserve_identifiers(previous)
    print(f"Wrote PBIP project under {PBIP_ROOT}")


if __name__ == "__main__":
    main()
