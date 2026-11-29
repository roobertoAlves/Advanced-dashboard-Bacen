# Biblioteca DAX

Catálogo das 50 medidas da tabela `_Measures` do modelo semântico. O TMDL em `powerbi/BacenFinancialIntelligence.SemanticModel/definition/tables/_Measures.tmdl` é a fonte da verdade; as cópias legíveis ficam em `dax/` e são geradas por `python -m tools.export_from_tmdl`.

## Convenções

- **Divisão**: sempre `DIVIDE`, nunca o operador `/`; divisão por zero resulta em BLANK.
- **Last Date**: a "data corrente" é a última data com observação no contexto de filtro (`MAX(FatoIndicadores[Data])`), nunca `TODAY()`. As únicas exceções, registradas, são Days Since Last Observation, Series With Issues e Last Refresh, que medem atualidade contra a data do sistema.
- **Grão mensal**: valores correntes, anteriores, médias móveis, acumulados e estatísticas operam sobre `[Monthly Value]` por mês (`DimCalendario[YearMonthKey]`). Séries diárias são agregadas ao mês conforme `AggregationType`.
- **ChangeType**: define a leitura de variações e acumulados. Rate e Level variam em pontos percentuais (Level não tem acumulado); Stock e Flow variam em percentual (Flow acumula por soma).
- **Janelas**: médias, acumulados e volatilidade são posicionais sobre meses contíguos; mês sem dado resulta em BLANK, sem preenchimento.
- **Sem funções de inteligência temporal**: as janelas usam `YearMonthKey`, `EDATE` e `EOMONTH`, porque `DimCalendario` não é marcada como tabela de datas.

## Casos de teste

Os valores esperados vêm do relatório do oráculo Python (`validation/reports/validation_report.md`, gerado localmente a partir do snapshot de 2026-11-12), copiados sem arredondamento adicional. Contexto: série 432 (meta Selic, Level) na data de referência `2024-12-31 (2024-12)`, sem filtro de período; para acumulados, série 433 (IPCA, Rate). "n/d" indica que o oráculo não define o valor (equivale a BLANK no DAX). "Verificação manual no Desktop" indica medida sem coluna correspondente no relatório.


## 00 Base

Medidas de ancoragem e agregação mensal; todas as demais dependem delas.

### Last Date

- **Finalidade**: Âncora temporal de todas as medidas de valor corrente.
- **Lógica**: `MAX(FatoIndicadores[Data])` no contexto de filtro de indicador e período.
- **Interpretação**: Data da última observação disponível no recorte; nunca depende da data do sistema.
- **Limitações**: Com vários indicadores no contexto devolve a maior data entre eles. Séries com datas futuras (meta Selic) podem devolver data posterior a hoje.
- **Formato**: `yyyy-MM-dd`
- **Caso de teste**: Verificação manual no Desktop

### First Date

- **Finalidade**: Início do período corrente, usado em comparações e narrativas.
- **Lógica**: `MIN(FatoIndicadores[Data])` no contexto atual.
- **Interpretação**: Primeira observação dentro do filtro de período.
- **Limitações**: Sem filtro de período devolve o início da série carregada (a partir de 2000-01-01).
- **Formato**: `yyyy-MM-dd`
- **Caso de teste**: Verificação manual no Desktop

### Current Value

- **Finalidade**: Valor mensal do indicador no mês de Last Date.
- **Lógica**: Aplica `[Monthly Value]` ao mês (`YearMonthKey`) de Last Date, removendo o filtro de calendário.
- **Interpretação**: Valor de referência para variações, médias e narrativas; o mês inteiro é usado mesmo que o filtro termine no meio dele.
- **Limitações**: Grão mensal: em séries diárias não é o valor do dia, e sim o resultado da agregação do mês conforme AggregationType.
- **Formato**: `#,0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: value = 12.2500.

### Previous Value

- **Finalidade**: Valor mensal do mês anterior ao de Last Date.
- **Lógica**: Mesma lógica de Current Value, com o mês de `EDATE(Last Date, -1)`.
- **Interpretação**: Base das variações mês a mês.
- **Limitações**: BLANK quando o mês anterior não tem observação; em séries diárias é o valor do mês anterior, não do dia útil anterior.
- **Formato**: `#,0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: previous_value = 11.2500.

### Record Count

- **Finalidade**: Contagem de observações no contexto.
- **Lógica**: `COUNTROWS(FatoIndicadores)`.
- **Interpretação**: Útil para conferir a densidade de dados de um recorte.
- **Limitações**: Conta linhas da fato, não meses; respeita o filtro de período.
- **Formato**: `#,0`
- **Caso de teste**: Verificação manual no Desktop

### Selected Change Type

- **Finalidade**: Expõe o ChangeType do indicador selecionado.
- **Lógica**: `SELECTEDVALUE(DimIndicador[ChangeType])`.
- **Interpretação**: Define se variações, acumulados e volatilidade usam pontos percentuais ou percentual.
- **Limitações**: BLANK quando há mais de um tipo no contexto.
- **Caso de teste**: Verificação manual no Desktop

### Selected Aggregation

- **Finalidade**: Expõe o AggregationType do indicador selecionado.
- **Lógica**: `SELECTEDVALUE(DimIndicador[AggregationType])`.
- **Interpretação**: Indica como observações viram valor mensal (Last, Average ou Sum).
- **Limitações**: BLANK quando há mais de um tipo no contexto. A semente atual usa Last em todas as 15 séries.
- **Caso de teste**: Verificação manual no Desktop

### Monthly Value

- **Finalidade**: Medida-base que agrega observações em valor mensal.
- **Lógica**: Com um único indicador, `SWITCH` sobre AggregationType: Last usa `LASTNONBLANKVALUE`, Average usa `AVERAGE`, Sum usa `SUM`.
- **Interpretação**: Todas as medidas mensais (variação, média móvel, acumulados) são construídas sobre ela.
- **Limitações**: Deve ser lida em contexto de mês; BLANK se não houver exatamente um indicador.
- **Formato**: `#,0.00`
- **Caso de teste**: Verificação manual no Desktop

### Is Complete Period

- **Finalidade**: Sinaliza se o mês de Last Date está fechado, evitando comparar mês parcial.
- **Lógica**: Mensal: TRUE quando há Current Value. Diária: TRUE quando não resta dia útil de `DimCalendario` após Last Date no mês.
- **Interpretação**: FALSE indica mês corrente em andamento.
- **Limitações**: Feriados fora da lista fixa do calendário (Carnaval, Corpus Christi, Sexta-feira Santa) podem fazer um mês fechado parecer incompleto.
- **Caso de teste**: Verificação manual no Desktop


## 10 Change

Variações entre meses e entre o início e o fim do período.

### Abs Change

- **Finalidade**: Variação absoluta mês a mês.
- **Lógica**: `Current Value - Previous Value`, quando ambos existem.
- **Interpretação**: Na unidade da série; pontos percentuais para Rate e Level.
- **Limitações**: BLANK se qualquer dos dois meses não tem valor.
- **Formato**: `#,0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: abs_change_1 = 1.0000.

### Pct Change

- **Finalidade**: Variação percentual sobre o mês anterior.
- **Lógica**: `DIVIDE(Current - Previous, Previous) * 100`.
- **Interpretação**: Já em %, sem formato percentual. Para Rate e Level prefira Abs Change.
- **Limitações**: Variação percentual de um percentual é pouco intuitiva (Level). BLANK com base zero.
- **Formato**: `0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: pct_change_1 = 8.8889.

### MoM Change

- **Finalidade**: Variação percentual mensal (month-over-month).
- **Lógica**: Mesma definição de Pct Change, no grão mensal.
- **Interpretação**: Compara o mês de Last Date com o anterior.
- **Limitações**: BLANK se faltar um dos meses ou se a base for zero.
- **Formato**: `0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: pct_change_1 = 8.8889.

### YoY Change

- **Finalidade**: Variação percentual em relação ao mesmo mês do ano anterior.
- **Lógica**: `DIVIDE(Current - Base, Base) * 100`, com a base obtida em `EDATE(Last Date, -12)`.
- **Interpretação**: Mede a mudança anual, eliminando sazonalidade mensal.
- **Limitações**: BLANK se faltar um dos meses ou se a base for zero.
- **Formato**: `0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: pct_change_12 = 4.2553.

### Period Start Value

- **Finalidade**: Valor mensal no mês de First Date.
- **Lógica**: `Monthly Value` do mês da primeira observação do recorte.
- **Interpretação**: Ponto de partida de Period Comparison e Narrative Change.
- **Limitações**: Depende do filtro de período; sem filtro é o primeiro mês da série.
- **Formato**: `#,0.00`
- **Caso de teste**: Verificação manual no Desktop

### Period Comparison

- **Finalidade**: Variação entre o início e o fim do período selecionado.
- **Lógica**: `SWITCH` por ChangeType: Rate e Level usam `End - Start` (p.p.); Stock e Flow usam variação percentual.
- **Interpretação**: Ler junto de Change Unit.
- **Limitações**: BLANK se faltar valor inicial ou final.
- **Formato**: `0.00`
- **Caso de teste**: Verificação manual no Desktop

### Change Unit

- **Finalidade**: Rótulo da unidade em que a variação deve ser lida.
- **Lógica**: `SWITCH` por ChangeType: p.p. para Rate e Level; % para Stock e Flow.
- **Interpretação**: Acompanha Period Comparison e as narrativas.
- **Limitações**: BLANK sem um único ChangeType no contexto.
- **Caso de teste**: Verificação manual no Desktop

### Real Interest Rate ex-post

- **Finalidade**: Juro real ex-post ilustrativo, usado na página Monetary Policy.
- **Lógica**: `Current Value` da meta Selic (432) menos `Current Value` do IPCA em 12 meses (13522), cada um lido no mês da sua própria última observação, com `REMOVEFILTERS(DimIndicador)`.
- **Interpretação**: Pontos percentuais; independe do indicador escolhido na página.
- **Limitações**: Diferença simples, não a razão `(1 + i) / (1 + pi) - 1`; a inflação é realizada, não esperada. BLANK se qualquer das séries não tem valor.
- **Formato**: `0.00`
- **Caso de teste**: Verificação manual no Desktop

### Index Base 100

- **Finalidade**: Reescala o valor mensal para 100 no primeiro mês do período, para comparar séries de unidades diferentes no mesmo eixo.
- **Lógica**: `DIVIDE(Monthly Value, Period Start Value) * 100`, com `Period Start Value` calculado sob `ALLSELECTED(DimCalendario)` para que o ponto de partida seja o início do período, e não o mês da linha.
- **Interpretação**: 100 é o início do período selecionado; 120 significa alta de 20 por cento sobre o início.
- **Limitações**: Indicado para Stock e Flow; não use em taxas. BLANK se o valor inicial é zero ou ausente.
- **Formato**: `#,0.0`
- **Caso de teste**: Verificação manual no Desktop


## 20 Moving Averages

Médias móveis mensais ancoradas em Last Date.

### MA 3M

- **Finalidade**: Média móvel de 3 meses.
- **Lógica**: Média dos 3 últimos valores mensais terminando no mês de Last Date, ignorando o filtro de período.
- **Interpretação**: Suaviza ruído de curto prazo.
- **Limitações**: BLANK se algum dos 3 meses não tem valor (sem preenchimento).
- **Formato**: `#,0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: ma_3 = 11.4167.

### MA 6M

- **Finalidade**: Média móvel de 6 meses.
- **Lógica**: Mesma lógica de MA 3M com janela de 6 meses.
- **Interpretação**: Tendência de médio prazo.
- **Limitações**: BLANK se algum dos 6 meses não tem valor.
- **Formato**: `#,0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: ma_6 = 11.0000.

### MA 12M

- **Finalidade**: Média móvel de 12 meses.
- **Lógica**: Mesma lógica de MA 3M com janela de 12 meses.
- **Interpretação**: Referência de tendência anual; base de Narrative Trend.
- **Limitações**: BLANK se algum dos 12 meses não tem valor.
- **Formato**: `#,0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: ma_12 = 10.9583.


## 30 Cumulative

Acumulados no ano, em 12 meses e no período, conforme o ChangeType.

### YTD Value

- **Finalidade**: Acumulado no ano até o mês de Last Date.
- **Lógica**: Rate: composição `PRODUCTX(1 + v/100) - 1`; Flow: soma; Stock: variação percentual contra dezembro anterior.
- **Interpretação**: Resultado em % (Rate e Stock) ou na unidade da série (Flow).
- **Limitações**: BLANK para Level e se faltar qualquer mês desde janeiro.
- **Formato**: `0.00`
- **Caso de teste**: 432 (Level), 2024-12-31: ytd = n/d (BLANK). 433 (IPCA, Rate), 2024-12-31: ytd = 4.8313.

### 12M Cumulative

- **Finalidade**: Acumulado em 12 meses terminando no mês de Last Date.
- **Lógica**: Rate: composição; Flow: soma; Stock: `YoY Change`. Exige os 12 meses.
- **Interpretação**: Para IPCA mensal, reproduz o IPCA em 12 meses.
- **Limitações**: BLANK para Level (já anualizado ou acumulado) e com mês faltante.
- **Formato**: `0.00`
- **Caso de teste**: 432 (Level), 2024-12-31: cumulative_12m = n/d (BLANK). 433 (IPCA, Rate), 2024-12-31: cumulative_12m = 4.8313.

### Period Cumulative

- **Finalidade**: Acumulado ao longo dos meses do período selecionado.
- **Lógica**: Rate: composição; Flow: soma; Stock: variação percentual do primeiro ao último mês.
- **Interpretação**: Resume o efeito total no recorte.
- **Limitações**: BLANK para Level; meses sem dado são ignorados, então conferir Missing Periods.
- **Formato**: `0.00`
- **Caso de teste**: Verificação manual no Desktop


## 40 Statistics

Estatísticas descritivas, outliers e volatilidade.

### Historical Max

- **Finalidade**: Maior valor mensal do início do período até Last Date.
- **Lógica**: `MAXX` sobre os meses do histórico (`ALLSELECTED` em `DimCalendario`).
- **Interpretação**: Máximo histórico dentro do recorte.
- **Limitações**: Depende do início do filtro de período; sem filtro cobre toda a série carregada.
- **Formato**: `#,0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: hist_max = 26.5000.

### Historical Min

- **Finalidade**: Menor valor mensal do início do período até Last Date.
- **Lógica**: `MINX` sobre os meses do histórico.
- **Interpretação**: Mínimo histórico dentro do recorte.
- **Limitações**: Mesma dependência de período de Historical Max.
- **Formato**: `#,0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: hist_min = 2.0000.

### Historical Mean

- **Finalidade**: Média dos valores mensais do histórico.
- **Lógica**: `AVERAGEX` sobre os meses do histórico.
- **Interpretação**: Base de Coefficient of Variation e Z-Score.
- **Limitações**: Sensível a tendência; não há coluna correspondente no relatório do oráculo.
- **Formato**: `#,0.00`
- **Caso de teste**: Verificação manual no Desktop

### Std Dev

- **Finalidade**: Desvio padrão amostral do histórico mensal.
- **Lógica**: `STDEVX.S` sobre os meses do histórico.
- **Interpretação**: Dispersão em torno da média.
- **Limitações**: BLANK com menos de dois meses.
- **Formato**: `#,0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: std_dev = 4.9704.

### Coefficient of Variation

- **Finalidade**: Dispersão relativa ao nível da série.
- **Lógica**: `Std Dev / Historical Mean * 100`, via `DIVIDE`.
- **Interpretação**: Permite comparar dispersão entre séries de escalas distintas.
- **Limitações**: Sem sentido com média próxima de zero ou com troca de sinal.
- **Formato**: `0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: coef_variation = 40.4621.

### Z-Score

- **Finalidade**: Distância do valor corrente à média histórica em desvios padrão.
- **Lógica**: `(Current Value - Historical Mean) / Std Dev`, via `DIVIDE`.
- **Interpretação**: Valores altos em módulo indicam valor atípico frente ao histórico.
- **Limitações**: Sensível a tendência: séries com tendência forte geram z-scores altos sem outlier real. BLANK com desvio nulo.
- **Formato**: `0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: zscore = -0.0069.

### Is Outlier

- **Finalidade**: Sinaliza valor atípico pelo critério |z| > 3.
- **Lógica**: TRUE quando o módulo de Z-Score excede 3.
- **Interpretação**: Corresponde a `is_outlier_z` do oráculo; o critério IQR (`is_outlier_iqr`) não tem medida DAX.
- **Limitações**: FALSE quando o z-score não pode ser calculado; BLANK sem valor corrente.
- **Caso de teste**: 432, 2024-12-31: is_outlier_z = False (is_outlier_iqr = False, sem medida equivalente).

### Volatility 12M

- **Finalidade**: Volatilidade móvel de 12 meses.
- **Lógica**: Desvio padrão amostral das 12 variações mensais até Last Date: p.p. (Rate, Level) ou % (Stock, Flow).
- **Interpretação**: Mede a instabilidade recente da série.
- **Limitações**: BLANK sem os 13 meses consecutivos.
- **Formato**: `0.00`
- **Caso de teste**: 432 (Selic meta), 2024-12-31: volatility_12m = 0.4106.

### Avg Volatility 12M

- **Finalidade**: Média de Volatility 12M sobre os meses do contexto.
- **Lógica**: `AVERAGEX(VALUES(DimCalendario[YearMonthKey]), [Volatility 12M])`.
- **Interpretação**: Base de Instability Rank e Narrative Volatility.
- **Limitações**: Cada mês exige 13 meses de histórico; meses iniciais ficam de fora.
- **Formato**: `0.00`
- **Caso de teste**: Verificação manual no Desktop

### Instability Rank

- **Finalidade**: Ranking dos anos do período por volatilidade média.
- **Lógica**: `RANKX(ALLSELECTED(DimCalendario[Year]), [Avg Volatility 12M], , DESC, Skip)`.
- **Interpretação**: 1 é o ano mais instável.
- **Limitações**: Usar com `DimCalendario[Year]` no eixo; BLANK sem volatilidade no ano.
- **Formato**: `0`
- **Caso de teste**: Verificação manual no Desktop


## 50 Correlation

Correlação entre o indicador em contexto e o de DimIndicadorComparacao.

### Comparison Value

- **Finalidade**: Valor mensal do indicador escolhido em DimIndicadorComparacao.
- **Lógica**: `CALCULATE([Monthly Value], REMOVEFILTERS(DimIndicador), TREATAS(...))`.
- **Interpretação**: Segunda série em gráficos de comparação.
- **Limitações**: BLANK a menos que exatamente um indicador de comparação esteja selecionado.
- **Formato**: `#,0.00`
- **Caso de teste**: Verificação manual no Desktop

### Pearson Correlation

- **Finalidade**: Correlação de Pearson entre o indicador em contexto e o de comparação.
- **Lógica**: Calcula o coeficiente sobre os meses em que ambas as séries têm valor, com `SUMX` e `DIVIDE`.
- **Interpretação**: De -1 a 1; mede associação linear mensal.
- **Limitações**: Correlação não implica causalidade; séries em nível podem gerar correlação espúria. BLANK com menos de 3 pares ou sem variância. Defasagens só no oráculo.
- **Formato**: `0.0000`
- **Caso de teste**: Par 432 x 13522, lag 0: r = 0.5783 (n = 322).

### Correlation Pairs

- **Finalidade**: Quantidade de meses com valor nas duas séries.
- **Lógica**: Conta os pares mensais não vazios usados em Pearson Correlation.
- **Interpretação**: Tamanho da amostra da correlação.
- **Limitações**: Depende do filtro de período.
- **Formato**: `#,0`
- **Caso de teste**: Par 432 x 13522, lag 0: n = 322 (relatório do oráculo, sem filtro de período).

### Correlation Warning

- **Finalidade**: Aviso de amostra pequena.
- **Lógica**: Texto "Fewer than 24 overlapping months" quando há um par selecionado e menos de 24 pares.
- **Interpretação**: Alerta para cautela na leitura do coeficiente.
- **Limitações**: BLANK quando a amostra é suficiente ou não há par selecionado.
- **Caso de teste**: Verificação manual no Desktop


## 60 Ranking

Classificação entre indicadores.

### Rank by Pct Change

- **Finalidade**: Posição do indicador por YoY Change.
- **Lógica**: `RANKX(ALLSELECTED(DimIndicador), [YoY Change], , DESC, Skip)`.
- **Interpretação**: 1 é a maior variação anual entre os indicadores selecionados.
- **Limitações**: Mistura séries de natureza diferente; comparar apenas indicadores da mesma categoria.
- **Formato**: `0`
- **Caso de teste**: Verificação manual no Desktop

### Rank by Volatility

- **Finalidade**: Posição do indicador por Volatility 12M.
- **Lógica**: `RANKX(ALLSELECTED(DimIndicador), [Volatility 12M], , DESC, Skip)`.
- **Interpretação**: 1 é o indicador mais volátil.
- **Limitações**: Volatilidade em p.p. (Rate, Level) e em % (Stock, Flow); comparar apenas o mesmo ChangeType.
- **Formato**: `0`
- **Caso de teste**: Verificação manual no Desktop


## 70 Narrative

Frases geradas a partir de outras medidas.

### Narrative Change

- **Finalidade**: Frase sobre a variação entre o primeiro e o último mês do período.
- **Lógica**: Combina Name, Period Comparison, Change Unit, Period Start Value e Current Value; verbo por sinal da variação arredondada.
- **Interpretação**: Exemplo de formato: "Selic target rose 2.50 p.p. between Jan 2024 and Dec 2024 (10.50 to 13.00)".
- **Limitações**: Texto em inglês, como o restante do modelo. BLANK sem um único indicador com dados.
- **Caso de teste**: Verificação manual no Desktop

### Narrative Trend

- **Finalidade**: Frase que compara o valor corrente com a média de 12 meses.
- **Lógica**: Posição (acima, abaixo ou em linha) e distância, em p.p. (Rate, Level) ou % (Stock, Flow).
- **Interpretação**: Sinaliza se o valor está acima ou abaixo da tendência anual.
- **Limitações**: BLANK sem MA 12M.
- **Caso de teste**: Verificação manual no Desktop

### Narrative Volatility

- **Finalidade**: Frase que compara Volatility 12M com a média do período.
- **Lógica**: Compara com `Avg Volatility 12M` sob `ALLSELECTED(DimCalendario)`.
- **Interpretação**: Indica se a volatilidade atual está acima, abaixo ou igual à média.
- **Limitações**: BLANK se qualquer das volatilidades não existe.
- **Caso de teste**: Verificação manual no Desktop


## 80 Purchasing Power

Poder de compra a partir do IPCA.

### Real Value of 100 BRL

- **Finalidade**: Poder de compra de R$ 100 ao longo do período, ilustrativo.
- **Lógica**: `100 / PRODUCTX(1 + IPCA mensal/100)` sobre os meses do período.
- **Interpretação**: Valor em moeda do início do período.
- **Limitações**: Apenas para o IPCA mensal (SGS 433); BLANK para outros indicadores. Medida ilustrativa.
- **Formato**: `0.00`
- **Caso de teste**: Verificação manual no Desktop


## 90 Data Quality

Medidas de controle da carga e da atualidade dos dados.

### Rows Loaded

- **Finalidade**: Quantidade de observações carregadas por indicador.
- **Lógica**: `COUNTROWS(FatoIndicadores)` ignorando o filtro de calendário.
- **Interpretação**: Confere a carga do último refresh.
- **Limitações**: BLANK indica nenhuma linha carregada.
- **Formato**: `#,0`
- **Caso de teste**: Verificação manual no Desktop

### Missing Periods

- **Finalidade**: Número de meses sem observação entre a primeira e a última de um indicador mensal.
- **Lógica**: Meses do intervalo menos meses com dado, ignorando o filtro de período.
- **Interpretação**: Zero indica série contínua.
- **Limitações**: BLANK para séries diárias (lacunas de dias úteis ficam em `validation/quality.py`) e com vários indicadores.
- **Formato**: `#,0`
- **Caso de teste**: Verificação manual no Desktop

### Days Since Last Observation

- **Finalidade**: Defasagem entre a última observação e hoje.
- **Lógica**: `INT(TODAY() - última data)`, ignorando o filtro de período.
- **Interpretação**: Quanto maior, mais desatualizada a série.
- **Limitações**: Usa `TODAY()` por definição (exceção registrada). Negativo para séries com datas futuras, como a meta Selic.
- **Formato**: `#,0`
- **Caso de teste**: Verificação manual no Desktop

### Source Used

- **Finalidade**: Origem dos dados no último refresh.
- **Lógica**: `CONCATENATEX` sobre `LogIngestao[Origem]`.
- **Interpretação**: API, Snapshot ou ambos.
- **Limitações**: Mais de um valor indica que parte das séries veio do snapshot.
- **Caso de teste**: Verificação manual no Desktop

### Series With Issues

- **Finalidade**: Contagem de indicadores com carga ausente ou dados defasados.
- **Lógica**: Conta indicadores sem linhas, mensais com último mês mais de 2 meses atrás ou diários com mais de 7 dias de atraso.
- **Interpretação**: Reproduz a regra de defasagem de `validation/quality.py`.
- **Limitações**: Usa `TODAY()` por definição (exceção registrada).
- **Formato**: `#,0`
- **Caso de teste**: Verificação manual no Desktop

### Last Refresh

- **Finalidade**: Data e hora do último refresh.
- **Lógica**: `MAX(LogIngestao[DataHoraRefresh])`.
- **Interpretação**: Confere a atualização do modelo.
- **Limitações**: Hora local da máquina que executou o refresh.
- **Formato**: `yyyy-MM-dd HH:mm`
- **Caso de teste**: Verificação manual no Desktop
