# Analise estatistica

Metodos usados na camada de inteligencia do dashboard e no relatorio de validacao. Todos os valores sao recalculados de forma independente em Python (`validation/recompute.py`) e comparados com as medidas DAX.

## Granularidade

As estatisticas operam sobre a serie mensal (ultimo valor do mes para series diarias, conforme `AggregationType`). Series diarias nao sao comparadas ponto a ponto com series mensais.

## Metodos

- **Variacoes**: MoM, YoY, acumulado em 12 meses e acumulado no ano. Para series `Rate` (variacao ja percentual) o acumulado e composto; para `Level` (taxas e indices em nivel) o acumulado fica em branco; para `Stock` usa-se variacao percentual.
- **Medias moveis**: 3, 6 e 12 meses, com janela completa obrigatoria.
- **Z-score**: usa media e desvio padrao amostral do historico ate a data de referencia, sem olhar o futuro.
- **Outliers**: critério z (limite 3) e criterio IQR (1,5 x IQR). O z-score assume distribuicao proxima da normal; o IQR e mais robusto a caudas pesadas. Ambos sao descritivos e marcam eventos reais (por exemplo 2002, 2008, 2020), nao erros de dado.
- **Volatilidade 12M**: desvio padrao amostral das variacoes mensais em janela de 12 meses (pontos percentuais para `Rate` e `Level`, percentual para `Stock`).
- **Correlacao de Pearson** com defasagens de 0, 3, 6 e 12 meses, usando apenas meses com valor nas duas series. O numero de pares (n) acompanha cada coeficiente.
- **Instabilidade por ano**: por serie, os tres anos com maior volatilidade media. O ranking e interno a cada serie; unidades diferentes nao sao comparaveis.

## Resultados de referencia (snapshot atual)

| par | lag 0 | lag 6 |
|---|---|---|
| Selic meta x IPCA 12M | 0,578 | 0,556 |
| Inadimplencia x taxa media de credito | 0,682 | 0,835 |
| Selic meta x saldo de credito | -0,379 | -0,355 |

O relatorio completo e gerado por `python -m validation.report`.

## Limitacoes

- **Correlacao nao e causalidade.** Selic e inflacao se correlacionam em parte porque a Selic reage a inflacao.
- **Nao estacionariedade.** Series em nivel (saldos, cambio) tendem a crescer ao longo do tempo; correlacoes entre elas podem ser espurias. Prefira variacoes.
- **Quebras de regime.** Mudancas metodologicas (por exemplo a serie 27790, "New") e planos economicos antes de 1999 afetam comparacoes de longo prazo; o historico usado comeca em 2000.
- **Amostra desigual.** Series de credito comecam em 2011 (n menor), portanto coeficientes tem menos pares.
- **Recortes por governo** sao segmentacao descritiva por periodo, sem inferencia causal.
