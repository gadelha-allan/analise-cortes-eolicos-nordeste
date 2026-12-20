-- Composição dos conjuntos de usinas eólicas ao longo do tempo.

select distinct
    trim(id_ons_conjunto) as id_conjunto,
    trim(nom_conjunto) as nome_conjunto,
    trim(id_ons_usina) as id_usina_membro,
    trim(nom_usina) as nome_usina_membro,
    nullif(trim(ceg), '') as ceg,
    trim(estad_id) as id_estado,
    safe.parse_date('%Y-%m-%d', trim(dat_iniciorelacionamento)) as data_inicio,
    safe.parse_date('%Y-%m-%d', trim(dat_fimrelacionamento)) as data_fim,
    nullif(trim(dat_fimrelacionamento), '') is null as fl_vigente
from {{ source('raw_ons', 'usina_conjunto') }}
where trim(id_tipousina) = 'UEE'
