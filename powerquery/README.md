# Power Query (M) - camada de ingestao

Consultas M que alimentam o modelo direto da API SGS do Banco Central
(`https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados`), com fallback
para o snapshot em CSV gerado por `validation/build_snapshot.py`. As regras de
ingestao (janelas de 10 anos para series diarias, parsing, descarte de nulos e
de datas apos o fim, duplicadas mantendo a ultima) sao as mesmas do cliente
Python em `validation/sgs_client.py`.

Os codigos SGS existem somente em `seed/dim_indicador.csv`; nenhuma consulta
contem codigo literal (verificado por `validation/tests/test_powerquery_files.py`).

## Arquivos

| Arquivo | Consulta(s) no Power BI | Tipo | Carregar? |
|---|---|---|---|
| `00_parameters.pq` | `pBaseUrl`, `pDataInicio`, `pDataFim`, `pUsarFallbackCSV`, `pCaminhoSnapshot`, `pCaminhoSeed`, `qDataFimPadrao` | Parametro (e uma consulta auxiliar) | Nao |
| `10_fnGetSGS.pq` | `fnGetSGS` | Funcao | Nao |
| `11_fnGetSnapshot.pq` | `fnGetSnapshot` | Funcao | Nao |
| `12_fnGetSerie.pq` | `fnGetSerie` | Funcao | Nao |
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
2. **Funcoes**, nesta ordem: `fnGetSGS`, `fnGetSnapshot`, `fnGetSerie`.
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
- `pDataFim`: deve ser a data atual. Deixe vazio para usar `qDataFimPadrao`
  (hoje) ou informe uma data fixa para reproduzir um corte.

## Testar o fallback

1. Com rede, `pUsarFallbackCSV = false`: atualize; em `LogIngestao` todas as
   series devem ter `Origem = "API"`.
2. `pUsarFallbackCSV = true`: atualize; todas as series devem ter
   `Origem = "Snapshot"` e nenhuma chamada a API e feita.
3. Sem rede e com um CSV removido de `pCaminhoSnapshot`: a atualizacao falha com
   `Serie <codigo>: API indisponivel e snapshot ausente` (ou, com
   `pUsarFallbackCSV = true`, `Serie <codigo>: snapshot ausente`).

## Niveis de privacidade e atualizacao agendada

As consultas combinam uma fonte Web (API SGS) com fontes de arquivo (seed e
snapshot). Para evitar erros `Formula.Firewall`:

- Em **Arquivo > Opcoes e configuracoes > Configuracoes da fonte de dados**,
  defina a fonte `https://api.bcb.gov.br/` como **Publico** (ou
  **Organizacional**) e as pastas locais de seed e snapshot como
  **Organizacional**.
- Se o erro persistir ("A consulta faz referencia a outras consultas ou
  etapas..."), use **Opcoes > Arquivo atual > Privacidade > Ignorar os niveis
  de privacidade** neste arquivo de portfolio (dados publicos).
- `fnGetSGS` chama `Web.Contents(pBaseUrl, [RelativePath = ..., Query = ...])`
  com a URL base estatica no primeiro argumento e a parte dinamica em
  `RelativePath`/`Query`. Mantenha esse formato: com a URL montada por
  concatenacao, o servico do Power BI nao consegue validar a fonte e a
  atualizacao agendada falha ("fonte de dados dinamica").
