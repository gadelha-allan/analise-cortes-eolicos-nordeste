-- Uma linha por id do ONS que aparece na base de cortes: usina individual ou conjunto de usinas.
-- Capacidade e ano de entrada vêm do cadastro de capacidade, ligado pelo CEG:
--   usina individual: o CEG da própria usina;
--   conjunto (id com prefixo CJU_ ou que aparece como conjunto no cadastro usina_conjunto):
--   soma das usinas da composição vigente ou, se o conjunto foi extinto,
--   da última composição registrada.
-- Uma usina pode ter pertencido a mais de um conjunto (reorganizações). Por isso a
-- capacidade total do parque só deve ser somada sobre os ids com fl_ativa = true.

with meias_horas as (

    select * from {{ ref('stg_ons__coff_eolica') }}

),

ultimo_estado as (

    select
        id_usina,
        array_agg(
            struct(
                nome_usina, ceg, id_estado, nome_estado, id_subsistema, nome_subsistema,
                agente_operador, id_ponto_conexao, nome_ponto_conexao
            )
            order by data_hora_meia_hora desc
            limit 1
        )[offset(0)] as ultimo,
        min(data_hora_meia_hora) as primeiro_registro,
        max(data_hora_meia_hora) as ultimo_registro
    from meias_horas
    group by id_usina

),

fim_da_base as (

    select max(data_hora_meia_hora) as ultimo_registro_base from meias_horas

),

capacidade as (

    select * from {{ ref('stg_ons__capacidade_usina') }}

),

composicao as (

    select
        id_conjunto,
        ceg,
        dense_rank() over (
            partition by id_conjunto
            order by coalesce(data_fim, date '9999-12-31') desc
        ) as ordem_composicao
    from {{ ref('stg_ons__usina_conjunto') }}

),

ids_de_conjunto as (

    -- nem todo conjunto tem id com prefixo CJU_ (ex.: BACLAX, Conj. Campo Largo)
    select distinct id_conjunto from composicao

),

capacidade_conjuntos as (

    select
        composicao.id_conjunto as id_usina,
        sum(capacidade.capacidade_mw) as capacidade_mw,
        count(distinct composicao.ceg) as qtd_usinas,
        min(capacidade.data_entrada_operacao) as data_entrada_operacao,
        array_agg(capacidade.modalidade ignore nulls order by capacidade.capacidade_mw desc limit 1)[safe_offset(0)] as modalidade
    from (select distinct id_conjunto, ceg from composicao where ordem_composicao = 1) as composicao
    left join capacidade
        on composicao.ceg = capacidade.ceg
    group by composicao.id_conjunto

),

classificado as (

    select
        ultimo_estado.*,
        starts_with(ultimo_estado.id_usina, 'CJU_') or ids_de_conjunto.id_conjunto is not null as fl_conjunto
    from ultimo_estado
    left join ids_de_conjunto
        on ultimo_estado.id_usina = ids_de_conjunto.id_conjunto

)

select
    u.id_usina,
    u.ultimo.nome_usina as nome_usina,
    if(u.fl_conjunto, 'Conjunto de usinas', 'Usina') as tipo_id,
    coalesce(cj.modalidade, cap.modalidade) as modalidade,
    u.ultimo.id_estado as id_estado,
    u.ultimo.nome_estado as nome_estado,
    case
        when u.ultimo.id_estado in ('MA', 'PI', 'CE', 'RN', 'PB', 'PE', 'AL', 'SE', 'BA') then 'Nordeste'
        when u.ultimo.id_estado in ('PR', 'SC', 'RS') then 'Sul'
        when u.ultimo.id_estado in ('SP', 'RJ', 'MG', 'ES') then 'Sudeste'
        when u.ultimo.id_estado in ('MS', 'MT', 'GO', 'DF') then 'Centro-Oeste'
        else 'Norte'
    end as regiao,
    -- Q21: Nordeste pela UF; o Maranhão está no subsistema Norte
    u.ultimo.id_estado in ('MA', 'PI', 'CE', 'RN', 'PB', 'PE', 'AL', 'SE', 'BA') as fl_nordeste,
    u.ultimo.nome_subsistema as subsistema,
    u.ultimo.agente_operador as agente_operador,
    u.ultimo.nome_ponto_conexao as ponto_conexao,
    u.ultimo.ceg as ceg,
    if(u.fl_conjunto, cj.capacidade_mw, cap.capacidade_mw) as capacidade_mw,
    if(u.fl_conjunto, cj.qtd_usinas, 1) as qtd_usinas,
    extract(year from if(u.fl_conjunto, cj.data_entrada_operacao, cap.data_entrada_operacao))
        as ano_entrada_operacao,
    u.primeiro_registro,
    u.ultimo_registro,
    -- ativa = ainda informada pelo ONS no último dia da base
    date(u.ultimo_registro) = date(f.ultimo_registro_base) as fl_ativa
from classificado as u
cross join fim_da_base as f
left join capacidade_conjuntos as cj
    on u.id_usina = cj.id_usina
left join capacidade as cap
    on u.ultimo.ceg = cap.ceg
    and not u.fl_conjunto
