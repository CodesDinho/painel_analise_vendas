from __future__ import annotations

from io import BytesIO

import pandas as pd
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter


MAX_LINHAS_POR_ABA = 900_000


def _valor(valor):
    if pd.isna(valor):
        return None
    return valor.item() if hasattr(valor, "item") else valor


def exportar_excel(
    dados: pd.DataFrame, titulo: str, periodo: str, regras: tuple[str, ...] = (),
) -> bytes:
    arquivo = BytesIO()
    workbook = Workbook(write_only=True)
    resumo = workbook.create_sheet("Resumo")
    resumo.append(["Relatório", titulo])
    resumo.append(["Período", periodo])
    resumo.append(["Linhas", len(dados)])
    if regras:
        planilha_regras = workbook.create_sheet("Regras aplicadas")
        planilha_regras.append(["#", "Regra / legenda"])
        for indice, regra in enumerate(regras, start=1):
            planilha_regras.append([indice, regra])

    planilha = None
    linhas_na_aba = 0
    numero_aba = 0
    for linha in dados.itertuples(index=False, name=None):
        if planilha is None or linhas_na_aba >= MAX_LINHAS_POR_ABA:
            if planilha is not None and len(dados.columns):
                planilha.auto_filter.ref = (
                    f"A1:{get_column_letter(len(dados.columns))}{linhas_na_aba + 1}"
                )
            numero_aba += 1
            nome_aba = "Dados" if numero_aba == 1 else f"Dados {numero_aba}"
            planilha = workbook.create_sheet(nome_aba)
            planilha.freeze_panes = "A2"
            cabecalho = []
            for nome in dados.columns:
                celula = WriteOnlyCell(planilha, value=str(nome))
                celula.font = Font(bold=True)
                cabecalho.append(celula)
            planilha.append(cabecalho)
            linhas_na_aba = 0
        planilha.append([_valor(valor) for valor in linha])
        linhas_na_aba += 1
    if planilha is None:
        planilha = workbook.create_sheet("Dados")
        planilha.append(list(dados.columns))
    elif len(dados.columns):
        planilha.auto_filter.ref = (
            f"A1:{get_column_letter(len(dados.columns))}{linhas_na_aba + 1}"
        )
    workbook.save(arquivo)
    return arquivo.getvalue()
