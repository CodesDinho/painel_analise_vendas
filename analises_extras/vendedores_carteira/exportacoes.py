from __future__ import annotations

from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from analises_extras.relatorios_everson.csv_exportacoes import csv_texto, dataframe_regras


def exportar_vendedores_carteira(
    posicao: pd.DataFrame, historico: pd.DataFrame, inicio_historico, fim_historico,
) -> bytes:
    saida = BytesIO()
    escopo = pd.DataFrame({
        "Item": ["Finalidade", "Grão", "Período solicitado", "Limitação da origem"],
        "Descrição": [
            "Meta por vendedor, coordenador e gerente; produtividade e tamanho das equipes",
            "1 linha por vendedor na posição atual; movimentações em aba separada",
            f"{inicio_historico:%d/%m/%Y} a {fim_historico:%d/%m/%Y}",
            "O Top System consultado não mantém fonte identificada de trocas de equipe, vínculo ou desligamento.",
        ],
    })
    with pd.ExcelWriter(saida, engine="openpyxl") as writer:
        posicao.to_excel(writer, sheet_name="Posição atual", index=False)
        historico.to_excel(writer, sheet_name="Histórico de equipes", index=False)
        escopo.to_excel(writer, sheet_name="Escopo", index=False)
        for planilha in writer.book.worksheets:
            planilha.freeze_panes = "A2"
            planilha.auto_filter.ref = planilha.dimensions
    return saida.getvalue()


def exportar_vendedores_csv(
    posicao: pd.DataFrame, historico: pd.DataFrame, regras: tuple[str, ...], data_referencia,
) -> bytes:
    saida = BytesIO()
    with ZipFile(saida, "w", ZIP_DEFLATED) as pacote:
        pacote.writestr(
            f"R3_vendedores_carteira_{data_referencia:%Y%m%d}.csv",
            "\ufeff" + csv_texto(posicao),
        )
        pacote.writestr(
            f"R3_historico_equipes_20240101_{data_referencia:%Y%m%d}.csv",
            "\ufeff" + csv_texto(historico),
        )
        pacote.writestr(
            "R3_vendedores_carteira_regras.csv",
            "\ufeff" + csv_texto(dataframe_regras(regras)),
        )
    return saida.getvalue()
