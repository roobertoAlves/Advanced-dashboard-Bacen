// =============================================================================
// Nome    : DimIndicador
// Objetivo: catalogo de indicadores (unica fonte dos codigos SGS no modelo).
// Entradas: parametro pCaminhoSeed; arquivo dim_indicador.csv (UTF-8, virgula,
//           datas ISO yyyy-MM-dd).
// Saidas  : IndicadorID, CodigoSGS, FonteID (Int64); SeriesStart, VerifiedOn
//           (date); Name, NomePT, Category, Unit, Periodicity, AggregationType,
//           ChangeType, Description (text).
// Criado no Power BI Desktop como: Consulta (carregamento habilitado)
// =============================================================================
let
    Fonte = Csv.Document(
        File.Contents(pCaminhoSeed & "\dim_indicador.csv"),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Cabecalho = Table.PromoteHeaders(Fonte, [PromoteAllScalars = true]),
    Tipada = Table.TransformColumnTypes(
        Cabecalho,
        {
            {"IndicadorID", Int64.Type},
            {"CodigoSGS", Int64.Type},
            {"Name", type text},
            {"NomePT", type text},
            {"Category", type text},
            {"Unit", type text},
            {"Periodicity", type text},
            {"AggregationType", type text},
            {"ChangeType", type text},
            {"Description", type text},
            {"FonteID", Int64.Type}
        },
        "en-US"
    ),
    Datas = Table.TransformColumns(
        Tipada,
        {
            {"SeriesStart", each Date.FromText(_, [Format = "yyyy-MM-dd", Culture = "en-US"]), type date},
            {"VerifiedOn", each Date.FromText(_, [Format = "yyyy-MM-dd", Culture = "en-US"]), type date}
        }
    )
in
    Datas
