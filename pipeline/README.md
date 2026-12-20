# Pipeline

Ingestão dos dados abertos do ONS. A modelagem (dbt) entra numa fase seguinte.

## Pré-requisitos

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Ingestão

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

- Em cada mês, baixa o **Parquet** e, se o mês não tiver Parquet, o **CSV** (separador `;`).
- Baixa também o dicionário de dados (JSON) de cada conjunto.
- Arquivos já baixados com o mesmo tamanho são pulados, então o script pode ser reexecutado para atualizar.
- `data/raw/manifesto.csv` registra cada arquivo, o formato escolhido e a data de modificação no bucket.
- `data/` não é versionado.

Para conferir o bucket pela linha de comando da AWS, sem conta:

```bash
aws s3 ls s3://ons-aws-prod-opendata/dataset/restricao_coff_eolica_tm/ --no-sign-request
```
