// =============================================================================
// Nome    : fnGetSerie
// Objetivo: obter uma serie do catalogo DimIndicador escolhendo a origem:
//           - pUsarFallbackCSV = true  -> somente snapshot (sem chamar a API);
//           - pUsarFallbackCSV = false -> API; se falhar, snapshot;
//           - API e snapshot falham    -> erro nomeando a serie.
//           Mesmas regras de validation/build_snapshot.py: inicio efetivo =
//           max(pDataInicio, SeriesStart); diaria = Periodicity "Daily".
// Entradas: indicadorID (DimIndicador[IndicadorID]); funcao
//           fnLerSeedIndicador (a consulta DimIndicador nao e referenciada,
//           para evitar Formula.Firewall); consulta qDataFimPadrao;
//           parametros pDataInicio, pDataFim, pUsarFallbackCSV;
//           funcoes fnGetSGS e fnGetSnapshot.
// Saidas  : tabela Data (date), Valor (number), IndicadorID (Int64),
//           Origem (text: "API" ou "Snapshot"), limitada a [inicio, fim].
// Criado no Power BI Desktop como: Funcao (consulta nula colada no Editor
//           avancado; desabilitar o carregamento)
// =============================================================================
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
