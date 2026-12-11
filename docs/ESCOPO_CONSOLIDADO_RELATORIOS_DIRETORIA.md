# Escopo consolidado final — Relatórios da Diretoria

## Regra única de filiais

R1, R2, R3, R4 e R9 consideram somente as filiais **3, 4, 5, 6, 7, 8 e 9**.
Filiais 1, 2, 10 e quaisquer outras ficam fora. Todas as equipes das filiais válidas são mantidas,
inclusive a equipe 10, identificada como **EXTRA**.

## R1 · Vendas por cliente × produto × mês

- **Finalidade:** metas, cesta, penetração, itens perdidos, sazonalidade e margem por cliente/SKU.
- **Fonte:** `dinho-dw.topsystem_silver.vendasEboni`, pedido, equipe, cliente e tipo de pedido.
- **Grão:** ano-mês × filial × cliente × vendedor × produto × fornecedor × canal × movimento.
- **Período:** histórico desde 01/01/2024, materializado por mês; tela com blocos de até 12 meses.
- **Regras:** filiais 3–9; tipo 48 fora; todas as equipes; venda líquida = `SUM(valor_total)`;
  quantidade = `SUM(quantidade)`; custo total = `SUM(valor_custo × quantidade)`; sem tratamento
  adicional de impostos; margem não enviada e calculada pela Diretoria como
  `(venda líquida - custo total) / venda líquida`.
- **Bonificações:** entram identificadas pelo tipo de movimento.
- **Limitações:** canal não possui campo confiável preenchido; devolução detalhada por produto não
  está disponível na fonte R1 e não deve ser inferida.
- **Entrega:** `R1_vendas_AAAAMM.csv` e `R1_vendas_regras.csv`.

## R2 · Cadastro de clientes

- **Finalidade:** segmentação, rotas, dormentes e suporte à classificação A/B/C/D.
- **Fonte:** cadastros de cliente, cidade, bairro, tipo de estabelecimento, carteira, vendedor e rota,
  com vendas para determinar a última compra.
- **Grão:** **uma linha por cliente**. Vendedores e equipes múltiplos são consolidados na mesma linha,
  separados por ` | `.
- **Período:** posição atual, incluindo clientes ativos e inativos.
- **Regras:** `CLIFOR.TIPO = 1`; filial de atendimento entre 3 e 9; somente vendedores ativos nos
  vínculos atuais; última compra com valor positivo; rotas e dias consolidados.
- **Limitação:** porte e classificação A/B/C/D dependem de regra de negócio e não são inventados.
- **Entrega:** `R2_clientes_AAAAMMDD.csv` e `R2_clientes_regras.csv`.

## R3 · Vendedores e carteira

- **Finalidade:** metas por vendedor, coordenador e gerente; produtividade e tamanho das equipes.
- **Fonte oficial:** Top System/Firebird.
- **Grão:** uma linha por profissional comercial ativo na posição atual.
- **Período:** posição atual; histórico solicitado desde 01/01/2024 em arquivo separado.
- **Disponível:** código, nome, cargo atual normalizado, equipe, coordenador, gerente, filial oficial
  via `SETOR.FILIAL`, número de rotas e clientes ativos vinculados.
- **Não disponível:** vínculo CLT/PJ, data de admissão, data de desligamento, vagas abertas e histórico
  de trocas de equipe. Esses campos permanecem vazios ou identificados como indisponíveis.
- **Data cadastral:** `FUNCIONARIO.DATA` é entregue separadamente como `data_cadastro_top`; não é
  apresentada como admissão.
- **Histórico:** arquivo com cabeçalho e zero linhas até existir fonte auditável.
- **BigQuery:** existe consulta de apoio, mas ela deriva a filial do nome do cargo porque `SETOR` não
  está replicada. Retornou 49 profissionais, contra 146 na fonte oficial Firebird, e não substitui a
  extração oficial.
- **Entrega:** `R3_vendedores_carteira_AAAAMMDD.csv`,
  `R3_historico_equipes_20240101_AAAAMMDD.csv` e `R3_vendedores_carteira_regras.csv`.

## R4 · Pedidos por cliente × mês

- **Origem da SQL:** consulta compartilhada `r4 Everson`; na numeração final, ela é o relatório R4.
- **Finalidade:** ticket médio, efetividade de rota, frequência de compra e cliente ativo/dormente.
- **Fonte:** vendas e pedidos faturados do BigQuery.
- **Grão:** ano-mês × filial × cliente × vendedor × canal.
- **Período:** histórico desde 01/01/2024, materializado por mês; tela com blocos de até 12 meses.
- **Regras:** filiais 3–9; somente CFOPs de venda, conforme validação do Kewin; bonificações entram;
  tipo 48, cancelados, não faturados e pedidos integralmente zerados ficam fora.
- **Devoluções:** ficam fora porque não pertencem à fonte de CFOPs de venda utilizada.
- **Indicadores:** pedidos distintos, notas distintas, valor, SKUs distintos e datas do primeiro e
  último pedido.
- **Limitação:** canal não possui campo confiável preenchido.
- **Entrega:** `R4_pedidos_AAAAMM.csv` e `R4_pedidos_regras.csv`.

## R9 · Cadastro de produtos — complemento

- **Finalidade:** ligar SKU à indústria e normalizar o preço do perfil para 750 ml.
- **Fonte:** `PRODUTO`, `TABELAPRECO`, `ITEMTABELAPRECO` e `CLIFORTABELAPRECO` no Firebird.
- **Grão:** uma linha por produto para cada perfil/tabela de preço.
- **Período:** posição atual, com itens ativos e inativos no perfil.
- **Regras:** somente tabelas vigentes das filiais 3–9; fornecedor = `PRODUTO.CLIFOR`; unidades por
  caixa = `PRODUTO.QTDECOMPRA`; preço e situação específicos da tabela; cadastro = `PRODUTO.DATA`.
- **Volume:** `PRODUTO.VOLUME` é logístico e não é usado como ml. O volume em ml só é extraído quando
  explícito na descrição, como `998ML`, `750 ML` ou `1,5 L`.
- **Preço normalizado:** `preço da tabela × 750 / volume em ml`. Sem volume identificável, o produto
  permanece no arquivo sem cálculo para 750 ml.
- **Entrega:** catálogo de tabelas, `R9_produtos_TABELA_<código>_AAAAMMDD.csv` para cada perfil e
  `R9_produtos_regras.csv`.

## Formato final de entrega

- CSV UTF-8 com BOM;
- separador `;`;
- decimal com vírgula e sem separador de milhar;
- cabeçalho na primeira linha;
- datas `AAAA-MM-DD`;
- códigos exportados como texto;
- R1 e R4 separados por mês;
- arquivo de regras por relatório;
- `MANIFESTO.csv` com origem, linhas, tamanho e SHA-256;
- repasse manual pela pasta compartilhada autorizada ou por e-mail ao Gustavo.

## Situação da entrega

O pacote foi gerado em `relatorios/diretoria_metas_2027_20261211_113155`. Ele possui 143 arquivos
CSV contando o manifesto, 142 registros de conteúdo, 5.373.814 linhas registradas e aproximadamente
404 MB. Todos os arquivos listados existem e os hashes conferem.

## Anexo A — Dúvidas respondidas pela T.I.

### 1. Equipe 10 e operação EXTRA

A equipe 10 está cadastrada como **EXTRA**. Ela inclui movimentos de e-commerce, mas não
exclusivamente. No período analisado foram encontrados aproximadamente R$ 200,34 milhões em
`VENDA SC`, R$ 5,38 milhões em `VENDA PR`, R$ 3,03 milhões em `VENDAS ECOMMERCE` e R$ 2,47 milhões
em `VENDAS BEES`, entre outros movimentos. A equipe 46 é **E-COMMERCE**. EXTRA e E-COMMERCE devem
permanecer separadas. Os R$ 11 milhões mencionados não foram reproduzidos no intervalo consultado;
período e filtros precisam ser comparados antes de usar esse número.

### 2. De-para das equipes sem nome

- 10 — EXTRA
- 12 — GRAND CRU
- 29 — INDÚSTRIA E PROMOÇÕES
- 39 — TRADE
- 42 — COMERCIAL
- 46 — E-COMMERCE

Os nomes existem em `topsystem_bronze.equipe`. O “NÃO IDENTIFICADO” vinha do uso de uma dimensão
incompleta no relatório anterior.

### 3. Canal do pedido

`PEDIDO` não possui um campo específico e confiável de canal. O melhor indicador disponível é
`topsystem_silver.vendas.tipo_pedido`, com valores como `VENDAS ECOMMERCE`, `VENDAS BEES` e
`TELEVENDAS PR/SC`. Vendedor e equipe vêm de `funcionario_codigo` e `equipe_codigo`.
`FUNCIONARIOCLIFOR.CANAL` existe, mas os 32.098 registros conferidos estavam nulos. Portanto, canal
permanece pendente para metas e RTM e não deve ser inferido automaticamente.

### 4. Rota e dia de visita

Sim. A rota fica em `ROTACLIFOR`, ligada a `ROTA`. Dia/classificação vêm de
`ROTA.CLASSIFICACAOROTA → CLASSIFICACAOROTA.NOME`. As tabelas também existem no BigQuery como
`topsystem_bronze.rotaclifor`, `rota` e `classificacaorota`.

### 5. Custo total e margem da Diretoria

R1 calcula custo total como `vendas.valor_custo × quantidade`, destinado a representar
`VIEW_ITEMPEDIDO.VALORCUSTO × quantidade`. A view também contém `TOTALVALORCUSTO` e `MARGEMBRUTA`.
Não é possível afirmar igualdade literal sem conciliação; recomenda-se comparar o cálculo com
`VIEW_ITEMPEDIDO.TOTALVALORCUSTO`, especialmente por arredondamento. A entrega fornece custo total,
e a Diretoria calcula a margem como `(venda - custo) / venda`.

### 6. Verbas, rebates e sell-out

Não foi identificada no catálogo consultado do Top ou BigQuery uma tabela estruturada específica
para verba, rebate ou sell-out. Bonificações aparecem como movimentos/pedidos e permanecem na base.
As demais verbas dependem de fonte complementar ou controle externo; a margem real por indústria
não deve ser ampliada além de Campari/VCT sem essa fonte.

### 7. Volume da R1

No intervalo de 12 meses de 01/12/2025 a 30/11/2026, já com as regras finais, R1 gerou **1.382.954
linhas**. O volume mensal variou de 104.616 a 141.055 linhas. A entrega foi corretamente dividida
por mês. No pacote histórico completo, R1 possui 36 arquivos e 4.069.562 linhas, de janeiro de 2024
até 10 de dezembro de 2026.

### 8. Consultas salvas, views e automação

- R1 e R2 possuem SQLs compartilhadas no BigQuery.
- A SQL compartilhada `r4 Everson` corresponde ao relatório final R4.
- R3 oficial consulta Firebird. A SQL auxiliar do BigQuery é parcial, pois `SETOR` não está replicada
  e a filial é derivada do cargo; ela retornou 49 profissionais contra 146 no Firebird.
- Salvar uma consulta ou criar uma view não configura atualização automática. Atualização mensal ou
  diária exigirá **Scheduled Queries**, destino persistente, permissões e monitoramento. Essa
  automação ainda não foi configurada.

## Anexo B — Conferência final

| Item | Situação final |
|---|---|
| Numeração R1, R2, R3, R4 e R9 | OK |
| Filiais 3–9 nos cinco relatórios | OK |
| Filiais 1, 2, 10 e outras excluídas | OK |
| Equipe 10 = EXTRA | OK |
| R1 sem tipo 48 e sem margem calculada | OK |
| R1 com venda líquida e custo total | OK |
| R2 com uma linha por cliente | OK; vínculos múltiplos consolidados |
| R2 com ativos e inativos | OK |
| R3 com posição atual | OK para os dados disponíveis no Firebird |
| R3 com vínculo, admissão, desligamento, vagas e histórico | Pendente de fonte auditável |
| R4 baseado em `r4 Everson` | OK |
| R4 somente com CFOPs de venda | OK |
| R4 com bonificações e sem devoluções | OK, conforme validação do Kewin |
| R9 por perfil/tabela de preço | OK |
| R9 normalizado para 750 ml | OK quando o volume está explícito |
| Histórico desde 01/01/2024 | R1/R4 completos; R3 pendente de fonte |
| Canal do pedido | Pendente de campo confiável |
| CSV UTF-8, `;`, decimal com vírgula | OK |
| Arquivos de regras em CSV | OK para R1, R2, R3, R4 e R9 |
| Atualização automática em 2027 | Não configurada |
| Pasta para repasse | Pronta; envio continua manual |

Responsável da T.I.: **TI**. O prazo de 04/12/2026 pertence ao documento original e já passou.
R5–R8 não foram definidos na solicitação recebida.

## Anexo C — Resumo dos arquivos para envio

- R1: 36 arquivos mensais (`202401` a `202612`, sendo dezembro de 2026 parcial) e regras;
- R2: posição atual com 82.014 clientes e regras;
- R3: 146 vendedores, histórico vazio documentado e regras;
- R4: 36 arquivos mensais (`202401` a `202612`, sendo dezembro de 2026 parcial) e regras;
- R9: catálogo de 61 tabelas, 61 arquivos de produtos por perfil e regras;
- `MANIFESTO.csv`: origem, linhas, tamanho e SHA-256.

Validação: 143 CSVs, 5.373.814 linhas registradas, aproximadamente 404 MB, nenhum arquivo faltante,
nenhuma divergência de hash, UTF-8 com BOM, separador `;`, decimal com vírgula, datas `AAAA-MM-DD`,
códigos como texto e 38 testes aprovados. A pasta é ignorada pelo Git e os dados não são publicados
na imagem ou no container.
