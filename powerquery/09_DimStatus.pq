// Status dimension. sort_order follows the job lifecycle.
let
    Source = Table.Distinct(Table.SelectColumns(JobsCombined, {"status"})),
    WithSort = Table.AddColumn(
        Source,
        "sort_order",
        each
            if [status] = "Open" then 1
            else if [status] = "In Progress" then 2
            else if [status] = "On Hold" then 3
            else if [status] = "Closed" then 4
            else if [status] = "Cancelled" then 5
            else 99,
        Int64.Type
    ),
    Sorted = Table.Sort(WithSort, {{"sort_order", Order.Ascending}}),
    WithKey = Table.AddIndexColumn(Sorted, "status_key", 1, 1, Int64.Type),
    Reordered = Table.ReorderColumns(WithKey, {"status_key", "status", "sort_order"})
in
    Reordered
