-- Capacidade por usina (CEG), somando as unidades geradoras em operação comercial.

with unidades as (

    select
        nullif(trim(ceg), '') as ceg,
        trim(nom_usina) as nome_usina,
        trim(nom_tipousina) as tipo_usina,
        nullif(trim(nom_modalidadeoperacao), '') as modalidade,
        safe.parse_date('%Y-%m-%d', trim(dat_entradaoperacao)) as data_entrada_operacao,
        safe.parse_date('%Y-%m-%d', trim(dat_desativacao)) as data_desativacao,
        val_potenciaefetiva as potencia_mw
    from {{ source('raw_ons', 'capacidade_geracao') }}

),

marcado as (

    select
        *,
        data_entrada_operacao is not null
            and (data_desativacao is null or data_desativacao > current_date('America/Sao_Paulo')) as fl_em_operacao
    from unidades
    where ceg is not null

)

select
    ceg,
    any_value(nome_usina) as nome_usina,
    any_value(tipo_usina) as tipo_usina,
    array_agg(modalidade ignore nulls order by potencia_mw desc limit 1)[safe_offset(0)] as modalidade,
    sum(if(fl_em_operacao, potencia_mw, 0)) as capacidade_mw,
    countif(fl_em_operacao) as qtd_unidades_em_operacao,
    min(if(fl_em_operacao, data_entrada_operacao, null)) as data_entrada_operacao
from marcado
group by ceg
