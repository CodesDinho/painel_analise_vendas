from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from .calculos import (
    filtrar_posicao, historico_indisponivel, inicio_periodo_por_meses,
    normalizar_posicao_atual,
)
from .consultas import consultar_posicao_atual
from .exportacoes import exportar_vendedores_carteira, exportar_vendedores_csv


PREFIXO = "vendedores_carteira"
REGRAS_R3 = (
    "Somente profissionais comerciais ativos das filiais 3 a 9.",
    "A posição atual inclui hierarquia, rotas e clientes ativos vinculados.",
    "Vínculo CLT/PJ, desligamento, vagas abertas e trocas de equipe não possuem fonte auditável identificada.",
    "O histórico é entregue vazio, com cabeçalho, até a definição da fonte.",
)


@st.cache_data(ttl=900, show_spinner=False)
def _carregar() -> pd.DataFrame:
    return normalizar_posicao_atual(consultar_posicao_atual())


def render_vendedores_carteira() -> None:
    st.title("R3 · Vendedores e carteira")
    st.caption(
        "Meta por vendedor, coordenador e gerente; produtividade e tamanho das equipes. "
        "Prioridade alta · atualização mensal."
    )
    with st.expander("Escopo e disponibilidade dos campos", expanded=True):
        st.markdown(
            "**Grão:** uma linha por vendedor na posição atual, com histórico de trocas de equipe "
            "em aba separada.  \n"
            "**Período:** posição atual e movimentações no intervalo autorizado, limitado a 12 meses.  \n"
            "**Filiais:** somente 3, 4, 5, 6, 7, 8 e 9.  \n"
            "**Disponível no Top:** código, nome, cargo, equipe, coordenador, gerente, filial, data "
            "cadastral, número de rotas e clientes ativos vinculados.  \n"
            "**Pendente de origem:** vínculo CLT/PJ, data de desligamento e histórico de trocas de equipe."
        )

    periodo1, periodo2 = st.columns([1, 3])
    meses = periodo1.radio(
        "Meses de movimentações", [1, 3, 6, 12], horizontal=True,
        key=f"{PREFIXO}_meses",
    )
    fim = date.today()
    inicio = inicio_periodo_por_meses(fim, meses)
    periodo2.info(
        f"Posição atual + movimentações de {inicio:%d/%m/%Y} a {fim:%d/%m/%Y}. "
        "O histórico permanece vazio até a T.I. definir uma fonte auditável."
    )

    if st.button(
        "Gerar relatório", type="primary", key=f"{PREFIXO}_gerar",
        use_container_width=True,
    ):
        try:
            with st.spinner("Consultando vendedores, hierarquia, rotas e carteiras..."):
                st.session_state[f"{PREFIXO}_dados"] = _carregar()
        except Exception as exc:
            st.error(f"Não foi possível consultar o Top System: {exc}")
            return

    dados = st.session_state.get(f"{PREFIXO}_dados")
    if dados is None:
        st.info("Clique em Gerar relatório para consultar a posição atual.")
        return
    if dados.empty:
        st.warning("Nenhum profissional comercial ativo foi encontrado.")
        return

    metricas = st.columns(4)
    metricas[0].metric("Profissionais", f"{dados['codigo_vendedor'].nunique():,}".replace(",", "."))
    metricas[1].metric("Equipes", f"{dados['codigo_equipe'].nunique():,}".replace(",", "."))
    metricas[2].metric("Rotas", f"{dados['numero_rotas'].sum():,}".replace(",", "."))
    metricas[3].metric(
        "Clientes em carteira", f"{dados['numero_clientes_carteira'].sum():,}".replace(",", "."),
    )

    f1, f2, f3 = st.columns(3)
    busca = f1.text_input("Código ou nome", key=f"{PREFIXO}_busca")
    catalogo = (
        dados[["codigo_equipe", "nome_equipe"]].dropna(subset=["codigo_equipe"])
        .drop_duplicates("codigo_equipe").sort_values("codigo_equipe")
    )
    nomes_equipes = dict(zip(catalogo["codigo_equipe"].astype(int), catalogo["nome_equipe"]))
    equipes = f2.multiselect(
        "Equipe", list(nomes_equipes),
        format_func=lambda codigo: f"{codigo} — {nomes_equipes[codigo]}",
        key=f"{PREFIXO}_equipes", placeholder="Todas",
    )
    cargos = f3.multiselect(
        "Cargo", sorted(dados["cargo"].unique()),
        key=f"{PREFIXO}_cargos", placeholder="Todos",
    )
    filtrados = filtrar_posicao(dados, busca, equipes, cargos)
    exibicao = filtrados.drop(columns=["cargo_origem"], errors="ignore").rename(columns={
        "codigo_vendedor": "Cód. vendedor", "nome": "Nome", "cargo": "Cargo",
        "vinculo": "Vínculo", "codigo_equipe": "Cód. equipe", "nome_equipe": "Equipe",
        "codigo_coordenador": "Cód. coordenador", "nome_coordenador": "Coordenador",
        "codigo_gerente": "Cód. gerente", "nome_gerente": "Gerente", "filial": "Filial",
        "data_admissao": "Data de admissão/cadastro", "data_desligamento": "Data de desligamento",
        "numero_rotas": "Nº de rotas", "numero_clientes_carteira": "Nº de clientes na carteira",
    })
    st.write(f"**{len(exibicao):,} linha(s)**".replace(",", "."))
    st.dataframe(exibicao, hide_index=True, use_container_width=True, height=520)

    historico = historico_indisponivel()
    st.warning(
        "Histórico de trocas de equipe não exibido: nenhuma tabela auditável com equipe anterior "
        "e data da troca foi identificada no Top System."
    )
    st.download_button(
        "Baixar relatório em Excel",
        data=exportar_vendedores_carteira(exibicao, historico, inicio, fim),
        file_name=f"R3_vendedores_carteira_{fim:%Y%m%d}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"{PREFIXO}_excel", use_container_width=True,
    )
    st.download_button(
        "Baixar pacote CSV",
        data=exportar_vendedores_csv(filtrados, historico, REGRAS_R3, fim),
        file_name=f"R3_vendedores_carteira_{fim:%Y%m%d}_csv.zip",
        mime="application/zip", key=f"{PREFIXO}_csv", use_container_width=True,
    )
