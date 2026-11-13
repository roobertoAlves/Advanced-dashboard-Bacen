// Gerado a partir do modelo TMDL (powerbi/BacenFinancialIntelligence.SemanticModel/definition). Nao edite este arquivo; edite o modelo e rode: python -m tools.export_from_tmdl

(indicadorID as number) as table =>
let
    Linha = Table.SelectRows(fnLerSeedIndicador(), each [IndicadorID] = indicadorID){0},
    Codigo = Linha[CodigoSGS],
    Diaria = Linha[Periodicity] = "Daily",
    DataInicio = List.Max({pDataInicio, Linha[SeriesStart]}),
    // pDataFim vazio (null; "" por seguranca) -> data de hoje.
    DataFim = if pDataFim = null or pDataFim = "" then qDataFimPadrao else pDataFim,

    // "try" e avaliacao preguicosa: a API so e chamada quando necessaria e o
    // snapshot so e lido quando a API falha (ou no modo fallback).
    DaApi = try fnGetSGS(Codigo, DataInicio, DataFim, Diaria),
    DoSnapshot = try fnGetSnapshot(Codigo),

    Serie =
        if pUsarFallbackCSV then
            if DoSnapshot[HasError] then
                error Error.Record(
                    "SGSSnapshotAusente",
                    "Serie " & Text.From(Codigo) & ": snapshot ausente (pUsarFallbackCSV = true)",
                    [ErroSnapshot = DoSnapshot[Error][Message]]
                )
            else
                DoSnapshot[Value]
        else if not DaApi[HasError] then
            DaApi[Value]
        else if not DoSnapshot[HasError] then
            DoSnapshot[Value]
        else
            error Error.Record(
                "SGSIndisponivel",
                "Serie " & Text.From(Codigo) & ": API indisponivel e snapshot ausente",
                [ErroApi = DaApi[Error][Message], ErroSnapshot = DoSnapshot[Error][Message]]
            ),

    NoPeriodo = Table.SelectRows(Serie, each [Data] >= DataInicio and [Data] <= DataFim),
    ComIndicador = Table.AddColumn(NoPeriodo, "IndicadorID", each indicadorID, Int64.Type),
    Resultado = Table.SelectColumns(ComIndicador, {"Data", "Valor", "IndicadorID", "Origem"})
in
    Resultado
