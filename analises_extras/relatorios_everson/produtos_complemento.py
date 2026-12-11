from __future__ import annotations

import re

import pandas as pd
import streamlit as st

from conexoes import cliente_firebird
from analises_extras.relatorio_vendas_diretoria.calculos import paginar_dataframe

from .exportacoes import exportar_excel
from .csv_exportacoes import gerar_zip_csv


PREFIXO = "cadastro_produtos_complemento"
REGRAS_R9 = (
    "Somente tabelas de preço vigentes das filiais 3 a 9.",
    "Uma linha por produto para o perfil/tabela de preço selecionado.",
    "Situação e preço são específicos da tabela selecionada.",
    "Volume em ml é extraído apenas quando explícito na descrição.",
    "Preço por 750 ml = preço da tabela × 750 ÷ volume em ml.",
)

SQL_TABELAS_PRECO = """
SELECT CODIGO, FILIAL, NOME
FROM TABELAPRECO
WHERE CURRENT_DATE BETWEEN DATAINICIAL AND DATAFINAL
  AND COALESCE(BLOQUEAR, 'N') <> 'S'
  AND FILIAL IN (3, 4, 5, 6, 7, 8, 9)
ORDER BY FILIAL, CODIGO
"""

SQL_TABELA_CLIENTE = """
SELECT FIRST 1 TP.CODIGO, TP.FILIAL, TP.NOME
FROM CLIFORTABELAPRECO CTP
JOIN TABELAPRECO TP ON TP.CODIGO = CTP.TABELAPRECO
WHERE CTP.CLIFOR = ?
  AND CURRENT_DATE BETWEEN TP.DATAINICIAL AND TP.DATAFINAL
  AND COALESCE(TP.BLOQUEAR, 'N') <> 'S'
  AND TP.FILIAL IN (3, 4, 5, 6, 7, 8, 9)
ORDER BY CASE WHEN COALESCE(CTP.PADRAO, 'N') = 'S' THEN 0 ELSE 1 END, TP.CODIGO
"""

SQL_PRODUTOS = """
SELECT
    P.CODIGO AS CODIGO_PRODUTO,
    P.NOME AS DESCRICAO,
    P.CLIFOR AS CODIGO_FORNECEDOR_PRINCIPAL,
    P.QTDECOMPRA AS UNIDADES_POR_CAIXA,
    CASE WHEN COALESCE(IT.ATIVO, 'N') = 'S' THEN 'ATIVO' ELSE 'INATIVO' END AS SITUACAO,
    IT.VALORVENDA AS PRECO_TABELA,
    P.DATA AS DATA_CADASTRO,
    TP.CODIGO AS CODIGO_TABELA_PRECO,
    TP.NOME AS NOME_TABELA_PRECO,
    TP.FILIAL AS FILIAL_TABELA_PRECO
FROM PRODUTO P
JOIN TABELAPRECO TP ON TP.CODIGO = ?
LEFT JOIN ITEMTABELAPRECO IT
  ON IT.PRODUTO = P.CODIGO AND IT.TABELAPRECO = TP.CODIGO
ORDER BY P.CODIGO
"""


def _consultar(sql: str, parametros: tuple = ()) -> pd.DataFrame:
    conexao = cliente_firebird()
    try:
        cursor = conexao.cursor()
        cursor.execute(sql, parametros)
        colunas = [item[0].lower() for item in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=colunas)
    finally:
        conexao.close()


@st.cache_data(ttl=900, show_spinner=False)
def consultar_tabelas_preco() -> pd.DataFrame:
    return _consultar(SQL_TABELAS_PRECO)


@st.cache_data(ttl=900, show_spinner=False)
def resolver_tabela_cliente(codigo_cliente: int) -> pd.DataFrame:
    return _consultar(SQL_TABELA_CLIENTE, (codigo_cliente,))


@st.cache_data(ttl=900, show_spinner=False)
def consultar_produtos(codigo_tabela: int) -> pd.DataFrame:
    return _consultar(SQL_PRODUTOS, (codigo_tabela,))


def extrair_volume_ml(descricao: object) -> int | None:
    texto = str(descricao or "").upper().replace(",", ".")
    ocorrencias = re.findall(r"(?<!\d)(\d+(?:\.\d+)?)\s*(ML|L|LT|LITRO|LITROS)\b", texto)
    if not ocorrencias:
        return None
    valor, unidade = ocorrencias[-1]
    volume = float(valor)
    if unidade != "ML":
        volume *= 1000
    return int(round(volume)) if volume > 0 else None


def preparar_produtos(dados: pd.DataFrame) -> pd.DataFrame:
    resultado = dados.copy()
    resultado.insert(3, "volume_ml", resultado["descricao"].map(extrair_volume_ml))
    resultado.insert(
        4, "origem_volume",
        resultado["volume_ml"].map(lambda valor: "DESCRIÇÃO" if pd.notna(valor) else "NÃO IDENTIFICADO"),
    )
    resultado["unidades_por_caixa"] = pd.to_numeric(
        resultado["unidades_por_caixa"], errors="coerce",
    ).astype("Int64")
    resultado["preco_tabela"] = pd.to_numeric(resultado["preco_tabela"], errors="coerce")
    resultado["preco_750ml"] = (
        resultado["preco_tabela"] * 750 / resultado["volume_ml"]
    ).round(2)
    resultado["data_cadastro"] = pd.to_datetime(
        resultado["data_cadastro"], errors="coerce",
    ).dt.date
    return resultado


def _limpar_excel() -> None:
    st.session_state.pop(f"{PREFIXO}_excel", None)
    st.session_state.pop(f"{PREFIXO}_csv", None)


def render_cadastro_produtos_complemento() -> None:
    st.title("9 Cadastro de produtos (complemento)")
    st.caption(
        "Liga SKU à indústria e normaliza o preço do perfil selecionado para uma garrafa de 750 ml. "
        "Posição atual · ativos e inativos · atualização quando houver mudança."
    )
    with st.expander("Regras e origem dos campos", expanded=True):
        st.markdown(
            "- **Grão:** uma linha por produto para uma tabela de preço/perfil.\n"
            "- **Filiais:** somente tabelas das filiais 3, 4, 5, 6, 7, 8 e 9.\n"
            "- **Fornecedor principal:** `PRODUTO.CLIFOR`.\n"
            "- **Unidades por caixa:** `PRODUTO.QTDECOMPRA`.\n"
            "- **Situação e preço:** `ITEMTABELAPRECO.ATIVO` e `VALORVENDA`.\n"
            "- **Volume em ml:** extraído somente de indicação explícita na descrição, pois "
            "`PRODUTO.VOLUME` é logístico e não representa ml.\n"
            "- **Preço por 750 ml:** preço da tabela × 750 ÷ volume em ml."
        )

    try:
        tabelas = consultar_tabelas_preco()
    except Exception as exc:
        st.error(f"Não foi possível consultar as tabelas de preço do Top System: {exc}")
        return
    if tabelas.empty:
        st.warning("Nenhuma tabela de preço vigente foi encontrada.")
        return

    modo = st.radio(
        "Como definir o perfil de preço?",
        ["Cliente", "Tabela de preço"], horizontal=True, key=f"{PREFIXO}_modo",
    )
    tabela_escolhida = None
    if modo == "Cliente":
        codigo_cliente = st.number_input(
            "Código do cliente", min_value=1, step=1, key=f"{PREFIXO}_cliente",
        )
        perfil = resolver_tabela_cliente(int(codigo_cliente))
        if perfil.empty:
            st.warning("O cliente não possui tabela de preço vigente vinculada.")
        else:
            tabela_escolhida = perfil.iloc[0]
            st.success(
                f"Perfil: {int(tabela_escolhida['codigo'])} — {tabela_escolhida['nome']} "
                f"(filial {int(tabela_escolhida['filial'])})."
            )
    else:
        catalogo = {
            int(linha.codigo): f"{int(linha.codigo)} — F{int(linha.filial)} — {linha.nome}"
            for linha in tabelas.itertuples(index=False)
        }
        codigo_tabela = st.selectbox(
            "Tabela de preço vigente", list(catalogo),
            format_func=catalogo.get, key=f"{PREFIXO}_tabela",
        )
        tabela_escolhida = tabelas.loc[tabelas["codigo"] == codigo_tabela].iloc[0]

    if tabela_escolhida is None:
        return
    codigo_tabela = int(tabela_escolhida["codigo"])
    identificacao = (
        f"{codigo_tabela} — filial {int(tabela_escolhida['filial'])} — "
        f"{tabela_escolhida['nome']}"
    )
    if st.button(
        "Gerar cadastro de produtos", type="primary", key=f"{PREFIXO}_gerar",
        use_container_width=True,
    ):
        try:
            with st.spinner("Consultando produtos e preços no Top System..."):
                st.session_state[f"{PREFIXO}_dados"] = preparar_produtos(
                    consultar_produtos(codigo_tabela),
                )
                st.session_state[f"{PREFIXO}_perfil"] = codigo_tabela
                st.session_state.pop(f"{PREFIXO}_excel", None)
        except Exception as exc:
            st.error(f"Não foi possível gerar o cadastro: {exc}")
            return
    dados = st.session_state.get(f"{PREFIXO}_dados")
    if dados is None or st.session_state.get(f"{PREFIXO}_perfil") != codigo_tabela:
        st.info("Escolha o perfil e clique em Gerar cadastro de produtos.")
        return

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Produtos", f"{len(dados):,}".replace(",", "."))
    m2.metric("Ativos no perfil", int((dados["situacao"] == "ATIVO").sum()))
    m3.metric("Com volume identificado", int(dados["volume_ml"].notna().sum()))
    m4.metric("Com preço", int(dados["preco_tabela"].notna().sum()))

    f1, f2, f3 = st.columns(3)
    busca = f1.text_input(
        "Código ou descrição", key=f"{PREFIXO}_busca", on_change=_limpar_excel,
    )
    situacoes = f2.multiselect(
        "Situação", sorted(dados["situacao"].unique()),
        key=f"{PREFIXO}_situacao", placeholder="Todas",
        on_change=_limpar_excel,
    )
    fornecedores = f3.multiselect(
        "Fornecedor principal",
        sorted(dados["codigo_fornecedor_principal"].dropna().unique().tolist()),
        key=f"{PREFIXO}_fornecedor", placeholder="Todos",
        on_change=_limpar_excel,
    )
    filtrados = dados
    if busca.strip():
        termo = busca.strip().casefold()
        mascara = (
            filtrados["codigo_produto"].astype(str).str.casefold().str.contains(termo, regex=False)
            | filtrados["descricao"].fillna("").astype(str).str.casefold().str.contains(termo, regex=False)
        )
        filtrados = filtrados[mascara]
    if situacoes:
        filtrados = filtrados[filtrados["situacao"].isin(situacoes)]
    if fornecedores:
        filtrados = filtrados[filtrados["codigo_fornecedor_principal"].isin(fornecedores)]

    tamanho = st.selectbox(
        "Linhas por página", [100, 250, 500, 1000], index=2,
        key=f"{PREFIXO}_tamanho",
    )
    total_paginas = max(1, (len(filtrados) + tamanho - 1) // tamanho)
    chave_pagina = f"{PREFIXO}_pagina"
    pagina_atual = min(int(st.session_state.get(chave_pagina, 1)), total_paginas)
    if st.session_state.get(chave_pagina) != pagina_atual:
        st.session_state[chave_pagina] = pagina_atual
    pagina = st.number_input(
        "Página", min_value=1, max_value=total_paginas, step=1, key=chave_pagina,
    )
    pagina_dados, _ = paginar_dataframe(filtrados, int(pagina), tamanho)
    st.dataframe(
        pagina_dados, hide_index=True, use_container_width=True, height=520,
        column_config={
            "preco_tabela": st.column_config.NumberColumn("Preço de tabela", format="R$ %.2f"),
            "preco_750ml": st.column_config.NumberColumn("Preço por 750 ml", format="R$ %.2f"),
        },
    )
    sem_volume = int(filtrados["volume_ml"].isna().sum())
    if sem_volume:
        st.warning(
            f"{sem_volume:,} produto(s) sem volume explícito na descrição; preço por 750 ml não calculado."
            .replace(",", ".")
        )
    if st.button("Preparar Excel", key=f"{PREFIXO}_preparar_excel"):
        st.session_state[f"{PREFIXO}_excel"] = exportar_excel(
            filtrados, "9 Cadastro de produtos (complemento)", identificacao,
        )
    excel = st.session_state.get(f"{PREFIXO}_excel")
    if excel:
        st.download_button(
            "Baixar Excel", excel, file_name="9_cadastro_produtos_complemento.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"{PREFIXO}_download", use_container_width=True,
        )
    if st.button("Preparar pacote CSV", key=f"{PREFIXO}_preparar_csv"):
        st.session_state[f"{PREFIXO}_csv"] = gerar_zip_csv(
            filtrados, f"R9_produtos_TABELA_{codigo_tabela}", REGRAS_R9,
        )
    pacote_csv = st.session_state.get(f"{PREFIXO}_csv")
    if pacote_csv:
        st.download_button(
            "Baixar pacote CSV", pacote_csv,
            file_name=f"R9_produtos_TABELA_{codigo_tabela}_csv.zip",
            mime="application/zip", key=f"{PREFIXO}_download_csv",
            use_container_width=True,
        )
