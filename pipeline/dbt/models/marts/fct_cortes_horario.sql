{{ config(cluster_by=['id_estado', 'id_usina']) }}

-- Grão: usina (ou conjunto) × hora × motivo. Uma hora tem duas meias horas, que podem ter
-- motivos diferentes; por isso o motivo faz parte do grão. 'SEM' = meia hora sem corte.
-- Energia em MWh. Geração possível = geração verificada (sem outliers) + energia cortada.

with meias_horas as (

    select * from {{ ref('stg_ons__coff_eolica') }}

),

usinas as (

    select id_usina, id_estado, capacidade_mw from {{ ref('dim_usina') }}

),

marcado as (

    select
        meias_horas.*,
        usinas.id_estado as id_estado_usina,
        -- Q9: geração acima de 1,2 × capacidade instalada é erro de medição
        coalesce(meias_horas.geracao_verificada_bruta_mwh * 2 > 1.2 * usinas.capacidade_mw, false) as fl_outlier
    from meias_horas
    inner join usinas
        on meias_horas.id_usina = usinas.id_usina

)

select
    concat(id_usina, '|', format_datetime('%Y%m%d%H', data_hora), '|', cod_motivo) as id_fato,
    id_usina,
    cast(format_datetime('%Y%m%d%H', data_hora) as int64) as id_tempo,
    cod_motivo,
    id_estado_usina as id_estado,
    data_hora,
    count(*) as qtd_meias_horas,
    countif(fl_corte) as qtd_meias_horas_corte,
    countif(fl_outlier) as qtd_meias_horas_outlier,

    sum(energia_cortada_mwh) as energia_cortada_mwh,
    sum(energia_cortada_efetiva_mwh) as energia_cortada_efetiva_mwh,
    sum(if(fl_outlier, 0, geracao_verificada_mwh)) as geracao_verificada_mwh,
    sum(geracao_verificada_bruta_mwh) as geracao_verificada_bruta_mwh,
    sum(geracao_referencia_mwh) as geracao_referencia_mwh,
    sum(if(fl_outlier, 0, geracao_verificada_mwh)) + sum(energia_cortada_mwh) as geracao_possivel_mwh,

    sum(minutos_restricao) as minutos_restricao,
    sum(minutos_rel) as minutos_rel,
    sum(minutos_cnf) as minutos_cnf,
    sum(minutos_ene) as minutos_ene,

    sum(energia_cortada_rel_rateio_mwh) as energia_cortada_rel_rateio_mwh,
    sum(energia_cortada_cnf_rateio_mwh) as energia_cortada_cnf_rateio_mwh,
    sum(energia_cortada_ene_rateio_mwh) as energia_cortada_ene_rateio_mwh
from marcado
group by id_usina, data_hora, cod_motivo, id_estado_usina
