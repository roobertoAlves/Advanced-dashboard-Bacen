// =============================================================================
// Nome    : LogIngestao
// Objetivo: registro da ultima atualizacao: por serie, a origem usada (API ou
//           Snapshot), quantas linhas vieram e a ultima data disponivel.
// Entradas: consulta FatoIndicadores.
// Saidas  : IndicadorID (Int64), Origem (text), Linhas (Int64),
//           UltimaData (date), DataHoraRefresh (datetime).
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
    ComRefresh = Table.AddColumn(Agrupada, "DataHoraRefresh", each DateTime.LocalNow(), type datetime)
in
    ComRefresh
