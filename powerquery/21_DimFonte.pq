// =============================================================================
// Nome    : DimFonte
// Objetivo: instituicoes de origem dos indicadores (relaciona com
//           DimIndicador[FonteID]).
// Entradas: parametro pCaminhoSeed; arquivo dim_fonte.csv (UTF-8, virgula).
// Saidas  : FonteID (Int64); Institution, System, URL, License (text).
// Criado no Power BI Desktop como: Consulta (carregamento habilitado)
// =============================================================================
let
    Fonte = Csv.Document(
        File.Contents(pCaminhoSeed & "\dim_fonte.csv"),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Cabecalho = Table.PromoteHeaders(Fonte, [PromoteAllScalars = true]),
    Tipada = Table.TransformColumnTypes(
        Cabecalho,
        {
            {"FonteID", Int64.Type},
            {"Institution", type text},
            {"System", type text},
            {"URL", type text},
            {"License", type text}
        },
        "en-US"
    )
in
    Tipada
