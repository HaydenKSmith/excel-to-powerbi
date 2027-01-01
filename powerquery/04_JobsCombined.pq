// Loads every job sheet from the messy workbook and appends the cleaned rows.
// Lookups and Notes are ignored because fnCleanJobSheet returns null for them.
let
    Source = Excel.Workbook(File.Contents(WorkbookPath), null, true),
    SheetsOnly = Table.SelectRows(Source, each [Kind] = "Sheet"),
    Cleaned = Table.AddColumn(SheetsOnly, "Jobs", each fnCleanJobSheet([Data])),
    JobSheets = Table.SelectRows(Cleaned, each [Jobs] <> null),
    WithSheetName = Table.AddColumn(JobSheets, "NamedJobs", each Table.AddColumn([Jobs], "source_sheet", ( ) => [Name])),
    Combined = Table.Combine(WithSheetName[NamedJobs]),

    MapRegion = (value as any) as text =>
        let
            Key = if value = null then "" else Text.From(value),
            Head = Text.Trim(Text.Split(Key, "-"){0}),
            Mapped =
                if List.Contains({"north", "n", "nrth", "north region"}, Key) or List.Contains({"north", "n", "nrth"}, Head) then "North"
                else if List.Contains({"south", "s"}, Key) then "South"
                else if List.Contains({"east", "e"}, Key) then "East"
                else if List.Contains({"west", "w"}, Key) then "West"
                else if List.Contains({"central", "centr", "c"}, Key) then "Central"
                else "Unknown"
        in
            Mapped,

    MapCategory = (value as any) as text =>
        let
            Key = if value = null then "" else Text.From(value),
            Head = Text.Trim(Text.Split(Text.Replace(Key, " - ", "-"), "-"){0}),
            Mapped =
                if List.Contains({"repair", "repairs", "fix", "breakdown"}, Head) then "Repair"
                else if List.Contains({"installation", "install", "new install"}, Key) or Head = "install" then "Installation"
                else if List.Contains({"inspection", "inspect", "survey"}, Head) then "Inspection"
                else if List.Contains({"maintenance", "pm", "preventive maintenance", "planned maintenance"}, Key) then "Maintenance"
                else if List.Contains({"call out", "call-out", "callout", "emergency"}, Key) then "Call-out"
                else "Unknown"
        in
            Mapped,

    MapPriority = (value as any) as text =>
        let
            Key = if value = null then "" else Text.From(value),
            Mapped =
                if List.Contains({"critical", "p1", "1", "urgent"}, Key) then "Critical"
                else if List.Contains({"high", "p2", "2"}, Key) then "High"
                else if List.Contains({"medium", "med", "p3", "3", "normal"}, Key) then "Medium"
                else if List.Contains({"low", "p4", "4"}, Key) then "Low"
                else "Unknown"
        in
            Mapped,

    MapStatus = (value as any) as text =>
        let
            Key = if value = null then "" else Text.From(value),
            Mapped =
                if List.Contains({"open", "new", "logged"}, Key) then "Open"
                else if List.Contains({"in progress", "in-progress", "wip", "working"}, Key) then "In Progress"
                else if List.Contains({"on hold", "hold", "waiting"}, Key) then "On Hold"
                else if List.Contains({"closed", "done", "complete", "completed", "resolved"}, Key) then "Closed"
                else if List.Contains({"cancelled", "canceled", "void"}, Key) then "Cancelled"
                else "Unknown"
        in
            Mapped,

    TitleCaseName = (value as any) as text =>
        let
            TextValue = if value = null then "" else Text.Trim(Text.From(value)),
            Result =
                if TextValue = "" then
                    "Unassigned"
                else
                    Text.Combine(
                        List.Transform(
                            Text.Split(TextValue, " "),
                            each Text.Upper(Text.Start(_, 1)) & Text.Lower(Text.Range(_, 1))
                        ),
                        " "
                    )
        in
            Result,

    Standardised = Table.TransformColumns(
        Combined,
        {
            {"region", MapRegion, type text},
            {"category", MapCategory, type text},
            {"priority", MapPriority, type text},
            {"status", MapStatus, type text},
            {"technician", TitleCaseName, type text}
        }
    ),
    ParsedDates = Table.AddColumn(Standardised, "opened_date", each fnParseDate([opened]), type date),
    ParsedClosed = Table.AddColumn(ParsedDates, "closed_date", each fnParseDate([closed]), type date),
    Dated = Table.SelectRows(ParsedClosed, each [opened_date] <> null),

    DefaultSla = (priority as text) as number =>
        if priority = "Critical" then 8
        else if priority = "High" then 24
        else if priority = "Medium" then 72
        else if priority = "Low" then 120
        else 72,

    WithSla = Table.AddColumn(
        Dated,
        "sla_hours_clean",
        each
            let
                Parsed = try Number.From([sla_hours]) otherwise null
            in
                if Parsed <> null and Parsed > 0 then Number.Round(Parsed, 0) else DefaultSla([priority]),
        Int64.Type
    ),
    WithFlags = Table.AddColumn(WithSla, "is_open", each List.Contains({"Open", "In Progress", "On Hold"}, [status]), type logical),
    WithClosed = Table.AddColumn(WithFlags, "is_closed", each [status] = "Closed", type logical),
    WithCancelled = Table.AddColumn(WithClosed, "is_cancelled", each [status] = "Cancelled", type logical),
    WithTurnaround = Table.AddColumn(
        WithCancelled,
        "turnaround_hours",
        each
            if [is_closed] <> true or [closed_date] = null or [closed_date] < [opened_date] then
                null
            else if [closed_date] = [opened_date] then
                4
            else
                Duration.Days([closed_date] - [opened_date]) * 24,
        type number
    ),
    WithSlaMet = Table.AddColumn(
        WithTurnaround,
        "sla_met",
        each if [turnaround_hours] = null then null else [turnaround_hours] <= [sla_hours_clean],
        type logical
    ),
    Deduped = Table.Distinct(Table.ReverseRows(WithSlaMet), {"job_id"}),
    // ReverseRows + Distinct keeps the last occurrence, matching the pandas pipeline.
    Restored = Table.ReverseRows(Deduped),
    Snapshot = List.Max(List.Combine({Restored[opened_date], List.RemoveNulls(Restored[closed_date])})),
    WithAge = Table.AddColumn(
        Restored,
        "age_days",
        each if [is_open] then Duration.Days(Snapshot - [opened_date]) else null,
        Int64.Type
    ),
    RemovedRaw = Table.RemoveColumns(WithAge, {"opened", "closed", "sla_hours"}),
    RenamedSla = Table.RenameColumns(RemovedRaw, {{"sla_hours_clean", "sla_hours"}})
in
    RenamedSla
