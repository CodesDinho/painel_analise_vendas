from __future__ import annotations

from io import BytesIO
from typing import Iterable, Sequence

import pandas as pd
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .calculos import calcular_resumo


COLUNAS_EXCEL = {
    "filial": "Filial", "mes": "Mês", "ano": "Ano",
    "tipo_estabelecimento": "Tipo Estab.",
    "nome_tipo_estabelecimento": "Nome Tipo Estabelecimento",
    "equipe": "Equipe", "nome_equipe": "Nome Equipe",
    "fornecedor": "Fornecedor", "nome_fornecedor": "Nome Fornecedor",
    "produto": "Produto", "nome_produto": "Nome Produto", "qtde": "Qtde",
    "venda_liquida": "Venda Líquida", "margem_bruta": "Margem Bruta (%)",
}
VERDE = "C6E0B4"
CINZA = "D9E1F2"
VERMELHO = "F4CCCC"


def _valor_excel(valor):
    if pd.isna(valor):
        return None
    return valor.item() if hasattr(valor, "item") else valor


def _adicionar_planilha(
    workbook: Workbook,
    nome: str,
    cabecalhos: Sequence[str],
    linhas: Iterable[Sequence],
    *,
    formatos: dict[int, str] | None = None,
    cores_por_status: bool = False,
) -> None:
    """Grava uma planilha em streaming, sem manter as células na memória."""
    planilha = workbook.create_sheet(nome)
    planilha.freeze_panes = "A2"
    larguras = [max(12, len(str(titulo)) + 2) for titulo in cabecalhos]
    cabecalho = []
    for titulo in cabecalhos:
        celula = WriteOnlyCell(planilha, value=titulo)
        celula.font = Font(bold=True)
        celula.alignment = Alignment(horizontal="center")
        cabecalho.append(celula)
    planilha.append(cabecalho)

    total_linhas = 1
    for indice_linha, valores in enumerate(linhas, start=2):
        status = str(valores[0]) if cores_por_status and valores else ""
        cor = {"CONFIRMADO": VERDE, "INFORMATIVO": CINZA, "ALERTA": VERMELHO}.get(status)
        linha = []
        for indice_coluna, valor in enumerate(valores, start=1):
            valor = _valor_excel(valor)
            celula = WriteOnlyCell(planilha, value=valor)
            if formatos and indice_coluna in formatos:
                celula.number_format = formatos[indice_coluna]
            if cor:
                celula.fill = PatternFill("solid", fgColor=cor)
            linha.append(celula)
            if indice_linha <= 201:
                larguras[indice_coluna - 1] = min(
                    max(larguras[indice_coluna - 1], len(str(valor or "")) + 2), 45,
                )
        planilha.append(linha)
        total_linhas = indice_linha

    planilha.auto_filter.ref = f"A1:{get_column_letter(len(cabecalhos))}{total_linhas}"
    for indice, largura in enumerate(larguras, start=1):
        planilha.column_dimensions[get_column_letter(indice)].width = largura


def exportar_excel(dados: pd.DataFrame, incluir_tipo_48: bool = False) -> bytes:
    """Monta o Excel em modo streaming para suportar períodos anuais sem MemoryError."""
    arquivo = BytesIO()
    resumo = calcular_resumo(dados)
    resumo_linhas = [
        ("Linhas detalhadas", resumo["linhas"]),
        ("Quantidade", resumo["quantidade"]),
        ("Venda líquida", resumo["venda"]),
        ("Margem bruta (%)", resumo["margem_pct"]),
        ("Pedidos tipo 48", "INCLUÍDOS" if incluir_tipo_48 else "EXCLUÍDOS"),
    ]
    regras = [
        ("CONFIRMADO", "Venda Líquida", "Valor total é considerado venda líquida: SUM(valor_total)."),
        ("CONFIRMADO", "Margem Bruta",
         "Campo identificado: VIEW_ITEMPEDIDO.MARGEMBRUTA. Como todas as filiais ativas usam custo bruto, o agregado aplica ((SUM(venda) / SUM(custo total)) - 1) × 100. Para a VCT, a distorção conhecida causada pelas verbas é aceita e o relatório deve ser enviado assim."),
        ("CONFIRMADO", "Bonificações",
         "Permanecem na base e reduzem a margem conforme valor e custo registrados."),
        ("CONFIRMADO", "Devoluções",
         "Não entram no relatório; a origem considerada contém somente vendas."),
        ("INFORMATIVO", "Impostos", "Não há dedução ou tratamento adicional de impostos."),
        ("ALERTA" if incluir_tipo_48 else "CONFIRMADO", "Pedidos tipo 48",
         "Incluídos por escolha do usuário; podem afetar a leitura da margem."
         if incluir_tipo_48 else "Excluídos por padrão para não afetar a margem real."),
    ]

    workbook = Workbook(write_only=True)
    _adicionar_planilha(workbook, "Resumo", ("Indicador", "Valor"), resumo_linhas)
    colunas_origem = list(COLUNAS_EXCEL)
    indices = [dados.columns.get_loc(coluna) for coluna in colunas_origem]
    linhas_detalhe = (
        tuple(linha[indice] for indice in indices)
        for linha in dados.itertuples(index=False, name=None)
    )
    _adicionar_planilha(
        workbook, "Dados", tuple(COLUNAS_EXCEL.values()), linhas_detalhe,
        formatos={13: 'R$ #,##0.00', 14: '0.00"%"'},
    )
    _adicionar_planilha(
        workbook, "Regras_e_escopo", ("Status", "Tema", "Regra aplicada / observação"),
        regras, cores_por_status=True,
    )
    workbook.save(arquivo)
    return arquivo.getvalue()
