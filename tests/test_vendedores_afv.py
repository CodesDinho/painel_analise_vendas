from io import BytesIO
from pathlib import Path
import sys
import unittest

import pandas as pd
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analises_extras.vendedores_afv.calculos import filtrar_vendedores, normalizar_vendedores
from analises_extras.vendedores_afv.consultas import EQUIPES_EXCLUIDAS, SQL_VENDEDORES_AFV
from analises_extras.vendedores_afv.exportacoes import exportar_vendedores_excel


class VendedoresAfvTest(unittest.TestCase):
    def setUp(self):
        self.dados = normalizar_vendedores(pd.DataFrame([
            {
                "codigo_vendedor": 1, "nome_completo": "Vendedor Um", "id_equipe": 1,
                "nome_equipe": "Equipe A", "id_configuracao_afv": 10,
                "filial_configuracao_afv": 3, "limitar_qtd_pedido_enviar": "35",
            },
            {
                "codigo_vendedor": 2, "nome_completo": "Vendedor Dois", "id_equipe": 2,
                "nome_equipe": "Equipe B", "id_configuracao_afv": None,
                "filial_configuracao_afv": None, "limitar_qtd_pedido_enviar": None,
            },
            {
                "codigo_vendedor": 3, "nome_completo": "Outro", "id_equipe": 1,
                "nome_equipe": "Equipe A", "id_configuracao_afv": 11,
                "filial_configuracao_afv": 4, "limitar_qtd_pedido_enviar": "2",
            },
        ]))

    def test_sql_aplica_regras_e_equipes_excluidas(self):
        self.assertIn("COALESCE(f.ATIVO, 'S') = 'S'", SQL_VENDEDORES_AFV)
        self.assertIn("COALESCE(f.EXPORTAR, 'N') = 'S'", SQL_VENDEDORES_AFV)
        for equipe in EQUIPES_EXCLUIDAS:
            self.assertIn(str(equipe), SQL_VENDEDORES_AFV)

    def test_quantidade_e_numerica_e_ordenada_decrescente(self):
        resultado = filtrar_vendedores(self.dados)
        self.assertEqual(str(resultado["limitar_qtd_pedido_enviar"].dtype), "Int64")
        self.assertEqual(resultado.iloc[0]["limitar_qtd_pedido_enviar"], 35)

    def test_filtros_por_busca_equipe_e_situacao(self):
        resultado = filtrar_vendedores(
            self.dados, busca="um", equipes=[1], situacoes=["CONFIGURADO"],
        )
        self.assertEqual(resultado["codigo_vendedor"].tolist(), [1])

    def test_excel_preserva_quantidade_como_numero(self):
        workbook = load_workbook(BytesIO(exportar_vendedores_excel(self.dados)), data_only=True)
        planilha = workbook["Vendedores ativos"]
        cabecalhos = [celula.value for celula in planilha[1]]
        coluna = cabecalhos.index("Limitar qtd pedido enviar") + 1
        valores = [planilha.cell(linha, coluna).value for linha in range(2, planilha.max_row + 1)]
        self.assertIn(35, valores)
        self.assertIsInstance(valores[0], int)


if __name__ == "__main__":
    unittest.main()
