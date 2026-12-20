"""Baixa os conjuntos de dados abertos do ONS usados no projeto.

Fonte: bucket público do ONS na AWS (s3://ons-aws-prod-opendata), que não exige conta.
Licença dos dados: CC-BY 4.0 (Operador Nacional do Sistema Elétrico, ONS).

Regras:
- Conjuntos mensais: para cada mês, baixa o Parquet; se o mês não tiver Parquet, baixa o CSV.
- Conjuntos de arquivo único (cadastros): baixa o Parquet, ou o CSV se não houver Parquet.
- Também baixa o dicionário de dados (JSON) de cada conjunto.
- Pula arquivos que já existem localmente com o mesmo tamanho (reexecução barata).
- Grava um manifesto em data/raw/manifesto.csv com o que foi baixado.

Uso:
    python pipeline/ingest/baixar_ons.py            # todos os conjuntos
    python pipeline/ingest/baixar_ons.py --dry-run  # só mostra o que baixaria
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

BUCKET_URL = "https://ons-aws-prod-opendata.s3.amazonaws.com"
NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}

RAIZ = Path(__file__).resolve().parents[2]
DESTINO = RAIZ / "data" / "raw"

# Conjunto no bucket -> se é mensal
CONJUNTOS = {
    "restricao_coff_eolica_tm": True,          # restrição por conjunto/usina, com razão do corte
    "restricao_coff_eolica_detail_tm": True,   # detalhamento por usina, com vento e geração estimada
    "modalidade_usina": False,                 # modalidade de operação (Tipo I, II-B, II-C, III...)
    "usina_conjunto": False,                   # relacionamento usina <-> conjunto
    "capacidade-geracao": False,               # capacidade instalada por unidade geradora
}

# Baixados só quando pedidos com --conjunto (não entram na carga padrão)
CONJUNTOS_OPCIONAIS = {
    "restricao_coff_fotovoltaica_tm": True,    # cortes de usinas solares, usado só na conferência
}

PADRAO_MENSAL = re.compile(r"_(\d{4})_(\d{2})\.(parquet|csv)$", re.IGNORECASE)


@dataclass
class Objeto:
    chave: str
    tamanho: int
    modificado: str


def listar(prefixo: str) -> list[Objeto]:
    """Lista os objetos do bucket sob um prefixo (S3 ListObjectsV2, sem autenticação)."""
    objetos: list[Objeto] = []
    token = None
    while True:
        params = {"list-type": "2", "prefix": prefixo}
        if token:
            params["continuation-token"] = token
        url = f"{BUCKET_URL}/?{urllib.parse.urlencode(params)}"
        with urllib.request.urlopen(url, timeout=60) as resp:
            raiz = ET.fromstring(resp.read())
        for item in raiz.findall("s3:Contents", NS):
            objetos.append(
                Objeto(
                    chave=item.findtext("s3:Key", namespaces=NS),
                    tamanho=int(item.findtext("s3:Size", namespaces=NS)),
                    modificado=item.findtext("s3:LastModified", namespaces=NS),
                )
            )
        if raiz.findtext("s3:IsTruncated", namespaces=NS) == "true":
            token = raiz.findtext("s3:NextContinuationToken", namespaces=NS)
        else:
            return objetos


def escolher_arquivos(conjunto: str, mensal: bool, objetos: list[Objeto]) -> list[tuple[Objeto, str]]:
    """Escolhe o que baixar. Devolve pares (objeto, competência 'AAAA-MM' ou '')."""
    escolhidos: list[tuple[Objeto, str]] = []
    dicionarios = [o for o in objetos if o.chave.lower().endswith(".json") and "dicionario" in o.chave.lower()]
    escolhidos += [(o, "") for o in dicionarios]

    if mensal:
        por_mes: dict[str, dict[str, Objeto]] = {}
        for o in objetos:
            m = PADRAO_MENSAL.search(o.chave)
            if m:
                por_mes.setdefault(f"{m[1]}-{m[2]}", {})[m[3].lower()] = o
        for mes in sorted(por_mes):
            formatos = por_mes[mes]
            escolhido = formatos.get("parquet") or formatos.get("csv")
            escolhidos.append((escolhido, mes))
    else:
        dados = [o for o in objetos if o.chave.lower().endswith((".parquet", ".csv"))]
        parquet = [o for o in dados if o.chave.lower().endswith(".parquet")]
        escolhidos += [(o, "") for o in (parquet or dados)]
    return escolhidos


def baixar(obj: Objeto, destino: Path, tentativas: int = 4) -> bool:
    """Baixa um objeto. Devolve True se baixou, False se já estava atualizado.

    Falhas de rede (timeout, conexão interrompida) são repetidas com espera crescente.
    """
    if destino.exists() and destino.stat().st_size == obj.tamanho:
        return False
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_suffix(destino.suffix + ".part")
    url = f"{BUCKET_URL}/{urllib.parse.quote(obj.chave)}"
    for tentativa in range(1, tentativas + 1):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp, open(temporario, "wb") as f:
                while bloco := resp.read(1 << 20):
                    f.write(bloco)
            if temporario.stat().st_size != obj.tamanho:
                raise OSError(f"tamanho baixado {temporario.stat().st_size} diferente do esperado {obj.tamanho}")
            break
        except OSError as erro:  # inclui TimeoutError e URLError
            if tentativa == tentativas:
                raise
            espera = 5 * 2 ** (tentativa - 1)
            print(f"  falhou ({erro}); nova tentativa em {espera}s", file=sys.stderr)
            time.sleep(espera)
    temporario.replace(destino)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="só lista o que seria baixado")
    parser.add_argument(
        "--conjunto",
        choices=sorted(CONJUNTOS | CONJUNTOS_OPCIONAIS),
        action="append",
        help="baixa só este conjunto (pode repetir); os opcionais só são baixados assim",
    )
    args = parser.parse_args()

    linhas_manifesto = []
    for conjunto, mensal in (CONJUNTOS | CONJUNTOS_OPCIONAIS).items():
        if args.conjunto and conjunto not in args.conjunto:
            continue
        if not args.conjunto and conjunto in CONJUNTOS_OPCIONAIS:
            continue
        objetos = listar(f"dataset/{conjunto}/")
        escolhidos = escolher_arquivos(conjunto, mensal, objetos)
        print(f"{conjunto}: {len(escolhidos)} arquivos escolhidos")
        for obj, mes in escolhidos:
            nome = obj.chave.rsplit("/", 1)[-1]
            destino = DESTINO / conjunto / nome
            formato = nome.rsplit(".", 1)[-1].lower()
            if args.dry_run:
                acao = "baixaria"
            else:
                acao = "baixado" if baixar(obj, destino) else "atualizado"
            print(f"  {acao:10} {nome} ({obj.tamanho / 2**20:.1f} MB)")
            linhas_manifesto.append([conjunto, mes, nome, formato, obj.tamanho, obj.modificado])

    if not args.dry_run and linhas_manifesto:
        DESTINO.mkdir(parents=True, exist_ok=True)
        # Mantém no manifesto os conjuntos que não foram baixados nesta execução
        arquivo_manifesto = DESTINO / "manifesto.csv"
        baixados = {linha[0] for linha in linhas_manifesto}
        if arquivo_manifesto.exists():
            with open(arquivo_manifesto, newline="", encoding="utf-8") as f:
                anteriores = [linha for linha in list(csv.reader(f))[1:] if linha and linha[0] not in baixados]
            linhas_manifesto = anteriores + linhas_manifesto
        with open(arquivo_manifesto, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["conjunto", "competencia", "arquivo", "formato", "bytes", "modificado_no_bucket"])
            w.writerows(linhas_manifesto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
