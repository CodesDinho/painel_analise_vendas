from __future__ import annotations

import csv
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd


COLUNAS_CODIGO_EXATAS = {
    "filial", "filial_atendimento", "filial_tabela_preco", "tipo_pedido",
    "tipo_estabelecimento_codigo", "equipe_codigo", "vendedor_codigo",
}


def _eh_coluna_codigo(nome: str) -> bool:
    nome = nome.casefold()
    return "codigo" in nome or nome in COLUNAS_CODIGO_EXATAS


def _codigo_texto(valor) -> str:
    if pd.isna(valor):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    if hasattr(valor, "item"):
        valor = valor.item()
    return str(valor)


def preparar_csv(dados: pd.DataFrame) -> pd.DataFrame:
    resultado = dados.copy()
    for coluna in resultado.columns:
        nome = str(coluna)
        if _eh_coluna_codigo(nome):
            resultado[coluna] = resultado[coluna].map(_codigo_texto)
        elif "data" in nome.casefold():
            datas = pd.to_datetime(resultado[coluna], errors="coerce")
            resultado[coluna] = datas.dt.strftime("%Y-%m-%d").fillna("")
        elif resultado[coluna].dtype == "object":
            amostra = resultado[coluna].dropna().head(100)
            if any(isinstance(valor, Decimal) for valor in amostra):
                resultado[coluna] = pd.to_numeric(resultado[coluna], errors="coerce")
    return resultado


def csv_texto(dados: pd.DataFrame) -> str:
    buffer = StringIO(newline="")
    preparar_csv(dados).to_csv(
        buffer, index=False, sep=";", decimal=",", lineterminator="\n",
        quoting=csv.QUOTE_MINIMAL,
    )
    return buffer.getvalue()


def escrever_csv(caminho: Path, dados: pd.DataFrame) -> dict[str, object]:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conteudo = ("\ufeff" + csv_texto(dados)).encode("utf-8")
    caminho.write_bytes(conteudo)
    return {
        "arquivo": caminho.name,
        "linhas": len(dados),
        "bytes": len(conteudo),
        "sha256": sha256(conteudo).hexdigest(),
    }


def dataframe_regras(regras: tuple[str, ...] | list[str]) -> pd.DataFrame:
    return pd.DataFrame({
        "numero": range(1, len(regras) + 1),
        "regra_aplicada": list(regras),
    })


def gerar_zip_csv(
    dados: pd.DataFrame,
    prefixo: str,
    regras: tuple[str, ...] | list[str],
    *,
    separar_por_mes: bool = False,
) -> bytes:
    arquivo = BytesIO()
    with ZipFile(arquivo, "w", ZIP_DEFLATED) as pacote:
        if separar_por_mes and {"ano", "mes"}.issubset(dados.columns):
            grupos = dados.groupby(["ano", "mes"], dropna=False, sort=True)
            for (ano, mes), grupo in grupos:
                nome = f"{prefixo}_{int(ano):04d}{int(mes):02d}.csv"
                pacote.writestr(nome, "\ufeff" + csv_texto(grupo))
        else:
            pacote.writestr(f"{prefixo}.csv", "\ufeff" + csv_texto(dados))
        pacote.writestr(
            f"{prefixo}_regras.csv",
            "\ufeff" + csv_texto(dataframe_regras(regras)),
        )
    return arquivo.getvalue()


def registrar_manifesto(
    registros: list[dict[str, object]], arquivo: Path, gerado_em: datetime,
) -> None:
    dados = pd.DataFrame(registros)
    dados.insert(0, "gerado_em", gerado_em.isoformat(timespec="seconds"))
    escrever_csv(arquivo, dados)
