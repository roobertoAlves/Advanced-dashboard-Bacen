// Gerado a partir do modelo TMDL (powerbi/BacenFinancialIntelligence.SemanticModel/definition). Nao edite este arquivo; edite o modelo e rode: python -m tools.export_from_tmdl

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
