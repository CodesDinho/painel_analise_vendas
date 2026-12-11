from datetime import date
from io import BytesIO
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

import pandas as pd
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analises_extras.registro import RELATORIOS_DIRETORIA
from analises_extras.escopo_relatorios_diretoria import RELATORIOS
from analises_extras.relatorios_everson.consultas import (
    SQL_CADASTRO_CLIENTES, SQL_PEDIDOS_CLIENTE_MES, SQL_VENDAS_CLIENTE_PRODUTO_MES,
)
from analises_extras.relatorios_everson.exportacoes import exportar_excel
from analises_extras.relatorios_everson import exportacoes
from analises_extras.relatorios_everson.csv_exportacoes import csv_texto, gerar_zip_csv
from analises_extras.relatorios_everson.pagina import CONFIGURACOES
from analises_extras.relatorios_everson.produtos_complemento import (
    SQL_PRODUTOS, SQL_TABELA_CLIENTE, SQL_TABELAS_PRECO,
    extrair_volume_ml, preparar_produtos,
)


class RelatoriosEversonTest(unittest.TestCase):
    def test_escopo_consolidado_exibe_numeracao_final_e_governanca(self):
        self.assertEqual([item["ID"] for item in RELATORIOS], ["R1", "R2", "R3", "R4", "R9"])
        for item in RELATORIOS:
            self.assertIn("Responsável T.I.", item)
            self.assertIn("Status", item)
            self.assertIn("Data de entrega", item)

    def test_menu_mantem_numeracao_solicitada_e_reserva_r9(self):
        titulos = [item.titulo for item in RELATORIOS_DIRETORIA]
        self.assertIn("1 Vendas por cliente × produto × mês", titulos)
        self.assertIn("2 Cadastro de clientes", titulos)
        self.assertIn("R3 · Vendedores e carteira", titulos)
        self.assertIn("R4 · Pedidos por cliente × mês", titulos)
        self.assertIn("9 Cadastro de produtos (complemento)", titulos)

    def test_consultas_transacionais_limitam_periodo_no_bigquery(self):
        for consulta in (SQL_VENDAS_CLIENTE_PRODUTO_MES, SQL_PEDIDOS_CLIENTE_MES):
            self.assertIn("@data_inicio", consulta)
            self.assertIn("@data_fim", consulta)
        self.assertNotIn("@data_inicio", SQL_CADASTRO_CLIENTES)

    def test_r1_aplica_filiais_tipo_48_e_entrega_somente_custo(self):
        self.assertIn("IN (3, 4, 5, 6, 7, 8, 9)", SQL_VENDAS_CLIENTE_PRODUTO_MES)
        self.assertIn("<> 48", SQL_VENDAS_CLIENTE_PRODUTO_MES)
        trecho_final = SQL_VENDAS_CLIENTE_PRODUTO_MES.split("FROM base", 1)[0].rsplit(
            "SELECT", 1,
        )[-1]
        self.assertIn("AS custo_total", trecho_final)
        self.assertNotIn("AS margem_bruta", trecho_final)
        self.assertNotIn("AS percentual_margem", trecho_final)

    def test_r2_e_r3_aplicam_as_mesmas_filiais_ativas(self):
        filiais = "IN (3, 4, 5, 6, 7, 8, 9)"
        self.assertIn(filiais, SQL_CADASTRO_CLIENTES)
        self.assertIn(filiais, SQL_PEDIDOS_CLIENTE_MES)
        self.assertIn("GROUP BY fc.clifor", SQL_CADASTRO_CLIENTES)
        self.assertIn("STRING_AGG(DISTINCT CAST(fc.funcionario AS STRING)", SQL_CADASTRO_CLIENTES)

    def test_regras_principais_das_consultas_foram_preservadas(self):
        self.assertIn("vendasEboni", SQL_VENDAS_CLIENTE_PRODUTO_MES)
        self.assertIn("ROUND(SUM(venda_liquida), 2) AS venda_liquida", SQL_VENDAS_CLIENTE_PRODUTO_MES)
        self.assertIn("ROUND(SUM(custo_total), 2) AS custo_total", SQL_VENDAS_CLIENTE_PRODUTO_MES)
        self.assertIn("COUNT(DISTINCT ativo) = 1", SQL_CADASTRO_CLIENTES)
        self.assertIn("WHERE cl.tipo = 1", SQL_CADASTRO_CLIENTES)
        self.assertIn("p.cancelado <> 'S'", SQL_PEDIDOS_CLIENTE_MES)
        self.assertIn("p.tipo_pedido <> 48", SQL_PEDIDOS_CLIENTE_MES)
        self.assertNotIn("p.tipo_pedido <> 2", SQL_PEDIDOS_CLIENTE_MES)
        self.assertIn("HAVING SUM(valor_total) > 0", SQL_PEDIDOS_CLIENTE_MES)

    def test_exportacao_generica_cria_resumo_e_dados(self):
        dados = pd.DataFrame({"codigo_cliente": ["1"], "valor": [10.5]})
        conteudo = exportar_excel(
            dados, "Relatório de teste", "01/01/2026 a 31/01/2026",
        )
        workbook = load_workbook(BytesIO(conteudo), read_only=True, data_only=True)
        self.assertEqual(workbook.sheetnames, ["Resumo", "Dados"])
        self.assertEqual(workbook["Resumo"]["B3"].value, 1)

    def test_csv_atende_separador_decimal_data_codigo_e_regras(self):
        dados = pd.DataFrame({
            "codigo_cliente": [123.0], "data_pedido": [date(2026, 12, 10)],
            "valor": [10.5], "ano": [2026], "mes": [12],
        })
        texto = csv_texto(dados)
        self.assertIn("codigo_cliente;data_pedido;valor;ano;mes", texto)
        self.assertIn("123;2026-12-10;10,5;2026;12", texto)
        pacote = gerar_zip_csv(dados, "R1_vendas", ("Regra",), separar_por_mes=True)
        with ZipFile(BytesIO(pacote)) as arquivo:
            self.assertEqual(
                sorted(arquivo.namelist()),
                ["R1_vendas_202612.csv", "R1_vendas_regras.csv"],
            )

    def test_r3_documenta_cfop_de_venda_e_exclusao_de_devolucoes(self):
        regras = CONFIGURACOES["pedidos_cliente_mes"].regras
        self.assertTrue(any("CFOPs" in regra for regra in regras))
        self.assertTrue(any("Devoluções não entram" in regra for regra in regras))
        conteudo = exportar_excel(
            pd.DataFrame({"codigo_cliente": ["1"]}), "R4", "01/2026", regras,
        )
        workbook = load_workbook(BytesIO(conteudo), read_only=True, data_only=True)
        self.assertIn("Regras aplicadas", workbook.sheetnames)

    def test_exportacao_divide_volume_acima_do_limite_da_aba(self):
        limite_original = exportacoes.MAX_LINHAS_POR_ABA
        exportacoes.MAX_LINHAS_POR_ABA = 2
        try:
            conteudo = exportar_excel(
                pd.DataFrame({"codigo_cliente": ["1", "2", "3"]}),
                "Teste", "Período",
            )
        finally:
            exportacoes.MAX_LINHAS_POR_ABA = limite_original
        workbook = load_workbook(BytesIO(conteudo), read_only=True)
        self.assertEqual(workbook.sheetnames, ["Resumo", "Dados", "Dados 2"])

    def test_r9_extrai_volume_explicito_e_normaliza_preco(self):
        self.assertEqual(extrair_volume_ml("CAMPARI 998ML"), 998)
        self.assertEqual(extrair_volume_ml("VINHO 1,5 L"), 1500)
        self.assertIsNone(extrair_volume_ml("PRODUTO SEM VOLUME"))
        dados = pd.DataFrame([{
            "codigo_produto": 9636, "descricao": "CAMPARI 998ML",
            "codigo_fornecedor_principal": 80047, "unidades_por_caixa": 12,
            "situacao": "ATIVO", "preco_tabela": 52.9,
            "data_cadastro": date(2024, 1, 4), "codigo_tabela_preco": 401,
            "nome_tabela_preco": "TABELA A VISTA", "filial_tabela_preco": 4,
        }])
        resultado = preparar_produtos(dados).iloc[0]
        self.assertEqual(resultado["volume_ml"], 998)
        self.assertEqual(resultado["origem_volume"], "DESCRIÇÃO")
        self.assertEqual(resultado["preco_750ml"], 39.75)

    def test_r9_mantem_uma_linha_por_produto_e_preco_do_perfil(self):
        self.assertIn("P.CLIFOR AS CODIGO_FORNECEDOR_PRINCIPAL", SQL_PRODUTOS)
        self.assertIn("P.QTDECOMPRA AS UNIDADES_POR_CAIXA", SQL_PRODUTOS)
        self.assertIn("IT.TABELAPRECO = TP.CODIGO", SQL_PRODUTOS)
        self.assertIn("TP.FILIAL AS FILIAL_TABELA_PRECO", SQL_PRODUTOS)
        self.assertIn("FILIAL IN (3, 4, 5, 6, 7, 8, 9)", SQL_TABELAS_PRECO)
        self.assertIn("TP.FILIAL IN (3, 4, 5, 6, 7, 8, 9)", SQL_TABELA_CLIENTE)


if __name__ == "__main__":
    unittest.main()
