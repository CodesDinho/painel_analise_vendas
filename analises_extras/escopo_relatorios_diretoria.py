from __future__ import annotations

import pandas as pd
import streamlit as st


RELATORIOS = [
    {
        "ID": "R1", "Relatório": "Vendas por cliente × produto × mês",
        "Para que serve": "Metas, cesta, penetração, itens perdidos, sazonalidade e margem por cliente/SKU",
        "Grão": "Ano-mês × filial × cliente × vendedor × produto × canal × movimento",
        "Período": "Desde 01/01/2024, extraído em blocos de até 12 meses",
        "Prioridade": "Alta", "Prazo sugerido": "04/12/2026",
        "Frequência": "Carga histórica + mensal; diária a partir de 2027",
        "Observação": "Canal não identificado; devolução detalhada não disponível; carga diária de 2027 não configurada",
        "Responsável T.I.": "A definir", "Status": "Em validação local", "Data de entrega": "",
    },
    {
        "ID": "R2", "Relatório": "Cadastro de clientes",
        "Para que serve": "Segmentação, rotas, dormentes e classificação A/B/C/D",
        "Grão": "Cliente; vendedores/equipes múltiplos consolidados na mesma linha",
        "Período": "Posição atual, incluindo ativos e inativos",
        "Prioridade": "Alta", "Prazo sugerido": "04/12/2026", "Frequência": "Mensal",
        "Observação": "Porte e classificação A/B/C/D dependem de regra de negócio; publicação pendente",
        "Responsável T.I.": "A definir", "Status": "Parcial", "Data de entrega": "",
    },
    {
        "ID": "R3", "Relatório": "Vendedores e carteira",
        "Para que serve": "Metas por vendedor/gestor, produtividade e tamanho das equipes",
        "Grão": "Vendedor na posição atual; histórico em fonte separada",
        "Período": "Posição atual + movimentações desde 01/01/2024",
        "Prioridade": "Alta", "Prazo sugerido": "04/12/2026", "Frequência": "Mensal",
        "Observação": "Sem fonte auditável para vínculo, admissão, desligamento, vagas e trocas de equipe",
        "Responsável T.I.": "A definir", "Status": "Parcial", "Data de entrega": "",
    },
    {
        "ID": "R4", "Relatório": "Pedidos por cliente × mês",
        "Para que serve": "Ticket médio, efetividade de rota, frequência e atividade do cliente",
        "Grão": "Ano-mês × filial × cliente × vendedor × canal",
        "Período": "Desde 01/01/2024, extraído em blocos de até 12 meses",
        "Prioridade": "Alta", "Prazo sugerido": "04/12/2026", "Frequência": "Mensal",
        "Observação": "Canal do pedido não possui campo confiável; publicação pendente",
        "Responsável T.I.": "A definir", "Status": "Em validação local", "Data de entrega": "",
    },
    {
        "ID": "R9", "Relatório": "Cadastro de produtos (complemento)",
        "Para que serve": "Ligar SKU à indústria e normalizar preço por 750 ml",
        "Grão": "Produto para o perfil/tabela de preço selecionado",
        "Período": "Posição atual, ativos e inativos",
        "Prioridade": "Baixa", "Prazo sugerido": "04/12/2026",
        "Frequência": "Quando houver mudança",
        "Observação": "Volume depende de indicação explícita na descrição; publicação pendente",
        "Responsável T.I.": "A definir", "Status": "Pronto localmente", "Data de entrega": "",
    },
]


def render_escopo_relatorios_diretoria() -> None:
    st.title("Escopo consolidado — Relatórios da Diretoria")
    st.caption(
        "Demanda de relatórios para o Modelo de Metas 2027 · Solicitante: Gustavo Bernardo "
        "Wosniack · Dinho Distribuidora · documento de 02/12/2026."
    )
    st.warning(
        "O prazo sugerido de 04/12/2026 pertence ao documento original e já passou. "
        "Responsável e data de entrega permanecem a definir; as alterações ainda não foram publicadas."
    )
    st.info(
        "Regra única de filiais: R1, R2, R3, R4 e R9 consideram somente as filiais "
        "3, 4, 5, 6, 7, 8 e 9. Filiais 1, 2, 10 e quaisquer outras ficam fora."
    )
    dados = pd.DataFrame(RELATORIOS)
    st.dataframe(dados, hide_index=True, use_container_width=True, height=430)
    st.download_button(
        "Baixar escopo consolidado em CSV",
        data=dados.to_csv(index=False, sep=";", encoding="utf-8", lineterminator="\n"),
        file_name="escopo_consolidado_relatorios_diretoria.csv",
        mime="text/csv; charset=utf-8", use_container_width=True,
        key="escopo_diretoria_csv",
    )

    with st.expander("Regras gerais confirmadas", expanded=True):
        st.markdown(
            "- Venda líquida corresponde à soma do valor total dos itens, sem tratamento adicional de impostos.\n"
            "- Pedidos tipo 48 ficam fora.\n"
            "- R1 entrega custo total; a margem é calculada pela Diretoria como `(venda − custo) / venda`.\n"
            "- Todas as equipes das filiais válidas entram; a equipe 10 é **EXTRA**.\n"
            "- R4 considera somente CFOPs de venda; por isso devoluções ficam fora.\n"
            "- Extrações históricas são executadas em blocos de no máximo 12 meses e arquivos grandes "
            "devem ser separados por competência."
        )

    with st.expander("Formato de entrega solicitado", expanded=False):
        st.markdown(
            "CSV UTF-8, separador `;`, decimal com vírgula, sem separador de milhar, cabeçalho na "
            "primeira linha, datas `AAAA-MM-DD` e códigos como texto. Cada entrega acompanha "
            "arquivo de regras aplicadas. As telas oferecem pacote CSV e o gerador operacional cria "
            "todos os arquivos em uma pasta local ignorada pelo Git."
        )

    with st.expander("Escopo e exceções por relatório", expanded=False):
        st.markdown(
            "**R1:** filiais 3–9, tipo 48 fora, todas as equipes, venda e custo total; canal e "
            "devolução detalhada ainda sem fonte concluída.  \n"
            "**R2:** uma linha por cliente; múltiplos vendedores/equipes são consolidados na mesma "
            "linha; ativos e inativos das filiais 3–9.  \n"
            "**R3:** posição atual disponível; vínculo, vagas e histórico de equipe permanecem "
            "pendentes de fonte.  \n"
            "**R4:** origem `r4 Everson`; pedidos faturados de CFOP de venda, tipo 48 fora, "
            "bonificações dentro e devoluções fora.  \n"
            "**R9:** produto por perfil de preço das filiais 3–9; preço por 750 ml somente quando "
            "há volume explícito na descrição."
        )
