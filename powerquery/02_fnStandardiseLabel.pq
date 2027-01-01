// Shared text clean-up used before alias lookups.
(value as any) as text =>
let
    Raw = if value = null then "" else Text.From(value),
    Trimmed = Text.Trim(Raw),
    Collapsed = Text.Combine(List.Select(Text.Split(Trimmed, " "), each _ <> ""), " "),
    Lowered = Text.Lower(Collapsed),
    NoDots = Text.Replace(Lowered, ".", " "),
    NoUnderscore = Text.Replace(NoDots, "_", " "),
    Clean = Text.Combine(List.Select(Text.Split(NoUnderscore, " "), each _ <> ""), " ")
in
    Clean
