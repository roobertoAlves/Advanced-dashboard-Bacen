// =============================================================================
// Nome    : FatoIndicadores
// Objetivo: tabela fato longa com todas as series do catalogo DimIndicador.
// Entradas: consulta DimIndicador; funcao fnGetSerie.
// Saidas  : Data (date), Valor (number), IndicadorID (Int64), Origem (text).
//           Uma serie com API e snapshot indisponiveis interrompe a
//           atualizacao com erro nomeando a serie.
// Criado no Power BI Desktop como: Consulta (carregamento habilitado)
// =============================================================================
let
    Series = List.Transform(DimIndicador[IndicadorID], each fnGetSerie(_)),
    Combinada = Table.Combine(Series),
    Tipada = Table.TransformColumnTypes(
        Combinada,
        {
            {"Data", type date},
            {"Valor", type number},
            {"IndicadorID", Int64.Type},
            {"Origem", type text}
        }
    )
in
    Tipada
