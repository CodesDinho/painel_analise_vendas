from __future__ import annotations

from io import BytesIO

import pandas as pd
from openpyxl.styles import Alignment, Font


COLUNAS_EXCEL = {
    "codigo_vendedor": "Código vendedor",
    "nome_completo": "Nome completo",
    "id_equipe": "ID equipe",
    "nome_equipe": "Nome equipe",
    "id_configuracao_afv": "ID configuração AFV",
    "filial_configuracao_afv": "Filial configuração AFV",
    "limitar_qtd_pedido_enviar": "Limitar qtd pedido enviar",
    "situacao_configuracao_afv": "Situação configuração AFV",
}


def exportar_vendedores_excel(dados: pd.DataFrame) -> bytes:
    arquivo = BytesIO()
    detalhe = dados.rename(columns=COLUNAS_EXCEL)[list(COLUNAS_EXCEL.values())]
    resumo = pd.DataFrame([
        ("Vendedores únicos", dados["codigo_vendedor"].nunique()),
        ("Linhas do relatório", len(dados)),
        ("Maior quantidade para envio", dados["limitar_qtd_pedido_enviar"].max()),
        ("Equipes excluídas", "10, 11, 29, 34, 35, 36, 37, 38, 39, 43, 44 e 46"),
        ("Critério", "Funcionário ativo e marcado para exportação"),
    ], columns=["Indicador", "Valor"])
    with pd.ExcelWriter(arquivo, engine="openpyxl") as writer:
        resumo.to_excel(writer, sheet_name="Resumo", index=False)
        detalhe.to_excel(writer, sheet_name="Vendedores ativos", index=False)
        for planilha in writer.book.worksheets:
            planilha.freeze_panes = "A2"
            planilha.auto_filter.ref = planilha.dimensions
            for celula in planilha[1]:
                celula.font = Font(bold=True)
                celula.alignment = Alignment(horizontal="center")
            for coluna in planilha.columns:
                letra = coluna[0].column_letter
                largura = min(max(len(str(c.value or "")) for c in coluna) + 2, 60)
                planilha.column_dimensions[letra].width = max(largura, 12)
    return arquivo.getvalue()
