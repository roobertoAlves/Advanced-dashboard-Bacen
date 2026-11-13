# Manual de atualização (rascunho — Fase 2)

Rascunho do procedimento para gerar o snapshot e atualizar o modelo no Power BI Desktop. Será completado nas Fases 3 a 8 (ajuste fino do relatório PBIR, roteiro de testes). Todos os comandos partem da raiz do repositório, no Windows PowerShell.

## 1. Pré-requisitos

- Python 3.10 ou superior.
- Dependências do harness: `pip install -r validation/requirements.txt` (requests, pandas >= 2.2 e < 4, pytest).
- Power BI Desktop versão 2025 ou posterior, com as previews "Power BI Project (.pbip)" e "Store reports using enhanced metadata format (PBIR)" habilitadas.
- Acesso à internet para `https://api.bcb.gov.br/`.

## 2. Gerar ou atualizar o snapshot

Executar, nesta ordem, a partir da raiz do repositório:

```powershell
python -m pytest validation/tests -q
python -m validation.build_snapshot --start 2000-01-01 --out data/snapshot
python -m validation.report --snapshot data/snapshot --out validation/reports/validation_report.md --ref 2024-12-31 --ref last
```

O que cada comando produz:

1. `pytest`: executa a suíte do harness (sem rede). Todos os testes devem passar antes de gerar dados.
2. `build_snapshot`: lê `powerquery/seed/dim_indicador.csv`, baixa cada série da API e grava `data/snapshot/sgs_<codigo>.csv` (cabeçalho `Data,Valor`, data ISO `YYYY-MM-DD`, ponto decimal) e `data/snapshot/manifest.json` (data de geração, período, e por série: `rows`, `dropped_rows`, `future_rows`, `first_date`, `last_date`). Ao final imprime uma linha por série e o total. Opções: `--end` (padrão: hoje) e `--seed` (caminho da semente).
3. `report`: lê o snapshot e gera `validation/reports/validation_report.md` com resumo do snapshot, qualidade por série (duplicatas, lacunas, defasagem), valores esperados por medida nas datas de referência e correlações mensais. Cada `--ref` é uma data de referência; `last` é o último mês disponível. Opção `--today` fixa a data usada no cálculo de defasagem.

Observações:

- Tempo esperado: alguns minutos, porque as séries diárias são baixadas em janelas de até 10 anos, com retry em caso de falha.
- Após uma falha no `build_snapshot`, apague a pasta antes de repetir (`Remove-Item -Recurse -Force data/snapshot`): um `manifest.json` antigo pode sobreviver a uma execução interrompida e passar a descrever arquivos que não correspondem mais aos CSV.
- Conferir no manifest que `rows > 0` para todas as séries. `future_rows` conta datas posteriores ao fim da janela descartadas (esperado na série 432).
- Versionamento: `data/snapshot/*.csv` e `data/snapshot/manifest.json` são versionados. `validation/reports/` não é (está no `.gitignore`); `docs/` também é local.

## 3. Atualizar no Power BI Desktop

A configuração inicial (criação das consultas, ordem, desabilitar carga, credenciais) está em `powerquery/README.md`; não é repetida aqui.

Para atualizar um modelo já configurado:

1. Em **Pagina Inicial > Transformar dados > Gerenciar parametros**, conferir:
   - `pCaminhoSeed`: pasta `powerquery\seed` do clone local, sem `\` no final;
   - `pCaminhoSnapshot`: pasta `data\snapshot` do clone local, sem `\` no final;
   - `pDataFim`: **vazio** (Valor atual em branco). Assim `fnGetSerie` usa a data de hoje a cada atualização; preencher apenas para reproduzir um corte fixo;
   - `pUsarFallbackCSV`: `false` para atualizar pela API.
2. Clicar em **Atualizar** na Pagina Inicial.
3. Conferir a origem dos dados na tabela `LogIngestao` (e, depois, na página de qualidade de dados do relatório): a coluna `Origem` mostra `API` quando a série veio da API e `Snapshot` quando veio do CSV; `Nenhuma` com `Linhas = 0` indica série sem linhas carregadas.
4. A meta de tempo da especificação é um refresh abaixo de 2 minutos com rede normal; registrar o tempo observado.

## 4. Recuperar falhas de conexão

- **API indisponível**: `fnGetSerie` tenta a API e, em caso de erro, cai automaticamente para o CSV em `pCaminhoSnapshot`; as séries afetadas aparecem com `Origem = "Snapshot"`. Se o CSV da série não existir, a atualização falha com `Serie <codigo>: API indisponivel e snapshot ausente`.
- **Forçar o fallback**: definir `pUsarFallbackCSV = true` e atualizar; nenhuma chamada à API é feita e todas as séries ficam com `Origem = "Snapshot"`. Com `true` e CSV ausente, a mensagem é `Serie <codigo>: snapshot ausente`.
- **HTTP 406**: a janela de consulta de uma série diária excede 10 anos. A ingestão já fatia as janelas; se o erro aparecer, houve alteração indevida nas funções M ou nos parâmetros de data. O 406 é tratado como erro e aciona o fallback.
- **HTTP 404 (0 linhas)**: o SGS responde 404 com `Value(s) not found` quando a janela não tem dados; isso é tratado como janela vazia, não como erro. Armadilha: um erro de digitação no caminho de `pBaseUrl` (por exemplo `/dados/seri/`) faz todas as chamadas responderem 404, e todas as séries carregam 0 linhas, sem erro e sem fallback. O sinal é `Linhas = 0` para todas as séries em `LogIngestao`; corrigir `pBaseUrl`.
- **Credenciais**: na primeira atualização escolher **Anonimo** para `https://api.bcb.gov.br/` (API aberta); as pastas locais usam **Windows**.
- **`Formula.Firewall`**: configurar todas as fontes (API, pasta da semente, pasta do snapshot) no nível de privacidade **Público** em Arquivo > Opções e configurações > Configurações da fonte de dados > Editar permissões. Se o erro persistir, usar Arquivo > Opções e configurações > Opções > Arquivo atual > Privacidade > **Ignorar os níveis de privacidade** (justificado: todos os dados são públicos).

## 5. Conferência

Pontos por série (especificação, seção 9): comparar **3 pontos** por série entre as três origens: o primeiro, um intermediário e o último.

1. CSV: abrir `data/snapshot/sgs_<codigo>.csv` e anotar a data e o valor.
2. API: consultar `https://api.bcb.gov.br/dados/serie/bcdata.sgs.<codigo>/dados?formato=json&dataInicial=dd/MM/aaaa&dataFinal=dd/MM/aaaa` com uma janela curta em torno da data (séries diárias: no máximo 10 anos; não usar `/ultimos/N`, que pode devolver versão desatualizada).
3. Desktop: filtrar a mesma data na `FatoIndicadores` (visão de tabela) e comparar o valor.

Os três valores devem ser iguais. Lembrar que o início efetivo da carga é o maior entre `pDataInicio` (2000-01-01) e `SeriesStart`, e que a API pode devolver a última observação de séries mensais como mês em curso (parcial).

Relatório de validação (`validation/reports/validation_report.md`):

- A seção "Valores esperados" traz, por indicador e por data de referência (`2024-12-31` e `last`), o valor, o valor anterior, variações, médias móveis 3/6/12, acumulado em 12 meses e no ano, máximo e mínimo históricos, desvio padrão, coeficiente de variação, z-score, outliers (z e IQR) e volatilidade de 12 meses. Esses valores são o esperado para as medidas DAX da Fase 4.
- `ref_date` mostra entre parênteses o mês resolvido (ex.: `last (2026-09)`); uma data fixa sem dado no próprio mês resolve para o último mês anterior com linha. Os cálculos são mensais: em séries diárias, `value` é o último valor do mês.
- `n/d` (NaN) significa **sem comparação**: o valor não é definido naquela data (histórico insuficiente, divisão por zero, mês sem dado, ou medida não aplicável a séries `Level`, como acumulado em 12 meses e no ano). Não conferir esses campos no Desktop.
- Divergências acima de 0,01 na unidade da série entre o relatório e o Desktop devem ser registradas em `docs/relatorio-de-validacao.md` com causa e correção (Fase 7).
