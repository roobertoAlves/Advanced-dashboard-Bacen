// =============================================================================
// Nome    : stg_<Nome>  (modelo; ex.: stg_SelicMeta)
// Objetivo: OPCIONAL. Consulta de staging para depurar uma unica serie
//           (ver linhas, origem API/Snapshot e erros) sem atualizar o fato
//           inteiro. FatoIndicadores nao depende destas consultas.
// Entradas: funcao fnGetSerie; IndicadorID da serie desejada (consultar
//           DimIndicador no modelo; fnGetSerie le a semente por conta
//           propria). Substitua o IndicadorID abaixo; nao use o codigo SGS.
// Saidas  : Data, Valor, IndicadorID, Origem.
// Criado no Power BI Desktop como: Consulta (carregamento desabilitado)
// =============================================================================
let
    Serie = fnGetSerie(1)
in
    Serie
