// Gerado a partir do modelo TMDL (powerbi/BacenFinancialIntelligence.SemanticModel/definition). Nao edite este arquivo; edite o modelo e rode: python -m tools.export_from_tmdl

let
    Agrupada = Table.Group(
        FatoIndicadores,
        {"IndicadorID", "Origem"},
        {
            {"Linhas", Table.RowCount, Int64.Type},
            {"UltimaData", each List.Max([Data]), type date}
        }
    ),
    Indicadores = Table.SelectColumns(DimIndicador, {"IndicadorID", "Name"}),
    Juntada = Table.NestedJoin(
        Indicadores, {"IndicadorID"},
        Agrupada, {"IndicadorID"},
        "Fato", JoinKind.LeftOuter
    ),
    Expandida = Table.ExpandTableColumn(Juntada, "Fato", {"Origem", "Linhas", "UltimaData"}),
    SemNulos = Table.TransformColumns(
        Expandida,
        {
            {"Origem", each if _ = null then "Nenhuma" else _, type text},
            {"Linhas", each if _ = null then 0 else _, Int64.Type}
        }
    ),
    Tipada = Table.TransformColumnTypes(
        SemNulos,
        {{"IndicadorID", Int64.Type}, {"Name", type text}, {"UltimaData", type date}}
    ),
    Ordenada = Table.Sort(Tipada, {{"IndicadorID", Order.Ascending}, {"Origem", Order.Ascending}}),
    ComRefresh = Table.AddColumn(Ordenada, "DataHoraRefresh", each DateTime.LocalNow(), type datetime)
in
    ComRefresh
