-- Uma linha por usina (ou conjunto) e meia hora, com textos limpos e valores já em energia (MWh).
-- Regras de tratamento: docs/dicionario.md, seção 6.

with fonte as (

    select * from {{ source('raw_ons', 'coff_eolica') }}

),

limpo as (

    select
        trim(id_ons) as id_usina,
        -- conjuntos vêm com CEG '-'
        nullif(nullif(trim(ceg), ''), '-') as ceg,
        trim(nom_usina) as nome_usina,
        trim(id_estado) as id_estado,
        trim(nom_estado) as nome_estado,
        trim(id_subsistema) as id_subsistema,
        trim(nom_subsistema) as nome_subsistema,
        nullif(trim(id_pontoconexao), '') as id_ponto_conexao,
        nullif(trim(nom_pontoconexao), '') as nome_ponto_conexao,
        nullif(trim(nom_agenteoperador), '') as agente_operador,
        -- o ONS publica em horário de Brasília (Q24); o Parquet chega como TIMESTAMP sem fuso
        cast(din_instante as datetime) as data_hora_meia_hora,
        -- Q11: meia hora com corte = limite de geração registrado
        val_geracaolimitada is not null as fl_corte,
        val_geracao,
        val_geracaolimitada,
        val_geracaoreferencia,
        val_geracaoreferenciafinal,
        val_geracaonaorealizadaapurada,
        nullif(trim(cod_razaorestricao), '') as cod_razao,
        nullif(trim(cod_origemrestricao), '') as cod_origem,
        nullif(trim(dsc_restricao), '') as descricao_restricao,
        -- Q12: no máximo 30 minutos numa meia hora
        least(coalesce(num_minutos_rel, 0), 30) as minutos_rel,
        least(coalesce(num_minutos_cnf, 0), 30) as minutos_cnf,
        least(coalesce(num_minutos_ene, 0), 30) as minutos_ene,
        least(coalesce(num_minutos_restricao, 0), 30) as minutos_restricao,
        competencia,
        carregado_em
    from fonte

),

energia as (

    select
        *,
        -- MWmed numa meia hora × 0,5 h = MWh
        if(fl_corte, coalesce(val_geracaonaorealizadaapurada, 0), 0) * 0.5 as energia_cortada_mwh,
        -- critério dos números publicados: usina efetivamente presa no limite (tolerância de 5% ou 5 MW)
        if(
            fl_corte and abs(val_geracao - val_geracaolimitada) <= greatest(0.05 * val_geracaolimitada, 5),
            coalesce(val_geracaonaorealizadaapurada, 0),
            0
        ) * 0.5 as energia_cortada_efetiva_mwh,
        minutos_rel + minutos_cnf + minutos_ene as minutos_por_razao
    from limpo

)

select
    concat(id_usina, '|', format_datetime('%Y%m%d%H%M', data_hora_meia_hora)) as id_meia_hora,
    id_usina,
    ceg,
    nome_usina,
    id_estado,
    nome_estado,
    id_subsistema,
    nome_subsistema,
    id_ponto_conexao,
    nome_ponto_conexao,
    agente_operador,
    data_hora_meia_hora,
    datetime_trunc(data_hora_meia_hora, hour) as data_hora,
    fl_corte,
    if(fl_corte, cod_razao, 'SEM') as cod_motivo,
    if(fl_corte, cod_origem, null) as cod_origem,
    descricao_restricao,

    energia_cortada_mwh,
    energia_cortada_efetiva_mwh,
    -- Q8: negativos truncados em zero na energia; o valor bruto fica para auditoria
    greatest(val_geracao, 0) * 0.5 as geracao_verificada_mwh,
    val_geracao * 0.5 as geracao_verificada_bruta_mwh,
    val_geracao < 0 as fl_geracao_negativa,
    greatest(val_geracaoreferencia, 0) * 0.5 as geracao_referencia_mwh,
    greatest(val_geracaoreferenciafinal, 0) * 0.5 as geracao_referencia_final_mwh,
    val_geracaolimitada * 0.5 as geracao_limitada_mwh,

    -- Q11: minutos fora de meia hora com corte não contam
    if(fl_corte, minutos_restricao, 0) as minutos_restricao,
    if(fl_corte, minutos_rel, 0) as minutos_rel,
    if(fl_corte, minutos_cnf, 0) as minutos_cnf,
    if(fl_corte, minutos_ene, 0) as minutos_ene,

    -- Q13: sensibilidade que divide a energia cortada pelos minutos de cada razão;
    -- sem minutos por razão, tudo fica com a razão registrada
    case
        when not fl_corte then 0
        when minutos_por_razao > 0 then energia_cortada_mwh * minutos_rel / minutos_por_razao
        when cod_razao = 'REL' then energia_cortada_mwh
        else 0
    end as energia_cortada_rel_rateio_mwh,
    case
        when not fl_corte then 0
        when minutos_por_razao > 0 then energia_cortada_mwh * minutos_cnf / minutos_por_razao
        when cod_razao = 'CNF' then energia_cortada_mwh
        else 0
    end as energia_cortada_cnf_rateio_mwh,
    case
        when not fl_corte then 0
        when minutos_por_razao > 0 then energia_cortada_mwh * minutos_ene / minutos_por_razao
        when cod_razao in ('ENE', 'PAR') then energia_cortada_mwh
        else 0
    end as energia_cortada_ene_rateio_mwh,

    competencia,
    carregado_em
from energia
