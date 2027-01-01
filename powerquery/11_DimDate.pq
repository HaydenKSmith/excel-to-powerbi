// Date dimension covering every opened and closed date, padded to full months.
// Mark this table as a date table on the date column after load.
let
    Opened = List.RemoveNulls(JobsCombined[opened_date]),
    Closed = List.RemoveNulls(JobsCombined[closed_date]),
    AllDates = List.Combine({Opened, Closed}),
    MinDate = Date.StartOfMonth(List.Min(AllDates)),
    MaxDate = Date.EndOfMonth(List.Max(AllDates)),
    DayCount = Duration.Days(MaxDate - MinDate) + 1,
    DateList = List.Dates(MinDate, DayCount, #duration(1, 0, 0, 0)),
    ToTable = Table.FromList(DateList, Splitter.SplitByNothing(), {"date"}),
    Typed = Table.TransformColumnTypes(ToTable, {{"date", type date}}),
    DateKey = Table.AddColumn(Typed, "date_key", each Date.Year([date]) * 10000 + Date.Month([date]) * 100 + Date.Day([date]), Int64.Type),
    Year = Table.AddColumn(DateKey, "year", each Date.Year([date]), Int64.Type),
    QuarterNumber = Table.AddColumn(Year, "quarter_number", each Date.QuarterOfYear([date]), Int64.Type),
    Quarter = Table.AddColumn(QuarterNumber, "quarter", each "Q" & Text.From([quarter_number]), type text),
    MonthNumber = Table.AddColumn(Quarter, "month_number", each Date.Month([date]), Int64.Type),
    MonthName = Table.AddColumn(MonthNumber, "month_name", each Date.ToText([date], [Format = "MMM", Culture = "en-US"]), type text),
    MonthYear = Table.AddColumn(MonthName, "month_year", each Date.ToText([date], [Format = "MMM yyyy", Culture = "en-US"]), type text),
    MonthYearSort = Table.AddColumn(MonthYear, "month_year_sort", each [year] * 100 + [month_number], Int64.Type),
    DayNumber = Table.AddColumn(MonthYearSort, "day_of_week_number", each Date.DayOfWeek([date], Day.Monday) + 1, Int64.Type),
    DayName = Table.AddColumn(DayNumber, "day_of_week", each Date.ToText([date], [Format = "ddd", Culture = "en-US"]), type text),
    Reordered = Table.ReorderColumns(
        DayName,
        {
            "date_key",
            "date",
            "year",
            "quarter_number",
            "quarter",
            "month_number",
            "month_name",
            "month_year",
            "month_year_sort",
            "day_of_week_number",
            "day_of_week"
        }
    )
in
    Reordered
