from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .pernod_reembolso import render_analise_pernod_reembolso
from .auditoria_combos import render_auditoria_combos
from .relatorio_vendas_diretoria import render_relatorio_vendas_diretoria
from .vendedores_afv import render_vendedores_afv
from .vendedores_carteira import render_vendedores_carteira
from .relatorios_everson import (
    render_cadastro_clientes, render_cadastro_produtos_complemento,
    render_pedidos_cliente_mes, render_vendas_cliente_produto_mes,
)
from .escopo_relatorios_diretoria import render_escopo_relatorios_diretoria


@dataclass(frozen=True)
class AnaliseExtra:
    """Contrato mínimo de uma análise acoplável ao painel."""

    chave: str
    titulo: str
    destino: str
    renderizar: Callable[[], None]


ANALISES_EXTRAS: tuple[AnaliseExtra, ...] = (
    AnaliseExtra(
        chave="pernod_reembolso",
        titulo="Análise Pernod Reembolso",
        destino="10. Análise Pernod Reembolso",
        renderizar=render_analise_pernod_reembolso,
    ),
    AnaliseExtra(
        chave="auditoria_combos",
        titulo="Auditoria de combos",
        destino="11. Auditoria de combos",
        renderizar=render_auditoria_combos,
    ),
    AnaliseExtra(
        chave="vendedores_afv",
        titulo="Vendedores ativos — Força de vendas",
        destino="13. Vendedores ativos — Força de vendas",
        renderizar=render_vendedores_afv,
    ),
)


RELATORIOS_DIRETORIA: tuple[AnaliseExtra, ...] = (
    AnaliseExtra(
        chave="escopo_relatorios_diretoria",
        titulo="Escopo consolidado",
        destino="19. Escopo consolidado — Diretoria",
        renderizar=render_escopo_relatorios_diretoria,
    ),
    AnaliseExtra(
        chave="relatorio_vendas_diretoria",
        titulo="Central de vendas",
        destino="12. Relatório de vendas — Diretoria",
        renderizar=render_relatorio_vendas_diretoria,
    ),
    AnaliseExtra(
        chave="vendedores_carteira",
        titulo="R3 · Vendedores e carteira",
        destino="14. Vendedores e carteira — Diretoria",
        renderizar=render_vendedores_carteira,
    ),
    AnaliseExtra(
        chave="vendas_cliente_produto_mes",
        titulo="1 Vendas por cliente × produto × mês",
        destino="15. Vendas por cliente × produto × mês — Diretoria",
        renderizar=render_vendas_cliente_produto_mes,
    ),
    AnaliseExtra(
        chave="cadastro_clientes",
        titulo="2 Cadastro de clientes",
        destino="16. Cadastro de clientes — Diretoria",
        renderizar=render_cadastro_clientes,
    ),
    AnaliseExtra(
        chave="pedidos_cliente_mes",
        titulo="R4 · Pedidos por cliente × mês",
        destino="17. Pedidos por cliente × mês — Diretoria",
        renderizar=render_pedidos_cliente_mes,
    ),
    AnaliseExtra(
        chave="cadastro_produtos_complemento",
        titulo="9 Cadastro de produtos (complemento)",
        destino="18. Cadastro de produtos (complemento) — Diretoria",
        renderizar=render_cadastro_produtos_complemento,
    ),
)


def obter_analise_extra(destino: str) -> AnaliseExtra | None:
    return next(
        (
            analise for analise in (*ANALISES_EXTRAS, *RELATORIOS_DIRETORIA)
            if analise.destino == destino
        ),
        None,
    )

