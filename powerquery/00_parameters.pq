// Gerado a partir do modelo TMDL (powerbi/BacenFinancialIntelligence.SemanticModel/definition). Nao edite este arquivo; edite o modelo e rode: python -m tools.export_from_tmdl

// ---- pBaseUrl ----
"https://api.bcb.gov.br/dados/serie/" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// ---- pDataInicio ----
#date(2000, 1, 1) meta [IsParameterQuery=true, Type="Date", IsParameterQueryRequired=true]

// ---- pDataFim ----
null meta [IsParameterQuery=true, Type="Date", IsParameterQueryRequired=false]

// ---- pUsarFallbackCSV ----
false meta [IsParameterQuery=true, Type="Logical", IsParameterQueryRequired=true]

// ---- pCaminhoSnapshot ----
"C:\Users\Usuario\Documents\GitHub\Advanced-dashboard-Bacen\data\snapshot" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// ---- pCaminhoSeed ----
"C:\Users\Usuario\Documents\GitHub\Advanced-dashboard-Bacen\powerquery\seed" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// ---- qDataFimPadrao ----
Date.From(DateTime.LocalNow())
