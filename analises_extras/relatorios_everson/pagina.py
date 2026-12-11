from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd
import streamlit as st

from analises_extras.relatorio_vendas_diretoria.calculos import paginar_dataframe, periodo_por_meses

from .consultas import consultar
from .csv_exportacoes import gerar_zip_csv
from .exportacoes import exportar_excel


@dataclass(frozen=True)
class ConfiguracaoRelatorio:
    chave: str
    titulo: str
    descricao: str
    periodico: bool
    filtros: tuple[str, ...]
    colunas_busca: tuple[str, ...]
    regras: tuple[str, ...] = ()


CONFIGURACOES = {
    "vendas_cliente_produto_mes": ConfiguracaoRelatorio(
        "vendas_cliente_produto_mes", "1 Vendas por cliente × produto × mês",
        "Vendas e custo total no grão cliente × produto × mês.", True,
        ("filial", "equipe_codigo", "codigo_fornecedor"),
        ("codigo_cliente", "codigo_vendedor", "codigo_produto"),
        (
            "Inclui somente as filiais ativas 3, 4, 5, 6, 7, 8 e 9; a filial 10 fica fora.",
            "Pedidos tipo 48 ficam explicitamente excluídos.",
            "Venda líquida corresponde à soma do valor total dos itens, sem tratamento adicional de impostos.",
            "Custo total corresponde à soma de valor_custo × quantidade.",
            "Margem e percentual de margem não são enviados; devem ser calculados como (venda − custo) ÷ venda.",
            "Todas as equipes são mantidas, inclusive a equipe 10, identificada como EXTRA.",
        ),
    ),
    "cadastro_clientes": ConfiguracaoRelatorio(
        "cadastro_clientes", "2 Cadastro de clientes",
        "Fotografia cadastral atual, carteira, rota, situação e última compra.", False,
        ("situacao", "uf", "filial_atendimento", "equipe_codigo"),
        ("codigo_cliente", "razao_social", "nome_fantasia", "cnpj_cpf", "cidade"),
        (
            "Inclui somente clientes das filiais de atendimento 3, 4, 5, 6, 7, 8 e 9.",
            "Filiais 1, 2, 10 e quaisquer outras ficam fora.",
            "Representa a posição cadastral atual; não é um relatório de movimentações.",
        ),
    ),
    "pedidos_cliente_mes": ConfiguracaoRelatorio(
        "pedidos_cliente_mes", "R4 · Pedidos por cliente × mês",
        "Pedidos faturados com valor comercial, consolidados por cliente e vendedor.", True,
        ("filial", "codigo_vendedor"), ("codigo_cliente",),
        (
            "A origem considera somente CFOPs classificados como venda, conforme validação do Kewin.",
            "Inclui somente movimentos das filiais 3, 4, 5, 6, 7, 8 e 9.",
            "Devoluções não entram neste relatório porque estão fora da fonte de vendas utilizada.",
            "Pedidos cancelados, não faturados, tipo 48 e integralmente zerados ficam fora.",
            "As quantidades de pedidos, notas e SKUs representam exclusivamente vendas faturadas válidas.",
        ),
    ),
}

PREFIXOS_CSV = {
    "vendas_cliente_produto_mes": "R1_vendas",
    "cadastro_clientes": "R2_clientes",
    "pedidos_cliente_mes": "R4_pedidos",
}


@st.cache_data(ttl=3600, show_spinner=False)
def _carregar_periodico(chave: str, inicio: date, fim: date) -> pd.DataFrame:
    return consultar(chave, inicio, fim)


@st.cache_data(ttl=3600, show_spinner=False)
def _carregar_cadastro(chave: str) -> pd.DataFrame:
    return consultar(chave)


def _limpar_excel(chave: str) -> None:
    st.session_state.pop(f"{chave}_excel", None)
    st.session_state.pop(f"{chave}_csv", None)


def _aplicar_filtros(dados: pd.DataFrame, config: ConfiguracaoRelatorio) -> pd.DataFrame:
    filtrados = dados
    with st.expander("Filtros", expanded=True):
        busca = st.text_input(
            "Pesquisar", key=f"{config.chave}_busca",
            on_change=_limpar_excel, args=(config.chave,),
        )
        if busca.strip():
            termo = busca.strip().casefold()
            mascara = pd.Series(False, index=filtrados.index)
            for coluna in config.colunas_busca:
                mascara |= filtrados[coluna].fillna("").astype(str).str.casefold().str.contains(
                    termo, regex=False,
                )
            filtrados = filtrados[mascara]
        colunas = st.columns(min(3, max(1, len(config.filtros))))
        for indice, coluna in enumerate(config.filtros):
            opcoes = sorted(
                filtrados[coluna].dropna().unique().tolist(), key=lambda valor: str(valor),
            )
            selecionados = colunas[indice % len(colunas)].multiselect(
                coluna.replace("_", " ").title(), opcoes,
                key=f"{config.chave}_filtro_{coluna}", placeholder="Todos",
                on_change=_limpar_excel, args=(config.chave,),
            )
            if selecionados:
                filtrados = filtrados[filtrados[coluna].isin(selecionados)]
    return filtrados


def _metricas(dados: pd.DataFrame) -> None:
    colunas = st.columns(4)
    colunas[0].metric("Linhas", f"{len(dados):,}".replace(",", "."))
    clientes = dados["codigo_cliente"].nunique() if "codigo_cliente" in dados else 0
    colunas[1].metric("Clientes", f"{clientes:,}".replace(",", "."))
    if "venda_liquida" in dados:
        colunas[2].metric("Venda líquida", f"R$ {dados['venda_liquida'].sum():,.2f}")
        colunas[3].metric("Quantidade", f"{dados['quantidade'].sum():,.0f}")
    elif "valor_pedidos" in dados:
        colunas[2].metric("Valor dos pedidos", f"R$ {dados['valor_pedidos'].sum():,.2f}")
        colunas[3].metric("Pedidos", f"{dados['quantidade_pedidos'].sum():,.0f}")
    else:
        ativos = dados.loc[dados["situacao"] == "ATIVO", "codigo_cliente"].nunique()
        colunas[2].metric("Clientes ativos", f"{ativos:,}".replace(",", "."))
        colunas[3].metric("Equipes", f"{dados['equipe_codigo'].nunique():,}".replace(",", "."))


def _renderizar(chave: str) -> None:
    config = CONFIGURACOES[chave]
    st.title(config.titulo)
    st.caption(config.descricao + " Fonte: consultas R1/R2/R4 fornecidas pela Diretoria.")
    if config.regras:
        with st.expander("Legenda e regras aplicadas", expanded=True):
            st.markdown("\n".join(f"- {regra}" for regra in config.regras))
    inicio = fim = None
    periodo = "Posição cadastral atual"
    autorizado = True
    if config.periodico:
        meses = st.radio(
            "Período autorizado", [1, 3, 6, 12], horizontal=True,
            format_func=lambda valor: f"{valor} {'mês' if valor == 1 else 'meses'}",
            key=f"{chave}_meses",
        )
        inicio, fim = periodo_por_meses(date.today(), meses)
        periodo = f"{inicio:%d/%m/%Y} a {fim:%d/%m/%Y}"
        st.info(f"Período que será consultado: {periodo}.")
        if meses >= 6:
            autorizado = st.checkbox(
                f"Autorizo consultar {meses} meses de dados detalhados",
                key=f"{chave}_autorizar_{meses}",
            )
    if st.button(
        "Gerar relatório", type="primary", disabled=not autorizado,
        key=f"{chave}_gerar", use_container_width=True,
    ):
        try:
            with st.spinner("Consultando e agregando os dados no BigQuery..."):
                dados = (
                    _carregar_periodico(chave, inicio, fim) if config.periodico
                    else _carregar_cadastro(chave)
                )
                st.session_state[f"{chave}_dados"] = dados
                st.session_state[f"{chave}_periodo"] = periodo
                _limpar_excel(chave)
        except Exception as exc:
            st.error(f"Não foi possível consultar o BigQuery: {exc}")
            return
    dados = st.session_state.get(f"{chave}_dados")
    if dados is None or st.session_state.get(f"{chave}_periodo") != periodo:
        st.info("Selecione o período e clique em Gerar relatório.")
        return
    if dados.empty:
        st.warning("Nenhum registro foi encontrado.")
        return
    filtrados = _aplicar_filtros(dados, config)
    if filtrados.empty:
        st.warning("Nenhum registro atende aos filtros.")
        return
    _metricas(filtrados)
    n1, n2 = st.columns([1, 3])
    tamanho = n1.selectbox(
        "Linhas por página", [100, 250, 500, 1000], index=2,
        key=f"{chave}_tamanho_pagina",
    )
    total_paginas = max(1, (len(filtrados) + tamanho - 1) // tamanho)
    chave_pagina = f"{chave}_pagina"
    pagina_atual = min(int(st.session_state.get(chave_pagina, 1)), total_paginas)
    if st.session_state.get(chave_pagina) != pagina_atual:
        st.session_state[chave_pagina] = pagina_atual
    pagina = n2.number_input(
        "Página", min_value=1, max_value=total_paginas, step=1, key=chave_pagina,
    )
    dados_pagina, _ = paginar_dataframe(filtrados, int(pagina), tamanho)
    st.caption(f"Página {pagina} de {total_paginas}; exportação inclui todo o resultado filtrado.")
    st.dataframe(dados_pagina, hide_index=True, use_container_width=True, height=520)
    if st.button("Preparar Excel", key=f"{chave}_preparar_excel"):
        with st.spinner("Preparando o Excel..."):
            st.session_state[f"{chave}_excel"] = exportar_excel(
                filtrados, config.titulo, periodo, config.regras,
            )
    excel = st.session_state.get(f"{chave}_excel")
    if excel:
        st.download_button(
            "Baixar Excel", excel, file_name=f"{chave}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"{chave}_download", use_container_width=True,
        )
    if st.button("Preparar pacote CSV", key=f"{chave}_preparar_csv"):
        with st.spinner("Preparando CSV UTF-8 e arquivo de regras..."):
            st.session_state[f"{chave}_csv"] = gerar_zip_csv(
                filtrados, PREFIXOS_CSV[chave], config.regras,
                separar_por_mes=config.periodico,
            )
    pacote_csv = st.session_state.get(f"{chave}_csv")
    if pacote_csv:
        st.download_button(
            "Baixar pacote CSV", pacote_csv,
            file_name=f"{PREFIXOS_CSV[chave]}_csv.zip", mime="application/zip",
            key=f"{chave}_download_csv", use_container_width=True,
        )


def render_vendas_cliente_produto_mes() -> None:
    _renderizar("vendas_cliente_produto_mes")


def render_cadastro_clientes() -> None:
    _renderizar("cadastro_clientes")


def render_pedidos_cliente_mes() -> None:
    _renderizar("pedidos_cliente_mes")


