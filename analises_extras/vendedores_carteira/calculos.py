from __future__ import annotations

from datetime import date

import pandas as pd


COLUNAS_HISTORICO = [
    "codigo_vendedor", "nome", "codigo_equipe_anterior", "nome_equipe_anterior",
    "codigo_equipe_nova", "nome_equipe_nova", "data_troca",
]


def inicio_periodo_por_meses(fim: date, meses: int) -> date:
    if meses not in (1, 3, 6, 12):
        raise ValueError("O período deve ser de 1, 3, 6 ou 12 meses.")
    indice = fim.year * 12 + fim.month - meses
    return date(indice // 12, indice % 12 + 1, 1)


def _normalizar_cargo(valor: object) -> str:
    cargo = str(valor or "").strip().upper()
    for termo, resultado in (
        ("TELEVENDAS", "TELEVENDAS"), ("COORDENADOR", "COORDENADOR"),
        ("SUPERVISOR", "COORDENADOR"), ("GERENTE", "GERENTE"),
        ("EMBAIXADOR", "EMBAIXADOR"), ("CONSULTOR", "CONSULTOR"),
        ("VENDEDOR", "VENDEDOR"),
    ):
        if termo in cargo:
            return resultado
    return cargo or "NÃO IDENTIFICADO"


def normalizar_posicao_atual(dados: pd.DataFrame) -> pd.DataFrame:
    resultado = dados.copy()
    resultado["cargo"] = resultado["cargo_origem"].map(_normalizar_cargo)
    resultado["vinculo"] = resultado["vinculo"].fillna("NÃO DISPONÍVEL NO TOP")
    resultado["data_admissao"] = pd.to_datetime(
        resultado["data_admissao"], errors="coerce",
    ).dt.date
    resultado["data_cadastro_top"] = pd.to_datetime(
        resultado["data_cadastro_top"], errors="coerce",
    ).dt.date
    resultado["data_desligamento"] = pd.to_datetime(
        resultado["data_desligamento"], errors="coerce",
    ).dt.date
    for coluna in ("numero_rotas", "numero_clientes_carteira"):
        resultado[coluna] = pd.to_numeric(resultado[coluna], errors="coerce").fillna(0).astype(int)
    return resultado


def preparar_entrega_r3(dados: pd.DataFrame) -> pd.DataFrame:
    """Produz o contrato solicitado sem apresentar aproximações como dados confirmados."""
    resultado = dados.copy()
    resultado["equipe_codigo_nome"] = resultado.apply(
        lambda linha: (
            f"{int(linha['codigo_equipe'])} · {linha['nome_equipe']}"
            if pd.notna(linha["codigo_equipe"]) else ""
        ),
        axis=1,
    )
    colunas = [
        "codigo_vendedor", "nome", "cargo", "vinculo", "equipe_codigo_nome",
        "codigo_coordenador", "codigo_gerente", "filial", "data_admissao",
        "data_desligamento", "numero_rotas", "numero_clientes_carteira",
        "data_cadastro_top",
    ]
    return resultado[colunas].rename(columns={
        "equipe_codigo_nome": "equipe_codigo_nome",
    })


def historico_indisponivel() -> pd.DataFrame:
    return pd.DataFrame(columns=COLUNAS_HISTORICO)


def filtrar_posicao(
    dados: pd.DataFrame, busca: str = "", equipes: list[int] | None = None,
    cargos: list[str] | None = None,
) -> pd.DataFrame:
    resultado = dados
    if busca.strip():
        termo = busca.strip().casefold()
        mascara = (
            resultado["codigo_vendedor"].astype(str).str.casefold().str.contains(termo, regex=False)
            | resultado["nome"].fillna("").astype(str).str.casefold().str.contains(termo, regex=False)
        )
        resultado = resultado[mascara]
    if equipes:
        resultado = resultado[resultado["codigo_equipe"].isin(equipes)]
    if cargos:
        resultado = resultado[resultado["cargo"].isin(cargos)]
    return resultado
