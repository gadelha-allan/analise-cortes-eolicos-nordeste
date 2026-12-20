# analise-cortes-eolicos-nordeste

Análise dos cortes de geração (*constrained-off*) das usinas eólicas do Nordeste, a partir dos dados abertos do ONS.

> O resumo executivo entra aqui ao fim da fase de análise.

## Documentação

- [Briefing](docs/briefing.md): cenário, perguntas e KPIs.
- [Glossário](docs/glossario.md): o que é um corte, quem pode ser cortado e o que é ressarcível.
- [Dicionário de dados](docs/dicionario.md): fontes, grão, colunas e problemas de qualidade.
- [Perfilamento](analysis/notebooks/01_perfilamento.ipynb): notebook com DuckDB.
- [Pipeline](pipeline/README.md): ingestão, validação, carga no BigQuery e modelo estrela com dbt.
- [Conferência](analysis/notebooks/02_conferencia.ipynb): totais calculados comparados com números publicados.

## Como reproduzir

Análise local (DuckDB):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python pipeline/ingest/baixar_ons.py
.venv/bin/python pipeline/ingest/preparar_carga.py
```

Base analítica no BigQuery (sandbox gratuito), também executada toda semana pelo GitHub Actions:

```bash
.venv/bin/pip install -r pipeline/requirements.txt
GCP_PROJECT_ID=meu-projeto .venv/bin/python pipeline/ingest/carregar_bigquery.py
cd pipeline/dbt && GCP_PROJECT_ID=meu-projeto ../../.venv/bin/dbt build --profiles-dir .
```

Detalhes em [pipeline/README.md](pipeline/README.md).

## Fontes de dados e licença

Dados do **Operador Nacional do Sistema Elétrico (ONS)**, publicados no [Portal de Dados Abertos do ONS](https://dados.ons.org.br/) e no bucket público `s3://ons-aws-prod-opendata` ([registro no Registry of Open Data on AWS](https://registry.opendata.aws/ons-opendata-portal/)), atualizados diariamente.

Licença dos dados: [Creative Commons Atribuição 4.0 Internacional (CC-BY 4.0)](https://creativecommons.org/licenses/by/4.0/deed.pt_BR). Fonte: ONS.

Conjuntos usados:

- Restrição de operação por *constrained-off* de usinas eólicas (`restricao_coff_eolica_tm`)
- Restrição de operação por *constrained-off* de usinas eólicas, detalhamento por usina (`restricao_coff_eolica_detail_tm`)
- Modalidade de operação de usinas (`modalidade_usina`)
- Relacionamento entre usinas e conjuntos de usinas (`usina_conjunto`)
- Capacidade instalada de geração (`capacidade-geracao`)
- Restrição de operação por *constrained-off* de usinas fotovoltaicas (`restricao_coff_fotovoltaica_tm`), só na conferência
