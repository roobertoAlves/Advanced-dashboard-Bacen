// =============================================================================
// Arquivo : 00_parameters.pq
// Objetivo: parametros da camada de ingestao (API SGS do Banco Central e
//           fallback em CSV). Cada bloco abaixo e uma consulta separada no
//           Power BI Desktop, com o nome indicado na linha "// ---- nome ----".
// Entradas: nenhuma (valores literais editaveis em Gerenciar Parametros).
// Saidas  : pBaseUrl, pDataInicio, pDataFim, pUsarFallbackCSV,
//           pCaminhoSnapshot, pCaminhoSeed e a consulta auxiliar qDataFimPadrao.
// Criado no Power BI Desktop como: Parametro (exceto qDataFimPadrao: Consulta)
// Como colar: Pagina Inicial > Transformar dados > Nova fonte > Consulta nula >
//             Editor avancado; colar somente a expressao do bloco e renomear a
//             consulta com o nome do bloco.
// =============================================================================

// ---- pBaseUrl ----
// URL base da API SGS. Deve terminar com "/": o trecho dinamico
// ("bcdata.sgs.<codigo>/dados") e passado via RelativePath em fnGetSGS para
// que a atualizacao agendada no servico reconheca a fonte como estatica.
"https://api.bcb.gov.br/dados/serie/" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// ---- pDataInicio ----
// Data inicial da carga. Por serie, o inicio efetivo e
// max(pDataInicio, SeriesStart da DimIndicador).
#date(2000, 1, 1) meta [IsParameterQuery=true, Type="Date", IsParameterQueryRequired=true]

// ---- pDataFim ----
// Data final da carga. Deve ser a data atual. Um parametro nao aceita
// expressao (Date.From(DateTime.LocalNow()) nao e um literal valido), por isso
// o parametro e distribuido VAZIO (null, nao obrigatorio):
//   - vazio: fnGetSerie usa qDataFimPadrao (hoje, a cada atualizacao);
//   - data fixa: reproduz um corte (ex.: o fim do snapshot).
// Linhas com Data > fim sao descartadas (a API pode devolver datas posteriores
// e o mes corrente parcial).
null meta [IsParameterQuery=true, Type="Date", IsParameterQueryRequired=false]

// ---- pUsarFallbackCSV ----
// true: le somente os CSVs do snapshot (modo offline, sem chamar a API).
// false: tenta a API e cai para o snapshot quando a API falha.
false meta [IsParameterQuery=true, Type="Logical", IsParameterQueryRequired=true]

// ---- pCaminhoSnapshot ----
// Pasta com os arquivos sgs_<CodigoSGS>.csv gerados por
// validation/build_snapshot.py. Sem barra invertida no final.
"C:\Users\Usuario\Documents\GitHub\Advanced-dashboard-Bacen\data\snapshot" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// ---- pCaminhoSeed ----
// Pasta com dim_indicador.csv e dim_fonte.csv (powerquery\seed do repositorio).
// Sem barra invertida no final.
"C:\Users\Usuario\Documents\GitHub\Advanced-dashboard-Bacen\powerquery\seed" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// ---- qDataFimPadrao ----
// Consulta auxiliar (nao e parametro): data de hoje na maquina que atualiza.
// Usada por fnGetSerie quando pDataFim esta vazio. Desabilitar o carregamento.
Date.From(DateTime.LocalNow())
