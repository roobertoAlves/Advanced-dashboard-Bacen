// =============================================================================
// Nome    : FatoIndicadores
// Objetivo: tabela fato longa com todas as series do catalogo DimIndicador.
// Entradas: funcoes fnLerSeedIndicador e fnGetSerie. A consulta DimIndicador
//           nao e referenciada aqui para evitar Formula.Firewall (ver
//           13_fnLerSeedIndicador.pq e README).
// Saidas  : Data (date), Valor (number), IndicadorID (Int64), Origem (text).
//           Uma serie com API e snapshot indisponiveis interrompe a
//           atualizacao com erro nomeando a serie.
// Criado no Power BI Desktop como: Consulta (carregamento habilitado)
// =============================================================================
let
    Dim = Table.Buffer(fnLerSeedIndicador()),
    Series = List.Transform(Dim[IndicadorID], each fnGetSerie(_)),
    // A tabela vazia tipada garante as colunas mesmo com catalogo vazio.
    Vazia = #table(type table [Data = date, Valor = number, IndicadorID = Int64.Type, Origem = text], {}),
    Combinada = Table.Combine({Vazia} & Series),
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
