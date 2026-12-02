from __future__ import annotations

import pandas as pd
import streamlit as st

from .calculos import filtrar_vendedores, normalizar_vendedores
from .consultas import EQUIPES_EXCLUIDAS, consultar_vendedores_afv
from .exportacoes import exportar_vendedores_excel


PREFIXO = "vendedores_afv"


@st.cache_data(ttl=900, show_spinner=False)
def _carregar() -> pd.DataFrame:
    return normalizar_vendedores(consultar_vendedores_afv())


def render_vendedores_afv() -> None:
    st.title("Vendedores ativos — Força de vendas")
    st.caption(
        "Consulta somente leitura do cadastro de vendedores e do campo "
        "Limitar qtd pedido enviar, configurado por vendedor e filial."
    )
    st.info(
        "Equipes excluídas: " + ", ".join(str(valor) for valor in EQUIPES_EXCLUIDAS) + "."
    )
    if st.button(
        "Consultar vendedores ativos", type="primary", key=f"{PREFIXO}_consultar",
        use_container_width=True,
    ):
        try:
            with st.spinner("Consultando o cadastro e as configurações AFV..."):
                st.session_state[f"{PREFIXO}_dados"] = _carregar()
        except Exception as exc:
            st.error(f"Não foi possível consultar o Firebird: {exc}")
            return

    dados = st.session_state.get(f"{PREFIXO}_dados")
    if dados is None:
        st.info("Clique em Consultar vendedores ativos para carregar o relatório.")
        return
    if dados.empty:
        st.warning("Nenhum vendedor atende às regras do relatório.")
        return

    vendedores = int(dados["codigo_vendedor"].nunique())
    com_config = int(dados.loc[
        dados["id_configuracao_afv"].notna(), "codigo_vendedor"
    ].nunique())
    maior = dados["limitar_qtd_pedido_enviar"].max()
    metricas = st.columns(4)
    metricas[0].metric("Vendedores ativos", vendedores)
    metricas[1].metric("Com configuração AFV", com_config)
    metricas[2].metric("Sem configuração AFV", vendedores - com_config)
    metricas[3].metric("Maior qtd. pedido enviar", int(maior) if pd.notna(maior) else "—")

    f1, f2, f3 = st.columns(3)
    busca = f1.text_input(
        "Vendedor — código ou nome", key=f"{PREFIXO}_busca",
    )
    catalogo_equipes = (
        dados[["id_equipe", "nome_equipe"]].dropna(subset=["id_equipe"])
        .drop_duplicates("id_equipe").sort_values("id_equipe")
    )
    nomes_equipes = dict(zip(
        catalogo_equipes["id_equipe"].astype(int), catalogo_equipes["nome_equipe"],
    ))
    equipes = f2.multiselect(
        "Equipe", list(nomes_equipes),
        format_func=lambda codigo: f"{codigo} — {nomes_equipes[codigo]}",
        key=f"{PREFIXO}_equipes", placeholder="Todas",
    )
    situacoes_disponiveis = sorted(dados["situacao_configuracao_afv"].unique())
    situacoes = f3.multiselect(
        "Situação AFV", situacoes_disponiveis,
        key=f"{PREFIXO}_situacoes", placeholder="Todas",
    )
    filtrados = filtrar_vendedores(dados, busca, equipes, situacoes)
    st.write(
        f"**{filtrados['codigo_vendedor'].nunique():,} vendedor(es) · "
        f"{len(filtrados):,} linha(s)**".replace(",", ".")
    )
    st.dataframe(
        filtrados, hide_index=True, use_container_width=True, height=520,
        column_config={
            "codigo_vendedor": "Código vendedor",
            "nome_completo": "Nome completo",
            "id_equipe": "ID equipe",
            "nome_equipe": "Nome equipe",
            "id_configuracao_afv": "ID configuração AFV",
            "filial_configuracao_afv": "Filial configuração AFV",
            "limitar_qtd_pedido_enviar": st.column_config.NumberColumn(
                "Limitar qtd pedido enviar", format="%d",
            ),
            "situacao_configuracao_afv": "Situação configuração AFV",
        },
    )
    st.download_button(
        "Baixar relatório filtrado em Excel",
        data=exportar_vendedores_excel(filtrados),
        file_name="vendedores_ativos_forca_vendas.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"{PREFIXO}_excel", use_container_width=True,
    )
