from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
from pathlib import Path
import sys
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from analises_extras.relatorios_everson.consultas import consultar
from analises_extras.relatorios_everson.csv_exportacoes import (
    dataframe_regras, escrever_csv, registrar_manifesto,
)
from analises_extras.relatorios_everson.pagina import CONFIGURACOES
from analises_extras.relatorios_everson.produtos_complemento import (
    REGRAS_R9, consultar_produtos, consultar_tabelas_preco, preparar_produtos,
)
from analises_extras.vendedores_carteira.calculos import (
    historico_indisponivel, normalizar_posicao_atual, preparar_entrega_r3,
)
from analises_extras.vendedores_carteira.consultas import consultar_posicao_atual
from analises_extras.vendedores_carteira.pagina import REGRAS_R3

def meses(inicio: date, fim: date):
    atual = date(inicio.year, inicio.month, 1)
    while atual <= fim:
        proximo = date(atual.year + (atual.month == 12), atual.month % 12 + 1, 1)
        yield atual, min(fim, proximo - timedelta(days=1))
        atual = proximo


def salvar(
    pasta: Path, nome: str, dados: pd.DataFrame, registros: list[dict[str, object]], origem: str,
) -> None:
    caminho = pasta / nome
    if caminho.exists():
        conteudo = caminho.read_bytes()
        linhas = max(0, conteudo.count(b"\n") - 1)
        registros.append({
            "arquivo": nome, "linhas": linhas, "bytes": len(conteudo),
            "sha256": sha256(conteudo).hexdigest(), "origem": origem,
        })
        print(f"PULADO {nome}: já existente ({linhas:,} linhas)", flush=True)
        return
    registro = escrever_csv(caminho, dados)
    registro["origem"] = origem
    registros.append(registro)
    print(f"OK {nome}: {len(dados):,} linhas", flush=True)


def gerar(pasta: Path, inicio: date, fim: date) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    registros: list[dict[str, object]] = []
    gerado_em = datetime.now()

    for chave, prefixo in (
        ("vendas_cliente_produto_mes", "R1_vendas"),
        ("pedidos_cliente_mes", "R4_pedidos"),
    ):
        for mes_inicio, mes_fim in meses(inicio, fim):
            nome = f"{prefixo}_{mes_inicio:%Y%m}.csv"
            dados = (
                pd.DataFrame() if (pasta / nome).exists()
                else consultar(chave, mes_inicio, mes_fim)
            )
            salvar(
                pasta, nome, dados, registros,
                f"BigQuery · {mes_inicio:%Y-%m-%d} a {mes_fim:%Y-%m-%d}",
            )
        salvar(
            pasta, f"{prefixo}_regras.csv",
            dataframe_regras(CONFIGURACOES[chave].regras), registros, "Regras documentadas",
        )

    clientes = consultar("cadastro_clientes")
    salvar(pasta, f"R2_clientes_{fim:%Y%m%d}.csv", clientes, registros, "BigQuery · posição atual")
    salvar(
        pasta, "R2_clientes_regras.csv",
        dataframe_regras(CONFIGURACOES["cadastro_clientes"].regras), registros, "Regras documentadas",
    )

    vendedores = preparar_entrega_r3(normalizar_posicao_atual(consultar_posicao_atual()))
    salvar(pasta, f"R3_vendedores_carteira_{fim:%Y%m%d}.csv", vendedores, registros, "Top System")
    salvar(
        pasta, f"R3_historico_equipes_{inicio:%Y%m%d}_{fim:%Y%m%d}.csv",
        historico_indisponivel(), registros, "Fonte pendente",
    )
    salvar(
        pasta, "R3_vendedores_carteira_regras.csv",
        dataframe_regras(REGRAS_R3), registros, "Regras documentadas",
    )

    tabelas = consultar_tabelas_preco()
    salvar(pasta, f"R9_catalogo_tabelas_preco_{fim:%Y%m%d}.csv", tabelas, registros, "Top System")
    for tabela in tabelas.itertuples(index=False):
        produtos = preparar_produtos(consultar_produtos(int(tabela.codigo)))
        salvar(
            pasta,
            f"R9_produtos_TABELA_{int(tabela.codigo)}_{fim:%Y%m%d}.csv",
            produtos, registros, f"Top System · filial {int(tabela.filial)} · {tabela.nome}",
        )
    salvar(
        pasta, "R9_produtos_regras.csv",
        dataframe_regras(REGRAS_R9), registros, "Regras documentadas",
    )

    registrar_manifesto(registros, pasta / "MANIFESTO.csv", gerado_em)
    print(f"PACOTE={pasta.resolve()}", flush=True)
    return pasta


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inicio", type=date.fromisoformat, default=date(2024, 1, 1))
    parser.add_argument("--fim", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    parser.add_argument("--saida", type=Path)
    args = parser.parse_args()
    nome = f"diretoria_metas_2027_{datetime.now():%Y%m%d_%H%M%S}"
    saida = args.saida or ROOT / "relatorios" / nome
    gerar(saida, args.inicio, args.fim)


if __name__ == "__main__":
    main()
