// =============================================================================
// Nome    : LogIngestao
// Objetivo: registro da ultima atualizacao: para cada indicador do catalogo,
//           a origem usada (API ou Snapshot), quantas linhas vieram e a ultima
//           data disponivel. Indicadores sem linhas no fato (ex.: so respostas
//           404 da API) aparecem com Linhas = 0 e Origem = "Nenhuma".
// Entradas: consultas DimIndicador e FatoIndicadores. Referencia a CONSULTA
//           DimIndicador (nao fnLerSeedIndicador): ler o arquivo aqui, numa
//           consulta que tambem referencia FatoIndicadores, dispararia
//           Formula.Firewall; referenciar duas consultas e permitido.
// Saidas  : IndicadorID (Int64), Name (text), Origem (text), Linhas (Int64),
//           UltimaData (date, nula quando Linhas = 0), DataHoraRefresh (datetime).
// Criado no Power BI Desktop como: Consulta (carregamento habilitado)
// =============================================================================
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
