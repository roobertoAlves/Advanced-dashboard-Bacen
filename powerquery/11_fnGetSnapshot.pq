// Gerado a partir do modelo TMDL (powerbi/BacenFinancialIntelligence.SemanticModel/definition). Nao edite este arquivo; edite o modelo e rode: python -m tools.export_from_tmdl

(codigo as number) as table =>
let
    Caminho = pCaminhoSnapshot & "\sgs_" & Text.From(codigo) & ".csv",
    Fonte = Csv.Document(
        File.Contents(Caminho),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Cabecalho = Table.PromoteHeaders(Fonte, [PromoteAllScalars = true]),
    Colunas = Table.SelectColumns(Cabecalho, {"Data", "Valor"}),
    Convertida = Table.TransformColumns(
        Colunas,
        {
            {"Data", each Date.FromText(_, [Format = "yyyy-MM-dd", Culture = "en-US"]), type date},
            {"Valor", each Number.FromText(_, "en-US"), type number}
        }
    ),
    ComOrigem = Table.AddColumn(Convertida, "Origem", each "Snapshot", type text),

    // Buffer forca a leitura aqui, para que um arquivo ausente ou invalido
    // gere erro dentro do "try" de fnGetSerie.
    Resultado = Table.Buffer(ComOrigem)
in
    Resultado
