from __future__ import annotations

import pandas as pd

from conexoes import cliente_firebird


EQUIPES_EXCLUIDAS = (10, 11, 29, 34, 35, 36, 37, 38, 39, 43, 44, 46)

SQL_VENDEDORES_AFV = """
SELECT
    f.CODIGO AS CODIGO_VENDEDOR,
    f.NOME AS NOME_COMPLETO,
    f.EQUIPE AS ID_EQUIPE,
    e.NOME AS NOME_EQUIPE,
    a.ID AS ID_CONFIGURACAO_AFV,
    a.FILIAL AS FILIAL_CONFIGURACAO_AFV,
    a.LIMITARQTDEPEDIDOENVIAR AS LIMITAR_QTD_PEDIDO_ENVIAR
FROM FUNCIONARIO f
LEFT JOIN EQUIPE e ON e.CODIGO = f.EQUIPE
LEFT JOIN CONFIGURARAFVFUNCIONARIO a ON a.FUNCIONARIO = f.CODIGO
WHERE COALESCE(f.ATIVO, 'S') = 'S'
  AND COALESCE(f.EXPORTAR, 'N') = 'S'
  AND COALESCE(f.EQUIPE, -1) NOT IN (10, 11, 29, 34, 35, 36, 37, 38, 39, 43, 44, 46)
ORDER BY f.CODIGO, a.FILIAL, a.ID
"""


def consultar_vendedores_afv() -> pd.DataFrame:
    """Consulta somente leitura dos vendedores ativos e da configuração AFV por filial."""
    conexao = cliente_firebird()
    try:
        cursor = conexao.cursor()
        cursor.execute(SQL_VENDEDORES_AFV)
        colunas = [item[0].lower() for item in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=colunas)
    finally:
        conexao.close()
