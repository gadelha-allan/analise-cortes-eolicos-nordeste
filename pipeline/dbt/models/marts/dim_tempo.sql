-- Uma linha por hora, do primeiro ao último mês da base (meses inteiros).

with limites as (

    select
        date_trunc(min(date(data_hora)), month) as primeiro_dia,
        last_day(max(date(data_hora)), month) as ultimo_dia,
        max(data_hora_meia_hora) as ultimo_registro
    from {{ ref('stg_ons__coff_eolica') }}

),

horas as (

    select datetime(dia, time(hora, 0, 0)) as data_hora
    from limites
    cross join unnest(generate_date_array(primeiro_dia, ultimo_dia)) as dia
    cross join unnest(generate_array(0, 23)) as hora

),

feriados as (

    select * from {{ ref('feriados_nacionais') }}

),

base as (

    select
        horas.data_hora,
        date(horas.data_hora) as data,
        extract(hour from horas.data_hora) as hora,
        extract(day from horas.data_hora) as dia,
        extract(month from horas.data_hora) as mes,
        extract(year from horas.data_hora) as ano,
        extract(quarter from horas.data_hora) as trimestre,
        extract(dayofweek from horas.data_hora) as dia_semana,
        feriados.nome_feriado,
        feriados.tipo_feriado,
        limites.ultimo_registro
    from horas
    cross join limites
    left join feriados
        on date(horas.data_hora) = feriados.data

)

select
    cast(format_datetime('%Y%m%d%H', data_hora) as int64) as id_tempo,
    data_hora,
    data,
    hora,
    dia,
    mes,
    case mes
        when 1 then 'Janeiro' when 2 then 'Fevereiro' when 3 then 'Março' when 4 then 'Abril'
        when 5 then 'Maio' when 6 then 'Junho' when 7 then 'Julho' when 8 then 'Agosto'
        when 9 then 'Setembro' when 10 then 'Outubro' when 11 then 'Novembro' else 'Dezembro'
    end as nome_mes,
    ano,
    date_trunc(data, month) as ano_mes,
    format_date('%Y-%m', data) as ano_mes_texto,
    trimestre,
    -- 1 = domingo ... 7 = sábado (convenção do BigQuery)
    dia_semana,
    case dia_semana
        when 1 then 'Domingo' when 2 then 'Segunda-feira' when 3 then 'Terça-feira'
        when 4 then 'Quarta-feira' when 5 then 'Quinta-feira' when 6 then 'Sexta-feira' else 'Sábado'
    end as nome_dia_semana,
    dia_semana in (1, 7) as fl_fim_de_semana,
    coalesce(tipo_feriado = 'Feriado nacional', false) as fl_feriado,
    nome_feriado,
    -- dia útil: não é fim de semana, feriado nacional nem ponto facultativo nacional (Carnaval, Corpus Christi)
    dia_semana not in (1, 7) and nome_feriado is null as fl_dia_util,
    -- estação pelo período hidrológico do SIN: chuvoso de novembro a abril, seco de maio a outubro
    if(mes between 5 and 10, 'Seca', 'Chuvosa') as estacao,
    -- safra dos ventos no Nordeste: julho a novembro
    mes between 7 and 11 as fl_safra_ventos,
    case
        when hora < 6 then 'Madrugada (0h-5h)'
        when hora < 12 then 'Manhã (6h-11h)'
        when hora < 18 then 'Tarde (12h-17h)'
        else 'Noite (18h-23h)'
    end as faixa_horaria,
    -- Q5: o último mês da base pode estar incompleto
    date_trunc(data, month) < date_trunc(date(ultimo_registro), month)
        or ultimo_registro >= datetime(last_day(date(ultimo_registro), month), time(23, 30, 0)) as fl_mes_completo
from base
