// =============================================================================
// Nome    : fnGetSGS
// Objetivo: baixar uma serie da API SGS do Banco Central para um intervalo de
//           datas e devolver uma tabela limpa. Espelha validation/sgs_client.py:
//           - URL: pBaseUrl & "bcdata.sgs.<codigo>/dados?formato=json&
//             dataInicial=dd/MM/yyyy&dataFinal=dd/MM/yyyy";
//           - series diarias em janelas de no maximo 10 anos (a API responde
//             HTTP 406 para janelas maiores); 29/02 avanca para 01/03;
//           - data em dd/MM/yyyy (cultura pt-BR); valor com ponto decimal
//             (en-US); valor "" ou "-" vira nulo e a linha e descartada;
//           - datas posteriores a "fim" sao descartadas;
//           - datas duplicadas (fronteira de janelas) mantem a ULTIMA ocorrencia;
//           - HTTP 404 = janela sem dados: a janela contribui com zero linhas e
//             as demais continuam. Corpo observado em 2026-11-12:
//             {"erro":{"statusCode":404,"detail":"br.gov.bcb.pec.sgs.comum.
//             excecoes.SGSNegocioException: Value(s) not found"}}
//             Consequencia: um codigo SGS errado carrega 0 linhas em vez de
//             falhar; LogIngestao (juncao com DimIndicador) e a pagina de
//             Qualidade de Dados mostram Linhas = 0 para o indicador.
// Entradas: codigo (codigo SGS), inicio, fim, diaria (true = Periodicity Daily);
//           parametro pBaseUrl.
// Saidas  : tabela Data (date), Valor (number), Origem (text = "API"),
//           ordenada por Data. HTTP >= 400 (exceto 404) gera erro
//           "SGSHttpError" com a URL.
// Criado no Power BI Desktop como: Funcao (consulta nula colada no Editor
//           avancado; desabilitar o carregamento)
// =============================================================================
(codigo as number, inicio as date, fim as date, diaria as logical) as table =>
let
    FormatarData = (d as date) as text =>
        Date.ToText(d, [Format = "dd/MM/yyyy", Culture = "pt-BR"]),

    // Inicio da janela seguinte: mesma data 10 anos depois (29/02 -> 01/03).
    ProximoInicio = (d as date) as date =>
        if Date.Month(d) = 2 and Date.Day(d) = 29 then
            #date(Date.Year(d) + 10, 3, 1)
        else
            Date.AddYears(d, 10),

    FimJanela = (d as date) as date =>
        List.Min({Date.AddDays(ProximoInicio(d), -1), fim}),

    // Lista de pares {inicioJanela, fimJanela}; vazia quando inicio > fim.
    Janelas =
        if inicio > fim then
            {}
        else if diaria then
            List.Generate(
                () => [Inicio = inicio, Fim = FimJanela(inicio)],
                each [Inicio] <= fim,
                each [Inicio = Date.AddDays([Fim], 1), Fim = FimJanela(Date.AddDays([Fim], 1))],
                each {[Inicio], [Fim]}
            )
        else
            {{inicio, fim}},

    BuscarJanela = (janela as list) as table =>
        let
            DataInicial = FormatarData(janela{0}),
            DataFinal = FormatarData(janela{1}),
            Caminho = "bcdata.sgs." & Text.From(codigo) & "/dados",
            Url = pBaseUrl & Caminho & "?formato=json&dataInicial=" & DataInicial & "&dataFinal=" & DataFinal,
            Resposta = Web.Contents(
                pBaseUrl,
                [
                    RelativePath = Caminho,
                    Query = [formato = "json", dataInicial = DataInicial, dataFinal = DataFinal],
                    ManualStatusHandling = List.Numbers(400, 200)
                ]
            ),
            Status = Value.Metadata(Resposta)[Response.Status],
            // 404 "Value(s) not found" = janela sem dados (lista vazia).
            Json =
                if Status = 404 then
                    {}
                else if Status >= 400 then
                    error Error.Record(
                        "SGSHttpError",
                        "Serie " & Text.From(codigo) & ": HTTP " & Text.From(Status),
                        [Url = Url]
                    )
                else
                    Json.Document(Resposta),
            // Lista vazia (404 ou []) vira tabela vazia com as colunas esperadas.
            Bruta =
                if List.IsEmpty(Json) then
                    #table({"data", "valor"}, {})
                else
                    Table.FromRecords(Json, {"data", "valor"}, MissingField.UseNull),
            Convertida = Table.TransformColumns(
                Bruta,
                {
                    {"data", each try Date.FromText(_, [Format = "dd/MM/yyyy", Culture = "pt-BR"]) otherwise null, type nullable date},
                    {"valor", each try Number.FromText(_, "en-US") otherwise null, type nullable number}
                }
            ),
            Renomeada = Table.RenameColumns(Convertida, {{"data", "Data"}, {"valor", "Valor"}})
        in
            Renomeada,

    // A tabela vazia tipada garante as colunas mesmo sem janelas/linhas.
    Vazia = #table(type table [Data = nullable date, Valor = nullable number], {}),
    Combinada = Table.Combine({Vazia} & List.Transform(Janelas, BuscarJanela)),
    Validas = Table.SelectRows(Combinada, each [Data] <> null and [Valor] <> null and [Data] <= fim),

    // Duplicadas por Data: mantem a ultima ocorrencia (maior Ordem).
    ComOrdem = Table.AddIndexColumn(Validas, "Ordem", 0, 1, Int64.Type),
    SemDuplicadas = Table.Group(
        ComOrdem,
        {"Data"},
        {{"Valor", each Table.Max(_, "Ordem")[Valor], type number}}
    ),
    Ordenada = Table.Sort(SemDuplicadas, {{"Data", Order.Ascending}}),
    ComOrigem = Table.AddColumn(Ordenada, "Origem", each "API", type text),
    Tipada = Table.TransformColumnTypes(ComOrigem, {{"Data", type date}, {"Valor", type number}}),

    // Buffer forca a avaliacao aqui, para que erros de HTTP/rede aparecam
    // dentro do "try" de fnGetSerie e nao depois, ao carregar o modelo.
    Resultado = Table.Buffer(Tipada)
in
    Resultado
