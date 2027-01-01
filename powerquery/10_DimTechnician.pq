// Technician dimension built from the cleaned job list.
let
    Source = Table.Distinct(Table.SelectColumns(JobsCombined, {"technician"})),
    Sorted = Table.Sort(Source, {{"technician", Order.Ascending}}),
    WithKey = Table.AddIndexColumn(Sorted, "technician_key", 1, 1, Int64.Type),
    Reordered = Table.ReorderColumns(WithKey, {"technician_key", "technician"})
in
    Reordered
