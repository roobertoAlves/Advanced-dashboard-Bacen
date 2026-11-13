# DAX - copias legiveis do modelo

Esta pasta contem copias somente leitura das medidas e tabelas calculadas do
modelo semantico. A fonte da verdade e o TMDL em
`powerbi/BacenFinancialIntelligence.SemanticModel/definition/`; os arquivos
daqui sao **gerados** e nao devem ser editados a mao:

    python -m tools.export_from_tmdl

`validation/tests/test_exports_in_sync.py` falha quando algum arquivo esta
defasado em relacao ao modelo.

## Arquivos

- `<NN> <Pasta>.dax`: um arquivo por pasta de exibicao (`displayFolder`) das
  medidas, com o nome da pasta verbatim (ex.: `00 Base.dax`). Cada medida
  aparece como `Nome =` seguido da expressao, precedida pela descricao e pelo
  `formatString` em comentarios `//`.
- `tables/<Tabela>.dax`: expressao de cada tabela calculada (`DimCalendario`,
  `DimIndicadorComparacao`).
