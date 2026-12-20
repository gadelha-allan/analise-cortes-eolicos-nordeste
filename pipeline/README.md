# Pipeline

Baixa os dados abertos do ONS, valida, carrega no BigQuery (sandbox gratuito) e monta um modelo estrela com dbt.
Roda toda semana no GitHub Actions ([`.github/workflows/pipeline.yml`](../.github/workflows/pipeline.yml)).

```
ONS (S3 público) ──► baixar_ons.py ──► data/raw/
                                         │
                      preparar_carga.py ─┤ valida, padroniza o schema
                                         ▼
                                    data/staged/*.parquet + relatorio_validacao.json
                                         │
                   carregar_bigquery.py ─┤ bq load
                                         ▼
                              BigQuery: raw_ons.*
                                         │
                                   dbt ──┤ staging + modelo estrela + testes
                                         ▼
                     BigQuery: cortes_staging.* e cortes.* (Power BI)
```

## 1. Ingestão

```bash
.venv/bin/python pipeline/ingest/baixar_ons.py
```

O script lista o bucket público do ONS (`s3://ons-aws-prod-opendata`, sem conta) e grava em `data/raw/<conjunto>/`:

| Conjunto | Periodicidade | Uso no projeto |
| --- | --- | --- |
| `restricao_coff_eolica_tm` | Um arquivo por mês | Fato principal: corte por usina ou conjunto, a cada meia hora, com a razão. |
| `restricao_coff_eolica_detail_tm` | Um arquivo por mês | Detalhamento por usina: geração, vento e geração estimada. |
| `modalidade_usina` | Arquivo único | Modalidade de operação (Tipo I, II-B, II-C...). |
| `usina_conjunto` | Arquivo único | Relacionamento usina ↔ conjunto de usinas. |
| `capacidade-geracao` | Arquivo único | Capacidade instalada por unidade geradora. |
| `restricao_coff_fotovoltaica_tm` | Um arquivo por mês | Opcional: cortes das solares, só para a conferência. |

- Em cada mês, baixa o **Parquet** e, se o mês não tiver Parquet, o **CSV** (separador `;`).
- Baixa também o dicionário de dados (JSON) de cada conjunto.
- Arquivos já baixados com o mesmo tamanho são pulados, então o script pode ser reexecutado para atualizar.
- Falhas de rede são repetidas até 4 vezes, com espera crescente.
- `--conjunto` baixa só os conjuntos pedidos (pode repetir). O solar só é baixado assim.
- `data/raw/manifesto.csv` registra cada arquivo, o formato escolhido e a data de modificação no bucket.
- `data/` não é versionado.

Para conferir o bucket pela linha de comando da AWS, sem conta:

```bash
aws s3 ls s3://ons-aws-prod-opendata/dataset/restricao_coff_eolica_tm/ --no-sign-request
```

## 2. Validação

```bash
.venv/bin/python pipeline/ingest/preparar_carga.py
```

Lê cada mês da restrição eólica (Parquet ou CSV), converte para um schema fixo e grava um Parquet por ano em
`data/staged/coff_eolica/`, com as colunas `competencia`, `arquivo_origem` e `carregado_em`. Os cadastros
(`usina_conjunto`, `capacidade_geracao`) vão para `data/staged/` como estão.

| Regra | Se falhar |
| --- | --- |
| Todas as colunas esperadas presentes | erro |
| Nenhum mês faltando entre o primeiro e o último | erro |
| Chave (`id_ons`, `din_instante`) única e sem nulos | erro |
| `din_instante` dentro do mês do arquivo, só em :00 e :30 | erro |
| GNRa (`val_geracaonaorealizadaapurada`) ≥ 0 | erro |
| Razão do corte em REL, CNF, ENE, PAR ou vazia | erro |
| Arquivo vazio | erro |
| Colunas novas no arquivo | aviso |
| Geração negativa ou nula | aviso |
| GNRa diferente de máx(referência − geração, 0) | aviso |

O resultado vai para `data/staged/relatorio_validacao.json`. Com qualquer erro o script sai com código 1 e
**nada é carregado**. O DuckDB roda com 1 GB de memória e 2 threads por padrão (`DUCKDB_MEMORIA`, `DUCKDB_THREADS`).

## 3. Carga no BigQuery

```bash
GCP_PROJECT_ID=meu-projeto .venv/bin/python pipeline/ingest/carregar_bigquery.py
```

Usa o `bq` do Google Cloud SDK. Cada tabela de `data/staged/` é carregada com `bq load` numa tabela temporária
(`<tabela>__carga`), arquivo por arquivo, e só no fim copiada por cima da tabela final em `raw_ons`. Se algo falhar
no meio, a tabela final continua com a carga anterior.

### Regras do sandbox gratuito

O [sandbox do BigQuery](https://cloud.google.com/bigquery/docs/sandbox) não exige cartão, mas tem limites que
orientaram o desenho:

| Limite do sandbox | Como o pipeline lida |
| --- | --- |
| Sem DML (`INSERT`, `UPDATE`, `MERGE`) nem streaming | Só jobs de carga e de cópia; o dbt recria cada tabela (`materialized='table'`), sem modelos incrementais. |
| Tabelas e partições expiram em 60 dias | Sem particionamento por data. A recarga semanal recria tudo e renova a expiração. |
| 10 GB de armazenamento | Só a restrição eólica (≈3,4 GB lógicos) e os cadastros vão para o BigQuery. O detalhamento por usina (≈12 GB) fica de fora. |
| 1 TB de consulta por mês | O fato tem clustering por estado e usina, então filtros por UF leem menos dados. |

## 4. Modelagem (dbt)

```bash
cd pipeline/dbt
GCP_PROJECT_ID=meu-projeto ../../.venv/bin/dbt build --profiles-dir .
```

Autentica pelas credenciais padrão do Google (`gcloud auth application-default login` localmente; conta de
serviço no GitHub Actions). Variáveis: `GCP_PROJECT_ID` (obrigatória), `BQ_DATASET` (padrão `cortes`),
`BQ_DATASET_RAW` (padrão `raw_ons`), `BQ_LOCATION` (padrão `US`).

| Camada | Dataset | Modelos |
| --- | --- | --- |
| Seeds | `cortes_staging` | `motivos` (razões e flags de ressarcimento), `feriados_nacionais` (2021 a 2027) |
| Staging | `cortes_staging` | `stg_ons__coff_eolica`, `stg_ons__usina_conjunto`, `stg_ons__capacidade_usina` |
| Marts (estrela) | `cortes` | `fct_cortes_horario`, `dim_usina`, `dim_tempo`, `dim_motivo` |

O modelo estrela está descrito em [docs/dicionario.md](../docs/dicionario.md#9-modelo-estrela).

**Testes** (rodam no `dbt build`; qualquer falha interrompe o pipeline):

- grão único (`id_fato` único) e chaves não nulas em todos os modelos;
- energia e geração ≥ 0 (teste genérico `nao_negativo`);
- `relationships` do fato com as três dimensões;
- `accepted_values` para o motivo (REL, CNF, ENE, PAR, SEM) no staging, no fato e na dimensão;
- testes singulares: o fato soma exatamente o staging (meias horas, energia e geração), a energia efetiva
  nunca passa da GNRa, o rateio por minutos soma a GNRa e linhas sem corte não têm energia cortada.

## 5. GitHub Actions

O workflow roda toda segunda às 06:23 (Brasília) e também pode ser disparado à mão (`workflow_dispatch`).
Ele precisa de:

| Onde | Nome | Conteúdo |
| --- | --- | --- |
| Secret do repositório | `GCP_SA_KEY` | Chave JSON de uma conta de serviço com os papéis *BigQuery Data Editor* e *BigQuery Job User*. |
| Variável do repositório | `GCP_PROJECT_ID` | Id do projeto do Google Cloud com o sandbox do BigQuery. |
| Variável do repositório (opcional) | `BQ_LOCATION` | Localização dos datasets (padrão `US`). |

O relatório de validação, o manifesto e os resultados do dbt ficam salvos como artefatos da execução por 30 dias.
