// =============================================================================
// Nome    : DimIndicador
// Objetivo: catalogo de indicadores no modelo (unica fonte dos codigos SGS).
//           A leitura e a tipagem ficam em fnLerSeedIndicador, a mesma funcao
//           usada por fnGetSerie e FatoIndicadores.
// Entradas: funcao fnLerSeedIndicador (parametro pCaminhoSeed).
// Saidas  : IndicadorID, CodigoSGS, FonteID (Int64); SeriesStart, VerifiedOn
//           (date); Name, NomePT, Category, Unit, Periodicity, AggregationType,
//           ChangeType, Description (text).
// Criado no Power BI Desktop como: Consulta (carregamento habilitado)
// =============================================================================
let
    Dim = fnLerSeedIndicador()
in
    Dim
