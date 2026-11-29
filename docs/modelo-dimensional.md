# Modelo dimensional

Descrição do modelo semântico `BacenFinancialIntelligence` (TMDL em `powerbi/BacenFinancialIntelligence.SemanticModel/definition/`). O TMDL é a fonte da verdade; este documento o descreve. Colunas e tipos completos estão em `docs/dicionario-de-dados.md` e as medidas em `docs/biblioteca-dax.md`.

## Visão geral e justificativa

O modelo é um esquema estrela com uma fato longa e três dimensões ligadas a ela, mais uma dimensão de fonte em snowflake de um nível, uma tabela de log e uma dimensão desconectada.

| Tabela | Papel | Origem |
|---|---|---|
| FatoIndicadores | Fato longa: uma linha por indicador e data de observação | Power Query (API SGS com fallback para snapshot) |
| DimIndicador | Catálogo dos 15 indicadores | Semente `dim_indicador.csv` |
| DimFonte | Instituições e sistemas de origem | Semente `dim_fonte.csv` |
| DimCalendario | Calendário diário | Tabela calculada DAX |
| DimIndicadorComparacao | Cópia desconectada de DimIndicador para comparações | Tabela calculada DAX |
| LogIngestao | Origem, contagem e última data por indicador no último refresh | Power Query |
| Metric Selector | Parâmetro de campos que escolhe a métrica do explorador de métricas | Tabela calculada DAX |
| _Measures | Hospeda as 50 medidas | Tabela calculada DAX |

**Fato longa.** Todos os indicadores compartilham uma única tabela (`Data`, `IndicadorID`, `Valor`, `Origem`). Um único conjunto de medidas serve a todas as séries, e ranking, comparação e seleção de indicador ocorrem sem duplicar lógica. O custo é que comparar dois indicadores exige uma dimensão desconectada.

**Snowflake de um nível (DimFonte).** A fonte é atributo do indicador, não da observação; por isso DimFonte se liga a DimIndicador (`FonteID`) e não à fato.

**DimIndicadorComparacao desconectada.** Permite escolher um segundo indicador sem filtrar o primeiro. As medidas de comparação aplicam a seleção à fato com `TREATAS`.

**Calendário calculado, não marcado como tabela de datas.** `DimCalendario` é gerada em DAX de 2000-01-01 ao fim do último ano com dados. O modelo mantém `__PBI_TimeIntelligenceEnabled = 0` (data/hora automática desligada) e o TMDL não declara `dataCategory` nem marca a tabela como tabela de datas. As medidas não usam funções de inteligência temporal: as janelas mensais são feitas com `YearMonthKey`, `EDATE` e `EOMONTH`.

## Diagrama

```mermaid
erDiagram
    DimCalendario ||--o{ FatoIndicadores : "Date -> Data"
    DimIndicador ||--o{ FatoIndicadores : "IndicadorID"
    DimIndicador ||--o{ LogIngestao : "IndicadorID"
    DimFonte ||--o{ DimIndicador : "FonteID"
    DimIndicadorComparacao {
        int IndicadorID
        string Name
        string Category
    }
    DimCalendario {
        date Date PK
        int YearMonthKey
        date MonthStart
    }
    FatoIndicadores {
        date Data FK
        int IndicadorID FK
        double Valor
        string Origem
    }
    DimIndicador {
        int IndicadorID PK
        int FonteID FK
        string ChangeType
        string AggregationType
    }
    DimFonte {
        int FonteID PK
        string Institution
    }
    LogIngestao {
        int IndicadorID FK
        string Origem
        int Linhas
    }
```

DimIndicadorComparacao aparece sem relação porque é desconectada. `Metric Selector` (parâmetro de campos) também é desconectada e não consta do diagrama.

## Tabelas

### DimIndicador

Catálogo de indicadores, uma linha por série SGS. Chave: `IndicadorID`.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| IndicadorID | inteiro | Chave substituta | semente |
| CodigoSGS | inteiro | Código da série no SGS | semente |
| Name | texto | Nome em inglês | semente |
| NomePT | texto | Nome oficial em português | semente |
| Category | texto | Grupo temático | semente |
| Unit | texto | Unidade dos valores | semente |
| Periodicity | texto | Daily ou Monthly | semente |
| AggregationType | texto | Last, Average ou Sum | semente |
| ChangeType | texto | Level, Rate, Flow ou Stock | semente |
| SeriesStart | data | Início da série na fonte | semente |
| Description | texto | O que a série mede | semente |
| FonteID | inteiro (oculta) | Chave de DimFonte | semente |
| VerifiedOn | data | Última verificação contra a API | semente |

### DimFonte

Instituições e sistemas de origem. Chave: `FonteID`. Colunas: `FonteID` (inteiro), `Institution`, `System`, `URL`, `License` (texto), todas da semente `dim_fonte.csv`.

### FatoIndicadores

Fato longa; granularidade de uma linha por indicador e data.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| Data | data | Data da observação | API SGS ou snapshot |
| Valor | decimal | Valor, na unidade de `DimIndicador[Unit]` | API SGS ou snapshot |
| IndicadorID | inteiro (oculta) | Chave de DimIndicador | `fnGetSerie` |
| Origem | texto | API ou Snapshot | `fnGetSGS` / `fnGetSnapshot` |

### DimCalendario

Calendário diário, calculado em DAX com `CALENDAR` e `ADDCOLUMNS`.

| Coluna | Tipo (inferido) | Descrição |
|---|---|---|
| Date | data | Dia do calendário |
| Year | inteiro | Ano |
| Quarter / QuarterNumber | texto / inteiro | Rótulo Q1 a Q4 e número para ordenação |
| Month | inteiro | Mês de 1 a 12 |
| MonthName / MonthShort | texto | Nome completo e abreviado em inglês, ordenados por Month |
| Semester | inteiro | 1 ou 2 |
| YearMonth / YearMonthKey | texto / inteiro | `yyyy-MM` e `yyyymm`, chave das janelas mensais |
| Weekday | inteiro | 1 (segunda) a 7 (domingo) |
| IsBusinessDay | lógico | Dia útil, excluindo feriados nacionais fixos |
| Government | texto | Governo federal vigente, por faixa de datas |

### DimIndicadorComparacao

Cópia desconectada (`SELECTCOLUMNS` de DimIndicador) com `IndicadorID`, `Name` e `Category`.

### Metric Selector

Parâmetro de campos desconectado com as métricas `Current Value`, `YoY Change`, `MA 12M`, `12M Cumulative` e `Z-Score`. Colunas: `Metric Selector` (nome exibido), `Metric Selector Fields` (oculta, referência à medida) e `Metric Selector Order` (oculta, ordenação). O segmentador desta tabela troca a medida plotada no explorador de métricas da página Statistical Intelligence.

### LogIngestao

Resultado do último refresh por indicador: `IndicadorID` (oculta), `Name`, `Origem` (API, Snapshot ou Nenhuma), `Linhas`, `UltimaData` e `DataHoraRefresh`.

### _Measures

Tabela calculada que hospeda as medidas, com a coluna oculta `Dummy`.

## Relações

Todas são muitos-para-um (1:N, lado "1" na dimensão), com filtro unidirecional (da dimensão para a fato); nenhuma é bidirecional ou inativa.

| De (N) | Para (1) | Cardinalidade | Direção do filtro | Observação |
|---|---|---|---|---|
| FatoIndicadores[Data] | DimCalendario[Date] | N:1 | dimensão para fato | `joinOnDateBehavior: datePartOnly` |
| FatoIndicadores[IndicadorID] | DimIndicador[IndicadorID] | N:1 | dimensão para fato | - |
| LogIngestao[IndicadorID] | DimIndicador[IndicadorID] | N:1 | dimensão para fato | - |
| DimIndicador[FonteID] | DimFonte[FonteID] | N:1 | dimensão para fato | snowflake de um nível |

## Decisões de modelagem

- **Nomes em inglês**: tabelas de apoio e colunas de dimensão seguem os nomes da semente (`Name`, `Category`, `Unit`, `Periodicity`, `AggregationType`, `ChangeType`); a fato mantém `Data`, `Valor` e `Origem`.
- **ChangeType e Level**: `Level` cobre taxas anualizadas, razões e índices já acumulados (por exemplo Selic, IPCA em 12 meses). Para eles não há acumulado em 12 meses nem no ano, e as variações são lidas em pontos percentuais. `Rate` é a variação percentual do período (IPCA mensal, IGP-M), acumulada por composição; `Stock` cobre saldos e preços; `Flow` é acumulado por soma.
- **AggregationType**: define como observações viram valor mensal (`Last`, `Average` ou `Sum`). Na semente atual todas as 15 séries usam `Last`.
- **Government**: faixas de datas fixas (FHC II, Lula I-II, Dilma, Temer, Bolsonaro, Lula III), apenas para segmentação histórica descritiva; não implica causalidade.
- **Feriados**: `IsBusinessDay` exclui apenas feriados nacionais de data fixa (1/1, 21/4, 1/5, 7/9, 12/10, 2/11, 15/11, 25/12). Feriados móveis não são tratados.
- **Grão mensal**: medidas operam sobre o valor mensal; séries diárias são agregadas conforme `AggregationType`.

## Limitações

- Séries nominais: valores não são deflacionados.
- `Government` é uma legenda por faixa de datas, sem interpretação causal.
- Feriados móveis (Carnaval, Sexta-feira Santa, Corpus Christi) não são excluídos de `IsBusinessDay`.
- O fim de `Government` está definido até 2026-12-31; datas posteriores resultam em BLANK.
- Séries iniciadas em 2011 têm amostras curtas para estatísticas e correlações.
- A tabela de datas não é marcada no modelo; novas medidas devem usar `YearMonthKey` em vez de funções de inteligência temporal.
