# Dicionário de dados

Todas as colunas das 7 tabelas do modelo semântico, inclusive as ocultas (marcadas em "Tipo"). Descrições e tipos vêm do TMDL em `powerbi/BacenFinancialIntelligence.SemanticModel/definition/tables/`; unidades dos valores vêm da semente `powerquery/seed/dim_indicador.csv` (ver `docs/fontes-de-dados.md`). Colunas de tabelas calculadas não declaram `dataType` no TMDL; o tipo indicado é o inferido da expressão DAX.

Origens: **API SGS** (`https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados`), **snapshot** (CSV em `data/snapshot`, fallback offline), **semente** (CSV em `powerquery/seed`), **calculada DAX**.

A unidade de `FatoIndicadores[Valor]` varia por série e está em `DimIndicador[Unit]`: % a.a., %, Var. % mensal, R$ (milhões), R$ (mil), R$/US$ ou US$ (milhões).

| Tabela | Coluna | Tipo | Unidade | Descrição | Origem | Chave |
|---|---|---|---|---|---|---|
| DimIndicador | IndicadorID | inteiro | - | Chave substituta do indicador, usada por todas as relações e medidas. | semente (`dim_indicador.csv`) | PK |
| DimIndicador | CodigoSGS | inteiro | - | Código da série no SGS do Banco Central. | semente (`dim_indicador.csv`) | - |
| DimIndicador | Name | texto | - | Nome do indicador em inglês, exibido no relatório. | semente (`dim_indicador.csv`) | - |
| DimIndicador | NomePT | texto | - | Nome oficial da série em português, conforme a fonte. | semente (`dim_indicador.csv`) | - |
| DimIndicador | Category | texto | - | Grupo temático (por exemplo Monetary, Inflation, Exchange). | semente (`dim_indicador.csv`) | - |
| DimIndicador | Unit | texto | - | Unidade de medida dos valores publicados (ex.: % a.a., Var. % mensal, R$ (mil)). | semente (`dim_indicador.csv`) | - |
| DimIndicador | Periodicity | texto | - | Periodicidade da série: Daily ou Monthly. | semente (`dim_indicador.csv`) | - |
| DimIndicador | AggregationType | texto | - | Agregação para período mais grosso: Last, Average ou Sum. | semente (`dim_indicador.csv`) | - |
| DimIndicador | ChangeType | texto | - | Natureza do valor (Level, Rate, Flow ou Stock); define variações e acumulados. | semente (`dim_indicador.csv`) | - |
| DimIndicador | SeriesStart | data | - | Primeira data com dado na série de origem (início oficial no SGS). | semente (`dim_indicador.csv`) | - |
| DimIndicador | Description | texto | - | Descrição curta do que a série mede, do catálogo da fonte. | semente (`dim_indicador.csv`) | - |
| DimIndicador | FonteID | inteiro (oculta) | - | Chave da instituição de origem; relaciona com DimFonte. | semente (`dim_indicador.csv`) | FK |
| DimIndicador | VerifiedOn | data | - | Data da última verificação do código e dos metadados contra a API. | semente (`dim_indicador.csv`) | - |
| DimFonte | FonteID | inteiro | - | Chave substituta da instituição de origem. | semente (`dim_fonte.csv`) | PK |
| DimFonte | Institution | texto | - | Instituição que publica os dados. | semente (`dim_fonte.csv`) | - |
| DimFonte | System | texto | - | Sistema ou canal de distribuição dos dados. | semente (`dim_fonte.csv`) | - |
| DimFonte | URL | texto | - | Endereço da fonte de dados. | semente (`dim_fonte.csv`) | - |
| DimFonte | License | texto | - | Licença de publicação dos dados. | semente (`dim_fonte.csv`) | - |
| FatoIndicadores | Data | data | - | Data de observação do valor. | API SGS ou snapshot (`data/snapshot`) | FK (DimCalendario[Date]) |
| FatoIndicadores | Valor | decimal | conforme DimIndicador[Unit] | Valor observado do indicador. | API SGS ou snapshot (`data/snapshot`) | - |
| FatoIndicadores | IndicadorID | inteiro (oculta) | - | Chave do indicador; relaciona com DimIndicador. | adicionada na consulta M (`fnGetSerie`) | FK |
| FatoIndicadores | Origem | texto | - | Origem da linha: API ou Snapshot (fallback offline). | adicionada na consulta M | - |
| LogIngestao | IndicadorID | inteiro (oculta) | - | Chave do indicador; relaciona com DimIndicador. | consulta M sobre DimIndicador | FK |
| LogIngestao | Name | texto | - | Nome do indicador em inglês. | consulta M sobre DimIndicador | - |
| LogIngestao | Origem | texto | - | Origem no último refresh: API, Snapshot ou Nenhuma (sem linhas). | consulta M sobre FatoIndicadores | - |
| LogIngestao | Linhas | inteiro | linhas | Número de linhas carregadas para o indicador. | consulta M sobre FatoIndicadores | - |
| LogIngestao | UltimaData | data | - | Data da última observação carregada; vazia sem linhas. | consulta M sobre FatoIndicadores | - |
| LogIngestao | DataHoraRefresh | data e hora | - | Data e hora locais do refresh que gerou o log. | consulta M (`DateTime.LocalNow()`) | - |
| DimCalendario | Date | data (inferido do DAX) | - | Data do calendário, um dia por linha de 2000-01-01 ao fim do último ano com dados. | calculada DAX | PK (relaciona com FatoIndicadores[Data]) |
| DimCalendario | Year | inteiro (inferido do DAX) | - | Ano civil. | calculada DAX | - |
| DimCalendario | Quarter | texto (inferido do DAX) | - | Rótulo do trimestre (Q1 a Q4); ordenado por QuarterNumber. | calculada DAX | - |
| DimCalendario | QuarterNumber | inteiro (inferido do DAX) | - | Número do trimestre (1 a 4), usado para ordenar Quarter. | calculada DAX | - |
| DimCalendario | Month | inteiro (inferido do DAX) | - | Número do mês (1 a 12). | calculada DAX | - |
| DimCalendario | MonthName | texto (inferido do DAX) | - | Nome do mês por extenso, em inglês; ordenado por Month. | calculada DAX | - |
| DimCalendario | MonthShort | texto (inferido do DAX) | - | Nome abreviado do mês, em inglês; ordenado por Month. | calculada DAX | - |
| DimCalendario | Semester | inteiro (inferido do DAX) | - | Semestre do ano (1 ou 2). | calculada DAX | - |
| DimCalendario | YearMonth | texto (inferido do DAX) | - | Ano e mês como texto (yyyy-MM); ordenado por YearMonthKey. | calculada DAX | - |
| DimCalendario | MonthStart | data (inferido do DAX) | - | Primeiro dia do mês; eixo de data contínuo dos gráficos mensais. | calculada DAX | - |
| DimCalendario | YearMonthKey | inteiro (inferido do DAX) | - | Ano e mês como inteiro (yyyymm), usado para ordenar YearMonth e como chave de janelas mensais. | calculada DAX | - |
| DimCalendario | Weekday | inteiro (inferido do DAX) | - | Dia da semana, 1 = segunda a 7 = domingo. | calculada DAX | - |
| DimCalendario | IsBusinessDay | lógico (inferido do DAX) | - | Verdadeiro de segunda a sexta, exceto feriados nacionais de data fixa (feriados móveis não são excluídos). | calculada DAX | - |
| DimCalendario | Government | texto (inferido do DAX) | - | Governo federal vigente na data, por faixa de datas, apenas descritivo. | calculada DAX | - |
| DimIndicadorComparacao | IndicadorID | inteiro (inferido do DAX) | - | Chave do indicador de comparação; aplicada à fato com `TREATAS`. | calculada DAX (`SELECTCOLUMNS` de DimIndicador) | - (tabela desconectada) |
| DimIndicadorComparacao | Name | texto (inferido do DAX) | - | Nome em inglês do indicador de comparação. | calculada DAX (`SELECTCOLUMNS` de DimIndicador) | - |
| DimIndicadorComparacao | Category | texto (inferido do DAX) | - | Grupo temático do indicador de comparação. | calculada DAX (`SELECTCOLUMNS` de DimIndicador) | - |
| Metric Selector | Metric Selector | texto | - | Nome da métrica oferecida no segmentador do explorador de métricas (parâmetro de campos). | calculada DAX (`NAMEOF` de medidas de `_Measures`) | - (tabela desconectada) |
| Metric Selector | Metric Selector Fields | texto (oculta) | - | Referência à medida escolhida, no formato `'_Measures'[Medida]`; é o que o parâmetro de campos projeta no visual. | calculada DAX (`NAMEOF`) | - |
| Metric Selector | Metric Selector Order | inteiro (oculta) | - | Ordem de exibição das métricas no segmentador. | calculada DAX | - |
| _Measures | Dummy | - (oculta) | - | Coluna de apoio da tabela calculada que hospeda as medidas; sem uso analítico. | calculada DAX | - |
