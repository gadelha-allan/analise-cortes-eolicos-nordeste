-- O fato tem que somar exatamente o que entrou do staging: nenhuma meia hora perdida ou duplicada.

with fato as (
    select
        sum(qtd_meias_horas) as meias_horas,
        sum(energia_cortada_mwh) as energia_cortada,
        sum(geracao_verificada_bruta_mwh) as geracao_bruta
    from {{ ref('fct_cortes_horario') }}
),

staging as (
    select
        count(*) as meias_horas,
        sum(energia_cortada_mwh) as energia_cortada,
        sum(geracao_verificada_bruta_mwh) as geracao_bruta
    from {{ ref('stg_ons__coff_eolica') }}
)

select *
from fato
cross join staging
where fato.meias_horas != staging.meias_horas
    or abs(fato.energia_cortada - staging.energia_cortada) > 0.01
    or abs(fato.geracao_bruta - staging.geracao_bruta) > 0.01
