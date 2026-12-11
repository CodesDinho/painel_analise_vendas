from datetime import date
from io import BytesIO
from pathlib import Path
import sys
import unittest

import pandas as pd
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analises_extras.registro import ANALISES_EXTRAS, RELATORIOS_DIRETORIA, obter_analise_extra
from analises_extras.vendedores_carteira.calculos import (
    filtrar_posicao, historico_indisponivel, inicio_periodo_por_meses,
    normalizar_posicao_atual, preparar_entrega_r3,
)
from analises_extras.vendedores_carteira.consultas import SQL_POSICAO_ATUAL
from analises_extras.vendedores_carteira.exportacoes import exportar_vendedores_carteira


class VendedoresCarteiraTest(unittest.TestCase):
    def setUp(self):
        self.brutos = pd.DataFrame([
            {
                "codigo_vendedor": 2051, "nome": "João Exemplo",
                "cargo_origem": "VENDEDOR FILIAL 4", "vinculo": None,
                "codigo_equipe": 1, "nome_equipe": "MC PILS",
                "codigo_coordenador": 1890, "nome_coordenador": "Coord",
                "codigo_gerente": 1001, "nome_gerente": "Gerente", "filial": 4,
                "data_admissao": date(2023, 2, 1), "data_desligamento": None,
                "data_cadastro_top": date(2023, 2, 1),
                "numero_rotas": 5, "numero_clientes_carteira": 182,
            },
            {
                "codigo_vendedor": 2052, "nome": "Maria Exemplo",
                "cargo_origem": "SUPERVISOR", "vinculo": None,
                "codigo_equipe": 2, "nome_equipe": "MC BAGGIO",
                "codigo_coordenador": None, "nome_coordenador": None,
                "codigo_gerente": 1001, "nome_gerente": "Gerente", "filial": 4,
                "data_admissao": date(2022, 1, 1), "data_desligamento": None,
                "data_cadastro_top": date(2022, 1, 1),
                "numero_rotas": 0, "numero_clientes_carteira": 10,
            },
        ])

    def test_menu_diretoria_separa_central_das_analises_extras(self):
        self.assertFalse(any(item.chave == "relatorio_vendas_diretoria" for item in ANALISES_EXTRAS))
        self.assertEqual(
            [item.chave for item in RELATORIOS_DIRETORIA[:2]],
            ["escopo_relatorios_diretoria", "relatorio_vendas_diretoria"],
        )
        self.assertIsNotNone(obter_analise_extra("14. Vendedores e carteira — Diretoria"))

    def test_sql_consulta_hierarquia_rotas_e_clientes_ativos(self):
        for trecho in (
            "F.SUPERVISOR", "E.GERENTE", "COUNT(DISTINCT CODIGO)",
            "COUNT(DISTINCT FC.CLIFOR)", "COALESCE(CL.ATIVO, 'S') = 'S'",
        ):
            self.assertIn(trecho, SQL_POSICAO_ATUAL)
        self.assertIn("S.FILIAL IN (3, 4, 5, 6, 7, 8, 9)", SQL_POSICAO_ATUAL)
        self.assertIn("F.DATA AS DATA_CADASTRO_TOP", SQL_POSICAO_ATUAL)
        self.assertIn("CAST(NULL AS DATE) AS DATA_ADMISSAO", SQL_POSICAO_ATUAL)

    def test_normalizacao_e_filtros(self):
        dados = normalizar_posicao_atual(self.brutos)
        self.assertEqual(dados["cargo"].tolist(), ["VENDEDOR", "COORDENADOR"])
        self.assertEqual(dados.iloc[0]["vinculo"], "NÃO DISPONÍVEL NO TOP")
        filtrados = filtrar_posicao(dados, busca="maria", equipes=[2], cargos=["COORDENADOR"])
        self.assertEqual(filtrados["codigo_vendedor"].tolist(), [2052])
        entrega = preparar_entrega_r3(dados)
        self.assertIn("equipe_codigo_nome", entrega.columns)
        self.assertEqual(entrega.iloc[0]["equipe_codigo_nome"], "1 · MC PILS")
        self.assertNotIn("cargo_origem", entrega.columns)

    def test_periodo_maximo_e_exportacao(self):
        self.assertEqual(inicio_periodo_por_meses(date(2026, 12, 11), 12), date(2026, 1, 1))
        with self.assertRaises(ValueError):
            inicio_periodo_por_meses(date(2026, 12, 11), 24)
        dados = normalizar_posicao_atual(self.brutos)
        conteudo = exportar_vendedores_carteira(
            dados, historico_indisponivel(), date(2026, 1, 1), date(2026, 12, 11),
        )
        workbook = load_workbook(BytesIO(conteudo), read_only=True)
        self.assertEqual(workbook.sheetnames, ["Posição atual", "Histórico de equipes", "Escopo"])


if __name__ == "__main__":
    unittest.main()
