-- Linhas com motivo SEM não podem ter energia cortada.

select *
from {{ ref('fct_cortes_horario') }}
where cod_motivo = 'SEM'
    and (energia_cortada_mwh > 0 or qtd_meias_horas_corte > 0)
