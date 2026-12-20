-- Total mensal de energia cortada das eólicas (Brasil e Nordeste), calculado no BigQuery a partir do fato.
-- Deve bater com a última tabela de analysis/notebooks/02_conferencia.ipynb, que faz a mesma
-- conta sobre os Parquet carregados.
-- Troque `cortes` pelo dataset configurado em BQ_DATASET, se for outro.

select
    t.ano_mes_texto as mes,
    t.fl_mes_completo,
    round(sum(f.energia_cortada_mwh), 1) as energia_cortada_mwh,
    round(sum(f.energia_cortada_efetiva_mwh), 1) as energia_cortada_efetiva_mwh,
    round(sum(if(u.fl_nordeste, f.energia_cortada_mwh, 0)), 1) as energia_cortada_nordeste_mwh,
    round(sum(if(u.fl_nordeste, f.energia_cortada_mwh, 0)) / nullif(sum(if(u.fl_nordeste, f.geracao_possivel_mwh, 0)), 0) * 100, 2)
        as pct_corte_nordeste
from cortes.fct_cortes_horario as f
inner join cortes.dim_tempo as t
    on f.id_tempo = t.id_tempo
inner join cortes.dim_usina as u
    on f.id_usina = u.id_usina
group by t.ano_mes_texto, t.fl_mes_completo
order by t.ano_mes_texto
