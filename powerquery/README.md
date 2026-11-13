# Power Query (M) - camada de ingestao

Consultas M que alimentam o modelo direto da API SGS do Banco Central
(`https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados`), com fallback
para o snapshot em CSV gerado por `validation/build_snapshot.py`. As regras de
ingestao (janelas de 10 anos para series diarias, parsing, descarte de nulos e
de datas apos o fim, duplicadas mantendo a ultima) sao as mesmas do cliente
Python em `validation/sgs_client.py`.

> **Arquivos gerados.** O modelo semantico TMDL (`powerbi/BacenFinancialIntelligence.SemanticModel/definition/`)
> e a fonte da verdade: todos os `.pq` desta pasta, exceto `30_stg_template.pq`
> (mantido a mao), sao copias legiveis geradas por
> `python -m tools.export_from_tmdl`. Nao os edite; altere o modelo e rode o
> comando. `validation/tests/test_exports_in_sync.py` falha se estiverem
> defasados. As copias em DAX ficam em [`../dax`](../dax/README.md).

Os codigos SGS existem somente em `seed/dim_indicador.csv`; nenhuma consulta
contem codigo literal (verificado por `validation/tests/test_powerquery_files.py`).

## Arquivos

| Arquivo | Consulta(s) no Power BI | Tipo | Carregar? |
|---|---|---|---|
| `00_parameters.pq` | `pBaseUrl`, `pDataInicio`, `pDataFim`, `pUsarFallbackCSV`, `pCaminhoSnapshot`, `pCaminhoSeed`, `qDataFimPadrao` | Parametro (e uma consulta auxiliar) | Nao |
| `10_fnGetSGS.pq` | `fnGetSGS` | Funcao | Nao |
| `11_fnGetSnapshot.pq` | `fnGetSnapshot` | Funcao | Nao |
| `12_fnGetSerie.pq` | `fnGetSerie` | Funcao | Nao |
| `13_fnLerSeedIndicador.pq` | `fnLerSeedIndicador` | Funcao | Nao |
| `20_DimIndicador.pq` | `DimIndicador` | Consulta | Sim |
| `21_DimFonte.pq` | `DimFonte` | Consulta | Sim |
| `30_stg_template.pq` | `stg_<Nome>` (opcional) | Consulta | Nao |
| `40_FatoIndicadores.pq` | `FatoIndicadores` | Consulta | Sim |
| `41_LogIngestao.pq` | `LogIngestao` | Consulta | Sim |

## Ordem de criacao no Power BI Desktop

Cada consulta e criada em **Pagina Inicial > Transformar dados > Nova fonte >
Consulta nula**, colando o conteudo em **Editor avancado** e renomeando a
consulta com o nome indicado no cabecalho do arquivo. Os comentarios `//`
podem ser colados junto.

1. **Parametros** (`00_parameters.pq`): o arquivo tem um bloco por consulta,
   separado por `// ---- <nome> ----`. Para cada bloco crie uma consulta nula,
   cole apenas a expressao do bloco e renomeie (ex.: `pBaseUrl`). A anotacao
   `meta [IsParameterQuery=true, ...]` faz o Power BI reconhece-la como
   parametro. `qDataFimPadrao` e uma consulta comum (data de hoje).
2. **Funcoes**, nesta ordem: `fnGetSGS`, `fnGetSnapshot`, `fnLerSeedIndicador`,
   `fnGetSerie`.
3. **Dimensoes**: `DimIndicador`, `DimFonte`.
4. **Fato**: `FatoIndicadores`.
5. **Log**: `LogIngestao`.
6. (Opcional) `stg_<Nome>` a partir de `30_stg_template.pq`, trocando o
   `IndicadorID` para depurar uma serie isolada.

### Desabilitar o carregamento

Parametros, `qDataFimPadrao`, funcoes e consultas `stg_*` nao devem ir para o
modelo: no painel **Consultas**, clique com o botao direito na consulta e
desmarque **Habilitar carga**. Apenas `DimIndicador`, `DimFonte`,
`FatoIndicadores` e `LogIngestao` ficam com a carga habilitada.

## Configurar os caminhos

Em **Pagina Inicial > Gerenciar parametros**:

- `pCaminhoSeed`: pasta `powerquery\seed` do clone local, sem `\` no final
  (ex.: `C:\Projetos\Advanced-dashboard-Bacen\powerquery\seed`).
- `pCaminhoSnapshot`: pasta `data\snapshot` com os arquivos `sgs_<CodigoSGS>.csv`
  (gerada por `python -m validation.build_snapshot --start 2000-01-01 --out data/snapshot`).
- `pDataInicio`: inicio da carga (padrao 01/01/2000). Por serie o inicio
  efetivo e o maior entre `pDataInicio` e `SeriesStart`.
- `pDataFim`: deve ser a data atual. O arquivo distribui o parametro vazio
  (`null`, nao obrigatorio): deixe **Valor atual** em branco em Gerenciar
  parametros e `fnGetSerie` usa `qDataFimPadrao` (hoje, a cada atualizacao).
  Informe uma data apenas para reproduzir um corte fixo. A verificacao manual
  (Step 4) deve confirmar que o parametro vazio chega como `null` (ou `""`,
  tambem tratado) e que a ultima data carregada e a de hoje ou anterior.

## Credenciais

Na primeira atualizacao o Power BI pede credenciais para
`https://api.bcb.gov.br/`: escolha **Anonimo** (a API SGS e aberta). As pastas
locais usam **Windows** (padrao).

## Testar o fallback

1. Com rede, `pUsarFallbackCSV = false`: atualize; em `LogIngestao` todas as
   series devem ter `Origem = "API"`.
2. `pUsarFallbackCSV = true`: atualize; todas as series devem ter
   `Origem = "Snapshot"` e nenhuma chamada a API e feita.
3. Sem rede e com um CSV removido de `pCaminhoSnapshot`: a atualizacao falha com
   `Serie <codigo>: API indisponivel e snapshot ausente` (ou, com
   `pUsarFallbackCSV = true`, `Serie <codigo>: snapshot ausente`).

## Niveis de privacidade e Formula.Firewall

O Power BI isola em "particoes" cada consulta que e referenciada por outra, e
uma particao que referencia outra consulta nao pode acessar diretamente uma
fonte de dados (erro `Formula.Firewall: ... faz referencia a outras consultas
ou etapas, portanto nao pode acessar diretamente uma fonte de dados`). Funcoes,
ao contrario, sao incorporadas na consulta que as chama. Por isso
`FatoIndicadores` e `fnGetSerie` nao referenciam a consulta `DimIndicador`:
ambas leem o catalogo chamando `fnLerSeedIndicador()`, a mesma funcao usada
pela consulta `DimIndicador`, e assim a definicao do catalogo continua unica.
As consultas `stg_*` e `FatoIndicadores` acessam o arquivo-semente, o snapshot
e a API dentro de uma unica particao.

Mesmo assim, combinar fontes com niveis de privacidade diferentes continua
bloqueado. Configure **todas** as fontes no mesmo nivel, **Publico**, em
**Arquivo > Opcoes e configuracoes > Configuracoes da fonte de dados >
Editar permissoes**: `https://api.bcb.gov.br/` e as pastas de seed e snapshot.

Se o erro `Formula.Firewall` ainda aparecer, o passo necessario e **Arquivo >
Opcoes e configuracoes > Opcoes > Arquivo atual > Privacidade > Ignorar os
niveis de privacidade**. Isso se justifica neste projeto: todos os dados sao
publicos (API aberta do BCB e CSVs derivados dela) e o arquivo e um portfolio
atualizado no Power BI Desktop.

## Atualizacao no servico e URL da API

- `fnGetSGS` chama `Web.Contents(pBaseUrl, [RelativePath = ..., Query = ...])`
  com a URL base estatica no primeiro argumento e a parte dinamica em
  `RelativePath`/`Query`. Mantenha esse formato: com a URL montada por
  concatenacao, o servico do Power BI nao consegue validar a fonte e a
  atualizacao agendada falha ("fonte de dados dinamica").
- No servico do Power BI, as fontes de arquivo locais (seed e snapshot)
  exigem um gateway de dados local.
- O registro `Query` codifica a URL: a barra de `dd/MM/yyyy` vai como `%2F`
  (`dataInicial=01%2F01%2F2025&dataFinal=05%2F01%2F2025`). Confirmado em
  2026-11-12: a API responde 200 com dados nesse formato; nenhuma alternativa
  e necessaria.
- Janela sem dados: o SGS responde **HTTP 404** com o corpo
  `{"erro":{"statusCode":404,"detail":"br.gov.bcb.pec.sgs.comum.excecoes.SGSNegocioException: Value(s) not found"}}`
  (verificado em 2026-11-12, por exemplo com a serie da meta Selic em 1990 e
  a da inadimplencia em 2005). `fnGetSGS` trata 404 como janela vazia: ela
  contribui com zero linhas e as demais janelas continuam. Qualquer outro
  status >= 400 continua sendo erro (`SGSHttpError`), e `fnGetSerie` cai para o
  snapshot.
- Consequencia do 404 como janela vazia: um codigo SGS errado na semente
  carrega **0 linhas** em vez de falhar a atualizacao. A pagina de Qualidade de
  Dados mostra isso como Linhas = 0 para o indicador: `LogIngestao` parte da
  consulta `DimIndicador` (juncao externa com o fato), entao todo indicador do
  catalogo aparece, com `Linhas = 0` e `Origem = "Nenhuma"` quando nao ha linhas.
- Erro de digitacao no caminho de `pBaseUrl` (ex.: `/dados/seri/`) faz toda
  chamada responder 404: todas as series carregam 0 linhas, sem erro e sem
  fallback (um host errado ainda falha e cai para o snapshot). O sinal e a
  pagina de Qualidade de Dados com Linhas = 0 para todas as series.
