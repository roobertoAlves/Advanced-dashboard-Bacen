// Gerado a partir do modelo TMDL (powerbi/BacenFinancialIntelligence.SemanticModel/definition). Nao edite este arquivo; edite o modelo e rode: python -m tools.export_from_tmdl

() as table =>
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
