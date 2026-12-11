from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from .calculos import (
    calcular_resumo, data_limite_disponivel, periodo_por_meses,
    paginar_dataframe, quantidade_meses, validar_periodo, validar_periodo_autorizado,
)
from .consultas import consultar_relatorio
from .exportacoes import exportar_excel


@st.cache_data(ttl=3600, show_spinner=False)
def _carregar(inicio: date, fim: date, incluir_tipo_48: bool) -> pd.DataFrame:
    return consultar_relatorio(inicio, fim, incluir_tipo_48)


def _moeda(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _filtro_dimensao(
    container, dados: pd.DataFrame, coluna_codigo: str, coluna_nome: str, rotulo: str, chave: str,
) -> list[int]:
    catalogo = (
        dados[[coluna_codigo, coluna_nome]].dropna(subset=[coluna_codigo])
        .drop_duplicates(subset=[coluna_codigo]).sort_values(coluna_codigo)
    )
    nomes = dict(zip(catalogo[coluna_codigo].astype(int), catalogo[coluna_nome].astype(str)))
    opcoes = list(nomes)
    return container.multiselect(
        rotulo, opcoes, format_func=lambda codigo: f"{codigo} — {nomes.get(codigo, 'NÃO IDENTIFICADO')}",
        key=chave,
    )


def _atualizar_datas_do_periodo() -> None:
    meses = st.session_state["rvd_meses_autorizados"]
    inicio, fim = periodo_por_meses(date.today(), meses)
    st.session_state["rvd_data_inicio"] = inicio
    st.session_state["rvd_data_fim"] = fim


def render_relatorio_vendas_diretoria() -> None:
    st.title("Relatório de vendas — Diretoria")
    st.caption("Escolha e autorize o volume antes de consultar o BigQuery e preparar o Excel.")
    tempos = {
        1: "consulta ~7 s; Excel ~6 s; total ~13 s",
        3: "consulta ~7 s; Excel ~20 s; total ~27 s",
        6: "consulta ~8 s; Excel ~52 s; total ~60 s",
        12: "consulta ~9 s; Excel ~95 s; total ~104 s",
    }
    if "rvd_meses_autorizados" not in st.session_state:
        st.session_state["rvd_meses_autorizados"] = 1
    if "rvd_data_inicio" not in st.session_state or "rvd_data_fim" not in st.session_state:
        _atualizar_datas_do_periodo()
    p1, p2, p3 = st.columns([1.25, 1.8, 3.6])
    p1.markdown("<div style='padding-top:.45rem'><b>Qual período você autoriza gerar?</b></div>",
                unsafe_allow_html=True)
    meses = p2.radio(
        "Período autorizado",
        options=[1, 3, 6, 12], horizontal=True,
        format_func=lambda valor: f"{valor} {'mês' if valor == 1 else 'meses'}",
        key="rvd_meses_autorizados",
        on_change=_atualizar_datas_do_periodo,
        label_visibility="collapsed",
    )
    p3.markdown(
        "<div style='padding-top:.55rem;font-size:.78rem;color:#667085;white-space:nowrap;"
        "overflow-x:auto'>Tempos médios — 1 mês: ~13 s &nbsp;|&nbsp; 3 meses: ~27 s &nbsp;|&nbsp; "
        "6 meses: ~60 s &nbsp;|&nbsp; 12 meses: ~104 s</div>",
        unsafe_allow_html=True,
    )
    d1, d2, d3, d4 = st.columns([1, 1, 1.05, 1.35])
    inicio = d1.date_input(
        "Data inicial", key="rvd_data_inicio", max_value=data_limite_disponivel(date.today()),
        format="DD/MM/YYYY",
    )
    fim = d2.date_input(
        "Data final", key="rvd_data_fim", max_value=data_limite_disponivel(date.today()),
        format="DD/MM/YYYY",
    )
    d3.markdown("<div style='height:1.55rem'></div>", unsafe_allow_html=True)
    incluir_tipo_48 = d3.checkbox(
        "Incluir pedidos tipo 48",
        value=False,
        key="rvd_incluir_tipo_48",
        help="Desmarcado por padrão. A inclusão pode afetar a leitura da margem bruta.",
    )
    meses_solicitados = quantidade_meses(inicio, fim)
    d4.markdown(
        f"""
        <div style="margin-top:1.75rem;padding:.55rem .75rem;background:#e8f1fb;
                    border-radius:.4rem;line-height:1.25">
        <small><b>Período que será consultado</b><br>
        {inicio:%d/%m/%Y} a {fim:%d/%m/%Y}<br>
        {meses_solicitados} mês(es) de {meses} autorizado(s)</small>
        </div>
        """,
        unsafe_allow_html=True,
    )
    erro = validar_periodo(inicio, fim, date.today()) or validar_periodo_autorizado(
        inicio, fim, meses,
    )
    if erro:
        st.error(erro)
        return
    if incluir_tipo_48:
        st.warning("Pedidos tipo 48 serão incluídos por escolha do usuário e podem afetar a margem.")
    with st.expander("Regras e escopo aplicados ao relatório", expanded=False):
        st.markdown(
            f"""
            <div style="line-height:1.35">
            <div style="background:#C6E0B4;padding:7px;border-radius:5px;margin-bottom:5px">
            <b>Confirmado — Venda Líquida:</b> corresponde ao <code>valor_total</code>.</div>
            <div style="background:#C6E0B4;padding:7px;border-radius:5px;margin-bottom:5px">
            <b>Confirmado — Margem Bruta (%):</b> campo identificado em
            <code>VIEW_ITEMPEDIDO.MARGEMBRUTA</code>. Todas as filiais ativas usam custo bruto;
            o agregado aplica <code>((SUM(venda) / SUM(custo total)) - 1) × 100</code>.
            Para a VCT, a distorção conhecida causada pelas verbas é aceita e o relatório deve ser
            enviado assim.</div>
            <div style="background:#C6E0B4;padding:7px;border-radius:5px;margin-bottom:5px">
            <b>Confirmado — Bonificações:</b> permanecem na base e reduzem a margem conforme
            valor e custo registrados.</div>
            <div style="background:#C6E0B4;padding:7px;border-radius:5px;margin-bottom:5px">
            <b>Confirmado — Devoluções:</b> não entram; a origem considerada contém somente vendas.</div>
            <div style="background:#D9E1F2;padding:7px;border-radius:5px;margin-bottom:5px">
            <b>Informativo — Impostos:</b> não há dedução ou tratamento adicional.</div>
            <div style="background:{'#F4CCCC' if incluir_tipo_48 else '#C6E0B4'};padding:7px;border-radius:5px">
            <b>{'Alerta' if incluir_tipo_48 else 'Confirmado'} — Pedidos tipo 48:</b>
            {'incluídos por escolha do usuário; podem afetar a margem.' if incluir_tipo_48 else 'excluídos por padrão para não afetar a margem real.'}
            </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    autorizado = True
    if meses >= 6:
        autorizado = st.checkbox(
            f"Autorizo gerar {meses} meses, ciente do tempo médio total de {tempos[meses].split('total ~')[1]}",
            key=f"rvd_confirmacao_volume_{meses}",
        )
    acao1, acao2 = st.columns([1, 2.4])
    gerar = acao1.button(
        "Gerar relatório autorizado", type="primary", key="rvd_gerar",
        disabled=not autorizado, use_container_width=True,
    )
    if gerar:
        try:
            with st.spinner("Consultando e agregando os dados no BigQuery..."):
                st.session_state["rvd_dados"] = _carregar(inicio, fim, incluir_tipo_48)
                st.session_state["rvd_periodo"] = (inicio, fim, incluir_tipo_48)
        except Exception as exc:
            st.error(f"Não foi possível consultar o BigQuery: {exc}")
            return
    if st.session_state.get("rvd_periodo") != (inicio, fim, incluir_tipo_48):
        acao2.markdown(
            "<div style='padding:.55rem .75rem;background:#e8f1fb;border-radius:.4rem'>"
            "Selecione o período e clique em <b>Gerar relatório</b>.</div>",
            unsafe_allow_html=True,
        )
        return
    dados = st.session_state.get("rvd_dados")
    if dados is None:
        return
    if dados.empty:
        st.warning("Não foram encontrados dados no período selecionado.")
        return
    with st.expander("Filtros do relatório", expanded=True):
        f1, f2 = st.columns(2)
        filiais = _filtro_dimensao(f1, dados, "filial", "nome_filial", "Filial", "rvd_filiais")
        tipos = _filtro_dimensao(
            f2, dados, "tipo_estabelecimento", "nome_tipo_estabelecimento",
            "Tipo de estabelecimento", "rvd_tipos",
        )
        equipes = _filtro_dimensao(f1, dados, "equipe", "nome_equipe", "Equipe", "rvd_equipes")
        fornecedores = _filtro_dimensao(
            f2, dados, "fornecedor", "nome_fornecedor", "Fornecedor", "rvd_fornecedores",
        )
        produtos = _filtro_dimensao(f1, dados, "produto", "nome_produto", "Produto", "rvd_produtos")
    for coluna, selecionados in (
        ("filial", filiais), ("tipo_estabelecimento", tipos), ("equipe", equipes),
        ("fornecedor", fornecedores), ("produto", produtos),
    ):
        if selecionados:
            dados = dados[dados[coluna].isin(selecionados)]
    if dados.empty:
        st.warning("Nenhum registro atende aos filtros selecionados.")
        return
    resumo = calcular_resumo(dados)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Linhas agregadas", f"{resumo['linhas']:,}".replace(",", "."))
    m2.metric("Quantidade", f"{resumo['quantidade']:,.0f}".replace(",", "."))
    m3.metric("Venda líquida", _moeda(float(resumo["venda"])))
    m4.metric("Margem bruta (%)", f"{float(resumo['margem_pct']):,.2f}%".replace(",", "X").replace(".", ",").replace("X", "."))
    navegacao1, navegacao2, navegacao3 = st.columns([1, 1, 3])
    linhas_por_pagina = navegacao1.selectbox(
        "Linhas por página", options=[100, 250, 500, 1000], index=2,
        key="rvd_linhas_por_pagina",
    )
    total_paginas = max(1, (len(dados) + linhas_por_pagina - 1) // linhas_por_pagina)
    pagina_atual = min(int(st.session_state.get("rvd_pagina", 1)), total_paginas)
    if st.session_state.get("rvd_pagina") != pagina_atual:
        st.session_state["rvd_pagina"] = pagina_atual
    pagina = navegacao2.number_input(
        "Página", min_value=1, max_value=total_paginas, step=1, key="rvd_pagina",
    )
    dados_pagina, total_paginas = paginar_dataframe(dados, int(pagina), linhas_por_pagina)
    primeiro = (int(pagina) - 1) * linhas_por_pagina + 1
    ultimo = min(int(pagina) * linhas_por_pagina, len(dados))
    texto_paginacao = (
        f"Exibindo {primeiro:,}–{ultimo:,} de {len(dados):,} linhas "
        f"(página {int(pagina):,} de {total_paginas:,}). "
        "A exportação Excel inclui todo o resultado filtrado."
    ).replace(",", ".")
    navegacao3.caption(texto_paginacao)
    exibicao = dados_pagina.drop(
        columns=["nome_filial", "custo_total"], errors="ignore",
    ).rename(columns={
        "filial": "Filial", "mes": "Mês", "ano": "Ano",
        "tipo_estabelecimento": "Tipo Estab.",
        "nome_tipo_estabelecimento": "Nome Tipo Estabelecimento",
        "equipe": "Equipe", "nome_equipe": "Nome Equipe",
        "fornecedor": "Fornecedor", "nome_fornecedor": "Nome Fornecedor",
        "produto": "Produto", "nome_produto": "Nome Produto", "qtde": "Qtde",
        "venda_liquida": "Venda Líquida",
        "margem_bruta": "Margem Bruta (%)",
    })
    st.dataframe(
        exibicao, hide_index=True, use_container_width=True,
        column_config={
            "Qtde": st.column_config.NumberColumn(format="%.0f"),
            "Venda Líquida": st.column_config.NumberColumn(format="R$ %.2f"),
            "Margem Bruta (%)": st.column_config.NumberColumn(format="%.2f%%"),
        },
    )
    if st.button("Preparar exportação Excel", key="rvd_preparar_excel"):
        with st.spinner("Preparando o Excel..."):
            excel = exportar_excel(dados, incluir_tipo_48)
        st.download_button(
            "Baixar Excel detalhado", data=excel,
            file_name=(
                f"relatorio_vendas_diretoria_{inicio:%Y%m%d}_{fim:%Y%m%d}"
                f"{'_com_tipo48' if incluir_tipo_48 else ''}.xlsx"
            ),
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="rvd_download",
        )
