-- Razões de corte do ONS e a classificação de ressarcimento (docs/glossario.md).
-- Regra atual (REN 1.030/2022): só REL é ressarcível. Cenário ampliado (Lei 15.269/2025): REL e CNF.

select
    cod_motivo,
    nome_motivo,
    descricao,
    fl_corte,
    fl_ressarcivel,
    fl_ressarcivel_cenario_ampliado,
    ordem
from {{ ref('motivos') }}
