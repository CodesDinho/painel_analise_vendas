# Vendedores ativos — Força de vendas

Relatório somente leitura do Firebird que relaciona vendedores ativos às equipes e às configurações
individuais da aba Força de vendas. O campo `LIMITARQTDEPEDIDOENVIAR` é convertido para número e o
resultado é ordenado do maior para o menor.

## Regras

- considera `FUNCIONARIO.ATIVO = 'S'` e `FUNCIONARIO.EXPORTAR = 'S'`;
- exclui as equipes 10, 11, 29, 34, 35, 36, 37, 38, 39, 43, 44 e 46;
- preserva vendedores sem configuração AFV, identificados em coluna própria;
- preserva uma linha por configuração de filial, pois o limite pode variar por filial;
- oferece filtros por vendedor, equipe e situação AFV e exporta o resultado filtrado para Excel.
