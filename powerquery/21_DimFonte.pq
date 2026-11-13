// Gerado a partir do modelo TMDL (powerbi/BacenFinancialIntelligence.SemanticModel/definition). Nao edite este arquivo; edite o modelo e rode: python -m tools.export_from_tmdl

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
