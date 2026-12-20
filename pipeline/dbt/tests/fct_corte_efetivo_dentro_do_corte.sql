-- A energia cortada pelo critério efetivo é um subconjunto da GNRa, e o rateio por minutos soma a GNRa.

select *
from {{ ref('fct_cortes_horario') }}
where energia_cortada_efetiva_mwh > energia_cortada_mwh + 0.001
    or abs(
        energia_cortada_rel_rateio_mwh + energia_cortada_cnf_rateio_mwh + energia_cortada_ene_rateio_mwh
        - energia_cortada_mwh
    ) > 0.001
