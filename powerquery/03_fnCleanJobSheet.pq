// Cleans one worksheet extracted by Excel.Workbook.
// Returns null when the sheet is not a job list (Lookups, Notes, and so on).
//
// Steps:
// 1. Find the header row beneath the title banner.
// 2. Promote headers and rename them through the alias map.
// 3. Drop blank rows, totals footers, and rows with no job id.
(sheet as table) as nullable table =>
let
    ScanLimit = List.Min({12, Table.RowCount(sheet)}),
    Indexed = Table.AddIndexColumn(sheet, "RowIndex", 0, 1, Int64.Type),

    HeaderField = (cell as any) as nullable text =>
        let
            Key = fnStandardiseLabel(cell),
            Field =
                if List.Contains({"job id", "jobid", "ticket id", "ticket", "id"}, Key) then "job_id"
                else if List.Contains({"opened", "date opened", "opened date", "open date", "created", "created date", "logged"}, Key) then "opened"
                else if List.Contains({"closed", "date closed", "closed date", "close date", "completed", "completed date"}, Key) then "closed"
                else if List.Contains({"region", "area", "territory"}, Key) then "region"
                else if List.Contains({"category", "job type", "type", "work type", "job category"}, Key) then "category"
                else if List.Contains({"priority", "prio", "severity"}, Key) then "priority"
                else if List.Contains({"status", "job status", "state"}, Key) then "status"
                else if List.Contains({"technician", "assigned to", "assignee", "engineer", "tech"}, Key) then "technician"
                else if List.Contains({"sla hours", "sla", "sla hrs", "target hours", "sla target"}, Key) then "sla_hours"
                else if List.Contains({"notes", "comments", "comment", "remarks"}, Key) then "notes"
                else null
        in
            Field,

    RowLooksLikeHeader = (rowIndex as number) as logical =>
        let
            Row = Table.ToRecords(sheet){rowIndex},
            Fields = List.RemoveNulls(List.Transform(Record.FieldValues(Row), each HeaderField(_)))
        in
            List.Contains(Fields, "job_id") and List.Contains(Fields, "opened"),

    HeaderIndexes = List.Select(List.Numbers(0, ScanLimit), each RowLooksLikeHeader(_)),
    Result =
        if List.IsEmpty(HeaderIndexes) then
            null
        else
            let
                HeaderIndex = HeaderIndexes{0},
                Skipped = Table.Skip(sheet, HeaderIndex),
                Promoted = Table.PromoteHeaders(Skipped, [PromoteAllScalars = true]),
                RenamePairs = List.RemoveNulls(
                    List.Transform(
                        Table.ColumnNames(Promoted),
                        each
                            let
                                Field = HeaderField(_)
                            in
                                if Field = null then null else {_, Field}
                    )
                ),
                // Keep the first match when two source columns map to the same field.
                UniquePairs = List.Distinct(RenamePairs, each _{1}),
                Renamed = Table.RenameColumns(Promoted, UniquePairs, MissingField.Ignore),
                Canonical = {"job_id", "opened", "closed", "region", "category", "priority", "status", "technician", "sla_hours", "notes"},
                WithMissing = List.Accumulate(
                    Canonical,
                    Renamed,
                    (state, field) =>
                        if List.Contains(Table.ColumnNames(state), field) then
                            state
                        else
                            Table.AddColumn(state, field, each null)
                ),
                Selected = Table.SelectColumns(WithMissing, Canonical),
                TextClean = Table.TransformColumns(
                    Selected,
                    {
                        {"job_id", each if _ = null then null else Text.Upper(Text.Replace(Text.Trim(Text.From(_)), " ", "")), type text},
                        {"region", each fnStandardiseLabel(_), type text},
                        {"category", each fnStandardiseLabel(_), type text},
                        {"priority", each fnStandardiseLabel(_), type text},
                        {"status", each fnStandardiseLabel(_), type text},
                        {"technician", each if _ = null then null else Text.Trim(Text.From(_)), type text},
                        {"notes", each if _ = null then null else Text.Trim(Text.From(_)), type text}
                    }
                ),
                NoBlank = Table.SelectRows(
                    TextClean,
                    each
                        [job_id] <> null
                        and [job_id] <> ""
                        and [job_id] <> "TOTAL"
                        and [job_id] <> "TOTALS"
                        and [job_id] <> "GRAND TOTAL"
                )
            in
                NoBlank
in
    Result
