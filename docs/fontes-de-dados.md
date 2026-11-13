# Fontes de dados - BACEN Financial Intelligence

Data da verificação: 2026-11-12. Todas as séries abaixo foram consultadas por chamada real à API SGS do Banco Central (`https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados`). Nome oficial, unidade padrão, periodicidade e data de início vêm da página oficial de metadados do SGS ("Dados básicos"), `https://www3.bcb.gov.br/sgspub/consultarmetadados/consultarMetadadosSeries.do?method=consultarMetadadosSeriesInternet&hdOidSerieSelecionada={codigo}`, consultada em 2026-11-12 por navegador na máquina do autor (ver seção 1.2).

A tabela-semente correspondente está em `powerquery/seed/dim_indicador.csv` e `powerquery/seed/dim_fonte.csv`. `SeriesStart` usa a data de início oficial; quando a API devolveu outra primeira data, ela está na coluna "Primeira obs. (API)".

## 1. Séries aprovadas

| ID | Código | Nome oficial (SGS) | Unidade padrão (SGS) | Period. | Início oficial | Primeira obs. (API) | Última obs. (API, 2026-11-12) |
|---|---|---|---|---|---|---|---|
| 1 | 432 | Taxa de juros - Meta Selic definida pelo Copom | % a.a. | Diária | 05/03/1999 | 05/03/1999 = 45.00 | 09/12/2026 = 13.75 (data futura, ver cuidados) |
| 2 | 1178 | Taxa de juros - Selic anualizada base 252 | % a.a. | Diária | 04/06/1986 | 04/06/1986 = 17.80 | 11/11/2026 = 13.65 |
| 3 | 4189 | Taxa de juros - Selic acumulada no mês anualizada base 252 | % a.a. | Mensal | 31/07/1986 | 01/08/1986 = 35.55 | 01/11/2026 = 13.65 (mês em curso) |
| 4 | 4389 | Taxa de juros - CDI anualizada base 252 | % a.a. | Diária | 06/03/1986 | 06/03/1986 = 18.72 | 10/11/2026 = 13.65 |
| 5 | 433 | Índice nacional de preços ao consumidor-amplo (IPCA) | Var. % mensal | Mensal | 01/01/1980 | 01/01/1980 = 6.62 | 01/09/2026 = 0.82 |
| 6 | 13522 | Índice nacional de preços ao consumidor - amplo (IPCA) - em 12 meses | % | Mensal | 01/12/1980 | 01/12/1980 = 99.25 | 01/09/2026 = 4.58 |
| 7 | 189 | Índice geral de preços do mercado (IGP-M) | Var. % mensal | Mensal | 01/06/1989 | 01/06/1989 = 19.68 | 01/10/2026 = 1.47 |
| 8 | 20539 | Saldo da carteira de crédito - Total | R$ (milhões) | Mensal | 01/06/1988 | 01/06/1988 = 0 | 01/09/2026 = 7444208 |
| 9 | 21082 | Inadimplência da carteira de crédito - Total | % | Mensal | 01/03/2011 | 01/03/2011 = 3.17 | 01/09/2026 = 4.98 |
| 10 | 20714 | Taxa média de juros das operações de crédito - Total | % a.a. | Mensal | 01/03/2011 | 01/03/2011 = 27.35 | 01/09/2026 = 32.36 |
| 11 | 27790 | Meios de pagamento - Depósitos à vista (saldo em final de período) - Novo | u.m.c. (mil) = R$ (mil) | Mensal | 03/12/2001 | 01/01/2002 = 49052110 | 01/09/2026 = 319017595 |
| 12 | 1835 | Meios de pagamento amplos - Depósito de Poupança (saldo em final de período) | u.m.c. (mil) = R$ (mil) | Mensal | 31/07/1988 | 01/08/1988 = 11203664000 | 01/09/2026 = 1019549557 |
| 13 | 27805 | Meios de pagamento amplos - Depósitos a prazo (saldo em final de período) - Novo | u.m.c. (mil) = R$ (mil) | Mensal | 01/12/2001 | 01/12/2001 = 110159623 | 01/09/2026 = 4078140352 |
| 14 | 1 | Taxa de câmbio - Livre - Dólar americano (venda) - diário | u.m.c./US$ = R$/US$ | Diária | 28/11/1984 | 28/11/1984 = 2828.0000 | 11/11/2026 = 5.5606 |
| 15 | 3546 | Reservas internacionais - Total - mensal | US$ (milhões) | Mensal | 31/12/1970 | 01/01/1971 = 1229 | 01/10/2026 = 365019 |

Fonte por série (`FonteID`): 1 = BACEN/SGS para todas, exceto 433 e 13522 (2 = IBGE) e 189 (3 = FGV).

### 1.1 Evidências por série (URLs consultadas)

Base: `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{c}/dados`. "faixa" = `?formato=json&dataInicial=...&dataFinal=...`; "últimos" = `/ultimos/N?formato=json`.

- **432**: últimos/1 e últimos/3 -> última 09/12/2026 = 13.75; faixa 01/01/1999-10/03/1999 -> primeiro registro 05/03/1999 = 45.00; faixa 05/11/2026-31/12/2026 -> 35 registros, de 05/11/2026 a 09/12/2026. Portal: início declarado 1999-03-05.
- **1178**: últimos/1 -> 11/11/2026 = 13.65; faixa 01/01/1986-15/06/1986 -> primeiro registro 04/06/1986 = 17.80 (8 registros até 13/06/1986). Portal: início 04-06-1986.
- **4189**: últimos/1 e últimos/3 -> 01/11/2026 = 13.65; faixa 01/01/1900-31/12/2099 -> 484 registros de 08/1986 a 11/2026 sem lacunas; faixa 01/01/1986-31/10/1986 -> primeiro 01/08/1986 = 35.55. Portal: início 31-07-1986.
- **4389**: últimos/1 -> 10/11/2026 = 13.65; faixa 01/01/1980-31/12/1989 -> primeiro 06/03/1986 = 18.72, último 29/12/1989 = 99274.15 (dias úteis).
- **12** (comparação, ver descartadas): últimos/1 -> 10/11/2026 = 0.050788; faixa 01/01/1980-31/12/1989 -> primeiro 06/03/1986 = 0.068111.
- **433**: últimos/1 e últimos/3 -> 01/09/2026 = 0.82; faixa 01/01/1970-31/03/1980 -> primeiro 01/01/1980 = 6.62; faixa 1900-2099 -> 561 registros, 01/1980 a 09/2026, sem lacunas.
- **13522**: últimos/3 -> 01/09/2026 = 4.58; faixa 01/01/1979-28/02/1981 -> primeiro 01/12/1980 = 99.25; faixa 1900-2099 -> 550 registros sem lacunas.
- **189**: últimos/3 -> 01/10/2026 = 1.47; faixa 01/01/1988-31/08/1989 -> primeiro 01/06/1989 = 19.68; faixa 1900-2099 -> 449 registros sem lacunas.
- **20539**: faixa 01/01/1988-31/12/1988 -> primeiro 01/06/1988 = 0; faixa 01/01/1989-31/12/2010 -> último zero em 01/12/1989, primeiro não-zero 01/01/1990 = 1; faixa 01/10/2010-30/04/2011 -> valores contínuos (01/03/2011 = 1759678); faixa 01/06/2026-31/12/2026 -> último 01/09/2026 = 7444208; faixa 1900-2099 -> 460 registros sem lacunas. Portal: início 01-06-1988, unidade "Unidades monetárias correntes", licença ODbL.
- **21082**: faixa 1900-2099 -> 187 registros, 03/2011 a 09/2026 sem lacunas; últimos/3 -> 01/09/2026 = 4.98. Portal: início 01-03-2011, unidade "Percentual".
- **20714**: faixa 1900-2099 -> 187 registros, 03/2011 a 09/2026 sem lacunas; últimos/3 -> 01/09/2026 = 32.36. Portal: início 01-03-2011, "Percentual ao ano".
- **27790**: faixa 1900-2099 -> 297 registros, 01/2002 a 09/2026 sem lacunas; faixa 01/06/2001-31/03/2002 -> primeiro 01/01/2002; faixa 01/05/2026-31/12/2026 -> último 01/09/2026 = 319017595. Portal: início 2001-12-03 (a API não devolve 12/2001).
- **1835**: faixa 1900-2099 -> 458 registros, 08/1988 a 09/2026 sem lacunas; faixa 01/01/1987-31/10/1988 -> primeiro 01/08/1988; faixa 01/07/2001-30/04/2002 -> sem salto de nível em 12/2001 (117676131 -> 120030423); faixa 01/05/2026-31/12/2026 -> último 01/09/2026 = 1019549557. Portal: início 1988-07-31.
- **27805**: faixa 1900-2099 -> 298 registros, 12/2001 a 09/2026 sem lacunas; faixa 01/06/2001-31/03/2002 -> primeiro 01/12/2001; faixa 01/05/2026-31/12/2026 -> último 01/09/2026 = 4078140352. Portal: início 2001-12-01.
- **1**: últimos/1 -> 11/11/2026 = 5.5606; faixa 01/01/1984-05/12/1984 -> primeiro 28/11/1984 = 2828.0000. Portal: início 28-11-1984.
- **3546**: faixa 1900-2099 -> 670 registros, 01/1971 a 10/2026 sem lacunas; faixa 01/01/1960-31/03/1971 -> primeiro 01/01/1971 = 1229; faixa 01/06/2026-31/12/2026 -> último 01/10/2026 = 365019.

### 1.2 Metadados oficiais do SGS (consultados em 2026-11-12)

Fonte: página "Dados básicos" (frame `cmiDadosBasicos.jsp`) de `https://www3.bcb.gov.br/sgspub/consultarmetadados/consultarMetadadosSeries.do?method=consultarMetadadosSeriesInternet&hdOidSerieSelecionada={codigo}`, lida por navegador na máquina do autor em 2026-11-12 (a página não renderiza via ferramenta de busca automatizada). Os nomes, unidades, periodicidades e datas de início da tabela da seção 1 foram reconciliados com ela para as 15 séries.

| Código | Full name (EN, oficial) | Fonte declarada | Início oficial | Primeira data devolvida pela API |
|---|---|---|---|---|
| 432 | Interest rate - Selic target | Copom | 05/03/1999 | igual |
| 1178 | Interest rate - Selic in annual terms (basis 252) | BCB-Demab | 04/06/1986 | igual |
| 4189 | Interest rate - Selic accumulated in the month in annual terms (basis 252) | BCB-Demab | 31/07/1986 | 01/08/1986 |
| 4389 | Interest rate - CDI in annual terms (basis 252) | BCB-Demab | 06/03/1986 | igual |
| 433 | Broad National Consumer Price Index (IPCA) | IBGE | 01/01/1980 | igual |
| 13522 | Broad national consumer price index (IPCA) - in 12 months | IBGE | 01/12/1980 | igual |
| 189 | General Price Index-Market (IGP-M) | FGV | 01/06/1989 | igual |
| 20539 | Credit operations outstanding - Total | BCB-DSTAT | 01/06/1988 | igual |
| 21082 | Percent of 90 days past due loans of credit operations outstanding - Total | BCB-DSTAT | 01/03/2011 | igual |
| 20714 | Average interest rate of new credit operations - Total | BCB-DSTAT | 01/03/2011 | igual |
| 27790 | Money supply - Demand deposits (end-of-period balance) - New | BCB-DSTAT | 03/12/2001 | 01/01/2002 |
| 1835 | Broad money supply - Savings deposits (end-of-period balance) | BCB-DSTAT | 31/07/1988 | 01/08/1988 |
| 27805 | Broad money supply - Time deposits (end-of-period balance) - New | BCB-DSTAT | 01/12/2001 | igual |
| 1 | Exchange rate - Free - United States dollar (sale) - 1 | Sisbacen PTAX800 | 28/11/1984 | igual |
| 3546 | International reserves - Total - monthly | BCB-DSTAT | 31/12/1970 | 01/01/1971 |

Notas de reconciliação:
- **Diferença de início (4189, 1835, 3546)**: o SGS registra a data de referência como último dia do mês anterior (31/07, 31/12), enquanto a API devolve o mês seguinte com dia 01. A diferença não tem efeito no projeto porque os dados são recortados a partir de 2000-01-01; `SeriesStart` segue a data oficial.
- **27790**: início oficial 03/12/2001, mas a API não devolve dezembro de 2001; primeira observação disponível é 01/01/2002. A ingestão deve esperar dados a partir de 2002-01.
- **Série 1**: o nome oficial em inglês termina em " - 1"; em `Name` foi usado "Exchange rate - Free - United States dollar (sale)" (sufixo removido, sem mudar o sentido).
- **Unidades**: "u.m.c." = unidade monetária corrente (R$ desde 07/1994); gravada como "R$ (mil)" e "R$/US$" na semente. Valores anteriores a 1994 estão em moedas antigas.
- **Periodicidade**: confirmada como listada; 3546 é **Mensal** pelo metadado oficial.
- Categoria, `AggregationType` (Last para todas: taxas, estoques e câmbio) e `ChangeType` continuam válidos com os metadados oficiais. `ChangeType`: **Rate** só para variação percentual do período (433 e 189, "Var. % mensal"), acumulada por composição; **Level** para taxas anualizadas, razões e índices já acumulados (432, 1178, 4189, 4389, 13522, 21082, 20714), sem acumulado em 12 meses nem no ano (variações lidas em pontos percentuais); **Stock** para saldos e preços (20539, 27790, 1835, 27805, 3546, 1).
- O catálogo `dadosabertos.bcb.gov.br` não contém conjuntos para 433, 13522, 189, 4389 e 3546 (buscas `?q=<código>` sem resultado em 2026-11-12); por isso a fonte oficial usada é a página de metadados do SGS.

## 2. Significado econômico e cuidados de interpretação

- **Meta Selic (432)**: taxa-alvo definida pelo Copom; é a principal variável de política monetária. A série é preenchida dia a dia (inclusive fins de semana) e **se estende até a próxima reunião do Copom**: em 2026-11-12 a API já devolvia valores até 09/12/2026. A ingestão deve cortar em `pDataFim` (hoje) para não exibir datas futuras.
- **Selic efetiva (1178)**: taxa média das compromissadas de um dia lastreadas em títulos federais, em % a.a. **base 252 dias úteis** (não 365). Fica tipicamente cerca de 0,10 p.p. abaixo da meta (13.65 vs 13.75 na verificação). Apenas dias úteis.
- **Selic acumulada no mês anualizada (4189)**: versão mensal da Selic efetiva, também base 252. O último mês publicado é o **mês em curso, parcial** (01/11/2026 já existia em 12/11/2026); não tratar como mês fechado.
- **CDI (4389)**: taxa dos depósitos interfinanceiros, referência para renda fixa. Base 252. Valores de 1986-1994 são de período de alta inflação (99274.15% a.a. em 29/12/1989): restringir análises a partir de 2000 ou tratar como outliers.
- **IPCA mensal (433) e 12 meses (13522)**: inflação oficial (IBGE), alvo do regime de metas. 433 é variação mensal (`Rate`); 13522 é acumulado em 12 meses (`Level`) e **não deve ser somado, recomposto nem recalculado como média**: o acumulado em 12 meses/no ano não se aplica e a variação é lida em pontos percentuais. Hiperinflação até 1994.
- **IGP-M (189)**: índice geral da FGV, muito influenciado por preços no atacado e câmbio; usado em contratos de aluguel. Variação mensal; pode ser negativa.
- **Crédito total (20539)**: estoque de crédito do SFN (livres + direcionados). A especificação supunha início em 2011-03, mas a API devolve dados desde 06/1988: **zeros de 06/1988 a 12/1989** e valores em unidades monetárias correntes de cada época (troca de moedas até 1994). Unidade padrão oficial no SGS: **R$ (milhões)** (o portal de dados abertos mostra apenas "Unidades monetárias correntes"). Comparações com 21082 e 20714 só fazem sentido a partir de 03/2011.
- **Inadimplência (21082)**: percentual da carteira com atraso acima de 90 dias; início 03/2011. Taxa, não estoque.
- **Taxa média de juros (20714)**: média das **novas concessões** do mês, ponderada pelo valor; não é a taxa da carteira. Início 03/2011.
- **Depósitos à vista (27790) e a prazo (27805)**: séries "Novo" dos meios de pagamento, revisadas em 2018 com história desde 12/2001. **Unidade em R$ mil** (não R$ milhões como a especificação esperava); dividir por 1.000 se o modelo padronizar em R$ milhões. 27790 começa em 01/2002 na API, embora o portal declare 2001-12.
- **Poupança (1835)**: saldo da poupança, componente do M2. Desde 08/1988, em R$ mil; valores anteriores a 07/1994 estão em moedas antigas (11203664000 em 08/1988). Não há salto visível em 12/2001, quando a revisão metodológica dos agregados começa. Não há série "Novo" de poupança identificada.
- **PTAX venda (1)**: taxa de câmbio de referência do BCB (PTAX800, fechamento). Valores anteriores a 1994 em moedas antigas (2828.0000 em 1984). Classificada como `Stock` para efeito de variação em 12 meses (preço de nível, não fluxo).
- **Reservas internacionais (3546)**: "Reservas internacionais - Total - mensal", estoque em US$ (milhões) (365019 em 10/2026). As séries diárias equivalentes são 13621 (conceito caixa) e 13982 (conceito liquidez); o metadado mensal não especifica o conceito no nome.

## 3. Séries avaliadas e descartadas

| Código | Motivo |
|---|---|
| 12 | CDI em % ao dia (0.050788 em 10/11/2026); redundante com 4389 e não comparável diretamente à Selic em % a.a. |
| 27791 | É "Meios de pagamento - M1 (saldo em final de período) - Novo" (portal), não uma série de depósitos. API ok: 01/09/2026 = 654222301. |
| 27792 | Não verificada: duas chamadas (`/ultimos/1` e `/ultimos/3`) retornaram erro de servidor no WebFetch. Não entra no modelo. |
| 25133 | "Saldo de depósitos a vista" encontrada na busca do portal, mas a página não pôde ser lida (erro do cliente) e a série não foi consultada. Preferida a 27790 (série oficial dos meios de pagamento). |
| 13621 / 13982 | Reservas internacionais diárias (caixa / liquidez). Não consultadas na API; 3546 mensal atende ao painel com menos volume e sem limite de 10 anos. |

## 4. Restrições da API

- **Janela máxima de 10 anos para séries diárias** (vigente desde 26/03/2025, segundo o portal: "Consultas por período de datas serão limitadas a 10 anos, retornando erro caso não satisfaça essa condição."). Teste empírico em 2026-11-12 com a série 432:
  - `dataInicial=01/01/2010&dataFinal=31/12/2019` -> sucesso (registros a partir de 01/01/2010 = 8.75).
  - `dataInicial=01/01/2010&dataFinal=02/01/2020` -> rejeitado (erro HTTP 4xx).
  - `dataInicial=01/01/2010&dataFinal=31/12/2021` -> rejeitado. Resposta literal capturada em 2026-11-12 por navegador na máquina do autor (`GET https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados?formato=json&dataInicial=01/01/2010&dataFinal=31/12/2021`):

    HTTP status: **406**

    Corpo:

    ```json
    {"error":"O sistema aceita uma janela de consulta de, no máximo, 10 anos em séries de periodicidade diária","message":"Para acessar uma série de periodicidade diária, é necessário informar a dataInicial - parâmetro textual que representa a data de início da consulta, no formato dd/mm/aaaa. Pode-se também especificar a dataFinal (opcional) - parâmetro textual que representa a data final da consulta, no formato dd/mm/aaaa","syntax":"Para ler os últimos 10 anos, a partir da data de hoje, a sintaxe ficaria da seguinte forma: https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados?formato=json&dataInicial=31/12/2011 ou, caso se especifique também a data final, dessa maneira: https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados?formato=json&dataInicial=31/12/2011&dataFinal=12/11/2026"}
    ```

    As janelas das séries diárias já são fatiadas em no máximo 10 anos antes da chamada; um 406 é tratado como erro e aciona o fallback para o snapshot.
- **Séries mensais não têm esse limite na prática**: janelas de 01/01/1900 a 31/12/2099 funcionaram para 433, 13522, 189, 4189, 20539, 21082, 20714, 27790, 27805, 1835 e 3546.
- **`/ultimos/N` pode devolver uma versão desatualizada da série.** Exemplos observados no mesmo dia: 20539 `/ultimos/1` -> 01/08/2026 = 7397669, enquanto a consulta por faixa e `/ultimos/3` mostravam 01/08/2026 = 7412361 e 01/09/2026 = 7444208; 27805 `/ultimos/3` -> último 01/06/2026 = 3901303915, enquanto a faixa mostrava 01/06/2026 = 3964201852 e dados até 09/2026; 1835 `/ultimos/3` -> último 01/08/2026 = 1024041210, contra 1023494219 na faixa. A ingestão deve usar sempre consulta por faixa de datas.
- **Instabilidade**: houve erros de servidor esporádicos (27792) e limitação de taxa no portal de dados abertos ao consultar várias páginas em paralelo. O harness deve ter retry com espera.
- Datas vêm como `dd/MM/yyyy` e valores como texto com ponto decimal (ex.: `"13.65"`).
