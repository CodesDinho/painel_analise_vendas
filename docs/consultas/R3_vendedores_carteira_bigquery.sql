-- R3 · Vendedores e carteira — posição atual disponível no BigQuery
--
-- Limitações confirmadas:
-- 1. vínculo CLT/PJ, data de admissão, desligamento, vagas abertas e histórico de
--    equipe não possuem fonte auditável identificada;
-- 2. topsystem_bronze.funcionario.data_cadastro é cadastro no Top, não admissão;
-- 3. SETOR não está replicada no BigQuery. A filial abaixo é derivada do texto do
--    cargo (ex.: VENDEDOR FILIAL 4). Para a filial oficial, use a consulta Firebird.

WITH cargo_funcionario_atual AS (
  SELECT
    SAFE_CAST(funcionario AS INT64) AS funcionario,
    SAFE_CAST(cargo AS INT64) AS cargo,
    SAFE_CAST(data AS DATE) AS data_cargo
  FROM `dinho-dw.topsystem_raw.CARGOFUNCIONARIO`
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY SAFE_CAST(funcionario AS INT64)
    ORDER BY SAFE_CAST(data AS DATE) DESC, _erathos_synced_at DESC
  ) = 1
),
cargos AS (
  SELECT SAFE_CAST(codigo AS INT64) AS codigo, nome
  FROM `dinho-dw.topsystem_raw.CARGO`
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY SAFE_CAST(codigo AS INT64) ORDER BY _erathos_synced_at DESC
  ) = 1
),
equipes AS (
  SELECT
    SAFE_CAST(codigo AS INT64) AS codigo,
    nome,
    SAFE_CAST(gerente AS INT64) AS gerente
  FROM `dinho-dw.topsystem_raw.EQUIPE`
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY SAFE_CAST(codigo AS INT64) ORDER BY _erathos_synced_at DESC
  ) = 1
),
clientes AS (
  SELECT SAFE_CAST(codigo AS INT64) AS codigo, ativo
  FROM `dinho-dw.topsystem_raw.CLIFOR`
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY SAFE_CAST(codigo AS INT64) ORDER BY _erathos_synced_at DESC
  ) = 1
),
rotas AS (
  SELECT funcionario, COUNT(DISTINCT codigo) AS numero_rotas
  FROM `dinho-dw.topsystem_bronze.rota`
  GROUP BY funcionario
),
carteira AS (
  SELECT fc.funcionario, COUNT(DISTINCT fc.clifor) AS numero_clientes_carteira
  FROM `dinho-dw.topsystem_bronze.funcionarioclifor` fc
  JOIN clientes cl ON cl.codigo = fc.clifor AND COALESCE(cl.ativo, 'S') = 'S'
  GROUP BY fc.funcionario
),
posicao AS (
  SELECT
    CAST(f.codigo AS STRING) AS codigo_vendedor,
    f.nome,
    CASE
      WHEN UPPER(c.nome) LIKE '%TELEVENDAS%' THEN 'TELEVENDAS'
      WHEN UPPER(c.nome) LIKE '%COORDENADOR%' OR UPPER(c.nome) LIKE '%SUPERVISOR%' THEN 'COORDENADOR'
      WHEN UPPER(c.nome) LIKE '%GERENTE%' THEN 'GERENTE'
      WHEN UPPER(c.nome) LIKE '%EMBAIXADOR%' THEN 'EMBAIXADOR'
      WHEN UPPER(c.nome) LIKE '%CONSULTOR%' THEN 'CONSULTOR'
      WHEN UPPER(c.nome) LIKE '%VENDEDOR%' THEN 'VENDEDOR'
      ELSE UPPER(c.nome)
    END AS cargo,
    CAST(NULL AS STRING) AS vinculo,
    CONCAT(CAST(f.equipe AS STRING), ' · ', COALESCE(e.nome, 'NÃO IDENTIFICADO')) AS equipe_codigo_nome,
    CAST(f.supervisor AS STRING) AS codigo_coordenador,
    CAST(e.gerente AS STRING) AS codigo_gerente,
    SAFE_CAST(REGEXP_EXTRACT(UPPER(c.nome), r'FILIAL\s*0*([0-9]+)') AS INT64) AS filial,
    CAST(NULL AS DATE) AS data_admissao,
    CAST(NULL AS DATE) AS data_desligamento,
    COALESCE(r.numero_rotas, 0) AS numero_rotas,
    COALESCE(ca.numero_clientes_carteira, 0) AS numero_clientes_carteira,
    f.data_cadastro AS data_cadastro_top,
    c.nome AS cargo_origem
  FROM `dinho-dw.topsystem_bronze.funcionario` f
  JOIN cargo_funcionario_atual cf ON cf.funcionario = f.codigo
  JOIN cargos c ON c.codigo = cf.cargo
  LEFT JOIN equipes e ON e.codigo = f.equipe
  LEFT JOIN rotas r ON r.funcionario = f.codigo
  LEFT JOIN carteira ca ON ca.funcionario = f.codigo
  WHERE COALESCE(f.ativo, 'S') = 'S'
    AND REGEXP_CONTAINS(
      UPPER(COALESCE(c.nome, '')),
      r'VENDEDOR|TELEVENDAS|SUPERVISOR|COORDENADOR|GERENTE|EMBAIXADOR|CONSULTOR'
    )
)
SELECT * EXCEPT (cargo_origem)
FROM posicao
WHERE filial IN (3, 4, 5, 6, 7, 8, 9)
ORDER BY SAFE_CAST(codigo_vendedor AS INT64);
