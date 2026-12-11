from __future__ import annotations

from datetime import date

import pandas as pd

from conexoes import cliente_bigquery


SQL_VENDAS_CLIENTE_PRODUTO_MES = """
WITH base AS (
  SELECT
    EXTRACT(YEAR FROM v.pedido_data_emissao) AS ano,
    EXTRACT(MONTH FROM v.pedido_data_emissao) AS mes,
    CAST(v.pedido_filial AS INT64) AS filial,
    CAST(v.cliente_codigo AS STRING) AS codigo_cliente,
    cl.tipo_estabelecimento AS tipo_estabelecimento_codigo,
    CAST(v.equipe_codigo AS INT64) AS equipe_codigo,
    e.nome AS equipe_nome,
    CAST(v.funcionario_codigo AS STRING) AS codigo_vendedor,
    CAST(v.produto_codigo AS STRING) AS codigo_produto,
    CAST(v.produto_fornecedor_cod AS STRING) AS codigo_fornecedor,
    CAST(NULL AS STRING) AS canal_pedido,
    p.tipo_pedido AS tipo_movimento,
    CAST(tp.codigo AS INT64) AS tipo_pedido,
    v.quantidade AS quantidade,
    v.valor_total AS venda_liquida,
    v.valor_custo * v.quantidade AS custo_total
  FROM `dinho-dw.topsystem_silver.vendasEboni` v
  LEFT JOIN `dinho-dw.topsystem_bronze.pedido` p ON p.id = v.pedido_id
  LEFT JOIN `dinho-dw.topsystem_bronze.equipe` e ON e.codigo = v.equipe_codigo
  LEFT JOIN `dinho-dw.topsystem_bronze.clifor` cl ON cl.codigo = v.cliente_codigo
  LEFT JOIN `dinho-dw.topsystem_bronze.tipopedido` tp ON tp.nome = v.tipo_pedido
  WHERE DATE(v.pedido_data_emissao) BETWEEN @data_inicio AND @data_fim
    AND CAST(v.pedido_filial AS INT64) IN (3, 4, 5, 6, 7, 8, 9)
    AND COALESCE(CAST(tp.codigo AS INT64), -1) <> 48
)
SELECT
  ano, mes, filial, codigo_cliente, tipo_estabelecimento_codigo,
  equipe_codigo, equipe_nome, codigo_vendedor, codigo_produto,
  codigo_fornecedor, canal_pedido, tipo_movimento, tipo_pedido,
  SUM(quantidade) AS quantidade,
  ROUND(SUM(venda_liquida), 2) AS venda_liquida,
  ROUND(SUM(custo_total), 2) AS custo_total
FROM base
GROUP BY
  ano, mes, filial, codigo_cliente, tipo_estabelecimento_codigo,
  equipe_codigo, equipe_nome, codigo_vendedor, codigo_produto,
  codigo_fornecedor, canal_pedido, tipo_movimento, tipo_pedido
ORDER BY ano, mes, filial, equipe_codigo, codigo_cliente, codigo_produto
"""


SQL_CADASTRO_CLIENTES = """
WITH ultima_compra AS (
  SELECT cliente_codigo, MAX(pedido_data_emissao) AS data_ultima_compra
  FROM `dinho-dw.topsystem_silver.vendas`
  WHERE valor_total > 0
  GROUP BY cliente_codigo
), situacao_cliente AS (
  SELECT SAFE_CAST(codigo AS INT64) AS codigo,
    CASE WHEN COUNT(DISTINCT ativo) = 1 THEN MAX(ativo) ELSE NULL END AS ativo
  FROM `dinho-dw.topsystem_raw.CLIFOR`
  GROUP BY SAFE_CAST(codigo AS INT64)
), vendedor_cliente AS (
  SELECT fc.clifor AS cliente_codigo,
    STRING_AGG(DISTINCT CAST(fc.funcionario AS STRING), ' | '
      ORDER BY CAST(fc.funcionario AS STRING)) AS vendedor_codigo,
    STRING_AGG(DISTINCT CAST(f.equipe AS STRING), ' | '
      ORDER BY CAST(f.equipe AS STRING)) AS equipe_codigo
  FROM `dinho-dw.topsystem_bronze.funcionarioclifor` fc
  INNER JOIN `dinho-dw.topsystem_bronze.funcionario` f ON f.codigo = fc.funcionario
  WHERE f.ativo = 'S'
  GROUP BY fc.clifor
), rotas_cliente AS (
  SELECT rc.clifor AS cliente_codigo,
    STRING_AGG(DISTINCT CAST(rc.rota AS STRING), ' | ' ORDER BY CAST(rc.rota AS STRING)) AS rota_codigo,
    STRING_AGG(DISTINCT cr.nome, ' | ' ORDER BY cr.nome) AS dia_semana_rota
  FROM `dinho-dw.topsystem_bronze.rotaclifor` rc
  LEFT JOIN `dinho-dw.topsystem_bronze.rota` r ON r.codigo = rc.rota
  LEFT JOIN `dinho-dw.topsystem_bronze.classificacaorota` cr ON cr.codigo = r.classificacaorota
  GROUP BY rc.clifor
)
SELECT
  CAST(cl.codigo AS STRING) AS codigo_cliente,
  cl.nome AS razao_social,
  cl.fantasia AS nome_fantasia,
  cl.cnpj AS cnpj_cpf,
  CAST(cl.tipo_estabelecimento AS INT64) AS tipo_estabelecimento_codigo,
  te.nome AS tipo_estabelecimento_nome,
  cid.nome AS cidade,
  cid.estado AS uf,
  b.nome AS bairro,
  cl.cep AS cep,
  CAST(cl.filial AS INT64) AS filial_atendimento,
  vc.equipe_codigo AS equipe_codigo,
  vc.vendedor_codigo AS vendedor_codigo,
  rc.rota_codigo AS rota_codigo,
  rc.dia_semana_rota AS dia_semana_rota,
  CASE WHEN sc.ativo = 'N' THEN 'INATIVO'
       WHEN sc.ativo = 'S' THEN 'ATIVO' ELSE NULL END AS situacao,
  cl.data AS data_cadastro,
  uc.data_ultima_compra AS data_ultima_compra,
  cl.data_inativado AS data_inativacao,
  cl.condicao_pagamento AS condicao_pagamento,
  cl.forma_pagamento AS forma_pagamento,
  cl.limite_credito AS limite_credito
FROM `dinho-dw.topsystem_bronze.clifor` cl
LEFT JOIN `dinho-dw.topsystem_bronze.cidade` cid ON cid.codigo = cl.cidade
LEFT JOIN `dinho-dw.topsystem_bronze.bairro` b ON b.codigo = cl.bairro
LEFT JOIN `dinho-dw.topsystem_bronze.tipoestabelecimento` te ON te.codigo = cl.tipo_estabelecimento
LEFT JOIN ultima_compra uc ON uc.cliente_codigo = cl.codigo
LEFT JOIN vendedor_cliente vc ON vc.cliente_codigo = cl.codigo
LEFT JOIN rotas_cliente rc ON rc.cliente_codigo = cl.codigo
LEFT JOIN situacao_cliente sc ON sc.codigo = cl.codigo
WHERE cl.tipo = 1
  AND CAST(cl.filial AS INT64) IN (3, 4, 5, 6, 7, 8, 9)
ORDER BY cl.codigo
"""


SQL_PEDIDOS_CLIENTE_MES = """
WITH base AS (
  SELECT
    EXTRACT(YEAR FROM v.pedido_data_emissao) AS ano,
    EXTRACT(MONTH FROM v.pedido_data_emissao) AS mes,
    CAST(v.pedido_filial AS INT64) AS filial,
    CAST(v.cliente_codigo AS STRING) AS codigo_cliente,
    CAST(v.funcionario_codigo AS STRING) AS codigo_vendedor,
    CAST(NULL AS STRING) AS canal_pedido,
    v.pedido_id AS pedido_id,
    v.documento_fiscal AS documento_fiscal,
    v.produto_codigo AS produto_codigo,
    p.data_emissao AS data_pedido,
    v.valor_total AS valor_total
  FROM `dinho-dw.topsystem_silver.vendas` v
  INNER JOIN `dinho-dw.topsystem_bronze.pedido` p ON p.id = v.pedido_id
  WHERE p.tipo_pedido <> 48
    AND p.cancelado <> 'S'
    AND p.faturado = 'S'
    AND CAST(v.pedido_filial AS INT64) IN (3, 4, 5, 6, 7, 8, 9)
    AND DATE(v.pedido_data_emissao) BETWEEN @data_inicio AND @data_fim
), pedidos_validos AS (
  SELECT pedido_id FROM base GROUP BY pedido_id HAVING SUM(valor_total) > 0
), base_final AS (
  SELECT b.* FROM base b
  INNER JOIN pedidos_validos pv ON pv.pedido_id = b.pedido_id
)
SELECT
  ano, mes, filial, codigo_cliente, codigo_vendedor, canal_pedido,
  COUNT(DISTINCT pedido_id) AS quantidade_pedidos,
  COUNT(DISTINCT documento_fiscal) AS quantidade_notas,
  ROUND(SUM(valor_total), 2) AS valor_pedidos,
  COUNT(DISTINCT produto_codigo) AS quantidade_skus,
  MIN(data_pedido) AS data_primeiro_pedido,
  MAX(data_pedido) AS data_ultimo_pedido
FROM base_final
GROUP BY ano, mes, filial, codigo_cliente, codigo_vendedor, canal_pedido
ORDER BY ano, mes, filial, codigo_cliente, codigo_vendedor
"""


CONSULTAS = {
    "vendas_cliente_produto_mes": SQL_VENDAS_CLIENTE_PRODUTO_MES,
    "cadastro_clientes": SQL_CADASTRO_CLIENTES,
    "pedidos_cliente_mes": SQL_PEDIDOS_CLIENTE_MES,
}


def consultar(chave: str, inicio: date | None = None, fim: date | None = None) -> pd.DataFrame:
    from google.cloud import bigquery

    parametros = []
    if inicio is not None and fim is not None:
        parametros = [
            bigquery.ScalarQueryParameter("data_inicio", "DATE", inicio),
            bigquery.ScalarQueryParameter("data_fim", "DATE", fim),
        ]
    config = bigquery.QueryJobConfig(query_parameters=parametros)
    trabalho = cliente_bigquery().query(CONSULTAS[chave], job_config=config)
    resultado = trabalho.result()
    tipos_string = {
        campo.name: pd.StringDtype(storage="pyarrow")
        for campo in resultado.schema if campo.field_type == "STRING"
    }
    return resultado.to_dataframe(dtypes=tipos_string)
