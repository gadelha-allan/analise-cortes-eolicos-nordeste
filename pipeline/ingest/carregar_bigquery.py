"""Carrega os Parquet de data/staged/ no BigQuery (dataset raw_ons) com o bq CLI.

Pensado para o sandbox gratuito do BigQuery:
- não usa DML nem streaming, só jobs de carga e de cópia;
- cada tabela é recriada por inteiro a cada execução, o que também renova
  a expiração de 60 dias que o sandbox impõe às tabelas.

Como bq load não aceita curinga para arquivos locais, os arquivos de uma tabela
são carregados um a um numa tabela temporária (<tabela>__carga). Só depois que
todos entram ela é copiada por cima da tabela final. Assim uma falha no meio não
deixa a tabela final pela metade.

Requer o Google Cloud SDK autenticado. Variáveis de ambiente:
    GCP_PROJECT_ID  projeto do BigQuery (obrigatória)
    BQ_DATASET_RAW  dataset de destino (padrão: raw_ons)
    BQ_LOCATION     localização do dataset (padrão: US)

Uso:
    python pipeline/ingest/carregar_bigquery.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
STAGED = RAIZ / "data" / "staged"


def bq(*args: str, checar: bool = True, mostrar_saida: bool = True) -> subprocess.CompletedProcess:
    comando = ["bq", "--headless", f"--project_id={PROJETO}", f"--location={LOCAL}", "--quiet", *args]
    print("$ " + " ".join(comando))
    resultado = subprocess.run(comando, text=True, capture_output=True)
    if mostrar_saida and resultado.stdout.strip():
        print(resultado.stdout.strip())
    if checar and resultado.returncode != 0:
        print(resultado.stderr.strip(), file=sys.stderr)
        raise SystemExit(f"falha no comando bq (código {resultado.returncode})")
    return resultado


def garantir_dataset() -> None:
    if bq("show", "--format=none", f"{PROJETO}:{DATASET}", checar=False).returncode != 0:
        bq("mk", "--dataset", f"--description=Dados abertos do ONS carregados por pipeline/ingest", f"{PROJETO}:{DATASET}")


def carregar_tabela(tabela: str, arquivos: list[Path]) -> None:
    temporaria = f"{PROJETO}:{DATASET}.{tabela}__carga"
    final = f"{PROJETO}:{DATASET}.{tabela}"
    for i, arquivo in enumerate(arquivos):
        bq("load", "--source_format=PARQUET", "--replace" if i == 0 else "--noreplace", temporaria, str(arquivo))
    bq("cp", "--force", temporaria, final)
    bq("rm", "--force", "--table", temporaria)
    info = json.loads(bq("show", "--format=json", final, mostrar_saida=False).stdout)
    print(f"{tabela}: {int(info['numRows']):,} linhas, {int(info['numBytes']) / 1e9:.2f} GB\n")


def main() -> int:
    relatorio = STAGED / "relatorio_validacao.json"
    if not relatorio.exists():
        raise SystemExit("rode antes pipeline/ingest/preparar_carga.py")
    if json.loads(relatorio.read_text(encoding="utf-8"))["erros"]:
        raise SystemExit("a validação encontrou erros; nada foi carregado")

    garantir_dataset()
    for pasta in sorted(p for p in STAGED.iterdir() if p.is_dir()):
        arquivos = sorted(pasta.glob("*.parquet"))
        if arquivos:
            carregar_tabela(pasta.name, arquivos)
    return 0


if __name__ == "__main__":
    PROJETO = os.environ.get("GCP_PROJECT_ID") or sys.exit("defina GCP_PROJECT_ID")
    DATASET = os.environ.get("BQ_DATASET_RAW", "raw_ons")
    LOCAL = os.environ.get("BQ_LOCATION", "US")
    sys.exit(main())
