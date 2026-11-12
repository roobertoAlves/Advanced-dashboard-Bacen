// =============================================================================
// Nome    : fnGetSnapshot
// Objetivo: ler o snapshot offline de uma serie (CSV gerado por
//           validation/build_snapshot.py), usado como fallback da API.
// Entradas: codigo (codigo SGS); parametro pCaminhoSnapshot (pasta com
//           sgs_<codigo>.csv, cabecalho Data,Valor, data ISO yyyy-MM-dd,
//           ponto decimal, UTF-8).
// Saidas  : tabela Data (date), Valor (number), Origem (text = "Snapshot").
//           Arquivo ausente gera erro de File.Contents (tratado em fnGetSerie).
// Criado no Power BI Desktop como: Funcao (consulta nula colada no Editor
//           avancado; desabilitar o carregamento)
// =============================================================================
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
