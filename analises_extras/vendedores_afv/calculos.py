from __future__ import annotations

import pandas as pd


COLUNAS = [
    "codigo_vendedor", "nome_completo", "id_equipe", "nome_equipe",
    "id_configuracao_afv", "filial_configuracao_afv", "limitar_qtd_pedido_enviar",
]


def normalizar_vendedores(dados: pd.DataFrame) -> pd.DataFrame:
    resultado = dados.copy()
    for coluna in COLUNAS:
        if coluna not in resultado:
            resultado[coluna] = pd.NA
    for coluna in (
        "codigo_vendedor", "id_equipe", "id_configuracao_afv",
        "filial_configuracao_afv", "limitar_qtd_pedido_enviar",
    ):
        resultado[coluna] = pd.to_numeric(resultado[coluna], errors="coerce").astype("Int64")
    resultado["nome_completo"] = resultado["nome_completo"].fillna("").astype(str).str.strip()
    resultado["nome_equipe"] = resultado["nome_equipe"].fillna("SEM EQUIPE").astype(str).str.strip()
    resultado["situacao_configuracao_afv"] = resultado["id_configuracao_afv"].notna().map(
        {True: "CONFIGURADO", False: "SEM CONFIGURAÇÃO AFV"}
    )
    return resultado[COLUNAS + ["situacao_configuracao_afv"]]


def filtrar_vendedores(
    dados: pd.DataFrame,
    busca: str = "",
    equipes: list[int] | None = None,
    situacoes: list[str] | None = None,
) -> pd.DataFrame:
    resultado = dados.copy()
    if busca.strip():
        termo = busca.strip().lower()
        resultado = resultado[
            resultado["nome_completo"].str.lower().str.contains(termo, regex=False)
            | resultado["codigo_vendedor"].astype(str).str.contains(termo, regex=False)
        ]
    if equipes:
        resultado = resultado[resultado["id_equipe"].isin(equipes)]
    if situacoes:
        resultado = resultado[resultado["situacao_configuracao_afv"].isin(situacoes)]
    return resultado.sort_values(
        ["limitar_qtd_pedido_enviar", "nome_completo"],
        ascending=[False, True], na_position="last",
    ).reset_index(drop=True)
