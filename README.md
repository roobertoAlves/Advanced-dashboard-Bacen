# BACEN Financial Intelligence

Plataforma de Business Intelligence em Power BI para analise macroeconomica brasileira, construida sobre dados publicos e oficiais do Banco Central do Brasil (Sistema Gerenciador de Series Temporais, SGS).

## Problema de negocio

Indicadores como taxa Selic, inflacao, credito, depositos bancarios, cambio e reservas internacionais estao distribuidos em diferentes series e bases publicas. Este projeto consolida essas series em um modelo analitico unico e responde a pergunta:

> Como transformar dados publicos e historicos do Banco Central em informacoes estrategicas que permitam compreender a evolucao do cenario macroeconomico brasileiro?

O relatorio permite acompanhar a evolucao da Selic, analisar inflacao, monitorar credito e depositos, comparar indicadores, identificar mudancas de tendencia, detectar anomalias estatisticas e consultar series historicas desde 2000.

## Arquitetura

```
API SGS (BACEN) ----> Power Query (M) ----> Modelo semantico (TMDL) ----> Relatorio (PBIR)
      |                                            ^
      +--------> Harness de validacao (Python) ----+
                       |
                       +--> snapshot CSV de fallback
                       +--> relatorio de validacao
```

- Ingestao direta da API SGS via Power Query, com parametros de URL e periodo, tratamento de erros HTTP, normalizacao de datas e numeros, remocao de duplicidades e fallback automatico para snapshot local.
- Modelo dimensional em star schema: fato longa de indicadores, dimensoes de indicador, calendario e fonte.
- Biblioteca de medidas DAX organizada por categoria (base, variacao, medias moveis, acumulados, estatistica, correlacao, ranking, narrativa e qualidade de dados), com tratamento de ausencia de dados, divisao por zero e periodos incompletos.
- Harness independente em Python que recalcula as medidas, verifica periodicidade e duplicidade e gera os valores esperados usados na validacao do modelo.
- Projeto Power BI versionado em formato PBIP (TMDL e PBIR).

## Paginas do relatorio

| Pagina | Conteudo |
|---|---|
| Executive Overview | Selic atual, IPCA 12 meses, variacao do credito, depositos, cambio, ultima atualizacao e tendencias |
| Monetary Policy | Historico da Selic efetiva e da meta, decisoes de politica monetaria, comparacao com inflacao |
| Banking and Credit | Depositos, operacoes de credito, inadimplencia, taxas de juros e comparacoes |
| Inflation and Purchasing Power | IPCA mensal, acumulado, comparacoes anuais e impacto ilustrativo sobre o poder de compra |
| Statistical Intelligence | Correlacoes, medias moveis, desvio padrao, volatilidade, outliers e tendencias |
| Data Quality and Sources | Fontes, codigos SGS, ultima observacao, contagem de registros, lacunas e origem dos dados |

## Capturas do relatorio

Capturas feitas no Power BI Desktop com dados reais da API SGS.

![Executive Overview](assets/screenshots/01-executive-overview.jpg)
![Monetary Policy](assets/screenshots/02-monetary-policy.jpg)
![Banking and Credit](assets/screenshots/03-banking-and-credit.jpg)
![Inflation and Purchasing Power](assets/screenshots/04-inflation-purchasing-power.jpg)
![Statistical Intelligence](assets/screenshots/05-statistical-intelligence.jpg)
![Data Quality and Sources](assets/screenshots/06-data-quality.jpg)

O relatorio inclui ainda duas paginas ocultas: Tooltip e Series Explorer (drill-through).

## Fontes de dados

- Banco Central do Brasil, Sistema Gerenciador de Series Temporais (SGS): https://www.bcb.gov.br/
- API SGS: `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados`
- Portal de Dados Abertos do BACEN: https://dadosabertos.bcb.gov.br/

Todas as series utilizadas, com codigo, unidade, periodicidade, data da primeira e da ultima observacao e data de verificacao, sao registradas na documentacao de fontes. Nenhum dado e inventado ou estimado.

## Estrutura do repositorio

```
powerbi/        projeto Power BI (PBIP: modelo TMDL e relatorio PBIR)
powerquery/     consultas Power Query (M), uma por arquivo
dax/            biblioteca de medidas DAX por categoria
validation/     harness de validacao em Python e testes
tools/          geradores: export do TMDL (dax, powerquery) e relatorio PBIR
data/snapshot/  snapshot CSV de fallback, datado
docs/           documentacao tecnica e de fases
assets/         tema do relatorio e capturas das paginas
```

## Como executar

1. Instale o Power BI Desktop (versao 2025 ou posterior) e habilite, em Opcoes > Recursos em versao previa, o formato de projeto PBIP e o formato de relatorio aprimorado (PBIR).
2. Abra `powerbi/BacenFinancialIntelligence.pbip`.
3. Atualize os dados. As consultas acessam a API SGS diretamente; se a API estiver indisponivel, o snapshot em `data/snapshot/` e utilizado e a origem e sinalizada na pagina Data Quality and Sources.
4. Se os caminhos dos parametros `pCaminhoSnapshot` e `pCaminhoSeed` apontarem para outra maquina, ajuste-os para a pasta local do repositorio.
5. Para regenerar o snapshot e o relatorio de validacao, execute o harness em `validation/` (instrucoes no manual de atualizacao).

## Metodologia

O desenvolvimento segue oito fases: pesquisa e especificacao, engenharia de dados, modelagem, DAX, visualizacao, inteligencia analitica, QA e documentacao. Cada fase e encerrada com registro de decisoes tecnicas, problemas encontrados, testes realizados e criterios de aceite.

Principios adotados: fontes oficiais, nenhum dado inventado, distincao entre dados nominais e reais, distincao entre correlacao e causalidade, documentacao das limitacoes estatisticas e nenhuma funcionalidade declarada concluida sem teste.

## Status

Modelo, medidas DAX (50), relatorio de 6 paginas e harness de validacao concluidos e verificados no Power BI Desktop. Os testes automatizados (`python -m pytest validation -q`) cobrem ingestao, modelo, tema e definicao do relatorio. Pendente: relatorio de validacao consolidado e apresentacao executiva.

## Autor

Jose Roberto Junior Alves Damasceno
Estudante de Analise e Desenvolvimento de Sistemas, IFSP Campus Guarulhos
GitHub: https://github.com/roobertoAlves
