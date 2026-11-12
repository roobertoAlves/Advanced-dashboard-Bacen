// =============================================================================
// Nome    : fnLerSeedIndicador
// Objetivo: ler e tipar o catalogo de indicadores (dim_indicador.csv). E a
//           definicao unica usada pela consulta DimIndicador e pelas funcoes
//           de ingestao. fnGetSerie e FatoIndicadores chamam esta funcao em vez
//           de referenciar a consulta DimIndicador: funcoes sao incorporadas
//           na consulta que as chama, enquanto uma referencia a outra consulta
//           cria uma particao separada e dispara o erro Formula.Firewall
//           ("faz referencia a outras consultas ou etapas e nao pode acessar
//           diretamente uma fonte de dados").
// Entradas: parametro pCaminhoSeed; arquivo dim_indicador.csv (UTF-8, virgula,
//           datas ISO yyyy-MM-dd).
// Saidas  : IndicadorID, CodigoSGS, FonteID (Int64); SeriesStart, VerifiedOn
//           (date); Name, NomePT, Category, Unit, Periodicity, AggregationType,
//           ChangeType, Description (text).
// Criado no Power BI Desktop como: Funcao (consulta nula colada no Editor
//           avancado; desabilitar o carregamento)
// =============================================================================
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
