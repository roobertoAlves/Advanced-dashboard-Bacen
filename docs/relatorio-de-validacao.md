# Relatorio de validacao

Resultado da verificacao do projeto BACEN Financial Intelligence. Cada item indica como foi verificado; o que nao foi testado esta listado como limitacao.

## 1. Testes automatizados

Comando: `python -m pytest validation -q`. Resultado: 694 testes aprovados.

| Arquivo | Testes | Escopo |
|---|---|---|
| test_tmdl_model.py | 414 | Tabelas, colunas, relacionamentos, medidas e expressoes do modelo TMDL |
| test_powerquery_files.py | 72 | Consultas M exportadas, parametros, fallback e tratamento de erros |
| test_dax_measures.py | 61 | Presenca, formato e categorias das medidas DAX |
| test_recompute.py | 40 | Oraculo Python: variacoes, medias moveis, z-score, correlacao, volatilidade |
| test_report_definition.py | 28 | Definicao PBIR validada contra os schemas oficiais |
| test_sgs_client.py | 22 | Cliente SGS: janelas de 10 anos, HTTP 404 como vazio, normalizacao |
| test_seed.py | 16 | Seed de dados |
| test_quality.py | 12 | Lacunas, duplicidades, defasagem |
| test_report.py | 11 | Geracao do relatorio de validacao |
| test_exports_in_sync.py | 6 | Arquivos exportados iguais ao TMDL de origem |
| test_theme.py | 5 | Tema e contraste WCAG |
| test_build_snapshot.py | 4 | Geracao do snapshot |
| test_docs_cover_model.py | 3 | Documentacao cobre todo o modelo |

## 2. Qualidade dos dados

- 15 series SGS oficiais, historico desde 2000-01-01, sem duplicidades e sem datas futuras.
- Series diarias (432, 1178, 4389, 1) mostram lacunas em feriados nacionais (262 periodos nas series de mercado); isso e esperado e nao e corrigido nem preenchido.
- Series mensais sem periodos ausentes.
- Estatisticas calculadas em grao mensal, pela regra de agregacao de cada indicador (ultima observacao, media ou soma).
- Detalhes por serie: `validation/reports/validation-report.md`, gerado por `validation/report.py`.

## 3. Conferencia das medidas no Power BI Desktop

Valores exibidos no Desktop com dados da API conferidos contra o oraculo Python:

| Medida | Valor no Desktop | Oraculo |
|---|---|---|
| Correlacao de Pearson, Selic meta x IPCA 12 meses | 0,5783 | 0,5783 |
| Meses comparados | 322 | 322 |
| Taxa de juros real ex-post | 9,12 | 9,12 |
| Anos de maior instabilidade (ranking) | 2003, 2004, 2022 | 2003, 2004, 2022 |

## 4. Verificacao visual

As seis paginas visiveis foram abertas no Power BI Desktop com dados reais da API SGS e inspecionadas quanto a cortes, legibilidade e contraste. Capturas em `assets/screenshots/`. Correcoes aplicadas ao longo da verificacao: eixo continuo de datas, titulos de cartoes encurtados, tamanhos de fonte, cabecalhos de segmentadores ocultos.

## 5. Limitacoes conhecidas

- O teste automatizado nao executa DAX; a validacao das medidas e feita pelo oraculo Python e pela conferencia manual da secao 3, em um subconjunto de medidas.
- Alguns textos dos cartoes narrativos da pagina Executive Overview aparecem truncados, e a coluna de dezembro da matriz de IPCA fica parcialmente cortada.
- As paginas ocultas Tooltip e Series Explorer foram geradas e validadas contra o schema, mas nao tiveram inspecao visual completa.
- O caminho de parametros e privacidade de fontes sao configuracoes locais do Power BI Desktop e nao fazem parte do repositorio.
- A API SGS nao foi acessivel do ambiente de desenvolvimento em nuvem; a ingestao viva foi exercitada apenas no Power BI Desktop.
